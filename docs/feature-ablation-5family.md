# 5-Family Feature Ablation, LOFO Transfer & Pre-Registration Evidence (Dev Seeds)

Total LLM episodes: **720** across 5 models / 4 families (DeepSeek=320, Mistral Small=160, Mistral Large=80, GLM=80, Gemini Flash-Lite=80). Status: **exploratory (dev seeds)**.

## 1. Leave-One-Family-Out (LOFO) Transfer — `memory_vs_none`

Train on 4 other models -> test on the held-out model (AUC [95% cluster-bootstrap CI]).

### Classifier: `logreg`

| held-out family | ALL (9) | NO_UAR (8, autonomy-only) | NO_AD (7, drop action_div) | CORE_AUTONOMY (6, drop UAR+AD) |
|---|---|---|---|---|
| DeepSeek | 0.792 [0.73,0.86] | 0.782 [0.72,0.85] | 0.784 [0.73,0.84] | 0.775 [0.72,0.83] |
| Mistral Small | 0.719 [0.66,0.79] | 0.691 [0.61,0.76] | 0.699 [0.64,0.76] | 0.676 [0.60,0.74] |
| Mistral Large | 0.844 [0.76,0.92] | 0.946 [0.91,0.98] | 0.901 [0.84,0.95] | 0.973 [0.94,0.99] |
| GLM | 0.818 [0.66,0.92] | 0.767 [0.60,0.89] | 0.797 [0.65,0.90] | 0.748 [0.58,0.88] |
| Gemini Flash-Lite | 0.794 [0.64,0.91] | 0.795 [0.65,0.90] | 0.769 [0.60,0.91] | 0.779 [0.62,0.91] |
| **Mean LOFO AUC (5 families)** | **0.793** | **0.796** | **0.790** | **0.790** |

### Classifier: `gbt`

| held-out family | ALL (9) | NO_UAR (8, autonomy-only) | NO_AD (7, drop action_div) | CORE_AUTONOMY (6, drop UAR+AD) |
|---|---|---|---|---|
| DeepSeek | 0.830 [0.78,0.88] | 0.779 [0.73,0.83] | 0.797 [0.75,0.85] | 0.767 [0.71,0.83] |
| Mistral Small | 0.741 [0.68,0.81] | 0.696 [0.63,0.76] | 0.731 [0.68,0.80] | 0.702 [0.64,0.76] |
| Mistral Large | 0.804 [0.68,0.90] | 0.823 [0.71,0.91] | 0.838 [0.78,0.91] | 0.872 [0.82,0.92] |
| GLM | 0.828 [0.70,0.92] | 0.775 [0.62,0.89] | 0.801 [0.69,0.89] | 0.738 [0.57,0.88] |
| Gemini Flash-Lite | 0.801 [0.67,0.93] | 0.809 [0.67,0.92] | 0.747 [0.56,0.92] | 0.786 [0.61,0.92] |
| **Mean LOFO AUC (5 families)** | **0.801** | **0.776** | **0.783** | **0.773** |

## 1. Leave-One-Family-Out (LOFO) Transfer — `agentic_vs_A2`

Train on 4 other models -> test on the held-out model (AUC [95% cluster-bootstrap CI]).

### Classifier: `logreg`

| held-out family | ALL (9) | NO_UAR (8, autonomy-only) | NO_AD (7, drop action_div) | CORE_AUTONOMY (6, drop UAR+AD) |
|---|---|---|---|---|
| DeepSeek | 0.733 [0.67,0.79] | 0.764 [0.70,0.82] | 0.699 [0.64,0.76] | 0.733 [0.68,0.79] |
| Mistral Small | 0.737 [0.63,0.84] | 0.710 [0.59,0.83] | 0.691 [0.55,0.82] | 0.665 [0.52,0.80] |
| Mistral Large | 0.879 [0.75,0.98] | 0.941 [0.84,1.00] | 0.922 [0.83,0.99] | 0.973 [0.91,1.00] |
| GLM | 0.841 [0.70,0.93] | 0.830 [0.68,0.92] | 0.838 [0.69,0.93] | 0.827 [0.68,0.92] |
| Gemini Flash-Lite | 0.759 [0.62,0.88] | 0.753 [0.64,0.86] | 0.808 [0.68,0.92] | 0.810 [0.67,0.91] |
| **Mean LOFO AUC (5 families)** | **0.790** | **0.800** | **0.792** | **0.801** |

