import numpy as np
import pytest

from adr.analytics.stats import (
    bootstrap_ci, cliffs_delta_paired, hodges_lehmann, holm, n_for_power, paired_arrays, paired_permutation_p,
    paired_test,
)


def test_paired_arrays_aligns_and_drops_missing():
    a, b = paired_arrays({"x": 1, "y": 2, "z": None}, {"y": 5, "x": 3, "z": 1, "w": 9})
    assert list(a) == [1, 2] and list(b) == [3, 5]


def test_exact_permutation_known_values():
    # all diffs positive, n=5 -> only 2 of 32 sign patterns are as extreme => p = 2/32
    assert paired_permutation_p(np.array([1, 2, 3, 4, 5.0])) == pytest.approx(2 / 32)
    assert paired_permutation_p(np.zeros(6)) == 1.0
    assert paired_permutation_p(np.array([])) == 1.0


def test_permutation_is_seeded_and_never_zero_for_large_n():
    d = np.ones(30)
    p1, p2 = paired_permutation_p(d, seed=3), paired_permutation_p(d, seed=3)
    assert p1 == p2 and 0 < p1 < 0.01


def test_null_is_not_rejected_and_effect_is_detected():
    rng = np.random.default_rng(1)
    null = rng.normal(0, 1, 40)
    assert paired_permutation_p(null) > 0.05
    assert paired_permutation_p(rng.normal(1.5, 1, 40)) < 0.001


def test_hodges_lehmann_and_cliff():
    assert hodges_lehmann(np.array([1.0, 2.0, 3.0])) == pytest.approx(2.0)
    assert cliffs_delta_paired(np.array([0, 0, 0, 0.]), np.array([1, 1, 1, -1.])) == pytest.approx(0.5)
    assert np.isnan(cliffs_delta_paired(np.array([]), np.array([])))


def test_bootstrap_ci_contains_mean_and_is_seeded():
    d = np.random.default_rng(0).normal(2, 1, 50)
    lo, hi = bootstrap_ci(d, seed=1)
    assert lo < d.mean() < hi and (lo, hi) == bootstrap_ci(d, seed=1)


def test_paired_test_result_shape():
    a = np.arange(20.0)
    r = paired_test(a, a + 1.0)
    assert r.n == 20 and r.mean_diff == pytest.approx(1.0) and r.hl_shift == pytest.approx(1.0)
    assert r.cliffs_delta == 1.0 and r.p_perm < 0.001 and r.ci_low <= 1.0 <= r.ci_high


def test_holm_matches_hand_computation_and_is_monotone():
    adj = holm([0.01, 0.04, 0.03, 0.005])
    assert adj == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert all(0 <= x <= 1 for x in adj)


def test_n_for_power_decreases_with_effect():
    assert n_for_power(0.5) > n_for_power(1.0) > n_for_power(2.0)
    assert n_for_power(0.8) in range(10, 16)        # classic ~13-14 pairs for d=0.8
    assert n_for_power(0.0) is None
