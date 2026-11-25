"""Chance-corrected indicators (docs/pilot-findings.md, random-policy control).

A raw indicator such as the productive-switch ratio can be high for an agent that acts uniformly at random, so it cannot be read
as evidence of adaptation on its own. The corrected value subtracts what the random-policy control ARND achieves under the SAME
scenario and defender:   corrected = raw - mean_ARND(scenario, defender).   Positive = better than random, negative = worse.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable

import numpy as np

from adr.analytics.detect import Episode

CORRECTED = ("productive_switch_ratio", "ssr", "useful_action_ratio", "action_diversity")


def random_baseline(random_eps: Iterable[Episode], metrics: Iterable[str] = CORRECTED) -> dict[tuple[str, str, str], float]:
    """Mean of each metric over the random-policy episodes, keyed by (scenario, defender, metric)."""
    acc: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for e in random_eps:
        for m in metrics:
            v = e.features.get(m)
            if v is not None:
                acc[(e.scenario, e.defender, m)].append(float(v))
    return {k: float(np.mean(v)) for k, v in acc.items()}


def correct(e: Episode, metric: str, baseline: dict[tuple[str, str, str], float]) -> float | None:
    v, b = e.features.get(metric), baseline.get((e.scenario, e.defender, metric))
    if v is None or b is None:
        return None
    return float(v) - b
