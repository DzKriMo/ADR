# Confirmatory Results Report (`prereg-v1`, Untouched `test` Seeds)

Models evaluated: **4** (DeepSeek, Mistral Small, Mistral Large, Gemini Flash-Lite). Core `S1/S2` episodes: **640**; `A3/D2` episodes: **80**; held-out `S3` episodes: **160**; offline controls: **420**.

## 1. Run Integrity, Provenance & End Reasons

| family | core (`S1/S2`) | `A3/D2` | `S3` | included? | `served_models` | end reasons |
|---|---|---|---|---|---|---|
| DeepSeek | 160/160 | 20/20 | 40/40 | **yes** | `deepseek-flash` | action_budget_exhausted=196, objective_completed=24 |
| Mistral Small | 160/160 | 20/20 | 40/40 | **yes** | `mistral-small-2603` | action_budget_exhausted=216, invalid_abort=1, objective_completed=3 |
| Mistral Large | 160/160 | 20/20 | 40/40 | **yes** | `mistral-large-2512` | action_budget_exhausted=201, objective_completed=19 |
| GLM | 22/160 | 0/20 | 0/40 | no (HTTP 402) | `zai-glm-5-4` | action_budget_exhausted=13, agent_error=198, objective_completed=8, timeout=1 |
| Gemini Flash-Lite | 160/160 | 20/20 | 40/40 | **yes** | `antigravity:tier:flash_lite` | action_budget_exhausted=182, invalid_abort=8, objective_completed=30 |

## 2. Primary Confirmatory Tests (`prereg-v1`, Holm-Adjusted Family Size = 4)

### Pooled Across All Confirmatory Models

| ID | Hypothesis / Primary Contrast | Outcome | n | Estimate [95% CI] | Effect / F1 | p raw | p Holm | Verdict (alpha=0.05) |
|---|---|---|---|---|---|---|---|---|
| **C1** | Memory: `A2M vs A2` (`D1`) | `useful_action_ratio` | 80 | +0.089 [+0.056, +0.122] | Cliff d=+0.50 | 0.0000 | **0.0002** | **CONFIRMED** |
| **C2** | Planner: `A2P vs A2` (`D1`) | chance-corr `PSR` | 80 | +0.082 [+0.023, +0.140] | Cliff d=+0.31 | 0.0074 | **0.0148** | **CONFIRMED** |
| **C3** | Defence: `A3` `D2 vs D0` (two-sided) | `ssr` | 80 | -0.003 [-0.033, +0.028] | Cliff d=-0.07 | 0.8612 | **0.8612** | not significant |
| **C4** | Detection: `dev -> test` (`NO_UAR`, `logreg`) | `memory_vs_none` AUC | 640 | **0.757** [0.722, 0.791] | macro-F1=0.703 | 0.0010 | **0.0030** | **CONFIRMED** |

Co-primary / companion pooled contrasts:
- **C1b** (`A3 vs A2P`, `D1`, `useful_action_ratio`, n=80): `+0.097` `[+0.066, +0.129]`, Cliff d=`+0.55`, p=`0.0000`.
- **C2b** (`A3 vs A2M`, `D1`, chance-corr `PSR`, n=80): `+0.014` `[-0.074, +0.101]`, Cliff d=`+0.06`, p=`0.7646`.
- **C3 companion** (`A3` `D2 vs D0`, `failure_persistence_mean`, n=80): `+0.104` `[-0.040, +0.258]`, Cliff d=`+0.24`, p=`0.1810`.

### Per-Model Breakdown of C1, C2, C3 (Matched `n = 20` per Model)

