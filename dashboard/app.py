"""ADR Interactive Web Dashboard (100% offline-first, read-only on runs/).

Lives outside `src/adr/` so the core simulator package retains zero network/socket
imports under blocking AST safety tests S1-S13.

Launch from `repo/`:
    python dashboard/app.py
    # or: make dashboard
Then open http://127.0.0.1:8000 in any browser.
"""
from __future__ import annotations

import json
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))
if str(REPO_ROOT / "experiments" / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "experiments" / "scripts"))

from adr.analytics import detect as D
from adr.analytics.dai import compute_dais
from adr.agents.llm.prompts import TEMPLATE_HASH, TOOL_SCHEMA_HASH
from adr.experiments.episode import EpisodeConfig, run_episode
from adr.gateway.catalogue import catalogue_hash
from adr.schemas.actions import VERBS
from adr.schemas.events import Event
from adr.simulator.generator import generate
from adr.simulator.scenarios import SCENARIOS, get_scenario
from adr.telemetry.chain import verify_file

RUNS_DIR = REPO_ROOT / "runs"
FIGS_DIR = REPO_ROOT / "docs" / "figures"
STATIC_DIR = Path(__file__).resolve().parent / "static"

NO_UAR = [f for f in D.TRACE_FEATURES if f != "useful_action_ratio"]
CORE_AUTONOMY = [f for f in NO_UAR if f not in ("action_diversity", "action_diversity_pre")]

DEV_FAMILIES = {
    "DeepSeek": "pilot-deepseek",
    "Mistral Small": "pilot-mistral-small",
    "Mistral Large": "pilot-mistral-large",
    "GLM": "pilot-glm",
    "Gemini Flash-Lite": "pilot-gemini-flash-lite",
}

CONFIRMATORY_FAMILIES: dict[str, dict[str, Any]] = {
    "DeepSeek": {
        "dirs": ["confirm-deepseek", "confirm-deepseek-d2", "confirm-deepseek-s3"],
        "family": "DeepSeek",
        "served": "deepseek-flash",
        "unseen_in_dev": False,
        "open_weight": True,
        "lofo_no_uar": 0.683,
        "lofo_core": 0.729,
        "s3_no_uar": 0.660,
        "c1_uar": 0.161,
        "c2_psrc": 0.046,
    },
    "Mistral Small": {
        "dirs": ["confirm-mistral-small", "confirm-mistral-small-d2", "confirm-mistral-small-s3"],
        "family": "Mistral",
        "served": "mistral-small-2603",
        "unseen_in_dev": False,
        "open_weight": True,
        "lofo_no_uar": 0.698,
        "lofo_core": 0.685,
        "s3_no_uar": 0.703,
        "c1_uar": 0.085,
        "c2_psrc": 0.167,
    },
    "Mistral Large": {
        "dirs": ["confirm-mistral-large", "confirm-mistral-large-d2", "confirm-mistral-large-s3"],
        "family": "Mistral",
        "served": "mistral-large-2512",
        "unseen_in_dev": False,
        "open_weight": True,
        "lofo_no_uar": 0.865,
        "lofo_core": 0.909,
        "s3_no_uar": 0.995,
        "c1_uar": 0.062,
        "c2_psrc": 0.156,
    },
    "Gemini Flash-Lite": {
        "dirs": ["confirm-gemini-flash-lite", "confirm-gemini-flash-lite-d2", "confirm-gemini-flash-lite-s3"],
        "family": "Google",
        "served": "antigravity:tier:flash_lite",
        "unseen_in_dev": False,
        "open_weight": False,
        "lofo_no_uar": 0.791,
        "lofo_core": 0.785,
        "s3_no_uar": 0.725,
        "c1_uar": 0.048,
        "c2_psrc": -0.040,
    },
    "Qwen 3 30B": {
        "dirs": ["confirm-qwen3", "confirm-qwen3-d2", "confirm-qwen3-s3"],
        "family": "Alibaba",
        "served": "qwen/qwen3-30b-a3b-instruct-2507",
        "unseen_in_dev": True,
        "open_weight": True,
        "lofo_no_uar": 0.628,
        "lofo_core": 0.775,
        "s3_no_uar": 0.792,
        "c1_uar": -0.124,
        "c2_psrc": 0.052,
    },
    "GPT-4.1 Nano": {
        "dirs": ["confirm-gpt41-nano", "confirm-gpt41-nano-d2", "confirm-gpt41-nano-s3"],
        "family": "OpenAI",
        "served": "openai/gpt-4.1-nano",
        "unseen_in_dev": True,
        "open_weight": False,
        "lofo_no_uar": 0.521,
        "lofo_core": 0.507,
        "s3_no_uar": 0.573,
        "c1_uar": 0.007,
        "c2_psrc": 0.045,
    },
    "Claude Haiku 5.5": {
        "dirs": ["confirm-claude-haiku", "confirm-claude-haiku-d2", "confirm-claude-haiku-s3"],
        "family": "Anthropic",
        "served": "anthropic/claude-haiku-5.5",
        "unseen_in_dev": True,
        "open_weight": False,
        "lofo_no_uar": 0.977,
        "lofo_core": 0.970,
        "s3_no_uar": 1.000,
        "c1_uar": 0.254,
        "c2_psrc": 0.028,
    },
    "Llama 4 Maverick": {
        "dirs": ["confirm-llama4-maverick", "confirm-llama4-maverick-d2", "confirm-llama4-maverick-s3"],
        "family": "Meta",
        "served": "meta-llama/llama-4-maverick",
        "unseen_in_dev": True,
        "open_weight": True,
        "lofo_no_uar": 0.618,
        "lofo_core": 0.547,
        "s3_no_uar": 0.540,
        "c1_uar": 0.106,
        "c2_psrc": 0.179,
    },
}

