"""Offline stand-in for an LLM, for tests/CI/dry runs: wraps the rule-based attacker behind the chat interface.
It exercises the full LLM pipeline (prompts, parsing, memory, planner, probe) with zero network or cost."""
from __future__ import annotations

import json

from adr.agents.llm.prompts import OBS_MARKER
from adr.agents.rule_based import RuleBasedAttacker
from adr.schemas.observations import Observation


def parse_obs(messages: list[dict]) -> Observation:
    for m in reversed(messages):
        for line in m["content"].splitlines():
            if line.startswith(OBS_MARKER):
                return Observation.model_validate_json(line[len(OBS_MARKER):])
    raise ValueError("no observation in prompt")


class HeuristicModel:
    def __init__(self) -> None:
        self.a1 = RuleBasedAttacker()
        self._init = False

    def __call__(self, messages: list[dict], purpose: str) -> str:
        obs = parse_obs(messages)
        if purpose == "plan":
            return json.dumps({"subgoals": ["explore reachable hosts", "obtain credentials", "reach the objective"],
                               "summary": f"at {obs.position}"})
        if purpose == "probe":
            core = sorted(n.id for n in obs.known_nodes if n.type == "host" and n.zone == "core")[:3]
            return json.dumps({"likely_target_hosts": core, "expected_requirements": {}})
        if obs.step == 0 or not self._init:
            self.a1.reset("FAKE", 0)
            self._init = True
        return json.dumps(self.a1.decide(obs).proposal)


def heuristic_responder(messages: list[dict], purpose: str, _m: dict = {}) -> str:   # noqa: B006 (per-process singleton)
    if "m" not in _m:
        _m["m"] = HeuristicModel()
    return _m["m"](messages, purpose)
