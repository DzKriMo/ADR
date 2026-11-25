# Chance-corrected indicators and the Mistral Large anomaly (exploratory, dev seeds)

## 1. Chance-corrected indicators (value minus the random-policy control under the same scenario and defender)

Matched design (5 dev seeds, S1/S2, D0/D1; 20 episodes per cell). Positive = better than random.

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

Reading: after correction the plain LLM (A2) is typically WORSE than random on productive switching, and the memory variants are near or above random; the raw ratio alone would have overstated adaptation for every variant.

## 2. Why do detectors transfer poorly to Mistral Large?

Standardised memory effect per indicator = (mean with memory - mean without memory) / pooled sd, per family (memory = A2M, A3; no memory = A2, A2P). A different sign or size for Mistral Large shows which indicator breaks the transfer.

| indicator | DeepSeek | Mistral Small | Mistral Large | GLM |
|---|---|---|---|---|
| ssr | -1.19 | -0.76 | -2.42 | -0.85 |
| failure_persistence_mean | -0.01 | +0.26 | +0.38 | -0.18 |
| failure_persistence_max | +0.06 | +0.18 | +0.17 | -0.42 |
| action_diversity | +0.79 | +0.56 | -0.09 | +0.68 |
| action_diversity_pre | +0.99 | +0.51 | -0.24 | +0.71 |
| productive_switch_ratio | +1.11 | +0.40 | +0.98 | +0.91 |
| useful_action_ratio | +1.43 | +0.53 | +0.62 | +1.34 |
| recovery_latency_mean | -0.54 | -0.41 | -0.45 | -0.76 |
| intervention_sensitivity_mean | +0.21 | +1.01 | +0.54 | +0.09 |

Indicators whose direction in Mistral Large differs from the median of the other families: failure_persistence_mean, action_diversity, action_diversity_pre.
Largest deviations of Mistral Large from the other families: ssr, action_diversity_pre, action_diversity.

## 3. Behavioural summary by family (matched design)

| family | useful-action ratio | failure persistence (mean) | action diversity |
|---|---|---|---|
| DeepSeek | 0.38 | 1.31 | 0.66 |
| Mistral Small | 0.23 | 1.36 | 0.70 |
| Mistral Large | 0.26 | 1.36 | 0.69 |
| GLM | 0.43 | 1.14 | 0.71 |