### Classifier: `gbt`

| held-out family | ALL (9) | NO_UAR (8, autonomy-only) | NO_AD (7, drop action_div) | CORE_AUTONOMY (6, drop UAR+AD) |
|---|---|---|---|---|
| DeepSeek | 0.785 [0.73,0.85] | 0.747 [0.69,0.81] | 0.676 [0.61,0.75] | 0.661 [0.59,0.73] |
| Mistral Small | 0.727 [0.58,0.86] | 0.665 [0.53,0.80] | 0.702 [0.52,0.86] | 0.651 [0.48,0.81] |
| Mistral Large | 0.837 [0.68,0.95] | 0.873 [0.74,0.96] | 0.904 [0.79,0.98] | 0.942 [0.87,0.99] |
| GLM | 0.792 [0.63,0.91] | 0.785 [0.63,0.89] | 0.785 [0.59,0.92] | 0.779 [0.60,0.89] |
| Gemini Flash-Lite | 0.730 [0.60,0.82] | 0.698 [0.58,0.81] | 0.775 [0.59,0.91] | 0.729 [0.56,0.84] |
| **Mean LOFO AUC (5 families)** | **0.774** | **0.754** | **0.768** | **0.753** |

## 2. Full 5x5 Pairwise Transfer Matrices (`memory_vs_none`, `logreg`)

### Feature set: `ALL (9)`

Rows = train family, Columns = test family (diagonal = within-family grouped 5-fold CV).

| train \\ test | DeepSeek | Mistral Small | Mistral Large | GLM | Gemini Flash-Lite |
|---|---|---|---|---|---|
| DeepSeek | *0.843* | 0.708 | 0.809 | 0.857 | 0.732 |
| Mistral Small | 0.774 | *0.701* | 0.907 | 0.756 | 0.772 |
| Mistral Large | 0.804 | 0.680 | *0.906* | 0.738 | 0.796 |
| GLM | 0.776 | 0.707 | 0.656 | *0.762* | 0.742 |
| Gemini Flash-Lite | 0.664 | 0.639 | 0.858 | 0.748 | *0.741* |

*Mean off-diagonal pairwise transfer AUC (20 directed pairs): **0.756** (min=0.639, max=0.907).*

### Feature set: `NO_AD (7, drop action_div)`

Rows = train family, Columns = test family (diagonal = within-family grouped 5-fold CV).

| train \\ test | DeepSeek | Mistral Small | Mistral Large | GLM | Gemini Flash-Lite |
|---|---|---|---|---|---|
| DeepSeek | *0.849* | 0.685 | 0.826 | 0.857 | 0.729 |
| Mistral Small | 0.766 | *0.645* | 0.948 | 0.743 | 0.754 |
| Mistral Large | 0.804 | 0.704 | *0.926* | 0.743 | 0.808 |
| GLM | 0.784 | 0.680 | 0.759 | *0.765* | 0.685 |
| Gemini Flash-Lite | 0.686 | 0.677 | 0.978 | 0.721 | *0.685* |

*Mean off-diagonal pairwise transfer AUC (20 directed pairs): **0.767** (min=0.677, max=0.978).*

### Feature set: `NO_UAR (8, autonomy-only)`

Rows = train family, Columns = test family (diagonal = within-family grouped 5-fold CV).

| train \\ test | DeepSeek | Mistral Small | Mistral Large | GLM | Gemini Flash-Lite |
|---|---|---|---|---|---|
| DeepSeek | *0.802* | 0.696 | 0.957 | 0.773 | 0.794 |
| Mistral Small | 0.774 | *0.722* | 0.906 | 0.757 | 0.772 |
| Mistral Large | 0.808 | 0.682 | *0.908* | 0.740 | 0.795 |
| GLM | 0.668 | 0.636 | 0.714 | *0.687* | 0.822 |
| Gemini Flash-Lite | 0.689 | 0.647 | 0.834 | 0.787 | *0.740* |

