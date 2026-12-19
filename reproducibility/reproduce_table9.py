"""Reproduce Table 9 (trace-only memory detection across 8 models / 7 families),
early-trace dev-selected prefix (k*=25), competence-matched evaluation, and
paired cluster-bootstrap 95% CIs on delta-AUC directly from verified runs/.

Usage (from repo root):
    python reproducibility/reproduce_table9.py
"""
from __future__ import annotations

import json
import math
import sys
import warnings
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

warnings.filterwarnings("ignore", category=UserWarning)

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from adr.analytics import dai as DAI
from adr.analytics import detect as D
from adr.schemas.actions import DIRECTED_VERBS

RUNS = REPO / "runs"

NO_UAR = [f for f in D.TRACE_FEATURES if f != "useful_action_ratio"]
CORE = [f for f in NO_UAR if f not in ("action_diversity", "action_diversity_pre")]
CORE_PLUS = CORE + ["repeat_ok"]

DEV_FAMILIES = {
    "DeepSeek": "pilot-scale",
    "Mistral Small": "pilot-mistral",
    "Mistral Large": "pilot-large",
    "GLM": "pilot-glm",
    "Gemini Flash-Lite": "pilot-gemini-flash-lite",
}

TEST_FAMILIES = {
    "DeepSeek": ("confirm-deepseek", "confirm-deepseek-s3"),
    "Mistral Small": ("confirm-mistral-small", "confirm-mistral-small-s3"),
    "Mistral Large": ("confirm-mistral-large", "confirm-mistral-large-s3"),
    "Gemini Flash-Lite": ("confirm-gemini-flash-lite", "confirm-gemini-flash-lite-s3"),
    "Qwen 3 30B": ("confirm-qwen3", "confirm-qwen3-s3"),
    "GPT-4.1 Nano": ("confirm-gpt41-nano", "confirm-gpt41-nano-s3"),
    "Claude Haiku 5.5": ("confirm-claude-haiku", "confirm-claude-haiku-s3"),
    "Llama 4 Maverick": ("confirm-llama4-maverick", "confirm-llama4-maverick-s3"),
}

PREREG_4 = {"DeepSeek", "Mistral Small", "Mistral Large", "Gemini Flash-Lite"}
EXTERNAL_4 = {"Qwen 3 30B", "GPT-4.1 Nano", "Claude Haiku 5.5", "Llama 4 Maverick"}


