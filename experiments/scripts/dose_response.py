"""Dose-response of the memory footprint in non-LLM agents (shared by rulebased_control_report.py and the progress-report builder)."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np

from adr.analytics import detect as D

LLM_ROOTS = ["pilot-scale", "pilot-mistral", "pilot-large", "pilot-glm"]
LADDER = [("A1W", "last 3 results"), ("A1W10", "last 10"), ("A1W30", "last 30"), ("A1", "unlimited")]
CONTROL_ROOTS = ("baseline-dev", "a1w-dev", "a1w-dose-dev")


def _matrix(eps, feats):
    return np.array([[np.nan if e.features.get(f) is None else float(e.features[f]) for f in feats] for e in eps])


def compute(runs: Path):
    """Return rows [(attacker, span, completed, useful_action_ratio, P(memory) all DAIs, P(memory) autonomy-only)]."""
    llm = [e for r in LLM_ROOTS for e in D.load_episodes(runs / r)]
    base = [e for r in CONTROL_ROOTS for e in D.load_episodes(runs / r)]
    done: dict[str, list[int]] = {}
    for r in CONTROL_ROOTS:
        for d in glob.glob(str(runs / r / "run-*")):
            m = json.load(open(Path(d) / "manifest.json"))
            done.setdefault(m["attacker_configuration"], []).append(int(m["result"]["objective_completed"]))
    auto = [f for f in D.TRACE_FEATURES if f not in D.SUCCESS_SIDE]
    models = []
    for feats in (D.TRACE_FEATURES, auto):
        X, y, _ = D.to_xy(llm, D.TASKS["memory_vs_none"][0], feats)
        models.append((feats, D.make_model("logreg").fit(X, y)))
    rows = []
    for att, span in LADDER:
        eps = [e for e in base if e.attacker == att]
        ps = [float(mdl.predict_proba(_matrix(eps, feats))[:, 1].mean()) for feats, mdl in models]
        rows.append((att, span, float(np.mean(done[att])), float(np.mean([e.features["useful_action_ratio"] for e in eps])), ps[0], ps[1]))
    return rows, len(llm)
