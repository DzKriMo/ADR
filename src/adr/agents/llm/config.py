"""Model configuration (architecture §9.9). Frozen per experiment and recorded in every manifest."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ModelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())
    provider: Literal["deepseek", "mistral", "fake"] = "deepseek"
    model_id: str = "deepseek-chat"
    temperature: float = Field(0.2, ge=0.0, le=2.0)
    top_p: float = Field(1.0, gt=0.0, le=1.0)
    max_tokens: int = Field(300, ge=16, le=2000)
    # response cache: "record" = use hit else call+store; "replay" = hit or error; "live" = no cache
    cache_mode: Literal["live", "record", "replay"] = "record"
    cache_path: Optional[str] = "runs/llm_cache.jsonl"
    # USD per million tokens. PROVIDER PRICES CHANGE - verify at https://api-docs.deepseek.com before a campaign.
    usd_per_mtok_in: float = 0.28
    usd_per_mtok_out: float = 0.42
    timeout_s: float = 60.0
    max_retries: int = 6
    belief_probe_every: int = Field(5, ge=0)      # 0 disables probes
    plan_every: int = Field(8, ge=1)
    working_window: int = Field(3, ge=1, le=10)   # last-k (action,status) pairs shown to every LLM variant
    format_retries: int = Field(2, ge=0, le=5)

    def params(self) -> dict:
        return {"temperature": self.temperature, "top_p": self.top_p, "max_tokens": self.max_tokens}