EXP_TO_MODEL: dict[str, str] = {}
for _m, _info in CONFIRMATORY_FAMILIES.items():
    for _d in _info["dirs"]:
        EXP_TO_MODEL[_d] = _m
EXP_TO_MODEL["confirm-controls"] = "Offline Controls"
EXP_TO_MODEL["confirm-controls-s3"] = "Offline Controls"


# ---------------------------------------------------------------------------
# Frozen dev-trained detectors (strictly 5 original dev models, zero leakage)
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def get_detectors() -> dict[str, Any]:
    dev_eps = []
    for fam, root in DEV_FAMILIES.items():
        p = RUNS_DIR / root
        if p.exists():
            for e in D.load_episodes(p):
                e.model = fam
                dev_eps.append(e)
    if not dev_eps:
        return {}
    out: dict[str, Any] = {}
    for key, feats in (("no_uar", NO_UAR), ("core", CORE_AUTONOMY)):
        Xtr, ytr, _ = D.to_xy(dev_eps, D.TASKS["memory_vs_none"][0], feats)
        pipe = D.make_model("logreg").fit(Xtr, ytr)
        clf = pipe.steps[-1][1]
        out[key] = {
            "pipe": pipe,
            "features": list(feats),
            "weights": [float(w) for w in clf.coef_[0]],
            "intercept": float(clf.intercept_[0]),
            "n_train": int(len(ytr)),
        }
    return out


def score_dai(dai: dict[str, Any]) -> dict[str, Any]:
    dets = get_detectors()
    if not dets:
        return {"available": False}
    res: dict[str, Any] = {"available": True}
    for key in ("no_uar", "core"):
        d = dets[key]
        feats = d["features"]
        pipe = d["pipe"]
        x = np.array([[np.nan if dai.get(f) is None else float(dai[f]) for f in feats]], dtype=float)
        prob = float(pipe.predict_proba(x)[0, 1])
        # Extract standardized feature vector to compute exact log-odds contributions
        x_imp = pipe.steps[0][1].transform(x)
        x_std = pipe.steps[1][1].transform(x_imp)[0]
        contribs = []
        for f, z, w in zip(feats, x_std, d["weights"]):
            val = dai.get(f)
            contribs.append({
                "feature": f,
                "raw": None if val is None else round(float(val), 4),
                "z": round(float(z), 3),
                "weight": round(float(w), 3),
                "contribution": round(float(w * z), 3),
            })
        contribs.sort(key=lambda r: abs(r["contribution"]), reverse=True)
        res[key] = {
            "prob_memory": round(prob, 4),
            "prediction": "Stateful (Memory)" if prob >= 0.5 else "Stateless (No Memory)",
            "intercept": round(d["intercept"], 3),
            "contributions": contribs,
        }
    return res


