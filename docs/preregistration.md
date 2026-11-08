# Pre-registration (DRAFT - freeze before the experiment campaign)

Status: **draft, not frozen.** Freeze after the pilot (architecture §14.3, roadmap weeks 18–19) by tagging
the repo `prereg-v1` and recording the commit hash here.

## Confirmatory tests (Holm-corrected, family size 4)
| ID | Hypothesis | Contrast | Outcome | Test |
|---|---|---|---|---|
| C1 | H1 memory reduces repeated failures | A2M vs A2 (and A3 vs A2P), D1, matched seeds | failure_persistence_mean | paired permutation / Wilcoxon |
| C2 | H2 planning increases productive switching | A2P vs A2 (and A3 vs A2M), D1 | productive_switch_ratio | paired permutation / Wilcoxon |
| C3 | H3 adaptive defence induces more strategy switching | A3: D2 vs D0 | ssr | paired permutation / Wilcoxon |
| C4 | H4 trace-derived DAIs separate agentic from non-agentic | held-out seeds | ROC-AUC vs 0.5 | permutation test on AUC |

Everything else is exploratory and labelled so.

## To freeze after the pilot
DAI window `W` and distance; D2 thresholds; repetitions `R`; seed splits (`experiments/configs/seeds.yaml`);
model id and decoding parameters; exclusion rules (invalid-abort and timeout episodes are **kept** and reported);
censoring handling for recovery latency; multiple-comparison method.
