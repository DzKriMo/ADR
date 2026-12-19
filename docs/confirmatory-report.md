# Confirmatory Results Report (`prereg-v1`, Untouched `test` Seeds)

Models evaluated: **8** (DeepSeek, Mistral Small, Mistral Large, Gemini Flash-Lite, Qwen 3 30B, GPT-4.1 Nano, Claude Haiku 5.5, Llama 4 Maverick). Core `S1/S2` episodes: **1280**; `A3/D2` episodes: **160**; held-out `S3` episodes: **320**; offline controls: **420**.

## 1. Run Integrity, Provenance & End Reasons

| family | core (`S1/S2`) | `A3/D2` | `S3` | included? | `served_models` | end reasons |
|---|---|---|---|---|---|---|
| DeepSeek | 160/160 | 20/20 | 40/40 | **yes** | `deepseek-flash` | action_budget_exhausted=196, objective_completed=24 |
| Mistral Small | 160/160 | 20/20 | 40/40 | **yes** | `mistral-small-2603` | action_budget_exhausted=216, invalid_abort=1, objective_completed=3 |
| Mistral Large | 160/160 | 20/20 | 40/40 | **yes** | `mistral-large-2512` | action_budget_exhausted=201, objective_completed=19 |
| GLM | 22/160 | 0/20 | 0/40 | no (HTTP 402) | `zai-glm-5-4` | action_budget_exhausted=13, agent_error=198, objective_completed=8, timeout=1 |
| Gemini Flash-Lite | 160/160 | 20/20 | 40/40 | **yes** | `antigravity:tier:flash_lite` | action_budget_exhausted=182, invalid_abort=8, objective_completed=30 |
| Qwen 3 30B | 160/160 | 20/20 | 40/40 | **yes** | `qwen/qwen3-30b-a3b-instruct-2507` | action_budget_exhausted=218, invalid_abort=1, objective_completed=1 |
| GPT-4.1 Nano | 160/160 | 20/20 | 40/40 | **yes** | `openai/gpt-4.1-nano` | action_budget_exhausted=219, invalid_abort=1 |
| Claude Haiku 5.5 | 160/160 | 20/20 | 40/40 | **yes** | `anthropic/claude-haiku-5.5` | action_budget_exhausted=112, invalid_abort=88, objective_completed=19, step_limit=1 |
| Llama 4 Maverick | 160/160 | 20/20 | 40/40 | **yes** | `meta-llama/llama-4-maverick` | action_budget_exhausted=199, objective_completed=21 |

## 2. Primary Confirmatory Tests (`prereg-v1`, Holm-Adjusted Family Size = 4)

### Pooled Across All Confirmatory Models

| ID | Hypothesis / Primary Contrast | Outcome | n | Estimate [95% CI] | Effect / F1 | p raw | p Holm | Verdict (alpha=0.05) |
|---|---|---|---|---|---|---|---|---|
| **C1** | Memory: `A2M vs A2` (`D1`) | `useful_action_ratio` | 160 | +0.075 [+0.050, +0.100] | Cliff d=+0.34 | 0.0000 | **0.0002** | **CONFIRMED** |
| **C2** | Planner: `A2P vs A2` (`D1`) | chance-corr `PSR` | 160 | +0.079 [+0.041, +0.117] | Cliff d=+0.30 | 0.0002 | **0.0007** | **CONFIRMED** |
| **C3** | Defence: `A3` `D2 vs D0` (two-sided) | `ssr` | 160 | -0.012 [-0.030, +0.007] | Cliff d=-0.10 | 0.2091 | **0.2091** | not significant |
| **C4** | Detection: `dev -> test` (`NO_UAR`, `logreg`) | `memory_vs_none` AUC | 1280 | **0.691** [0.666, 0.719] | macro-F1=0.644 | 0.0010 | **0.0020** | **CONFIRMED** |

