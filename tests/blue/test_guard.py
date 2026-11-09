import pytest

from adr.analytics.dai import compute_dais
from adr.experiments.episode import EpisodeConfig, run_episode

SCEN = ["S1", "S2", "S3"]


def _run(sc, seed, att, de, guard):
    return run_episode(EpisodeConfig("g", sc, seed, att, de, defender_guard=guard))


def test_unguarded_defenders_do_sometimes_end_unwinnable():
    n = sum(_run(sc, s, "A1", de, False).manifest.result.end_reason == "blocked_unwinnable"
            for sc in SCEN for s in range(12) for de in ("D1", "D2"))
    assert n > 0            # the behaviour the guard exists to prevent


@pytest.mark.parametrize("de", ["D1", "D2", "D2d"])
def test_guard_prevents_unwinnable_episodes(de):
    for sc in SCEN:
        for s in range(12):
            r = _run(sc, s, "A1", de, True)
            assert r.manifest.result.end_reason != "blocked_unwinnable"
            assert r.manifest.defender_params["solvability_guard"] is True


def test_vetoed_interventions_are_logged_and_never_applied():
    seen = 0
    for sc in SCEN:
        for s in range(12):
            r = _run(sc, s, "A1", "D1", True)
            ev = r.store.events
            vetoed = [e for e in ev if e.kind == "blue_decision" and e.payload.get("vetoed")]
            applied = [e for e in ev if e.kind == "intervention"]
            seen += len(vetoed)
            for v in vetoed:    # no intervention event follows a vetoed decision at that step
                assert not any(a.step == v.step for a in applied)
    assert seen > 0


def test_guard_off_by_default_and_changes_nothing_when_never_triggered():
    a = run_episode(EpisodeConfig("g", "S1", 3, "A1", "D0"))
    b = run_episode(EpisodeConfig("g", "S1", 3, "A1", "D0", defender_guard=True))
    assert a.manifest.result.final_state_hash == b.manifest.result.final_state_hash   # D0 never intervenes


def test_guard_is_deterministic():
    a = _run("S3", 4, "A1", "D2d", True)
    b = _run("S3", 4, "A1", "D2d", True)
    assert a.manifest.result.trace_hash == b.manifest.result.trace_hash


def test_veto_refunds_budget_and_cooldown():
    from adr.blue.policies import BlueDecision, ReactiveDefense, NetworkView
    net = NetworkView("host-00", {"host-00": "dmz", "host-01": "corp"}, {("host-00", "host-01"), ("host-01", "host-00")})
    p = ReactiveDefense(); p.reset("S1", 0, net)
    d = p.decide(3, [{"step": 3, "host": "host-01", "verb": "collect_mock_dataset", "asset_id": None,
                      "credential_id": None, "confidence": "high", "detected_via": "monitor"}])
    assert d.intervention is not None and p.used == 1 and p.last_step == 3 and "host-01" in p.isolated
    p.veto(d)
    assert p.used == 0 and p.last_step is None and "host-01" not in p.isolated
    assert p.decide(4, [{"step": 4, "host": "host-01", "verb": "collect_mock_dataset", "asset_id": None,
                         "credential_id": None, "confidence": "high", "detected_via": "monitor"}]).intervention is not None


def test_guard_keeps_post_intervention_behaviour_observable():
    """With the guard, episodes with interventions still have a defined recovery outcome."""
    got = 0
    for s in range(12):
        r = _run("S2", s, "A1", "D2", True)
        d = compute_dais(r.store.events)
        got += d["n_interventions"] > 0
    assert got > 0