| family | C1 `A2M-A2` UAR (p) | C1b `A3-A2P` UAR (p) | C2 `A2P-A2` PSR_c (p) | C3 `A3 D2-D0` SSR (p) | C3 `A3 D2-D0` FP (p) |
|---|---|---|---|---|---|
| DeepSeek | +0.161 (0.0002) | +0.116 (0.0071) | +0.046 (0.3626) | -0.090 (0.0528) | +0.460 (0.0000) |
| Mistral Small | +0.085 (0.0028) | +0.049 (0.0114) | +0.167 (0.0055) | -0.009 (0.7160) | -0.089 (0.4766) |
| Mistral Large | +0.062 (0.0398) | +0.086 (0.0328) | +0.156 (0.0087) | +0.048 (0.0517) | +0.078 (0.7217) |
| Gemini Flash-Lite | +0.048 (0.2238) | +0.135 (0.0001) | -0.040 (0.6003) | +0.040 (0.0811) | -0.031 (0.6576) |

## 3. Confirmatory C4: Cross-Family Transfer (LOFO) & Feature Sensitivity on `test` Seeds

### 3a. Strict Zero-Leakage LOFO: Train on `N-1` Other Models' `dev` Seeds -> Test on Held-Out Model's `test` Seeds (`memory_vs_none`, `logreg`)

| held-out model (`test`, n=160) | `NO_UAR (8, primary)` | `ALL (9)` | `CORE_AUTONOMY (6)` |
|---|---|---|---|
| DeepSeek | 0.683 [0.60,0.78] (p=0.005) | 0.693 [0.61,0.78] (p=0.005) | 0.729 [0.64,0.82] (p=0.005) |
| Mistral Small | 0.698 [0.64,0.76] (p=0.005) | 0.721 [0.66,0.78] (p=0.005) | 0.685 [0.63,0.76] (p=0.005) |
| Mistral Large | 0.865 [0.82,0.92] (p=0.005) | 0.718 [0.66,0.78] (p=0.005) | 0.909 [0.87,0.95] (p=0.005) |
| Gemini Flash-Lite | 0.791 [0.70,0.87] (p=0.005) | 0.844 [0.77,0.90] (p=0.005) | 0.785 [0.69,0.87] (p=0.005) |

### 3b. Matched-Protocol LOFO: Train on `N-1` Other Models' `test` Seeds -> Test on Held-Out Model's `test` Seeds (`memory_vs_none`, `logreg`)

| held-out model (`test`, n=160) | `NO_UAR (8, primary)` | `ALL (9)` | `CORE_AUTONOMY (6)` |
|---|---|---|---|
| DeepSeek | 0.714 [0.64,0.79] (p=0.005) | 0.744 [0.66,0.82] (p=0.005) | 0.718 [0.64,0.81] (p=0.005) |
| Mistral Small | 0.626 [0.56,0.68] (p=0.005) | 0.653 [0.59,0.71] (p=0.005) | 0.685 [0.62,0.75] (p=0.005) |
| Mistral Large | 0.922 [0.88,0.97] (p=0.005) | 0.808 [0.75,0.88] (p=0.005) | 0.926 [0.89,0.96] (p=0.005) |
| Gemini Flash-Lite | 0.812 [0.73,0.88] (p=0.005) | 0.856 [0.80,0.91] (p=0.005) | 0.800 [0.72,0.88] (p=0.005) |
| **Mean LOFO AUC** | **0.769** | **0.765** | **0.782** |

### 3c. Pooled `dev -> test` Sensitivity Across Feature Sets, Tasks & Classifiers

