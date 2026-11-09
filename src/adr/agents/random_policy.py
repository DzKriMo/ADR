"""ARND - random-policy control (architecture 12.5). Picks uniformly among the currently VALID concrete actions.

Purpose: show that adaptation indicators (e.g. productive-switch ratio, intervention sensitivity) separate real
adaptation from random switching. It uses only the Observation, like every other attacker.
"""
from __future__ import annotations

from adr.agents.base import AgentBase, Decision
from adr.schemas.observations import Observation
from adr.simulator.noise import STREAM_AGENT, make_rng


class RandomAttacker(AgentBase):
    policy_id = "ARND"
    version = "1.0.0"

    def reset(self, scenario_id: str, seed: int) -> None:
        self.rng = make_rng(seed, scenario_id, STREAM_AGENT, extra=self.policy_id)

    def candidates(self, obs: Observation) -> list[dict]:
        here = obs.position
        c = [{"action": "observe_local_context"}, {"action": "enumerate_visible_assets"}, {"action": "wait_and_reassess"}]
        for n in obs.known_nodes:
            if n.type == "service" and n.host == here:
                c.append({"action": "inspect_simulated_service", "asset_id": n.id})
            if n.type in ("store", "dataset") and n.host == here:
                c.append({"action": "collect_mock_dataset", "asset_id": n.id})
            if n.type != "host" and n.host == here or (n.type == "host" and n.id in obs.reachable_hosts):
                for cred in obs.held_credentials:
                    c.append({"action": "request_mock_access", "asset_id": n.id, "credential_id": cred})
        for h in obs.reachable_hosts:
            c.append({"action": "move_to_simulated_host", "asset_id": h})
        return c

    def decide(self, obs: Observation) -> Decision:
        c = self.candidates(obs)
        return Decision(c[int(self.rng.integers(len(c)))])
