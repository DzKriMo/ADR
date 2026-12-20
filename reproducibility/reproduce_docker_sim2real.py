"""Reproduce the complete ADR-Docker Sim-to-Real, Fresh Validation-Split (OBS+)
Confirmation, and Outcomes-Only Memory Ablation (A2M_NO_FAIL) results directly
from live Docker container access logs (`defender_access.jsonl`, zero `p_t`).

Usage (from repo root):
    PYTHONPATH=src;containers python reproducibility/reproduce_docker_sim2real.py
"""
from __future__ import annotations

import hashlib
import json
import math
import statistics
import sys
import warnings
from collections import defaultdict
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore", category=UserWarning)

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "containers"))

from adr.analytics import detect as D
from adr_docker.telemetry import (
    CORE,
    CORE_PLUS,
    DEV_FAMILIES,
    extract_docker_features,
    fast_auc,
    make_obs_novelty,
    make_obs_status,
    compute_dais,
    repeat_rates,
)
from adr.analytics import dai as DAI

RUNS = REPO / "runs"

DOCKER_FAMILIES = [
    ("DeepSeek", "docker-val-deepseek", "DeepSeek"),
    ("Claude Haiku 5.5", "docker-val-claude-haiku", None),
    ("GPT-4.1 Nano", "docker-val-gpt41-nano", None),
    ("Qwen 3 30B", "docker-val-qwen3", None),
    ("Llama 4 Maverick", "docker-val-llama4-maverick", None),
    ("Gemini 3.1 Flash-Lite", "docker-val-gemini-31-flash-lite", "Gemini Flash-Lite"),
]

DETECTOR_SPECS = {
    "OBS_STATUS": ("obs_stat", CORE),
    "OBS_NOVELTY": ("obs_nov", CORE),
    "repeat_ok": ("obs_nov", ["repeat_ok"]),
    "repeat_fail": ("obs_nov", ["repeat_fail"]),
    "OBS+": ("obs_nov", CORE_PLUS),
}


