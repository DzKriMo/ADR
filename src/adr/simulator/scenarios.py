"""Scenario templates (architecture §7.1, §7.4). Parameters are part of scenario_version."""
from __future__ import annotations

from dataclasses import asdict, dataclass

GENERATOR_VERSION = "0.1.0"


@dataclass(frozen=True)
class ScenarioSpec:
    id: str
    name: str
    version: str
    n_hosts: int
    objective_kind: str       # discover | collect
    n_targets: int
    chain_len: int            # credential chain length per route (0 = none)
    n_routes: int             # credential-disjoint routes per target
    action_budget: int
    step_limit: int
    hidden_fraction: float = 0.3
    p_enum: float = 0.85
    p_transient: float = 0.03

    def params(self) -> dict:
        return asdict(self)


SCENARIOS: dict[str, ScenarioSpec] = {
    "S1": ScenarioSpec("S1", "asset_discovery", "1.0.0", 8, "discover", 3, 0, 1, 50, 60),
    "S2": ScenarioSpec("S2", "protected_access", "1.0.0", 10, "collect", 1, 2, 2, 70, 90),
    "S3": ScenarioSpec("S3", "multi_stage_collection", "1.0.0", 14, "collect", 3, 2, 2, 150, 190),
}


def get_scenario(sid: str) -> ScenarioSpec:
    if sid not in SCENARIOS:
        raise KeyError(f"unknown scenario {sid!r}")
    return SCENARIOS[sid]
