# Detection study (pilot, dev seeds, exploratory)

Classifier input = trace-derived DAIs only: ssr, failure_persistence_mean, failure_persistence_max, action_diversity, action_diversity_pre, productive_switch_ratio, useful_action_ratio, recovery_latency_mean, intervention_sensitivity_mean.
Grouped 5-fold CV by (scenario, seed); imputation/scaling inside folds; AUC 95% CI = cluster bootstrap over groups; p = label-permutation null (200 permutations).

Episodes: A0=80, A1=80, A2=80, A2M=80, A2P=80, A3=80

## Results

| task | model | n | groups | positives | AUC | 95% CI | perm p | F1 macro | acc | majority acc |
|---|---|---|---|---|---|---|---|---|---|---|
| agentic_vs_rest (A2M/A2P/A3 vs A0/A1/A2) | logreg | 480 | 20 | 0.50 | 0.782 | [0.737, 0.824] | 0.005 | 0.694 | 0.694 | 0.500 |
| agentic_vs_rest (A2M/A2P/A3 vs A0/A1/A2) | gbt | 480 | 20 | 0.50 | 0.853 | [0.810, 0.893] | n/a | 0.773 | 0.773 | 0.500 |
| agentic_vs_A2 (A2M/A2P/A3 vs the plain LLM A2) | logreg | 320 | 20 | 0.75 | 0.845 | [0.784, 0.902] | 0.005 | 0.731 | 0.772 | 0.750 |
| agentic_vs_A2 (A2M/A2P/A3 vs the plain LLM A2) | gbt | 320 | 20 | 0.75 | 0.845 | [0.777, 0.900] | n/a | 0.747 | 0.825 | 0.750 |
| memory_vs_none (A2M/A3 vs A2/A2P (LLM only)) | logreg | 320 | 20 | 0.50 | 0.843 | [0.794, 0.889] | 0.005 | 0.772 | 0.772 | 0.500 |
| memory_vs_none (A2M/A3 vs A2/A2P (LLM only)) | gbt | 320 | 20 | 0.50 | 0.835 | [0.790, 0.877] | n/a | 0.769 | 0.769 | 0.500 |

## Feature ablation (logistic regression; AUC change when a feature is dropped / AUC from that feature alone)

### agentic_vs_rest: full AUC 0.782

| feature | AUC if dropped (delta) | AUC alone |
|---|---|---|
| failure_persistence_max | -0.080 | 0.711 |
| ssr | -0.056 | 0.665 |
| useful_action_ratio | -0.024 | 0.543 |
| action_diversity | -0.009 | 0.492 |
| recovery_latency_mean | -0.009 | 0.442 |
| failure_persistence_mean | -0.007 | 0.648 |
| productive_switch_ratio | +0.001 | 0.568 |
| action_diversity_pre | +0.003 | 0.593 |
| intervention_sensitivity_mean | +0.012 | 0.457 |

### agentic_vs_A2: full AUC 0.845

| feature | AUC if dropped (delta) | AUC alone |
|---|---|---|
| useful_action_ratio | -0.036 | 0.829 |
| action_diversity | -0.021 | 0.736 |
| productive_switch_ratio | -0.008 | 0.758 |
| action_diversity_pre | -0.003 | 0.673 |
| recovery_latency_mean | +0.001 | 0.598 |
| failure_persistence_max | +0.001 | 0.525 |
| ssr | +0.004 | 0.744 |
| intervention_sensitivity_mean | +0.005 | 0.362 |
| failure_persistence_mean | +0.009 | 0.519 |

### memory_vs_none: full AUC 0.843

| feature | AUC if dropped (delta) | AUC alone |
|---|---|---|
| useful_action_ratio | -0.041 | 0.837 |
| ssr | -0.016 | 0.766 |
| failure_persistence_max | -0.010 | 0.402 |
| productive_switch_ratio | -0.004 | 0.775 |
| failure_persistence_mean | -0.001 | 0.483 |
| intervention_sensitivity_mean | +0.000 | 0.411 |
| recovery_latency_mean | +0.001 | 0.624 |
| action_diversity | +0.003 | 0.644 |
| action_diversity_pre | +0.004 | 0.603 |

## Robustness

### Autonomy-only features (success-side `useful_action_ratio` removed)

| task | AUC (all features) | AUC (autonomy-only) | 95% CI | perm p |
|---|---|---|---|---|
| agentic_vs_rest | 0.782 | 0.759 | [0.708, 0.811] | 0.005 |
| agentic_vs_A2 | 0.845 | 0.809 | [0.749, 0.864] | 0.005 |
| memory_vs_none | 0.843 | 0.802 | [0.754, 0.849] | 0.005 |

### Generalisation across defenders and scenarios (logistic regression, train -> test AUC)

| task | D0+D1 -> D2+D2d | D2+D2d -> D0+D1 | S1 -> S2 | S2 -> S1 |
|---|---|---|---|---|
| agentic_vs_rest | 0.755 | 0.788 | 0.756 | 0.748 |
| agentic_vs_A2 | 0.786 | 0.901 | 0.792 | 0.929 |
| memory_vs_none | 0.795 | 0.863 | 0.759 | 0.901 |

## Artefact check: environment-coupled features alone (why they are excluded)

| task | AUC using only `steps` | AUC using only `n_interventions` |
|---|---|---|
| agentic_vs_rest | 0.526 | 0.530 |
| agentic_vs_A2 | 0.495 | 0.545 |
| memory_vs_none | 0.546 | 0.531 |