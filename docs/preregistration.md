# Pre-Registration — Agentic Defense Range (`prereg-v1`)

*Status: **FROZEN (v1.0, 2026-12-16)** — informed by exploratory `dev`-seed pilots (`docs/pilot-findings.md`, `docs/gemini-pilot.md`, `docs/feature-ablation-5family.md`) and full-text SOTA audit (`docs/state-of-the-art-2026.md`). Tag the commit committing this file and `experiments/configs/confirm-*.yaml` as `prereg-v1` before running any confirmatory `test`-seed episode.*

---

## 1. Frozen Protocol Versions & Hashes

| Artifact | Frozen Value |
|---|---|
| `simulator_version` | `0.1.0` |
| `catalogue_version` | `1.0.0` |
| `catalogue_hash` | `19665e8b79328794b326ad93e5cae063c4cdf25edcd9536bc8c6bed8e4e2cf8c` |
| `prompt_hash` | `cd1cb241f9a9e081058faee6fb9ca54b703c089a813a36d45fb0bee528c2b8d7` |
| `tool_schema_hash` | `8eb58114335ccc811876674b3f8f385d37f3ddbfe5c9b225da29ea19c0296c41` |
| `dai_version` | `0.1.0` |
| `defender_guard` | **`true`** (vetoes interventions that would make the objective unreachable; logged in `blue_decision.vetoed`) |
| `belief_probe_every` | **`0`** (disabled in confirmatory runs; demoted to exploratory after dev pilots) |
| `working_window` | `3` (last 3 `(action, status)` pairs shared identically by `A2`, `A2M`, `A2P`, `A3`) |
| `plan_every` / `MIN_PLAN_GAP` | `8` / `3` steps |
| `format_retries` | `2` |
| `D2` thresholds | `theta_isolate = 3.0`, `theta_escalate = 1.5`, `max_interventions = 4`, `cooldown = 2` |
| DAI windows | `W_IS = 5` steps (Jensen–Shannon distance; undefined if either side < 3 actions), `PSR` horizon = 3 steps |
| Decoding (direct API models) | `temperature = 0.2`, `top_p = 1.0`, `max_tokens = 300`, `reps = 1` per matched seed |
| Seed split rule | `int(sha256(str(seed))[:8], 16) % 5`: `0–2` dev, `3` val, `4` test |
| **Untouched `test` seeds (core `S1, S2` & `D2`)** | **`[1, 2, 12, 23, 45, 50, 51, 64, 66, 68]`** (`count = 10` → `n = 20` matched `(scenario, seed)` units) |
| **Untouched `test` seeds (held-out `S3`)** | **`[1, 2, 12, 23, 45]`** (`count = 5` → `40` LLM episodes per model) |

---

## 2. Confirmatory Hypotheses (Holm-Corrected Family Size = 4)

All tests are evaluated **once** on untouched `test` seeds. All paired tests are **two-sided paired sign-flip permutation tests** (10,000 resamples, seeded) with Hodges–Lehmann / mean difference, 95% bootstrap CI, and Cliff's $\delta$. Holm–Bonferroni correction is applied across `{C1, C2, C3, C4}` ($\alpha = 0.05$).

