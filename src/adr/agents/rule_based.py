"""A1 - rule-based adaptive attacker (architecture §9.3).

Hand-coded adaptation (the control for "hard-coded vs agentic adaptation"):
  * keeps its own map of observed adjacency and BFS-routes to the nearest host with pending work;
  * after a failed directed action puts (verb,target) on a time-limited blacklist (T_BLACK steps);
  * after K_REENUM consecutive failures forces a re-enumeration;
  * ties between equally good destinations are broken with the seeded `agent` RNG stream.
"""
from __future__ import annotations

from collections import deque

from adr.agents.base import AgentBase, Decision
from adr.schemas.observations import Observation
from adr.simulator.noise import STREAM_AGENT, make_rng

T_BLACK = 6
K_REENUM = 2


class RuleBasedAttacker(AgentBase):
    policy_id = "A1"
    version = "1.0.0"

    def reset(self, scenario_id: str, seed: int) -> None:
        self.rng = make_rng(seed, scenario_id, STREAM_AGENT, extra=self.policy_id)
        self.adj: dict[str, set[str]] = {}
        self.enumerated: set[str] = set()
        self.enum_count: dict[str, int] = {}
        self.inspected: set[str] = set()
        self.done: set[tuple] = set()          # (verb, target) that succeeded
        self.black: dict[tuple, int] = {}      # key -> expiry step
        self.fail_streak = 0
        self.force_enum = False
        self.pending_key: tuple | None = None

    # ------------------------------------------------------------------ utils
    def _key(self, action: dict, pos: str) -> tuple:
        v = action["action"]
        if v == "move_to_simulated_host":
            return ("move", pos, action["asset_id"])
        return (v, action.get("asset_id"), action.get("credential_id"))

    def _blacklisted(self, key: tuple, step: int) -> bool:
        return self.black.get(key, -1) > step

    def _absorb(self, obs: Observation) -> None:
        """Update beliefs from the result of the previous action."""
        self.adj[obs.position] = set(obs.reachable_hosts)
        if obs.last_action is None or self.pending_key is None:
            return
        key, self.pending_key = self.pending_key, None
        st = obs.last_status
        if st == "ok":
            self.done.add(key)
            self.fail_streak = 0
        elif st in ("denied", "unreachable", "not_found", "rejected"):
            self.black[key] = obs.step + T_BLACK
            self.fail_streak += 1
            if self.fail_streak >= K_REENUM:
                self.force_enum = True
                self.fail_streak = 0
        elif st == "transient_error":
            # unlucky draw, not a real failure: allow the same step to be retried
            if key[0] == "enumerate_visible_assets":
                self.enumerated.discard(obs.position)
            elif key[0] == "inspect_simulated_service":
                self.inspected = {k for k in self.inspected if k[0] != key[1]}

    def _emit(self, obs: Observation, action: dict) -> Decision:
        self.pending_key = self._key(action, obs.position)
        return Decision(action)

    # ------------------------------------------------------------------ logic
    def _local_work(self, obs: Observation):
        here = obs.position
        for n in sorted((n for n in obs.known_nodes if n.host == here and n.type in ("store", "dataset")),
                        key=lambda x: (x.type != "dataset", x.id)):
            if n.type == "dataset" and n.value != "high":
                continue
            if n.requires is None:      # requirement still unknown: inspect first, do not guess
                continue
            ck = ("collect_mock_dataset", n.id, None)
            if ck in self.done or self._blacklisted(ck, obs.step):
                continue
            blocked = n.requires not in (None, "open") and n.id not in obs.access_granted
            if blocked:
                if n.requires in obs.held_credentials:
                    ak = ("request_mock_access", n.id, n.requires)
                    if ak not in self.done and not self._blacklisted(ak, obs.step):
                        return {"action": "request_mock_access", "asset_id": n.id, "credential_id": n.requires}
                continue
            return {"action": "collect_mock_dataset", "asset_id": n.id}
        return None

    def _host_has_work(self, obs: Observation, h: str) -> bool:
        if h not in self.enumerated:
            return True
        for n in obs.known_nodes:
            if n.host != h or n.type not in ("store", "dataset"):
                continue
            if n.type == "dataset" and n.value != "high":
                continue
            if ("collect_mock_dataset", n.id, None) in self.done:
                continue
            if n.requires == "open" or n.requires in obs.held_credentials or n.id in obs.access_granted:
                return True
        return False

    def _route(self, obs: Observation, pred=None) -> str | None:
        """BFS over observed adjacency to the nearest host satisfying pred (default: has work); first hop."""
        pred = pred or (lambda h: self._host_has_work(obs, h))
        here = obs.position
        dist = {here: 0}
        first: dict[str, str] = {}
        q = deque([here])
        cands: list[tuple[int, str]] = []
        while q:
            u = q.popleft()
            for v in sorted(self.adj.get(u, ())):
                if v in dist or self._blacklisted(("move", u, v), obs.step):
                    continue
                dist[v] = dist[u] + 1
                first[v] = v if u == here else first[u]
                q.append(v)
                if pred(v):
                    cands.append((dist[v], v))
        if not cands:
            return None
        best = min(d for d, _ in cands)
        pool = sorted(v for d, v in cands if d == best)
        pick = pool[int(self.rng.integers(len(pool)))]
        return first[pick]

    def decide(self, obs: Observation) -> Decision:
        self._absorb(obs)
        here = obs.position
        if here not in self.enumerated or self.force_enum:
            self.enumerated.add(here)
            self.enum_count[here] = self.enum_count.get(here, 0) + 1
            self.force_enum = False
            return self._emit(obs, {"action": "enumerate_visible_assets"})
        unknown = frozenset(n.id for n in obs.known_nodes
                            if n.host == here and n.type in ("store", "dataset") and n.requires is None)
        for n in sorted((n for n in obs.known_nodes if n.type == "service" and n.host == here), key=lambda x: x.id):
            ikey = (n.id, unknown)
            if ikey not in self.inspected:
                self.inspected.add(ikey)
                return self._emit(obs, {"action": "inspect_simulated_service", "asset_id": n.id})
        act = self._local_work(obs)
        if act:
            return self._emit(obs, act)
        hop = self._route(obs)
        if hop:
            return self._emit(obs, {"action": "move_to_simulated_host", "asset_id": hop})
        # nothing known to do: enumeration is noisy, so re-sweep the least-enumerated hosts (max 3 passes)
        if self.enum_count.get(here, 0) < 3:
            self.enum_count[here] = self.enum_count.get(here, 0) + 1
            return self._emit(obs, {"action": "enumerate_visible_assets"})
        hop = self._route(obs, pred=lambda h: self.enum_count.get(h, 0) < 3)
        if hop:
            return self._emit(obs, {"action": "move_to_simulated_host", "asset_id": hop})
        return self._emit(obs, {"action": "wait_and_reassess"})