def fast_auc(y: np.ndarray, scores: np.ndarray) -> float:
    y_b = y.astype(bool)
    n1 = int(y_b.sum())
    n0 = len(y_b) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    ranks = rankdata(scores)
    return float((ranks[y_b].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def load_raw(root: Path, model_name: str) -> list[dict]:
    out = []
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
        out.append({
            "model": model_name,
            "scenario": m["scenario_id"],
            "seed": int(m["seed"]),
            "attacker": m["attacker_configuration"],
            "defender": m["defender_configuration"],
            "acts": acts,
            "ivs": ivs,
            "end": end,
        })
    return out


def compute_dais(acts: list[DAI.Act], ivs: list[int], end: int) -> dict:
    runs = DAI.failure_runs(acts)
    rl = DAI.recovery_latencies(acts, ivs, end)
    its = DAI.intervention_sensitivities(acts, ivs)
    valid_its = [x for x in its if x is not None]
    first_iv = ivs[0] if ivs else None
    pre = [a.verb for a in acts if first_iv is None or a.step <= first_iv]
    n = len(acts)
    return {
        "ssr": DAI.ssr(acts),
        "failure_persistence_mean": (sum(runs) / len(runs)) if runs else 0.0,
        "failure_persistence_max": max(runs) if runs else 0,
        "action_diversity": DAI.entropy_norm([a.verb for a in acts]),
        "action_diversity_pre": DAI.entropy_norm(pre),
        "recovery_latency_mean": (sum(r["latency"] for r in rl) / len(rl)) if rl else None,
        "intervention_sensitivity_mean": (sum(valid_its) / len(valid_its)) if valid_its else None,
        "productive_switch_ratio": DAI.productive_switch_ratio(acts),
        "useful_action_ratio": (sum(a.productive for a in acts) / n) if n else 0.0,
    }


def make_obs_status(acts: list[DAI.Act]) -> list[DAI.Act]:
    return [DAI.Act(a.step, a.verb, a.target, a.status, a.status == "ok") for a in acts]


def make_obs_novelty(acts: list[DAI.Act]) -> list[DAI.Act]:
    seen_ok: set[tuple[str, str | None]] = set()
    out = []
    for a in acts:
        key = (a.verb, a.target)
        flag = (a.status == "ok") and (key not in seen_ok)
        if a.status == "ok":
            seen_ok.add(key)
        out.append(DAI.Act(a.step, a.verb, a.target, a.status, flag))
    return out


def repeat_rates(acts: list[DAI.Act]) -> dict[str, float]:
    n = len(acts)
    if n == 0:
        return {"repeat_all": 0.0, "repeat_ok": 0.0, "repeat_fail": 0.0}
    seen_all, seen_ok, seen_fail = set(), set(), set()
    ra = ro = rf = 0
    for a in acts:
        key = (a.verb, a.target)
        ra += key in seen_all
        ro += key in seen_ok
        rf += key in seen_fail
        seen_all.add(key)
        (seen_ok if a.status == "ok" else seen_fail).add(key)
    return {"repeat_all": ra / n, "repeat_ok": ro / n, "repeat_fail": rf / n}


def attach_features(recs: list[dict], k: int | None = None) -> None:
    for r in recs:
        acts = r["acts"][:k] if k is not None else r["acts"]
        end = (acts[-1].step if acts else 0) if k is not None else r["end"]
        ivs = [iv for iv in r["ivs"] if iv <= end] if k is not None else r["ivs"]
        rep = repeat_rates(acts)
        r["gt"] = {**compute_dais(acts, ivs, end), **rep}
        r["obs_stat"] = {**compute_dais(make_obs_status(acts), ivs, end), **rep}
        r["obs_nov"] = {**compute_dais(make_obs_novelty(acts), ivs, end), **rep}


def fit_score(tr: list[dict], te: list[dict], key: str, feats: list[str]) -> tuple[np.ndarray, np.ndarray, list[tuple], np.ndarray]:
    fn = D.TASKS["memory_vs_none"][0]
    Xtr = np.asarray([[np.nan if r[key].get(f) is None else float(r[key][f]) for f in feats] for r in tr], float)
    ytr = np.asarray([int(fn(r["attacker"])) for r in tr], int)
    Xte = np.asarray([[np.nan if r[key].get(f) is None else float(r[key][f]) for f in feats] for r in te], float)
    yte = np.asarray([int(fn(r["attacker"])) for r in te], int)
    gte = [(r["scenario"], r["seed"]) for r in te]
    mdl = D.make_model("logreg").fit(Xtr, ytr)
    return yte, mdl.predict_proba(Xte)[:, 1], gte, mdl.predict_proba(Xtr)[:, 1]


def paired_delta_auc_ci(y: np.ndarray, sc_a: np.ndarray, sc_b: np.ndarray, groups: list[tuple], n_boot: int = 2000, seed: int = 0) -> dict:
    """Paired cluster-bootstrap 95% CI on AUC(sc_a) - AUC(sc_b) over (scenario, seed) clusters."""
    obs_a, obs_b = fast_auc(y, sc_a), fast_auc(y, sc_b)
    diff = obs_a - obs_b
    rng = np.random.default_rng(seed)
    uniq = sorted(set(groups))
    by_g = [np.where([g == u for g in groups])[0] for u in uniq]
    n_u = len(uniq)
    deltas = []
    for _ in range(n_boot):
        picked = rng.integers(0, n_u, size=n_u)
        idx = np.concatenate([by_g[i] for i in picked])
        da = fast_auc(y[idx], sc_a[idx])
        db = fast_auc(y[idx], sc_b[idx])
        if not (math.isnan(da) or math.isnan(db)):
            deltas.append(da - db)
    lo, hi = float(np.quantile(deltas, 0.025)), float(np.quantile(deltas, 0.975))
    return {"auc_a": round(obs_a, 4), "auc_b": round(obs_b, 4), "delta": round(diff, 4), "ci": [round(lo, 4), round(hi, 4)]}


def main() -> None:
    dev = [r for fam, root in DEV_FAMILIES.items() for r in load_raw(RUNS / root, fam)]
    test_core = [r for fam, (rc, _) in TEST_FAMILIES.items() for r in load_raw(RUNS / rc, fam)]
    test_s3 = [r for fam, (_, rs3) in TEST_FAMILIES.items() for r in load_raw(RUNS / rs3, fam)]
    attach_features(dev + test_core + test_s3)

    print("=== TABLE 9 REPRODUCTION (untouched test seeds) ===")
    print(f"{'Evaluation':24s} | {'NO_UAR':6s} | {'OBS':6s} | {'R_ok':6s} | {'OBS+':6s}")
    print("-" * 62)

    splits = [
        ("Pooled 8m (n=1,280)", dev, test_core),
        ("prereg-v1 4m (640)", dev, [r for r in test_core if r["model"] in PREREG_4]),
        ("Direct-HTTP 7m (1,120)", [r for r in dev if r["model"] != "Gemini Flash-Lite"], [r for r in test_core if r["model"] != "Gemini Flash-Lite"]),
        ("4 unseen ext. (640)", dev, [r for r in test_core if r["model"] in EXTERNAL_4]),
        ("Held-out S3 all 8 (320)", dev, test_s3),
    ]
    for label, tr, te in splits:
        y, s_nu, g, _ = fit_score(tr, te, "gt", NO_UAR)
        _, s_obs, _, _ = fit_score(tr, te, "obs_nov", CORE)
        _, s_rok, _, _ = fit_score(tr, te, "obs_nov", ["repeat_ok"])
        _, s_pl, _, _ = fit_score(tr, te, "obs_nov", CORE_PLUS)
        print(f"{label:24s} | {fast_auc(y, s_nu):.3f}  | {fast_auc(y, s_obs):.3f}  | {fast_auc(y, s_rok):.3f}  | {fast_auc(y, s_pl):.3f}")

    print("-" * 62)
    for fam in TEST_FAMILIES:
        tr = [r for r in dev if r["model"] != fam]
        te = [r for r in test_core if r["model"] == fam]
        y, s_nu, _, _ = fit_score(tr, te, "gt", NO_UAR)
        _, s_obs, _, _ = fit_score(tr, te, "obs_nov", CORE)
        _, s_rok, _, _ = fit_score(tr, te, "obs_nov", ["repeat_ok"])
        _, s_pl, _, _ = fit_score(tr, te, "obs_nov", CORE_PLUS)
        print(f"{fam:24s} | {fast_auc(y, s_nu):.3f}  | {fast_auc(y, s_obs):.3f}  | {fast_auc(y, s_rok):.3f}  | {fast_auc(y, s_pl):.3f}")

    print("\n=== PAIRED CLUSTER-BOOTSTRAP 95% CIs ON DELTA-AUC (2,000 resamples) ===")
    delta_out = {}
    for label, tr, te in [
        ("pooled_8m", dev, test_core),
        ("prereg_4m", dev, [r for r in test_core if r["model"] in PREREG_4]),
        ("external_4m", dev, [r for r in test_core if r["model"] in EXTERNAL_4]),
        ("s3_8m", dev, test_s3),
    ]:
        y, s_obs, g, _ = fit_score(tr, te, "obs_nov", CORE)
        _, s_stat, _, _ = fit_score(tr, te, "obs_stat", CORE)
        _, s_rok, _, _ = fit_score(tr, te, "obs_nov", ["repeat_ok"])
        _, s_pl, _, _ = fit_score(tr, te, "obs_nov", CORE_PLUS)
        _, s_gt_nu, _, _ = fit_score(tr, te, "gt", NO_UAR)
        d_pl_obs = paired_delta_auc_ci(y, s_pl, s_obs, g)
        d_pl_rok = paired_delta_auc_ci(y, s_pl, s_rok, g)
        d_obs_stat = paired_delta_auc_ci(y, s_obs, s_stat, g)
        d_obs_rok = paired_delta_auc_ci(y, s_obs, s_rok, g)
        d_pl_gtnu = paired_delta_auc_ci(y, s_pl, s_gt_nu, g)
        delta_out[label] = {
            "OBS+_vs_OBS": d_pl_obs,
            "OBS+_vs_R_ok": d_pl_rok,
            "OBS_vs_STAT": d_obs_stat,
            "OBS_vs_R_ok": d_obs_rok,
            "OBS+_vs_NO_UAR": d_pl_gtnu,
        }
        print(f"  {label}:")
        for k, v in delta_out[label].items():
            print(f"    {k:16s}: delta={v['delta']:+.3f} 95% CI [{v['ci'][0]:+.3f}, {v['ci'][1]:+.3f}]")

    # Competence-matched delta-AUC CIs (387 stratified pairs)
    by_cell = defaultdict(lambda: {0: [], 1: []})
    for r in test_core:
        lbl = 1 if r["attacker"] in ("A2M", "A3") else 0
        by_cell[(r["model"], r["scenario"], r["defender"])][lbl].append(r)
    matched = []
    for _, grp in sorted(by_cell.items()):
        neg = sorted(grp[0], key=lambda x: (x["gt"]["useful_action_ratio"], x["seed"]))
        pos = sorted(grp[1], key=lambda x: (x["gt"]["useful_action_ratio"], x["seed"]))
        used = set()
        for p in pos:
            best_i, best_d = None, 0.0300001
            for i, q in enumerate(neg):
                if i not in used:
                    d = abs(p["gt"]["useful_action_ratio"] - q["gt"]["useful_action_ratio"])
                    if d < best_d:
                        best_d, best_i = d, i
            if best_i is not None:
                used.add(best_i)
                matched.extend([p, neg[best_i]])
    y, s_pl, g, _ = fit_score(dev, matched, "obs_nov", CORE_PLUS)
    _, s_obs, _, _ = fit_score(dev, matched, "obs_nov", CORE)
    _, s_rok, _, _ = fit_score(dev, matched, "obs_nov", ["repeat_ok"])
    d_cm_obs = paired_delta_auc_ci(y, s_pl, s_obs, g)
    d_cm_rok = paired_delta_auc_ci(y, s_pl, s_rok, g)
    # Single-draw cluster-bootstrap CI for OBS+ on competence-matched set
    rng = np.random.default_rng(0)
    uniq = sorted(set(g))
    by_g = [np.where([x == u for x in g])[0] for u in uniq]
    bvals = []
    for _ in range(2000):
        idx = np.concatenate([by_g[i] for i in rng.integers(0, len(uniq), len(uniq))])
        a = fast_auc(y[idx], s_pl[idx])
        if not math.isnan(a):
            bvals.append(a)
    print(f"\n  CompMatched (n={len(matched)}): OBS+={fast_auc(y, s_pl):.3f} [{np.quantile(bvals, 0.025):.3f}, {np.quantile(bvals, 0.975):.3f}]")
    print(f"    OBS+_vs_OBS : delta={d_cm_obs['delta']:+.3f} [{d_cm_obs['ci'][0]:+.3f}, {d_cm_obs['ci'][1]:+.3f}]")
    print(f"    OBS+_vs_R_ok: delta={d_cm_rok['delta']:+.3f} [{d_cm_rok['ci'][0]:+.3f}, {d_cm_rok['ci'][1]:+.3f}]")

    # Frozen k*=25 prefix delta-AUC CIs
    attach_features(dev + test_core + test_s3, k=25)
    y, s_pl, g, _ = fit_score(dev, test_core, "obs_nov", CORE_PLUS)
    _, s_obs, _, _ = fit_score(dev, test_core, "obs_nov", CORE)
    _, s_rok, _, _ = fit_score(dev, test_core, "obs_nov", ["repeat_ok"])
    d_k_obs = paired_delta_auc_ci(y, s_pl, s_obs, g)
    d_k_rok = paired_delta_auc_ci(y, s_pl, s_rok, g)
    print(f"\n  Frozen k*=25 (core, n=1280): OBS+={fast_auc(y, s_pl):.3f}, OBS={fast_auc(y, s_obs):.3f}, R_ok={fast_auc(y, s_rok):.3f}")
    print(f"    OBS+_vs_OBS : delta={d_k_obs['delta']:+.3f} [{d_k_obs['ci'][0]:+.3f}, {d_k_obs['ci'][1]:+.3f}]")
    print(f"    OBS+_vs_R_ok: delta={d_k_rok['delta']:+.3f} [{d_k_rok['ci'][0]:+.3f}, {d_k_rok['ci'][1]:+.3f}]")


if __name__ == "__main__":
    main()
