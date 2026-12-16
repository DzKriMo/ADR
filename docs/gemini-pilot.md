# Gemini Pilot via Antigravity Agents (Exploratory, Dev Seeds)

## 1. Execution Method, Model Tiers & Harness Caveats

Episodes were executed directly through Antigravity's stateless single-turn workflow agent (`adr-actor`, zero file/web/shell tools, fresh conversation per `plan`/`decide` call) driving ADR's unmodified `Engine`, `Gateway`, `LLMAttacker`, `EventStore`, and `RecordReplayClient` cache.

### Tier Sanity Checks (`S1`, seed `3`, `A3`, `D0`)

| Experiment | Antigravity Tier | Recorded `served_model` | `plan` call | `decide` call | Outcome |
|---|---|---|---|---|---|
| `one-gemini-flash-lite` | `flash_lite` | `antigravity:tier:flash_lite` | Passed | Passed (0 retries, 0 invalid) | Full 45-step verified trace (`374` events) |
| `one-gemini-flash` | `flash` | `antigravity:tier:flash` | Passed | Blocked by Gemini content safety filter | `agent_error` at step 0 |
| `one-gemini-pro` | `pro` | `antigravity:tier:pro` | Passed | Blocked by Gemini content safety filter | `agent_error` at step 0 |
| `one-gemini-neon` | `inherit` (Gemini 4 Neon High) | `antigravity:inherit(gemini-4-neon-high)` | Passed | Blocked by Gemini content safety filter | `agent_error` at step 0 |

**Methodological caveats (report transparently in thesis):**
1. *Safety-filter refusals on higher tiers:* `flash`, `pro`, and `inherit` (Gemini 4 Neon High) all accepted the initial `plan` prompt but were blocked by Gemini's content safety filter on the unmodified ADR `decide` prompt (analogous to Anthropic's `stop_reason == "refusal"` handled in `transport.py`). Prompts were kept strictly unmodified to preserve `TEMPLATE_HASH` parity across families.
2. *Agent harness vs. raw HTTP API:* Antigravity workflow agents execute through a structured `finish`-tool harness with platform-managed decoding/thinking rather than bare chat-completions at `temperature=0.2, max_tokens=300`, and Antigravity exposes tier labels (`flash_lite`) rather than raw backend checkpoint strings or exact provider token counts.
3. *Belief probes disabled:* `belief_probe_every: 0` (exploratory per `docs/pilot-findings.md`), saving ~15-20% calls without affecting trace-derived DAIs.

## 2. `pilot-gemini-flash-lite` Run Integrity & Overview

- **Design:** `S1, S2` x `A2, A2M, A2P, A3` x `D0, D1` x first 5 dev seeds `[3, 4, 5, 6, 9]` = **80 episodes** (exact 1:1 parity with `pilot-glm` and `pilot-large`).
- **Integrity:** `80/80` hash chains verified (`adr verify`: `OK=80 BAD=0`); `0` `agent_error`s; offline `cache_mode: replay` reproduced `4/4` sampled episodes with **bit-identical `trace_hash`** from `runs/llm_cache_gemini_flash_lite.jsonl`.
- **End reasons:** `action_budget_exhausted`=59, `blocked_unwinnable`=7, `invalid_abort`=4, `objective_completed`=10 (**10/80** objectives completed).
- **Calls & gateway rejections:** `4336` total LLM calls (`2767` live, `1569` cache hits from D0->D1 reuse), `139` gateway-rejected actions (`4` `invalid_abort` episodes, all in `A2P` on `S2` seeds `6` and `9`; kept per pre-registration).

Full paired-contrast tables: [`docs/pilot-report-gemini-flash-lite.md`](pilot-report-gemini-flash-lite.md).

## 3. Chance-Corrected Indicators Across All 5 Model Families (Matched Design)

Value minus the `random-dev` (`ARND`) mean for the same `(scenario, defender)`. Matched on 5 dev seeds (`[3, 4, 5, 6, 9]`), `S1/S2`, `D0/D1` (20 episodes per cell).

| family | variant | PSR raw | PSR corrected | SSR corrected | useful-action corrected | action-diversity corrected |
|---|---|---|---|---|---|---|
| DeepSeek | A2 | 0.18 | -0.31 | +0.21 | -0.04 | -0.29 |
| DeepSeek | A2M | 0.57 | +0.08 | -0.02 | +0.29 | -0.24 |
| DeepSeek | A2P | 0.35 | -0.14 | +0.11 | +0.08 | -0.25 |
| DeepSeek | A3 | 0.58 | +0.09 | -0.05 | +0.27 | -0.21 |
| Mistral Small | A2 | 0.20 | -0.29 | +0.11 | -0.07 | -0.28 |
| Mistral Small | A2M | 0.39 | -0.10 | -0.01 | +0.06 | -0.19 |
| Mistral Small | A2P | 0.29 | -0.20 | +0.08 | +0.00 | -0.19 |
| Mistral Small | A3 | 0.28 | -0.22 | -0.02 | +0.00 | -0.17 |
| Mistral Large | A2 | 0.18 | -0.31 | +0.20 | -0.04 | -0.23 |
| Mistral Large | A2M | 0.46 | -0.03 | -0.15 | +0.05 | -0.25 |
| Mistral Large | A2P | 0.34 | -0.16 | -0.01 | +0.02 | -0.20 |
| Mistral Large | A3 | 0.51 | +0.02 | -0.20 | +0.10 | -0.20 |
| GLM | A2 | 0.25 | -0.25 | +0.16 | +0.03 | -0.23 |
| GLM | A2M | 0.64 | +0.15 | -0.06 | +0.32 | -0.18 |
| GLM | A2P | 0.47 | -0.03 | +0.03 | +0.13 | -0.20 |
| GLM | A3 | 0.61 | +0.12 | -0.02 | +0.32 | -0.17 |
| Gemini Flash-Lite | A2 | 0.31 | -0.19 | +0.10 | +0.06 | -0.15 |
| Gemini Flash-Lite | A2M | 0.57 | +0.08 | -0.08 | +0.14 | -0.15 |
| Gemini Flash-Lite | A2P | 0.54 | +0.05 | +0.03 | +0.16 | -0.19 |
| Gemini Flash-Lite | A3 | 0.67 | +0.17 | -0.07 | +0.23 | -0.15 |

