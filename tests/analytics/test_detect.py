import numpy as np
import pytest
from sklearn.model_selection import GroupKFold

from adr.analytics.detect import (
    ENV_COUPLED, TASKS, TRACE_FEATURES, Episode, auc_of, cv_scores, feature_ablation, load_episodes, permutation_p,
    run_task, to_xy,
)


def _episodes(signal: float, n_groups=20, seed=0):
    rng = np.random.default_rng(seed)
    eps = []
    for gi in range(n_groups):
        for att in ("A0", "A1", "A2", "A2M", "A2P", "A3"):
            lab = att in {"A2M", "A2P", "A3"}
            f = {k: float(rng.normal(0, 1)) for k in TRACE_FEATURES}
            f["ssr"] += signal * lab
            f["recovery_latency_mean"] = None if rng.random() < 0.3 else f["recovery_latency_mean"]
            eps.append(Episode(att, "D1", "S1" if gi % 2 else "S2", gi, f))
    return eps


def test_env_coupled_features_never_in_detector():
    assert not set(TRACE_FEATURES) & set(ENV_COUPLED)
    with pytest.raises(AssertionError):
        run_task(_episodes(2.0), "agentic_vs_rest", features=["ssr", "n_decisions"])


def test_grouped_cv_never_splits_a_topology():
    eps = _episodes(0.0)
    X, y, g = to_xy(eps, TASKS["agentic_vs_rest"][0], TRACE_FEATURES)
    for tr, te in GroupKFold(5).split(X, y, g):
        assert not set(g[tr]) & set(g[te])


def test_detects_real_signal_and_handles_missing_values():
    r = run_task(_episodes(3.0), "agentic_vs_rest", n_perm=50)
    assert r["auc"] > 0.85 and r["perm_p"] < 0.05 and r["auc_ci"][0] > 0.7


def test_pure_noise_is_not_detected():
    aucs = [run_task(_episodes(0.0, seed=s), "agentic_vs_rest", n_perm=30)["auc"] for s in range(5)]
    assert 0.35 < np.mean(aucs) < 0.65


def test_permutation_p_is_valid_under_the_null():
    eps = _episodes(0.0, seed=7)
    X, y, g = to_xy(eps, TASKS["agentic_vs_rest"][0], TRACE_FEATURES)
    obs = auc_of(X, y, g)
    assert 0 < permutation_p(X, y, g, obs, n_perm=40) <= 1 and permutation_p(X, y, g, obs, n_perm=40) > 0.05


def test_task_label_functions():
    f = {k: TASKS[k][0] for k in TASKS}
    assert [f["agentic_vs_rest"](a) for a in ("A0", "A1", "A2", "A2M", "A2P", "A3")] == [0, 0, 0, 1, 1, 1]
    assert f["agentic_vs_A2"]("A0") is None and f["agentic_vs_A2"]("A2") == 0 and f["agentic_vs_A2"]("A3") == 1
    assert f["memory_vs_none"]("A2P") == 0 and f["memory_vs_none"]("A2M") == 1 and f["memory_vs_none"]("A1") is None


def test_ablation_identifies_the_informative_feature():
    eps = _episodes(3.0)
    X, y, g = to_xy(eps, TASKS["agentic_vs_rest"][0], TRACE_FEATURES)
    ab = feature_ablation(X, y, g, TRACE_FEATURES)
    assert max(ab["only_one"], key=ab["only_one"].get) == "ssr"
    assert ab["drop_one"]["ssr"] == min(ab["drop_one"].values()) < 0


def test_agent_error_runs_are_excluded_on_load(tmp_path):
    import json
    d = tmp_path / "run-aaaaaaaaaaaa"
    d.mkdir()
    base = {"attacker_configuration": "A3", "defender_configuration": "D0", "scenario_id": "S1", "seed": 0}
    (d / "manifest.json").write_text(json.dumps({**base, "result": {"end_reason": "agent_error"}}))
    (d / "dai.json").write_text("{}")
    assert load_episodes(tmp_path) == []


def test_transfer_auc_generalises_a_real_signal_and_is_nan_for_single_class():
    from adr.analytics.detect import transfer_auc
    eps = _episodes(3.0)
    assert transfer_auc(eps, "agentic_vs_rest", lambda e: e.scenario == "S1", lambda e: e.scenario == "S2") > 0.85
    assert np.isnan(transfer_auc(eps, "agentic_vs_rest", lambda e: e.attacker == "A0", lambda e: True))
    with pytest.raises(AssertionError):
        transfer_auc(eps, "agentic_vs_rest", lambda e: True, lambda e: True, features=["n_decisions"])
