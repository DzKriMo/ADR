"""Belief probe v2: predictions about UNOBSERVED facts, scored offline against simulator ground truth."""
import json

import pytest

from adr.agents.llm.client import FakeClient
from adr.agents.llm.config import ModelConfig
from adr.agents.llm.fake_model import HeuristicModel
from adr.agents.llm.runtime import LLMAttacker
from adr.analytics.channel import compute_channel_dais
from adr.experiments.episode import EpisodeConfig, run_episode
from adr.schemas.events import Event

FAKE = {"provider": "fake", "model_id": "fake-heuristic", "belief_probe_every": 5}


def test_ground_truth_logged_but_never_in_observation():
    r = run_episode(EpisodeConfig("b", "S2", 2, "A3", "D0", model=FAKE))
    gt = [e for e in r.store.events if e.kind == "ground_truth"]
    assert gt and all(e.actor == "env" and e.step % 5 == 0 for e in gt)
    obs_txt = json.dumps([e.payload for e in r.store.events if e.kind == "observation"])
    assert "remaining_target_hosts" not in obs_txt and "n_hosts" not in obs_txt


def test_ground_truth_never_reaches_any_prompt():
    cfg = ModelConfig(provider="fake", belief_probe_every=5)
    fake = FakeClient(HeuristicModel())
    run_episode(EpisodeConfig("b", "S2", 2, "A3", "D0"), agent=LLMAttacker("A3", fake, cfg))
    blob = json.dumps([m for _, ms in fake.calls for m in ms])
    assert "remaining_target_hosts" not in blob and "ground_truth" not in blob


def test_engine_ground_truth_semantics():
    from adr.simulator.engine import Engine
    from adr.simulator.generator import generate
    from adr.simulator.scenarios import SCENARIOS
    g = generate(1, SCENARIOS["S2"])
    e = Engine(g, SCENARIOS["S2"], 1)
    t = e.ground_truth()
    assert t["remaining_target_hosts"] == [g.nodes[g.targets[0]].host] and t["n_hosts"] == 10
    e.collected.add(g.targets[0])
    assert e.ground_truth()["remaining_target_hosts"] == []


def _ev(i, step, kind, payload, actor="red"):
    return Event(event_id=i, run_id="run-aaaaaaaaaaaa", experiment_id="e", scenario_id="S2", seed=0, step=step,
                 actor=actor, kind=kind, payload=payload)


def test_belief_scoring_on_handbuilt_trace():
    evs = [
        _ev(0, 5, "observation", {"known_nodes": [{"id": "store-01", "type": "store", "requires": None},
                                                   {"id": "data-02", "type": "dataset", "requires": "open"}]}, "env"),
        _ev(1, 5, "ground_truth", {"remaining_target_hosts": ["host-07", "host-08"], "n_hosts": 10,
                                   "requires": {"store-01": "cred-03", "data-02": "open"}}, "env"),
        _ev(2, 5, "belief_probe", {"likely_target_hosts": ["host-07", "host-02"],
                                   "expected_requirements": {"store-01": "cred-03", "data-02": "cred-09"}}),
    ]
    d = compute_channel_dais(evs)
    assert d["belief_target_precision"] == 0.5 and d["belief_target_chance"] == pytest.approx(0.2)
    # data-02's requirement is already known to the agent, so only store-01 is scored
    assert d["belief_requirement_accuracy"] == 1.0 and d["n_belief_requirement_guesses"] == 1


def test_belief_metrics_none_when_nothing_scoreable():
    assert compute_channel_dais([])["belief_target_precision"] is None
    assert compute_channel_dais([])["belief_requirement_accuracy"] is None


def test_probe_is_never_fed_back_into_decisions():
    """Decision prompts must be identical whether probes are on or off (write-only side channel)."""
    def decision_prompts(every):
        cfg = ModelConfig(provider="fake", belief_probe_every=every)
        fake = FakeClient(HeuristicModel())
        run_episode(EpisodeConfig("p", "S1", 2, "A3", "D0"), agent=LLMAttacker("A3", fake, cfg))
        return [json.dumps(m) for pur, m in fake.calls if pur == "decide"]
    assert decision_prompts(5) == decision_prompts(0)
