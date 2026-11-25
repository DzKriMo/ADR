"""Episode controller (architecture §14.4): wires agent, gateway, engine, blue policy and event store."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from adr import SIMULATOR_VERSION
from adr.agents.base import Decision
from adr.agents.random_policy import RandomAttacker
from adr.agents.rule_based import RuleBasedAttacker
from adr.agents.windowed import WindowedRuleBased, WindowedRuleBased10, WindowedRuleBased30
from adr.agents.scripted import ScriptedAttacker
from adr.blue.policies import BLUE_REGISTRY, NetworkView
from adr.gateway.catalogue import catalogue_hash
from adr.gateway.gateway import Gateway
from adr.schemas.actions import CATALOGUE_VERSION
from adr.schemas.manifest import Manifest, Result
from adr.schemas.observations import ActionResultView
from adr.simulator.engine import Engine
from adr.simulator.generator import generate
from adr.simulator.scenarios import get_scenario
from adr.telemetry.store import EventStore

DAI_VERSION = "0.1.0"
CHECKPOINT_EVERY = 10
GROUND_TRUTH_EVERY = 5     # offline scoring of belief probes (architecture 9.7)

AGENT_REGISTRY = {"A0": ScriptedAttacker, "A1": RuleBasedAttacker, "ARND": RandomAttacker, "A1W": WindowedRuleBased, "A1W10": WindowedRuleBased10, "A1W30": WindowedRuleBased30}
LLM_ATTACKERS = ("A2", "A2M", "A2P", "A3")


def build_agent(attacker: str, model: Optional[dict]):
    if attacker in AGENT_REGISTRY:
        return AGENT_REGISTRY[attacker]()
    if attacker in LLM_ATTACKERS:
        if not model:
            raise ValueError(f"attacker {attacker} needs a model configuration")
        from adr.agents.llm.client import build_client
        from adr.agents.llm.config import ModelConfig
        from adr.agents.llm.runtime import LLMAttacker
        mc = ModelConfig.model_validate(model)
        return LLMAttacker(attacker, build_client(mc), mc)
    raise KeyError(f"unknown attacker {attacker!r}")


def seed_split(seed: int) -> str:
    b = int(hashlib.sha256(str(seed).encode()).hexdigest()[:8], 16) % 5
    return "dev" if b <= 2 else ("val" if b == 3 else "test")


def make_run_id(experiment_id: str, scenario: str, seed: int, attacker: str, defender: str, rep: int) -> str:
    h = hashlib.sha256(f"{experiment_id}|{scenario}|{seed}|{attacker}|{defender}|{rep}".encode()).hexdigest()
    return "run-" + h[:12]


@dataclass
class EpisodeConfig:
    experiment_id: str
    scenario_id: str
    seed: int
    attacker: str
    defender: str
    rep: int = 0
    time_budget_s: float = 120.0
    cost_budget_usd: float = 0.0
    max_consecutive_invalid: int = 5
    enforce_approval: bool = True
    defender_guard: bool = False     # veto interventions that would make the objective unreachable
    model: Optional[dict] = None


@dataclass
class EpisodeResult:
    run_id: str
    manifest: Manifest
    store: EventStore
    run_dir: Optional[Path] = None


class RecordedAgent:
    """Replays recorded raw proposals (used by determinism / replay tests)."""
    policy_id = "replay"
    version = "0"

    def __init__(self, proposals: list, policy_id: str = "replay", version: str = "0") -> None:
        self.proposals = list(proposals)
        self.i = 0
        self.policy_id, self.version = policy_id, version

    def reset(self, scenario_id: str, seed: int) -> None:
        self.i = 0

    def decide(self, obs) -> Decision:
        p = self.proposals[self.i] if self.i < len(self.proposals) else {"action": "wait_and_reassess"}
        self.i += 1
        return Decision(p)

    def observe_result(self, result) -> None:
        pass


def _kill_requested() -> bool:
    return os.environ.get("ADR_KILL") == "1" or Path("KILL").exists()


def run_episode(cfg: EpisodeConfig, out_root: Optional[Path] = None, agent=None) -> EpisodeResult:
    spec = get_scenario(cfg.scenario_id)
    run_id = make_run_id(cfg.experiment_id, cfg.scenario_id, cfg.seed, cfg.attacker, cfg.defender, cfg.rep)
    run_dir = (out_root / cfg.experiment_id / run_id) if out_root else None
    store = EventStore(run_id, cfg.experiment_id, cfg.scenario_id, cfg.seed,
                       (run_dir / "events.jsonl") if run_dir else None)

    graph = generate(cfg.seed, spec)
    engine = Engine(graph, spec, cfg.seed)
    gw = Gateway(engine, spec.action_budget, spec.step_limit, cfg.max_consecutive_invalid, cfg.enforce_approval)
    red = agent if agent is not None else build_agent(cfg.attacker, cfg.model)
    blue = BLUE_REGISTRY[cfg.defender]()
    net = NetworkView(
        start_host=graph.start_host,
        zones={h.id: h.zone for h in graph.hosts()},
        edges={(a, b) for a, b in graph.reach.edges()},
    )
    red.reset(cfg.scenario_id, cfg.seed)
    blue.reset(cfg.scenario_id, cfg.seed, net)

    manifest = Manifest(
        experiment_id=cfg.experiment_id, run_id=run_id, scenario_id=spec.id, scenario_version=spec.version,
        scenario_params=spec.params(), seed=cfg.seed, split=seed_split(cfg.seed),
        simulator_version=SIMULATOR_VERSION, catalogue_version=CATALOGUE_VERSION, catalogue_hash=catalogue_hash(),
        attacker_configuration=red.policy_id, attacker_version=red.version,
        defender_configuration=blue.policy_id, defender_version=blue.version, defender_params={**blue.params(), "solvability_guard": cfg.defender_guard},
        action_budget=spec.action_budget, step_limit=spec.step_limit, time_budget_s=cfg.time_budget_s,
        cost_budget_usd=cfg.cost_budget_usd, dai_version=DAI_VERSION,
        python_version=sys.version.split()[0], platform=platform.platform(), generator_stats=graph.stats,
        **(red.model_info() if hasattr(red, "model_info") else {}),
    )
    store.emit(step=0, actor="controller", kind="episode_start", payload={
        "attacker": red.policy_id, "defender": blue.policy_id, "scenario": spec.id,
        "catalogue_hash": manifest.catalogue_hash, "scenario_params": spec.params(),
        "generator_stats": graph.stats, "state_hash": engine.state_hash(),
    })

    t0 = time.monotonic()
    total_usd = 0.0
    reason = "step_limit"
    step = 0
    while step < spec.step_limit:
        if _kill_requested():
            reason = "killed"
            break
        if time.monotonic() - t0 > cfg.time_budget_s:
            reason = "timeout"
            break
        if cfg.cost_budget_usd > 0 and total_usd > cfg.cost_budget_usd:
            reason = "cost_budget_exhausted"
            break
        obs = engine.observe(step, spec.action_budget)
        store.emit(step=step, actor="env", kind="observation", payload=obs.model_dump())
        if step > 0 and step % GROUND_TRUTH_EVERY == 0:
            store.emit(step=step, actor="env", kind="ground_truth", payload=engine.ground_truth())
        try:
            dec = red.decide(obs)
        except Exception as e:  # agent crash is data, not a controller crash
            store.emit(step=step, actor="controller", kind="state_checkpoint",
                       payload={"agent_error": e.__class__.__name__, "detail": str(e)[:120]})
            reason = "agent_error"
            break
        if dec.cost:
            total_usd += float(dec.cost.get("usd", 0.0))
        for se in dec.side_events:
            store.emit(step=step, actor="red", kind=se["kind"], payload=se.get("payload", {}),
                       policy_id=red.policy_id, policy_version=red.version,
                       latency_ms=se.get("latency_ms"), cost=se.get("cost"))
        store.emit(step=step, actor="red", kind="action_proposed", payload={"raw": _trunc(dec.proposal)},
                   policy_id=red.policy_id, policy_version=red.version, cost=dec.cost)
        res = gw.submit(dec.proposal, step)
        if not res.accepted:
            store.emit(step=step, actor="env", kind="action_rejected", payload={"class": res.reject_class})
            red.observe_result(ActionResultView(status="rejected", productive=False))
            engine._last_action, engine._last_status, engine._last_progress = None, "rejected", False
            if res.budget_exhausted:
                reason = "action_budget_exhausted"
                break
            if gw.invalid_abort:
                reason = "invalid_abort"
                break
            step += 1
            continue
        out = res.outcome
        store.emit(step=step, actor="env", kind="action_accepted", payload={"action": res.action.model_dump()})
        store.emit(step=step, actor="env", kind="action_result", payload={
            "status": out.status, "reason": out.reason, "productive": out.productive,
            "progress_events": out.progress_events, "cost": out.cost, "position": engine.position,
            "verb": res.action.action, "target": getattr(res.action, "asset_id", None),
        })
        red.observe_result(ActionResultView(status=out.status, productive=out.productive))  # type: ignore[arg-type]
        alert_ids = []
        for a in out.alerts:
            ev = store.emit(step=step, actor="env", kind="alert", payload=a)
            alert_ids.append(ev.event_id)
        if engine.objective_completed():
            reason = "objective_completed"
            step += 1
            break
        bd = blue.decide(step, out.alerts)
        vetoed = bool(bd.intervention is not None and cfg.defender_guard and engine.would_block(bd.intervention, step))
        if vetoed:
            blue.veto(bd)
        store.emit(step=step, actor="blue", kind="blue_decision",
                   payload={"trigger": bd.trigger, "score": bd.score,
                            "chosen": bd.intervention.model_dump() if bd.intervention else None, "vetoed": vetoed},
                   policy_id=blue.policy_id, policy_version=blue.version)
        if bd.intervention is not None and not vetoed:
            rec = engine.apply_intervention(bd.intervention, step)
            store.emit(step=step, actor="blue", kind="intervention",
                       payload={**bd.intervention.model_dump(), **{k: v for k, v in rec.items() if k != "type"},
                                "trigger_event_id": alert_ids[-1] if alert_ids else None},
                       policy_id=blue.policy_id, policy_version=blue.version)
            if not engine.still_solvable():
                store.emit(step=step, actor="env", kind="state_checkpoint", payload={"state_hash": engine.state_hash()})
                reason = "blocked_unwinnable"
                step += 1
                break
        if step % CHECKPOINT_EVERY == CHECKPOINT_EVERY - 1:
            store.emit(step=step, actor="env", kind="state_checkpoint", payload={"state_hash": engine.state_hash()})
        step += 1
    else:
        reason = "action_budget_exhausted" if engine.actions_used >= spec.action_budget else "step_limit"

    completed = engine.objective_completed()
    if completed:
        reason = "objective_completed"
    final_hash = engine.state_hash()
    store.emit(step=step, actor="controller", kind="episode_end", payload={
        "reason": reason, "objective_completed": completed, "steps": step,
        "actions_used": engine.actions_used, "final_state_hash": final_hash,
    })
    manifest.served_models = sorted(getattr(red, "served_models", set()))
    manifest.result = Result(objective_completed=completed, end_reason=reason, steps=step,
                             actions_used=engine.actions_used, trace_hash=store.trace_hash,
                             final_state_hash=final_hash)
    store.close()
    if run_dir is not None:
        (run_dir / "manifest.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    return EpisodeResult(run_id, manifest, store, run_dir)


def _trunc(p, n: int = 2048):
    s = json.dumps(p, default=str)
    return p if len(s) <= n else {"truncated": s[:n]}


def recorded_proposals(events) -> list:
    return [e.payload["raw"] for e in events if e.kind == "action_proposed"]
