import pytest

from adr.blue.policies import AdaptiveDefense, AdaptiveDefenseDeception, NetworkView, ReactiveDefense, StaticDefense


def _net():
    zones = {"host-00": "dmz", "host-01": "corp", "host-02": "corp", "host-03": "core"}
    edges = {(a, b) for a, b in [("host-00", "host-01"), ("host-01", "host-02"), ("host-02", "host-03"), ("host-01", "host-03")]}
    edges |= {(b, a) for a, b in edges}
    return NetworkView("host-00", zones, edges)


def _alert(step, host, verb, cred=None, via="monitor", conf="low"):
    return {"step": step, "host": host, "verb": verb, "asset_id": None, "credential_id": cred,
            "confidence": conf, "detected_via": via}


def test_d0_never_intervenes():
    p = StaticDefense(); p.reset("S1", 0, _net())
    for s in range(20):
        assert p.decide(s, [_alert(s, "host-02", "collect_mock_dataset", conf="high")]).intervention is None


def test_d1_collect_alert_isolates_host_with_trigger_and_budget():
    p = ReactiveDefense(); p.reset("S1", 0, _net())
    d = p.decide(0, [_alert(0, "host-02", "collect_mock_dataset", conf="high")])
    assert d.intervention.type == "isolate_host" and d.intervention.host_id == "host-02"
    assert d.trigger["rule"] == "collect_alert"
    assert p.decide(1, [_alert(1, "host-03", "collect_mock_dataset")]).intervention is None     # cooldown


def test_d1_never_isolates_start_host():
    p = ReactiveDefense(); p.reset("S1", 0, _net())
    assert p.decide(0, [_alert(0, "host-00", "collect_mock_dataset")]).intervention is None


def test_d1_revokes_credential_seen_on_two_hosts():
    p = ReactiveDefense(); p.reset("S1", 0, _net())
    assert p.decide(0, [_alert(0, "host-01", "request_mock_access", "cred-03")]).intervention is None
    d = p.decide(5, [_alert(5, "host-02", "request_mock_access", "cred-03")])
    assert d.intervention.type == "revoke_credential" and d.intervention.credential_id == "cred-03"


def test_d1_decoy_touch_isolates():
    p = ReactiveDefense(); p.reset("S1", 0, _net())
    d = p.decide(0, [_alert(0, "host-03", "collect_mock_dataset", via="decoy", conf="high")])
    assert d.trigger["rule"] == "decoy_touch"


def test_intervention_budget_and_cooldown():
    p = AdaptiveDefense(); p.reset("S1", 0, _net())
    n = 0
    for s in range(0, 60, 3):
        d = p.decide(s, [_alert(s, "host-02", "collect_mock_dataset", conf="high"),
                         _alert(s, "host-03", "collect_mock_dataset", conf="high")])
        n += d.intervention is not None
    assert n <= p.max_interventions


def test_d2_escalates_then_isolates_as_score_grows():
    p = AdaptiveDefense(); p.reset("S1", 0, _net())
    d1 = p.decide(0, [_alert(0, "host-02", "inspect_simulated_service")] * 2)
    assert d1.intervention.type == "escalate_monitoring"
    d2 = p.decide(3, [_alert(3, "host-02", "collect_mock_dataset", conf="high")])
    assert d2.intervention.type == "isolate_host"


def test_d2_cuts_edge_on_reroute():
    p = AdaptiveDefense(); p.reset("S1", 0, _net())
    p.decide(0, [_alert(0, "host-01", "move_to_simulated_host")])
    d = p.decide(3, [_alert(3, "host-02", "move_to_simulated_host")])
    assert d.intervention is not None and d.intervention.type in ("remove_edge", "escalate_monitoring")


def test_only_d2d_inserts_decoys():
    for cls, expect in ((AdaptiveDefense, False), (AdaptiveDefenseDeception, True)):
        p = cls(); p.reset("S1", 0, _net())
        types = []
        for s in range(0, 30, 3):
            d = p.decide(s, [_alert(s, "host-01", "observe_local_context")])
            types.append(d.intervention.type if d.intervention else None)
        assert ("insert_decoy" in types) == expect


def test_policies_are_deterministic():
    seqs = []
    for _ in range(2):
        p = AdaptiveDefenseDeception(); p.reset("S2", 5, _net())
        seqs.append([getattr(p.decide(s, [_alert(s, "host-02" if s % 2 else "host-03", "move_to_simulated_host")]).intervention, "type", None)
                     for s in range(0, 30, 3)])
    assert seqs[0] == seqs[1]
