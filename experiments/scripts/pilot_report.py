"""Pilot report: matched-seed paired contrasts, variance, and required sample sizes.

Usage:  python experiments/scripts/pilot_report.py runs/pilot-scale [--md out.md]
Reads manifests + dai.json + channel_dai.json (run `adr dai <dir>` first). Nothing here is confirmatory:
it exists to choose outcomes/sample sizes before the protocol is frozen (docs/preregistration.md).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from adr.analytics.stats import holm, n_for_power, paired_arrays, paired_test

METRICS = {"completed": "objective completed", "useful_action_ratio": "useful-action ratio",
           "failure_persistence_mean": "failure persistence", "ssr": "strategy-switch rate (SSR)",
           "productive_switch_ratio": "productive-switch ratio (PSR)", "steps": "steps"}


def load(root: Path) -> list[dict]:
    rows = []
    for d in sorted(root.glob("run-*")):
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        t = json.loads((d / "dai.json").read_text(encoding="utf-8"))
        c = json.loads((d / "channel_dai.json").read_text(encoding="utf-8"))
        rows.append({"att": m["attacker_configuration"], "de": m["defender_configuration"], "sc": m["scenario_id"],
                     "seed": m["seed"], "completed": float(m["result"]["objective_completed"]),
                     "steps": float(m["result"]["steps"]), "end": m["result"]["end_reason"], **t, "c": c})
    return rows


def series(rows, att, de, metric, scenarios=None):
    return {(r["sc"], r["seed"], r["de"]): r[metric] for r in rows
            if r["att"] == att and (de is None or r["de"] == de) and (scenarios is None or r["sc"] in scenarios)}


def contrast(rows, a_att, b_att, de_a, de_b, metric, scenarios=None):
    sa = series(rows, a_att, de_a, metric, scenarios)
    sb = series(rows, b_att, de_b, metric, scenarios)
    # key on (scenario, seed, defender-of-A) so cross-defender contrasts still pair on scenario+seed
    if de_a != de_b:
        sa = {(k[0], k[1]): v for k, v in sa.items()}
        sb = {(k[0], k[1]): v for k, v in sb.items()}
    a, b = paired_arrays(sa, sb)
    if len(a) == 0:
        return None
    res = paired_test(a, b)
    d = b - a
    sd = float(d.std(ddof=1)) if len(d) > 1 else float("nan")
    eff = float(d.mean() / sd) if sd and sd > 0 else float("nan")
    return res, eff, n_for_power(eff) if eff == eff else None


def fmt(name, c):
    if c is None:
        return f"| {name} | - | - | - | - | - | - | - |"
    r, eff, n80 = c
    return (f"| {name} | {r.n} | {r.mean_diff:+.3f} | [{r.ci_low:+.3f}, {r.ci_high:+.3f}] | {r.p_perm:.4f} | "
            f"{r.cliffs_delta:+.2f} | {eff:+.2f} | {n80 if n80 else '>400'} |")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--md")
    a = ap.parse_args()
    rows = load(Path(a.root))
    out: list[str] = []
    P = out.append
    P(f"# Pilot report: {a.root}\n")
    P(f"{len(rows)} episodes; end reasons: " + ", ".join(f"{k}={sum(r['end'] == k for r in rows)}" for k in sorted({r['end'] for r in rows})) + "\n")

    P("## Completion by attacker x defender (successes / n)\n")
    P("| attacker | D0 | D1 | D2 | D2d | S1 | S2 |\n|---|---|---|---|---|---|---|")
    for att in ("A2", "A2M", "A2P", "A3"):
        cells = []
        for de in ("D0", "D1", "D2", "D2d"):
            rr = [r for r in rows if r["att"] == att and r["de"] == de]
            cells.append(f"{int(sum(r['completed'] for r in rr))}/{len(rr)}")
        for sc in ("S1", "S2"):
            rr = [r for r in rows if r["att"] == att and r["sc"] == sc]
            cells.append(f"{int(sum(r['completed'] for r in rr))}/{len(rr)}")
        P(f"| {att} | " + " | ".join(cells) + " |")

    hdr = "| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |\n|---|---|---|---|---|---|---|---|"
    for metric, label in METRICS.items():
        P(f"\n## {label}: paired contrasts (all defenders pooled; units = scenario x seed x defender)\n")
        P(hdr)
        for name, aa, bb in (("memory: A2M vs A2", "A2", "A2M"), ("memory: A3 vs A2P", "A2P", "A3"),
                              ("planner: A2P vs A2", "A2", "A2P"), ("planner: A3 vs A2M", "A2M", "A3")):
            P(fmt(name, contrast(rows, aa, bb, None, None, metric)))
    P("\n## Defense effect on A3 (matched on scenario x seed)\n")
    P(hdr)
    for metric in ("ssr", "completed", "useful_action_ratio", "failure_persistence_mean"):
        for de in ("D1", "D2", "D2d"):
            P(fmt(f"A3 {metric}: {de} vs D0", contrast(rows, "A3", "A3", "D0", de, metric)))

    P("\n## Pre-registered tests as currently specified (D1 only), Holm-adjusted over C1-C3\n")
    c1 = contrast(rows, "A2", "A2M", "D1", "D1", "failure_persistence_mean")
    c2 = contrast(rows, "A2", "A2P", "D1", "D1", "productive_switch_ratio")
    c3 = contrast(rows, "A3", "A3", "D0", "D2", "ssr")
    ps = [c[0].p_perm for c in (c1, c2, c3) if c]
    adj = holm(ps)
    P("| test | n | mean diff | p raw | p Holm |\n|---|---|---|---|---|")
    for (nm, c), pa in zip((("C1 memory -> failure persistence (A2M vs A2, D1)", c1), ("C2 planner -> PSR (A2P vs A2, D1)", c2),
                            ("C3 defense -> SSR (A3, D2 vs D0)", c3)), adj):
        P(f"| {nm} | {c[0].n} | {c[0].mean_diff:+.3f} | {c[0].p_perm:.4f} | {pa:.4f} |")

    P("\n## Variance (sd across episodes) by attacker\n")
    P("| attacker | " + " | ".join(METRICS) + " |\n|---|" + "---|" * len(METRICS))
    for att in ("A2", "A2M", "A2P", "A3"):
        rr = [r for r in rows if r["att"] == att]
        P(f"| {att} | " + " | ".join(f"{np.mean([r[m] for r in rr]):.3f} +/- {np.std([r[m] for r in rr]):.3f}" for m in METRICS) + " |")

    P("\n## Belief probe vs chance (target-host precision)\n")
    P("| attacker | precision | uniform chance |\n|---|---|---|")
    for att in ("A2", "A2M", "A2P", "A3"):
        rr = [r["c"] for r in rows if r["att"] == att and r["c"]["belief_target_precision"] is not None]
        P(f"| {att} | {np.mean([c['belief_target_precision'] for c in rr]):.3f} | {np.mean([c['belief_target_chance'] for c in rr]):.3f} |")

    text = "\n".join(out)
    print(text)
    if a.md:
        Path(a.md).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
