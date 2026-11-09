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
