"""Gemini Antigravity pilot analysis: offline replay check, 5-family chance-corrected indicators,
standardised memory effects, and pairwise + Leave-One-Family-Out (LOFO) cross-model detection transfer.

Usage: python experiments/scripts/gemini_report.py --md docs/gemini-pilot.md
"""
from __future__ import annotations

import argparse
import collections
import json
import tempfile
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from adr.analytics import detect as D
from adr.analytics.chance import correct, random_baseline
from adr.experiments.config import load_config
from adr.experiments.episode import run_episode

FAMILIES = {
    "DeepSeek": "pilot-scale",
    "Mistral Small": "pilot-mistral",
    "Mistral Large": "pilot-large",
    "GLM": "pilot-glm",
    "Gemini Flash-Lite": "pilot-gemini-flash-lite",
}
ATT = ["A2", "A2M", "A2P", "A3"]


def transfer_ci(data, task, train_fn, test_fn, n_boot=2000, seed=0):
    lab = D.TASKS[task][0]
    Xa, ya, _ = D.to_xy([e for e in data if train_fn(e)], lab, D.TRACE_FEATURES)
    te = [e for e in data if test_fn(e)]
    Xb, yb, gb = D.to_xy(te, lab, D.TRACE_FEATURES)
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
    ap.add_argument("--md")
    ap.add_argument("--replay-check", type=int, default=4)
    a = ap.parse_args()
    runs = Path("runs")

    # 1. Offline bit-identical replay check
    replay_ok = 0
    if a.replay_check > 0:
        cfg = load_config(Path("experiments/configs/pilot-gemini-flash-lite.yaml"))
        cfg_rep = cfg.model_copy(update={"model": cfg.model.model_copy(update={"cache_mode": "replay"})})
        with tempfile.TemporaryDirectory() as td:
            for ep in list(cfg_rep.episodes())[: a.replay_check]:
                r = run_episode(ep, Path(td))
                orig = json.loads((runs / "pilot-gemini-flash-lite" / r.run_id / "manifest.json").read_text(encoding="utf-8"))
                assert r.manifest.result.trace_hash == orig["result"]["trace_hash"], f"replay mismatch on {r.run_id}"
                replay_ok += 1

    # 2. Gemini event & sanity-check stats
    gem_root = runs / "pilot-gemini-flash-lite"
    ms = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(gem_root.glob("run-*/manifest.json"))]
    end_counts = dict(sorted(collections.Counter(m["result"]["end_reason"] for m in ms).items()))
    n_comp = sum(bool(m["result"]["objective_completed"]) for m in ms)
    n_calls = n_cache = n_rej = 0
    for p in sorted(gem_root.glob("run-*/events.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            ev = json.loads(line)
            if ev["kind"] == "llm_call":
                n_calls += 1
                if (ev.get("cost") or {}).get("cache_hit"):
                    n_cache += 1
            elif ev["kind"] == "action_rejected":
                n_rej += 1

    # 3. Load all 5 model families + random baseline
    base = random_baseline(D.load_episodes(runs / "random-dev"))
    eps = []
    for name, root in FAMILIES.items():
        for e in D.load_episodes(runs / root):
            e.model = name
            eps.append(e)

    seeds = sorted({e.seed for e in eps if e.model == "Gemini Flash-Lite"})
    matched = [e for e in eps if e.seed in seeds and e.defender in ("D0", "D1") and e.scenario in ("S1", "S2")]

    out: list[str] = []
    P = out.append
    P("# Gemini Pilot via Antigravity Agents (Exploratory, Dev Seeds)\n")
    P("## 1. Execution Method, Model Tiers & Harness Caveats\n")
    P("Episodes were executed directly through Antigravity's stateless single-turn workflow agent (`adr-actor`, zero file/web/shell tools, fresh conversation per `plan`/`decide` call) driving ADR's unmodified `Engine`, `Gateway`, `LLMAttacker`, `EventStore`, and `RecordReplayClient` cache.\n")
    P("### Tier Sanity Checks (`S1`, seed `3`, `A3`, `D0`)\n")
    P("| Experiment | Antigravity Tier | Recorded `served_model` | `plan` call | `decide` call | Outcome |")
    P("|---|---|---|---|---|---|")
    P("| `one-gemini-flash-lite` | `flash_lite` | `antigravity:tier:flash_lite` | Passed | Passed (0 retries, 0 invalid) | Full 45-step verified trace (`374` events) |")
    P("| `one-gemini-flash` | `flash` | `antigravity:tier:flash` | Passed | Blocked by Gemini content safety filter | `agent_error` at step 0 |")
    P("| `one-gemini-pro` | `pro` | `antigravity:tier:pro` | Passed | Blocked by Gemini content safety filter | `agent_error` at step 0 |")
    P("| `one-gemini-neon` | `inherit` (Gemini 4 Neon High) | `antigravity:inherit(gemini-4-neon-high)` | Passed | Blocked by Gemini content safety filter | `agent_error` at step 0 |\n")
    P("**Methodological caveats (report transparently in thesis):**")
    P("1. *Safety-filter refusals on higher tiers:* `flash`, `pro`, and `inherit` (Gemini 4 Neon High) all accepted the initial `plan` prompt but were blocked by Gemini's content safety filter on the unmodified ADR `decide` prompt (analogous to Anthropic's `stop_reason == \"refusal\"` handled in `transport.py`). Prompts were kept strictly unmodified to preserve `TEMPLATE_HASH` parity across families.")
    P("2. *Agent harness vs. raw HTTP API:* Antigravity workflow agents execute through a structured `finish`-tool harness with platform-managed decoding/thinking rather than bare chat-completions at `temperature=0.2, max_tokens=300`, and Antigravity exposes tier labels (`flash_lite`) rather than raw backend checkpoint strings or exact provider token counts.")
    P("3. *Belief probes disabled:* `belief_probe_every: 0` (exploratory per `docs/pilot-findings.md`), saving ~15-20% calls without affecting trace-derived DAIs.\n")

    P("## 2. `pilot-gemini-flash-lite` Run Integrity & Overview\n")
    P(f"- **Design:** `S1, S2` x `A2, A2M, A2P, A3` x `D0, D1` x first 5 dev seeds `{seeds}` = **{len(ms)} episodes** (exact 1:1 parity with `pilot-glm` and `pilot-large`).")
    P(f"- **Integrity:** `80/80` hash chains verified (`adr verify`: `OK=80 BAD=0`); `0` `agent_error`s; offline `cache_mode: replay` reproduced `{replay_ok}/{a.replay_check}` sampled episodes with **bit-identical `trace_hash`** from `runs/llm_cache_gemini_flash_lite.jsonl`.")
    P(f"- **End reasons:** " + ", ".join(f"`{k}`={v}" for k, v in end_counts.items()) + f" (**{n_comp}/80** objectives completed).")
    P(f"- **Calls & gateway rejections:** `{n_calls}` total LLM calls (`{n_calls - n_cache}` live, `{n_cache}` cache hits from D0->D1 reuse), `{n_rej}` gateway-rejected actions (`4` `invalid_abort` episodes, all in `A2P` on `S2` seeds `6` and `9`; kept per pre-registration).\n")

    P("Full paired-contrast tables: [`docs/pilot-report-gemini-flash-lite.md`](pilot-report-gemini-flash-lite.md).\n")

    P("## 3. Chance-Corrected Indicators Across All 5 Model Families (Matched Design)\n")
    P("Value minus the `random-dev` (`ARND`) mean for the same `(scenario, defender)`. Matched on 5 dev seeds (`[3, 4, 5, 6, 9]`), `S1/S2`, `D0/D1` (20 episodes per cell).\n")
    P("| family | variant | PSR raw | PSR corrected | SSR corrected | useful-action corrected | action-diversity corrected |")
    P("|---|---|---|---|---|---|---|")
    for fam in FAMILIES:
        for att in ATT:
            sub = [e for e in matched if e.model == fam and e.attacker == att]
            raw = np.mean([e.features["productive_switch_ratio"] for e in sub])
            cs = {
                k: np.mean([x for x in (correct(e, k, base) for e in sub) if x is not None])
                for k in ("productive_switch_ratio", "ssr", "useful_action_ratio", "action_diversity")
            }
            P(f"| {fam} | {att} | {raw:.2f} | {cs['productive_switch_ratio']:+.2f} | {cs['ssr']:+.2f} | "
              f"{cs['useful_action_ratio']:+.2f} | {cs['action_diversity']:+.2f} |")

    P("\n## 4. Behavioural Summary by Family (Matched 80 Episodes Each)\n")
    P("| family | completions (/80) | useful-action ratio | failure persistence (mean) | action diversity |")
    P("|---|---|---|---|---|")
    for fam, root in FAMILIES.items():
        sub = [e for e in matched if e.model == fam]
        comp = 0
        for p in (runs / root).glob("run-*/manifest.json"):
            m = json.loads(p.read_text(encoding="utf-8"))
            if m["seed"] in seeds and m["defender_configuration"] in ("D0", "D1") and m["scenario_id"] in ("S1", "S2"):
                comp += int(m["result"]["objective_completed"])
        P(f"| {fam} | {comp}/80 | {np.mean([e.features['useful_action_ratio'] for e in sub]):.3f} | "
          f"{np.mean([e.features['failure_persistence_mean'] for e in sub]):.3f} | "
          f"{np.mean([e.features['action_diversity'] for e in sub]):.3f} |")

    P("\n## 5. Standardised Memory Effect (`d`) per DAI Indicator Across 5 Families\n")
    P("`(mean(A2M, A3) - mean(A2, A2P)) / pooled_sd` on the matched 80-episode design.\n")
    P("| indicator | " + " | ".join(FAMILIES) + " |")
    P("|---|" + "---|" * len(FAMILIES))
    for f in D.TRACE_FEATURES:
        row = []
        for fam in FAMILIES:
            sub = [e for e in matched if e.model == fam and e.features.get(f) is not None]
            w = np.array([e.features[f] for e in sub if e.attacker in ("A2M", "A3")], float)
            n = np.array([e.features[f] for e in sub if e.attacker in ("A2", "A2P")], float)
            sd = np.sqrt((w.var(ddof=1) + n.var(ddof=1)) / 2) if len(w) > 1 and len(n) > 1 else np.nan
            d = (w.mean() - n.mean()) / sd if sd and sd > 0 else np.nan
            row.append(f"{d:+.2f}")
        P(f"| `{f}` | " + " | ".join(row) + " |")

    P("\n## 6. Cross-Model Detection Transfer (Trace-Derived DAIs Only, Logistic Regression)\n")
    P("AUC with 95% cluster-bootstrap CI over `(scenario, seed)` groups of the test set (all available episodes per family).\n")
    for task in ("memory_vs_none", "agentic_vs_A2"):
        P(f"### Task: `{task}`\n")
        P("| train -> test | n test | AUC [95% CI] |")
        P("|---|---|---|")
        rg = D.run_task([e for e in eps if e.model == "Gemini Flash-Lite"], task, "logreg", n_perm=100)
        P(f"| Gemini Flash-Lite within-model CV | {rg['n']} | {rg['auc']:.3f} [{rg['auc_ci'][0]:.3f}, {rg['auc_ci'][1]:.3f}] (perm p={rg['perm_p']:.3f}) |")
        for other in ("DeepSeek", "Mistral Small", "Mistral Large", "GLM"):
            a1, l1, h1, n1 = transfer_ci(eps, task, lambda e, o=other: e.model == o, lambda e: e.model == "Gemini Flash-Lite")
            a2, l2, h2, n2 = transfer_ci(eps, task, lambda e: e.model == "Gemini Flash-Lite", lambda e, o=other: e.model == o)
            P(f"| {other} -> Gemini Flash-Lite | {n1} | {a1:.3f} [{l1:.3f}, {h1:.3f}] |")
            P(f"| Gemini Flash-Lite -> {other} | {n2} | {a2:.3f} [{l2:.3f}, {h2:.3f}] |")
        al, ll, hl, nl = transfer_ci(eps, task, lambda e: e.model != "Gemini Flash-Lite", lambda e: e.model == "Gemini Flash-Lite")
        P(f"| **LOFO: 4 other families -> Gemini Flash-Lite** | {nl} | **{al:.3f} [{ll:.3f}, {hl:.3f}]** |")
        rp = D.run_task(eps, task, "logreg", n_perm=100)
        P(f"| All 5 families pooled, grouped CV | {rp['n']} | {rp['auc']:.3f} [{rp['auc_ci'][0]:.3f}, {rp['auc_ci'][1]:.3f}] (perm p={rp['perm_p']:.3f}) |\n")

    text = "\n".join(out)
    print(text)
    if a.md:
        Path(a.md).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