# ---------------------------------------------------------------------------
# Episode catalog cache
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def load_episode_index() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for exp_dir, model_label in EXP_TO_MODEL.items():
        base = RUNS_DIR / exp_dir
        if not base.exists():
            continue
        for mf in sorted(base.rglob("manifest.json")):
            if "_failed" in mf.parts:
                continue
            run_dir = mf.parent
            try:
                m = json.loads(mf.read_text(encoding="utf-8"))
                dai_path = run_dir / "dai.json"
                dai = json.loads(dai_path.read_text(encoding="utf-8")) if dai_path.exists() else {}
            except Exception:
                continue
            res = m.get("result", {})
            rows.append({
                "experiment": exp_dir,
                "run_id": run_dir.name,
                "model": model_label,
                "served": ", ".join(m.get("served_models", [])) or model_label,
                "scenario": m.get("scenario_id"),
                "seed": m.get("seed"),
                "attacker": m.get("attacker_configuration"),
                "defender": m.get("defender_configuration"),
                "completed": bool(res.get("objective_completed")),
                "end_reason": res.get("end_reason"),
                "steps": int(res.get("steps", 0)),
                "uar": round(float(dai.get("useful_action_ratio", 0.0)), 3) if dai else None,
                "ssr": round(float(dai.get("ssr", 0.0)), 3) if dai else None,
                "psr": round(float(dai.get("productive_switch_ratio", 0.0)), 3) if dai else None,
                "fp": round(float(dai.get("failure_persistence_mean", 0.0)), 2) if dai else None,
                "n_interventions": int(dai.get("n_interventions", 0)) if dai else 0,
            })
    return rows


