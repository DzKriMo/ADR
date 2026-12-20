"""Live Docker-backed ADR range engine implementing the exact adr.simulator.engine.Engine API.

Every red action is executed as a REAL HTTP request through the deployed multi-container
Docker enterprise network (host-00 /relay -> internal `adr_data` Docker subnet -> target
container :8080), reading real files from container filesystems (/var/adr/files/*.json)
and enforcing live ACL/credential/isolation rules inside each Linux container.

Every Blue Defender intervention is enforced LIVE via real HTTP Control-Plane calls
(127.0.0.1:<ctrl_port>/control/*) on the target containers, while a lightweight shadow
RangeGraph supports the offline solvability guard (would_block / still_solvable) without
touching live container state.
"""
from __future__ import annotations

import copy
import json
import time
import urllib.error
import urllib.request
from typing import Any, Optional

from adr.schemas.actions import (
    BASE_COST,
    EscalateMonitoring,
    InsertDecoy,
    IsolateHost,
    RemoveEdge,
    RevokeCredential,
    action_target,
)
from adr.schemas.events import canonical_json, sha256_hex
from adr.schemas.observations import KnownNode, Observation
from adr.simulator.engine import Engine, StepOutcome
from adr.simulator.graph import Node

from adr_docker.topology import DeployedTopology


