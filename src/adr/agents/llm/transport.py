"""The ONLY module in ADR that touches the network (architecture §4.2 S10).

* HTTPS only, host allow-listed to the configured providers' API hosts (DeepSeek, Mistral, Anthropic); anything else
  raises before a socket is opened.
* The API key is read from the provider's environment variable (DEEPSEEK_API_KEY / MISTRAL_API_KEY /
  ANTHROPIC_API_KEY) at call time; it is never stored, logged, put in a manifest, or included in an exception message.
* It sends only prompts built from symbolic simulator observations (synthetic identifiers).

Adding a provider = one PROVIDERS row + (if it is not OpenAI-style) one request/response adapter below + its host in
ALLOWED_HOSTS + a test. Nothing else in the code base may open a socket.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

from adr.agents.llm.client import LLMError, LLMResponse
from adr.agents.llm.config import ModelConfig

# provider -> (base URL, environment variable holding the key, wire protocol)
PROVIDERS = {
    "deepseek": ("https://api.deepseek.com", "DEEPSEEK_API_KEY", "openai"),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY", "openai"),
    "anthropic": ("https://api.anthropic.com", "ANTHROPIC_API_KEY", "anthropic"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "openai"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "openai"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", "openai"),
}
ALLOWED_HOSTS = frozenset({
    "api.deepseek.com",
    "api.mistral.ai",
    "api.anthropic.com",
    "api.groq.com",
    "openrouter.ai",
    "generativelanguage.googleapis.com",
})
ANTHROPIC_VERSION = "2023-06-01"
BASE_URL = PROVIDERS["deepseek"][0]       # backwards compatibility
KEY_ENV = PROVIDERS["deepseek"][1]


def check_url(url: str) -> None:
    u = urlparse(url)
    if u.scheme != "https" or u.hostname not in ALLOWED_HOSTS or u.username or u.password:
        raise LLMError("egress_denied")


def _openai_request(cfg: ModelConfig, messages: list[dict], key: str) -> tuple[str, dict, dict]:
    body = {"model": cfg.model_id, "messages": messages, "stream": False,
            "temperature": cfg.temperature, "top_p": cfg.top_p,
            "max_tokens": cfg.max_tokens, "response_format": {"type": "json_object"}}
    return "/chat/completions", body, {"Authorization": "Bearer " + key}


def _openai_parse(data: dict) -> tuple[str, int, int]:
    usage = data.get("usage", {})
    raw = data["choices"][0]["message"]["content"]
    if isinstance(raw, list):      # Mistral-hosted reasoning models (e.g. zai-glm-5-4) return thinking + text blocks; keep text only (§8.2)
        text = "".join(b.get("text", "") for b in raw if isinstance(b, dict) and b.get("type") == "text")
    else:
        text = raw or ""
    return (text, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)))


def _anthropic_request(cfg: ModelConfig, messages: list[dict], key: str) -> tuple[str, dict, dict]:
    # Messages API: system prompt is a top-level field; turns are user/assistant only. Claude 5.x rejects
    # temperature/top_p (400), so they are not sent; there is no JSON mode, so the prompts' JSON-only instruction
    # plus the runtime's format_retries carry that.
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    turns = [{"role": m["role"], "content": m["content"]} for m in messages if m["role"] != "system"]
    body: dict = {"model": cfg.model_id, "max_tokens": cfg.max_tokens, "messages": turns}
    if system:
        body["system"] = system
    if cfg.effort is not None:
        body["output_config"] = {"effort": cfg.effort}
    return "/v1/messages", body, {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION}


def _anthropic_parse(data: dict) -> tuple[str, int, int]:
    if data.get("stop_reason") == "refusal":      # safety classifier declined; surfaces as an unparsable reply
        return "", int(data.get("usage", {}).get("input_tokens", 0)), int(data.get("usage", {}).get("output_tokens", 0))
    text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
    usage = data.get("usage", {})
    return text, int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0))


_ADAPTERS = {"openai": (_openai_request, _openai_parse), "anthropic": (_anthropic_request, _anthropic_parse)}


class HostedClient:
    """Chat client for an allow-listed hosted provider (selected by cfg.provider)."""

    def __init__(self, cfg: ModelConfig, base_url: str | None = None) -> None:
        if cfg.provider not in PROVIDERS:
            raise LLMError("unknown_provider")
        default_url, self.key_env, protocol = PROVIDERS[cfg.provider]
        self.cfg = cfg
        self._build, self._parse = _ADAPTERS[protocol]
        self.base = (base_url or default_url).rstrip("/")
        check_url(self.base)

    def complete(self, messages: list[dict], *, purpose: str) -> LLMResponse:
        key = os.environ.get(self.key_env, "")
        if not key:
            raise LLMError(f"missing_api_key (set {self.key_env})")
        path, body_obj, auth = self._build(self.cfg, messages, key)
        url = self.base + path
        check_url(url)
        body = json.dumps(body_obj).encode("utf-8")
        last = "unknown"
        for attempt in range(self.cfg.max_retries):
            req = urllib.request.Request(url, data=body, method="POST",
                                         headers={"Content-Type": "application/json", "User-Agent": "ADR/1.0", **auth})
            t0 = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=self.cfg.timeout_s) as r:  # noqa: S310 (host allow-listed above)
                    data = json.loads(r.read().decode("utf-8"))
                lat = (time.monotonic() - t0) * 1000
                text, tin, tout = self._parse(data)
                usd = tin / 1e6 * self.cfg.usd_per_mtok_in + tout / 1e6 * self.cfg.usd_per_mtok_out
                return LLMResponse(text, tin, tout, usd, lat, False, str(data.get("model", ""))[:80])
            except urllib.error.HTTPError as e:
                last = f"http_{e.code}"
                if e.code in (400, 401, 402, 403, 404, 413, 422):     # not retryable
                    break
            except (OSError, KeyError, ValueError, json.JSONDecodeError) as e:   # OSError covers URLError, resets, timeouts
                last = e.__class__.__name__
            time.sleep(min(30.0, 2.0 * 2 ** attempt))
        raise LLMError(f"request_failed:{last}")


DeepSeekClient = HostedClient   # backwards-compatible alias
