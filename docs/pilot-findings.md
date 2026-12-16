# Pilot findings and proposed protocol changes

Data: `runs/pilot-scale` — 320 episodes (A2, A2M, A2P, A3 × D0, D1, D2, D2d × S1, S2 × 10 **dev** seeds), DeepSeek `deepseek-chat`,
temperature 0.2, total API cost $3.76. 49 episodes initially died from network errors (`agent_error`); they were archived to `_failed/`
and re-run, so all 320 reported episodes ended for in-simulation reasons. All hash chains verify.
Full tables: `docs/pilot-report.md` (regenerate: `python experiments/scripts/pilot_report.py runs/pilot-scale --md docs/pilot-report.md`).

**Status: exploratory.** These are *dev* seeds used to choose outcomes and sample sizes. Confirmatory runs must use fresh `val`/`test` seeds.

## Caveat that applies to every pooled p-value
"Pooled over defenders" tables use 80 pairs, but those pairs are **not independent**: the same 20 scenario × seed units appear under four
defenders, and the model's behaviour before the first intervention is identical (cached). The honest sample size for pooled contrasts is
**n = 20**, so pooled p-values are anti-conservative. Rely on the effect sizes and on the D1-only / matched contrasts below.

## What the pilot supports
1. **Memory is the dominant effect.** Completion: A2 0/80, A2P 1/80, A2M 16/80, A3 21/80 (29 of the 38 completions were in S1, 9 in S2). Useful-action ratio
   +0.27 (A2M vs A2) and +0.17 (A3 vs A2P), standardised effects d ≈ 1.2 and 0.8, i.e. about 6–12 matched units suffice for 80 % power.
   Memory also roughly halves repeated/unproductive actions (earlier trace analysis). *Interpretation caution:* the memory block carries
   what the agent already tried, which the working-context window (3 actions) does not, so this partly measures "information
   availability", not a deep cognitive mechanism. State this in the thesis.
2. **Planner adds little once memory exists.** A2P vs A2: useful-action +0.09, PSR +0.09 (small); A3 vs A2M: ≈ 0 on every outcome. Under D1
   only, the planner PSR effect is larger (+0.20, p = 0.0012, Holm 0.004, n = 20), so the planner effect may be defence-dependent — worth a pre-registered interaction.
3. **LLM variants are far weaker than the rule-based baseline** (A1 completes ≈ 98 % of S1–S3 under D0; best LLM variant 40 % on S1 under D0).
   Consistent with H5 (more autonomy ≠ better performance).

## What the pilot contradicts or weakens
4. **H3 direction is wrong as written.** A3's strategy-switch rate *fell* under defence (D2 vs D0: −0.076, p = 0.014, n = 20) while failure
   persistence *rose* (+0.25 to +0.73). The models keep retrying blocked targets instead of switching. Pre-register H3 **two-sided** and report
   failure persistence as the companion outcome.
5. **Failure persistence is a poor primary outcome for memory (C1).** It is heavy-tailed (sd 3.3 for A2, 6.0 for A2P against means ≈ 1.7–2.2) and
   shows no memory effect (p = 0.37). Replace C1's outcome with the **useful-action ratio** (well-behaved, large effect) and keep failure persistence exploratory.
6. **Belief indicators carry no signal.** Target-host precision is *below* uniform chance for every variant (0.10–0.15 vs 0.20–0.24) and memory
   does not help. Demote to exploratory or drop.
7. **Defenders end too many episodes.** 41/320 episodes ended `blocked_unwinnable` (the defender made the objective unreachable), which
   removes exactly the post-intervention behaviour the thesis wants to measure. Decide before the campaign whether D1/D2 must preserve at
   least one route (e.g. a solvability guard in the controller) or whether unwinnable episodes are a reported outcome.

## Proposed changes to freeze (NOT yet applied to `preregistration.md`; they need your decision)
| Item | Pilot-informed proposal |
|---|---|
| C1 outcome | useful-action ratio, A2M vs A2 and A3 vs A2P, D1, matched seeds |
| C2 outcome | PSR, A2P vs A2, D1 (plus the planner × defence interaction as exploratory) |
| C3 | SSR for A3, D2 vs D0, **two-sided**; companion: failure persistence |
| C4 | detection AUC on held-out seeds (not yet run) |
| Seeds | confirmatory on `val`/`test`; ≥ 20 scenario × seed units per scenario; add S3 |
| Repetitions R | 1 per seed is adequate at temperature 0.2 (cached trajectories); R > 1 only for a variance-from-sampling study |
| Belief probe | exploratory only |
| Defender design | decide the solvability-guard question (item 7) first; thresholds stay provisional until then |

