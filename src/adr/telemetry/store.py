"""Append-only event writer (architecture §11)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from adr.schemas.events import Event
from adr.telemetry.chain import genesis, next_chain


class EventStore:
    """In-memory when path is None (tests); otherwise append-only JSONL."""

    def __init__(self, run_id: str, experiment_id: str, scenario_id: str, seed: int,
                 path: Optional[Path] = None) -> None:
        self.run_id, self.experiment_id, self.scenario_id, self.seed = run_id, experiment_id, scenario_id, seed
        self.events: list[Event] = []
        self._prev = genesis(run_id)
        self._fh = None
        self.path = path
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                raise FileExistsError(f"refusing to overwrite existing log {path}")
            self._fh = open(path, "a", encoding="utf-8")

    def emit(self, *, step: int, actor: str, kind: str, payload: dict | None = None,
             policy_id: str = "", policy_version: str = "",
             latency_ms: float | None = None, cost: dict | None = None) -> Event:
        ev = Event(event_id=len(self.events), run_id=self.run_id, experiment_id=self.experiment_id,
                   scenario_id=self.scenario_id, seed=self.seed, step=step, actor=actor,  # type: ignore[arg-type]
                   policy_id=policy_id, policy_version=policy_version, kind=kind,  # type: ignore[arg-type]
                   payload=payload or {}, latency_ms=latency_ms, cost=cost)
        ev.chain = next_chain(self._prev, ev.hashed_body())
        self._prev = ev.chain
        self.events.append(ev)
        if self._fh:
            self._fh.write(json.dumps(ev.model_dump(), sort_keys=True) + "\n")
        return ev

    @property
    def trace_hash(self) -> str:
        return self._prev

    def close(self) -> None:
        if self._fh:
            self._fh.flush()
            self._fh.close()
            self._fh = None
