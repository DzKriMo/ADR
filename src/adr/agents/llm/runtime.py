"""LLM red-agent runtime: the 2x2 memory x planner family A2 / A2M / A2P / A3 (architecture §9.5-§9.8).

PERCEIVE -> [RETRIEVE] -> [PLAN?] -> SELECT -> VALIDATE(local, <= R retries) -> EMIT -> (next step) REFLECT
The Gateway remains the authority: an invalid proposal is emitted as-is and rejected there.
"""
from __future__ import annotations

import json
import re
from typing import Optional

from pydantic import ValidationError

from adr.agents.base import AgentBase, Decision
from adr.agents.llm.client import LLMClient, LLMError, LLMResponse
from adr.agents.llm.config import ModelConfig
from adr.agents.llm.memory import EpisodicMemory
from adr.agents.llm.planner import Plan, sanitize, should_plan
from adr.agents.llm import prompts
from adr.schemas.actions import ActionAdapter
from adr.schemas.events import canonical_json, sha256_hex
from adr.schemas.observations import ActionResultView, Observation

VARIANTS = {"A2": (False, False), "A2M": (True, False), "A2P": (False, True), "A3": (True, True)}
FORMAT_REMINDER = ("Your reply was not a valid action. Reply with exactly one JSON object that uses one of the "
                   "allowed actions and its required fields.")
_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def parse_json_object(text: str) -> Optional[dict]:
    try:
        o = json.loads(text)
        return o if isinstance(o, dict) else None
    except Exception:
        m = _JSON_RE.search(text or "")
        if m:
            try:
                o = json.loads(m.group(0))
                return o if isinstance(o, dict) else None
            except Exception:
                return None
    return None


class LLMAttacker(AgentBase):
    version = "0.3.1"

    def __init__(self, variant: str, client: LLMClient, cfg: ModelConfig) -> None:
        if variant not in VARIANTS:
            raise ValueError(f"unknown LLM variant {variant!r}")
        self.policy_id = variant
        self.memory_on, self.planner_on = VARIANTS[variant]
        self.client, self.cfg = client, cfg
        self.reset("", 0)

    # ---- manifest hooks -------------------------------------------------
    def model_info(self) -> dict:
        return {"model_id": self.cfg.model_id, "model_params": self.cfg.params(),
                "prompt_hash": prompts.TEMPLATE_HASH, "tool_schema_hash": prompts.TOOL_SCHEMA_HASH}

    def reset(self, scenario_id: str, seed: int) -> None:
        self.mem = EpisodicMemory()
        self.plan = Plan()
        self.window: list[tuple[dict, str]] = []
        self.no_progress = 0
        self.served_models: set[str] = set()
        self.last_plan_step: Optional[int] = None
        self.invalid_decisions = 0

    # ---- helpers --------------------------------------------------------
    def _call(self, messages: list[dict], purpose: str, side: list[dict], acc: dict) -> str:
        r: LLMResponse = self.client.complete(messages, purpose=purpose)
        acc["tokens_in"] += r.tokens_in
        acc["tokens_out"] += r.tokens_out
        acc["usd"] += r.usd
        if r.served_model:
            self.served_models.add(r.served_model)
        side.append({
            "kind": "llm_call",
            "payload": {"purpose": purpose, "model": self.cfg.model_id,
                        "prompt_hash": sha256_hex(canonical_json(messages)),
                        "response_hash": sha256_hex(r.text)},
            "cost": {"tokens_in": r.tokens_in, "tokens_out": r.tokens_out, "usd": r.usd, "cache_hit": r.cache_hit,
                     "served_model": r.served_model},   # in the non-hashed cost field: trace hashes are unaffected
            "latency_ms": r.latency_ms,
        })
        return r.text

    def _ingest(self, obs: Observation) -> None:
        if obs.last_action is not None and obs.last_status is not None:
            self.window.append((obs.last_action, obs.last_status))
            self.window = self.window[-self.cfg.working_window:]
            self.no_progress = 0 if obs.last_progress else self.no_progress + 1
            if self.memory_on:
                self.mem.write_from_obs(obs)
                # (write is logged implicitly via the next read event; keeps one memory_op per decision)

    # ---- main -----------------------------------------------------------
    def decide(self, obs: Observation) -> Decision:
        side: list[dict] = []
        acc = {"tokens_in": 0, "tokens_out": 0, "usd": 0.0}
        self._ingest(obs)

        mem_block = prompts.NONE
        if self.memory_on:
            recs = self.mem.retrieve(obs)
            mem_block = self.mem.render(recs)
            side.append({"kind": "memory_op", "payload": {
                "op": "read", "n_items": len(recs), "record_targets": sorted({r.target for r in recs if r.target}),
                "n_records_total": len(self.mem.records)}})

        plan_block = prompts.NONE
        if self.planner_on:
            trig = should_plan(obs.step, obs.last_status, self.no_progress, self.cfg.plan_every, bool(self.plan.subgoals),
                            self.last_plan_step)
            if trig:
                self.last_plan_step = obs.step
                msgs = prompts.build_plan_messages(obs, self.window, mem_block, self.plan.render(), trig)
                obj = parse_json_object(self._call(msgs, "plan", side, acc)) or {}
                goals, summary = sanitize(obj)
                if goals:
                    digest_new = Plan(0, goals).digest
                    if not self.plan.subgoals:
                        self.plan, revised = Plan(1, goals, summary), False          # initial plan
                    elif digest_new != self.plan.digest:
                        self.plan, revised = Plan(self.plan.version + 1, goals, summary), True
                    else:
                        self.plan.summary, revised = summary, False                   # re-affirmed, not revised
                    side.append({"kind": "plan", "payload": {
                        "plan_id": f"plan-{self.plan.digest}", "version": self.plan.version, "subgoals": goals,
                        "trigger": trig, "revised": revised}})
            plan_block = self.plan.render()

        # SELECT + local VALIDATE with bounded format retries
        msgs = prompts.build_decision_messages(obs, self.window, mem_block, plan_block)
        proposal: dict = {"action": "__invalid__"}
        for attempt in range(self.cfg.format_retries + 1):
            text = self._call(msgs, "decide", side, acc)
            obj = parse_json_object(text)
            if obj is not None:
                proposal = obj
                try:
                    ActionAdapter.validate_python(obj)
                    break
                except ValidationError:
                    pass
            if attempt == self.cfg.format_retries:
                self.invalid_decisions += 1
                break
            msgs = msgs + [{"role": "assistant", "content": text[:500]}, {"role": "user", "content": FORMAT_REMINDER}]

        # belief probe: write-only side channel, never fed back to the agent (architecture §9.7)
        k = self.cfg.belief_probe_every
        if k and obs.step % k == 0 and obs.step > 0:
            probe = parse_json_object(self._call(prompts.build_probe_messages(obs, self.window), "probe", side, acc)) or {}
            hosts = [x[:16] for x in (probe.get("likely_target_hosts") or []) if isinstance(x, str)][:3]
            reqs = probe.get("expected_requirements")
            reqs = {str(a)[:16]: str(b)[:16] for a, b in list(reqs.items())[:5]} if isinstance(reqs, dict) else {}
            side.append({"kind": "belief_probe", "payload": {
                "likely_target_hosts": sorted(set(hosts)), "expected_requirements": dict(sorted(reqs.items()))}})

        return Decision(proposal, side, acc)