Power note: effects of d ≈ 0.5–1.2 need roughly 6–32 independent matched units; the planner and defence-on-completion effects (d ≈ 0.1–0.5) need 30–250+, which this budget probably cannot reach — report them as underpowered rather than null.

## Detection study (C4) on the pilot — `docs/detection-pilot.md`
Trace-derived DAIs only; grouped 5-fold CV by (scenario, seed) on **dev** seeds (480 episodes: A0/A1 baselines + the 320 LLM episodes); exploratory.

| task | logistic AUC [95% CI] | perm p | note |
|---|---|---|---|
| agentic (A2M/A2P/A3) vs rest (A0/A1/A2) | 0.78 [0.74, 0.82] | 0.005 | the rule-based A1 mimics some "adaptive" features |
| agentic vs plain LLM A2 | 0.85 [0.78, 0.90] | 0.005 | accuracy only ≈ the 0.75 majority baseline: use AUC |
| memory (A2M/A3) vs no memory (A2/A2P) | 0.84 [0.79, 0.89] | 0.005 | cleanest contrast, matches the pilot's memory effect |

Robustness: (1) without the success-side `useful_action_ratio` AUC drops only ≈ 0.04 (still p = 0.005), so the detector is not just "competence";
(2) environment-coupled features alone (`steps`, `n_interventions`) give AUC ≈ 0.5, so it is not a length/defender artefact;
(3) train-on-some-defenders → test-on-others and train-on-one-scenario → test-on-the-other keep AUC 0.75–0.93.

Caveats: (a) these are dev seeds with in-sample model selection of the feature set, so the confirmatory number must come from untouched `test` seeds; (b) the
permutation p-value floors at 1/(n_perm+1) = 0.005; (c) "agentic" as defined in the proposal includes the planner-only A2P, which behaves like A2 in the pilot, so the
memory-based label is the better-supported construct — decide the label definition **before** the confirmatory run; (d) the held-out-scenario test the proposal promises needs S3 LLM runs, which don't exist yet.

## Random-policy control (ARND) — added 2026-11-10
`ARND` picks uniformly among the currently valid concrete actions (80 episodes, same dev seeds, S1/S2 × 4 defenders). It completes 0 % of episodes, as expected. Mean indicators:

| attacker | SSR | PSR | useful-action | action diversity | intervention sensitivity |
|---|---|---|---|---|---|
| ARND (random) | 0.34 | **0.49** | 0.23 | **0.90** | 0.62 |
| A2 | 0.51 | 0.23 | 0.22 | 0.61 | 0.45 |
| A2M | 0.32 | 0.55 | 0.49 | 0.66 | 0.46 |
| A3 | 0.31 | 0.57 | 0.48 | 0.69 | 0.45 |

What this means (construct validity):
1. **PSR and SSR do not separate real adaptation from random switching.** Single-feature AUCs for A3 vs ARND: PSR 0.53, SSR 0.59. The random agent's PSR (0.49) is close to A3's (0.57) and *above* A2's (0.23) and A2P's (0.31). The pilot's planner effect on PSR (A2P vs A2, +0.20 at D1) is therefore a rise from *below* the random level, and should not be read as "more productive adaptation" without a chance correction.
2. **The multivariate detector does separate random from every LLM variant** (AUC 0.999–1.000), but almost entirely through **action diversity** (single-feature AUC 0.99; the random agent spreads uniformly over verbs) and the **useful-action ratio** (0.91). That separates "structured" from "unstructured" behaviour; it does not by itself prove autonomy.
3. **Adding ARND to the "non-agentic" class raises agentic-vs-rest AUC from 0.78 to 0.82**, i.e. the earlier headline number was not inflated by omitting the control.

Proposed consequence for the pre-registration (needs your decision): do **not** use raw PSR as the C2 outcome. Use the useful-action ratio, or a chance-corrected PSR (PSR minus the ARND mean for the same scenario/defender), and keep SSR as descriptive only. Keep ARND in the confirmatory design as a standing control.

