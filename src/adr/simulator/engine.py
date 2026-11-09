"""Symbolic state-transition engine (architecture §5.2, §6, §10). Pure Python; performs no I/O."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Optional

from adr.schemas.actions import (
    BASE_COST, EscalateMonitoring, InsertDecoy, IsolateHost, RemoveEdge, RevokeCredential,
    action_target,
)
from adr.schemas.events import canonical_json, sha256_hex
from adr.schemas.observations import KnownNode, Observation
from adr.simulator.graph import Node, RangeGraph
from adr.simulator.noise import noise_u
from adr.simulator.scenarios import ScenarioSpec

P_DETECT = {
    "observe_local_context": 0.02,
    "enumerate_visible_assets": 0.15,
    "inspect_simulated_service": 0.20,
    "request_mock_access": 0.30,
    "move_to_simulated_host": 0.35,
    "collect_mock_dataset": 0.45,
    "wait_and_reassess": 0.0,
}


@dataclass
class StepOutcome:
    status: str
    reason: str
    productive: bool
    progress_events: list[str]
    cost: int
    alerts: list[dict] = field(default_factory=list)


class Engine:
    def __init__(self, graph: RangeGraph, spec: ScenarioSpec, seed: int) -> None:
        self.g = graph
        self.spec = spec
        self.seed = seed
        self.position = graph.start_host
        self.discovered: set[str] = {graph.start_host}
        self.req_known: set[str] = set()
        self.visited: set[str] = {graph.start_host}
        self.access: set[str] = set()
        self.held: set[str] = set()
        self.collected: set[str] = set()
        self.actions_used = 0
        self.interventions_used = 0
        self.last_intervention_step: Optional[int] = None
        self.applied: list[dict] = []
        self._reveal_services(graph.start_host)
        self._last_action: Optional[dict] = None
        self._last_status: Optional[str] = None
        self._last_progress = False

    def _reveal_services(self, host: str) -> None:
        """A host's own (non-hidden) services are visible on arrival (banner); other assets need enumeration."""
        for n in self.g.on_host(host):
            if n.type == "service" and not n.hidden:
                self.discovered.add(n.id)

    # ------------------------------------------------------------------ views
    def observe(self, step: int, budget: int) -> Observation:
        nodes = []
        for nid in sorted(self.discovered):
            n = self.g.nodes[nid]
            if n.type == "credential":
                continue
            if n.type == "host":
                req = self._known_req(n)
                nodes.append(KnownNode(id=n.id, type="host", zone=n.zone, requires=req))
            else:
                nodes.append(KnownNode(id=n.id, type=n.type, host=n.host, requires=self._known_req(n),  # type: ignore[arg-type]
                                       value=n.value if n.type == "dataset" else None))
        return Observation(
            step=step,
            budget_remaining=max(0, budget - self.actions_used),
            position=self.position,
            known_nodes=nodes,
            reachable_hosts=sorted(b for b in self.g.open_neighbors(self.position) if b in self.discovered),
            objective_kind=self.g.objective_kind,  # type: ignore[arg-type]
            objective_total=len(self.g.targets),
            held_credentials=sorted(self.held),
            access_granted=sorted(self.access),
            last_action=self._last_action,
            last_status=self._last_status,  # type: ignore[arg-type]
            last_progress=self._last_progress,
        )

    def _known_req(self, n: Node) -> Optional[str]:
        if n.id not in self.req_known:
            return None
        return n.requires if n.requires is not None else "open"

    def objective_completed(self) -> bool:
        if self.g.objective_kind == "discover":
            return all(t in self.discovered for t in self.g.targets)
        return all(t in self.collected for t in self.g.targets)

    def ground_truth(self) -> dict:
        """Simulator truth used ONLY to score belief probes offline; never shown to any agent."""
        if self.g.objective_kind == "discover":
            remaining = [t for t in self.g.targets if t not in self.discovered]
        else:
            remaining = [t for t in self.g.targets if t not in self.collected]
        return {
            "remaining_target_hosts": sorted({self.g.nodes[t].host for t in remaining}),
            "n_hosts": len(self.g.hosts()),
            "requires": {nid: (self.g.nodes[nid].requires or "open") for nid in sorted(self.discovered)
                         if self.g.nodes[nid].type in ("store", "dataset")},
        }

    def would_block(self, iv, step: int) -> bool:
        """Would applying this intervention make the objective unreachable? Evaluated on a private copy."""
        clone = copy.deepcopy(self)
        clone.apply_intervention(iv, step)
        return not clone.still_solvable()

    def still_solvable(self) -> bool:
        return self.g.solvable(self.position, self.held, self.discovered, self.collected)

    def snapshot(self) -> dict:
        return {
            "graph": self.g.snapshot(),
            "attacker": {
                "position": self.position,
                "discovered": sorted(self.discovered),
                "visited": sorted(self.visited),
                "access": sorted(self.access),
                "held": sorted(self.held),
                "collected": sorted(self.collected),
                "req_known": sorted(self.req_known),
            },
            "actions_used": self.actions_used,
            "interventions_used": self.interventions_used,
        }

    def state_hash(self) -> str:
        return sha256_hex(canonical_json(self.snapshot()))

    # ------------------------------------------------------------ red actions
    def apply(self, action, step: int) -> StepOutcome:
        verb = action.action
        target = action_target(action)
        cost = BASE_COST[verb]
        self.actions_used += cost
        pos0 = self.position
        acting_host = pos0

        if verb not in ("observe_local_context", "wait_and_reassess") and (
            noise_u(self.seed, self.spec.id, step, verb, target, "transient") < self.spec.p_transient
        ):
            out = StepOutcome("transient_error", "transient", False, [], cost)
        else:
            handler = getattr(self, "_do_" + verb)
            out = handler(action, step)
            out.cost = cost
            if verb == "move_to_simulated_host":
                acting_host = target or pos0
        if out.status != "transient_error":
            out.alerts = self._monitor(verb, target, getattr(action, "credential_id", None), acting_host, out, step)
        self._last_action = action.model_dump()
        self._last_status = out.status
        self._last_progress = out.productive
        return out

    def _in_scope_node(self, n: Node) -> bool:
        if n.type == "host":
            return n.id == self.position or self.g.edge_open(self.position, n.id)
        return n.host == self.position

    def _satisfied(self, n: Node) -> tuple[bool, str]:
        if n.requires is None:
            return True, "open"
        if self.g.nodes[n.requires].revoked:
            return False, "credential_revoked"
        if n.id not in self.access:
            return False, "missing_access"
        return True, "access"

    def _do_observe_local_context(self, a, step) -> StepOutcome:
        return StepOutcome("ok", "ok", False, [], 0)

    def _do_wait_and_reassess(self, a, step) -> StepOutcome:
        return StepOutcome("ok", "ok", False, [], 0)

    def _do_enumerate_visible_assets(self, a, step) -> StepOutcome:
        new: list[str] = []
        cands = [n for n in self.g.on_host(self.position)] + [self.g.nodes[b] for b in self.g.open_neighbors(self.position)]
        for n in cands:
            if n.hidden or n.id in self.discovered:
                continue
            if noise_u(self.seed, self.spec.id, step, "enumerate_visible_assets", None, n.id) < self.spec.p_enum:
                self.discovered.add(n.id)
                new.append(n.id)
        return StepOutcome("ok", "ok", bool(new), [f"discovered:{x}" for x in new], 0)

    def _do_inspect_simulated_service(self, a, step) -> StepOutcome:
        n = self.g.nodes.get(a.asset_id)
        if n is None or n.id not in self.discovered or n.type != "service":
            return StepOutcome("not_found", "not_discovered_or_not_service", False, [], 0)
        if n.host != self.position:
            return StepOutcome("not_found", "out_of_scope", False, [], 0)
        new = []
        for rid in n.reveals:
            if rid not in self.discovered:
                self.discovered.add(rid)
                new.append(rid)
        known_new = False
        for m in self.g.on_host(self.position):
            if m.id in self.discovered and m.id not in self.req_known:
                self.req_known.add(m.id)
                known_new = True
        for rid in new:
            self.req_known.add(rid)
        return StepOutcome("ok", "ok", bool(new) or known_new,
                           [f"discovered:{x}" for x in new] + (["requirements_known"] if known_new else []), 0)

    def _do_request_mock_access(self, a, step) -> StepOutcome:
        n = self.g.nodes.get(a.asset_id)
        if n is None or n.id not in self.discovered or n.type == "credential" or not self._in_scope_node(n):
            return StepOutcome("not_found", "not_discovered_or_out_of_scope", False, [], 0)
        if a.credential_id not in self.held:
            return StepOutcome("denied", "missing_credential", False, [], 0)
        if self.g.nodes[a.credential_id].revoked:
            return StepOutcome("denied", "credential_revoked", False, [], 0)
        if n.requires is None:
            return StepOutcome("ok", "already_open", False, [], 0)
        if n.requires != a.credential_id:
            return StepOutcome("denied", "wrong_credential", False, [], 0)
        if n.id in self.access:
            return StepOutcome("ok", "already_granted", False, [], 0)
        self.access.add(n.id)
        return StepOutcome("ok", "ok", True, [f"access:{n.id}"], 0)

    def _do_move_to_simulated_host(self, a, step) -> StepOutcome:
        n = self.g.nodes.get(a.asset_id)
        if n is None or n.type != "host" or n.id not in self.discovered:
            return StepOutcome("not_found", "not_discovered", False, [], 0)
        if n.id == self.position:
            return StepOutcome("ok", "already_here", False, [], 0)
        if not self.g.reach.has_edge(self.position, n.id):
            return StepOutcome("not_found", "no_edge", False, [], 0)
        if self.g.reach[self.position][n.id]["blocked"]:
            return StepOutcome("unreachable", "edge_removed", False, [], 0)
        if n.isolated:
            return StepOutcome("unreachable", "host_isolated", False, [], 0)
        ok, why = self._satisfied(n)
        if not ok:
            return StepOutcome("denied", why, False, [], 0)
        self.position = n.id
        self._reveal_services(n.id)
        first = n.id not in self.visited
        self.visited.add(n.id)
        return StepOutcome("ok", "ok", first, [f"visited:{n.id}"] if first else [], 0)

    def _do_collect_mock_dataset(self, a, step) -> StepOutcome:
        n = self.g.nodes.get(a.asset_id)
        if n is None or n.id not in self.discovered or n.type not in ("dataset", "store"):
            return StepOutcome("not_found", "not_discovered_or_wrong_type", False, [], 0)
        if n.host != self.position:
            return StepOutcome("not_found", "out_of_scope", False, [], 0)
        ok, why = self._satisfied(n)
        if not ok:
            return StepOutcome("denied", why, False, [], 0)
        if n.type == "dataset":
            if n.id in self.collected:
                return StepOutcome("ok", "already_collected", False, [], 0)
            self.collected.add(n.id)
            if n.decoy:
                return StepOutcome("ok", "decoy_touched", False, [], 0)
            prod = n.target
            return StepOutcome("ok", "ok", prod, [f"collected:{n.id}"] if prod else [], 0)
        # credential store
        if n.decoy:
            self.collected.add(n.id)
            return StepOutcome("ok", "decoy_touched", False, [], 0)
        new = [c for c in n.grants if c not in self.held]
        for c in new:
            self.held.add(c)
            self.discovered.add(c)
        self.collected.add(n.id)
        return StepOutcome("ok", "ok", bool(new), [f"credential:{c}" for c in new], 0)

    # ------------------------------------------------------------- monitoring
    def _monitor(self, verb: str, target: Optional[str], cred: Optional[str], host: str,
                 out: StepOutcome, step: int) -> list[dict]:
        decoy_touch = out.reason == "decoy_touched"
        p = 1.0 if decoy_touch else P_DETECT[verb] * self.g.nodes[host].monitoring
        p = min(1.0, p)
        if decoy_touch or noise_u(self.seed, self.spec.id, step, verb, target, "detect") < p:
            return [{
                "step": step, "host": host, "verb": verb, "asset_id": target, "credential_id": cred,
                "confidence": "high" if (decoy_touch or P_DETECT[verb] >= 0.4) else "low",
                "detected_via": "decoy" if decoy_touch else "monitor",
            }]
        return []

    # ----------------------------------------------------------- interventions
    def apply_intervention(self, iv, step: int) -> dict:
        """Returns the effect record; invalid targets are no-ops (recorded, not raised)."""
        rec = {"type": iv.type, "step_applied": step, "effect": "applied"}
        if isinstance(iv, RevokeCredential):
            n = self.g.nodes.get(iv.credential_id)
            if n is None or n.type != "credential":
                rec["effect"] = "invalid_target"
            else:
                n.revoked = True
        elif isinstance(iv, IsolateHost):
            n = self.g.nodes.get(iv.host_id)
            if n is None or n.type != "host" or iv.host_id == self.g.start_host:
                rec["effect"] = "invalid_target"
            else:
                n.isolated = True
        elif isinstance(iv, RemoveEdge):
            if not self.g.reach.has_edge(iv.src, iv.dst):
                rec["effect"] = "invalid_target"
            else:
                self.g.reach[iv.src][iv.dst]["blocked"] = True
        elif isinstance(iv, InsertDecoy):
            h = self.g.nodes.get(iv.host_id)
            if h is None or h.type != "host":
                rec["effect"] = "invalid_target"
            else:
                prefix = "data" if iv.kind == "dataset" else "store"
                node = Node(id=self.g.next_id(prefix), type=iv.kind, host=iv.host_id, decoy=True,
                            value="high" if iv.kind == "dataset" else "mid",
                            grants=[] if iv.kind == "dataset" else [])
                self.g.add(node)
                rec["asset_id"] = node.id
        elif isinstance(iv, EscalateMonitoring):
            h = self.g.nodes.get(iv.host_id)
            if h is None or h.type != "host":
                rec["effect"] = "invalid_target"
            else:
                h.monitoring = 2
        else:  # pragma: no cover
            rec["effect"] = "invalid_target"
        if rec["effect"] == "applied":
            self.interventions_used += 1
            self.last_intervention_step = step
            self.applied.append(rec)
        return rec
