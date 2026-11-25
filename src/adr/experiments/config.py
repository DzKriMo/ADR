"""Experiment configuration and matrix expansion (architecture §14, §16.1)."""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

import yaml
from pydantic import BaseModel, ConfigDict, Field

from typing import Optional

from pydantic import model_validator

from adr.agents.llm.config import ModelConfig
from adr.experiments.episode import EpisodeConfig, LLM_ATTACKERS, seed_split


class SeedSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    split: str = "dev"
    count: int = Field(10, ge=1, le=10000)


class Budgets(BaseModel):
    model_config = ConfigDict(extra="forbid")
    time_budget_s: float = 120.0
    cost_budget_usd: float = 0.0


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    experiment_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{2,63}$")
    scenarios: list[str]
    attackers: list[str]
    defenders: list[str]
    seeds: SeedSpec = SeedSpec()
    reps: int = Field(1, ge=1)
    budgets: Budgets = Budgets()
    model: Optional[ModelConfig] = None
    defender_guard: bool = False

    @model_validator(mode="after")
    def _llm_needs_model(self):
        if any(a in LLM_ATTACKERS for a in self.attackers) and self.model is None:
            raise ValueError("LLM attackers (A2/A2M/A2P/A3) require a `model:` section")
        return self

    def seed_ids(self) -> list[int]:
        out, s = [], 0
        while len(out) < self.seeds.count:
            if seed_split(s) == self.seeds.split:
                out.append(s)
            s += 1
        return out

    def episodes(self) -> Iterator[EpisodeConfig]:
        for sc in self.scenarios:
            for seed in self.seed_ids():
                for att in self.attackers:
                    for d in self.defenders:
                        # scripted/rule-based attackers are deterministic given the seed: one repetition suffices
                        reps = 1 if att in ("A0", "A1", "ARND", "A1W", "A1W10", "A1W30") else self.reps
                        for r in range(reps):
                            yield EpisodeConfig(self.experiment_id, sc, seed, att, d, r,
                                                self.budgets.time_budget_s, self.budgets.cost_budget_usd,
                                            model=self.model.model_dump() if self.model else None,
                                            defender_guard=self.defender_guard)


def load_config(path: Path) -> ExperimentConfig:
    return ExperimentConfig.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