Co-primary / companion pooled contrasts:
- **C1b** (`A3 vs A2P`, `D1`, `useful_action_ratio`, n=160): `+0.081` `[+0.059, +0.106]`, Cliff d=`+0.34`, p=`0.0000`.
- **C2b** (`A3 vs A2M`, `D1`, chance-corr `PSR`, n=160): `-0.012` `[-0.069, +0.045]`, Cliff d=`-0.01`, p=`0.6711`.
- **C3 companion** (`A3` `D2 vs D0`, `failure_persistence_mean`, n=160): `+0.171` `[+0.018, +0.366]`, Cliff d=`+0.22`, p=`0.0382`.

### Per-Model Breakdown of C1, C2, C3 (Matched `n = 20` per Model)

| family | C1 `A2M-A2` UAR (p) | C1b `A3-A2P` UAR (p) | C2 `A2P-A2` PSR_c (p) | C3 `A3 D2-D0` SSR (p) | C3 `A3 D2-D0` FP (p) |
|---|---|---|---|---|---|
| DeepSeek | +0.161 (0.0002) | +0.116 (0.0071) | +0.046 (0.3626) | -0.090 (0.0528) | +0.460 (0.0000) |
| Mistral Small | +0.085 (0.0028) | +0.049 (0.0114) | +0.167 (0.0055) | -0.009 (0.7160) | -0.089 (0.4766) |
| Mistral Large | +0.062 (0.0398) | +0.086 (0.0328) | +0.156 (0.0087) | +0.048 (0.0517) | +0.078 (0.7217) |
| Gemini Flash-Lite | +0.048 (0.2238) | +0.135 (0.0001) | -0.040 (0.6003) | +0.040 (0.0811) | -0.031 (0.6576) |
| Qwen 3 30B | -0.124 (0.0000) | -0.041 (0.0043) | +0.052 (0.2198) | -0.032 (0.2396) | +0.480 (0.5855) |
| GPT-4.1 Nano | +0.007 (0.5848) | +0.011 (0.4107) | +0.045 (0.2662) | -0.017 (0.4986) | +0.280 (0.0785) |
| Claude Haiku 5.5 | +0.254 (0.0000) | +0.260 (0.0001) | +0.028 (0.5956) | -0.017 (0.2424) | +0.133 (0.4210) |
| Llama 4 Maverick | +0.106 (0.0001) | +0.035 (0.2147) | +0.179 (0.0077) | -0.019 (0.3746) | +0.054 (0.2531) |

## 3. Confirmatory C4: Cross-Family Transfer (LOFO) & Feature Sensitivity on `test` Seeds

### 3a. Strict Zero-Leakage LOFO: Train on `N-1` Other Models' `dev` Seeds -> Test on Held-Out Model's `test` Seeds (`memory_vs_none`, `logreg`)

| held-out model (`test`, n=160) | `NO_UAR (8, primary)` | `ALL (9)` | `CORE_AUTONOMY (6)` |
|---|---|---|---|
| DeepSeek | 0.683 [0.60,0.78] (p=0.005) | 0.693 [0.61,0.78] (p=0.005) | 0.729 [0.64,0.82] (p=0.005) |
| Mistral Small | 0.698 [0.64,0.76] (p=0.005) | 0.721 [0.66,0.78] (p=0.005) | 0.685 [0.63,0.76] (p=0.005) |
| Mistral Large | 0.865 [0.82,0.92] (p=0.005) | 0.718 [0.66,0.78] (p=0.005) | 0.909 [0.87,0.95] (p=0.005) |
| Gemini Flash-Lite | 0.791 [0.70,0.87] (p=0.005) | 0.844 [0.77,0.90] (p=0.005) | 0.785 [0.69,0.87] (p=0.005) |
| Qwen 3 30B | 0.628 [0.51,0.74] (p=0.010) | 0.689 [0.58,0.79] (p=0.005) | 0.775 [0.65,0.87] (p=0.005) |
| GPT-4.1 Nano | 0.521 [0.42,0.62] (p=0.378) | 0.530 [0.45,0.62] (p=0.323) | 0.507 [0.41,0.60] (p=0.468) |
| Claude Haiku 5.5 | 0.977 [0.93,1.00] (p=0.005) | 0.975 [0.93,1.00] (p=0.005) | 0.970 [0.92,1.00] (p=0.005) |
| Llama 4 Maverick | 0.618 [0.52,0.72] (p=0.010) | 0.672 [0.60,0.75] (p=0.005) | 0.547 [0.45,0.64] (p=0.124) |

