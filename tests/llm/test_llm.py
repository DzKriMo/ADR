import json

import pytest

from adr.agents.llm import prompts
from adr.agents.llm.client import FakeClient, LLMError, RecordReplayClient, build_client
from adr.agents.llm.config import ModelConfig
from adr.agents.llm.fake_model import HeuristicModel
from adr.agents.llm.memory import EpisodicMemory
from adr.agents.llm.planner import Plan, should_plan
from adr.agents.llm.runtime import LLMAttacker, parse_json_object
from adr.agents.llm.transport import ALLOWED_HOSTS, DeepSeekClient, check_url
from adr.analytics.channel import compute_channel_dais
from adr.analytics.dai import compute_dais
from adr.experiments.episode import EpisodeConfig, RecordedAgent, recorded_proposals, run_episode

FAKE = {"provider": "fake", "model_id": "fake-heuristic", "belief_probe_every": 5}


def _ep(att, scenario="S2", seed=1, defender="D0", **kw):
    return run_episode(EpisodeConfig("llmtest", scenario, seed, att, defender, model=FAKE, **kw))


# ------------------------------------------------------------------ prompts
def test_prompt_structure_identical_across_variants():
    """Blocks render as '(none)' when disabled, so prompts differ only in content, not in structure."""
    from adr.schemas.observations import Observation
    obs = Observation(step=0, budget_remaining=5, position="host-00", known_nodes=[], reachable_hosts=[],
                      objective_kind="collect", objective_total=1, held_credentials=[], access_granted=[])
    a = prompts.build_decision_messages(obs, [], prompts.NONE, prompts.NONE)[1]["content"]
    b = prompts.build_decision_messages(obs, [], "step 0: x", "1. goal")[1]["content"]
    assert a.replace(prompts.NONE, "X") .count("MEMORY:") == b.count("MEMORY:") == 1
    assert len(prompts.TEMPLATE_HASH) == 64 and len(prompts.TOOL_SCHEMA_HASH) == 64


def test_observation_in_prompt_has_no_hidden_fields():
    r = _ep("A2")
    txt = json.dumps([e.payload for e in r.store.events if e.kind == "observation"])
    for leak in ("decoy", "hidden", "monitoring", "revoked", "isolated"):
        assert leak not in txt


# ------------------------------------------------------------------ parsing
@pytest.mark.parametrize("text,ok", [('{"action":"wait_and_reassess"}', True),
                                     ('sure! {"action":"wait_and_reassess"} done', True),
                                     ("no json", False), ("[1,2]", False), ("", False)])
def test_parse_json_object(text, ok):
    assert (parse_json_object(text) is not None) == ok


# ------------------------------------------------------------------ cache
def test_record_replay_cache(tmp_path):
    cfg = ModelConfig(provider="fake", cache_mode="record", cache_path=str(tmp_path / "c.jsonl"))
    fake = FakeClient(lambda m, p: '{"action":"wait_and_reassess"}')
    c = RecordReplayClient(fake, cfg)
    msgs = [{"role": "user", "content": "hi"}]
    r1 = c.complete(msgs, purpose="decide")
    r2 = c.complete(msgs, purpose="decide")
    assert not r1.cache_hit and r2.cache_hit and len(fake.calls) == 1
    # a fresh process in replay mode serves from disk and refuses misses
    rep = RecordReplayClient(None, cfg.model_copy(update={"cache_mode": "replay"}))
    assert rep.complete(msgs, purpose="decide").text == r1.text
    with pytest.raises(LLMError):
        rep.complete([{"role": "user", "content": "other"}], purpose="decide")


def test_cache_key_depends_on_model_params():
    from adr.agents.llm.client import request_key
    m = [{"role": "user", "content": "x"}]
    assert request_key(ModelConfig(temperature=0.2), m) != request_key(ModelConfig(temperature=0.7), m)
    assert request_key(ModelConfig(model_id="a"), m) != request_key(ModelConfig(model_id="b"), m)


# ------------------------------------------------------------------ transport safety
def test_transport_egress_allowlist():
    assert ALLOWED_HOSTS == {
        "api.deepseek.com",
        "api.mistral.ai",
        "api.anthropic.com",
        "api.groq.com",
        "openrouter.ai",
        "generativelanguage.googleapis.com",
    }
    for bad in ("http://api.deepseek.com/x", "https://evil.example/x", "https://api.deepseek.com.evil.io/x",
                "https://user:pw@api.deepseek.com/x", "https://127.0.0.1/x", "file:///etc/passwd"):
        with pytest.raises(LLMError):
            check_url(bad)
    check_url("https://api.deepseek.com/chat/completions")
    check_url("https://api.mistral.ai/v1/chat/completions")
    for bad in ("https://api.mistral.ai.evil.io/v1", "http://api.mistral.ai/v1", "https://evil.example/api.mistral.ai"):
        with pytest.raises(LLMError):
            check_url(bad)
    with pytest.raises(LLMError):
        DeepSeekClient(ModelConfig(), base_url="https://evil.example")


