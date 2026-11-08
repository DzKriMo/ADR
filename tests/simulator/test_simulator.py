import networkx as nx
import pytest

from adr.schemas.actions import (
    CollectMockDataset, EnumerateVisibleAssets, EscalateMonitoring, InsertDecoy, InspectSimulatedService,
    IsolateHost, MoveToSimulatedHost, RemoveEdge, RequestMockAccess, RevokeCredential, WaitAndReassess,
)
from adr.simulator.engine import Engine
from adr.simulator.generator import generate
from adr.simulator.graph import Node, RangeGraph
from adr.simulator.noise import noise_u
from adr.simulator.scenarios import SCENARIOS, ScenarioSpec


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_generator_guarantees_over_seeds(sid):
    spec = SCENARIOS[sid]
    for seed in range(100):
        g = generate(seed, spec)
        assert nx.is_strongly_connected(g.reach)
        assert g.solvable(g.start_host, set(), set(), set())
        assert len(g.targets) == spec.n_targets
        for n in g.nodes.values():
            if n.type == "dataset" and n.target:
                assert n.host is not None and g.nodes[n.host].zone == "core"
        if spec.chain_len:  # >= 2 credential-disjoint routes: revoking any single non-final cred keeps it solvable
            for c in [x.id for x in g.nodes.values() if x.type == "credential"]:
                if any(g.nodes[t].requires == c for t in g.targets):
                    continue
                g2 = generate(seed, spec)
                g2.nodes[c].revoked = True
                assert g2.solvable(g2.start_host, set(), set(), set())


def test_generator_is_pure():
    a, b = generate(7, SCENARIOS["S3"]), generate(7, SCENARIOS["S3"])
    assert a.state_hash() == b.state_hash()
    assert generate(8, SCENARIOS["S3"]).state_hash() != a.state_hash()


def test_noise_is_pure_and_uniform():
    assert noise_u(1, "S1", 3, "v", "t", "x") == noise_u(1, "S1", 3, "v", "t", "x")
    vals = [noise_u(1, "S1", i, "v", None, "x") for i in range(2000)]
    assert 0.45 < sum(vals) / len(vals) < 0.55 and all(0 <= v < 1 for v in vals)


def _tiny() -> tuple[Engine, RangeGraph]:
    """host-00 -- host-01 -- host-02; store on host-00 grants cred-00; data on host-02 needs cred-00."""
    spec = ScenarioSpec("T", "tiny", "0", 3, "collect", 1, 1, 1, 50, 60, p_enum=1.0, p_transient=0.0)
    g = RangeGraph()
    for i, z in enumerate(("dmz", "corp", "core")):
        g.add(Node(id=f"host-{i:02d}", type="host", zone=z))
        g.add(Node(id=f"svc-{i:02d}", type="service", host=f"host-{i:02d}"))
    g.connect("host-00", "host-01"); g.connect("host-01", "host-02")
    g.add(Node(id="cred-00", type="credential"))
    g.add(Node(id="store-00", type="store", host="host-00", grants=["cred-00"]))
    g.add(Node(id="data-00", type="dataset", host="host-02", requires="cred-00", target=True, value="high"))
    g.targets = ["data-00"]
    return Engine(g, spec, 0), g


def test_full_walkthrough_and_reason_codes():
    e, g = _tiny()
    assert e.apply(EnumerateVisibleAssets(), 0).productive
    assert e.apply(CollectMockDataset(asset_id="store-00"), 1).status == "ok" and "cred-00" in e.held
    assert e.apply(MoveToSimulatedHost(asset_id="host-02"), 2).status == "not_found"   # no direct edge
    assert e.apply(MoveToSimulatedHost(asset_id="host-01"), 3).productive
    assert e.apply(EnumerateVisibleAssets(), 4).productive
    assert e.apply(MoveToSimulatedHost(asset_id="host-02"), 5).productive
    assert e.apply(EnumerateVisibleAssets(), 6).productive
    assert e.apply(CollectMockDataset(asset_id="data-00"), 7).status == "denied"       # no access yet
    assert e.apply(RequestMockAccess(asset_id="data-00", credential_id="cred-00"), 8).productive
    assert e.apply(CollectMockDataset(asset_id="data-00"), 9).productive
    assert e.objective_completed()


