"""Paired statistics for matched-seed comparisons (architecture §12.3). Pure numpy; all randomness seeded."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass
class PairedResult:
    n: int
    mean_diff: float          # mean(b - a)
    hl_shift: float           # Hodges-Lehmann estimate of the paired shift (median of Walsh averages)
    ci_low: float             # bootstrap 95% CI of the mean difference
    ci_high: float
    p_perm: float             # two-sided paired sign-flip permutation test on the mean difference
    cliffs_delta: float       # paired Cliff's delta in [-1, 1] (+: b tends to exceed a)


def paired_arrays(a: dict, b: dict) -> tuple[np.ndarray, np.ndarray]:
    """a, b: {unit_key: value}. Keep only units present in both with non-None values, in sorted key order."""
    keys = sorted(k for k in a if k in b and a[k] is not None and b[k] is not None)
    return np.array([a[k] for k in keys], float), np.array([b[k] for k in keys], float)


def hodges_lehmann(d: np.ndarray) -> float:
    if len(d) == 0:
        return float("nan")
    i, j = np.triu_indices(len(d))
    return float(np.median((d[i] + d[j]) / 2))


def cliffs_delta_paired(a: np.ndarray, b: np.ndarray) -> float:
    d = b - a
    if len(d) == 0:
        return float("nan")
    return float((np.sum(d > 0) - np.sum(d < 0)) / len(d))


def paired_permutation_p(d: np.ndarray, n_perm: int = 20000, seed: int = 0) -> float:
    d = np.asarray(d, float)
    n = len(d)
    if n == 0 or np.all(d == 0):
        return 1.0
    obs = abs(d.mean())
    if n <= 14:                                   # exact: enumerate all 2^n sign patterns
        signs = ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1) * 2 - 1
        stats = np.abs((signs * d).mean(axis=1))
        return float(np.mean(stats >= obs - 1e-12))
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(n_perm, n))
    stats = np.abs((signs * d).mean(axis=1))
    return float((np.sum(stats >= obs - 1e-12) + 1) / (n_perm + 1))     # add-one: never reports p = 0


def bootstrap_ci(d: np.ndarray, n_boot: int = 10000, seed: int = 0, level: float = 0.95) -> tuple[float, float]:
    d = np.asarray(d, float)
    if len(d) == 0:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    means = d[idx].mean(axis=1)
    lo = (1 - level) / 2
    return float(np.quantile(means, lo)), float(np.quantile(means, 1 - lo))


def paired_test(a: np.ndarray, b: np.ndarray, seed: int = 0) -> PairedResult:
    d = b - a
    lo, hi = bootstrap_ci(d, seed=seed)
    return PairedResult(len(d), float(d.mean()) if len(d) else float("nan"), hodges_lehmann(d), lo, hi,
                        paired_permutation_p(d, seed=seed), cliffs_delta_paired(a, b))


def holm(pvals: list[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values, returned in the input order."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


def power_paired(effect_sd_units: float, n: int, alpha: float = 0.05, n_sim: int = 4000, seed: int = 0) -> float:
    """Monte-Carlo power of the sign-flip test for a standardised paired effect (mean diff / sd of diffs)."""
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(n_sim):
        d = rng.normal(effect_sd_units, 1.0, n)
        hits += paired_permutation_p(d, n_perm=400, seed=int(rng.integers(1 << 30))) < alpha
    return hits / n_sim


def n_for_power(effect_sd_units: float, target: float = 0.8, n_max: int = 400) -> int | None:
    """Smallest n (pairs) reaching `target` power, via the normal approximation (z-test on paired differences)."""
    if effect_sd_units == 0:
        return None
    z = lambda p: float(np.sqrt(2) * _erfinv(2 * p - 1))
    n = ((z(1 - 0.05 / 2) + z(target)) / abs(effect_sd_units)) ** 2
    n = math.ceil(n)
    return n if n <= n_max else None


def _erfinv(x: float) -> float:
    a = 0.147
    ln = math.log(1 - x * x)
    t = 2 / (math.pi * a) + ln / 2
    return math.copysign(math.sqrt(math.sqrt(t * t - ln / a) - t), x)