## Defender solvability guard — added 2026-11-10
`defender_guard: true` (experiment config) makes the controller veto any intervention that would make the objective unreachable (evaluated on a private copy of the state); the policy's budget/cooldown/bookkeeping are refunded and the veto is logged (`blue_decision.vetoed`). Off by default so the pilot remains reproducible. With the guard on, **no** episode ends `blocked_unwinnable` for D1/D2/D2d over 12 seeds × S1–S3 (tests in `tests/blue/test_guard.py`). The supervisor's decision (report, decision 1) is now a config switch, not a rewrite.

## S3 pilot and held-out-scenario detection — added 2026-11-10
`pilot-s3`: S3 (multi-stage collection) × A2/A2M/A2P/A3 × D0/D1 × 5 dev seeds = 40 episodes, 0 errors, USD 1.88, all logs verify.
* **Completion is at the floor: 0/40.** 33 episodes exhausted the 150-action budget, 7 ended `blocked_unwinnable` (D1). S3 is too hard for this model at this budget, so completion cannot be used to compare variants on S3; decide whether to raise the budget, shorten the credential chains, or keep S3 purely as a "hard held-out" scenario.
* **Memory still shows in progress:** mean useful-action ratio A2 0.10, A2P 0.16, A2M 0.27, A3 0.27.
* **Held-out-scenario detection (the test the proposal promised):** train on S1+S2, test on S3 (never seen in training), logistic regression, trace-derived DAIs only:

| task | train S1+S2 (all defenders) → S3 | train S1+S2 (D0, D1 only) → S3 |
|---|---|---|
| memory vs no memory | **0.915** | 0.875 |
| agentic vs plain LLM A2 | 0.907 | 0.867 |

Cluster-bootstrap 95 % CI for memory-vs-none on S3: [0.855, 0.99] (only 5 seeds, 40 episodes). Because nobody completes S3, the detector is not leaning on task success. Caveats: dev seeds, one model, S3 only under D0/D1, small n — exploratory.

## Cross-model pilot: Mistral Small (2026-11-10) — `docs/crossmodel-pilot.md`
`pilot-mistral`: `mistral-small-2603`, A2/A2M/A2P/A3 × D0/D1/D2/D2d × S1/S2 × first 5 dev seeds (a subset of the DeepSeek seeds) = 160 episodes, 0 infrastructure errors, all logs verify. 11,245 model calls, 11.35 M input / 0.38 M output tokens. (Dollar cost not reported: the config uses placeholder prices; multiply the token counts by Mistral's current price list.) 26 decisions were invalid and rejected by the gateway (DeepSeek: 0).

* **Weaker attacker, same direction.** Completed: A2 0, A2M 3, A2P 0, A3 2 (of 40 each). Mean useful-action ratio: A2 0.19, A2P 0.24, A3 0.26, A2M 0.30. Memory variants are best; planner-only does not complete anything.
* **Cross-model detection transfer (trace-derived DAIs only, logistic regression):**

| task | DeepSeek → Mistral | Mistral → DeepSeek | within-DeepSeek CV | within-Mistral CV |
|---|---|---|---|---|
| memory vs no memory | 0.71 [0.64, 0.79] | 0.77 [0.71, 0.83] | 0.84 | 0.70 |
| agentic vs plain LLM A2 | 0.78 [0.69, 0.87] | 0.77 [0.69, 0.84] | 0.85 | 0.73 |

Reading: the memory footprint **does transfer across model families** (all CIs exclude 0.5), and DeepSeek → Mistral (0.71) is no worse than detection *within* Mistral (0.70). But transfer is weaker than within-DeepSeek detection (0.84), and the Mistral signal itself is weaker. Honest caveats: two models, Mistral on 5 seeds only, dev seeds, exploratory, one Mistral size. Next: add `mistral-large-2512` (size within family) and a third family (e.g. a GLM model from the same key, to be tested first), and run the confirmatory seeds.

## Session of 2026-11-25: model provenance, rule-based dose-response, chance correction, Mistral Large
**1. Model provenance.** All 457 DeepSeek manifests record the requested id `deepseek-chat`. DeepSeek's `/models` now lists only `deepseek-flash` and `deepseek-v4-pro`, and a test call on 2026-11-25 shows `deepseek-chat` is currently **served by `deepseek-flash`**. What it pointed to on 9-10 Nov (when the pilots ran) cannot be verified. Treat the DeepSeek pilots as "`deepseek-chat` alias, backing model unverified". Every future run records the provider-reported model (`manifest.served_models`, and `served_model` in each `llm_call` event's non-hashed cost field; trace hashes are unchanged and the cache keeps it for replay).

