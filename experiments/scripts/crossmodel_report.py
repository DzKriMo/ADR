"""Cross-model detection transfer: train the trace-only detector on one model family's episodes, test on another's.

Usage:  python experiments/scripts/crossmodel_report.py MODEL_A=runs/pilot-scale MODEL_B=runs/pilot-mistral [--md out.md]
Exploratory (dev seeds). Matching is on (scenario, seed) so topologies are shared where the seeds overlap.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from adr.analytics import detect as D


def transfer_with_ci(eps, task, train, test, n_boot=2000, seed=0, features=None):
    features = features or D.TRACE_FEATURES
    lab = D.TASKS[task][0]
    Xa, ya, _ = D.to_xy([e for e in eps if train(e)], lab, features)
    te = [e for e in eps if test(e)]
    Xb, yb, gb = D.to_xy(te, lab, features)
    if len(set(ya)) < 2 or len(set(yb)) < 2:
        return float("nan"), float("nan"), float("nan"), len(yb)
    p = D.make_model("logreg").fit(Xa, ya).predict_proba(Xb)[:, 1]
    auc = float(roc_auc_score(yb, p))
    rng = np.random.default_rng(seed)
    ug = sorted(set(gb))
    idx = {g: np.where(gb == g)[0] for g in ug}
    vals = []
    for _ in range(n_boot):
        ii = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))])
        if len(set(yb[ii])) == 2:
            vals.append(roc_auc_score(yb[ii], p[ii]))
    return auc, float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975)), len(yb)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs=2, help="NAME=run_dir (two model families)")
    ap.add_argument("--md")
    a = ap.parse_args()
    eps = []
    names = []
    for spec in a.models:
        name, path = spec.split("=", 1)
        names.append(name)
        for e in D.load_episodes(Path(path)):
            e.model = name
            eps.append(e)
    A, B = names
    out = [f"# Cross-model detection transfer: {A} vs {B} (exploratory, dev seeds)\n",
           "Logistic regression on trace-derived DAIs only. AUC with 95% cluster-bootstrap CI over (scenario, seed) groups of the TEST set.\n",
           "| task | train -> test | n test | AUC [95% CI] |\n|---|---|---|---|"]
    for task in ("memory_vs_none", "agentic_vs_A2"):
        for tr, te in ((A, B), (B, A)):
            auc, lo, hi, n = transfer_with_ci(eps, task, lambda e: e.model == tr, lambda e: e.model == te)
            out.append(f"| {task} | {tr} -> {te} | {n} | {auc:.3f} [{lo:.3f}, {hi:.3f}] |")
        # within-model reference (grouped CV)
        for m in (A, B):
            sub = [e for e in eps if e.model == m]
            r = D.run_task(sub, task, "logreg", n_perm=100)
            out.append(f"| {task} | {m} within-model CV | {r['n']} | {r['auc']:.3f} [{r['auc_ci'][0]:.3f}, {r['auc_ci'][1]:.3f}] (perm p={r['perm_p']:.3f}) |")
        r = D.run_task(eps, task, "logreg", n_perm=100)
        out.append(f"| {task} | both models pooled, grouped CV | {r['n']} | {r['auc']:.3f} [{r['auc_ci'][0]:.3f}, {r['auc_ci'][1]:.3f}] (perm p={r['perm_p']:.3f}) |")
    text = "\n".join(out)
    print(text)
    if a.md:
        Path(a.md).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