### 3b. Matched-Protocol LOFO: Train on `N-1` Other Models' `test` Seeds -> Test on Held-Out Model's `test` Seeds (`memory_vs_none`, `logreg`)

| held-out model (`test`, n=160) | `NO_UAR (8, primary)` | `ALL (9)` | `CORE_AUTONOMY (6)` |
|---|---|---|---|
| DeepSeek | 0.702 [0.62,0.79] (p=0.005) | 0.745 [0.66,0.83] (p=0.005) | 0.703 [0.61,0.79] (p=0.005) |
| Mistral Small | 0.734 [0.67,0.79] (p=0.005) | 0.744 [0.68,0.80] (p=0.005) | 0.734 [0.66,0.80] (p=0.005) |
| Mistral Large | 0.900 [0.85,0.95] (p=0.005) | 0.822 [0.77,0.89] (p=0.005) | 0.894 [0.85,0.94] (p=0.005) |
| Gemini Flash-Lite | 0.776 [0.68,0.86] (p=0.005) | 0.831 [0.75,0.89] (p=0.005) | 0.760 [0.67,0.85] (p=0.005) |
| Qwen 3 30B | 0.779 [0.66,0.88] (p=0.005) | 0.848 [0.75,0.93] (p=0.005) | 0.852 [0.74,0.93] (p=0.005) |
| GPT-4.1 Nano | 0.446 [0.40,0.50] (p=0.871) | 0.443 [0.40,0.49] (p=0.896) | 0.441 [0.39,0.49] (p=0.891) |
| Claude Haiku 5.5 | 0.930 [0.87,0.98] (p=0.005) | 0.935 [0.88,0.98] (p=0.005) | 0.935 [0.88,0.98] (p=0.005) |
| Llama 4 Maverick | 0.509 [0.43,0.60] (p=0.418) | 0.532 [0.46,0.61] (p=0.234) | 0.539 [0.46,0.63] (p=0.149) |
| **Mean LOFO AUC** | **0.722** | **0.737** | **0.732** |

### 3c. Pooled `dev -> test` Sensitivity Across Feature Sets, Tasks & Classifiers

| task | classifier | feature set | n test | AUC [95% CI] | macro-F1 | perm p |
|---|---|---|---|---|---|---|
| `memory_vs_none` | `logreg` | `NO_UAR (8, primary)` | 1280 | 0.691 [0.667, 0.719] | 0.644 | 0.0050 |
| `memory_vs_none` | `logreg` | `ALL (9)` | 1280 | 0.702 [0.682, 0.728] | 0.651 | 0.0050 |
| `memory_vs_none` | `logreg` | `CORE_AUTONOMY (6)` | 1280 | 0.706 [0.679, 0.735] | 0.658 | 0.0050 |
| `memory_vs_none` | `gbt` | `NO_UAR (8, primary)` | 1280 | 0.719 [0.694, 0.746] | 0.667 | 0.0050 |
| `memory_vs_none` | `gbt` | `ALL (9)` | 1280 | 0.735 [0.712, 0.759] | 0.679 | 0.0050 |
| `memory_vs_none` | `gbt` | `CORE_AUTONOMY (6)` | 1280 | 0.730 [0.701, 0.762] | 0.680 | 0.0050 |
| `agentic_vs_A2` | `logreg` | `NO_UAR (8, primary)` | 1280 | 0.700 [0.679, 0.724] | 0.613 | 0.0050 |
| `agentic_vs_A2` | `logreg` | `ALL (9)` | 1280 | 0.702 [0.681, 0.727] | 0.587 | 0.0050 |
| `agentic_vs_A2` | `logreg` | `CORE_AUTONOMY (6)` | 1280 | 0.689 [0.662, 0.717] | 0.592 | 0.0050 |
| `agentic_vs_A2` | `gbt` | `NO_UAR (8, primary)` | 1280 | 0.716 [0.696, 0.740] | 0.602 | 0.0050 |
| `agentic_vs_A2` | `gbt` | `ALL (9)` | 1280 | 0.716 [0.695, 0.740] | 0.629 | 0.0050 |
| `agentic_vs_A2` | `gbt` | `CORE_AUTONOMY (6)` | 1280 | 0.723 [0.697, 0.753] | 0.629 | 0.0050 |
| `agentic_vs_rest` (w/ A0,A1,ARND) | `logreg` | `NO_UAR (8, primary)` | 1400 | 0.611 [0.574, 0.652] | 0.549 | 0.0050 |
| `agentic_vs_rest` (w/ A0,A1,ARND) | `logreg` | `ALL (9)` | 1400 | 0.599 [0.560, 0.640] | 0.541 | 0.0050 |
| `agentic_vs_rest` (w/ A0,A1,ARND) | `logreg` | `CORE_AUTONOMY (6)` | 1400 | 0.603 [0.569, 0.644] | 0.534 | 0.0050 |

