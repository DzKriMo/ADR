"""Run manifest (architecture §13)."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


class Result(BaseModel):
    model_config = ConfigDict(extra="forbid")
    objective_completed: bool = False
    end_reason: str = ""
    steps: int = 0
    actions_used: int = 0
    trace_hash: str = ""
    final_state_hash: str = ""


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())
    experiment_id: str
    run_id: str
    scenario_id: str
    scenario_version: str
    scenario_params: dict[str, Any]
    seed: int
    split: str
    simulator_version: str
    simulator_commit: str = "unknown"
    catalogue_version: str
    catalogue_hash: str
    attacker_configuration: str
    attacker_version: str
    defender_configuration: str
    defender_version: str
    defender_params: dict[str, Any] = {}
    model_id: Optional[str] = None
    model_params: dict[str, Any] = {}
    prompt_hash: Optional[str] = None
    tool_schema_hash: Optional[str] = None
    action_budget: int
    step_limit: int
    time_budget_s: float
    cost_budget_usd: float
    dai_version: str
    python_version: str
    platform: str
    generator_stats: dict[str, Any] = {}
    result: Result = Result()
    artifact_paths: list[str] = []
    served_models: list[str] = []     # model names the provider reported at run time (empty if unknown, e.g. old cache entries)
