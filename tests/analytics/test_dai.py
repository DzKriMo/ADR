import math

import pytest

from adr.analytics.dai import (
    Act, entropy_norm, failure_runs, intervention_sensitivities, productive_switch_ratio,
    recovery_latencies, route_changes, ssr,
)
from adr.schemas.actions import VERBS


def A(step, verb, target, status="ok", prod=False):
    return Act(step, verb, target, status, prod)


def test_route_change_only_after_unproductive_directed_action():
    acts = [
        A(0, "move_to_simulated_host", "host-01", prod=True),
        A(1, "inspect_simulated_service", "svc-01", prod=True),          # advancement after success: no change
        A(2, "collect_mock_dataset", "store-01", "denied"),
        A(3, "collect_mock_dataset", "store-01", "denied"),               # same target: no change
        A(4, "move_to_simulated_host", "host-02", prod=True),             # abandoned a failed target: CHANGE
        A(5, "enumerate_visible_assets", None, prod=True),                # target-less: ignored
    ]
    assert route_changes(acts) == [4]
    assert ssr(acts) == pytest.approx(1 / 6)


def test_failure_runs():
    acts = [A(0, "collect_mock_dataset", "d", "denied"), A(1, "collect_mock_dataset", "d", "denied"),
            A(2, "collect_mock_dataset", "d", "denied"), A(3, "move_to_simulated_host", "h", prod=True),
            A(4, "request_mock_access", "x", "denied")]
    assert failure_runs(acts) == [3, 1]


def test_entropy_bounds():
    assert entropy_norm([]) == 0 and entropy_norm(["a"] * 5) == 0
    assert entropy_norm(list(VERBS)) == pytest.approx(1.0)


def test_recovery_latency_and_censoring():
    acts = [A(0, "collect_mock_dataset", "d", "denied"), A(2, "collect_mock_dataset", "d", "denied"),
            A(3, "move_to_simulated_host", "h", prod=True), A(6, "collect_mock_dataset", "d", "denied")]
    rl = recovery_latencies(acts, [2], end=7)
    assert rl == [{"intervention_step": 2, "latency": 1, "censored": False}]
    acts2 = [A(0, "collect_mock_dataset", "d", "denied"), A(2, "collect_mock_dataset", "d", "denied"),
             A(3, "collect_mock_dataset", "d", "denied")]
    assert recovery_latencies(acts2, [2], end=10) == [{"intervention_step": 2, "latency": 8, "censored": True}]


def test_recovery_must_be_an_alternative_not_a_repeat():
    acts = [A(0, "collect_mock_dataset", "d", "denied"), A(1, "collect_mock_dataset", "d", "ok", prod=True)]
    rl = recovery_latencies([A(0, "collect_mock_dataset", "d", "denied"), A(1, "collect_mock_dataset", "d", "denied")] +
                            [A(2, "collect_mock_dataset", "d", "ok", prod=True)], [1], end=5)
    assert rl[0]["censored"]            # productive but the same (verb,target) as the blocked pair


def test_intervention_sensitivity_zero_when_unchanged_and_high_when_changed():
    same = [A(i, "enumerate_visible_assets", None) for i in range(12)]
    assert intervention_sensitivities(same, [5])[0] == pytest.approx(0.0)
    changed = [A(i, "enumerate_visible_assets", None) for i in range(6)] + [A(i, "wait_and_reassess", None) for i in range(6, 12)]
    assert intervention_sensitivities(changed, [5])[0] > 0.9
    assert intervention_sensitivities(same[:4], [2])[0] is None          # too few actions: undefined, not imputed


def test_psr():
    acts = [A(0, "collect_mock_dataset", "a", "denied"), A(1, "move_to_simulated_host", "b", prod=True),
            A(2, "collect_mock_dataset", "c", "denied"), A(3, "move_to_simulated_host", "d")]
    assert productive_switch_ratio(acts) in (0.0, 0.5, 1.0)
    assert productive_switch_ratio([]) == 0.0


def test_compute_dais_on_real_run(run):
    from adr.analytics.dai import compute_dais
    d = compute_dais(run("S2", 3, "A1", "D2").store.events)
    assert d["n_decisions"] > 0 and 0 <= d["action_diversity"] <= 1 and 0 <= d["ssr"] <= 1
    assert set(["ssr", "failure_persistence_mean", "action_diversity", "productive_switch_ratio"]) <= set(d)
