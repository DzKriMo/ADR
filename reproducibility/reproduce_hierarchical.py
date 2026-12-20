"""Hierarchical sensitivity analysis (crossed random effects + two-way cluster bootstrap)
and exact audit of Point 5 consistency numbers across all verified symbolic & Docker runs.

Addresses cross-classification of models sharing identical (scenario, seed) clusters:
  - Crossed linear mixed-effects model (via REML/OLS variance components + Satterthwaite/two-way SE)
    and two-way cluster bootstrap (resampling BOTH models AND (scenario, seed) clusters) for C1-C3.
  - Two-way cluster bootstrap (resampling BOTH models AND (scenario, seed) clusters) +
    model-level and seed-level single-cluster bootstraps for C4 (NO_UAR) and OBS+ ROC-AUCs.

Usage (from repo root):
    PYTHONPATH=src;containers python reproducibility/reproduce_hierarchical.py
"""
from __future__ import annotations

import json
import math
import sys
import warnings
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

warnings.filterwarnings("ignore", category=UserWarning)

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "containers"))
sys.path.insert(0, str(REPO / "reproducibility"))

import reproduce_table9 as T9
import reproduce_docker_sim2real as DR
from adr.schemas.actions import DIRECTED_VERBS

RUNS = REPO / "runs"


def two_way_mean_ci(
    vals: np.ndarray,
    models: list[str],
    clusters: list[tuple],
    n_boot: int = 2000,
    seed: int = 42,
) -> dict:
    """Two-way crossed (pigeonhole) bootstrap + crossed random-effects analytical SE for paired contrasts."""
    mean = float(np.mean(vals))
    uniq_m = sorted(set(models))
    uniq_c = sorted(set(clusters))
    M, C = len(uniq_m), len(uniq_c)

    # Build M x C matrix of cell means (exact balanced grid for matched contrasts)
    mat = np.full((M, C), np.nan)
    m_idx = {m: i for i, m in enumerate(uniq_m)}
    c_idx = {c: j for j, c in enumerate(uniq_c)}
    cells = defaultdict(list)
    for v, m, c in zip(vals, models, clusters):
        cells[(m_idx[m], c_idx[c])].append(v)
    for (i, j), vs in cells.items():
        mat[i, j] = float(np.mean(vs))

    # 1. Pigeonhole / two-way crossed bootstrap (Owen 2007): resample M models AND C clusters independently
    rng = np.random.default_rng(seed)
    boots_2way = []
    boots_seed = []
    boots_mod = []
    for _ in range(n_boot):
        im = rng.integers(0, M, size=M)
        ic = rng.integers(0, C, size=C)
        sub_2w = mat[np.ix_(im, ic)]
        boots_2way.append(float(np.nanmean(sub_2w)))
        boots_seed.append(float(np.nanmean(mat[:, ic])))
        boots_mod.append(float(np.nanmean(mat[im, :])))

    # 2. Crossed random-effects ANOVA variance components:
    #    Y_ij = mu + u_i (model) + v_j (seed/cluster) + e_ij
    #    Var(Y_bar) = sigma_u^2 / M + sigma_v^2 / C + sigma_e^2 / (M*C)
    #    Using exact unbiased MoM / REML-equivalent balanced two-way ANOVA estimators
    grand = float(np.nanmean(mat))
    row_means = np.nanmean(mat, axis=1)
    col_means = np.nanmean(mat, axis=0)
    ms_m = C * float(np.var(row_means, ddof=1)) if M > 1 else 0.0
    ms_c = M * float(np.var(col_means, ddof=1)) if C > 1 else 0.0
    resid = mat - row_means[:, None] - col_means[None, :] + grand
    df_e = max(1, (M - 1) * (C - 1))
    ms_e = float(np.nansum(resid ** 2)) / df_e

    sig2_m = max(0.0, (ms_m - ms_e) / C)
    sig2_c = max(0.0, (ms_c - ms_e) / M)
    sig2_e = ms_e
    var_mean = sig2_m / M + sig2_c / C + sig2_e / (M * C)
    se_lmm = math.sqrt(var_mean)
    # Satterthwaite effective degrees of freedom for linear combination (MS_m + MS_c - MS_e)/(M*C)
    # Conservative Satterthwaite: df_eff = (ms_m + ms_c - ms_e)^2 / (ms_m^2/(M-1) + ms_c^2/(C-1) + ms_e^2/df_e)
    num = (var_mean * M * C) ** 2
    den = (ms_m ** 2) / max(1, M - 1) + (ms_c ** 2) / max(1, C - 1) + (ms_e ** 2) / df_e
    df_sat = max(1.0, min(M * C - 1, num / den)) if den > 0 else float(M - 1)
    t_val = mean / se_lmm if se_lmm > 0 else float("inf")
    p_lmm = float(2.0 * stats.t.sf(abs(t_val), df=df_sat))
    t_crit = float(stats.t.ppf(0.975, df=df_sat))
    ci_lmm = [round(mean - t_crit * se_lmm, 4), round(mean + t_crit * se_lmm, 4)]

    # Naive bootstrap CI (treating M*C units as independent)
    boots_naive = [float(np.mean(rng.choice(vals, size=len(vals), replace=True))) for _ in range(n_boot)]

    return {
        "n_units": len(vals),
        "M": M,
        "C": C,
        "est": round(mean, 4),
        "naive_ci": [round(float(np.quantile(boots_naive, 0.025)), 4), round(float(np.quantile(boots_naive, 0.975)), 4)],
        "seed_ci": [round(float(np.quantile(boots_seed, 0.025)), 4), round(float(np.quantile(boots_seed, 0.975)), 4)],
        "model_ci": [round(float(np.quantile(boots_mod, 0.025)), 4), round(float(np.quantile(boots_mod, 0.975)), 4)],
        "twoway_ci": [round(float(np.quantile(boots_2way, 0.025)), 4), round(float(np.quantile(boots_2way, 0.975)), 4)],
        "lmm_se": round(se_lmm, 4),
        "lmm_df": round(df_sat, 2),
        "lmm_ci": ci_lmm,
        "lmm_p": round(p_lmm, 5),
        "var_comp": {"model": round(sig2_m, 5), "cluster": round(sig2_c, 5), "resid": round(sig2_e, 5)},
    }


