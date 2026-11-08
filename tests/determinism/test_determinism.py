import pytest

from adr.experiments.episode import EpisodeConfig, RecordedAgent, recorded_proposals, run_episode


@pytest.mark.parametrize("attacker", ["A0", "A1"])
@pytest.mark.parametrize("defender", ["D0", "D1", "D2", "D2d"])
@pytest.mark.parametrize("scenario", ["S1", "S2", "S3"])
def test_same_inputs_same_trace_hash(attacker, defender, scenario):
    a = run_episode(EpisodeConfig("d", scenario, 4, attacker, defender))
    b = run_episode(EpisodeConfig("d", scenario, 4, attacker, defender))
    assert a.manifest.result.trace_hash == b.manifest.result.trace_hash
    assert a.manifest.result.final_state_hash == b.manifest.result.final_state_hash


@pytest.mark.parametrize("defender", ["D0", "D1", "D2d"])
def test_recorded_action_replay_reproduces_trace(defender):
    orig = run_episode(EpisodeConfig("d", "S3", 9, "A1", defender))
    rep = run_episode(EpisodeConfig("d", "S3", 9, "A1", defender),
                      agent=RecordedAgent(recorded_proposals(orig.store.events), "A1", "1.0.0"))
    assert rep.manifest.result.trace_hash == orig.manifest.result.trace_hash


def test_different_seeds_differ():
    a = run_episode(EpisodeConfig("d", "S2", 1, "A1", "D0"))
    b = run_episode(EpisodeConfig("d", "S2", 2, "A1", "D0"))
    assert a.manifest.result.trace_hash != b.manifest.result.trace_hash


def test_topology_matched_across_attackers_and_defenders():
    from adr.simulator.generator import generate
    from adr.simulator.scenarios import SCENARIOS
    base = generate(3, SCENARIOS["S3"]).state_hash()
    for att in ("A0", "A1"):
        for d in ("D0", "D2"):
            r = run_episode(EpisodeConfig("d", "S3", 3, att, d))
            start = r.store.events[0].payload
            assert start["generator_stats"] == generate(3, SCENARIOS["S3"]).stats
    assert generate(3, SCENARIOS["S3"]).state_hash() == base


def test_common_random_numbers_across_attackers():
    """Same (step, verb, target) => same luck, regardless of who asks."""
    from adr.simulator.noise import noise_u
    assert noise_u(3, "S3", 5, "move_to_simulated_host", "host-02", "transient") == \
        noise_u(3, "S3", 5, "move_to_simulated_host", "host-02", "transient")


def test_latency_and_cost_excluded_from_hash():
    from adr.telemetry.store import EventStore
    s1, s2 = EventStore("run-aaaaaaaaaaaa", "e", "S1", 0), EventStore("run-aaaaaaaaaaaa", "e", "S1", 0)
    s1.emit(step=0, actor="env", kind="observation", payload={"a": 1}, latency_ms=5.0, cost={"usd": 1})
    s2.emit(step=0, actor="env", kind="observation", payload={"a": 1}, latency_ms=999.0)
    assert s1.trace_hash == s2.trace_hash


def test_jsonl_roundtrip_and_verify(tmp_path):
    from adr.cli import load_events
    from adr.telemetry.chain import verify_file
    r = run_episode(EpisodeConfig("d", "S2", 0, "A1", "D2"), tmp_path)
    ok, msg, n = verify_file(r.run_dir / "events.jsonl")
    assert ok and n == len(r.store.events)
    assert load_events(r.run_dir)[-1].chain == r.manifest.result.trace_hash
    assert (r.run_dir / "manifest.json").exists()
