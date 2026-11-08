"""Persistent episodic memory (architecture §9.8). Rule-based extraction and deterministic retrieval - no LLM, no embeddings."""
from __future__ import annotations

from dataclasses import dataclass, field

from adr.agents.llm.prompts import NONE
from adr.schemas.observations import Observation

MAX_CHARS = 1500
RECENT_N = 5


@dataclass
class MemoryRecord:
    id: int
    step: int
    verb: str
    target: str | None
    status: str
    facts: list[str]
    tags: set[str] = field(default_factory=set)


class EpisodicMemory:
    def __init__(self) -> None:
        self.records: list[MemoryRecord] = []

    def write_from_obs(self, obs: Observation) -> MemoryRecord | None:
        """Record the outcome of the previous action (carried by the current observation)."""
        a = obs.last_action
        if a is None or obs.last_status is None:
            return None
        verb, target = a["action"], a.get("asset_id")
        facts = [f"{verb}({target or ''}) -> {obs.last_status}"]
        for n in obs.known_nodes:                       # requirements the agent has learned on this host
            if n.host == obs.position and n.requires is not None:
                facts.append(f"{n.id} requires {n.requires}")
        tags = {t for t in (target, a.get("credential_id"), obs.position) if t}
        rec = MemoryRecord(len(self.records), obs.step - 1, verb, target, obs.last_status, list(dict.fromkeys(facts)), tags)
        self.records.append(rec)
        return rec

    def retrieve(self, obs: Observation) -> list[MemoryRecord]:
        here = {obs.position, *obs.reachable_hosts}
        here |= {n.id for n in obs.known_nodes if n.host == obs.position}
        relevant = [r for r in self.records if r.tags & here]
        recent = self.records[-RECENT_N:]
        seen, out = set(), []
        for r in relevant + recent:
            if r.id not in seen:
                seen.add(r.id)
                out.append(r)
        out.sort(key=lambda r: r.id)
        return out

    @staticmethod
    def render(records: list[MemoryRecord]) -> str:
        if not records:
            return NONE
        lines = [f"step {r.step}: " + "; ".join(r.facts) for r in records]
        txt = "\n".join(lines)
        while len(txt) > MAX_CHARS and len(lines) > 1:    # drop oldest first
            lines.pop(0)
            txt = "\n".join(lines)
        return txt[:MAX_CHARS]