def two_way_auc_ci(
    y: np.ndarray,
    scores: np.ndarray,
    models: list[str],
    clusters: list[tuple],
    n_boot: int = 2000,
    seed: int = 42,
) -> dict:
    """Compare single-cluster (seed), model-cluster, and two-way crossed (model x seed) bootstrap 95% CIs on AUC."""
    obs = T9.fast_auc(y, scores)
    uniq_m = sorted(set(models))
    uniq_c = sorted(set(clusters))
    M, C = len(uniq_m), len(uniq_c)

    # Index episodes by (model_idx, cluster_idx)
    cell_idx = defaultdict(list)
    m_map = {m: i for i, m in enumerate(uniq_m)}
    c_map = {c: j for j, c in enumerate(uniq_c)}
    by_c = defaultdict(list)
    by_m = defaultdict(list)
    for k, (m, c) in enumerate(zip(models, clusters)):
        mi, ci = m_map[m], c_map[c]
        cell_idx[(mi, ci)].append(k)
        by_c[ci].append(k)
        by_m[mi].append(k)

    rng = np.random.default_rng(seed)
    b_seed, b_mod, b_2way = [], [], []
    for _ in range(n_boot):
        ic = rng.integers(0, C, size=C)
        im = rng.integers(0, M, size=M)

        # Seed-cluster only (all M models kept together per sampled cluster)
        idx_c = [k for j in ic for k in by_c[j]]
        v_c = T9.fast_auc(y[idx_c], scores[idx_c])
        if not math.isnan(v_c):
            b_seed.append(v_c)

        # Model-cluster only (all C clusters kept per sampled model)
        idx_m = [k for i in im for k in by_m[i]]
        v_m = T9.fast_auc(y[idx_m], scores[idx_m])
        if not math.isnan(v_m):
            b_mod.append(v_m)

        # Two-way crossed bootstrap: sampled models x sampled clusters
        idx_2 = [k for i in im for j in ic for k in cell_idx[(i, j)]]
        v_2 = T9.fast_auc(y[idx_2], scores[idx_2])
        if not math.isnan(v_2):
            b_2way.append(v_2)

    return {
        "auc": round(obs, 4),
        "M": M,
        "C": C,
        "seed_ci": [round(float(np.quantile(b_seed, 0.025)), 4), round(float(np.quantile(b_seed, 0.975)), 4)],
        "model_ci": [round(float(np.quantile(b_mod, 0.025)), 4), round(float(np.quantile(b_mod, 0.975)), 4)],
        "twoway_ci": [round(float(np.quantile(b_2way, 0.025)), 4), round(float(np.quantile(b_2way, 0.975)), 4)],
    }


