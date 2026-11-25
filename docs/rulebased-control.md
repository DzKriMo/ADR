# Rule-based dose-response control: is the memory footprint specific to LLMs? (exploratory, dev seeds)

Detector trained on 640 LLM episodes from four model families (label = has persistent memory), then applied to rule-based attackers with IDENTICAL rules and different memory spans (S1/S2 x 4 defenders x 10 dev seeds = 80 episodes each).

| attacker | memory span | completed | mean useful-action ratio | P(memory), all DAIs | P(memory), autonomy-only |
|---|---|---|---|---|---|
| A1W | last 3 results | 0.00 | 0.139 | 0.250 | 0.341 |
| A1W10 | last 10 | 0.14 | 0.425 | 0.612 | 0.685 |
| A1W30 | last 30 | 0.49 | 0.550 | 0.761 | 0.820 |
| A1 | unlimited | 0.81 | 0.716 | 0.909 | 0.882 |

Monotone increase with memory span (all trace-derived DAIs): True  (0.25 -> 0.61 -> 0.76 -> 0.91)

Monotone increase with memory span (autonomy-only (success measure removed)): True  (0.34 -> 0.68 -> 0.82 -> 0.88)

Caveat: more memory also makes the rule-based agent more competent, so memory and competence are partly confounded; the autonomy-only column removes the success-side indicator but not every competence-related signal.