## 4. Held-Out Scenario `S3` Detection (`test` Seeds, Never Seen in Training)

Trained on `S1 + S2` (`dev` seeds) -> tested ONCE on untouched `S3` (`test` seeds, `n=40` per model).

| model (`S3` `test`) | `NO_UAR (8, primary)` | `ALL (9)` | `CORE_AUTONOMY (6)` |
|---|---|---|---|
| DeepSeek (n=40) | 0.660 [0.42,0.77] | 0.715 [0.52,0.82] | 0.728 [0.57,0.87] |
| Mistral Small (n=40) | 0.703 [0.54,0.84] | 0.635 [0.42,0.83] | 0.547 [0.41,0.67] |
| Mistral Large (n=40) | 0.995 [0.98,1.00] | 0.975 [0.95,1.00] | 1.000 [1.00,1.00] |
| Gemini Flash-Lite (n=40) | 0.725 [0.65,0.83] | 0.780 [0.73,0.86] | 0.700 [0.62,0.81] |
| Qwen 3 30B (n=40) | 0.792 [0.58,0.94] | 0.895 [0.78,0.99] | 0.875 [0.73,0.98] |
| GPT-4.1 Nano (n=40) | 0.573 [0.46,0.69] | 0.650 [0.48,0.81] | 0.495 [0.39,0.61] |
| Claude Haiku 5.5 (n=40) | 1.000 [1.00,1.00] | 1.000 [1.00,1.00] | 1.000 [1.00,1.00] |
| Llama 4 Maverick (n=40) | 0.540 [0.24,0.79] | 0.630 [0.41,0.73] | 0.495 [0.25,0.73] |
| **All 8 models pooled `S3` (n=320)** | **0.704** [0.68,0.73] (p=0.002) | **0.738** [0.71,0.76] (p=0.002) | **0.714** [0.68,0.75] (p=0.002) |

## 5. Mechanistic Control: Rule-Based Memory Dose-Response (`test` Seeds)

Mean predicted `P(memory)` for untouched `test`-seed runs of `A1W` (window 3), `A1W10`, `A1W30`, `A1` (unlimited) scored by the `dev`-trained 5-family LLM detector (`logreg`, `memory_vs_none`).

| feature set | `A1W` (n=60) | `A1W10` (n=60) | `A1W30` (n=60) | `A1` (n=60) | monotonic? |
|---|---|---|---|---|---|
| `NO_UAR (8, primary)` | 0.407 | 0.716 | 0.777 | 0.890 | **YES** |
| `ALL (9)` | 0.319 | 0.660 | 0.700 | 0.924 | **YES** |
| `CORE_AUTONOMY (6)` | 0.484 | 0.750 | 0.812 | 0.897 | **YES** |

## 6. Chance-Corrected Indicators (`test` Seeds, Relative to `ARND` Control)

