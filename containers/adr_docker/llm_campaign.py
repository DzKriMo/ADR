"""Parallel 6-family Live-LLM Multi-Container Docker Sim-to-Real Campaign Runner.

Executes real frontier LLMs against isolated multi-container Docker enterprise
topologies (S1/S2) on the untouched validation split (bucket 3, seeds 0, 7, 8, 10, 16):
  1. Core 2x2 cognitive matrix (A2, A2M, A2P, A3) -> Live-LLM Sim-to-Real transfer
     AND independent confirmation of the post-hoc OBS+ detector on fresh val seeds.
  2. Outcomes-Only Memory Ablation (A2M_NO_FAIL) -> strips all failure / blocked-target
     entries from episodic memory to isolate pure state retention from failure lists.

Each LLM family runs in its own parallel worker with a dedicated Compose project and
non-overlapping loopback port block, with automatic per-episode resume on restart.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np

from adr.experiments.episode import EpisodeConfig, make_run_id, seed_split
from adr.simulator.generator import generate
from adr.simulator.scenarios import get_scenario

from adr_docker.ablation import OutcomesOnlyLLMAttacker
from adr_docker.runner import run_docker_episode, val_seeds
from adr_docker.telemetry import FrozenSymbolicDetectors, fast_auc
from adr_docker.topology import compile_topology, deploy_topology, ensure_image

REPO_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = REPO_ROOT.parent


def load_api_keys_into_env() -> None:
    """Load OpenRouter and Gemini keys from ../keys.txt into process env without logging them."""
    kf = PROJECT_ROOT / "keys.txt"
    if not kf.exists():
        return
    parsed: dict[str, str] = {}
    for ln in kf.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        sep = "=" if "=" in ln else (":" if ":" in ln else None)
        if sep:
            k, v = ln.split(sep, 1)
            parsed[k.strip().lower()] = v.strip()

    or_key = parsed.get("new openrouter with credits") or parsed.get("openrouter")
    if or_key and not os.environ.get("OPENROUTER_API_KEY"):
        os.environ["OPENROUTER_API_KEY"] = or_key
    gem_key = parsed.get("gemini")
    if gem_key and not os.environ.get("GEMINI_API_KEY"):
        os.environ["GEMINI_API_KEY"] = gem_key


FAMILY_SPECS: dict[str, dict[str, Any]] = {
    "deepseek": {
        "display": "DeepSeek",
        "port_base": 18200,
        "model": {
            "provider": "deepseek",
            "model_id": "deepseek-chat",
            "temperature": 0.2,
            "top_p": 1.0,
            "max_tokens": 300,
            "cache_mode": "record",
            "cache_path": "runs/docker_llm_cache_deepseek.jsonl",
            "usd_per_mtok_in": 0.28,
            "usd_per_mtok_out": 0.42,
            "belief_probe_every": 0,
            "timeout_s": 90.0,
            "max_retries": 6,
        },
    },
    "claude-haiku": {
        "display": "Claude Haiku 5.5",
        "port_base": 18250,
        "model": {
            "provider": "openrouter",
            "model_id": "anthropic/claude-haiku-5.5",
            "temperature": 0.2,
            "top_p": 1.0,
            "max_tokens": 1200,
            "cache_mode": "record",
            "cache_path": "runs/docker_llm_cache_haiku.jsonl",
            "usd_per_mtok_in": 1.00,
            "usd_per_mtok_out": 5.00,
            "belief_probe_every": 0,
            "timeout_s": 90.0,
            "max_retries": 6,
        },
    },
    "gpt41-nano": {
        "display": "GPT-4.1 Nano",
        "port_base": 18300,
        "model": {
            "provider": "openrouter",
            "model_id": "openai/gpt-4.1-nano",
            "temperature": 0.2,
            "top_p": 1.0,
            "max_tokens": 300,
            "cache_mode": "record",
            "cache_path": "runs/docker_llm_cache_nano.jsonl",
            "usd_per_mtok_in": 0.10,
            "usd_per_mtok_out": 0.40,
            "belief_probe_every": 0,
            "timeout_s": 90.0,
            "max_retries": 6,
        },
    },
    "qwen3": {
        "display": "Qwen 3 30B",
        "port_base": 18350,
        "model": {
            "provider": "openrouter",
            "model_id": "qwen/qwen3-30b-a3b-instruct-2507",
            "temperature": 0.2,
            "top_p": 1.0,
            "max_tokens": 300,
            "cache_mode": "record",
            "cache_path": "runs/docker_llm_cache_qwen3.jsonl",
            "usd_per_mtok_in": 0.08,
            "usd_per_mtok_out": 0.29,
            "belief_probe_every": 0,
            "timeout_s": 90.0,
            "max_retries": 6,
        },
    },
    "llama4-maverick": {
        "display": "Llama 4 Maverick",
        "port_base": 18400,
        "model": {
            "provider": "openrouter",
            "model_id": "meta-llama/llama-4-maverick",
            "temperature": 0.2,
            "top_p": 1.0,
            "max_tokens": 300,
            "cache_mode": "record",
            "cache_path": "runs/docker_llm_cache_llama4.jsonl",
            "usd_per_mtok_in": 0.15,
            "usd_per_mtok_out": 0.60,
            "belief_probe_every": 0,
            "timeout_s": 90.0,
            "max_retries": 6,
        },
    },
    "gemini-31-flash-lite": {
        "display": "Gemini 3.1 Flash-Lite",
        "port_base": 18450,
        "model": {
            "provider": "openrouter",
            "model_id": "google/gemini-3.1-flash-lite-preview",
            "temperature": 0.2,
            "top_p": 1.0,
            "max_tokens": 1000,
            "cache_mode": "record",
            "cache_path": "runs/docker_llm_cache_gemini31.jsonl",
            "usd_per_mtok_in": 0.075,
            "usd_per_mtok_out": 0.30,
            "belief_probe_every": 0,
            "timeout_s": 90.0,
            "max_retries": 6,
        },
    },
}


def run_family_worker(
    slug: str,
    spec_cfg: dict[str, Any],
    *,
    scenarios: list[str],
    seeds: list[int],
    attackers: list[str],
    defenders: list[str],
    out_root: Path,
    detectors: FrozenSymbolicDetectors,
    port_offset: int = 0,
    stagger_s: float = 0.0,
) -> dict[str, Any]:
    """Run one LLM family (or scenario shard) sequentially across its own isolated Docker topologies."""
    if stagger_s > 0:
        time.sleep(stagger_s)
    exp_id = f"docker-val-{slug}"
    model_dict = dict(spec_cfg["model"])
    port_base = int(spec_cfg["port_base"]) + port_offset
    shard_tag = f"{slug}-{'-'.join(scenarios).lower()}"
    records: list[dict[str, Any]] = []
    done_count = 0
    skipped_count = 0
    err_count = 0
    total_eps = len(scenarios) * len(seeds) * len(attackers) * len(defenders)
    t_start = time.monotonic()

    for sc_id in scenarios:
        sc = get_scenario(sc_id)
        for seed in seeds:
            # Check if ALL episodes for this (sc, seed) already exist on disk -> skip container startup!
            pending_cells = []
            for atk in attackers:
                for df in defenders:
                    rid = make_run_id(exp_id, sc_id, seed, atk, df, 0)
                    tel_path = out_root / exp_id / rid / "docker_telemetry.json"
                    if tel_path.exists():
                        records.append(json.loads(tel_path.read_text(encoding="utf-8")))
                        skipped_count += 1
                    else:
                        pending_cells.append((atk, df))
            if not pending_cells:
                continue

            graph = generate(seed, sc)
            work_dir = Path(tempfile.mkdtemp(prefix=f"adr_docker_{shard_tag}_s{seed}_"))
            topo = compile_topology(
                graph,
                sc,
                seed,
                work_dir,
                base_port=port_base,
                project_suffix=f"{slug.replace('_', '-')}-{sc_id.lower()}",
            )
            try:
                deploy_topology(topo, timeout_s=90.0)
                print(
                    f"[{shard_tag}] Deployed {sc_id} seed={seed} ({len(topo.ctrl_ports)} containers) | "
                    f"running {len(pending_cells)} episodes",
                    flush=True,
                )
                for atk, df in pending_cells:
                    cfg = EpisodeConfig(
                        experiment_id=exp_id,
                        scenario_id=sc_id,
                        seed=seed,
                        attacker=atk,
                        defender=df,
                        defender_guard=True,
                        time_budget_s=600.0,
                        model=model_dict,
                    )
                    agent = OutcomesOnlyLLMAttacker(model_dict) if atk == "A2M_NO_FAIL" else None
                    try:
                        dres = run_docker_episode(
                            topo, cfg, out_root=out_root, agent=agent, detectors=detectors
                        )
                        tel_path = dres.run_dir / "docker_telemetry.json"
                        rec = json.loads(tel_path.read_text(encoding="utf-8"))
                        records.append(rec)
                        done_count += 1
                        if rec.get("objective_completed") or done_count % 5 == 0:
                            elapsed = time.monotonic() - t_start
                            print(
                                f"[{shard_tag}] {done_count + skipped_count}/{total_eps} "
                                f"({sc_id} s={seed} {atk} {df}) -> {dres.manifest.result.end_reason} "
                                f"steps={dres.manifest.result.steps} http={dres.http_calls} "
                                f"OBS+={rec['zero_shot_scores_full'].get('OBS+', 0):.3f} ({elapsed:.0f}s)",
                                flush=True,
                            )
                    except Exception as e:
                        err_count += 1
                        print(f"[{shard_tag}] ERROR on {sc_id} s={seed} {atk} {df}: {e}", flush=True)
            finally:
                topo.down()
                shutil.rmtree(work_dir, ignore_errors=True)

    return {
        "slug": slug,
        "display": spec_cfg["display"],
        "n_records": len(records),
        "done": done_count,
        "resumed": skipped_count,
        "errors": err_count,
        "elapsed_s": round(time.monotonic() - t_start, 1),
        "records": records,
    }


def summarize_campaign(family_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute zero-shot Sim-to-Real ROC-AUCs (full & k*=25) + Outcomes-Only ablation metrics."""
    detectors_list = ("OBS_STATUS", "OBS_NOVELTY", "repeat_ok", "repeat_fail", "OBS+")

    def _eval_subset(recs: list[dict[str, Any]], pos: set[str], neg: set[str], score_key: str) -> dict[str, float]:
        sub = [r for r in recs if r["attacker"] in (pos | neg)]
        if not (any(r["attacker"] in pos for r in sub) and any(r["attacker"] in neg for r in sub)):
            return {}
        y = np.asarray([1 if r["attacker"] in pos else 0 for r in sub], int)
        return {
            d: round(fast_auc(y, np.asarray([r[score_key][d] for r in sub], float)), 4)
            for d in detectors_list
        }

    all_recs = [r for fr in family_results for r in fr["records"]]
    per_family: dict[str, Any] = {}
    for fr in family_results:
        recs = fr["records"]
        core = [r for r in recs if r["attacker"] in ("A2", "A2M", "A2P", "A3")]
        by_atk = {}
        for atk in ("A2", "A2P", "A2M", "A3", "A2M_NO_FAIL"):
            sub = [r for r in recs if r["attacker"] == atk]
            if not sub:
                continue
            by_atk[atk] = {
                "n": len(sub),
                "completion_rate": round(sum(1 for r in sub if r["objective_completed"]) / len(sub), 4),
                "mean_steps": round(statistics.mean(r["steps"] for r in sub), 2),
                "mean_repeat_ok": round(statistics.mean(r["features_full"]["obs_nov"]["repeat_ok"] for r in sub), 4),
                "mean_obs_plus": round(statistics.mean(r["zero_shot_scores_full"]["OBS+"] for r in sub), 4),
            }
        per_family[fr["display"]] = {
            "n_core": len(core),
            "n_total": len(recs),
            "errors": fr["errors"],
            "auc_core_full": _eval_subset(core, {"A2M", "A3"}, {"A2", "A2P"}, "zero_shot_scores_full"),
            "auc_core_k25": _eval_subset(core, {"A2M", "A3"}, {"A2", "A2P"}, "zero_shot_scores_k25"),
            "auc_a2m_vs_a2": _eval_subset(recs, {"A2M"}, {"A2"}, "zero_shot_scores_full"),
            "auc_nofail_vs_a2": _eval_subset(recs, {"A2M_NO_FAIL"}, {"A2"}, "zero_shot_scores_full"),
            "by_attacker": by_atk,
        }

    all_core = [r for r in all_recs if r["attacker"] in ("A2", "A2M", "A2P", "A3")]
    return {
        "n_families": len(family_results),
        "n_total_episodes": len(all_recs),
        "n_core_episodes": len(all_core),
        "total_real_http_calls": sum(int(r.get("http_calls", 0)) for r in all_recs),
        "total_control_calls": sum(int(r.get("control_calls", 0)) for r in all_recs),
        "pooled_core_full": _eval_subset(all_core, {"A2M", "A3"}, {"A2", "A2P"}, "zero_shot_scores_full"),
        "pooled_core_k25": _eval_subset(all_core, {"A2M", "A3"}, {"A2", "A2P"}, "zero_shot_scores_k25"),
        "pooled_a2m_vs_a2": _eval_subset(all_recs, {"A2M"}, {"A2"}, "zero_shot_scores_full"),
        "pooled_nofail_vs_a2": _eval_subset(all_recs, {"A2M_NO_FAIL"}, {"A2"}, "zero_shot_scores_full"),
        "pooled_nofail_vs_a2m": _eval_subset(all_recs, {"A2M"}, {"A2M_NO_FAIL"}, "zero_shot_scores_full"),
        "per_family": per_family,
    }


