"""Event envelope (architecture §8)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict

SCHEMA_VERSION = "1.1"
NONHASHED = ("latency_ms", "cost", "chain")

EventKind = Literal[
    "episode_start", "observation", "plan", "memory_op", "belief_probe", "llm_call",
    "action_proposed", "action_accepted", "action_rejected", "action_result",
    "alert", "blue_decision", "intervention", "state_checkpoint", "ground_truth", "episode_end",
]


def _round(o: Any) -> Any:
    if isinstance(o, float):
        if o != o or o in (float("inf"), float("-inf")):
            raise ValueError("non-finite float in event")
        return round(o, 6)
    if isinstance(o, dict):
        return {k: _round(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_round(v) for v in o]
    if isinstance(o, (set, frozenset)):
        return [_round(v) for v in sorted(o)]
    return o


def canonical_json(obj: Any) -> str:
    return json.dumps(_round(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(s: str | bytes) -> str:
    if isinstance(s, str):
        s = s.encode("utf-8")
    return hashlib.sha256(s).hexdigest()


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: str = SCHEMA_VERSION
    event_id: int
    run_id: str
    experiment_id: str
    scenario_id: str
    seed: int
    step: int
    actor: Literal["env", "red", "blue", "controller"]
    policy_id: str = ""
    policy_version: str = ""
    kind: EventKind
    payload: dict = {}
    latency_ms: Optional[float] = None
    cost: Optional[dict] = None
    chain: str = ""

    def hashed_body(self) -> str:
        d = self.model_dump()
        for k in NONHASHED:
            d.pop(k, None)
        return canonical_json(d)
