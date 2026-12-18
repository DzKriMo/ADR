import pytest
import json

from adr.agents.llm.client import FakeClient, LLMError
from adr.agents.llm.config import ModelConfig
from adr.agents.llm.runtime import LLMAttacker
from adr.cli import archive_agent_errors
from adr.experiments.config import ExperimentConfig
from adr.experiments.episode import EpisodeConfig, run_episode


def _boom(m, p):
    raise LLMError("request_failed:URLError")


def test_agent_error_runs_are_archived_not_deleted_and_can_rerun(tmp_path):
    cfg = ExperimentConfig(experiment_id="rr-test", scenarios=["S1"], attackers=["A2"], defenders=["D0"],
                           seeds={"split": "dev", "count": 1}, model=ModelConfig(provider="fake"))
    ep = next(iter(cfg.episodes()))
    bad = run_episode(ep, tmp_path, agent=LLMAttacker("A2", FakeClient(_boom), ModelConfig(provider="fake")))
    assert bad.manifest.result.end_reason == "agent_error"
    assert archive_agent_errors(cfg, tmp_path) == 1
    archived = tmp_path / "rr-test" / "_failed" / bad.run_id / "events.jsonl"
    assert archived.exists() and not (tmp_path / "rr-test" / bad.run_id).exists()
    good = run_episode(ep, tmp_path)                       # same run_id is free again
    assert good.run_id == bad.run_id and good.manifest.result.end_reason != "agent_error"
    assert archive_agent_errors(cfg, tmp_path) == 0        # finished runs are never archived


def test_transport_catches_connection_resets_and_retries(monkeypatch):
    import urllib.request
    from adr.agents.llm.transport import DeepSeekClient
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    monkeypatch.setattr("time.sleep", lambda s: None)
    calls = {"n": 0}

    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self):
            return json.dumps({"choices": [{"message": {"content": "{}"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}).encode()

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionResetError(10054, "forcibly closed")
        return Resp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    r = DeepSeekClient(ModelConfig()).complete([{"role": "user", "content": "x"}], purpose="decide")
    assert r.text == "{}" and calls["n"] == 3


def test_mistral_provider_uses_its_own_key_host_and_cache_namespace(monkeypatch):
    import urllib.request
    from adr.agents.llm.client import request_key
    from adr.agents.llm.transport import HostedClient
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-wrong-provider")
    cfg = ModelConfig(provider="mistral", model_id="mistral-small-2603")
    with pytest.raises(LLMError, match="MISTRAL_API_KEY"):          # a DeepSeek key is never sent to Mistral
        HostedClient(cfg).complete([{"role": "user", "content": "x"}], purpose="decide")
    seen = {}

    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self):
            return json.dumps({"choices": [{"message": {"content": "{}"}}], "usage": {"prompt_tokens": 3, "completion_tokens": 1}}).encode()

    def fake_urlopen(req, timeout=None):
        seen["url"], seen["auth"] = req.full_url, req.get_header("Authorization")
        return Resp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("MISTRAL_API_KEY", "m-test")
    HostedClient(cfg).complete([{"role": "user", "content": "x"}], purpose="decide")
    assert seen["url"] == "https://api.mistral.ai/v1/chat/completions" and seen["auth"] == "Bearer m-test"
    m = [{"role": "user", "content": "x"}]
    assert request_key(cfg, m) != request_key(cfg.model_copy(update={"provider": "deepseek"}), m)   # separate cache namespaces
    assert request_key(ModelConfig(), m) == request_key(ModelConfig(provider="deepseek"), m)       # DeepSeek keys unchanged


def test_anthropic_provider_wire_format_key_and_cache_namespace(monkeypatch):
    import urllib.request
    from adr.agents.llm.client import request_key
    from adr.agents.llm.transport import HostedClient
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-wrong-provider")
    cfg = ModelConfig(provider="anthropic", model_id="claude-haiku-5-5", max_tokens=1500, effort="low",
                      usd_per_mtok_in=0.10, usd_per_mtok_out=0.50)
    msgs = [{"role": "system", "content": "sys"}, {"role": "user", "content": "x"}]
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):        # another provider's key is never sent to Anthropic
        HostedClient(cfg).complete(msgs, purpose="decide")
    seen = {}

    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self):
            return json.dumps({"model": "claude-haiku-5-5", "stop_reason": "end_turn",
                               "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "{}"}],
                               "usage": {"input_tokens": 10, "output_tokens": 2}}).encode()

    def fake_urlopen(req, timeout=None):
        seen["url"], seen["key"] = req.full_url, req.get_header("X-api-key")
        seen["ver"], seen["auth"] = req.get_header("Anthropic-version"), req.get_header("Authorization")
        seen["body"] = json.loads(req.data)
        return Resp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-test")
    r = HostedClient(cfg).complete(msgs, purpose="decide")
    assert seen["url"] == "https://api.anthropic.com/v1/messages" and seen["key"] == "a-test" and seen["auth"] is None
    b = seen["body"]
    assert b["system"] == "sys" and b["messages"] == [{"role": "user", "content": "x"}]
    assert b["output_config"] == {"effort": "low"} and "temperature" not in b and "top_p" not in b
    assert r.text == "{}" and (r.tokens_in, r.tokens_out) == (10, 2) and r.served_model == "claude-haiku-5-5"
    m = [{"role": "user", "content": "x"}]
    assert request_key(cfg, m) != request_key(cfg.model_copy(update={"effort": "high"}), m)       # effort is in the cache key
    assert request_key(ModelConfig(), m) == request_key(ModelConfig(provider="deepseek"), m)       # DeepSeek keys unchanged


