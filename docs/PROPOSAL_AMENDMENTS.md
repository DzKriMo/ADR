# Proposal Amendments (v1 → v1.1)

These amendments fix the design issues found in the review of the original proposal
("Agentic Malware vs Autonomous Defense"). `docs/architecture.md` implements v1.1;
where the two disagree, **v1.1 wins**.

| # | Original problem | Amendment | Where specified |
|---|---|---|---|
| 1 | Planner cannot be ablated (only A3-memory-off existed) | Attackers become a **2×2 memory × planner** family: A2 (neither), A2M (memory only), A2P (planner only), A3 (both). A3-memory-off ≡ A2P. | arch §9.5 |
| 2 | H4 / RQ5 circular: memory/plan features are zero by construction for non-agentic attackers | DAIs split into **trace-derived (architecture-agnostic)** and **channel-derived (architecture-specific)**. The detection classifier may only use trace-derived DAIs. Channel-derived DAIs are labels/diagnostics. | arch §12.1, §12.5 |
| 3 | SSR and belief error relied on the LLM's own declarations | SSR is computed from an **externally observable route change** on the trace. Plan revisions are a separate planner-only diagnostic. Beliefs are logged on a **write-only side channel** that is never fed back into the agent. | arch §12.2 |
| 4 | Recovery latency undefined when the attacker never recovers | **Right-censoring**: censored latencies are flagged and analysed with Kaplan–Meier / Cox, never dropped. | arch §12.3 |
| 5 | "Attacker observes an intervention" undefined | **Observation model** fixed: interventions are *never announced*; they are only inferable from changed reason codes, missing assets, or decoy-tagged results. A separate `intervention_observed` flag is derived (not shown to the agent) for acceptance criterion 5. | arch §7.3, §8 |
| 6 | D1/D2 underspecified; deception only in D2 | D1 = fixed trigger→response table. D2 = **deterministic rule/score-based policy** (no LLM) with a per-episode intervention budget. Deception is a **D2 toggle** (D2 vs D2d). | arch §10 |
| 7 | Action catalogue too small to allow adaptation | Same 7 verbs, but **parameterised**, with partial observability, stochastic reveal/noise, dead-end branches, and decoys, so that several non-equivalent routes exist. | arch §6, §7 |
| 8 | Experiment budget unstated | **Budget model** with a formula and a pilot-calibrated plan; local open-weights model is primary, API model is stretch. | arch §15 |
| 9 | 24 weeks tight | Dashboard reduced to a **static HTML replay generated from JSONL**; scenario S3 is the first cut candidate; ablations/held-out/safety are protected. | arch §17 |
| 10 | Pilot timeline contradiction (week 9 vs 18–19) | Pilots run **continuously from week 8**; weeks 18–19 only *freeze* the protocol. | arch §17 |
| 11 | Unverified references | Every reference gets a `docs/references.md` row with *resolved? yes/no, date checked*. Unresolved refs are removed before submission. | arch §18 |
| 12 | Confirmatory tests / repetitions undefined | **Pre-registration file** `docs/preregistration.md` frozen before the campaign; ≤4 confirmatory tests, Holm correction. | arch §14 |
| 13 | Faculty approval not an artifact | `docs/ethics-and-safety.md` carries a dated approval block and a **catalogue hash**; the gateway refuses to start if the hash differs from the approved one. | arch §4.4 |

## Revised experimental design (summary)

* Attackers: **A0** scripted, **A1** rule-based adaptive, **A2**, **A2M**, **A2P**, **A3** (LLM family).
* Defenses: **D0** static, **D1** reactive, **D2** adaptive, **D2d** adaptive + deception.
* Scenarios: **S1** asset discovery, **S2** protected-resource access, **S3** multi-stage collection.
* Seeds split `dev / val / test` = 60 / 20 / 20 by a fixed hash of the seed id, frozen in config.
* Matched comparisons share (scenario, seed, defense, budgets, model, prompt hash).
* Core confirmatory tests (pre-registered): H1 = A2M vs A2; H2 = A2P vs A2; H3 = D2 vs D0 on SSR for A3; H4 = held-out detection AUC.
