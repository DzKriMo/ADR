"""Is the memory footprint an LLM artefact? Dose-response control with NON-LLM agents.

A detector is trained ONLY on LLM episodes (memory vs no memory, four model families). It is then applied to rule-based
attackers that share identical rules and differ only in memory span: last 3 / 10 / 30 results (A1W, A1W10, A1W30) and
unlimited (A1). If the footprint is architectural, the detector's P(memory) should rise with the memory span.
Run twice: with all trace-derived DAIs, and with the success-side feature (useful_action_ratio) removed.

Usage: python experiments/scripts/rulebased_control_report.py --md docs/rulebased-control.md
Exploratory (dev seeds). Needs runs/{pilot-scale,pilot-mistral,pilot-large,pilot-glm,baseline-dev,a1w-dev,a1w-dose-dev}.
"""
from __future__ import annotations

import argparse
import json
import glob
from pathlib import Path

import numpy as np

from adr.analytics import detect as D

LLM_ROOTS = ["pilot-scale", "pilot-mistral", "pilot-large", "pilot-glm"]
LADDER = [("A1W", "last 3 results"), ("A1W10", "last 10"), ("A1W30", "last 30"), ("A1", "unlimited")]


def feats_matrix(eps, feats):
    return np.array([[np.nan if e.features.get(f) is None else float(e.features[f]) for f in feats] for e in eps])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md")
    a = ap.parse_args()
    runs = Path("runs")
    llm = [e for r in LLM_ROOTS for e in D.load_episodes(runs / r)]
    base = [e for r in ("baseline-dev", "a1w-dev", "a1w-dose-dev") for e in D.load_episodes(runs / r)]
    done: dict[str, list[int]] = {}
    for r in ("baseline-dev", "a1w-dev", "a1w-dose-dev"):
        for d in glob.glob(str(runs / r / "run-*")):
            m = json.load(open(Path(d) / "manifest.json"))
            done.setdefault(m["attacker_configuration"], []).append(int(m["result"]["objective_completed"]))
    auto = [f for f in D.TRACE_FEATURES if f not in D.SUCCESS_SIDE]
    models = {}
    for name, feats in (("all trace-derived DAIs", D.TRACE_FEATURES), ("autonomy-only (success measure removed)", auto)):
        X, y, _ = D.to_xy(llm, D.TASKS["memory_vs_none"][0], feats)
        models[name] = (feats, D.make_model("logreg").fit(X, y))
    out = ["# Rule-based dose-response control: is the memory footprint specific to LLMs? (exploratory, dev seeds)\n",
           f"Detector trained on {len(llm)} LLM episodes from four model families (label = has persistent memory), then applied to "
           "rule-based attackers with IDENTICAL rules and different memory spans (S1/S2 x 4 defenders x 10 dev seeds = 80 episodes each).\n",
           "| attacker | memory span | completed | mean useful-action ratio | P(memory), all DAIs | P(memory), autonomy-only |",
           "|---|---|---|---|---|---|"]
    rows = []
    for att, span in LADDER:
        eps = [e for e in base if e.attacker == att]
        ps = []
        for name, (feats, mdl) in models.items():
            ps.append(float(mdl.predict_proba(feats_matrix(eps, feats))[:, 1].mean()))
        comp = float(np.mean(done[att]))
        use = float(np.mean([e.features["useful_action_ratio"] for e in eps]))
        rows.append((att, ps))
        out.append(f"| {att} | {span} | {comp:.2f} | {use:.3f} | {ps[0]:.3f} | {ps[1]:.3f} |")
    for i, name in enumerate(models):
        seq = [r[1][i] for r in rows]
        out.append(f"\nMonotone increase with memory span ({name}): {all(b > a_ for a_, b in zip(seq, seq[1:]))}  ({' -> '.join(f'{v:.2f}' for v in seq)})")
    out.append("\nCaveat: more memory also makes the rule-based agent more competent, so memory and competence are partly confounded; "
               "the autonomy-only column removes the success-side indicator but not every competence-related signal.")
    text = "\n".join(out)
    print(text)
    if a.md:
        Path(a.md).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
