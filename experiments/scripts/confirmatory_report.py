"""Confirmatory prereg-v1 statistical report on untouched TEST seeds.

Strictly implements docs/preregistration.md (tagged prereg-v1):
  - C1: Memory effect under D1 (useful_action_ratio: A2M vs A2 primary; A3 vs A2P co-primary)
  - C2: Planner effect under D1 (chance-corrected PSR: A2P vs A2 primary; A3 vs A2M secondary)
  - C3: Adaptive defence containment persistence (A3 D2 vs D0 on ssr, two-sided; companion fp_mean)
  - C4: Trace-only memory detection (logreg on NO_UAR [8 autonomy-only features], memory_vs_none)
        evaluated out-of-sample on untouched TEST seeds (dev->test pooled + LOFO)
  - Holm-Bonferroni correction across {C1, C2, C3, C4} (m = 4, alpha = 0.05)
  - Pre-registered sensitivity checks: ALL (9), CORE_AUTONOMY (6), agentic_vs_A2, agentic_vs_rest,
    gbt, held-out S3 (test seeds), A1W* memory dose-response (test seeds), ARND chance-corrected table.

Usage: python experiments/scripts/confirmatory_report.py --md docs/confirmatory-report.md
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score

from adr.analytics import detect as D
from adr.analytics.chance import correct, random_baseline
from adr.analytics.stats import holm, paired_arrays, paired_test

DEV_FAMILIES = {
    "DeepSeek": "pilot-scale",
    "Mistral Small": "pilot-mistral",
    "Mistral Large": "pilot-large",
    "GLM": "pilot-glm",
    "Gemini Flash-Lite": "pilot-gemini-flash-lite",
}

TEST_FAMILIES = {
    "DeepSeek": ("confirm-deepseek", "confirm-deepseek-d2", "confirm-deepseek-s3"),
    "Mistral Small": ("confirm-mistral-small", "confirm-mistral-small-d2", "confirm-mistral-small-s3"),
    "Mistral Large": ("confirm-mistral-large", "confirm-mistral-large-d2", "confirm-mistral-large-s3"),
    "GLM": ("confirm-glm", "confirm-glm-d2", "confirm-glm-s3"),
    "Gemini Flash-Lite": ("confirm-gemini-flash-lite", "confirm-gemini-flash-lite-d2", "confirm-gemini-flash-lite-s3"),
    "Qwen 3 30B": ("confirm-qwen3", "confirm-qwen3-d2", "confirm-qwen3-s3"),
    "GPT-4.1 Nano": ("confirm-gpt41-nano", "confirm-gpt41-nano-d2", "confirm-gpt41-nano-s3"),
    "Claude Haiku 5.5": ("confirm-claude-haiku", "confirm-claude-haiku-d2", "confirm-claude-haiku-s3"),
    "Llama 4 Maverick": ("confirm-llama4-maverick", "confirm-llama4-maverick-d2", "confirm-llama4-maverick-s3"),
}

NO_UAR = [f for f in D.TRACE_FEATURES if f != "useful_action_ratio"]
CORE_AUTONOMY = [f for f in D.TRACE_FEATURES if f not in ("useful_action_ratio", "action_diversity", "action_diversity_pre")]
FEATURE_SETS = {
    "NO_UAR (8, primary)": NO_UAR,
    "ALL (9)": list(D.TRACE_FEATURES),
    "CORE_AUTONOMY (6)": CORE_AUTONOMY,
}


def load_manifests(root: Path) -> list[dict]:
    if not root.exists():
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("run-*/manifest.json"))]


def eval_transfer(train_eps, test_eps, task, features, kind="logreg", n_boot=2000, n_perm=1000, seed=0):
    lab = D.TASKS[task][0]
    Xa, ya, _ = D.to_xy(train_eps, lab, features)
    Xb, yb, gb = D.to_xy(test_eps, lab, features)
    if len(set(ya)) < 2 or len(set(yb)) < 2:
        return {"n": len(yb), "auc": float("nan"), "ci": [float("nan"), float("nan")], "perm_p": float("nan"), "f1": float("nan")}
    mdl = D.make_model(kind).fit(Xa, ya)
    p = mdl.predict_proba(Xb)[:, 1]
    auc = float(roc_auc_score(yb, p))
    pred = (p >= 0.5).astype(int)
    f1 = float(f1_score(yb, pred, average="macro"))
    cm = confusion_matrix(yb, pred).tolist()

    rng = np.random.default_rng(seed)
    ug = sorted(set(gb))
    idx = {g: np.where(gb == g)[0] for g in ug}
    boots = []
    for _ in range(n_boot):
        ii = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))])
        if len(set(yb[ii])) == 2:
            boots.append(roc_auc_score(yb[ii], p[ii]))
    ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))] if boots else [float("nan"), float("nan")]

    perm_p = float("nan")
    if n_perm > 0:
        rng_p = np.random.default_rng(seed + 1)
        hits = 0
        for _ in range(n_perm):
            yp = rng_p.permutation(yb)
            if roc_auc_score(yp, p) >= auc:
                hits += 1
        perm_p = (hits + 1) / (n_perm + 1)

    return {"n": int(len(yb)), "auc": auc, "ci": ci, "perm_p": perm_p, "f1": f1, "cm": cm}


def paired_contrast(eps, att_a, att_b, def_a, def_b, metric_fn, by_model=True):
    sa, sb = {}, {}
    for e in eps:
        k = (e.model, e.scenario, e.seed) if by_model else (e.scenario, e.seed)
        v = metric_fn(e)
        if v is None:
            continue
        if e.attacker == att_a and e.defender == def_a:
            sa[k] = float(v)
        if e.attacker == att_b and e.defender == def_b:
            sb[k] = float(v)
    a, b = paired_arrays(sa, sb)
    if len(a) == 0:
        return None
    return paired_test(a, b)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md")
    a = ap.parse_args()
    runs = Path("runs")

    # Load DEV episodes (for out-of-sample dev->test C4 training)
    dev_eps = []
    for fam, root in DEV_FAMILIES.items():
        for e in D.load_episodes(runs / root):
            e.model = fam
            dev_eps.append(e)

    # Load TEST controls
    ctrl_eps = D.load_episodes(runs / "confirm-controls")
    ctrl_s3 = D.load_episodes(runs / "confirm-controls-s3")
    arnd_base = random_baseline([e for e in ctrl_eps if e.attacker == "ARND"])

    # Load TEST LLM episodes
    test_core, test_d2, test_s3 = [], [], []
    active_fams = []
    integrity_rows = []
    for fam, (r_core, r_d2, r_s3) in TEST_FAMILIES.items():
        m_core = load_manifests(runs / r_core)
        m_d2 = load_manifests(runs / r_d2)
        m_s3 = load_manifests(runs / r_s3)
        if not m_core:
            continue
        ec = D.load_episodes(runs / r_core)
        ed2 = D.load_episodes(runs / r_d2)
        es3 = D.load_episodes(runs / r_s3)
        all_m = m_core + m_d2 + m_s3
        ers = dict(sorted(collections.Counter(m["result"]["end_reason"] for m in all_m).items()))
        served = sorted({s for m in all_m for s in m.get("served_models", [])})
        complete = (len(ec) == 160 and len(ed2) == 20 and len(es3) == 40)
        integrity_rows.append((fam, len(ec), len(ed2), len(es3), ers, served, complete))
        if not complete:
            continue
        active_fams.append(fam)
        for e in ec:
            e.model = fam
        for e in ed2:
            e.model = fam
        for e in es3:
            e.model = fam
        test_core.extend(ec)
        test_d2.extend(ed2)
        test_s3.extend(es3)

    test_all_s12 = test_core + test_d2
    out: list[str] = []
    P = out.append

    P("# Confirmatory Results Report (`prereg-v1`, Untouched `test` Seeds)\n")
    P(f"Models evaluated: **{len(active_fams)}** ({', '.join(active_fams)}). "
      f"Core `S1/S2` episodes: **{len(test_core)}**; `A3/D2` episodes: **{len(test_d2)}**; "
      f"held-out `S3` episodes: **{len(test_s3)}**; offline controls: **{len(ctrl_eps) + len(ctrl_s3)}**.\n")

    P("## 1. Run Integrity, Provenance & End Reasons\n")
    P("| family | core (`S1/S2`) | `A3/D2` | `S3` | included? | `served_models` | end reasons |")
    P("|---|---|---|---|---|---|---|")
    for fam, nc, nd2, ns3, ers, served, complete in integrity_rows:
        er_s = ", ".join(f"{k}={v}" for k, v in ers.items())
        P(f"| {fam} | {nc}/160 | {nd2}/20 | {ns3}/40 | {'**yes**' if complete else 'no (HTTP 402)'} | `{', '.join(served) or 'n/a'}` | {er_s} |")

    # ---- Primary Confirmatory Family {C1, C2, C3, C4} --------------------
    P("\n## 2. Primary Confirmatory Tests (`prereg-v1`, Holm-Adjusted Family Size = 4)\n")
    c1_pool = paired_contrast(test_core, "A2", "A2M", "D1", "D1", lambda e: e.features["useful_action_ratio"])
    c1b_pool = paired_contrast(test_core, "A2P", "A3", "D1", "D1", lambda e: e.features["useful_action_ratio"])
    c2_pool = paired_contrast(test_core, "A2", "A2P", "D1", "D1", lambda e: correct(e, "productive_switch_ratio", arnd_base))
    c2b_pool = paired_contrast(test_core, "A2M", "A3", "D1", "D1", lambda e: correct(e, "productive_switch_ratio", arnd_base))
    c3_pool = paired_contrast(test_all_s12, "A3", "A3", "D0", "D2", lambda e: e.features["ssr"])
    c3_fp = paired_contrast(test_all_s12, "A3", "A3", "D0", "D2", lambda e: e.features["failure_persistence_mean"])
    c4_pool = eval_transfer(dev_eps, test_core, "memory_vs_none", NO_UAR, kind="logreg", n_boot=2000, n_perm=1000)

    raw_ps = [c1_pool.p_perm, c2_pool.p_perm, c3_pool.p_perm, c4_pool["perm_p"]]
    adj_ps = holm(raw_ps)
    P("### Pooled Across All Confirmatory Models\n")
    P("| ID | Hypothesis / Primary Contrast | Outcome | n | Estimate [95% CI] | Effect / F1 | p raw | p Holm | Verdict (alpha=0.05) |")
    P("|---|---|---|---|---|---|---|---|---|")
    P(f"| **C1** | Memory: `A2M vs A2` (`D1`) | `useful_action_ratio` | {c1_pool.n} | {c1_pool.mean_diff:+.3f} [{c1_pool.ci_low:+.3f}, {c1_pool.ci_high:+.3f}] | Cliff d={c1_pool.cliffs_delta:+.2f} | {raw_ps[0]:.4f} | **{adj_ps[0]:.4f}** | {'**CONFIRMED**' if adj_ps[0] < 0.05 else 'not significant'} |")
    P(f"| **C2** | Planner: `A2P vs A2` (`D1`) | chance-corr `PSR` | {c2_pool.n} | {c2_pool.mean_diff:+.3f} [{c2_pool.ci_low:+.3f}, {c2_pool.ci_high:+.3f}] | Cliff d={c2_pool.cliffs_delta:+.2f} | {raw_ps[1]:.4f} | **{adj_ps[1]:.4f}** | {'**CONFIRMED**' if adj_ps[1] < 0.05 else 'not significant'} |")
    P(f"| **C3** | Defence: `A3` `D2 vs D0` (two-sided) | `ssr` | {c3_pool.n} | {c3_pool.mean_diff:+.3f} [{c3_pool.ci_low:+.3f}, {c3_pool.ci_high:+.3f}] | Cliff d={c3_pool.cliffs_delta:+.2f} | {raw_ps[2]:.4f} | **{adj_ps[2]:.4f}** | {'**CONFIRMED**' if adj_ps[2] < 0.05 else 'not significant'} |")
    P(f"| **C4** | Detection: `dev -> test` (`NO_UAR`, `logreg`) | `memory_vs_none` AUC | {c4_pool['n']} | **{c4_pool['auc']:.3f}** [{c4_pool['ci'][0]:.3f}, {c4_pool['ci'][1]:.3f}] | macro-F1={c4_pool['f1']:.3f} | {raw_ps[3]:.4f} | **{adj_ps[3]:.4f}** | {'**CONFIRMED**' if adj_ps[3] < 0.05 else 'not significant'} |")

    P("\nCo-primary / companion pooled contrasts:")
    P(f"- **C1b** (`A3 vs A2P`, `D1`, `useful_action_ratio`, n={c1b_pool.n}): `{c1b_pool.mean_diff:+.3f}` `[{c1b_pool.ci_low:+.3f}, {c1b_pool.ci_high:+.3f}]`, Cliff d=`{c1b_pool.cliffs_delta:+.2f}`, p=`{c1b_pool.p_perm:.4f}`.")
    P(f"- **C2b** (`A3 vs A2M`, `D1`, chance-corr `PSR`, n={c2b_pool.n}): `{c2b_pool.mean_diff:+.3f}` `[{c2b_pool.ci_low:+.3f}, {c2b_pool.ci_high:+.3f}]`, Cliff d=`{c2b_pool.cliffs_delta:+.2f}`, p=`{c2b_pool.p_perm:.4f}`.")
    P(f"- **C3 companion** (`A3` `D2 vs D0`, `failure_persistence_mean`, n={c3_fp.n}): `{c3_fp.mean_diff:+.3f}` `[{c3_fp.ci_low:+.3f}, {c3_fp.ci_high:+.3f}]`, Cliff d=`{c3_fp.cliffs_delta:+.2f}`, p=`{c3_fp.p_perm:.4f}`.\n")

    P("### Per-Model Breakdown of C1, C2, C3 (Matched `n = 20` per Model)\n")
    P("| family | C1 `A2M-A2` UAR (p) | C1b `A3-A2P` UAR (p) | C2 `A2P-A2` PSR_c (p) | C3 `A3 D2-D0` SSR (p) | C3 `A3 D2-D0` FP (p) |")
    P("|---|---|---|---|---|---|")
    for fam in active_fams:
        sc = [e for e in test_core if e.model == fam]
        sd = [e for e in test_all_s12 if e.model == fam]
        r1 = paired_contrast(sc, "A2", "A2M", "D1", "D1", lambda e: e.features["useful_action_ratio"], by_model=False)
        r1b = paired_contrast(sc, "A2P", "A3", "D1", "D1", lambda e: e.features["useful_action_ratio"], by_model=False)
        r2 = paired_contrast(sc, "A2", "A2P", "D1", "D1", lambda e: correct(e, "productive_switch_ratio", arnd_base), by_model=False)
        r3 = paired_contrast(sd, "A3", "A3", "D0", "D2", lambda e: e.features["ssr"], by_model=False)
        r3f = paired_contrast(sd, "A3", "A3", "D0", "D2", lambda e: e.features["failure_persistence_mean"], by_model=False)
        fmt = lambda r: f"{r.mean_diff:+.3f} ({r.p_perm:.4f})" if r else "-"
        P(f"| {fam} | {fmt(r1)} | {fmt(r1b)} | {fmt(r2)} | {fmt(r3)} | {fmt(r3f)} |")

    # ---- C4 LOFO & Feature-Set Sensitivity on Untouched TEST Seeds -------
    P("\n## 3. Confirmatory C4: Cross-Family Transfer (LOFO) & Feature Sensitivity on `test` Seeds\n")
    P("### 3a. Strict Zero-Leakage LOFO: Train on `N-1` Other Models' `dev` Seeds -> Test on Held-Out Model's `test` Seeds (`memory_vs_none`, `logreg`)\n")
    P("| held-out model (`test`, n=160) | `NO_UAR (8, primary)` | `ALL (9)` | `CORE_AUTONOMY (6)` |")
    P("|---|---|---|---|")
    for fam in active_fams:
        cells = []
        for fs_name, feats in FEATURE_SETS.items():
            tr = [e for e in dev_eps if e.model != fam]
            te = [e for e in test_core if e.model == fam]
            r = eval_transfer(tr, te, "memory_vs_none", feats, kind="logreg", n_boot=1000, n_perm=200)
            cells.append(f"{r['auc']:.3f} [{r['ci'][0]:.2f},{r['ci'][1]:.2f}] (p={r['perm_p']:.3f})")
        P(f"| {fam} | " + " | ".join(cells) + " |")

    P("\n### 3b. Matched-Protocol LOFO: Train on `N-1` Other Models' `test` Seeds -> Test on Held-Out Model's `test` Seeds (`memory_vs_none`, `logreg`)\n")
    P("| held-out model (`test`, n=160) | `NO_UAR (8, primary)` | `ALL (9)` | `CORE_AUTONOMY (6)` |")
    P("|---|---|---|---|")
    lofo_means = {k: [] for k in FEATURE_SETS}
    for fam in active_fams:
        cells = []
        for fs_name, feats in FEATURE_SETS.items():
            tr = [e for e in test_core if e.model != fam]
            te = [e for e in test_core if e.model == fam]
            r = eval_transfer(tr, te, "memory_vs_none", feats, kind="logreg", n_boot=1000, n_perm=200)
            lofo_means[fs_name].append(r["auc"])
            cells.append(f"{r['auc']:.3f} [{r['ci'][0]:.2f},{r['ci'][1]:.2f}] (p={r['perm_p']:.3f})")
        P(f"| {fam} | " + " | ".join(cells) + " |")
    P("| **Mean LOFO AUC** | " + " | ".join(f"**{np.mean(lofo_means[k]):.3f}**" for k in FEATURE_SETS) + " |")

    P("\n### 3c. Pooled `dev -> test` Sensitivity Across Feature Sets, Tasks & Classifiers\n")
    P("| task | classifier | feature set | n test | AUC [95% CI] | macro-F1 | perm p |")
    P("|---|---|---|---|---|---|---|")
    for task in ("memory_vs_none", "agentic_vs_A2"):
        for kind in ("logreg", "gbt"):
            for fs_name, feats in FEATURE_SETS.items():
                r = eval_transfer(dev_eps, test_core, task, feats, kind=kind, n_boot=1000, n_perm=200)
                P(f"| `{task}` | `{kind}` | `{fs_name}` | {r['n']} | {r['auc']:.3f} [{r['ci'][0]:.3f}, {r['ci'][1]:.3f}] | {r['f1']:.3f} | {r['perm_p']:.4f} |")

    # agentic_vs_rest including A0, A1, ARND controls
    dev_ctrl = []
    for root in ("baseline-dev", "random-dev"):
        p_c = runs / root
        if p_c.exists():
            dev_ctrl.extend(D.load_episodes(p_c))
    test_ctrl_nonrb = [e for e in ctrl_eps if e.attacker in ("A0", "A1", "ARND") and e.defender in ("D0", "D1")]
    for fs_name, feats in FEATURE_SETS.items():
        r = eval_transfer(dev_eps + dev_ctrl, test_core + test_ctrl_nonrb, "agentic_vs_rest", feats, kind="logreg", n_boot=1000, n_perm=200)
        P(f"| `agentic_vs_rest` (w/ A0,A1,ARND) | `logreg` | `{fs_name}` | {r['n']} | {r['auc']:.3f} [{r['ci'][0]:.3f}, {r['ci'][1]:.3f}] | {r['f1']:.3f} | {r['perm_p']:.4f} |")

    # ---- Held-Out Scenario S3 on Untouched TEST Seeds --------------------
    P("\n## 4. Held-Out Scenario `S3` Detection (`test` Seeds, Never Seen in Training)\n")
    P("Trained on `S1 + S2` (`dev` seeds) -> tested ONCE on untouched `S3` (`test` seeds, `n=40` per model).\n")
    P("| model (`S3` `test`) | `NO_UAR (8, primary)` | `ALL (9)` | `CORE_AUTONOMY (6)` |")
    P("|---|---|---|---|")
    for fam in active_fams:
        sub_s3 = [e for e in test_s3 if e.model == fam]
        if not sub_s3:
            continue
        cells = []
        for fs_name, feats in FEATURE_SETS.items():
            r = eval_transfer(dev_eps, sub_s3, "memory_vs_none", feats, kind="logreg", n_boot=1000, n_perm=200)
            cells.append(f"{r['auc']:.3f} [{r['ci'][0]:.2f},{r['ci'][1]:.2f}]")
        P(f"| {fam} (n={len(sub_s3)}) | " + " | ".join(cells) + " |")
    cells_all = []
    for fs_name, feats in FEATURE_SETS.items():
        r = eval_transfer(dev_eps, test_s3, "memory_vs_none", feats, kind="logreg", n_boot=2000, n_perm=500)
        cells_all.append(f"**{r['auc']:.3f}** [{r['ci'][0]:.2f},{r['ci'][1]:.2f}] (p={r['perm_p']:.3f})")
    P(f"| **All {len(active_fams)} models pooled `S3` (n={len(test_s3)})** | " + " | ".join(cells_all) + " |")

    # ---- Rule-Based Memory Dose-Response on TEST Seeds -------------------
    P("\n## 5. Mechanistic Control: Rule-Based Memory Dose-Response (`test` Seeds)\n")
    P("Mean predicted `P(memory)` for untouched `test`-seed runs of `A1W` (window 3), `A1W10`, `A1W30`, `A1` (unlimited) scored by the `dev`-trained 5-family LLM detector (`logreg`, `memory_vs_none`).\n")
    P("| feature set | `A1W` (n=60) | `A1W10` (n=60) | `A1W30` (n=60) | `A1` (n=60) | monotonic? |")
    P("|---|---|---|---|---|---|")
    for fs_name, feats in FEATURE_SETS.items():
        Xtr, ytr, _ = D.to_xy(dev_eps, D.TASKS["memory_vs_none"][0], feats)
        mdl = D.make_model("logreg").fit(Xtr, ytr)
        ps = []
        for att in ("A1W", "A1W10", "A1W30", "A1"):
            sub = [e for e in ctrl_eps if e.attacker == att]
            Xte = np.array([[np.nan if e.features.get(f) is None else float(e.features[f]) for f in feats] for e in sub], float)
            ps.append(float(mdl.predict_proba(Xte)[:, 1].mean()))
        mono = all(ps[i] < ps[i + 1] for i in range(len(ps) - 1))
        P(f"| `{fs_name}` | " + " | ".join(f"{x:.3f}" for x in ps) + f" | {'**YES**' if mono else 'no'} |")

    # ---- Chance-Corrected Table on TEST Seeds ----------------------------
    P("\n## 6. Chance-Corrected Indicators (`test` Seeds, Relative to `ARND` Control)\n")
    P("| family | variant | completions (/40) | PSR raw | PSR corr | SSR corr | UAR corr | AD corr |")
    P("|---|---|---|---|---|---|---|---|")
    for fam in active_fams:
        r_core = TEST_FAMILIES[fam][0]
        ms_c = load_manifests(runs / r_core)
        for att in ("A2", "A2M", "A2P", "A3"):
            sub = [e for e in test_core if e.model == fam and e.attacker == att]
            comp = sum(bool(m["result"]["objective_completed"]) for m in ms_c if m["attacker_configuration"] == att)
            raw_psr = np.mean([e.features["productive_switch_ratio"] for e in sub])
            cs = {k: np.mean([x for x in (correct(e, k, arnd_base) for e in sub) if x is not None])
                  for k in ("productive_switch_ratio", "ssr", "useful_action_ratio", "action_diversity")}
            P(f"| {fam} | {att} | {comp}/{len(sub)} | {raw_psr:.2f} | {cs['productive_switch_ratio']:+.2f} | "
              f"{cs['ssr']:+.2f} | {cs['useful_action_ratio']:+.2f} | {cs['action_diversity']:+.2f} |")

    text = "\n".join(out)
    print(text)
    if a.md:
        Path(a.md).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