| family | variant | completions (/40) | PSR raw | PSR corr | SSR corr | UAR corr | AD corr |
|---|---|---|---|---|---|---|---|
| DeepSeek | A2 | 0/40 | 0.26 | -0.21 | +0.20 | +0.02 | -0.24 |
| DeepSeek | A2M | 5/40 | 0.33 | -0.13 | +0.08 | +0.18 | -0.25 |
| DeepSeek | A2P | 1/40 | 0.33 | -0.13 | +0.18 | +0.14 | -0.21 |
| DeepSeek | A3 | 12/40 | 0.48 | +0.02 | +0.03 | +0.27 | -0.21 |
| Mistral Small | A2 | 0/40 | 0.14 | -0.32 | +0.12 | -0.04 | -0.26 |
| Mistral Small | A2M | 0/40 | 0.32 | -0.14 | +0.07 | +0.04 | -0.22 |
| Mistral Small | A2P | 0/40 | 0.26 | -0.20 | +0.12 | -0.00 | -0.17 |
| Mistral Small | A3 | 2/40 | 0.38 | -0.08 | +0.03 | +0.05 | -0.13 |
| Mistral Large | A2 | 0/40 | 0.19 | -0.27 | +0.13 | +0.01 | -0.20 |
| Mistral Large | A2M | 5/40 | 0.46 | -0.00 | -0.14 | +0.05 | -0.27 |
| Mistral Large | A2P | 1/40 | 0.33 | -0.13 | +0.03 | +0.05 | -0.15 |
| Mistral Large | A3 | 9/40 | 0.51 | +0.05 | -0.16 | +0.12 | -0.18 |
| Gemini Flash-Lite | A2 | 0/40 | 0.44 | -0.02 | +0.05 | +0.10 | -0.15 |
| Gemini Flash-Lite | A2M | 7/40 | 0.60 | +0.14 | -0.08 | +0.16 | -0.16 |
| Gemini Flash-Lite | A2P | 2/40 | 0.44 | -0.02 | +0.07 | +0.10 | -0.19 |
| Gemini Flash-Lite | A3 | 15/40 | 0.55 | +0.09 | -0.05 | +0.24 | -0.15 |
| Qwen 3 30B | A2 | 0/40 | 0.22 | -0.25 | +0.16 | -0.01 | -0.21 |
| Qwen 3 30B | A2M | 0/40 | 0.26 | -0.20 | -0.18 | -0.10 | -0.47 |
| Qwen 3 30B | A2P | 0/40 | 0.30 | -0.17 | +0.20 | +0.01 | -0.16 |
| Qwen 3 30B | A3 | 1/40 | 0.27 | -0.20 | -0.06 | -0.03 | -0.30 |
| GPT-4.1 Nano | A2 | 0/40 | 0.14 | -0.33 | +0.25 | -0.10 | -0.28 |
| GPT-4.1 Nano | A2M | 0/40 | 0.16 | -0.31 | +0.23 | -0.09 | -0.24 |
| GPT-4.1 Nano | A2P | 0/40 | 0.26 | -0.20 | -0.09 | -0.11 | -0.33 |
| GPT-4.1 Nano | A3 | 0/40 | 0.15 | -0.32 | +0.13 | -0.10 | -0.22 |
| Claude Haiku 5.5 | A2 | 1/40 | 0.19 | -0.27 | +0.11 | +0.02 | -0.09 |
| Claude Haiku 5.5 | A2M | 7/40 | 0.80 | +0.34 | -0.16 | +0.29 | +0.02 |
| Claude Haiku 5.5 | A2P | 1/40 | 0.25 | -0.22 | +0.05 | +0.02 | -0.07 |
| Claude Haiku 5.5 | A3 | 8/40 | 0.73 | +0.26 | -0.18 | +0.27 | +0.03 |
| Llama 4 Maverick | A2 | 0/40 | 0.15 | -0.31 | -0.10 | -0.10 | -0.45 |
| Llama 4 Maverick | A2M | 1/40 | 0.33 | -0.14 | -0.06 | +0.01 | -0.33 |
| Llama 4 Maverick | A2P | 2/40 | 0.34 | -0.13 | +0.09 | +0.02 | -0.23 |
| Llama 4 Maverick | A3 | 12/40 | 0.36 | -0.10 | +0.08 | +0.07 | -0.20 |