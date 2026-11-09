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