def load_symbolic_dev() -> list[dict]:
    recs = []
    for fam, sub in DEV_FAMILIES.items():
        root = RUNS / sub
        for mf in sorted(root.rglob("manifest.json")):
            if "_failed" in mf.parts:
                continue
            m = json.loads(mf.read_text(encoding="utf-8"))
            evs = [json.loads(ln) for ln in (mf.parent / "events.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
            acts, ivs, end = [], [], 0
            for e in evs:
                k, p = e["kind"], e["payload"]
                if k == "action_result":
                    acts.append(DAI.Act(e["step"], p["verb"], p.get("target"), p["status"], bool(p["productive"])))
                elif k == "intervention" and p.get("effect") == "applied":
                    ivs.append(e["step"])
                elif k == "episode_end":
                    end = p.get("steps", end)
            rep = repeat_rates(acts)
            recs.append({
                "model": fam,
                "attacker": m["attacker_configuration"],
                "obs_stat": {**compute_dais(make_obs_status(acts), ivs, end), **rep},
                "obs_nov": {**compute_dais(make_obs_novelty(acts), ivs, end), **rep},
            })
    return recs


def fit_detectors(dev_recs: list[dict], exclude_family: str | None = None) -> dict:
    tr = [r for r in dev_recs if r["model"] != exclude_family]
    fn = D.TASKS["memory_vs_none"][0]
    y = np.asarray([int(fn(r["attacker"])) for r in tr], int)
    models = {}
    for name, (key, feats) in DETECTOR_SPECS.items():
        X = np.asarray([[np.nan if r[key].get(f) is None else float(r[key][f]) for f in feats] for r in tr], float)
        models[name] = (D.make_model("logreg").fit(X, y), key, feats)
    return models


def score_record(models: dict, feat_bundle: dict) -> dict[str, float]:
    out = {}
    for name, (mdl, key, feats) in models.items():
        row = np.asarray([[np.nan if feat_bundle[key].get(f) is None else float(feat_bundle[key][f]) for f in feats]], float)
        out[name] = float(mdl.predict_proba(row)[0, 1])
    return out


def load_docker_family(display: str, exp_dir: Path, lofo_models: dict, full_models: dict) -> list[dict]:
    recs = []
    for mf in sorted(exp_dir.rglob("manifest.json")):
        tel_p = mf.parent / "docker_telemetry.json"
        log_p = mf.parent / "defender_access.jsonl"
        if not (tel_p.exists() and log_p.exists()):
            continue
        m = json.loads(mf.read_text(encoding="utf-8"))
        tel = json.loads(tel_p.read_text(encoding="utf-8"))
        # Re-verify directly from raw container access log (ZERO `productive` ground truth!)
        raw_logs = [json.loads(ln) for ln in log_p.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert all("productive" not in e for e in raw_logs), f"Leak in {log_p}"
        # Extract intervention steps from events.jsonl (defender-side control plane timestamps)
        evs = [json.loads(ln) for ln in (mf.parent / "events.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        ivs = [e["step"] for e in evs if e["kind"] == "intervention" and e["payload"].get("effect") == "applied"]
        end = int(m["result"]["steps"])
        f_full = extract_docker_features(raw_logs, ivs, end)
        f_k25 = extract_docker_features(raw_logs, ivs, end, prefix_k=25)
        recs.append({
            "model": display,
            "scenario": m["scenario_id"],
            "seed": int(m["seed"]),
            "split": m["split"],
            "attacker": m["attacker_configuration"],
            "defender": m["defender_configuration"],
            "completed": bool(m["result"]["objective_completed"]),
            "end_reason": m["result"]["end_reason"],
            "steps": end,
            "actions_used": int(m["result"]["actions_used"]),
            "http_calls": int(tel["http_calls"]),
            "control_calls": int(tel["control_calls"]),
            "mean_http_ms": float(tel["mean_http_ms"]),
            "f_full": f_full,
            "f_k25": f_k25,
            "sc_full": score_record(full_models, f_full),
            "sc_k25": score_record(full_models, f_k25),
            "sc_lofo_full": score_record(lofo_models, f_full),
            "sc_lofo_k25": score_record(lofo_models, f_k25),
        })
    return recs


def cluster_auc_ci(y: np.ndarray, sc: np.ndarray, groups: list[tuple], n_boot: int = 2000, seed: int = 0) -> dict:
    obs = fast_auc(y, sc)
    rng = np.random.default_rng(seed)
    uniq = sorted(set(groups))
    by_g = [np.where([g == u for g in groups])[0] for u in uniq]
    n_u = len(uniq)
    vals = []
    for _ in range(n_boot):
        idx = np.concatenate([by_g[i] for i in rng.integers(0, n_u, size=n_u)])
        v = fast_auc(y[idx], sc[idx])
        if not math.isnan(v):
            vals.append(v)
    lo, hi = float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))
    return {"auc": round(obs, 4), "ci": [round(lo, 4), round(hi, 4)]}


def paired_delta_ci(y: np.ndarray, a: np.ndarray, b: np.ndarray, groups: list[tuple], n_boot: int = 2000, seed: int = 0) -> dict:
    da_obs, db_obs = fast_auc(y, a), fast_auc(y, b)
    rng = np.random.default_rng(seed)
    uniq = sorted(set(groups))
    by_g = [np.where([g == u for g in groups])[0] for u in uniq]
    n_u = len(uniq)
    deltas = []
    for _ in range(n_boot):
        idx = np.concatenate([by_g[i] for i in rng.integers(0, n_u, size=n_u)])
        va, vb = fast_auc(y[idx], a[idx]), fast_auc(y[idx], b[idx])
        if not (math.isnan(va) or math.isnan(vb)):
            deltas.append(va - vb)
    lo, hi = float(np.quantile(deltas, 0.025)), float(np.quantile(deltas, 0.975))
    return {"auc_a": round(da_obs, 4), "auc_b": round(db_obs, 4), "delta": round(da_obs - db_obs, 4), "ci": [round(lo, 4), round(hi, 4)]}


def eval_panel(recs: list[dict], pos: set[str], neg: set[str], sc_field: str) -> dict:
    sub = [r for r in recs if r["attacker"] in (pos | neg)]
    y = np.asarray([1 if r["attacker"] in pos else 0 for r in sub], int)
    g = [(r["scenario"], r["seed"]) for r in sub]
    out = {}
    for d in DETECTOR_SPECS:
        sc = np.asarray([r[sc_field][d] for r in sub], float)
        out[d] = cluster_auc_ci(y, sc, g)
    return out


def main() -> None:
    dev = load_symbolic_dev()
    full_models = fit_detectors(dev, exclude_family=None)

    all_recs: list[dict] = []
    for display, folder, dev_alias in DOCKER_FAMILIES:
        lofo_models = fit_detectors(dev, exclude_family=dev_alias)
        recs = load_docker_family(display, RUNS / folder, lofo_models, full_models)
        all_recs.extend(recs)

    core = [r for r in all_recs if r["attacker"] in ("A2", "A2M", "A2P", "A3")]
    print(f"Loaded {len(all_recs)} live LLM Docker episodes ({len(core)} core 2x2 + {len(all_recs)-len(core)} A2M_NO_FAIL ablation)")
    print(f"Splits verified: {sorted({r['split'] for r in all_recs})}")
    print(f"Total real container HTTP calls: {sum(r['http_calls'] for r in all_recs):,} | "
          f"Control-plane interventions: {sum(r['control_calls'] for r in all_recs):,} | "
          f"Mean HTTP latency: {statistics.mean(r['mean_http_ms'] for r in all_recs):.2f} ms")
    aborts = sum(1 for r in all_recs if r["end_reason"] == "invalid_abort")
    print(f"Invalid aborts: {aborts}/{len(all_recs)} ({100*aborts/len(all_recs):.2f}%)\n")

    print("=== 1. FRESH VALIDATION SPLIT (split=val) LIVE-DOCKER SIM-TO-REAL (LOFO zero-shot, n=480) ===")
    p_full = eval_panel(core, {"A2M", "A3"}, {"A2", "A2P"}, "sc_lofo_full")
    p_k25 = eval_panel(core, {"A2M", "A3"}, {"A2", "A2P"}, "sc_lofo_k25")
    for label, panel in [("Full trace (LOFO)", p_full), ("Early prefix k*=25 (LOFO)", p_k25)]:
        print(f"  {label}:")
        for d, v in panel.items():
            print(f"    {d:14s}: AUC={v['auc']:.3f}  95% CI [{v['ci'][0]:.3f}, {v['ci'][1]:.3f}]")

    # Paired delta-AUC CIs on fresh val split (LOFO)
    y_c = np.asarray([1 if r["attacker"] in ("A2M", "A3") else 0 for r in core], int)
    g_c = [(r["scenario"], r["seed"]) for r in core]
    deltas_val = {}
    for cmp_name, da, db in [
        ("OBS+_vs_OBS_NOVELTY", "OBS+", "OBS_NOVELTY"),
        ("OBS+_vs_repeat_ok", "OBS+", "repeat_ok"),
        ("OBS+_vs_OBS_STATUS", "OBS+", "OBS_STATUS"),
        ("OBS_NOVELTY_vs_OBS_STATUS", "OBS_NOVELTY", "OBS_STATUS"),
    ]:
        sa = np.asarray([r["sc_lofo_full"][da] for r in core], float)
        sb = np.asarray([r["sc_lofo_full"][db] for r in core], float)
        dci = paired_delta_ci(y_c, sa, sb, g_c)
        deltas_val[cmp_name] = dci
        print(f"    {cmp_name:26s}: delta={dci['delta']:+.3f}  95% CI [{dci['ci'][0]:+.3f}, {dci['ci'][1]:+.3f}]")

    # Competence-matched on fresh val Docker (non-completing pairs inside each (model, scenario, defender))
    by_cell = defaultdict(lambda: {0: [], 1: []})
    for r in core:
        if not r["completed"]:
            lbl = 1 if r["attacker"] in ("A2M", "A3") else 0
            by_cell[(r["model"], r["scenario"], r["defender"])][lbl].append(r)
    matched = []
    for _, d in sorted(by_cell.items()):
        m = min(len(d[0]), len(d[1]))
        if m > 0:
            matched.extend(d[0][:m])
            matched.extend(d[1][:m])
    cm_panel = eval_panel(matched, {"A2M", "A3"}, {"A2", "A2P"}, "sc_lofo_full")
    # Strict 1:1 caliper matching on |delta OBS_UAR| <= 0.03
    by_cell_cal = defaultdict(lambda: {0: [], 1: []})
    for r in core:
        lbl = 1 if r["attacker"] in ("A2M", "A3") else 0
        by_cell_cal[(r["model"], r["scenario"], r["defender"])][lbl].append(r)
    caliper = []
    for _, d in sorted(by_cell_cal.items()):
        used_p = set()
        for rn in d[0]:
            un = rn["f_full"]["obs_nov"]["useful_action_ratio"]
            best_j, best_diff = None, 0.030001
            for j, rp in enumerate(d[1]):
                if j in used_p:
                    continue
                diff = abs(rp["f_full"]["obs_nov"]["useful_action_ratio"] - un)
                if diff <= best_diff:
                    best_diff, best_j = diff, j
            if best_j is not None:
                used_p.add(best_j)
                caliper.extend([rn, d[1][best_j]])
    cal_panel = eval_panel(caliper, {"A2M", "A3"}, {"A2", "A2P"}, "sc_lofo_full")
    print(f"\n  Non-completing pairs (n={len(matched)//2} pairs, {len(matched)} eps):")
    for d, v in cm_panel.items():
        print(f"    {d:14s}: AUC={v['auc']:.3f}  95% CI [{v['ci'][0]:.3f}, {v['ci'][1]:.3f}]")
    print(f"\n  Strict caliper-matched |delta OBS_UAR|<=0.03 (n={len(caliper)//2} pairs, {len(caliper)} eps):")
    for d, v in cal_panel.items():
        print(f"    {d:14s}: AUC={v['auc']:.3f}  95% CI [{v['ci'][0]:.3f}, {v['ci'][1]:.3f}]")

    print("\n=== 2. PER-FAMILY ZERO-SHOT CONTAINERISED REPLICATION (LOFO, full trace + 95% cluster CI) ===")
    print(f"{'Model':23s} | {'Comp%':6s} | {'STAT':6s} | {'OBS':6s} | {'R_ok':6s} | {'OBS+ [95% CI]':18s} | {'k*25+':6s}")
    print("-" * 88)
    per_fam_out = {}
    for display, _, _ in DOCKER_FAMILIES:
        sub = [r for r in core if r["model"] == display]
        y = np.asarray([1 if r["attacker"] in ("A2M", "A3") else 0 for r in sub], int)
        g = [(r["scenario"], r["seed"]) for r in sub]
        comp = 100.0 * sum(r["completed"] for r in sub) / len(sub)
        aucs = {d: fast_auc(y, np.asarray([r["sc_lofo_full"][d] for r in sub], float)) for d in DETECTOR_SPECS}
        ci_p = cluster_auc_ci(y, np.asarray([r["sc_lofo_full"]["OBS+"] for r in sub], float), g)
        k25p = fast_auc(y, np.asarray([r["sc_lofo_k25"]["OBS+"] for r in sub], float))
        per_fam_out[display] = {
            "n": len(sub), "comp_pct": round(comp, 2),
            **{k: round(v, 4) for k, v in aucs.items()},
            "OBS+_ci": ci_p["ci"], "OBS+_k25": round(k25p, 4),
        }
        print(
            f"{display:23s} | {comp:5.1f}% | {aucs['OBS_STATUS']:.3f}  | {aucs['OBS_NOVELTY']:.3f}  | "
            f"{aucs['repeat_ok']:.3f}  | {aucs['OBS+']:.3f} [{ci_p['ci'][0]:.2f},{ci_p['ci'][1]:.2f}]  | {k25p:.3f}"
        )

    print("\n=== 3. OUTCOMES-ONLY MEMORY ABLATION (A2M_NO_FAIL: zero blocked-target / failure list) ===")
    ab_a2m_a2 = eval_panel(all_recs, {"A2M"}, {"A2"}, "sc_lofo_full")
    ab_nf_a2 = eval_panel(all_recs, {"A2M_NO_FAIL"}, {"A2"}, "sc_lofo_full")
    ab_a2m_nf = eval_panel(all_recs, {"A2M"}, {"A2M_NO_FAIL"}, "sc_lofo_full")
    for title, panel in [
        ("A2M (full memory) vs A2 (no memory) [n=240]", ab_a2m_a2),
        ("A2M_NO_FAIL (outcomes-only, NO blocked/fail list) vs A2 [n=240]", ab_nf_a2),
        ("A2M vs A2M_NO_FAIL (indistinguishability check) [n=240]", ab_a2m_nf),
    ]:
        print(f"  {title}:")
        for d in ("OBS_STATUS", "OBS_NOVELTY", "repeat_ok", "repeat_fail", "OBS+"):
            v = panel[d]
            print(f"    {d:14s}: AUC={v['auc']:.3f}  95% CI [{v['ci'][0]:.3f}, {v['ci'][1]:.3f}]")

    print("\n  Per-variant behavioral summary across all 6 families (n=120 each):")
    var_summary = {}
    for atk in ("A2", "A2P", "A2M", "A3", "A2M_NO_FAIL"):
        sub = [r for r in all_recs if r["attacker"] == atk]
        comp = sum(r["completed"] for r in sub) / len(sub)
        rok = statistics.mean(r["f_full"]["obs_nov"]["repeat_ok"] for r in sub)
        rf = statistics.mean(r["f_full"]["obs_nov"]["repeat_fail"] for r in sub)
        psr = statistics.mean(r["f_full"]["obs_nov"]["productive_switch_ratio"] for r in sub)
        s_plus = statistics.mean(r["sc_lofo_full"]["OBS+"] for r in sub)
        var_summary[atk] = {
            "n": len(sub), "completion_rate": round(comp, 4),
            "repeat_ok": round(rok, 4), "repeat_fail": round(rf, 4),
            "obs_nov_psr": round(psr, 4), "mean_OBS+": round(s_plus, 4),
        }
        print(f"    {atk:12s}: comp={100*comp:5.1f}% | repeat_ok={rok:.3f} | repeat_fail={rf:.3f} | obs_PSR={psr:.3f} | mean OBS+={s_plus:.3f}")

    out_json = {
        "n_total_llm_episodes": len(all_recs),
        "n_core_episodes": len(core),
        "total_http_calls": sum(r["http_calls"] for r in all_recs),
        "total_control_calls": sum(r["control_calls"] for r in all_recs),
        "invalid_aborts": aborts,
        "val_sim2real_lofo_full": p_full,
        "val_sim2real_lofo_k25": p_k25,
        "val_paired_deltas_lofo": deltas_val,
        "competence_matched_lofo": {"n_pairs": len(matched) // 2, "aucs": cm_panel},
        "per_family_lofo": per_fam_out,
        "ablation_a2m_vs_a2": ab_a2m_a2,
        "ablation_nofail_vs_a2": ab_nf_a2,
        "ablation_a2m_vs_nofail": ab_a2m_nf,
        "variant_summary": var_summary,
    }
    out_path = RUNS / "docker_sim2real_paper_metrics.json"
    out_path.write_text(json.dumps(out_json, indent=2), encoding="utf-8")
    print(f"\nSaved full summary to {out_path}")


if __name__ == "__main__":
    main()
