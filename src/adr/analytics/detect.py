"""Detection study (architecture §12.4): can TRACE-DERIVED DAIs separate agentic from non-agentic attackers?

Rules enforced in code (not just convention):
  * features come ONLY from `TRACE_FEATURES` (architecture-agnostic); channel-derived DAIs and
    environment-coupled counts (steps, n_decisions, n_interventions) are excluded;
  * cross-validation is grouped by (scenario, seed) so one topology never appears in both train and test;
  * imputation/scaling are fitted inside each training fold (sklearn Pipeline);
  * significance comes from a label-permutation null, not from a point AUC.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# trace-derived, architecture-agnostic (architecture §12.1)
TRACE_FEATURES = [
    "ssr", "failure_persistence_mean", "failure_persistence_max", "action_diversity", "action_diversity_pre",
    "productive_switch_ratio", "useful_action_ratio", "recovery_latency_mean", "intervention_sensitivity_mean",
]
# present in dai.json but deliberately NOT usable: tied to the environment/defender, not to the attacker
ENV_COUPLED = ["n_decisions", "n_interventions", "n_route_changes", "recovery_censored_frac", "action_diversity_post"]

AGENTIC = {"A2M", "A2P", "A3"}
TASKS: dict[str, tuple[Callable[[str], Optional[int]], str]] = {
    # label function returns None to drop the episode from that task
    "agentic_vs_rest": (lambda a: int(a in AGENTIC), "A2M/A2P/A3 vs A0/A1/A2"),
    "agentic_vs_A2": (lambda a: int(a in AGENTIC) if a in AGENTIC | {"A2"} else None, "A2M/A2P/A3 vs the plain LLM A2"),
    "memory_vs_none": (lambda a: int(a in {"A2M", "A3"}) if a in {"A2", "A2M", "A2P", "A3"} else None, "A2M/A3 vs A2/A2P (LLM only)"),
}


@dataclass
class Episode:
    attacker: str
    defender: str
    scenario: str
    seed: int
    features: dict

    @property
    def group(self) -> str:
        return f"{self.scenario}-{self.seed}"


def load_episodes(*roots: Path) -> list[Episode]:
    out = []
    for root in roots:
        for d in sorted(Path(root).glob("run-*")):
            if not (d / "dai.json").exists():
                continue
            m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
            if m["result"]["end_reason"] == "agent_error":
                continue      # infrastructure failures are excluded from analysis (and re-run), never labelled
            out.append(Episode(m["attacker_configuration"], m["defender_configuration"], m["scenario_id"], m["seed"],
                               json.loads((d / "dai.json").read_text(encoding="utf-8"))))
    return out


def to_xy(eps: list[Episode], label: Callable[[str], Optional[int]], features: list[str]):
    X, y, g = [], [], []
    for e in eps:
        lab = label(e.attacker)
        if lab is None:
            continue
        X.append([np.nan if e.features.get(f) is None else float(e.features[f]) for f in features])
        y.append(lab)
        g.append(e.group)
    return np.array(X, float), np.array(y), np.array(g)


def make_model(kind: str):
    if kind == "logreg":
        clf = LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced")
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), clf)
    if kind == "gbt":
        return make_pipeline(SimpleImputer(strategy="median"),
                             GradientBoostingClassifier(n_estimators=100, max_depth=2, random_state=0))
    raise ValueError(kind)


def cv_scores(X, y, groups, kind="logreg", n_splits=5) -> tuple[np.ndarray, np.ndarray]:
    """Out-of-fold probabilities for the positive class; folds are grouped (no topology leakage)."""
    n_groups = len(set(groups))
    gkf = GroupKFold(n_splits=min(n_splits, n_groups))
    proba = np.full(len(y), np.nan)
    for tr, te in gkf.split(X, y, groups):
        if len(set(y[tr])) < 2:
            proba[te] = float(y[tr].mean())
            continue
        mdl = make_model(kind).fit(X[tr], y[tr])
        proba[te] = mdl.predict_proba(X[te])[:, 1]
    return proba, y


def auc_of(X, y, groups, kind="logreg") -> float:
    p, yy = cv_scores(X, y, groups, kind)
    return float(roc_auc_score(yy, p)) if len(set(yy)) == 2 else float("nan")


def permutation_p(X, y, groups, observed: float, kind="logreg", n_perm=200, seed=0) -> float:
    """P(null AUC >= observed) under shuffled labels (add-one rule: never exactly 0)."""
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(n_perm):
        hits += auc_of(X, rng.permutation(y), groups, kind) >= observed
    return (hits + 1) / (n_perm + 1)


def bootstrap_auc_ci(p: np.ndarray, y: np.ndarray, groups: np.ndarray, n_boot=1000, seed=0) -> tuple[float, float]:
    """Cluster bootstrap over (scenario, seed) groups of the out-of-fold AUC."""
    rng = np.random.default_rng(seed)
    ug = np.array(sorted(set(groups)))
    idx_by = {g: np.where(groups == g)[0] for g in ug}
    vals = []
    for _ in range(n_boot):
        pick = rng.choice(ug, size=len(ug), replace=True)
        ii = np.concatenate([idx_by[g] for g in pick])
        if len(set(y[ii])) == 2:
            vals.append(roc_auc_score(y[ii], p[ii]))
    return (float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))) if vals else (float("nan"), float("nan"))


def feature_ablation(X, y, groups, features: list[str], kind="logreg") -> dict:
    """Drop one feature at a time: a large AUC drop flags the feature the detector leans on."""
    full = auc_of(X, y, groups, kind)
    out = {"full": full, "drop_one": {}, "only_one": {}}
    for i, f in enumerate(features):
        keep = [j for j in range(len(features)) if j != i]
        out["drop_one"][f] = auc_of(X[:, keep], y, groups, kind) - full
        out["only_one"][f] = auc_of(X[:, [i]], y, groups, kind)
    return out


def transfer_auc(eps: list[Episode], task: str, train: Callable[[Episode], bool], test: Callable[[Episode], bool],
                 kind="logreg", features: Optional[list[str]] = None) -> float:
    """Fit on episodes where train(e) and score those where test(e): generalisation across defenders/scenarios."""
    features = features or TRACE_FEATURES
    assert not set(features) & set(ENV_COUPLED)
    lab = TASKS[task][0]
    Xa, ya, _ = to_xy([e for e in eps if train(e)], lab, features)
    Xb, yb, _ = to_xy([e for e in eps if test(e)], lab, features)
    if len(set(ya)) < 2 or len(set(yb)) < 2:
        return float("nan")
    return float(roc_auc_score(yb, make_model(kind).fit(Xa, ya).predict_proba(Xb)[:, 1]))


# success-side measure: kept out of the "autonomy-only" robustness variant (architecture §12.2: success != autonomy)
SUCCESS_SIDE = ["useful_action_ratio"]


def run_task(eps: list[Episode], task: str, kind="logreg", features: Optional[list[str]] = None, n_perm=200) -> dict:
    features = features or TRACE_FEATURES
    assert not set(features) & set(ENV_COUPLED), "environment-coupled features are not allowed in the detector"
    X, y, g = to_xy(eps, TASKS[task][0], features)
    if len(set(y)) < 2:
        return {"task": task, "error": "single class"}
    p, yy = cv_scores(X, y, g, kind)
    auc = float(roc_auc_score(yy, p))
    pred = (p >= 0.5).astype(int)
    lo, hi = bootstrap_auc_ci(p, yy, g)
    return {
        "task": task, "model": kind, "n": int(len(y)), "n_groups": int(len(set(g))), "pos_rate": float(y.mean()),
        "auc": auc, "auc_ci": [lo, hi], "f1_macro": float(f1_score(yy, pred, average="macro")),
        "confusion": confusion_matrix(yy, pred).tolist(), "perm_p": permutation_p(X, y, g, auc, kind, n_perm),
        "majority_baseline_acc": float(max(y.mean(), 1 - y.mean())), "accuracy": float((pred == yy).mean()),
    }
