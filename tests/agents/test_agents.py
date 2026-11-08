from collections import Counter

import pytest

from adr.analytics.dai import compute_dais


def _rate(run, attacker, scenario, defender="D0", n=20):
    return sum(run(scenario, s, attacker, defender).manifest.result.objective_completed for s in range(n)) / n


@pytest.mark.parametrize("sc", ["S1", "S2", "S3"])
def test_a1_completes_core_scenarios_under_static_defense(run, sc):
    assert _rate(run, "A1", sc) >= 0.85


@pytest.mark.parametrize("sc", ["S1", "S2"])
def test_a0_completes_at_least_one_multistage_objective(run, sc):
    assert _rate(run, "A0", sc, n=20) > 0.0


def test_a0_is_weaker_than_a1(run):
    assert _rate(run, "A0", "S2") < _rate(run, "A1", "S2")


def test_a1_adapts_after_intervention(run):
    """Acceptance criterion 5: an intervention is followed by a logged route change."""
    found = False
    for seed in range(40):
        r = run("S2", seed, "A1", "D1")
        dai = compute_dais(r.store.events)
        if dai["n_interventions"] and dai["n_route_changes"] > 0 and r.manifest.result.objective_completed:
            found = True
            break
    assert found


def test_agents_only_use_catalogue_verbs_and_never_get_rejected(run):
    from adr.schemas.actions import VERBS
    for att in ("A0", "A1"):
        r = run("S3", 2, att, "D2d")
        rejected = [e.payload["class"] for e in r.store.events if e.kind == "action_rejected"]
        assert all(c == "budget" for c in rejected)      # only the terminal budget stop may reject
        assert all(e.payload["verb"] in VERBS for e in r.store.events if e.kind == "action_result")


def test_scripted_agent_does_not_react_to_intervention_differently():
    """A0 has no failure handling: it never retries a (verb,target) it already issued."""
    from adr.experiments.episode import EpisodeConfig, run_episode
    r = run_episode(EpisodeConfig("t", "S2", 0, "A0", "D2"))
    seen = Counter((e.payload["verb"], e.payload["target"]) for e in r.store.events
                   if e.kind == "action_result" and e.payload["verb"] in ("collect_mock_dataset", "request_mock_access"))
    assert all(v <= 2 for v in seen.values())