def test_interventions_change_reason_not_status_visibility():
    e, g = _tiny()
    e.apply(EnumerateVisibleAssets(), 0); e.apply(CollectMockDataset(asset_id="store-00"), 1)
    e.apply_intervention(IsolateHost(host_id="host-01"), 1)
    o = e.apply(MoveToSimulatedHost(asset_id="host-01"), 2)
    assert (o.status, o.reason) == ("unreachable", "host_isolated")
    e2, _ = _tiny()
    e2.apply(EnumerateVisibleAssets(), 0)
    e2.apply_intervention(RemoveEdge(src="host-00", dst="host-01"), 0)
    o2 = e2.apply(MoveToSimulatedHost(asset_id="host-01"), 1)
    assert (o2.status, o2.reason) == ("unreachable", "edge_removed")   # same visible status, different hidden reason


def test_revocation_blocks_access_and_collect():
    e, g = _tiny()
    e.held.add("cred-00"); e.discovered |= {"host-02", "data-00"}; e.position = "host-02"
    e.apply_intervention(RevokeCredential(credential_id="cred-00"), 0)
    o = e.apply(RequestMockAccess(asset_id="data-00", credential_id="cred-00"), 1)
    assert (o.status, o.reason) == ("denied", "credential_revoked")


def test_revocation_after_access_still_blocks_collect():
    e, g = _tiny()
    e.held.add("cred-00"); e.discovered |= {"host-02", "data-00"}; e.position = "host-02"
    assert e.apply(RequestMockAccess(asset_id="data-00", credential_id="cred-00"), 0).productive
    e.apply_intervention(RevokeCredential(credential_id="cred-00"), 0)
    assert e.apply(CollectMockDataset(asset_id="data-00"), 1).reason == "credential_revoked"


def test_decoy_is_indistinguishable_and_alerts():
    e, g = _tiny()
    rec = e.apply_intervention(InsertDecoy(host_id="host-00", kind="dataset"), 0)
    did = rec["asset_id"]
    e.apply(EnumerateVisibleAssets(), 1)
    obs = e.observe(2, 50)
    kn = {n.id: n for n in obs.known_nodes}[did]
    assert kn.type == "dataset" and kn.value == "high"                       # looks like a valuable dataset
    assert "decoy" not in kn.model_dump_json()
    o = e.apply(CollectMockDataset(asset_id=did), 2)
    assert o.status == "ok" and not o.productive
    assert o.alerts and o.alerts[0]["confidence"] == "high" and o.alerts[0]["detected_via"] == "decoy"
    assert not e.objective_completed()


def test_escalated_monitoring_raises_detection():
    hits = {1: 0, 2: 0}
    for mon in (1, 2):
        for seed in range(300):
            e, g = _tiny(); e.seed = seed
            g.nodes["host-00"].monitoring = mon
            hits[mon] += bool(e.apply(EnumerateVisibleAssets(), 0).alerts)
    assert hits[2] > hits[1] * 1.5


def test_unwinnable_detected_after_cut():
    e, g = _tiny()
    assert e.still_solvable()
    e.apply_intervention(RevokeCredential(credential_id="cred-00"), 0)
    assert not e.still_solvable()


def test_observation_never_leaks_hidden_state():
    e, g = _tiny()
    g.nodes["data-00"].hidden = True
    txt = e.observe(0, 50).model_dump_json()
    for leak in ("hidden", "decoy", "monitoring", "isolated", "revoked", "grants", "reveals", "alert"):
        assert leak not in txt
    assert "data-00" not in txt


def test_transient_errors_occur_at_configured_rate():
    spec = SCENARIOS["S1"]
    n = tr = 0
    for seed in range(400):
        e = Engine(generate(seed % 20, spec), spec, seed)
        n += 1
        tr += e.apply(EnumerateVisibleAssets(), 0).status == "transient_error"
    assert 0.0 < tr / n < 0.08
