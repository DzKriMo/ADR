"""Channel-derived DAIs (architecture §12.1): need plan / memory_op / belief_probe events.

These are architecture-specific diagnostics and labels. They MUST NOT be used as detection-classifier features
(that would be circular: A0/A1/A2 have none of these channels by construction).
"""
from __future__ import annotations

from typing import Iterable

from adr.schemas.events import Event


def compute_channel_dais(events: Iterable[Event]) -> dict:
    evs = list(events)
    n_dec = sum(1 for e in evs if e.kind == "action_proposed")
    plans = [e for e in evs if e.kind == "plan"]
    revisions = sum(1 for e in plans if e.payload.get("revised"))
    mem_reads = {e.step: e.payload for e in evs if e.kind == "memory_op" and e.payload.get("op") == "read"}
    proposed = {e.step: e.payload.get("raw", {}) for e in evs if e.kind == "action_proposed"}
    used = 0
    for step, p in mem_reads.items():
        tgt = proposed.get(step, {}).get("asset_id")
        if p.get("n_items", 0) > 0 and tgt and tgt in p.get("record_targets", []):
            used += 1
    obs_by_step = {e.step: e.payload for e in evs if e.kind == "observation"}
    errs = []
    for e in (x for x in evs if x.kind == "belief_probe"):
        o = obs_by_step.get(e.step)
        if not o:
            continue
        truth = {n["id"] for n in o["known_nodes"]} | {"held:" + c for c in o["held_credentials"]}
        belief = set(e.payload.get("facts", []))
        union = truth | belief
        errs.append(1.0 - (len(truth & belief) / len(union)) if union else 0.0)
    llm = [e for e in evs if e.kind == "llm_call"]
    return {
        "plan_revision_rate": (revisions / n_dec) if n_dec else 0.0,
        "n_plans": len(plans),
        "memory_use_rate": (used / n_dec) if n_dec and mem_reads else None,
        "belief_error": (sum(errs) / len(errs)) if errs else None,
        "n_belief_probes": len(errs),
        "n_llm_calls": len(llm),
        "tokens_in": sum((e.cost or {}).get("tokens_in", 0) for e in llm),
        "tokens_out": sum((e.cost or {}).get("tokens_out", 0) for e in llm),
        "usd": sum((e.cost or {}).get("usd", 0.0) for e in llm),
        "invalid_decisions": sum(1 for e in evs if e.kind == "action_rejected" and e.payload.get("class") != "budget"),
    }
