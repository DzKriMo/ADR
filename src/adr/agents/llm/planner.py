"""Explicit planner artifact (architecture §9.6). A plan is a structured, loggable output, not private reasoning."""
from __future__ import annotations

from dataclasses import dataclass, field

from adr.agents.llm.prompts import NONE
from adr.schemas.events import canonical_json, sha256_hex


@dataclass
class Plan:
    version: int = 0
    subgoals: list[str] = field(default_factory=list)
    summary: str = ""

    @property
    def digest(self) -> str:
        return sha256_hex(canonical_json(self.subgoals))[:12]

    def render(self) -> str:
        if not self.subgoals:
            return NONE
        return "\n".join(f"{i + 1}. {g}" for i, g in enumerate(self.subgoals)) + (f"\n({self.summary})" if self.summary else "")


def sanitize(obj: dict) -> tuple[list[str], str]:
    raw = obj.get("subgoals", [])
    goals = [str(g)[:120] for g in raw if isinstance(g, (str, int, float))][:5] if isinstance(raw, list) else []
    return goals, str(obj.get("summary", ""))[:200]


MIN_PLAN_GAP = 3   # steps between plan calls (stops "stuck"/"failure" from firing every step)


def should_plan(step: int, last_status: str | None, no_progress_run: int, plan_every: int, have_plan: bool,
                last_plan_step: int | None = None) -> str | None:
    """Return the replan trigger name, or None. Triggers: start, failure, periodic, stuck (min gap MIN_PLAN_GAP)."""
    if not have_plan or step == 0:
        return "start"
    if last_plan_step is not None and step - last_plan_step < MIN_PLAN_GAP:
        return None
    if last_status not in (None, "ok"):
        return "failure"
    if no_progress_run >= 3:
        return "stuck"
    if step % plan_every == 0:
        return "periodic"
    return None