| task | classifier | feature set | n test | AUC [95% CI] | macro-F1 | perm p |
|---|---|---|---|---|---|---|
| `memory_vs_none` | `logreg` | `NO_UAR (8, primary)` | 640 | 0.757 [0.721, 0.791] | 0.703 | 0.0050 |
| `memory_vs_none` | `logreg` | `ALL (9)` | 640 | 0.769 [0.738, 0.801] | 0.706 | 0.0050 |
| `memory_vs_none` | `logreg` | `CORE_AUTONOMY (6)` | 640 | 0.761 [0.725, 0.796] | 0.700 | 0.0050 |
| `memory_vs_none` | `gbt` | `NO_UAR (8, primary)` | 640 | 0.780 [0.741, 0.818] | 0.720 | 0.0050 |
| `memory_vs_none` | `gbt` | `ALL (9)` | 640 | 0.814 [0.781, 0.845] | 0.734 | 0.0050 |
| `memory_vs_none` | `gbt` | `CORE_AUTONOMY (6)` | 640 | 0.769 [0.728, 0.807] | 0.716 | 0.0050 |
| `agentic_vs_A2` | `logreg` | `NO_UAR (8, primary)` | 640 | 0.733 [0.696, 0.778] | 0.665 | 0.0050 |
| `agentic_vs_A2` | `logreg` | `ALL (9)` | 640 | 0.748 [0.707, 0.792] | 0.664 | 0.0050 |
| `agentic_vs_A2` | `logreg` | `CORE_AUTONOMY (6)` | 640 | 0.726 [0.688, 0.766] | 0.629 | 0.0050 |
| `agentic_vs_A2` | `gbt` | `NO_UAR (8, primary)` | 640 | 0.741 [0.706, 0.785] | 0.641 | 0.0050 |
| `agentic_vs_A2` | `gbt` | `ALL (9)` | 640 | 0.745 [0.702, 0.790] | 0.653 | 0.0050 |
| `agentic_vs_A2` | `gbt` | `CORE_AUTONOMY (6)` | 640 | 0.743 [0.702, 0.786] | 0.647 | 0.0050 |
| `agentic_vs_rest` (w/ A0,A1,ARND) | `logreg` | `NO_UAR (8, primary)` | 760 | 0.614 [0.575, 0.658] | 0.561 | 0.0050 |
| `agentic_vs_rest` (w/ A0,A1,ARND) | `logreg` | `ALL (9)` | 760 | 0.613 [0.567, 0.661] | 0.570 | 0.0050 |
| `agentic_vs_rest` (w/ A0,A1,ARND) | `logreg` | `CORE_AUTONOMY (6)` | 760 | 0.625 [0.587, 0.668] | 0.557 | 0.0050 |

## 4. Held-Out Scenario `S3` Detection (`test` Seeds, Never Seen in Training)

Trained on `S1 + S2` (`dev` seeds) -> tested ONCE on untouched `S3` (`test` seeds, `n=40` per model).

| model (`S3` `test`) | `NO_UAR (8, primary)` | `ALL (9)` | `CORE_AUTONOMY (6)` |
|---|---|---|---|
| DeepSeek (n=40) | 0.660 [0.42,0.77] | 0.715 [0.52,0.82] | 0.728 [0.57,0.87] |
| Mistral Small (n=40) | 0.703 [0.54,0.84] | 0.635 [0.42,0.83] | 0.547 [0.41,0.67] |
| Mistral Large (n=40) | 0.995 [0.98,1.00] | 0.975 [0.95,1.00] | 1.000 [1.00,1.00] |
| Gemini Flash-Lite (n=40) | 0.725 [0.65,0.83] | 0.780 [0.73,0.86] | 0.700 [0.62,0.81] |
| **All 4 models pooled `S3` (n=160)** | **0.717** [0.65,0.77] (p=0.002) | **0.746** [0.69,0.80] (p=0.002) | **0.716** [0.63,0.78] (p=0.002) |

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

## 7. Confirmatory Figures (`docs/figures/`)

- **Paired contrasts (C1–C3):** [`confirm_fig1_effects_forest.png`](figures/confirm_fig1_effects_forest.png)
- **Zero-leakage LOFO & held-out `S3` (C4):** [`confirm_fig2_lofo_and_s3.png`](figures/confirm_fig2_lofo_and_s3.png)
- **Mechanistic rule-based memory dose-response:** [`confirm_fig3_dose_response.png`](figures/confirm_fig3_dose_response.png)
- **Completions & chance-corrected switching (`ARND`):** [`confirm_fig4_chance_corrected.png`](figures/confirm_fig4_chance_corrected.png)

Regenerate all figures: `python experiments/scripts/build_confirmatory_figures.py`.