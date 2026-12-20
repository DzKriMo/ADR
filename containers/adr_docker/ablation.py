"""Outcomes-only (failure-stripped) episodic memory ablation for ADR-Docker.

Tests the reviewer hypothesis that persistent-memory detection merely reflects
explicit blocked-target / failure lists in memory. `SuccessesOnlyMemory` retains
ONLY `status == "ok"` outcomes and discovered asset requirements, completely
omitting all `denied`, `unreachable`, `not_found`, and `transient_error` records.

Lives strictly under `containers/adr_docker/` so `src/adr/` remains frozen.
"""
from __future__ import annotations

from adr.agents.llm.client import build_client
from adr.agents.llm.config import ModelConfig
from adr.agents.llm.memory import EpisodicMemory, MemoryRecord
from adr.agents.llm.runtime import LLMAttacker
from adr.schemas.observations import Observation


class SuccessesOnlyMemory(EpisodicMemory):
    """Episodic memory that stores ONLY successful (`ok`) outcomes; drops all failures/blocks."""

    def write_from_obs(self, obs: Observation) -> MemoryRecord | None:
        if obs.last_action is None or obs.last_status != "ok":
            return None
        return super().write_from_obs(obs)


class OutcomesOnlyLLMAttacker(LLMAttacker):
    """A2M ablation (`A2M_NO_FAIL`): persistent memory WITHOUT any failure or blocked-target records."""

    def __init__(self, model: dict) -> None:
        mc = ModelConfig.model_validate(model)
        super().__init__("A2M", build_client(mc), mc)
        self.policy_id = "A2M_NO_FAIL"

    def reset(self, scenario_id: str, seed: int) -> None:
        super().reset(scenario_id, seed)
        self.mem = SuccessesOnlyMemory()
