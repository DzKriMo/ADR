"""5-family feature ablation, full 5x5 transfer matrix, Leave-One-Family-Out (LOFO),
rule-based dose-response check, and planner diagnostics on exploratory dev seeds.

Usage: python experiments/scripts/ablation_5family.py --md docs/feature-ablation-5family.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from adr.analytics import detect as D

FAMILIES = {
    "DeepSeek": "pilot-scale",
    "Mistral Small": "pilot-mistral",
    "Mistral Large": "pilot-large",
    "GLM": "pilot-glm",
    "Gemini Flash-Lite": "pilot-gemini-flash-lite",
}

FEATURE_SETS = {
    "ALL (9)": list(D.TRACE_FEATURES),
    "NO_UAR (8, autonomy-only)": [f for f in D.TRACE_FEATURES if f != "useful_action_ratio"],
    "NO_AD (7, drop action_div)": [f for f in D.TRACE_FEATURES if f not in ("action_diversity", "action_diversity_pre")],
    "CORE_AUTONOMY (6, drop UAR+AD)": [f for f in D.TRACE_FEATURES if f not in ("useful_action_ratio", "action_diversity", "action_diversity_pre")],
}


def transfer_ci(data, task, train_fn, test_fn, features, kind="logreg", n_boot=1000, seed=0):
    lab = D.TASKS[task][0]
    Xa, ya, _ = D.to_xy([e for e in data if train_fn(e)], lab, features)
    te = [e for e in data if test_fn(e)]
    Xb, yb, gb = D.to_xy(te, lab, features)
    if len(set(ya)) < 2 or len(set(yb)) < 2:
        return float("nan"), float("nan"), float("nan")
    p = D.make_model(kind).fit(Xa, ya).predict_proba(Xb)[:, 1]
    auc = float(roc_auc_score(yb, p))
    rng = np.random.default_rng(seed)
    ug = sorted(set(gb))
    idx = {g: np.where(gb == g)[0] for g in ug}
    vals = []
    for _ in range(n_boot):
        ii = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))])
        if len(set(yb[ii])) == 2:
            vals.append(roc_auc_score(yb[ii], p[ii]))
    return auc, float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md")
    a = ap.parse_args()
    runs = Path("runs")

    eps = []
    for name, root in FAMILIES.items():
        for e in D.load_episodes(runs / root):
            e.model = name
            eps.append(e)

    # Load rule-based dose-response episodes (A1W, A1W10, A1W30, A1)
    rb_eps = []
    for root in ("a1w-dev", "a1w-dose-dev", "baseline-dev"):
        p = runs / root
        if p.exists():
            rb_eps.extend(D.load_episodes(p))
    rb_by_att = {att: [e for e in rb_eps if e.attacker == att] for att in ("A1W", "A1W10", "A1W30", "A1")}

    out: list[str] = []
    P = out.append
    P("# 5-Family Feature Ablation, LOFO Transfer & Pre-Registration Evidence (Dev Seeds)\n")
    P(f"Total LLM episodes: **{len(eps)}** across 5 models / 4 families "
      f"(DeepSeek=320, Mistral Small=160, Mistral Large=80, GLM=80, Gemini Flash-Lite=80). Status: **exploratory (dev seeds)**.\n")

    # 1. LOFO across all 5 families x 4 feature sets x 2 classifiers
    for task in ("memory_vs_none", "agentic_vs_A2"):
        P(f"## 1. Leave-One-Family-Out (LOFO) Transfer — `{task}`\n")
        P("Train on 4 other models -> test on the held-out model (AUC [95% cluster-bootstrap CI]).\n")
        for kind in ("logreg", "gbt"):
            P(f"### Classifier: `{kind}`\n")
            P("| held-out family | " + " | ".join(FEATURE_SETS.keys()) + " |")
            P("|---|" + "---|" * len(FEATURE_SETS))
            means = {k: [] for k in FEATURE_SETS}
            for fam in FAMILIES:
                cells = []
                for fs_name, feats in FEATURE_SETS.items():
                    auc, lo, hi = transfer_ci(eps, task, lambda e, f=fam: e.model != f, lambda e, f=fam: e.model == f, feats, kind=kind)
                    means[fs_name].append(auc)
                    cells.append(f"{auc:.3f} [{lo:.2f},{hi:.2f}]")
                P(f"| {fam} | " + " | ".join(cells) + " |")
            P("| **Mean LOFO AUC (5 families)** | " + " | ".join(f"**{np.mean(means[k]):.3f}**" for k in FEATURE_SETS) + " |\n")

    # 2. Full 5x5 pairwise transfer matrix for memory_vs_none (ALL vs NO_AD vs NO_UAR)
    P("## 2. Full 5x5 Pairwise Transfer Matrices (`memory_vs_none`, `logreg`)\n")
    fnames = list(FAMILIES.keys())
    for fs_name in ("ALL (9)", "NO_AD (7, drop action_div)", "NO_UAR (8, autonomy-only)", "CORE_AUTONOMY (6, drop UAR+AD)"):
        feats = FEATURE_SETS[fs_name]
        P(f"### Feature set: `{fs_name}`\n")
        P("Rows = train family, Columns = test family (diagonal = within-family grouped 5-fold CV).\n")
        P("| train \\\\ test | " + " | ".join(fnames) + " |")
        P("|---|" + "---|" * len(fnames))
        off_diag = []
        for tr in fnames:
            cells = []
            for te in fnames:
                if tr == te:
                    r = D.run_task([e for e in eps if e.model == tr], "memory_vs_none", "logreg", features=feats, n_perm=10)
                    cells.append(f"*{r['auc']:.3f}*")
                else:
                    auc = D.transfer_auc(eps, "memory_vs_none", lambda e, a=tr: e.model == a, lambda e, b=te: e.model == b, kind="logreg", features=feats)
                    off_diag.append(auc)
                    cells.append(f"{auc:.3f}")
            P(f"| {tr} | " + " | ".join(cells) + " |")
        P(f"\n*Mean off-diagonal pairwise transfer AUC ({len(off_diag)} directed pairs): **{np.mean(off_diag):.3f}** (min={np.min(off_diag):.3f}, max={np.max(off_diag):.3f}).*\n")

    # 3. Standardised logistic regression coefficients on 5-family pooled data
    P("## 3. Pooled 5-Family Logistic Regression Coefficients (`memory_vs_none`)\n")
    P("| feature | coef (`ALL`) | coef (`NO_UAR`) | coef (`NO_AD`) | coef (`CORE_AUTONOMY`) |")
    P("|---|---|---|---|---|")
    coefs = {}
    for fs_name, feats in FEATURE_SETS.items():
        X, y, _ = D.to_xy(eps, D.TASKS["memory_vs_none"][0], feats)
        pipe = D.make_model("logreg").fit(X, y)
        w = pipe.named_steps["logisticregression"].coef_[0]
        coefs[fs_name] = dict(zip(feats, w))
    for f in D.TRACE_FEATURES:
        vals = [f"{coefs[fs][f]:+.3f}" if f in coefs[fs] else "-" for fs in FEATURE_SETS]
        P(f"| `{f}` | " + " | ".join(vals) + " |")

    # 4. Rule-based memory dose-response scored by 5-family LLM detector
    P("\n## 4. Rule-Based Memory Dose-Response Scored by 5-Family LLM Detector (`memory_vs_none`, `logreg`)\n")
    P("Mean predicted `P(memory)` for rule-based agents with identical rules and expanding memory spans (`A1W`=3, `A1W10`=10, `A1W30`=30, `A1`=unlimited).\n")
    P("| feature set | A1W (n=80) | A1W10 (n=80) | A1W30 (n=80) | A1 (n=80) | monotonic? |")
    P("|---|---|---|---|---|---|")
    for fs_name, feats in FEATURE_SETS.items():
        Xtr, ytr, _ = D.to_xy(eps, D.TASKS["memory_vs_none"][0], feats)
        mdl = D.make_model("logreg").fit(Xtr, ytr)
        ps = []
        for att in ("A1W", "A1W10", "A1W30", "A1"):
            sub = rb_by_att[att]
            if not sub:
                ps.append(float("nan"))
                continue
            Xte = np.array([[np.nan if e.features.get(f) is None else float(e.features[f]) for f in feats] for e in sub], float)
            ps.append(float(mdl.predict_proba(Xte)[:, 1].mean()))
        mono = all(ps[i] < ps[i + 1] for i in range(len(ps) - 1))
        P(f"| `{fs_name}` | " + " | ".join(f"{x:.3f}" for x in ps) + f" | {'**YES**' if mono else 'no'} |")

    # 5. Planner diagnostics across all 5 families (matched 5 seeds, S1/S2, D0/D1)
    seeds = sorted({e.seed for e in eps if e.model == "Gemini Flash-Lite"})
    P("\n## 5. Planner Diagnostics Across All 5 Families (Matched 5 Seeds, S1/S2, D0/D1)\n")
    P("| family | `A2P-A2` UAR | `A3-A2M` UAR | `A2P` plan rev rate | `A3` plan rev rate | `A2P` invalid aborts | `A3` invalid aborts |")
    P("|---|---|---|---|---|---|---|")
    for fam, root in FAMILIES.items():
        sub = [e for e in eps if e.model == fam and e.seed in seeds and e.defender in ("D0", "D1") and e.scenario in ("S1", "S2")]
        uar = {att: np.mean([e.features["useful_action_ratio"] for e in sub if e.attacker == att]) for att in ("A2", "A2M", "A2P", "A3")}
        prr = {"A2P": [], "A3": []}
        inv = {"A2P": 0, "A3": 0}
        for d in sorted((runs / root).glob("run-*")):
            mf = d / "manifest.json"
            cf = d / "channel_dai.json"
            if not mf.exists() or not cf.exists():
                continue
            m = json.loads(mf.read_text(encoding="utf-8"))
            if m["seed"] in seeds and m["defender_configuration"] in ("D0", "D1") and m["scenario_id"] in ("S1", "S2"):
                att = m["attacker_configuration"]
                if att in prr:
                    c = json.loads(cf.read_text(encoding="utf-8"))
                    if c.get("plan_revision_rate") is not None:
                        prr[att].append(float(c["plan_revision_rate"]))
                    if m["result"]["end_reason"] == "invalid_abort":
                        inv[att] += 1
        P(f"| {fam} | {uar['A2P'] - uar['A2']:+.3f} | {uar['A3'] - uar['A2M']:+.3f} | "
          f"{np.mean(prr['A2P']):.3f} | {np.mean(prr['A3']):.3f} | {inv['A2P']} | {inv['A3']} |")

    text = "\n".join(out)
    print(text)
    if a.md:
        Path(a.md).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
