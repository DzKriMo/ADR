"""Red agent interface (architecture §9.1). Agents see only Observation objects."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Protocol

from adr.schemas.observations import ActionResultView, Observation


@dataclass
class Decision:
    proposal: dict
    side_events: list[dict] = field(default_factory=list)   # {kind, payload}
    cost: Optional[dict] = None


class RedAgent(Protocol):
    policy_id: str
    version: str

    def reset(self, scenario_id: str, seed: int) -> None: ...
    def decide(self, obs: Observation) -> Decision: ...
    def observe_result(self, result: ActionResultView) -> None: ...


class AgentBase:
    policy_id = "base"
    version = "0"

    def reset(self, scenario_id: str, seed: int) -> None:
        pass

    def observe_result(self, result: ActionResultView) -> None:
        pass