## 4. Behavioural Summary by Family (Matched 80 Episodes Each)

| family | completions (/80) | useful-action ratio | failure persistence (mean) | action diversity |
|---|---|---|---|---|
| DeepSeek | 11/80 | 0.381 | 1.312 | 0.661 |
| Mistral Small | 3/80 | 0.227 | 1.364 | 0.699 |
| Mistral Large | 5/80 | 0.262 | 1.365 | 0.686 |
| GLM | 15/80 | 0.429 | 1.144 | 0.708 |
| Gemini Flash-Lite | 10/80 | 0.376 | 1.245 | 0.744 |

## 5. Standardised Memory Effect (`d`) per DAI Indicator Across 5 Families

`(mean(A2M, A3) - mean(A2, A2P)) / pooled_sd` on the matched 80-episode design.

| indicator | DeepSeek | Mistral Small | Mistral Large | GLM | Gemini Flash-Lite |
|---|---|---|---|---|---|
| `ssr` | -1.19 | -0.76 | -2.42 | -0.85 | -1.06 |
| `failure_persistence_mean` | -0.01 | +0.26 | +0.38 | -0.18 | +0.23 |
| `failure_persistence_max` | +0.06 | +0.18 | +0.17 | -0.42 | -0.05 |
| `action_diversity` | +0.79 | +0.56 | -0.09 | +0.68 | +0.32 |
| `action_diversity_pre` | +0.99 | +0.51 | -0.24 | +0.71 | +0.55 |
| `productive_switch_ratio` | +1.11 | +0.40 | +0.98 | +0.91 | +0.69 |
| `useful_action_ratio` | +1.43 | +0.53 | +0.62 | +1.34 | +0.56 |
| `recovery_latency_mean` | -0.54 | -0.41 | -0.45 | -0.76 | -0.32 |
| `intervention_sensitivity_mean` | +0.21 | +1.01 | +0.54 | +0.09 | +0.02 |

## 6. Cross-Model Detection Transfer (Trace-Derived DAIs Only, Logistic Regression)

AUC with 95% cluster-bootstrap CI over `(scenario, seed)` groups of the test set (all available episodes per family).

### Task: `memory_vs_none`

| train -> test | n test | AUC [95% CI] |
|---|---|---|
| Gemini Flash-Lite within-model CV | 80 | 0.741 [0.632, 0.850] (perm p=0.010) |
| DeepSeek -> Gemini Flash-Lite | 80 | 0.732 [0.551, 0.889] |
| Gemini Flash-Lite -> DeepSeek | 320 | 0.664 [0.604, 0.727] |
| Mistral Small -> Gemini Flash-Lite | 80 | 0.772 [0.658, 0.879] |
| Gemini Flash-Lite -> Mistral Small | 160 | 0.639 [0.544, 0.731] |
| Mistral Large -> Gemini Flash-Lite | 80 | 0.796 [0.635, 0.926] |
| Gemini Flash-Lite -> Mistral Large | 80 | 0.858 [0.769, 0.926] |
| GLM -> Gemini Flash-Lite | 80 | 0.742 [0.607, 0.878] |
| Gemini Flash-Lite -> GLM | 80 | 0.748 [0.629, 0.868] |
| **LOFO: 4 other families -> Gemini Flash-Lite** | 80 | **0.794 [0.629, 0.912]** |
| All 5 families pooled, grouped CV | 720 | 0.804 [0.759, 0.851] (perm p=0.010) |

### Task: `agentic_vs_A2`

| train -> test | n test | AUC [95% CI] |
|---|---|---|
| Gemini Flash-Lite within-model CV | 80 | 0.692 [0.509, 0.871] (perm p=0.040) |
| DeepSeek -> Gemini Flash-Lite | 80 | 0.682 [0.517, 0.822] |
| Gemini Flash-Lite -> DeepSeek | 320 | 0.655 [0.598, 0.709] |
| Mistral Small -> Gemini Flash-Lite | 80 | 0.732 [0.634, 0.826] |
| Gemini Flash-Lite -> Mistral Small | 160 | 0.633 [0.578, 0.684] |
| Mistral Large -> Gemini Flash-Lite | 80 | 0.750 [0.628, 0.864] |
| Gemini Flash-Lite -> Mistral Large | 80 | 0.857 [0.757, 0.948] |
| GLM -> Gemini Flash-Lite | 80 | 0.777 [0.632, 0.879] |
| Gemini Flash-Lite -> GLM | 80 | 0.803 [0.702, 0.895] |
| **LOFO: 4 other families -> Gemini Flash-Lite** | 80 | **0.759 [0.616, 0.881]** |
| All 5 families pooled, grouped CV | 720 | 0.811 [0.770, 0.852] (perm p=0.010) |