def test_interrupted_run_without_manifest_is_archived_and_can_rerun(tmp_path):
    from adr.agents.llm.client import FakeClient
    cfg = ExperimentConfig(experiment_id="rr-partial", scenarios=["S1"], attackers=["A0"], defenders=["D0"],
                           seeds={"split": "dev", "count": 1})
    ep = next(iter(cfg.episodes()))
    done = run_episode(ep, tmp_path)
    (tmp_path / "rr-partial" / done.run_id / "manifest.json").unlink()      # simulate a run killed before it wrote its manifest
    assert archive_agent_errors(cfg, tmp_path) == 1
    assert (tmp_path / "rr-partial" / "_failed" / done.run_id / "events.jsonl").exists()
    again = run_episode(ep, tmp_path)
    assert again.manifest.result.trace_hash == done.manifest.result.trace_hash


def test_repeated_failures_of_the_same_episode_keep_every_attempt(tmp_path):
    cfg = ExperimentConfig(experiment_id="rr-twice", scenarios=["S1"], attackers=["A0"], defenders=["D0"],
                           seeds={"split": "dev", "count": 1})
    ep = next(iter(cfg.episodes()))
    for _ in range(3):
        r = run_episode(ep, tmp_path)
        (tmp_path / "rr-twice" / r.run_id / "manifest.json").unlink()
        assert archive_agent_errors(cfg, tmp_path) == 1
    kept = sorted(p.name for p in (tmp_path / "rr-twice" / "_failed").iterdir())
    assert len(kept) == 3 and kept[0] == r.run_id


def test_verify_and_dai_ignore_archived_failed_attempts(tmp_path):
    from adr.cli import _run_dirs
    cfg = ExperimentConfig(experiment_id="rr-ignore", scenarios=["S1"], attackers=["A0"], defenders=["D0"],
                           seeds={"split": "dev", "count": 1})
    ep = next(iter(cfg.episodes()))
    r = run_episode(ep, tmp_path)
    (tmp_path / "rr-ignore" / r.run_id / "manifest.json").unlink()
    archive_agent_errors(cfg, tmp_path)
    run_episode(ep, tmp_path)
    dirs = _run_dirs(tmp_path / "rr-ignore")
    assert len(dirs) == 1 and "_failed" not in dirs[0].parts


