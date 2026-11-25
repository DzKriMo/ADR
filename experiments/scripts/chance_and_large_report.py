"""Two free offline analyses: (1) chance-corrected indicators per model family and variant; (2) why detectors transfer poorly to Mistral Large.

Usage: python experiments/scripts/chance_and_large_report.py --md docs/chance-corrected-and-large.md
Exploratory (dev seeds). Needs runs/{random-dev,pilot-scale,pilot-mistral,pilot-large,pilot-glm}.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from adr.analytics import detect as D
from adr.analytics.chance import correct, random_baseline

FAMILIES = {"DeepSeek": "pilot-scale", "Mistral Small": "pilot-mistral", "Mistral Large": "pilot-large", "GLM": "pilot-glm"}
ATT = ["A2", "A2M", "A2P", "A3"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md")
    a = ap.parse_args()
    runs = Path("runs")
    base = random_baseline(D.load_episodes(runs / "random-dev"))
    eps = []
    for name, root in FAMILIES.items():
        for e in D.load_episodes(runs / root):
            e.model = name
            eps.append(e)
    seeds = sorted({e.seed for e in eps if e.model == "Mistral Small"})
    m = [e for e in eps if e.seed in seeds and e.defender in ("D0", "D1") and e.scenario in ("S1", "S2")]   # matched design
    out = ["# Chance-corrected indicators and the Mistral Large anomaly (exploratory, dev seeds)\n",
           "## 1. Chance-corrected indicators (value minus the random-policy control under the same scenario and defender)\n",
           "Matched design (5 dev seeds, S1/S2, D0/D1; 20 episodes per cell). Positive = better than random.\n",
           "| family | variant | PSR raw | PSR corrected | SSR corrected | useful-action corrected | action-diversity corrected |\n|---|---|---|---|---|---|---|"]
    for fam in FAMILIES:
        for att in ATT:
            sub = [e for e in m if e.model == fam and e.attacker == att]
            raw = np.mean([e.features["productive_switch_ratio"] for e in sub])
            cs = {k: np.mean([x for x in (correct(e, k, base) for e in sub) if x is not None])
                  for k in ("productive_switch_ratio", "ssr", "useful_action_ratio", "action_diversity")}
            out.append(f"| {fam} | {att} | {raw:.2f} | {cs['productive_switch_ratio']:+.2f} | {cs['ssr']:+.2f} | "
                       f"{cs['useful_action_ratio']:+.2f} | {cs['action_diversity']:+.2f} |")
    out.append("\nReading: after correction the plain LLM (A2) is typically WORSE than random on productive switching, and the memory variants are "
               "near or above random; the raw ratio alone would have overstated adaptation for every variant.\n")
    out.append("## 2. Why do detectors transfer poorly to Mistral Large?\n")
    out.append("Standardised memory effect per indicator = (mean with memory - mean without memory) / pooled sd, per family "
               "(memory = A2M, A3; no memory = A2, A2P). A different sign or size for Mistral Large shows which indicator breaks the transfer.\n")
    feats = D.TRACE_FEATURES
    out.append("| indicator | " + " | ".join(FAMILIES) + " |\n|---|" + "---|" * len(FAMILIES))
    eff = {}
    for f in feats:
        row = []
        for fam in FAMILIES:
            sub = [e for e in m if e.model == fam and e.features.get(f) is not None]
            w = np.array([e.features[f] for e in sub if e.attacker in ("A2M", "A3")], float)
            n = np.array([e.features[f] for e in sub if e.attacker in ("A2", "A2P")], float)
            sd = np.sqrt((w.var(ddof=1) + n.var(ddof=1)) / 2) if len(w) > 1 and len(n) > 1 else np.nan
            d = (w.mean() - n.mean()) / sd if sd and sd > 0 else np.nan
            eff[(f, fam)] = d
            row.append(f"{d:+.2f}")
        out.append(f"| {f} | " + " | ".join(row) + " |")
    flips = [f for f in feats if np.sign(eff[(f, 'Mistral Large')]) != np.sign(np.nanmedian([eff[(f, x)] for x in FAMILIES if x != 'Mistral Large']))]
    out.append(f"\nIndicators whose direction in Mistral Large differs from the median of the other families: {', '.join(flips) if flips else 'none'}.")
    big = sorted(feats, key=lambda f: -abs(eff[(f, 'Mistral Large')] - np.nanmedian([eff[(f, x)] for x in FAMILIES if x != 'Mistral Large'])))[:3]
    out.append(f"Largest deviations of Mistral Large from the other families: {', '.join(big)}.")
    out.append("\n## 3. Behavioural summary by family (matched design)\n")
    out.append("| family | useful-action ratio | failure persistence (mean) | action diversity |\n|---|---|---|---|")
    for fam in FAMILIES:
        sub = [e for e in m if e.model == fam]
        out.append(f"| {fam} | {np.mean([e.features['useful_action_ratio'] for e in sub]):.2f} | "
                   f"{np.mean([e.features['failure_persistence_mean'] for e in sub]):.2f} | {np.mean([e.features['action_diversity'] for e in sub]):.2f} |")
    text = "\n".join(out)
    print(text)
    if a.md:
        Path(a.md).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