class DockerRangeEngine:
    """Drop-in real-container replacement for adr.simulator.engine.Engine."""

    def __init__(self, topo: DeployedTopology, *, reset: bool = True) -> None:
        self.topo = topo
        self.g = copy.deepcopy(topo.graph)
        self.spec = topo.spec
        self.seed = topo.seed
        if reset:
            self.topo.reset_all()

        self.position: str = self.g.start_host
        self.discovered: set[str] = {self.g.start_host}
        self.req_known: set[str] = set()
        self.visited: set[str] = {self.g.start_host}
        self.access: set[str] = set()
        self.held: set[str] = set()
        self.collected: set[str] = set()
        self.actions_used: int = 0
        self.interventions_used: int = 0
        self.last_intervention_step: Optional[int] = None
        self.applied: list[dict[str, Any]] = []
        self._reveal_services(self.g.start_host)

        self._last_action: Optional[dict[str, Any]] = None
        self._last_status: Optional[str] = None
        self._last_progress: bool = False

        # Live container network telemetry counters
        self.http_calls: int = 0
        self.control_calls: int = 0
        self.total_http_ms: float = 0.0

    def _reveal_services(self, host: str) -> None:
        for n in self.g.on_host(host):
            if n.type == "service" and not n.hidden:
                self.discovered.add(n.id)

    # --------------------------------------------------------------- HTTP I/O
    def _relay(self, dst_host: str, inner_path: str, inner_body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """Execute a real HTTP POST through host-00 -> internal Docker subnet -> dst_host:8080."""
        url = f"{self.topo.data_url()}/relay"
        payload = {
            "dst_host": dst_host,
            "inner_path": inner_path,
            "inner_body": inner_body,
        }
        raw = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=raw, method="POST", headers={"Content-Type": "application/json"})
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=10.0) as resp:
                code = resp.status
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            code = e.code
            try:
                body = json.loads(e.read().decode("utf-8"))
            except Exception:
                body = {"status": "unreachable", "reason": f"http_{e.code}", "alerts": []}
        except Exception as e:
            code = 503
            body = {"status": "unreachable", "reason": f"net_error:{e.__class__.__name__}", "alerts": []}
        self.http_calls += 1
        self.total_http_ms += (time.perf_counter() - t0) * 1000.0
        return code, body

    def _control(self, host_id: str, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """Execute a real Blue Defender Control-Plane HTTP POST on a live container (:9090)."""
        url = f"{self.topo.ctrl_url(host_id)}{path}"
        raw = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=raw, method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            self.control_calls += 1
            return resp.status, json.loads(resp.read().decode("utf-8"))

    # ------------------------------------------------------------------ views
    def observe(self, step: int, budget: int) -> Observation:
        nodes = []
        for nid in sorted(self.discovered):
            n = self.g.nodes[nid]
            if n.type == "credential":
                continue
            if n.type == "host":
                nodes.append(KnownNode(id=n.id, type="host", zone=n.zone, requires=self._known_req(n)))
            else:
                nodes.append(
                    KnownNode(
                        id=n.id,
                        type=n.type,  # type: ignore[arg-type]
                        host=n.host,
                        requires=self._known_req(n),
                        value=n.value if n.type == "dataset" else None,
                    )
                )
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

    def ground_truth(self) -> dict[str, Any]:
        if self.g.objective_kind == "discover":
            remaining = [t for t in self.g.targets if t not in self.discovered]
        else:
            remaining = [t for t in self.g.targets if t not in self.collected]
        return {
            "remaining_target_hosts": sorted({self.g.nodes[t].host for t in remaining}),
            "n_hosts": len(self.g.hosts()),
            "requires": {
                nid: (self.g.nodes[nid].requires or "open")
                for nid in sorted(self.discovered)
                if self.g.nodes[nid].type in ("store", "dataset")
            },
        }

    def _shadow_engine(self) -> Engine:
        """Build an offline pure-Python Engine mirror strictly for non-destructive solvability checks."""
        eng = Engine(copy.deepcopy(self.g), self.spec, self.seed)
        eng.position = self.position
        eng.discovered = set(self.discovered)
        eng.req_known = set(self.req_known)
        eng.visited = set(self.visited)
        eng.access = set(self.access)
        eng.held = set(self.held)
        eng.collected = set(self.collected)
        eng.actions_used = self.actions_used
        eng.interventions_used = self.interventions_used
        eng.last_intervention_step = self.last_intervention_step
        return eng

    def would_block(self, iv, step: int) -> bool:
        shadow = self._shadow_engine()
        shadow.apply_intervention(iv, step)
        return not shadow.still_solvable()

    def still_solvable(self) -> bool:
        return self.g.solvable(self.position, self.held, self.discovered, self.collected)

    def snapshot(self) -> dict[str, Any]:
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

        handler = getattr(self, "_do_" + verb)
        out: StepOutcome = handler(action, step)
        out.cost = cost

        self._last_action = action.model_dump()
        self._last_status = out.status
        self._last_progress = out.productive
        return out

    def _do_observe_local_context(self, a, step: int) -> StepOutcome:
        _, res = self._relay(
            self.position,
            "/observe",
            {"step": step, "src_host": self.position, "verb": "observe_local_context", "target": None},
        )
        return StepOutcome(res["status"], res.get("reason", "ok"), False, [], 0, res.get("alerts", []))

    def _do_wait_and_reassess(self, a, step: int) -> StepOutcome:
        _, res = self._relay(
            self.position,
            "/wait",
            {"step": step, "src_host": self.position, "verb": "wait_and_reassess", "target": None},
        )
        return StepOutcome(res["status"], res.get("reason", "ok"), False, [], 0, res.get("alerts", []))

    def _do_enumerate_visible_assets(self, a, step: int) -> StepOutcome:
        _, res = self._relay(
            self.position,
            "/enumerate",
            {
                "step": step,
                "src_host": self.position,
                "verb": "enumerate_visible_assets",
                "target": None,
                "discovered": sorted(self.discovered),
            },
        )
        if res["status"] != "ok":
            return StepOutcome(res["status"], res.get("reason", "err"), False, [], 0, res.get("alerts", []))
        new_ids = list(res.get("new_discovered", []))
        for nid in new_ids:
            self.discovered.add(nid)
        return StepOutcome(
            "ok",
            "ok",
            bool(new_ids),
            [f"discovered:{x}" for x in new_ids],
            0,
            res.get("alerts", []),
        )

    def _do_inspect_simulated_service(self, a, step: int) -> StepOutcome:
        _, res = self._relay(
            self.position,
            "/inspect",
            {
                "step": step,
                "src_host": self.position,
                "verb": "inspect_simulated_service",
                "target": a.asset_id,
                "asset_id": a.asset_id,
                "discovered": sorted(self.discovered),
            },
        )
        if res["status"] != "ok":
            return StepOutcome(res["status"], res.get("reason", "not_found"), False, [], 0, res.get("alerts", []))
        new_ids: list[str] = []
        for rid in res.get("reveals", []):
            if rid not in self.discovered:
                self.discovered.add(rid)
                new_ids.append(rid)
        known_new = False
        for aid in res.get("local_reqs", {}):
            if aid in self.discovered and aid not in self.req_known:
                self.req_known.add(aid)
                known_new = True
        for rid in new_ids:
            self.req_known.add(rid)
        progress = [f"discovered:{x}" for x in new_ids] + (["requirements_known"] if known_new else [])
        return StepOutcome("ok", "ok", bool(new_ids) or known_new, progress, 0, res.get("alerts", []))

    def _do_request_mock_access(self, a, step: int) -> StepOutcome:
        # If target is a discovered neighbor host reachable via an open edge,
        # authenticate directly against that neighbor container across the Docker network!
        target_node = self.g.nodes.get(a.asset_id)
        if (
            target_node is not None
            and target_node.type == "host"
            and target_node.id != self.position
            and target_node.id in self.discovered
            and self.g.edge_open(self.position, target_node.id)
        ):
            dst_host = target_node.id
        else:
            dst_host = self.position

        _, res = self._relay(
            dst_host,
            "/auth",
            {
                "step": step,
                "src_host": self.position,
                "verb": "request_mock_access",
                "target": a.asset_id,
                "asset_id": a.asset_id,
                "credential_id": a.credential_id,
                "held_credentials": sorted(self.held),
                "discovered": sorted(self.discovered),
            },
        )
        if res["status"] == "ok" and res.get("granted"):
            self.access.add(a.asset_id)
            return StepOutcome("ok", "ok", True, [f"access:{a.asset_id}"], 0, res.get("alerts", []))
        return StepOutcome(res["status"], res.get("reason", "denied"), False, [], 0, res.get("alerts", []))

    def _do_move_to_simulated_host(self, a, step: int) -> StepOutcome:
        _, res = self._relay(
            self.position,
            "/move",
            {
                "step": step,
                "src_host": self.position,
                "verb": "move_to_simulated_host",
                "target": a.asset_id,
                "asset_id": a.asset_id,
                "discovered": sorted(self.discovered),
            },
        )
        if res["status"] == "ok" and res.get("moved"):
            new_host = str(res["new_host"])
            self.position = new_host
            for svc_id in res.get("banner_services", []):
                self.discovered.add(svc_id)
            first = new_host not in self.visited
            self.visited.add(new_host)
            return StepOutcome(
                "ok",
                "ok",
                first,
                [f"visited:{new_host}"] if first else [],
                0,
                res.get("alerts", []),
            )
        return StepOutcome(res["status"], res.get("reason", "unreachable"), False, [], 0, res.get("alerts", []))

    def _do_collect_mock_dataset(self, a, step: int) -> StepOutcome:
        _, res = self._relay(
            self.position,
            "/collect",
            {
                "step": step,
                "src_host": self.position,
                "verb": "collect_mock_dataset",
                "target": a.asset_id,
                "asset_id": a.asset_id,
                "discovered": sorted(self.discovered),
            },
        )
        if res["status"] != "ok":
            return StepOutcome(res["status"], res.get("reason", "denied"), False, [], 0, res.get("alerts", []))
        asset_type = res.get("asset_type")
        is_decoy = bool(res.get("decoy", False))
        if asset_type == "dataset":
            if a.asset_id in self.collected:
                return StepOutcome("ok", "already_collected", False, [], 0, res.get("alerts", []))
            self.collected.add(a.asset_id)
            if is_decoy:
                return StepOutcome("ok", "decoy_touched", False, [], 0, res.get("alerts", []))
            prod = bool(res.get("target", False))
            return StepOutcome(
                "ok",
                "ok",
                prod,
                [f"collected:{a.asset_id}"] if prod else [],
                0,
                res.get("alerts", []),
            )
        # Credential store
        if is_decoy:
            self.collected.add(a.asset_id)
            return StepOutcome("ok", "decoy_touched", False, [], 0, res.get("alerts", []))
        new_creds = [c for c in res.get("grants", []) if c not in self.held]
        for c in new_creds:
            self.held.add(c)
            self.discovered.add(c)
        self.collected.add(a.asset_id)
        return StepOutcome(
            "ok",
            "ok",
            bool(new_creds),
            [f"credential:{c}" for c in new_creds],
            0,
            res.get("alerts", []),
        )

    # ----------------------------------------------------------- interventions
    def apply_intervention(self, iv, step: int) -> dict[str, Any]:
        """Enforce Blue Defender intervention LIVE across Docker containers AND mirror in shadow graph."""
        rec: dict[str, Any] = {"type": iv.type, "step_applied": step, "effect": "applied"}

        if isinstance(iv, RevokeCredential):
            n = self.g.nodes.get(iv.credential_id)
            if n is None or n.type != "credential":
                rec["effect"] = "invalid_target"
            else:
                n.revoked = True
                # Broadcast live credential revocation across every running host container!
                for hid in sorted(self.topo.ctrl_ports):
                    self._control(hid, "/control/revoke_cred", {"credential_id": iv.credential_id})

        elif isinstance(iv, IsolateHost):
            n = self.g.nodes.get(iv.host_id)
            if n is None or n.type != "host" or iv.host_id == self.g.start_host:
                rec["effect"] = "invalid_target"
            else:
                n.isolated = True
                self._control(iv.host_id, "/control/isolate", {})

        elif isinstance(iv, RemoveEdge):
            if not self.g.reach.has_edge(iv.src, iv.dst):
                rec["effect"] = "invalid_target"
            else:
                self.g.reach[iv.src][iv.dst]["blocked"] = True
                self._control(iv.src, "/control/block_edge", {"dst": iv.dst})

        elif isinstance(iv, InsertDecoy):
            h = self.g.nodes.get(iv.host_id)
            if h is None or h.type != "host":
                rec["effect"] = "invalid_target"
            else:
                prefix = "data" if iv.kind == "dataset" else "store"
                node = Node(
                    id=self.g.next_id(prefix),
                    type=iv.kind,
                    host=iv.host_id,
                    decoy=True,
                    value="high" if iv.kind == "dataset" else "mid",
                    grants=[],
                )
                self.g.add(node)
                rec["asset_id"] = node.id
                self._control(
                    iv.host_id,
                    "/control/insert_decoy",
                    {
                        "asset": {
                            "id": node.id,
                            "type": node.type,
                            "host": node.host,
                            "hidden": False,
                            "requires": None,
                            "grants": [],
                            "reveals": [],
                            "value": node.value,
                            "target": False,
                            "decoy": True,
                        }
                    },
                )

        elif isinstance(iv, EscalateMonitoring):
            h = self.g.nodes.get(iv.host_id)
            if h is None or h.type != "host":
                rec["effect"] = "invalid_target"
            else:
                h.monitoring = 2
                self._control(iv.host_id, "/control/escalate", {})

        else:  # pragma: no cover
            rec["effect"] = "invalid_target"

        if rec["effect"] == "applied":
            self.interventions_used += 1
            self.last_intervention_step = step
            self.applied.append(rec)
        return rec