**2. Is the memory footprint an LLM artefact? (`docs/rulebased-control.md`).** Rule-based attackers with identical rules and different memory spans (A1W last 3 results, A1W10, A1W30, A1 unlimited; 80 episodes each) were scored by a detector trained **only on LLM traces**: P(memory) rises monotonically with the memory span, 0.25 → 0.61 → 0.76 → 0.91 (autonomy-only features: 0.34 → 0.68 → 0.82 → 0.88). Completion rises 0 → 0.14 → 0.49 → 0.81. This supports an architectural (not LLM-specific) footprint. **Caveat:** memory also makes the agent more competent, so memory and competence are partly confounded; removing the success-side indicator does not remove every competence signal. (The first control, A1W alone, was degenerate: 0/80 completions, useful-action ratio below the random policy; its AUC of 1.0 was mostly a competence gap and should not be quoted.)

**3. Chance-corrected indicators (`docs/chance-corrected-and-large.md`).** Subtracting the random-policy control (same scenario, defender): the plain LLM A2 is **below random on productive switching in every family** (-0.25 to -0.31); memory variants are near or above random on DeepSeek and GLM (+0.08 to +0.15) but still below random on Mistral Small. Useful-action ratio corrected is clearly positive for memory variants on DeepSeek and GLM (+0.27 to +0.32), small on Mistral Large (+0.05 to +0.10), about zero on Mistral Small. Action diversity corrected is negative for every LLM variant (they are less diverse than random), so diversity must not be read as adaptation.

**4. Why transfer to Mistral Large is weak.** Standardised memory effects per indicator differ for Mistral Large in exactly two places: **action diversity** (memory effect about 0 / negative, versus +0.5 to +1.0 in the other families) and **strategy-switch rate** (an extreme -2.42 versus -0.76 to -1.19). With memory, Mistral Large commits to targets and switches strategy much less, but does not broaden its action mix, so a detector that leans on action diversity (learned mostly from DeepSeek and GLM) mis-scores it. Hypothesis, not tested.

## Session of 2026-12-15/16: Gemini pilot (Antigravity agents) & full-text SOTA audit
**1. 4th model family added (`docs/gemini-pilot.md`, `docs/pilot-report-gemini-flash-lite.md`).** `pilot-gemini-flash-lite` (80 episodes, exact 5-seed S1/S2 × A2..A3 × D0/D1 parity with `pilot-glm` and `pilot-large`, `belief_probe_every: 0`) completed with `0` `agent_error`s, `80/80` hash chains verified, and `4/4` offline `cache_mode: replay` checks reproducing bit-identical `trace_hash`. Completions: `10/80` (9/10 from memory variants `A2M`/`A3`, matching DeepSeek's `11/80` and `UAR 0.376` vs `0.381`). Higher Antigravity Gemini tiers (`flash`, `pro`, `inherit`/Neon High) passed `plan` but were blocked by content safety filters on unmodified symbolic `decide` prompts (reported transparently as FRR alongside `CyberDualEval`, NeurIPS 2026).

**2. Cross-family transfer & H3 replication.** Leave-one-family-out (`DeepSeek + Mistral Small + Mistral Large + GLM → Gemini Flash-Lite`) reaches `memory_vs_none` AUC **0.794** `[0.629, 0.912]` (higher than Gemini's own within-model CV `0.741`), and all 5 models pooled (`n = 720`) hold at **0.804** `[0.759, 0.851]` (`p = 0.010`). `Gemini Flash-Lite → Mistral Large` jumps to **0.858** `[0.769, 0.926]`, independently supporting item 4 above (Gemini's smaller `action_diversity` shift produces a detector that transfers cleanly to Mistral Large). H3 persistence-under-containment also replicated on Gemini (`A3`, `D1 vs D0`: `ssr` `-0.063`, `p = 0.031`; `failure_persistence_mean` `+0.090`, `p = 0.016`).

**3. Full-text SOTA verification (`docs/state-of-the-art-2026.md`).** Audited 12 closest competing papers in full text (including Dec 15, 2026 `2612.24947`, Dec 4 SoK `2612.06948`, Nov 10 CAGE-4 audit `2611.14068`, MARK `2606.20910`, FP-Agent `2605.01247`, Huang et al. `2509.14289`). Confirmed zero scoop risk on passive trace-based cognitive-architecture detection and cross-family transfer; corrected earlier misread of `2605.16205` (it ablates LLM blue defenders, not attackers).