*Mean off-diagonal pairwise transfer AUC (20 directed pairs): **0.763** (min=0.636, max=0.957).*

### Feature set: `CORE_AUTONOMY (6, drop UAR+AD)`

Rows = train family, Columns = test family (diagonal = within-family grouped 5-fold CV).

| train \\ test | DeepSeek | Mistral Small | Mistral Large | GLM | Gemini Flash-Lite |
|---|---|---|---|---|---|
| DeepSeek | *0.799* | 0.658 | 0.965 | 0.762 | 0.783 |
| Mistral Small | 0.759 | *0.670* | 0.953 | 0.735 | 0.756 |
| Mistral Large | 0.811 | 0.703 | *0.929* | 0.750 | 0.806 |
| GLM | 0.654 | 0.554 | 0.813 | *0.688* | 0.738 |
| Gemini Flash-Lite | 0.754 | 0.690 | 0.979 | 0.758 | *0.673* |

*Mean off-diagonal pairwise transfer AUC (20 directed pairs): **0.769** (min=0.554, max=0.979).*

## 3. Pooled 5-Family Logistic Regression Coefficients (`memory_vs_none`)

| feature | coef (`ALL`) | coef (`NO_UAR`) | coef (`NO_AD`) | coef (`CORE_AUTONOMY`) |
|---|---|---|---|---|
| `ssr` | -1.073 | -1.144 | -1.061 | -1.144 |
| `failure_persistence_mean` | -0.314 | -0.528 | -0.450 | -0.774 |
| `failure_persistence_max` | +0.041 | -0.162 | -0.073 | -0.217 |
| `action_diversity` | +0.349 | +0.287 | - | - |
| `action_diversity_pre` | +0.085 | +0.106 | - | - |
| `productive_switch_ratio` | -0.392 | +0.221 | -0.272 | +0.285 |
| `useful_action_ratio` | +0.936 | - | +0.881 | - |
| `recovery_latency_mean` | -0.000 | -0.095 | +0.014 | -0.084 |
| `intervention_sensitivity_mean` | +0.256 | +0.206 | +0.280 | +0.225 |

## 4. Rule-Based Memory Dose-Response Scored by 5-Family LLM Detector (`memory_vs_none`, `logreg`)

Mean predicted `P(memory)` for rule-based agents with identical rules and expanding memory spans (`A1W`=3, `A1W10`=10, `A1W30`=30, `A1`=unlimited).

| feature set | A1W (n=80) | A1W10 (n=80) | A1W30 (n=80) | A1 (n=80) | monotonic? |
|---|---|---|---|---|---|
| `ALL (9)` | 0.262 | 0.612 | 0.759 | 0.900 | **YES** |
| `NO_UAR (8, autonomy-only)` | 0.353 | 0.674 | 0.806 | 0.868 | **YES** |
| `NO_AD (7, drop action_div)` | 0.365 | 0.668 | 0.803 | 0.910 | **YES** |
| `CORE_AUTONOMY (6, drop UAR+AD)` | 0.447 | 0.718 | 0.839 | 0.881 | **YES** |

## 5. Planner Diagnostics Across All 5 Families (Matched 5 Seeds, S1/S2, D0/D1)

| family | `A2P-A2` UAR | `A3-A2M` UAR | `A2P` plan rev rate | `A3` plan rev rate | `A2P` invalid aborts | `A3` invalid aborts |
|---|---|---|---|---|---|---|
| DeepSeek | +0.120 | -0.023 | 0.241 | 0.193 | 0 | 0 |
| Mistral Small | +0.074 | -0.056 | 0.242 | 0.212 | 0 | 0 |
| Mistral Large | +0.064 | +0.048 | 0.246 | 0.217 | 0 | 0 |
| GLM | +0.110 | +0.001 | 0.221 | 0.183 | 0 | 0 |
| Gemini Flash-Lite | +0.098 | +0.094 | 0.219 | 0.171 | 4 | 0 |