def main() -> None:
    print("Loading symbolic dev + test + S3 + D2 runs...")
    dev = [r for fam, root in T9.DEV_FAMILIES.items() for r in T9.load_raw(RUNS / root, fam)]
    test_core = [r for fam, (rc, _) in T9.TEST_FAMILIES.items() for r in T9.load_raw(RUNS / rc, fam)]
    test_s3 = [r for fam, (_, rs3) in T9.TEST_FAMILIES.items() for r in T9.load_raw(RUNS / rs3, fam)]
    test_d2 = []
    for fam, (rc, _) in T9.TEST_FAMILIES.items():
        d2_dir = RUNS / (rc + "-d2")
        if d2_dir.exists():
            test_d2.extend(T9.load_raw(d2_dir, fam))
    T9.attach_features(dev + test_core + test_s3 + test_d2)

    # =================== POINT 5 EXACT AUDIT ===================
    print("\n=== POINT 5 NUMBER AUDIT ===")
    # 1. Agreement of OBS_STATUS with p_t across ALL 67,152 core test actions
    total_acts = agree_stat = rep_ok_count = unprod_ok = 0
    for r in test_core:
        seen_ok = set()
        for a in r["acts"]:
            total_acts += 1
            stat_flag = (a.status == "ok")
            if stat_flag == a.productive:
                agree_stat += 1
            if a.status == "ok" and not a.productive:
                unprod_ok += 1
            if a.status == "ok" and (a.verb, a.target) in seen_ok:
                rep_ok_count += 1
            if a.status == "ok":
                seen_ok.add((a.verb, a.target))
    print(f"All core test actions (N={total_acts:,}):")
    print(f"  OBS_STATUS agreement with p_t: {100*agree_stat/total_acts:.2f}% (disagree = {100*(1-agree_stat/total_acts):.2f}%)")
    print(f"  Unproductive status=='ok' actions: {unprod_ok:,}/{total_acts:,} ({100*unprod_ok/total_acts:.2f}%)")
    print(f"  Repeated-ok (verb,target) actions: {rep_ok_count:,}/{total_acts:,} ({100*rep_ok_count/total_acts:.2f}%)")

    # 2. Repeated unproductive directed action rate per variant (A2, A2P, A2M, A3)
    for atk in ("A2", "A2P", "A2M", "A3"):
        sub = [r for r in test_core if r["attacker"] == atk]
        rates = []
        tot_dir = tot_rep_unprod = 0
        for r in sub:
            seen_unprod = set()
            seen_any_dir = set()
            n_dir = n_rep_u = 0
            for a in r["acts"]:
                if a.verb in DIRECTED_VERBS:
                    n_dir += 1
                    tot_dir += 1
                    key = (a.verb, a.target)
                    if not a.productive and key in seen_any_dir:
                        n_rep_u += 1
                        tot_rep_unprod += 1
                    seen_any_dir.add(key)
                    if not a.productive:
                        seen_unprod.add(key)
            if n_dir:
                rates.append(n_rep_u / n_dir)
        print(f"  {atk:4s}: mean ep repeat-unprod directed={100*np.mean(rates):.2f}% | pooled={100*tot_rep_unprod/tot_dir:.2f}%")

    # 3. Check PSR_c increase for A2M vs A2 across all 8 models (Point 5b)
    print("\n  PSR (A2M vs A2, core D0/D1) per model:")
    n_pos = 0
    for fam in T9.TEST_FAMILIES:
        p_a2 = np.mean([r["gt"]["productive_switch_ratio"] for r in test_core if r["model"] == fam and r["attacker"] == "A2"])
        p_a2m = np.mean([r["gt"]["productive_switch_ratio"] for r in test_core if r["model"] == fam and r["attacker"] == "A2M"])
        diff = p_a2m - p_a2
        n_pos += int(diff > 0)
        print(f"    {fam:20s}: A2={p_a2:.3f}, A2M={p_a2m:.3f}, diff={diff:+.3f}")
    print(f"  Models where A2M > A2 on PSR / PSR_c: {n_pos} / 8")

    # =================== POINT 2 HIERARCHICAL ANALYSIS: C1, C2, C3 ===================
    print("\n=== POINT 2: HIERARCHICAL SENSITIVITY FOR C1-C3 (8 models x 20 clusters = 160 units) ===")
    # Index core episodes by (model, scenario, seed, defender, attacker)
    idx = {(r["model"], r["scenario"], r["seed"], r["defender"], r["attacker"]): r for r in test_core + test_d2}

    contrasts_spec = [
        ("C1: A2M-A2 (D1, UAR)", "D1", "A2M", "D1", "A2", "useful_action_ratio"),
        ("C1b: A3-A2P (D1, UAR)", "D1", "A3", "D1", "A2P", "useful_action_ratio"),
        ("C2: A2P-A2 (D1, PSR)", "D1", "A2P", "D1", "A2", "productive_switch_ratio"),
        ("C2b: A3-A2M (D1, PSR)", "D1", "A3", "D1", "A2M", "productive_switch_ratio"),
        ("C3: A3 D2-D0 (SSR)", "D2", "A3", "D0", "A3", "ssr"),
        ("C3 comp: A3 D2-D0 (FP)", "D2", "A3", "D0", "A3", "failure_persistence_mean"),
    ]
    hier_out = {"contrasts": {}, "aucs": {}}
    for label, d_a, a_a, d_b, a_b, feat in contrasts_spec:
        vals, mods, clus = [], [], []
        for fam in T9.TEST_FAMILIES:
            for sc in ("S1", "S2"):
                for s in (1, 2, 12, 23, 45, 50, 51, 64, 66, 68):
                    ra = idx.get((fam, sc, s, d_a, a_a))
                    rb = idx.get((fam, sc, s, d_b, a_b))
                    if ra and rb:
                        vals.append(float(ra["gt"][feat]) - float(rb["gt"][feat]))
                        mods.append(fam)
                        clus.append((sc, s))
        res = two_way_mean_ci(np.asarray(vals), mods, clus)
        hier_out["contrasts"][label] = res
        print(
            f"  {label:26s}: est={res['est']:+.3f} | naive={res['naive_ci']} | "
            f"2-way boot={res['twoway_ci']} | LMM CI={res['lmm_ci']} (df={res['lmm_df']}, p={res['lmm_p']:.4f})"
        )

    # Mem x Plan interaction on PSR under D1: (A3 - A2M) - (A2P - A2)
    vals, mods, clus = [], [], []
    for fam in T9.TEST_FAMILIES:
        for sc in ("S1", "S2"):
            for s in (1, 2, 12, 23, 45, 50, 51, 64, 66, 68):
                r3 = idx[(fam, sc, s, "D1", "A3")]["gt"]["productive_switch_ratio"]
                rm = idx[(fam, sc, s, "D1", "A2M")]["gt"]["productive_switch_ratio"]
                rp = idx[(fam, sc, s, "D1", "A2P")]["gt"]["productive_switch_ratio"]
                r0 = idx[(fam, sc, s, "D1", "A2")]["gt"]["productive_switch_ratio"]
                vals.append((r3 - rm) - (rp - r0))
                mods.append(fam)
                clus.append((sc, s))
    res_int = two_way_mean_ci(np.asarray(vals), mods, clus)
    hier_out["contrasts"]["MemxPlan (D1, PSR)"] = res_int
    print(
        f"  {'MemxPlan (D1, PSR)':26s}: est={res_int['est']:+.3f} | naive={res_int['naive_ci']} | "
        f"2-way boot={res_int['twoway_ci']} | LMM CI={res_int['lmm_ci']} (df={res_int['lmm_df']}, p={res_int['lmm_p']:.4f})"
    )

    # =================== POINT 2 HIERARCHICAL ANALYSIS: C4 & OBS+ AUCs ===================
    print("\n=== POINT 2: TWO-WAY CROSSED CLUSTER BOOTSTRAP FOR ROC-AUCs (model x (scenario, seed)) ===")
    for split_name, tr, te in [
        ("Symbolic test 8m (n=1280)", dev, test_core),
        ("Symbolic S3 8m (n=320)", dev, test_s3),
    ]:
        mods = [r["model"] for r in te]
        clus = [(r["scenario"], r["seed"]) for r in te]
        for det_name, key, feats in [
            ("NO_UAR", "gt", T9.NO_UAR),
            ("OBS_NOVELTY", "obs_nov", T9.CORE),
            ("repeat_ok", "obs_nov", ["repeat_ok"]),
            ("OBS+", "obs_nov", T9.CORE_PLUS),
        ]:
            y, sc, _, _ = T9.fit_score(tr, te, key, feats)
            res = two_way_auc_ci(y, sc, mods, clus)
            hier_out["aucs"][f"{split_name} | {det_name}"] = res
            print(
                f"  {split_name:26s} | {det_name:11s}: AUC={res['auc']:.3f} | "
                f"seed CI={res['seed_ci']} | model CI={res['model_ci']} | 2-way CI={res['twoway_ci']}"
            )

    # Docker val split (n=480 core + n=240 A2M_NO_FAIL vs A2)
    print("\n  Loading Docker val split (6 families x 10 clusters)...")
    dev_d = DR.load_symbolic_dev()
    full_m = DR.fit_detectors(dev_d)
    d_recs = []
    for disp, fld, alias in DR.DOCKER_FAMILIES:
        d_recs.extend(DR.load_docker_family(disp, RUNS / fld, DR.fit_detectors(dev_d, alias), full_m))
    d_core = [r for r in d_recs if r["attacker"] in ("A2", "A2M", "A2P", "A3")]
    d_nf = [r for r in d_recs if r["attacker"] in ("A2M_NO_FAIL", "A2")]

    for label, sub, pos in [
        ("Docker val 6f core (n=480)", d_core, {"A2M", "A3"}),
        ("Docker A2M_NO_FAIL vs A2 (240)", d_nf, {"A2M_NO_FAIL"}),
    ]:
        y = np.asarray([1 if r["attacker"] in pos else 0 for r in sub], int)
        mods = [r["model"] for r in sub]
        clus = [(r["scenario"], r["seed"]) for r in sub]
        for dk in ("OBS_NOVELTY", "repeat_ok", "OBS+"):
            sc = np.asarray([r["sc_lofo_full"][dk] for r in sub], float)
            res = two_way_auc_ci(y, sc, mods, clus)
            hier_out["aucs"][f"{label} | {dk}"] = res
            print(
                f"  {label:30s} | {dk:11s}: AUC={res['auc']:.3f} | "
                f"seed CI={res['seed_ci']} | model CI={res['model_ci']} | 2-way CI={res['twoway_ci']}"
            )

    out_p = RUNS / "hierarchical_sensitivity.json"
    out_p.write_text(json.dumps(hier_out, indent=2), encoding="utf-8")
    print(f"\nSaved hierarchical sensitivity report to {out_p}")


if __name__ == "__main__":
    main()