def test_served_model_is_recorded_in_cache_events_and_manifest_without_changing_trace_hash(monkeypatch, tmp_path):
    import urllib.request
    from adr.agents.llm.client import RecordReplayClient
    from adr.agents.llm.transport import HostedClient
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")

    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self):
            return json.dumps({"model": "backing-model-x", "choices": [{"message": {"content": "{}"}}],
                               "usage": {"prompt_tokens": 2, "completion_tokens": 1}}).encode()

    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: Resp())
    cfg = ModelConfig(cache_mode="record", cache_path=str(tmp_path / "c.jsonl"))
    c = RecordReplayClient(HostedClient(cfg), cfg)
    msgs = [{"role": "user", "content": "x"}]
    assert c.complete(msgs, purpose="decide").served_model == "backing-model-x"
    hit = c.complete(msgs, purpose="decide")
    assert hit.cache_hit and hit.served_model == "backing-model-x"          # survives replay

    # end to end: a fake client that reports a served model -> manifest records it; trace hash identical to a run without it
    from adr.agents.llm.client import FakeClient, LLMResponse
    from adr.agents.llm.fake_model import HeuristicModel
    from adr.agents.llm.runtime import LLMAttacker

    class Tagged:
        def __init__(self, tag):
            self.m, self.tag = HeuristicModel(), tag
        def complete(self, messages, *, purpose):
            return LLMResponse(self.m(messages, purpose), 5, 1, 0.0, 0.0, False, self.tag)

    mc = ModelConfig(provider="fake", belief_probe_every=0)
    a = run_episode(EpisodeConfig("sm", "S1", 1, "A3", "D0"), agent=LLMAttacker("A3", Tagged("served-v1"), mc))
    b = run_episode(EpisodeConfig("sm", "S1", 1, "A3", "D0"), agent=LLMAttacker("A3", Tagged(""), mc))
    assert a.manifest.served_models == ["served-v1"] and b.manifest.served_models == []
    assert a.manifest.result.trace_hash == b.manifest.result.trace_hash


def test_antigravity_provider_cache_namespace_and_replay(tmp_path):
    from adr.agents.llm.client import RecordReplayClient, build_client, request_key
    cache = tmp_path / "ag_cache.jsonl"
    cfg = ModelConfig(provider="antigravity", model_id="antigravity-gemini-flash-lite",
                      cache_mode="record", cache_path=str(cache), belief_probe_every=0)
    m = [{"role": "user", "content": "x"}]
    assert request_key(cfg, m) != request_key(cfg.model_copy(update={"provider": "deepseek"}), m)
    with pytest.raises(LLMError, match="antigravity provider"):
        build_client(cfg)
    # Seed cache and verify offline replay works through build_client without network
    rec = {"key": request_key(cfg, m), "text": '{"action":"wait_and_reassess"}',
           "tokens_in": 4, "tokens_out": 4, "purpose": "decide", "served_model": "antigravity:tier:flash_lite"}
    cache.write_text(json.dumps(rec, sort_keys=True) + "\n", encoding="utf-8")
    rep = build_client(cfg.model_copy(update={"cache_mode": "replay"}))
    r = rep.complete(m, purpose="decide")
    assert r.cache_hit and r.text == rec["text"] and r.served_model == "antigravity:tier:flash_lite"


def test_openai_parse_extracts_text_blocks_and_discards_thinking():
    from adr.agents.llm.transport import _openai_parse
    data = {
        "choices": [{"message": {"content": [
            {"type": "thinking", "thinking": [{"type": "text", "text": "private chain of thought"}]},
            {"type": "text", "text": '{"action":"wait_and_reassess"}'},
        ]}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 8},
    }
    text, tin, tout = _openai_parse(data)
    assert text == '{"action":"wait_and_reassess"}' and "private" not in text and (tin, tout) == (12, 8)


def test_new_openai_compatible_providers_key_env_and_egress(monkeypatch):
    import urllib.request
    from adr.agents.llm.transport import HostedClient

    for prov, env, expected_url in (
        ("groq", "GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions"),
        ("openrouter", "OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/chat/completions"),
        ("gemini", "GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"),
    ):
        monkeypatch.delenv(env, raising=False)
        cfg = ModelConfig(provider=prov, model_id="m-test", cache_mode="live")
        with pytest.raises(LLMError, match=env):
            HostedClient(cfg).complete([{"role": "user", "content": "hi"}], purpose="decide")
        seen = {}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self):
                return json.dumps({"model": "m-served", "choices": [{"message": {"content": "{}"}}],
                                   "usage": {"prompt_tokens": 3, "completion_tokens": 2}}).encode()

        def fake_open(req, timeout=None):
            seen["url"] = req.full_url
            seen["auth"] = req.get_header("Authorization")
            return Resp()

        monkeypatch.setenv(env, "k-test")
        monkeypatch.setattr(urllib.request, "urlopen", fake_open)
        r = HostedClient(cfg).complete([{"role": "user", "content": "hi"}], purpose="decide")
        assert seen["url"] == expected_url and seen["auth"] == "Bearer k-test" and r.served_model == "m-served"
