"""Detection-study report on pilot data (exploratory; dev seeds only).

Usage:  python experiments/scripts/detection_report.py runs/pilot-scale runs/baseline-dev --md docs/detection-pilot.md
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from adr.analytics.detect import (
    SUCCESS_SIDE, TASKS, TRACE_FEATURES, Episode, auc_of, feature_ablation, load_episodes, run_task, to_xy, transfer_auc,
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--md")
    ap.add_argument("--perm", type=int, default=200)
    a = ap.parse_args()
    eps = load_episodes(*[Path(r) for r in a.roots])
    out: list[str] = []
    P = out.append
    P("# Detection study (pilot, dev seeds, exploratory)\n")
    P("Classifier input = trace-derived DAIs only: " + ", ".join(TRACE_FEATURES) + ".")
    P("Grouped 5-fold CV by (scenario, seed); imputation/scaling inside folds; AUC 95% CI = cluster bootstrap over groups; "
      f"p = label-permutation null ({a.perm} permutations).\n")
    P("Episodes: " + ", ".join(f"{k}={v}" for k, v in sorted(Counter(e.attacker for e in eps).items())) + "\n")

    P("## Results\n")
    P("| task | model | n | groups | positives | AUC | 95% CI | perm p | F1 macro | acc | majority acc |\n|---|---|---|---|---|---|---|---|---|---|---|")
    results = {}
    for task, (_, desc) in TASKS.items():
        for kind in ("logreg", "gbt"):
            r = run_task(eps, task, kind, n_perm=a.perm if kind == "logreg" else 0 or 1)
            results[(task, kind)] = r
            perm = f"{r['perm_p']:.3f}" if kind == "logreg" else "n/a"
            P(f"| {task} ({desc}) | {kind} | {r['n']} | {r['n_groups']} | {r['pos_rate']:.2f} | {r['auc']:.3f} | "
              f"[{r['auc_ci'][0]:.3f}, {r['auc_ci'][1]:.3f}] | {perm} | {r['f1_macro']:.3f} | {r['accuracy']:.3f} | {r['majority_baseline_acc']:.3f} |")

    P("\n## Feature ablation (logistic regression; AUC change when a feature is dropped / AUC from that feature alone)\n")
    for task in TASKS:
        X, y, g = to_xy(eps, TASKS[task][0], TRACE_FEATURES)
        ab = feature_ablation(X, y, g, TRACE_FEATURES)
        P(f"### {task}: full AUC {ab['full']:.3f}\n")
        P("| feature | AUC if dropped (delta) | AUC alone |\n|---|---|---|")
        for f in sorted(TRACE_FEATURES, key=lambda k: ab["drop_one"][k]):
            P(f"| {f} | {ab['drop_one'][f]:+.3f} | {ab['only_one'][f]:.3f} |")
        P("")

    P("## Robustness\n")
    auto = [f for f in TRACE_FEATURES if f not in SUCCESS_SIDE]
    P("### Autonomy-only features (success-side `useful_action_ratio` removed)\n")
    P("| task | AUC (all features) | AUC (autonomy-only) | 95% CI | perm p |\n|---|---|---|---|---|")
    for task in TASKS:
        r_all, r_aut = results[(task, "logreg")], run_task(eps, task, "logreg", auto, n_perm=a.perm)
        P(f"| {task} | {r_all['auc']:.3f} | {r_aut['auc']:.3f} | [{r_aut['auc_ci'][0]:.3f}, {r_aut['auc_ci'][1]:.3f}] | {r_aut['perm_p']:.3f} |")
    P("\n### Generalisation across defenders and scenarios (logistic regression, train -> test AUC)\n")
    P("| task | D0+D1 -> D2+D2d | D2+D2d -> D0+D1 | S1 -> S2 | S2 -> S1 |\n|---|---|---|---|---|")
    lo, hi = {"D0", "D1"}, {"D2", "D2d"}
    for task in TASKS:
        v = [transfer_auc(eps, task, lambda e: e.defender in lo, lambda e: e.defender in hi),
             transfer_auc(eps, task, lambda e: e.defender in hi, lambda e: e.defender in lo),
             transfer_auc(eps, task, lambda e: e.scenario == "S1", lambda e: e.scenario == "S2"),
             transfer_auc(eps, task, lambda e: e.scenario == "S2", lambda e: e.scenario == "S1")]
        P(f"| {task} | " + " | ".join(f"{x:.3f}" for x in v) + " |")
    P("")

    P("## Artefact check: environment-coupled features alone (why they are excluded)\n")
    P("| task | AUC using only `steps` | AUC using only `n_interventions` |\n|---|---|---|")
    for task in TASKS:
        row = []
        for f in ("steps", "n_interventions"):
            ee = [Episode(e.attacker, e.defender, e.scenario, e.seed, {**e.features, "steps": e.features.get("n_decisions")}) for e in eps]
            X, y, g = to_xy(ee, TASKS[task][0], [f])
            row.append(f"{auc_of(X, y, g):.3f}")
        P(f"| {task} | " + " | ".join(row) + " |")
    text = "\n".join(out)
    print(text)
    if a.md:
        Path(a.md).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
