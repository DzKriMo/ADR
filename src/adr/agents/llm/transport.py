"""The ONLY module in ADR that touches the network (architecture §4.2 S10).

* HTTPS only, host allow-listed to the DeepSeek API; anything else raises before a socket is opened.
* The API key is read from the DEEPSEEK_API_KEY environment variable at call time; it is never stored,
  logged, put in a manifest, or included in an exception message.
* It sends only prompts built from symbolic simulator observations (synthetic identifiers).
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

ALLOWED_HOSTS = frozenset({"api.deepseek.com"})
BASE_URL = "https://api.deepseek.com"
KEY_ENV = "DEEPSEEK_API_KEY"


def check_url(url: str) -> None:
    u = urlparse(url)
    if u.scheme != "https" or u.hostname not in ALLOWED_HOSTS or u.username or u.password:
        raise LLMError("egress_denied")


class DeepSeekClient:
    def __init__(self, cfg: ModelConfig, base_url: str = BASE_URL) -> None:
        self.cfg = cfg
        self.url = base_url.rstrip("/") + "/chat/completions"
        check_url(self.url)

    def complete(self, messages: list[dict], *, purpose: str) -> LLMResponse:
        key = os.environ.get(KEY_ENV, "")
        if not key:
            raise LLMError(f"missing_api_key (set {KEY_ENV})")
        body = json.dumps({
            "model": self.cfg.model_id, "messages": messages, "stream": False,
            "temperature": self.cfg.temperature, "top_p": self.cfg.top_p,
            "max_tokens": self.cfg.max_tokens, "response_format": {"type": "json_object"},
        }).encode("utf-8")
        last = "unknown"
        for attempt in range(self.cfg.max_retries):
            req = urllib.request.Request(self.url, data=body, method="POST", headers={
                "Content-Type": "application/json", "Authorization": "Bearer " + key})
            t0 = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=self.cfg.timeout_s) as r:  # noqa: S310 (host allow-listed above)
                    data = json.loads(r.read().decode("utf-8"))
                lat = (time.monotonic() - t0) * 1000
                text = data["choices"][0]["message"]["content"] or ""
                usage = data.get("usage", {})
                tin, tout = int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0))
                usd = tin / 1e6 * self.cfg.usd_per_mtok_in + tout / 1e6 * self.cfg.usd_per_mtok_out
                return LLMResponse(text, tin, tout, usd, lat, False)
            except urllib.error.HTTPError as e:
                last = f"http_{e.code}"
                if e.code in (400, 401, 402, 403, 404, 422):     # not retryable
                    break
            except (OSError, KeyError, ValueError, json.JSONDecodeError) as e:   # OSError covers URLError, resets, timeouts
                last = e.__class__.__name__
            time.sleep(min(30.0, 2.0 * 2 ** attempt))
        raise LLMError(f"request_failed:{last}")