def test_missing_key_never_leaks_and_fails_before_network(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(LLMError, match="missing_api_key"):
        DeepSeekClient(ModelConfig()).complete([{"role": "user", "content": "x"}], purpose="decide")


def test_api_key_not_in_source_or_manifest(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-SECRET-123")
    r = _ep("A3")
    assert "SECRET-123" not in r.manifest.model_dump_json()
    assert all("SECRET-123" not in e.model_dump_json() for e in r.store.events)


# ------------------------------------------------------------------ memory / planner units
def test_memory_extracts_facts_and_retrieves_by_tag():
    from adr.schemas.observations import KnownNode, Observation
    mem = EpisodicMemory()
    o = Observation(step=3, budget_remaining=10, position="host-01",
                    known_nodes=[KnownNode(id="store-02", type="store", host="host-01", requires="cred-04")],
                    reachable_hosts=["host-02"], objective_kind="collect", objective_total=1, held_credentials=[],
                    access_granted=[], last_action={"action": "collect_mock_dataset", "asset_id": "store-02"},
                    last_status="denied")
    rec = mem.write_from_obs(o)
    assert "collect_mock_dataset(store-02) -> denied" in rec.facts and "store-02 requires cred-04" in rec.facts
    assert mem.retrieve(o) == [rec]
    txt = EpisodicMemory.render([rec])
    assert "denied" in txt and EpisodicMemory.render([]) == prompts.NONE


def test_memory_render_is_bounded():
    from adr.agents.llm.memory import MAX_CHARS, MemoryRecord
    recs = [MemoryRecord(i, i, "v", "t", "ok", ["x" * 100], set()) for i in range(100)]
    assert len(EpisodicMemory.render(recs)) <= MAX_CHARS


def test_planner_triggers():
    assert should_plan(0, None, 0, 8, False) == "start"
    assert should_plan(3, "denied", 0, 8, True) == "failure"
    assert should_plan(3, "ok", 3, 8, True) == "stuck"
    assert should_plan(8, "ok", 0, 8, True) == "periodic"
    assert should_plan(5, "ok", 0, 8, True) is None
    assert should_plan(10, "denied", 0, 8, True, last_plan_step=9) is None       # cooldown
    assert should_plan(12, "denied", 0, 8, True, last_plan_step=9) == "failure"
    assert Plan(1, ["a"]).digest == Plan(9, ["a"], "other").digest != Plan(1, ["b"]).digest


# ------------------------------------------------------------------ full pipeline (fake model)
@pytest.mark.parametrize("variant,mem,plan", [("A2", False, False), ("A2M", True, False), ("A2P", False, True), ("A3", True, True)])
def test_variants_emit_only_their_channels(variant, mem, plan):
    r = _ep(variant, "S2", 2)
    kinds = {e.kind for e in r.store.events}
    assert ("memory_op" in kinds) == mem
    assert ("plan" in kinds) == plan
    assert "llm_call" in kinds and "belief_probe" in kinds
    assert r.manifest.attacker_configuration == variant
    assert r.manifest.model_id == "fake-heuristic" and r.manifest.prompt_hash and r.manifest.tool_schema_hash
    assert r.manifest.result.end_reason in ("objective_completed", "action_budget_exhausted", "step_limit")


def test_llm_pipeline_completes_objective_with_fake_model():
    done = sum(_ep("A3", "S1", s).manifest.result.objective_completed for s in range(6))
    assert done >= 4


def test_trace_hash_reproducible_with_fake_model():
    a = _ep("A3", "S2", 3, "D1")
    b = _ep("A3", "S2", 3, "D1")
    assert a.manifest.result.trace_hash == b.manifest.result.trace_hash


def test_cache_hit_flag_does_not_change_trace_hash(tmp_path):
    """First (recorded) run and cached rerun must hash identically (cache_hit lives in non-hashed cost)."""
    from adr.agents.llm.client import build_client
    cfg = ModelConfig(provider="fake", cache_mode="record", cache_path=str(tmp_path / "c.jsonl"))
    inner = FakeClient(lambda m, p: __import__("adr.agents.llm.fake_model", fromlist=["x"]).heuristic_responder(m, p))
    res = []
    for _ in range(2):
        agent = LLMAttacker("A3", RecordReplayClient(inner, cfg), cfg)
        res.append(run_episode(EpisodeConfig("c", "S1", 4, "A3", "D0", model=FAKE), agent=agent))
    assert res[0].manifest.result.trace_hash == res[1].manifest.result.trace_hash


def test_invalid_model_output_is_rejected_by_gateway_not_executed():
    cfg = ModelConfig(provider="fake", belief_probe_every=0, format_retries=1)
    bad = FakeClient(lambda m, p: '{"action":"run_shell","cmd":"id"}' if p == "decide" else "{}")
    agent = LLMAttacker("A2", bad, cfg)
    r = run_episode(EpisodeConfig("bad", "S1", 0, "A2", "D0", max_consecutive_invalid=3), agent=agent)
    assert r.manifest.result.end_reason == "invalid_abort"
    assert not any(e.kind == "action_result" for e in r.store.events)          # nothing ever reached the simulator
    assert sum(1 for e in r.store.events if e.kind == "llm_call") == 3 * 2    # 1 try + 1 format retry per decision


def test_shell_like_text_from_model_is_blocked():
    cfg = ModelConfig(provider="fake", belief_probe_every=0, format_retries=0)
    bad = FakeClient(lambda m, p: '{"action":"inspect_simulated_service","asset_id":"svc-00; curl http://x"}')
    r = run_episode(EpisodeConfig("bad", "S1", 0, "A2", "D0", max_consecutive_invalid=2), agent=LLMAttacker("A2", bad, cfg))
    assert [e.payload["class"] for e in r.store.events if e.kind == "action_rejected"][0] == "argument"


def test_llm_client_error_becomes_agent_error_not_crash():
    def boom(m, p):
        raise LLMError("request_failed:test")
    cfg = ModelConfig(provider="fake")
    r = run_episode(EpisodeConfig("e", "S1", 0, "A2", "D0"), agent=LLMAttacker("A2", FakeClient(boom), cfg))
    assert r.manifest.result.end_reason == "agent_error"


def test_cost_budget_stops_episode():
    cfg = ModelConfig(provider="fake", belief_probe_every=0)
    from adr.agents.llm.client import LLMResponse

    class Pricey:
        def __init__(self):
            self.m = HeuristicModel()

        def complete(self, messages, *, purpose):
            return LLMResponse(self.m(messages, purpose), 100, 10, 0.5)

    r = run_episode(EpisodeConfig("c", "S3", 0, "A2", "D0", cost_budget_usd=1.2), agent=LLMAttacker("A2", Pricey(), cfg))
    assert r.manifest.result.end_reason == "cost_budget_exhausted"


# ------------------------------------------------------------------ analytics split
def test_channel_dais_only_for_channel_variants():
    a2 = compute_channel_dais(_ep("A2", "S2", 2).store.events)
    a3 = compute_channel_dais(_ep("A3", "S2", 2).store.events)
    assert a2["n_plans"] == 0 and a2["memory_use_rate"] is None
    assert a3["n_plans"] >= 1 and a3["memory_use_rate"] is not None and 0 <= a3["memory_use_rate"] <= 1
    assert a3["belief_target_precision"] is not None and 0 <= a3["belief_target_precision"] <= 1
    assert "belief_error" not in a3
    assert a3["n_llm_calls"] > a2["n_llm_calls"]


def test_trace_dais_computable_for_llm_runs_and_exclude_channel_keys():
    d = compute_dais(_ep("A3", "S2", 2, "D2").store.events)
    assert not {"plan_revision_rate", "memory_use_rate", "belief_error"} & set(d)


def test_config_requires_model_for_llm_attackers(tmp_path):
    from adr.experiments.config import ExperimentConfig
    with pytest.raises(ValueError):
        ExperimentConfig(experiment_id="x-exp", scenarios=["S1"], attackers=["A3"], defenders=["D0"])
    cfg = ExperimentConfig(experiment_id="x-exp", scenarios=["S1"], attackers=["A0", "A3"], defenders=["D0"],
                           model=ModelConfig(provider="fake"), reps=2)
    eps = list(cfg.episodes())
    assert sum(e.attacker == "A3" for e in eps) == 2 * cfg.seeds.count and sum(e.attacker == "A0" for e in eps) == cfg.seeds.count