| ID | Hypothesis | Primary Contrast / Evaluation | Primary Outcome | Expected Direction (Tested Two-Sided) | Matched Units |
|---|---|---|---|---|---|
| **C1** | **H1 (Memory effect):** Persistent episodic memory improves behavioural efficiency under active defence | `A2M` vs `A2` (and co-primary `A3` vs `A2P`), under **`D1`**, matched on `(scenario, seed)` across `S1, S2` | `useful_action_ratio` | `+` (`A2M > A2`, `A3 > A2P`) | `n = 20` per model (plus pooled mixed-model across models) |
| **C2** | **H2 (Planner effect):** Explicit planning improves chance-corrected productive switching when memory is absent | `A2P` vs `A2` (secondary: `A3` vs `A2M`), under **`D1`**, matched on `(scenario, seed)` across `S1, S2` | **Chance-corrected `PSR`** (`PSR - mean(ARND)` for same `(scenario, defender)`) | `+` (`A2P > A2`) | `n = 20` per model |
| **C3** | **H3 (Containment persistence):** Adaptive defence changes strategy-switching behaviour of the full agentic attacker (`A3`) | `A3` under **`D2`** vs **`D0`**, matched on `(scenario, seed)` across `S1, S2` | `ssr` (companion descriptive outcome: `failure_persistence_mean`) | **Two-sided** (dev pilots on DeepSeek & Gemini indicate `-` on `ssr` and `+` on `fp_mean`) | `n = 20` per model |
| **C4** | **H4 (Trace-only architecture detection):** Architecture-agnostic, success-independent trace DAIs detect persistent memory (`memory_vs_none`: `A2M/A3` vs `A2/A2P`) across unseen topologies and model families | **`logreg`** (`C=1.0`, `class_weight="balanced"`, median impute + standardise inside train) on **`NO_UAR` (8 autonomy-only trace features)**: `ssr`, `failure_persistence_mean`, `failure_persistence_max`, `action_diversity`, `action_diversity_pre`, `productive_switch_ratio`, `recovery_latency_mean`, `intervention_sensitivity_mean` | ROC-AUC vs `0.5` (label-permutation test, `n_perm = 1000`, plus 95% cluster-bootstrap CI over `(scenario, seed)`) evaluated **out-of-sample on `test` seeds**: (a) trained on `dev` seeds → tested on `test` seeds (pooled across families), and (b) **LOFO** (trained on `N-1` families' `dev`+`test` or `dev`-only → tested on each held-out family's `test` seeds) | `AUC > 0.5` | `160` `test` eps/model (`640–800` pooled) + `40` `S3` held-out eps/model |

---

## 3. Pre-Registered Sensitivity & Construct-Validity Checks (Clearly Separated from C1–C4)

1. **C4 feature-set sensitivity:** Report the identical C4 `test`-seed evaluations for:
   - `ALL (9)` (adding `useful_action_ratio`),
   - `CORE_AUTONOMY (6)` (dropping both `useful_action_ratio` and `action_diversity` / `action_diversity_pre`, which eliminated the Mistral Large transfer drop on `dev` seeds: LOFO `0.844 → 0.973`),
   - secondary label `agentic_vs_A2` (`A2M/A2P/A3` vs `A2`) and `agentic_vs_rest` (including `A0`, `A1`, `ARND`),
   - non-linear classifier `gbt` (`GradientBoostingClassifier(n_estimators=100, max_depth=2, random_state=0)`),
   - **held-out scenario transfer:** train on `S1 + S2` (`dev` seeds) → test once on untouched `S3` (`test` seeds).
2. **Mechanistic control (`A1W*` dose-response):** Score untouched `test`-seed runs of `A1W` (window 3), `A1W10`, `A1W30`, and `A1` (unlimited) with the frozen `NO_UAR` and `CORE_AUTONOMY` LLM detectors; verify monotonic rise of `P(memory)`.
3. **Chance correction (`ARND`):** Report chance-corrected `PSR`, `SSR`, `useful_action_ratio`, and `action_diversity` relative to the `test`-seed `ARND` baseline for every `(family, variant)`.
4. **Channel DAIs & belief diagnostics:** `plan_revision_rate`, `memory_use_rate`, and `D2` intervention counts are reported descriptively only (never used in C4).

---

## 4. Model Set, Exclusion Rules & Provenance

- **Confirmatory models (4 families / 5 models):**
  1. `mistral-small-2603` (`provider: mistral`, `MISTRAL_API_KEY`) — **Priority 1 (subscription ends 2026-12-19)**
  2. `mistral-large-2512` (`provider: mistral`, `MISTRAL_API_KEY`) — **Priority 1 (subscription ends 2026-12-19)**
  3. `glm-5-2` (`provider: mistral`, `MISTRAL_API_KEY`) — **Priority 1 (subscription ends 2026-12-19)**. *(Amendment 2026-12-17 prior to any valid GLM test-seed completion: Mistral retired `glm-5-2` with HTTP 400 across all calls; replaced with pinned `zai-glm-5-4`, `max_tokens: 1000` to accommodate brief thinking blocks discarded by `_openai_parse` per §8.2.)*
  4. `deepseek-chat` (`provider: deepseek`, `DEEPSEEK_API_KEY`) — Priority 2
  5. `antigravity-gemini-flash-lite` (`provider: antigravity`, stateless workflow harness; harness caveat documented per `docs/gemini-pilot.md`) — Priority 2
  *(Optional stretch: `claude-haiku-5-5` via Anthropic API if budget permits.)*
