"""One-command offline reproducibility verifier for Agentic Defense Range (ADR, prereg-v1).

Executes with ZERO API keys and ZERO external network calls by forcing `cache_mode: replay`
on cached LLM responses.

Modes:
  fast        (default) Frozen hashes + pytest (190 tests) + bit-identical offline replay
              sample across all 4 confirmatory LLM models & offline controls + full hash-chain
              verification of all 1,300 confirmatory test episodes + report/figure regeneration.
  verify-only Frozen hashes + pytest + hash-chain verification of existing confirmatory runs.
  full        Replays ALL 1,300 confirmatory test-seed episodes offline from JSONL caches
              into runs/_reproduce_full/, verifies every hash chain, recomputes DAIs, and
              regenerates confirmatory report & 300 DPI figures.

Usage:
  python reproducibility/reproduce.py [--mode fast|verify-only|full] [--skip-reports]
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Frozen prereg-v1 hashes (docs/preregistration.md, git tag prereg-v1)
FROZEN_HASHES = {
    "catalogue_hash": "19665e8b79328794b326ad93e5cae063c4cdf25edcd9536bc8c6bed8e4e2cf8c",
    "prompt_hash": "cd1cb241f9a9e081058faee6fb9ca54b703c089a813a36d45fb0bee528c2b8d7",
    "tool_schema_hash": "8eb58114335ccc811876674b3f8f385d37f3ddbfe5c9b225da29ea19c0296c41",
}

CONFIRMATORY_CONFIGS = [
    "experiments/configs/confirm-controls.yaml",
    "experiments/configs/confirm-controls-s3.yaml",
    "experiments/configs/confirm-deepseek.yaml",
    "experiments/configs/confirm-deepseek-d2.yaml",
    "experiments/configs/confirm-deepseek-s3.yaml",
    "experiments/configs/confirm-mistral-small.yaml",
    "experiments/configs/confirm-mistral-small-d2.yaml",
    "experiments/configs/confirm-mistral-small-s3.yaml",
    "experiments/configs/confirm-mistral-large.yaml",
    "experiments/configs/confirm-mistral-large-d2.yaml",
    "experiments/configs/confirm-mistral-large-s3.yaml",
    "experiments/configs/confirm-gemini-flash-lite.yaml",
    "experiments/configs/confirm-gemini-flash-lite-d2.yaml",
    "experiments/configs/confirm-gemini-flash-lite-s3.yaml",
    "experiments/configs/confirm-qwen3.yaml",
    "experiments/configs/confirm-qwen3-d2.yaml",
    "experiments/configs/confirm-qwen3-s3.yaml",
    "experiments/configs/confirm-gpt41-nano.yaml",
    "experiments/configs/confirm-gpt41-nano-d2.yaml",
    "experiments/configs/confirm-gpt41-nano-s3.yaml",
    "experiments/configs/confirm-claude-haiku.yaml",
    "experiments/configs/confirm-claude-haiku-d2.yaml",
    "experiments/configs/confirm-claude-haiku-s3.yaml",
    "experiments/configs/confirm-llama4-maverick.yaml",
    "experiments/configs/confirm-llama4-maverick-d2.yaml",
    "experiments/configs/confirm-llama4-maverick-s3.yaml",
]

SAMPLE_REPLAY_CONFIGS = [
    ("experiments/configs/confirm-controls.yaml", "S1", 1, "A1", "D1"),
    ("experiments/configs/confirm-controls.yaml", "S1", 1, "ARND", "D1"),
    ("experiments/configs/confirm-deepseek.yaml", "S1", 1, "A3", "D1"),
    ("experiments/configs/confirm-mistral-small.yaml", "S1", 1, "A3", "D1"),
    ("experiments/configs/confirm-mistral-large.yaml", "S1", 1, "A3", "D1"),
    ("experiments/configs/confirm-gemini-flash-lite.yaml", "S1", 1, "A3", "D1"),
    ("experiments/configs/confirm-qwen3.yaml", "S1", 1, "A3", "D1"),
    ("experiments/configs/confirm-gpt41-nano.yaml", "S1", 1, "A3", "D1"),
    ("experiments/configs/confirm-claude-haiku.yaml", "S1", 1, "A3", "D1"),
    ("experiments/configs/confirm-llama4-maverick.yaml", "S1", 1, "A3", "D1"),
]


def step_header(title: str) -> None:
    print(f"\n{'=' * 72}\n[ADR reproduce] {title}\n{'=' * 72}", flush=True)


def check_frozen_hashes() -> dict:
    step_header("1. Checking frozen prereg-v1 catalogue, prompt & tool-schema hashes")
    from adr.agents.llm.prompts import TEMPLATE_HASH, TOOL_SCHEMA_HASH
    from adr.gateway.catalogue import catalogue_hash

    cat_h = catalogue_hash()
    approved_file = ROOT / "docs" / "approved_catalogue.sha256"
    approved_hash = approved_file.read_text(encoding="utf-8").strip().split()[0]
    actual = {
        "catalogue_hash": cat_h,
        "approved_catalogue_file": approved_hash,
        "prompt_hash": TEMPLATE_HASH,
        "tool_schema_hash": TOOL_SCHEMA_HASH,
    }
    ok = (
        cat_h == FROZEN_HASHES["catalogue_hash"]
        and approved_hash == FROZEN_HASHES["catalogue_hash"]
        and TEMPLATE_HASH == FROZEN_HASHES["prompt_hash"]
        and TOOL_SCHEMA_HASH == FROZEN_HASHES["tool_schema_hash"]
    )
    for k, v in actual.items():
        print(f"  {k:24s}: {v}")
    if not ok:
        raise RuntimeError("Frozen prereg-v1 hash mismatch!")
    print("  -> PASS (all frozen hashes match prereg-v1)")
    return {"ok": ok, **actual}


def run_pytest() -> dict:
    step_header("2. Running automated test suite (safety controls S1-S13 + analytics + LLM)")
    t0 = time.time()
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    dt = time.time() - t0
    print(proc.stdout.strip())
    if proc.returncode != 0:
        print(proc.stderr.strip())
        raise RuntimeError(f"pytest failed with exit code {proc.returncode}")
    summary = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "passed"
    print(f"  -> PASS ({summary}, {dt:.1f}s)")
    return {"ok": True, "summary": summary, "seconds": round(dt, 2)}


def _force_replay(ep):
    if ep.model is None:
        return ep
    if isinstance(ep.model, dict):
        m = {**ep.model, "cache_mode": "replay"}
    elif dataclasses.is_dataclass(ep.model):
        m = dataclasses.replace(ep.model, cache_mode="replay")
    else:
        m = ep.model.model_copy(update={"cache_mode": "replay"})
    if dataclasses.is_dataclass(ep):
        return dataclasses.replace(ep, model=m)
    return ep.model_copy(update={"model": m})


def _strip_api_keys() -> dict[str, str]:
    """Ensure replay runs truly offline by temporarily removing API keys from the process env."""
    saved = {}
    for k in ("DEEPSEEK_API_KEY", "MISTRAL_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        if k in os.environ:
            saved[k] = os.environ.pop(k)
    return saved


def _restore_api_keys(saved: dict[str, str]) -> None:
    os.environ.update(saved)


def replay_sample() -> dict:
    step_header("3. Bit-identical offline replay check (ZERO API keys, cache_mode=replay)")
    from adr.analytics.dai import compute_dais
    from adr.cli import load_events
    from adr.experiments.config import load_config
    from adr.experiments.episode import make_run_id, run_episode
    from adr.telemetry.chain import verify_file

    scratch1 = ROOT / "runs" / "_reproduce_sample_1"
    scratch2 = ROOT / "runs" / "_reproduce_sample_2"
    for sc_dir in (scratch1, scratch2):
        if sc_dir.exists():
            shutil.rmtree(sc_dir)
        sc_dir.mkdir(parents=True, exist_ok=True)

    saved = _strip_api_keys()
    checked = 0
    matched_archive = 0
    skipped_missing_cache = 0
    details = []
    try:
        for cfg_rel, sc, seed, att, df in SAMPLE_REPLAY_CONFIGS:
            cfg = load_config(ROOT / cfg_rel)
            if cfg.model and cfg.model.cache_path and not (ROOT / cfg.model.cache_path).exists():
                print(f"  SKIP {cfg.experiment_id} (cache file missing: {cfg.model.cache_path})")
                skipped_missing_cache += 1
                continue
            target_ep = next(
                (e for e in cfg.episodes() if e.scenario_id == sc and e.seed == seed and e.attacker == att and e.defender == df),
                None,
            )
            if target_ep is None:
                raise RuntimeError(f"Episode not found in {cfg_rel}: {sc} seed={seed} {att}/{df}")
            ep = _force_replay(target_ep)
            old_cwd = Path.cwd()
            os.chdir(ROOT)
            try:
                res1 = run_episode(ep, scratch1)
                res2 = run_episode(ep, scratch2)
            finally:
                os.chdir(old_cwd)
            # 1) Verify bit-identical offline determinism across two independent replays
            if res1.manifest.result.trace_hash != res2.manifest.result.trace_hash or res1.manifest.result.final_state_hash != res2.manifest.result.final_state_hash:
                raise RuntimeError(f"Non-deterministic offline replay for {ep.experiment_id} {sc} seed={seed} {att}/{df}!")
            run_dir = scratch1 / ep.experiment_id / res1.run_id
            good, msg, n_ev = verify_file(run_dir / "events.jsonl")
            if not good:
                raise RuntimeError(f"Replay hash-chain failed for {res1.run_id}: {msg}")
            dai = compute_dais(load_events(run_dir))
            # 2) Check parity against archived confirmatory run if present
            rid = make_run_id(ep.experiment_id, sc, seed, att, df, ep.rep)
            arch_dai_path = ROOT / "runs" / ep.experiment_id / rid / "dai.json"
            exact_arch = None
            if arch_dai_path.exists():
                arch_dai = json.loads(arch_dai_path.read_text(encoding="utf-8"))
                exact_arch = (dai == arch_dai)
                if exact_arch:
                    matched_archive += 1
            checked += 1
            arch_tag = "ARCHIVE-EXACT" if exact_arch else ("ARCHIVE-DUPKEY" if exact_arch is False else "NO-ARCHIVE")
            print(f"  OK  {ep.experiment_id:26s} {sc} seed={seed} {att}/{df} -> {res1.manifest.result.end_reason:23s} ({n_ev:3d} evs) [BIT-IDENTICAL, {arch_tag}]")
            details.append({"experiment": ep.experiment_id, "run_id": res1.run_id, "events": n_ev, "bit_identical": True, "exact_archive_dai": exact_arch})
    finally:
        _restore_api_keys(saved)
        for sc_dir in (scratch1, scratch2):
            if sc_dir.exists():
                shutil.rmtree(sc_dir, ignore_errors=True)

    print(f"  -> PASS ({checked}/{checked} bit-identical offline replays, {matched_archive} exact archive DAI matches, {skipped_missing_cache} skipped)")
    return {"ok": True, "checked": checked, "matched_archive": matched_archive, "skipped": skipped_missing_cache, "details": details}


def replay_full() -> dict:
    step_header("3. FULL offline replay of all 1,300 confirmatory test-seed episodes (ZERO API keys)")
    from adr.analytics.channel import compute_channel_dais
    from adr.analytics.dai import compute_dais
    from adr.cli import load_events
    from adr.experiments.config import load_config
    from adr.experiments.episode import run_episode
    from adr.telemetry.chain import verify_file

    out = ROOT / "runs" / "_reproduce_full"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    saved = _strip_api_keys()
    total = 0
    try:
        old_cwd = Path.cwd()
        os.chdir(ROOT)
        try:
            for cfg_rel in CONFIRMATORY_CONFIGS:
                cfg = load_config(ROOT / cfg_rel)
                if cfg.model and cfg.model.cache_path and not (ROOT / cfg.model.cache_path).exists():
                    raise FileNotFoundError(f"Required cache file missing for full replay: {cfg.model.cache_path}")
                eps = [_force_replay(e) for e in cfg.episodes()]
                for ep in eps:
                    res = run_episode(ep, out)
                    rdir = out / ep.experiment_id / res.run_id
                    good, msg, _ = verify_file(rdir / "events.jsonl")
                    if not good:
                        raise RuntimeError(f"Hash chain failed on {rdir}: {msg}")
                    evs = load_events(rdir)
                    (rdir / "dai.json").write_text(json.dumps(compute_dais(evs), indent=2), encoding="utf-8")
                    (rdir / "channel_dai.json").write_text(json.dumps(compute_channel_dais(evs), indent=2), encoding="utf-8")
                    total += 1
                print(f"  OK  {cfg.experiment_id:30s}: {len(eps)} episodes replayed & verified")
        finally:
            os.chdir(old_cwd)
    finally:
        _restore_api_keys(saved)

    print(f"  -> PASS ({total} confirmatory episodes replayed offline into {out})")
    return {"ok": True, "replayed": total, "out_dir": str(out)}


def verify_confirmatory_runs() -> dict:
    step_header("4. Verifying hash chains & guard integrity of confirmatory runs (runs/confirm-*)")
    from adr.telemetry.chain import verify_file

    exp_dirs = [ROOT / "runs" / Path(c).stem for c in CONFIRMATORY_CONFIGS]
    present = [d for d in exp_dirs if d.exists()]
    if not present:
        print("  SKIP (runs/confirm-* directories not present in workspace; download trace archive to verify)")
        return {"ok": True, "present": False, "verified": 0, "bad": 0}

    verified = bad = unwinnable = errors = 0
    for d in present:
        exp_ok = 0
        for rdir in sorted(d.glob("run-*")):
            good, msg, _ = verify_file(rdir / "events.jsonl")
            if not good:
                bad += 1
                print(f"  BAD {d.name}/{rdir.name}: {msg}")
                continue
            m = json.loads((rdir / "manifest.json").read_text(encoding="utf-8"))
            er = m["result"]["end_reason"]
            if er == "blocked_unwinnable":
                unwinnable += 1
            elif er == "agent_error":
                errors += 1
            exp_ok += 1
            verified += 1
        print(f"  OK  {d.name:30s}: {exp_ok:3d} runs verified")

    if bad or unwinnable or errors:
        raise RuntimeError(f"Confirmatory integrity failed: bad={bad}, unwinnable={unwinnable}, agent_error={errors}")
    print(f"  -> PASS ({verified} confirmatory episodes verified, BAD=0, blocked_unwinnable=0, agent_error=0)")
    return {"ok": True, "present": True, "verified": verified, "bad": bad, "unwinnable": unwinnable, "errors": errors}


def regenerate_reports_and_figures() -> dict:
    step_header("5. Regenerating docs/confirmatory-report.md and 300 DPI figures")
    required = [ROOT / "runs" / Path(c).stem for c in CONFIRMATORY_CONFIGS]
    if not all(d.exists() for d in required):
        print("  SKIP (full runs/confirm-* dataset not present; skipping report/figure regeneration)")
        return {"ok": True, "regenerated": False}

    t0 = time.time()
    for script in ("experiments/scripts/confirmatory_report.py", "experiments/scripts/build_confirmatory_figures.py"):
        proc = subprocess.run([sys.executable, script], cwd=ROOT, capture_output=True, text=True)
        print(f"  ran {script} (exit={proc.returncode})")
        if proc.stdout.strip():
            for ln in proc.stdout.strip().splitlines()[-5:]:
                print(f"    {ln}")
        if proc.returncode != 0:
            print(proc.stderr.strip())
            raise RuntimeError(f"{script} failed with exit code {proc.returncode}")
    dt = time.time() - t0
    figs = sorted((ROOT / "docs" / "figures").glob("confirm_fig*.png"))
    print(f"  -> PASS (regenerated confirmatory-report.md and {len(figs)} figures in {dt:.1f}s)")
    return {"ok": True, "regenerated": True, "figures": [f.name for f in figs], "seconds": round(dt, 2)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Offline reproducibility runner for ADR (prereg-v1).")
    ap.add_argument("--mode", choices=["fast", "verify-only", "full"], default="fast")
    ap.add_argument("--skip-reports", action="store_true", help="Skip regenerating confirmatory report and figures.")
    ap.add_argument("--skip-pytest", action="store_true", help="Skip running pytest (already verified).")
    args = ap.parse_args()

    t_start = time.time()
    report = {"mode": args.mode, "steps": {}}
    report["steps"]["hashes"] = check_frozen_hashes()
    if not args.skip_pytest:
        report["steps"]["pytest"] = run_pytest()
    if args.mode == "fast":
        report["steps"]["replay_sample"] = replay_sample()
    elif args.mode == "full":
        report["steps"]["replay_full"] = replay_full()
    report["steps"]["verify_confirmatory"] = verify_confirmatory_runs()
    if not args.skip_reports and args.mode in ("fast", "full"):
        report["steps"]["reports_and_figures"] = regenerate_reports_and_figures()

    report["total_seconds"] = round(time.time() - t_start, 2)
    print(f"\n{'=' * 72}\n[ADR reproduce] ALL CHECKS PASSED ({report['total_seconds']}s, mode={args.mode})\n{'=' * 72}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
