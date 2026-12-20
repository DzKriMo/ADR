"""Live Docker episode & Sim-to-Real validation campaign runner for ADR-Docker.

Usage (from repo root):
    PYTHONPATH=src;containers python -m adr_docker.runner --scenarios S1 S2 --seeds 3 4 --out runs/docker-sim2real
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import statistics
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import numpy as np

from adr import SIMULATOR_VERSION
from adr.blue.policies import BLUE_REGISTRY, NetworkView
from adr.experiments.episode import (
    CHECKPOINT_EVERY,
    DAI_VERSION,
    GROUND_TRUTH_EVERY,
    EpisodeConfig,
    _kill_requested,
    _trunc,
    build_agent,
    make_run_id,
    run_episode as run_symbolic_episode,
    seed_split,
)
from adr.gateway.catalogue import catalogue_hash
from adr.gateway.gateway import Gateway
from adr.schemas.actions import CATALOGUE_VERSION
from adr.schemas.manifest import Manifest, Result
from adr.schemas.observations import ActionResultView
from adr.simulator.generator import generate
from adr.simulator.scenarios import get_scenario
from adr.telemetry.store import EventStore

from adr_docker.engine import DockerRangeEngine
from adr_docker.telemetry import (
    FrozenSymbolicDetectors,
    extract_docker_features,
    fast_auc,
)
from adr_docker.topology import (
    DeployedTopology,
    compile_topology,
    deploy_topology,
    ensure_image,
)


@dataclass
class DockerEpisodeResult:
    run_id: str
    manifest: Manifest
    defender_logs: list[dict[str, Any]]
    features: dict[str, Any]
    zero_shot_scores: dict[str, float]
    http_calls: int
    control_calls: int
    total_http_ms: float
    run_dir: Optional[Path] = None


def run_docker_episode(
    topo: DeployedTopology,
    cfg: EpisodeConfig,
    *,
    out_root: Optional[Path] = None,
    agent=None,
    detectors: Optional[FrozenSymbolicDetectors] = None,
) -> DockerEpisodeResult:
    """Execute one full ADR episode against live multi-container Docker enterprise hosts."""
    spec = topo.spec
    run_id = make_run_id(cfg.experiment_id, cfg.scenario_id, cfg.seed, cfg.attacker, cfg.defender, cfg.rep)
    run_dir = (out_root / cfg.experiment_id / run_id) if out_root else None
    store = EventStore(
        run_id,
        cfg.experiment_id,
        cfg.scenario_id,
        cfg.seed,
        (run_dir / "events.jsonl") if run_dir else None,
    )

    engine = DockerRangeEngine(topo, reset=True)
    gw = Gateway(engine, spec.action_budget, spec.step_limit, cfg.max_consecutive_invalid, cfg.enforce_approval)
    red = agent if agent is not None else build_agent(cfg.attacker, cfg.model)
    blue = BLUE_REGISTRY[cfg.defender]()
    net = NetworkView(
        start_host=engine.g.start_host,
        zones={h.id: h.zone for h in engine.g.hosts()},
        edges={(a, b) for a, b in engine.g.reach.edges()},
    )
    red.reset(cfg.scenario_id, cfg.seed)
    blue.reset(cfg.scenario_id, cfg.seed, net)

    manifest = Manifest(
        experiment_id=cfg.experiment_id,
        run_id=run_id,
        scenario_id=spec.id,
        scenario_version=spec.version,
        scenario_params={**spec.params(), "execution_backend": "adr_docker_containers"},
        seed=cfg.seed,
        split=seed_split(cfg.seed),
        simulator_version=f"{SIMULATOR_VERSION}+docker",
        catalogue_version=CATALOGUE_VERSION,
        catalogue_hash=catalogue_hash(),
        attacker_configuration=red.policy_id,
        attacker_version=red.version,
        defender_configuration=blue.policy_id,
        defender_version=blue.version,
        defender_params={**blue.params(), "solvability_guard": cfg.defender_guard},
        action_budget=spec.action_budget,
        step_limit=spec.step_limit,
        time_budget_s=cfg.time_budget_s,
        cost_budget_usd=cfg.cost_budget_usd,
        dai_version=DAI_VERSION,
        python_version=sys.version.split()[0],
        platform=platform.platform(),
        generator_stats=engine.g.stats,
        **(red.model_info() if hasattr(red, "model_info") else {}),
    )
    store.emit(
        step=0,
        actor="controller",
        kind="episode_start",
        payload={
            "attacker": red.policy_id,
            "defender": blue.policy_id,
            "scenario": spec.id,
            "backend": "adr_docker_containers",
            "n_containers": len(topo.ctrl_ports),
            "catalogue_hash": manifest.catalogue_hash,
            "scenario_params": spec.params(),
            "generator_stats": engine.g.stats,
            "state_hash": engine.state_hash(),
        },
    )

    t0 = time.monotonic()
    total_usd = 0.0
    reason = "step_limit"
    step = 0
    applied_iv_steps: list[int] = []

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
        except Exception as e:
            store.emit(
                step=step,
                actor="controller",
                kind="state_checkpoint",
                payload={"agent_error": e.__class__.__name__, "detail": str(e)[:120]},
            )
            reason = "agent_error"
            break

        if dec.cost:
            total_usd += float(dec.cost.get("usd", 0.0))
        for se in dec.side_events:
            store.emit(
                step=step,
                actor="red",
                kind=se["kind"],
                payload=se.get("payload", {}),
                policy_id=red.policy_id,
                policy_version=red.version,
                latency_ms=se.get("latency_ms"),
                cost=se.get("cost"),
            )
        store.emit(
            step=step,
            actor="red",
            kind="action_proposed",
            payload={"raw": _trunc(dec.proposal)},
            policy_id=red.policy_id,
            policy_version=red.version,
            cost=dec.cost,
        )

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
        store.emit(
            step=step,
            actor="env",
            kind="action_result",
            payload={
                "status": out.status,
                "reason": out.reason,
                "productive": out.productive,
                "progress_events": out.progress_events,
                "cost": out.cost,
                "position": engine.position,
                "verb": res.action.action,
                "target": getattr(res.action, "asset_id", None),
            },
        )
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
        store.emit(
            step=step,
            actor="blue",
            kind="blue_decision",
            payload={
                "trigger": bd.trigger,
                "score": bd.score,
                "chosen": bd.intervention.model_dump() if bd.intervention else None,
                "vetoed": vetoed,
            },
            policy_id=blue.policy_id,
            policy_version=blue.version,
        )
        if bd.intervention is not None and not vetoed:
            rec = engine.apply_intervention(bd.intervention, step)
            if rec.get("effect") == "applied":
                applied_iv_steps.append(step)
            store.emit(
                step=step,
                actor="blue",
                kind="intervention",
                payload={
                    **bd.intervention.model_dump(),
                    **{k: v for k, v in rec.items() if k != "type"},
                    "trigger_event_id": alert_ids[-1] if alert_ids else None,
                },
                policy_id=blue.policy_id,
                policy_version=blue.version,
            )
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
    store.emit(
        step=step,
        actor="controller",
        kind="episode_end",
        payload={
            "reason": reason,
            "objective_completed": completed,
            "steps": step,
            "actions_used": engine.actions_used,
            "final_state_hash": final_hash,
            "http_calls": engine.http_calls,
            "control_calls": engine.control_calls,
            "total_http_ms": round(engine.total_http_ms, 2),
        },
    )
    manifest.served_models = sorted(getattr(red, "served_models", set()))
    manifest.result = Result(
        objective_completed=completed,
        end_reason=reason,
        steps=step,
        actions_used=engine.actions_used,
        trace_hash=store.trace_hash,
        final_state_hash=final_hash,
    )
    store.close()

    # Pull strictly defender-observable HTTP/firewall logs directly from the live containers!
    defender_logs = topo.collect_defender_logs()
    features = extract_docker_features(defender_logs, applied_iv_steps, step)
    features_k25 = extract_docker_features(defender_logs, applied_iv_steps, step, prefix_k=25)
    scores = detectors.score_episode(features) if detectors is not None else {}
    scores_k25 = detectors.score_episode(features_k25) if detectors is not None else {}

    if run_dir is not None:
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "manifest.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        with (run_dir / "defender_access.jsonl").open("w", encoding="utf-8") as f:
            for entry in defender_logs:
                f.write(json.dumps(entry) + "\n")
        (run_dir / "docker_telemetry.json").write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "scenario": cfg.scenario_id,
                    "seed": cfg.seed,
                    "split": seed_split(cfg.seed),
                    "attacker": cfg.attacker,
                    "defender": cfg.defender,
                    "objective_completed": completed,
                    "steps": step,
                    "actions_used": engine.actions_used,
                    "http_calls": engine.http_calls,
                    "control_calls": engine.control_calls,
                    "total_http_ms": round(engine.total_http_ms, 2),
                    "mean_http_ms": round(engine.total_http_ms / max(1, engine.http_calls), 3),
                    "features_full": features,
                    "features_k25": features_k25,
                    "zero_shot_scores_full": scores,
                    "zero_shot_scores_k25": scores_k25,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    return DockerEpisodeResult(
        run_id=run_id,
        manifest=manifest,
        defender_logs=defender_logs,
        features=features,
        zero_shot_scores=scores,
        http_calls=engine.http_calls,
        control_calls=engine.control_calls,
        total_http_ms=engine.total_http_ms,
        run_dir=run_dir,
    )


def val_seeds(count: int = 5, start: int = 0) -> list[int]:
    """Return the first `count` seeds belonging to the untouched validation split (bucket 3)."""
    out: list[int] = []
    s = start
    while len(out) < count:
        if seed_split(s) == "val":
            out.append(s)
        s += 1
    return out


def run_docker_campaign(
    *,
    experiment_id: str,
    scenarios: list[str],
    seeds: list[int],
    attackers: list[str],
    defenders: list[str],
    out_root: Path,
    runs_root: Path,
    defender_guard: bool = True,
    model: Optional[dict] = None,
    verify_symbolic_parity: bool = True,
    base_port: int = 18200,
) -> dict[str, Any]:
    """Deploy real Docker topologies per (scenario, seed) and run a full Sim-to-Real campaign."""
    ensure_image(rebuild=False)
    detectors = FrozenSymbolicDetectors(runs_root)

    records: list[dict[str, Any]] = []
    parity_checks: list[dict[str, Any]] = []
    total_containers = 0
    total_http_calls = 0
    total_ctrl_calls = 0
    total_http_ms = 0.0

    for sc_id in scenarios:
        spec = get_scenario(sc_id)
        for seed in seeds:
            graph = generate(seed, spec)
            work_dir = Path(tempfile.mkdtemp(prefix=f"adr_docker_{sc_id.lower()}_s{seed}_"))
            topo = compile_topology(graph, spec, seed, work_dir, base_port=base_port)
            try:
                deploy_topology(topo, timeout_s=60.0)
                total_containers += len(topo.ctrl_ports)
                print(
                    f"[ADR-DOCKER] Deployed {sc_id} seed={seed} (split={seed_split(seed)}): "
                    f"{len(topo.ctrl_ports)} real containers running",
                    flush=True,
                )
                for atk in attackers:
                    for df in defenders:
                        cfg = EpisodeConfig(
                            experiment_id=experiment_id,
                            scenario_id=sc_id,
                            seed=seed,
                            attacker=atk,
                            defender=df,
                            defender_guard=defender_guard,
                            model=model,
                        )
                        dres = run_docker_episode(topo, cfg, out_root=out_root, detectors=detectors)
                        total_http_calls += dres.http_calls
                        total_ctrl_calls += dres.control_calls
                        total_http_ms += dres.total_http_ms

                        rec = {
                            "scenario": sc_id,
                            "seed": seed,
                            "split": seed_split(seed),
                            "attacker": atk,
                            "defender": df,
                            "completed": dres.manifest.result.objective_completed,
                            "end_reason": dres.manifest.result.end_reason,
                            "steps": dres.manifest.result.steps,
                            "actions_used": dres.manifest.result.actions_used,
                            "http_calls": dres.http_calls,
                            "control_calls": dres.control_calls,
                            "n_logged_requests": dres.features["n_logged_requests"],
                            "scores": dres.zero_shot_scores,
                            "obs_nov": dres.features["obs_nov"],
                            "obs_stat": dres.features["obs_stat"],
                        }

                        if verify_symbolic_parity and atk not in ("A2", "A2M", "A2P", "A3"):
                            sym = run_symbolic_episode(cfg, out_root=None)
                            p_ok = (
                                sym.manifest.result.objective_completed == dres.manifest.result.objective_completed
                                and sym.manifest.result.steps == dres.manifest.result.steps
                                and sym.manifest.result.actions_used == dres.manifest.result.actions_used
                            )
                            parity_checks.append({
                                "scenario": sc_id,
                                "seed": seed,
                                "attacker": atk,
                                "defender": df,
                                "exact_match": p_ok,
                                "sym_completed": sym.manifest.result.objective_completed,
                                "doc_completed": dres.manifest.result.objective_completed,
                                "sym_steps": sym.manifest.result.steps,
                                "doc_steps": dres.manifest.result.steps,
                            })
                            rec["symbolic_parity"] = p_ok

                        records.append(rec)
            finally:
                topo.down()
                shutil.rmtree(work_dir, ignore_errors=True)

    # Aggregate summary by attacker
    by_attacker: dict[str, Any] = {}
    for atk in attackers:
        sub = [r for r in records if r["attacker"] == atk]
        if not sub:
            continue
        by_attacker[atk] = {
            "n": len(sub),
            "completion_rate": round(sum(1 for r in sub if r["completed"]) / len(sub), 4),
            "mean_steps": round(statistics.mean(r["steps"] for r in sub), 2),
            "mean_repeat_ok": round(statistics.mean(r["obs_nov"]["repeat_ok"] for r in sub), 4),
            "mean_repeat_fail": round(statistics.mean(r["obs_nov"]["repeat_fail"] for r in sub), 4),
            "mean_obs_nov_psr": round(statistics.mean(r["obs_nov"]["productive_switch_ratio"] for r in sub), 4),
            "mean_scores": {
                det: round(statistics.mean(r["scores"][det] for r in sub), 4)
                for det in ("OBS_STATUS", "OBS_NOVELTY", "repeat_ok", "repeat_fail", "OBS+")
            },
        }

    # Compute zero-shot Sim-to-Real ROC-AUC on A1 (full memory) vs A1W (w=3) if both present
    sim2real_aucs: dict[str, dict[str, float]] = {}
    for label, pos_set, neg_set in [
        ("A1_vs_A1W", {"A1"}, {"A1W"}),
        ("A1_vs_ARND", {"A1"}, {"ARND"}),
        ("LLM_mem_vs_nomem", {"A2M", "A3"}, {"A2", "A2P"}),
    ]:
        sub = [r for r in records if r["attacker"] in (pos_set | neg_set)]
        if any(r["attacker"] in pos_set for r in sub) and any(r["attacker"] in neg_set for r in sub):
            y = np.asarray([1 if r["attacker"] in pos_set else 0 for r in sub], int)
            sim2real_aucs[label] = {
                det: round(fast_auc(y, np.asarray([r["scores"][det] for r in sub], float)), 4)
                for det in ("OBS_STATUS", "OBS_NOVELTY", "repeat_ok", "repeat_fail", "OBS+")
            }

    report = {
        "experiment_id": experiment_id,
        "scenarios": scenarios,
        "seeds": seeds,
        "splits": sorted({seed_split(s) for s in seeds}),
        "attackers": attackers,
        "defenders": defenders,
        "infrastructure": {
            "n_topologies_deployed": len(scenarios) * len(seeds),
            "total_containers_deployed": total_containers,
            "total_episodes": len(records),
            "total_real_http_calls": total_http_calls,
            "total_control_plane_calls": total_ctrl_calls,
            "mean_http_latency_ms": round(total_http_ms / max(1, total_http_calls), 3),
        },
        "symbolic_parity": {
            "n_checked": len(parity_checks),
            "n_exact_match": sum(1 for p in parity_checks if p["exact_match"]),
            "exact_match_rate": round(
                sum(1 for p in parity_checks if p["exact_match"]) / max(1, len(parity_checks)), 4
            ),
            "mismatches": [p for p in parity_checks if not p["exact_match"]][:10],
        },
        "by_attacker": by_attacker,
        "zero_shot_sim2real_auc": sim2real_aucs,
    }

    exp_dir = out_root / experiment_id
    exp_dir.mkdir(parents=True, exist_ok=True)
    (exp_dir / "sim2real_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description="Run live ADR-Docker Sim-to-Real validation campaign.")
    ap.add_argument("--experiment-id", default="docker-sim2real-controls")
    ap.add_argument("--scenarios", nargs="+", default=["S1", "S2"])
    ap.add_argument("--seeds", nargs="+", type=int, default=None, help="Explicit seeds (default: first 5 val-split seeds)")
    ap.add_argument("--n-val-seeds", type=int, default=5)
    ap.add_argument("--attackers", nargs="+", default=["A0", "ARND", "A1W", "A1W10", "A1W30", "A1"])
    ap.add_argument("--defenders", nargs="+", default=["D0", "D1", "D2"])
    ap.add_argument("--out", default="runs")
    ap.add_argument("--runs-root", default="runs")
    ap.add_argument("--no-parity", action="store_true")
    args = ap.parse_args()

    seeds = args.seeds if args.seeds is not None else val_seeds(args.n_val_seeds)
    report = run_docker_campaign(
        experiment_id=args.experiment_id,
        scenarios=args.scenarios,
        seeds=seeds,
        attackers=args.attackers,
        defenders=args.defenders,
        out_root=Path(args.out),
        runs_root=Path(args.runs_root),
        verify_symbolic_parity=not args.no_parity,
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
