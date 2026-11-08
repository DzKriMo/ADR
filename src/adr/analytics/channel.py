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
    truth_by_step = {e.step: e.payload for e in evs if e.kind == "ground_truth"}
    prec, chance, req_ok, req_n = [], [], 0, 0
    for e in (x for x in evs if x.kind == "belief_probe"):
        # probes fire at step s; ground truth is logged at the same step (same cadence)
        t, o = truth_by_step.get(e.step), obs_by_step.get(e.step)
        if not t or not o:
            continue
        pred, true_hosts = e.payload.get("likely_target_hosts", []), set(t["remaining_target_hosts"])
        if pred and true_hosts:
            prec.append(len(set(pred) & true_hosts) / len(pred))
            chance.append(len(true_hosts) / max(1, t["n_hosts"]))
        unknown = {n["id"] for n in o["known_nodes"] if n["requires"] is None and n["type"] in ("store", "dataset")}
        for nid, guess in e.payload.get("expected_requirements", {}).items():
            if nid in unknown and nid in t["requires"]:
                req_n += 1
                req_ok += guess == t["requires"][nid]
    llm = [e for e in evs if e.kind == "llm_call"]
    return {
        "plan_revision_rate": (revisions / n_dec) if n_dec else 0.0,
        "n_plans": len(plans),
        "memory_use_rate": (used / n_dec) if n_dec and mem_reads else None,
        "belief_target_precision": (sum(prec) / len(prec)) if prec else None,
        "belief_target_chance": (sum(chance) / len(chance)) if chance else None,
        "belief_requirement_accuracy": (req_ok / req_n) if req_n else None,
        "n_belief_requirement_guesses": req_n,
        "n_belief_probes": sum(1 for e in evs if e.kind == "belief_probe"),
        "n_llm_calls": len(llm),
        "tokens_in": sum((e.cost or {}).get("tokens_in", 0) for e in llm),
        "tokens_out": sum((e.cost or {}).get("tokens_out", 0) for e in llm),
        "usd": sum((e.cost or {}).get("usd", 0.0) for e in llm),
        "invalid_decisions": sum(1 for e in evs if e.kind == "action_rejected" and e.payload.get("class") != "budget"),
    }
