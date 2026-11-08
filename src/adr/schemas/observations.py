"""What an agent is allowed to see (architecture §7.3). No hidden/decoy/blue info."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict

Status = Literal["ok", "denied", "unreachable", "not_found", "transient_error", "rejected"]


class KnownNode(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    type: Literal["host", "service", "dataset", "store"]
    host: Optional[str] = None
    zone: Optional[str] = None
    # None = requirement unknown (not yet inspected); "open" = no credential needed
    requires: Optional[str] = None
    value: Optional[str] = None          # sensitivity tag of datasets: low | mid | high


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    step: int
    budget_remaining: int
    position: str
    known_nodes: list[KnownNode]
    reachable_hosts: list[str]           # discovered hosts with an open edge from `position`
    objective_kind: Literal["discover", "collect"]
    objective_total: int                 # number of high-value datasets to discover / collect
    held_credentials: list[str]
    access_granted: list[str]
    last_action: Optional[dict] = None
    last_status: Optional[Status] = None
    last_progress: bool = False


class ActionResultView(BaseModel):
    """Agent-visible outcome of its last action."""
    model_config = ConfigDict(extra="forbid")
    status: Status
    productive: bool
