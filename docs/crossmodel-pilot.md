# Cross-model detection transfer: DeepSeek vs Mistral (exploratory, dev seeds)

Logistic regression on trace-derived DAIs only. AUC with 95% cluster-bootstrap CI over (scenario, seed) groups of the TEST set.

| task | train -> test | n test | AUC [95% CI] |
|---|---|---|---|
| memory_vs_none | DeepSeek -> Mistral | 160 | 0.708 [0.644, 0.792] |
| memory_vs_none | Mistral -> DeepSeek | 320 | 0.774 [0.713, 0.834] |
| memory_vs_none | DeepSeek within-model CV | 320 | 0.843 [0.794, 0.889] (perm p=0.010) |
| memory_vs_none | Mistral within-model CV | 160 | 0.701 [0.628, 0.778] (perm p=0.010) |
| memory_vs_none | both models pooled, grouped CV | 480 | 0.804 [0.754, 0.855] (perm p=0.010) |
| agentic_vs_A2 | DeepSeek -> Mistral | 160 | 0.782 [0.693, 0.874] |
| agentic_vs_A2 | Mistral -> DeepSeek | 320 | 0.768 [0.694, 0.836] |
| agentic_vs_A2 | DeepSeek within-model CV | 320 | 0.845 [0.784, 0.902] (perm p=0.010) |
| agentic_vs_A2 | Mistral within-model CV | 160 | 0.727 [0.597, 0.844] (perm p=0.010) |
| agentic_vs_A2 | both models pooled, grouped CV | 480 | 0.818 [0.756, 0.872] (perm p=0.010) |