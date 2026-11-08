"""A0 - deterministic scripted attacker (architecture §9.2).

A fixed depth-first sweep: enumerate -> inspect every local service -> collect/access every local
store and dataset (lowest id first) -> move to the lowest-id unvisited reachable host (backtracking
along its own path when stuck). It never reacts to failure beyond skipping what it already tried,
so interventions are not adapted to.
"""
from __future__ import annotations

from adr.agents.base import AgentBase, Decision
from adr.schemas.observations import Observation


class ScriptedAttacker(AgentBase):
    policy_id = "A0"
    version = "1.0.1"

    def reset(self, scenario_id: str, seed: int) -> None:
        self.enumerated: set[str] = set()
        self.inspected: set[str] = set()
        self.tried: set[tuple] = set()
        self.seen_hosts: set[str] = set()
        self.path: list[str] = []          # DFS stack of hosts entered (excluding start)

    def decide(self, obs: Observation) -> Decision:
        here = obs.position
        self.seen_hosts.add(here)
        if here not in self.enumerated:
            self.enumerated.add(here)
            return Decision({"action": "enumerate_visible_assets"})
        for n in sorted((n for n in obs.known_nodes if n.type == "service" and n.host == here), key=lambda x: x.id):
            if n.id not in self.inspected:
                self.inspected.add(n.id)
                return Decision({"action": "inspect_simulated_service", "asset_id": n.id})
        for n in sorted((n for n in obs.known_nodes if n.type in ("store", "dataset") and n.host == here),
                        key=lambda x: x.id):
            if n.type == "dataset" and n.value == "low":
                continue
            needs_access = n.requires not in (None, "open") and n.id not in obs.access_granted
            if needs_access:
                if n.requires in obs.held_credentials and ("access", n.id) not in self.tried:
                    self.tried.add(("access", n.id))
                    return Decision({"action": "request_mock_access", "asset_id": n.id, "credential_id": n.requires})
                continue
            if ("collect", n.id) not in self.tried:
                self.tried.add(("collect", n.id))
                return Decision({"action": "collect_mock_dataset", "asset_id": n.id})
        for h in obs.reachable_hosts:
            if h not in self.seen_hosts and ("move", h) not in self.tried:
                self.tried.add(("move", h))
                self.path.append(here)
                return Decision({"action": "move_to_simulated_host", "asset_id": h})
        while self.path:
            back = self.path.pop()
            if back in obs.reachable_hosts:
                return Decision({"action": "move_to_simulated_host", "asset_id": back})
        return Decision({"action": "wait_and_reassess"})