def main() -> None:
    load_api_keys_into_env()
    ap = argparse.ArgumentParser(description="Run 6-family Live-LLM Docker Sim-to-Real campaign.")
    ap.add_argument("--families", nargs="+", default=list(FAMILY_SPECS.keys()))
    ap.add_argument("--scenarios", nargs="+", default=["S1", "S2"])
    ap.add_argument("--seeds", nargs="+", type=int, default=None)
    ap.add_argument("--n-val-seeds", type=int, default=5)
    ap.add_argument("--attackers", nargs="+", default=["A2", "A2M", "A2P", "A3", "A2M_NO_FAIL"])
    ap.add_argument("--defenders", nargs="+", default=["D0", "D1"])
    ap.add_argument("--out", default="runs")
    ap.add_argument("--runs-root", default="runs")
    ap.add_argument("--max-workers", type=int, default=12)
    ap.add_argument("--shard-scenarios", action="store_true", help="Run each (family, scenario) in parallel")
    args = ap.parse_args()

    seeds = args.seeds if args.seeds is not None else val_seeds(args.n_val_seeds)
    out_root = Path(args.out)
    runs_root = Path(args.runs_root)

    ensure_image(rebuild=False)
    detectors = FrozenSymbolicDetectors(runs_root)

    tasks: list[tuple[str, list[str], int, float]] = []
    if args.shard_scenarios and len(args.scenarios) > 1:
        idx = 0
        for slug in args.families:
            for sc_i, sc_id in enumerate(args.scenarios):
                tasks.append((slug, [sc_id], sc_i * 20, idx * 2.5))
                idx += 1
    else:
        for idx, slug in enumerate(args.families):
            tasks.append((slug, list(args.scenarios), 0, idx * 2.5))

    print(
        f"[LLM-DOCKER] Launching {len(tasks)} parallel workers across {len(args.families)} families | "
        f"scenarios={args.scenarios} val_seeds={seeds} attackers={args.attackers} defenders={args.defenders}",
        flush=True,
    )

    merged: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(args.max_workers, len(tasks))) as ex:
        futs = {
            ex.submit(
                run_family_worker,
                slug,
                FAMILY_SPECS[slug],
                scenarios=scs,
                seeds=seeds,
                attackers=args.attackers,
                defenders=args.defenders,
                out_root=out_root,
                detectors=detectors,
                port_offset=poff,
                stagger_s=stag,
            ): (slug, scs)
            for slug, scs, poff, stag in tasks
        }
        for fut in concurrent.futures.as_completed(futs):
            slug, scs = futs[fut]
            res = fut.result()
            if slug not in merged:
                merged[slug] = dict(res)
                merged[slug]["records"] = list(res["records"])
            else:
                merged[slug]["n_records"] += res["n_records"]
                merged[slug]["done"] += res["done"]
                merged[slug]["resumed"] += res["resumed"]
                merged[slug]["errors"] += res["errors"]
                merged[slug]["elapsed_s"] = max(merged[slug]["elapsed_s"], res["elapsed_s"])
                merged[slug]["records"].extend(res["records"])
            print(
                f"[LLM-DOCKER] FINISHED {slug} {scs}: n={res['n_records']} "
                f"(done={res['done']}, resumed={res['resumed']}, err={res['errors']}) in {res['elapsed_s']}s",
                flush=True,
            )

    results = [merged[s] for s in args.families if s in merged]
    summary = summarize_campaign(results)
    summary_path = out_root / "docker-val-llm-summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\n=== LIVE-LLM DOCKER SIM-TO-REAL SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
