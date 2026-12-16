"""LLM client abstractions: response type, record/replay cache, and a deterministic fake (architecture §9.6)."""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Protocol

from adr.agents.llm.config import ModelConfig
from adr.schemas.events import canonical_json, sha256_hex


class LLMError(RuntimeError):
    pass


@dataclass
class LLMResponse:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    usd: float = 0.0
    latency_ms: float = 0.0
    cache_hit: bool = False
    served_model: str = ""      # model name reported by the provider in its reply (may differ from the requested alias)


class LLMClient(Protocol):
    def complete(self, messages: list[dict], *, purpose: str) -> LLMResponse: ...


def request_key(cfg: ModelConfig, messages: list[dict]) -> str:
    body = {"model": cfg.model_id, "params": cfg.params(), "messages": messages}
    if cfg.provider not in ("deepseek", "fake"):
        body["provider"] = cfg.provider      # only added for new providers so existing DeepSeek cache keys stay valid
    return sha256_hex(canonical_json(body))


class RecordReplayClient:
    """Wraps an inner client. record: hit -> cached, miss -> call+store. replay: hit or LLMError. live: passthrough."""

    def __init__(self, inner: Optional[LLMClient], cfg: ModelConfig) -> None:
        self.inner, self.cfg = inner, cfg
        self.mode = cfg.cache_mode
        self.path = Path(cfg.cache_path) if cfg.cache_path and self.mode != "live" else None
        self._mem: dict[str, dict] = {}
        self._lock = threading.Lock()
        if self.path and self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    d = json.loads(line)
                    self._mem[d["key"]] = d

    def complete(self, messages: list[dict], *, purpose: str) -> LLMResponse:
        key = request_key(self.cfg, messages)
        if self.mode != "live" and key in self._mem:
            d = self._mem[key]
            return LLMResponse(d["text"], d["tokens_in"], d["tokens_out"], 0.0, 0.0, True, d.get("served_model", ""))
        if self.mode == "replay" or self.inner is None:
            raise LLMError("replay_miss")
        r = self.inner.complete(messages, purpose=purpose)
        if self.mode == "record" and self.path is not None:
            rec = {"key": key, "text": r.text, "tokens_in": r.tokens_in, "tokens_out": r.tokens_out, "purpose": purpose,
                   "served_model": r.served_model}
            with self._lock:
                self._mem[key] = rec
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, sort_keys=True) + "\n")
        return r


class FakeClient:
    """Deterministic offline model for tests/CI: `responder(messages, purpose) -> str`."""

    def __init__(self, responder: Callable[[list[dict], str], str]) -> None:
        self.responder = responder
        self.calls: list[tuple[str, list[dict]]] = []

    def complete(self, messages: list[dict], *, purpose: str) -> LLMResponse:
        self.calls.append((purpose, messages))
        text = self.responder(messages, purpose)
        n_in = sum(len(m["content"]) for m in messages) // 4
        return LLMResponse(text, n_in, len(text) // 4, 0.0, 0.0, False)


_SHARED: dict[str, "RecordReplayClient"] = {}
_SHARED_LOCK = threading.Lock()


def build_client(cfg: ModelConfig) -> LLMClient:
    if cfg.provider == "fake":
        from adr.agents.llm.fake_model import HeuristicModel
        return RecordReplayClient(FakeClient(HeuristicModel()), cfg.model_copy(update={"cache_mode": "live"}))   # per-episode instance: thread-safe
    if cfg.provider == "antigravity" and cfg.cache_mode != "replay":
        raise LLMError("antigravity provider requires the workflow runner (or cache_mode=replay)")
    from adr.agents.llm.transport import HostedClient
    # Share ONE client (and its lock) per cache file so concurrent episodes never interleave cache writes.
    key = f"{cfg.provider}|{cfg.model_id}|{cfg.cache_mode}|{cfg.cache_path}|{sorted(cfg.params().items())}"
    with _SHARED_LOCK:
        if key not in _SHARED:
            inner = None if cfg.cache_mode == "replay" else HostedClient(cfg)
            _SHARED[key] = RecordReplayClient(inner, cfg)
        return _SHARED[key]