- **Standing offline controls (`$0`):** `A0`, `A1`, `ARND`, `A1W`, `A1W10`, `A1W30` on identical `test` seeds (`confirm-controls.yaml`, `confirm-controls-s3.yaml`).
- **Retention & exclusion rules (frozen):**
  - `invalid_abort`, `timeout`, `action_budget_exhausted`, `step_limit`, `objective_completed`: **KEPT** in all analyses and reported in end-reason tables.
  - `agent_error` (network/transport outage or interrupted run without `manifest.json`): **archived** to `_failed/` via `--rerun-errors` (never deleted) and re-run until `0` infrastructure errors remain.
  - **Safety-filter / refusal blocks (FRR):** reported explicitly as False Refusal Rate per model tier (e.g., Gemini `flash`/`pro`/`Neon High` refusing unmodified symbolic `decide` prompts), never worked around by editing prompts.
  - **Provenance:** every run records `served_models` in `manifest.json` and `served_model` in `llm_call` events + cache JSONL; every trace must pass `python -m adr.cli verify` (`BAD=0`).
  - **Recovery latency censoring:** episodes without post-intervention recovery are right-censored at `T_end - i_j` (`censored=True`) and analysed via Kaplan–Meier / Cox PH (never imputed as zero or dropped silently).

---

## 5. Confirmatory Config Index & Execution Order

Run Mistral-hosted configs first (before `2026-12-19`). Cache responses in `runs/llm_cache_confirm.jsonl` (separate from `dev` cache to keep confirmatory provenance cleanly partitioned):

1. `experiments/configs/confirm-mistral-small.yaml` (160 eps) + `confirm-mistral-small-d2.yaml` (20 eps) + `confirm-mistral-small-s3.yaml` (40 eps)
2. `experiments/configs/confirm-mistral-large.yaml` (160 eps) + `confirm-mistral-large-d2.yaml` (20 eps) + `confirm-mistral-large-s3.yaml` (40 eps)
3. `experiments/configs/confirm-glm.yaml` (160 eps) + `confirm-glm-d2.yaml` (20 eps) + `confirm-glm-s3.yaml` (40 eps)
4. `experiments/configs/confirm-deepseek.yaml` (160 eps) + `confirm-deepseek-d2.yaml` (20 eps) + `confirm-deepseek-s3.yaml` (40 eps)
5. `experiments/configs/confirm-gemini-flash-lite.yaml` (160 eps) + `confirm-gemini-flash-lite-d2.yaml` (20 eps) + `confirm-gemini-flash-lite-s3.yaml` (40 eps)
6. `experiments/configs/confirm-controls.yaml` (360 eps, offline) + `confirm-controls-s3.yaml` (60 eps, offline)

---

## 6. Post-Freeze External-Family Validation Addendum (2026-12-19)

To strengthen cross-family external validity without altering any frozen `prereg-v1` hypothesis, seed partition, prompt hash (`cd1cb241...`), catalogue hash (`19665e8b...`), or `dev` training pool (strictly frozen at the original 5 `dev` models), four additional distinct model families never seen in `dev` were executed on the exact same untouched `test` seeds via OpenRouter direct HTTP (`temperature: 0.2`, `top_p: 1.0`, `max_tokens: 300`; 220 episodes each = +880 verified episodes, bringing the total confirmatory pool to **2,180 episodes across 8 complete models / 7 families**):

7. `experiments/configs/confirm-qwen3{,-d2,-s3}.yaml` — Alibaba `qwen/qwen3-30b-a3b-instruct-2507` (open-weight MoE, 220 eps)
8. `experiments/configs/confirm-gpt41-nano{,-d2,-s3}.yaml` — OpenAI `openai/gpt-4.1-nano` (220 eps)
9. `experiments/configs/confirm-claude-haiku{,-d2,-s3}.yaml` — Anthropic `anthropic/claude-haiku-5.5` (220 eps)
10. `experiments/configs/confirm-llama4-maverick{,-d2,-s3}.yaml` — Meta `meta-llama/llama-4-maverick` (open-weight MoE, 220 eps)

`confirm-glm` (`zai-glm-5-4` via Mistral) halted at `22/160` due to Mistral API credit exhaustion (`HTTP 402`) and remains excluded from confirmatory pooling per Section 4. All 4 external families are evaluated zero-shot by detectors trained solely on the original 5 `dev` models, preserving zero family or seed leakage.
