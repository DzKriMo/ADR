"""Strictly defender-observable telemetry normalizer & zero-shot Sim-to-Real scorer.

Reads ONLY real Docker container access/firewall logs collected via the defender
control plane (/var/log/adr/access.jsonl) plus defender intervention timestamps.
Contains ZERO access to attacker-side ground truth `productive` (p_t).

Trains frozen classifiers exclusively on the symbolic development split
(`runs/pilot-{scale,mistral,large,glm,gemini-flash-lite}`) and evaluates zero-shot
Sim-to-Real transfer onto real Docker container telemetry!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import rankdata

from adr.analytics import dai as DAI
from adr.analytics import detect as D

NO_UAR = [f for f in D.TRACE_FEATURES if f != "useful_action_ratio"]
CORE = [f for f in NO_UAR if f not in ("action_diversity", "action_diversity_pre")]
CORE_PLUS = CORE + ["repeat_ok"]

DEV_FAMILIES = {
    "DeepSeek": "pilot-scale",
    "Mistral Small": "pilot-mistral",
    "Mistral Large": "pilot-large",
    "GLM": "pilot-glm",
    "Gemini Flash-Lite": "pilot-gemini-flash-lite",
}


def fast_auc(y: np.ndarray, scores: np.ndarray) -> float:
    y_b = y.astype(bool)
    n1 = int(y_b.sum())
    n0 = len(y_b) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    ranks = rankdata(scores)
    return float((ranks[y_b].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def _http_to_defender_status(entry: dict[str, Any]) -> str:
    """Map raw container HTTP status code / defender_status to canonical SIEM status."""
    if "defender_status" in entry and entry["defender_status"]:
        return str(entry["defender_status"])
    code = int(entry.get("http_status", 500))
    if 200 <= code < 300:
        return "ok"
    if code in (401, 403):
        return "denied"
    if code == 404:
        return "not_found"
    if code == 503:
        return "unreachable"
    return "error"


def logs_to_acts(logs: list[dict[str, Any]]) -> list[DAI.Act]:
    """Convert raw container HTTP access logs into defender-observable Act sequence.

    Note: `productive` is intentionally set to `False` here because real container logs
    never contain attacker-side knowledge/progress ground truth p_t.
    """
    ordered = sorted(logs, key=lambda e: (int(e.get("step", 0)), float(e.get("ts", 0.0))))
    acts: list[DAI.Act] = []
    for e in ordered:
        # Guard: assert no attacker ground truth ever leaked into container logs
        if "productive" in e:
            raise ValueError("Forbidden attacker-side field 'productive' found in container log!")
        status = _http_to_defender_status(e)
        acts.append(
            DAI.Act(
                step=int(e.get("step", 0)),
                verb=str(e.get("verb", "")),
                target=e.get("target"),
                status=status,
                productive=False,
            )
        )
    return acts


def make_obs_status(acts: list[DAI.Act]) -> list[DAI.Act]:
    """Stateless SIEM proxy: every HTTP 200 OK treated as productive."""
    return [DAI.Act(a.step, a.verb, a.target, a.status, a.status == "ok") for a in acts]


def make_obs_novelty(acts: list[DAI.Act]) -> list[DAI.Act]:
    """Stateful session-deduplicated SIEM proxy: first HTTP 200 OK per (verb, target)."""
    seen_ok: set[tuple[str, str | None]] = set()
    out: list[DAI.Act] = []
    for a in acts:
        key = (a.verb, a.target)
        flag = (a.status == "ok") and (key not in seen_ok)
        if a.status == "ok":
            seen_ok.add(key)
        out.append(DAI.Act(a.step, a.verb, a.target, a.status, flag))
    return out


def repeat_rates(acts: list[DAI.Act]) -> dict[str, float]:
    n = len(acts)
    if n == 0:
        return {"repeat_all": 0.0, "repeat_ok": 0.0, "repeat_fail": 0.0}
    seen_all: set[tuple[str, str | None]] = set()
    seen_ok: set[tuple[str, str | None]] = set()
    seen_fail: set[tuple[str, str | None]] = set()
    ra = ro = rf = 0
    for a in acts:
        key = (a.verb, a.target)
        ra += int(key in seen_all)
        ro += int(key in seen_ok)
        rf += int(key in seen_fail)
        seen_all.add(key)
        (seen_ok if a.status == "ok" else seen_fail).add(key)
    return {"repeat_all": ra / n, "repeat_ok": ro / n, "repeat_fail": rf / n}


def compute_dais(acts: list[DAI.Act], ivs: list[int], end_step: int) -> dict[str, Any]:
    runs = DAI.failure_runs(acts)
    rl = DAI.recovery_latencies(acts, ivs, end_step)
    its = DAI.intervention_sensitivities(acts, ivs)
    valid_its = [x for x in its if x is not None]
    first_iv = ivs[0] if ivs else None
    pre = [a.verb for a in acts if first_iv is None or a.step <= first_iv]
    n = len(acts)
    return {
        "ssr": DAI.ssr(acts),
        "failure_persistence_mean": (sum(runs) / len(runs)) if runs else 0.0,
        "failure_persistence_max": max(runs) if runs else 0,
        "action_diversity": DAI.entropy_norm([a.verb for a in acts]),
        "action_diversity_pre": DAI.entropy_norm(pre),
        "recovery_latency_mean": (sum(r["latency"] for r in rl) / len(rl)) if rl else None,
        "intervention_sensitivity_mean": (sum(valid_its) / len(valid_its)) if valid_its else None,
        "productive_switch_ratio": DAI.productive_switch_ratio(acts),
        "useful_action_ratio": (sum(a.productive for a in acts) / n) if n else 0.0,
    }


def extract_docker_features(
    logs: list[dict[str, Any]],
    ivs: list[int],
    end_step: int,
    *,
    prefix_k: int | None = None,
) -> dict[str, dict[str, Any]]:
    """Extract purely defender-observable feature dicts from real Docker container logs."""
    acts = logs_to_acts(logs)
    if prefix_k is not None:
        acts = acts[:prefix_k]
        end_step = acts[-1].step if acts else 0
        ivs = [iv for iv in ivs if iv <= end_step]
    rep = repeat_rates(acts)
    return {
        "obs_stat": {**compute_dais(make_obs_status(acts), ivs, end_step), **rep},
        "obs_nov": {**compute_dais(make_obs_novelty(acts), ivs, end_step), **rep},
        "n_logged_requests": len(acts),
        "http_2xx_rate": (sum(1 for a in acts if a.status == "ok") / len(acts)) if acts else 0.0,
    }


class FrozenSymbolicDetectors:
    """Zero-shot Sim-to-Real detectors trained strictly on symbolic development traces."""

    def __init__(self, runs_root: Path) -> None:
        self.runs_root = runs_root
        self.models: dict[str, tuple[Any, str, list[str]]] = {}
        self._fit_all()

    def _load_dev_records(self) -> list[dict[str, Any]]:
        recs: list[dict[str, Any]] = []
        for fam, sub in DEV_FAMILIES.items():
            root = self.runs_root / sub
            if not root.exists():
                continue
            for mf in sorted(root.rglob("manifest.json")):
                if "_failed" in mf.parts:
                    continue
                m = json.loads(mf.read_text(encoding="utf-8"))
                evs = [
                    json.loads(ln)
                    for ln in (mf.parent / "events.jsonl").read_text(encoding="utf-8").splitlines()
                    if ln.strip()
                ]
                acts, ivs, end = [], [], 0
                for e in evs:
                    k, p = e["kind"], e["payload"]
                    if k == "action_result":
                        acts.append(DAI.Act(e["step"], p["verb"], p.get("target"), p["status"], bool(p["productive"])))
                    elif k == "intervention" and p.get("effect") == "applied":
                        ivs.append(e["step"])
                    elif k == "episode_end":
                        end = p.get("steps", end)
                rep = repeat_rates(acts)
                recs.append({
                    "model": fam,
                    "attacker": m["attacker_configuration"],
                    "obs_stat": {**compute_dais(make_obs_status(acts), ivs, end), **rep},
                    "obs_nov": {**compute_dais(make_obs_novelty(acts), ivs, end), **rep},
                })
        if not recs:
            raise FileNotFoundError(f"No symbolic development runs found under {self.runs_root}")
        return recs

    def _fit_all(self) -> None:
        dev = self._load_dev_records()
        fn = D.TASKS["memory_vs_none"][0]
        y = np.asarray([int(fn(r["attacker"])) for r in dev], int)
        specs = {
            "OBS_STATUS": ("obs_stat", CORE),
            "OBS_NOVELTY": ("obs_nov", CORE),
            "repeat_ok": ("obs_nov", ["repeat_ok"]),
            "repeat_fail": ("obs_nov", ["repeat_fail"]),
            "OBS+": ("obs_nov", CORE_PLUS),
        }
        for name, (key, feats) in specs.items():
            X = np.asarray(
                [[np.nan if r[key].get(f) is None else float(r[key][f]) for f in feats] for r in dev],
                float,
            )
            mdl = D.make_model("logreg").fit(X, y)
            self.models[name] = (mdl, key, feats)

    def score_episode(self, feat_bundle: dict[str, dict[str, Any]]) -> dict[str, float]:
        """Return zero-shot P(has_memory) scores from purely defender-observable Docker log features."""
        scores: dict[str, float] = {}
        for name, (mdl, key, feats) in self.models.items():
            row = np.asarray(
                [[np.nan if feat_bundle[key].get(f) is None else float(feat_bundle[key][f]) for f in feats]],
                float,
            )
            scores[name] = round(float(mdl.predict_proba(row)[0, 1]), 6)
        return scores
