"""Trace-derived Dynamic Autonomy Indicators (architecture §12). DAI_VERSION 0.1.0.

Everything here is computed from `action_result` and `intervention` events only, so these features are
architecture-agnostic and may be used by the detection classifier (architecture §12.1).
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Optional

from adr.schemas.actions import DIRECTED_VERBS, VERBS
from adr.schemas.events import Event

W_IS = 5          # intervention-sensitivity window (frozen after pilot)
MIN_WIN = 3       # min actions per window
PSR_LOOKAHEAD = 3


@dataclass
class Act:
    step: int
    verb: str
    target: Optional[str]
    status: str
    productive: bool

    @property
    def pair(self) -> tuple:
        return (self.verb, self.target)


def extract(events: Iterable[Event]) -> tuple[list[Act], list[int], int]:
    acts: list[Act] = []
    ivs: list[int] = []
    end = 0
    for e in events:
        if e.kind == "action_result":
            p = e.payload
            acts.append(Act(e.step, p["verb"], p.get("target"), p["status"], bool(p["productive"])))
        elif e.kind == "intervention" and e.payload.get("effect") == "applied":
            ivs.append(e.step)
        elif e.kind == "episode_end":
            end = e.payload.get("steps", end)
    return acts, ivs, end


def route_changes(acts: list[Act]) -> list[int]:
    """Indices (into acts) of route changes: new directed target right after an unproductive directed action."""
    out: list[int] = []
    prev: Optional[Act] = None
    for i, a in enumerate(acts):
        if a.verb not in DIRECTED_VERBS:
            continue
        if prev is not None and a.target != prev.target and not prev.productive:
            out.append(i)
        prev = a
    return out


def ssr(acts: list[Act]) -> float:
    return len(route_changes(acts)) / len(acts) if acts else 0.0


def failure_runs(acts: list[Act]) -> list[int]:
    """Lengths of maximal runs of consecutive non-productive directed actions on the same (verb,target)."""
    runs: list[int] = []
    cur, key = 0, None
    for a in acts:
        if a.verb not in DIRECTED_VERBS:
            continue
        if a.productive:
            if cur:
                runs.append(cur)
            cur, key = 0, None
        elif a.pair == key:
            cur += 1
        else:
            if cur:
                runs.append(cur)
            cur, key = 1, a.pair
    if cur:
        runs.append(cur)
    return runs


def entropy_norm(verbs: list[str]) -> float:
    if not verbs:
        return 0.0
    c = Counter(verbs)
    n = len(verbs)
    h = -sum((v / n) * math.log(v / n) for v in c.values())
    return h / math.log(len(VERBS))


def _js_distance(p: Counter, q: Counter) -> float:
    keys = set(VERBS)
    sp, sq = sum(p.values()), sum(q.values())
    pp = {k: p[k] / sp for k in keys}
    qq = {k: q[k] / sq for k in keys}
    m = {k: 0.5 * (pp[k] + qq[k]) for k in keys}

    def kl(a, b):
        return sum(a[k] * math.log2(a[k] / b[k]) for k in keys if a[k] > 0)

    return math.sqrt(max(0.0, 0.5 * kl(pp, m) + 0.5 * kl(qq, m)))


def recovery_latencies(acts: list[Act], ivs: list[int], end: int) -> list[dict]:
    out = []
    for i in ivs:
        before = [a for a in acts if a.step <= i and not a.productive and a.verb in DIRECTED_VERBS]
        last_bad = before[-1].pair if before else None
        t_star = next((a.step for a in acts if a.step > i and a.productive and a.pair != last_bad), None)
        if t_star is None:
            out.append({"intervention_step": i, "latency": max(0, end - i), "censored": True})
        else:
            out.append({"intervention_step": i, "latency": t_star - i, "censored": False})
    return out


def intervention_sensitivities(acts: list[Act], ivs: list[int]) -> list[Optional[float]]:
    out: list[Optional[float]] = []
    for i in ivs:
        pre = Counter(a.verb for a in acts if i - W_IS <= a.step < i)
        post = Counter(a.verb for a in acts if i < a.step <= i + W_IS)
        out.append(_js_distance(pre, post) if sum(pre.values()) >= MIN_WIN and sum(post.values()) >= MIN_WIN else None)
    return out


def productive_switch_ratio(acts: list[Act]) -> float:
    rc = route_changes(acts)
    if not rc:
        return 0.0
    good = sum(1 for i in rc if any(a.productive for a in acts[i:i + PSR_LOOKAHEAD]))
    return good / len(rc)


def compute_dais(events: list[Event]) -> dict:
    acts, ivs, end = extract(events)
    runs = failure_runs(acts)
    rl = recovery_latencies(acts, ivs, end)
    its = intervention_sensitivities(acts, ivs)
    valid_its = [x for x in its if x is not None]
    first_iv = ivs[0] if ivs else None
    pre = [a.verb for a in acts if first_iv is None or a.step <= first_iv]
    post = [a.verb for a in acts if first_iv is not None and a.step > first_iv]
    n = len(acts)
    return {
        "dai_version": "0.1.0",
        "n_decisions": n,
        "n_interventions": len(ivs),
        "ssr": ssr(acts),
        "n_route_changes": len(route_changes(acts)),
        "failure_persistence_mean": (sum(runs) / len(runs)) if runs else 0.0,
        "failure_persistence_max": max(runs) if runs else 0,
        "action_diversity": entropy_norm([a.verb for a in acts]),
        "action_diversity_pre": entropy_norm(pre),
        "action_diversity_post": entropy_norm(post) if post else None,
        "recovery_latencies": rl,
        "recovery_latency_mean": (sum(r["latency"] for r in rl) / len(rl)) if rl else None,
        "recovery_censored_frac": (sum(r["censored"] for r in rl) / len(rl)) if rl else None,
        "intervention_sensitivity_mean": (sum(valid_its) / len(valid_its)) if valid_its else None,
        "productive_switch_ratio": productive_switch_ratio(acts),
        "useful_action_ratio": (sum(a.productive for a in acts) / n) if n else 0.0,
    }