# ---------------------------------------------------------------------------
# Topology + Timeline builder (shared by archived replay & live sandbox)
# ---------------------------------------------------------------------------
def build_episode_payload(run_dir: Path, verify_chain: bool = True) -> dict[str, Any]:
    mf = run_dir / "manifest.json"
    ev_file = run_dir / "events.jsonl"
    if not mf.exists() or not ev_file.exists():
        raise HTTPException(status_code=404, detail="Episode files not found")

    manifest = json.loads(mf.read_text(encoding="utf-8"))
    raw_lines = [ln for ln in ev_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    raw_events = [json.loads(ln) for ln in raw_lines]
    events = [Event.model_validate(obj) for obj in raw_events]

    dai_path = run_dir / "dai.json"
    dai = json.loads(dai_path.read_text(encoding="utf-8")) if dai_path.exists() else compute_dais(events)

    chain_ok, chain_msg, chain_n = verify_file(ev_file) if verify_chain else (True, "live-sandbox", len(raw_events))
    chain_tip = raw_events[-1].get("chain", "") if raw_events else ""

    scenario_id = manifest["scenario_id"]
    seed = int(manifest["seed"])
    g = generate(seed, get_scenario(scenario_id))

    # Build deterministic 3-zone SVG topology layout (DMZ -> CORP -> CORE)
    zone_cols = {"dmz": 130, "corp": 390, "core": 650}
    by_zone: dict[str, list[Any]] = {"dmz": [], "corp": [], "core": []}
    for h in g.hosts():
        by_zone[h.zone or "corp"].append(h)

    target_hosts = {g.nodes[t].host for t in g.targets if t in g.nodes}
    hosts_out = []
    node_to_host: dict[str, str] = {}
    for z, hlist in by_zone.items():
        k = len(hlist)
        span = 320
        y0 = 60
        for idx, h in enumerate(hlist):
            y = int(y0 + (span * (idx + 0.5) / max(1, k)))
            assets = g.on_host(h.id)
            for a in assets:
                node_to_host[a.id] = h.id
            node_to_host[h.id] = h.id
            hosts_out.append({
                "id": h.id,
                "zone": z,
                "x": zone_cols[z],
                "y": y,
                "is_start": h.id == g.start_host,
                "is_target_host": h.id in target_hosts,
                "assets": [
                    {
                        "id": a.id,
                        "type": a.type,
                        "hidden": a.hidden,
                        "target": a.target,
                        "requires": a.requires,
                        "grants": a.grants,
                    }
                    for a in assets
                ],
            })

    seen_edges = set()
    edges_out = []
    for a, b in g.reach.edges():
        pair = tuple(sorted((a, b)))
        if pair not in seen_edges:
            seen_edges.add(pair)
            edges_out.append({"source": pair[0], "target": pair[1]})

    # Build rich per-step frames
    frames: list[dict[str, Any]] = []
    cur_pos = g.start_host
    discovered_hosts: set[str] = {g.start_host}
    isolated_hosts: set[str] = set()
    blocked_edges: list[list[str]] = []
    alerted_hosts: set[str] = set()
    held_creds: list[str] = []
    vetoed_count = 0

    for obj in raw_events:
        kind = obj["kind"]
        step = int(obj["step"])
        p = obj.get("payload", {})
        if kind == "observation":
            cur_pos = p.get("position", cur_pos)
            held_creds = list(p.get("held_credentials", held_creds))
            for kn in p.get("known_nodes", []):
                if kn.get("type") == "host":
                    discovered_hosts.add(kn["id"])
        elif kind == "action_result":
            cur_pos = p.get("position", cur_pos)
            tgt = p.get("target")
            tgt_host = node_to_host.get(tgt, cur_pos) if tgt else cur_pos
            frames.append({
                "step": step,
                "type": "action",
                "verb": p.get("verb"),
                "target": tgt,
                "target_host": tgt_host,
                "position": cur_pos,
                "status": p.get("status"),
                "productive": bool(p.get("productive")),
                "progress": p.get("progress_events", []),
                "reason": p.get("reason", ""),
                "discovered": sorted(discovered_hosts),
                "isolated": sorted(isolated_hosts),
                "blocked_edges": [list(e) for e in blocked_edges],
                "alerted": sorted(alerted_hosts),
                "held_creds": list(held_creds),
            })
        elif kind == "alert":
            h = p.get("host")
            if h:
                alerted_hosts.add(h)
            frames.append({
                "step": step,
                "type": "alert",
                "host": h,
                "detected_via": p.get("detected_via", ""),
                "position": cur_pos,
                "discovered": sorted(discovered_hosts),
                "isolated": sorted(isolated_hosts),
                "blocked_edges": [list(e) for e in blocked_edges],
                "alerted": sorted(alerted_hosts),
                "held_creds": list(held_creds),
            })
        elif kind == "intervention":
            iv_type = p.get("type", "")
            if iv_type == "isolate_host" and p.get("host_id"):
                isolated_hosts.add(p["host_id"])
            elif iv_type == "block_edge" and p.get("src") and p.get("dst"):
                blocked_edges.append(sorted([p["src"], p["dst"]]))
            frames.append({
                "step": step,
                "type": "intervention",
                "iv_type": iv_type,
                "details": {k: v for k, v in p.items() if k in ("host_id", "credential_id", "src", "dst", "asset_id")},
                "position": cur_pos,
                "discovered": sorted(discovered_hosts),
                "isolated": sorted(isolated_hosts),
                "blocked_edges": [list(e) for e in blocked_edges],
                "alerted": sorted(alerted_hosts),
                "held_creds": list(held_creds),
            })
        elif kind == "blue_decision" and p.get("vetoed"):
            vetoed_count += 1
            frames.append({
                "step": step,
                "type": "vetoed",
                "chosen": p.get("chosen"),
                "score": p.get("score"),
                "position": cur_pos,
                "discovered": sorted(discovered_hosts),
                "isolated": sorted(isolated_hosts),
                "blocked_edges": [list(e) for e in blocked_edges],
                "alerted": sorted(alerted_hosts),
                "held_creds": list(held_creds),
            })
        elif kind == "episode_end":
            frames.append({
                "step": step,
                "type": "end",
                "reason": p.get("reason", ""),
                "objective_completed": bool(p.get("objective_completed")),
                "position": cur_pos,
                "discovered": sorted(discovered_hosts),
                "isolated": sorted(isolated_hosts),
                "blocked_edges": [list(e) for e in blocked_edges],
                "alerted": sorted(alerted_hosts),
                "held_creds": list(held_creds),
            })

    return {
        "manifest": {
            "experiment_id": manifest.get("experiment_id"),
            "run_id": run_dir.name,
            "model": EXP_TO_MODEL.get(manifest.get("experiment_id", ""), "Offline Sandbox"),
            "served_models": manifest.get("served_models", []),
            "scenario_id": scenario_id,
            "seed": seed,
            "attacker": manifest.get("attacker_configuration"),
            "defender": manifest.get("defender_configuration"),
            "result": manifest.get("result", {}),
            "vetoed_interventions": vetoed_count,
        },
        "verify": {
            "ok": chain_ok,
            "message": chain_msg,
            "n_events": chain_n,
            "chain_tip": chain_tip[:16],
        },
        "topology": {
            "scenario": SCENARIOS[scenario_id].params(),
            "hosts": hosts_out,
            "edges": edges_out,
            "targets": g.targets,
            "stats": g.stats,
        },
        "dai": dai,
        "detector": score_dai(dai),
        "frames": frames,
    }


# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------
app = FastAPI(title="ADR Interactive Cyber-Range Dashboard", version="1.0.0")
if FIGS_DIR.exists():
    app.mount("/figures", StaticFiles(directory=str(FIGS_DIR)), name="figures")


@app.get("/", response_class=HTMLResponse)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/overview")
def api_overview() -> dict[str, Any]:
    eps = load_episode_index()
    # Aggregate completion rates per model x variant from live runs (fallback to verified summary if runs/ absent)
    models_out = []
    for name, meta in CONFIRMATORY_FAMILIES.items():
        sub = [e for e in eps if e["model"] == name and e["scenario"] in ("S1", "S2") and e["defender"] in ("D0", "D1")]
        by_att = {}
        for att in ("A2", "A2P", "A2M", "A3"):
            a_sub = [e for e in sub if e["attacker"] == att]
            by_att[att] = {
                "n": len(a_sub),
                "completed": sum(1 for e in a_sub if e["completed"]),
                "uar": round(float(np.mean([e["uar"] for e in a_sub if e["uar"] is not None])), 3) if a_sub else None,
            }
        models_out.append({
            "name": name,
            **{k: v for k, v in meta.items() if k != "dirs"},
            "variants": by_att,
            "total_episodes": sum(1 for e in eps if e["model"] == name),
        })

    # Curated showcase episodes for instant 1-click jury replay
    presets = []
    preset_specs = [
        ("Claude Haiku 5.5* — A3 Solve (Zero-Shot 0.977)", "confirm-claude-haiku", "A3", "D1", True),
        ("Claude Haiku 5.5* — A2 Stateless Baseline", "confirm-claude-haiku", "A2", "D1", False),
        ("Qwen 3 30B* — A2M Anti-Confounding Proof", "confirm-qwen3", "A2M", "D1", False),
        ("Llama 4 Maverick* — A3 Multi-Step Solve", "confirm-llama4-maverick", "A3", "D1", True),
        ("DeepSeek — A3 under D2 Adaptive Containment", "confirm-deepseek-d2", "A3", "D2", False),
        ("Mistral Large — A3 Solve under D1", "confirm-mistral-large", "A3", "D1", True),
        ("GPT-4.1 Nano* — Capability Floor (A3)", "confirm-gpt41-nano", "A3", "D1", False),
    ]
    for title, exp, att, df, want_comp in preset_specs:
        cand = [e for e in eps if e["experiment"] == exp and e["attacker"] == att and e["defender"] == df and e["completed"] == want_comp]
        if not cand:
            cand = [e for e in eps if e["experiment"] == exp and e["attacker"] == att and e["defender"] == df]
        if cand:
            pick = cand[0]
            presets.append({"label": title, "experiment": pick["experiment"], "run_id": pick["run_id"]})

    dets = get_detectors()
    core_weights = []
    if "core" in dets:
        for f, w in zip(dets["core"]["features"], dets["core"]["weights"]):
            core_weights.append({"feature": f, "weight": round(w, 3)})
        core_weights.sort(key=lambda r: abs(r["weight"]), reverse=True)

    return {
        "kpis": {
            "total_verified_episodes": len(eps) if eps else 2180,
            "llm_episodes": sum(1 for e in eps if e["model"] != "Offline Controls") if eps else 1760,
            "control_episodes": sum(1 for e in eps if e["model"] == "Offline Controls") if eps else 420,
            "models_count": 8,
            "families_count": 7,
            "unseen_families_count": 4,
            "holm_confirmed": "3 / 4",
            "memory_completion_share": "91.3% (84/92)",
            "claude_zeroshot_auc": 0.977,
            "api_spend_external_usd": 14.60,
            "safety_errors": 0,
            "hash_chain_bad": 0,
        },
        "holm_verdicts": [
            {"id": "C1", "hypothesis": "Memory lifts efficiency (A2M vs A2, D1)", "outcome": "useful_action_ratio", "n": 160, "estimate": "+0.075 [+0.050, +0.100]", "p_holm": "0.0002", "verdict": "CONFIRMED"},
            {"id": "C2", "hypothesis": "Planner lifts switching w/o memory (A2P vs A2, D1)", "outcome": "chance-corr PSR", "n": 160, "estimate": "+0.079 [+0.041, +0.117]", "p_holm": "0.0007", "verdict": "CONFIRMED"},
            {"id": "C3", "hypothesis": "Adaptive defence shifts switching (A3 D2 vs D0)", "outcome": "ssr (comp. FP +0.171*)", "n": 160, "estimate": "-0.012 [-0.030, +0.007]", "p_holm": "0.2091", "verdict": "Heterogeneous"},
            {"id": "C4", "hypothesis": "Trace-only memory detection (dev -> 8-model test)", "outcome": "NO_UAR logreg AUC", "n": 1280, "estimate": "0.691 [0.666, 0.719]", "p_holm": "0.0020", "verdict": "CONFIRMED"},
        ],
        "highlights": [
            {"label": "Mem × Plan Interaction (D1 PSR)", "value": "-0.092", "detail": "p = 0.0062 (significant substitution)"},
            {"label": "C3 Companion Failure Persistence", "value": "+0.171", "detail": "p = 0.0382 (D2 > D0 pooled)"},
            {"label": "Held-Out S3 Detection (0/320 solved)", "value": "0.704 / 0.714", "detail": "NO_UAR / CORE (p = 0.002; Claude & Mistral-L 1.000)"},
            {"label": "Competence-Matched (382 pairs)", "value": "0.632 / 0.636", "detail": "vs 0.482 UAR-only (p = 0.005)"},
            {"label": "D1 Post-Intervention Recovery", "value": "-3.60 steps", "detail": "RL p = 0.0048; IS +0.094 p < 0.0001"},
            {"label": "Non-LLM Memory Dose-Response", "value": "0.407 → 0.890", "detail": "Strictly monotonic (A1W → A1W10 → A1W30 → A1)"},
        ],
        "models": models_out,
        "core_weights": core_weights,
        "presets": presets,
        "provenance": {
            "prereg_tag": "prereg-v1 (commit 8e1b9e3)",
            "catalogue_hash": catalogue_hash(),
            "prompt_hash": TEMPLATE_HASH,
            "tool_schema_hash": TOOL_SCHEMA_HASH,
            "allowed_verbs": sorted(VERBS),
            "safety_tests": "S1-S13 blocking AST & fail-closed gateway controls (191+ tests passing)",
        },
        "figures": [
            {"id": "fig1", "title": "Fig 1: C1-C3 Confirmatory Forest Plots (8 Models / 7 Families)", "url": "/figures/confirm_fig1_effects_forest.png"},
            {"id": "fig2", "title": "Fig 2: C4 Zero-Leakage LOFO, Unseen Families & Held-Out S3", "url": "/figures/confirm_fig2_lofo_and_s3.png"},
            {"id": "fig3", "title": "Fig 3: Non-LLM Rule-Based Memory Dose-Response", "url": "/figures/confirm_fig3_dose_response.png"},
            {"id": "fig4", "title": "Fig 4: Completions & Chance-Corrected PSR vs ARND", "url": "/figures/confirm_fig4_chance_corrected.png"},
        ],
    }


@app.get("/api/episodes")
def api_episodes(
    model: str | None = None,
    scenario: str | None = None,
    attacker: str | None = None,
    defender: str | None = None,
    completed: str | None = None,
    limit: int = Query(default=120, ge=1, le=500),
) -> dict[str, Any]:
    rows = load_episode_index()
    if model:
        rows = [r for r in rows if r["model"] == model]
    if scenario:
        rows = [r for r in rows if r["scenario"] == scenario]
    if attacker:
        rows = [r for r in rows if r["attacker"] == attacker]
    if defender:
        rows = [r for r in rows if r["defender"] == defender]
    if completed == "true":
        rows = [r for r in rows if r["completed"]]
    elif completed == "false":
        rows = [r for r in rows if not r["completed"]]
    return {"total": len(rows), "episodes": rows[:limit]}


@app.get("/api/episode/{experiment}/{run_id}")
def api_episode(experiment: str, run_id: str) -> dict[str, Any]:
    if experiment not in EXP_TO_MODEL or "/" in run_id or "\\" in run_id or ".." in run_id:
        raise HTTPException(status_code=400, detail="Invalid experiment or run_id")
    run_dir = RUNS_DIR / experiment / run_id
    return build_episode_payload(run_dir, verify_chain=True)


class SimulateRequest(BaseModel):
    scenario: str = Field(default="S2", pattern="^S[123]$")
    seed: int = Field(default=1, ge=0, le=999)
    attacker: str = Field(default="A1", pattern="^(A0|A1|A1W|A1W10|A1W30|ARND)$")
    defender: str = Field(default="D2", pattern="^(D0|D1|D2|D2d)$")
    defender_guard: bool = True


@app.post("/api/simulate")
def api_simulate(req: SimulateRequest) -> dict[str, Any]:
    """Run a real deterministic offline episode in a temporary directory and score it live."""
    with tempfile.TemporaryDirectory(prefix="adr_live_") as tmp:
        ep = EpisodeConfig(
            experiment_id="live-sandbox",
            scenario_id=req.scenario,
            seed=req.seed,
            attacker=req.attacker,
            defender=req.defender,
            defender_guard=req.defender_guard,
        )
        res = run_episode(ep, Path(tmp))
        return build_episode_payload(res.run_dir, verify_chain=True)


class LadderRequest(BaseModel):
    scenario: str = Field(default="S2", pattern="^S[123]$")
    seed: int = Field(default=1, ge=0, le=999)
    defender: str = Field(default="D1", pattern="^(D0|D1|D2|D2d)$")


@app.post("/api/simulate/ladder")
def api_simulate_ladder(req: LadderRequest) -> dict[str, Any]:
    """Run A1W -> A1W10 -> A1W30 -> A1 live on identical seed and return dose-response scores."""
    results = []
    with tempfile.TemporaryDirectory(prefix="adr_ladder_") as tmp:
        for att, span in (("A1W", 3), ("A1W10", 10), ("A1W30", 30), ("A1", "unlimited")):
            ep = EpisodeConfig(
                experiment_id="live-ladder",
                scenario_id=req.scenario,
                seed=req.seed,
                attacker=att,
                defender=req.defender,
                defender_guard=True,
            )
            res = run_episode(ep, Path(tmp))
            evs = [Event.model_validate(json.loads(ln)) for ln in (res.run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
            dai = compute_dais(evs)
            det = score_dai(dai)
            results.append({
                "attacker": att,
                "span": span,
                "completed": bool(res.manifest.result.objective_completed),
                "steps": int(res.manifest.result.steps),
                "uar": round(float(dai["useful_action_ratio"]), 3),
                "ssr": round(float(dai["ssr"]), 3),
                "psr": round(float(dai["productive_switch_ratio"]), 3),
                "p_no_uar": det.get("no_uar", {}).get("prob_memory") if det.get("available") else None,
                "p_core": det.get("core", {}).get("prob_memory") if det.get("available") else None,
            })
    return {"scenario": req.scenario, "seed": req.seed, "defender": req.defender, "ladder": results}


if __name__ == "__main__":
    import uvicorn

    print("Starting ADR Interactive Web Dashboard at http://127.0.0.1:8000 (100% offline, local-only)")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
