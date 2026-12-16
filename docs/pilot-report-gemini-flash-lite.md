# Pilot report: runs/pilot-gemini-flash-lite

80 episodes; end reasons: action_budget_exhausted=59, blocked_unwinnable=7, invalid_abort=4, objective_completed=10

## Completion by attacker x defender (successes / n)

| attacker | D0 | D1 | D2 | D2d | S1 | S2 |
|---|---|---|---|---|---|---|
| A2 | 0/10 | 1/10 | 0/0 | 0/0 | 1/10 | 0/10 |
| A2M | 2/10 | 2/10 | 0/0 | 0/0 | 4/10 | 0/10 |
| A2P | 0/10 | 0/10 | 0/0 | 0/0 | 0/10 | 0/10 |
| A3 | 3/10 | 2/10 | 0/0 | 0/0 | 4/10 | 1/10 |

## objective completed: paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 20 | +0.150 | [-0.050, +0.350] | 0.3762 | +0.15 | +0.31 | 84 |
| memory: A3 vs A2P | 20 | +0.250 | [+0.100, +0.450] | 0.0578 | +0.25 | +0.56 | 25 |
| planner: A2P vs A2 | 20 | -0.050 | [-0.150, +0.000] | 1.0000 | -0.05 | -0.22 | 157 |
| planner: A3 vs A2M | 20 | +0.050 | [-0.150, +0.250] | 1.0000 | +0.05 | +0.10 | >400 |

## useful-action ratio: paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 20 | +0.079 | [-0.004, +0.154] | 0.0735 | +0.40 | +0.42 | 44 |
| memory: A3 vs A2P | 20 | +0.074 | [-0.004, +0.153] | 0.0915 | +0.30 | +0.39 | 51 |
| planner: A2P vs A2 | 20 | +0.098 | [+0.012, +0.180] | 0.0385 | +0.60 | +0.50 | 32 |
| planner: A3 vs A2M | 20 | +0.094 | [+0.042, +0.145] | 0.0030 | +0.35 | +0.77 | 14 |

## failure persistence: paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 20 | +0.186 | [-0.092, +0.428] | 0.1993 | +0.45 | +0.31 | 85 |
| memory: A3 vs A2P | 20 | -0.042 | [-0.120, +0.033] | 0.3216 | -0.20 | -0.23 | 150 |
| planner: A2P vs A2 | 20 | +0.042 | [-0.159, +0.187] | 0.7502 | +0.30 | +0.10 | >400 |
| planner: A3 vs A2M | 20 | -0.186 | [-0.382, -0.016] | 0.0614 | -0.20 | -0.43 | 42 |

## strategy-switch rate (SSR): paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 20 | -0.175 | [-0.271, -0.075] | 0.0036 | -0.60 | -0.76 | 14 |
| memory: A3 vs A2P | 20 | -0.102 | [-0.172, -0.033] | 0.0108 | -0.20 | -0.62 | 21 |
| planner: A2P vs A2 | 20 | -0.066 | [-0.135, +0.005] | 0.0874 | -0.50 | -0.40 | 48 |
| planner: A3 vs A2M | 20 | +0.007 | [-0.053, +0.069] | 0.8209 | -0.10 | +0.05 | >400 |

## productive-switch ratio (PSR): paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 20 | +0.268 | [+0.100, +0.430] | 0.0056 | +0.40 | +0.69 | 17 |
| memory: A3 vs A2P | 20 | +0.123 | [-0.064, +0.297] | 0.2131 | +0.40 | +0.29 | 97 |
| planner: A2P vs A2 | 20 | +0.236 | [+0.058, +0.412] | 0.0202 | +0.30 | +0.57 | 25 |
| planner: A3 vs A2M | 20 | +0.091 | [-0.050, +0.233] | 0.2396 | +0.10 | +0.27 | 105 |

## steps: paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 20 | -0.100 | [-3.700, +3.850] | 0.9808 | +0.00 | -0.01 | >400 |
| memory: A3 vs A2P | 20 | +7.000 | [-1.500, +16.350] | 0.1621 | +0.25 | +0.33 | 72 |
| planner: A2P vs A2 | 20 | -7.900 | [-18.600, +1.800] | 0.1728 | -0.20 | -0.32 | 76 |
| planner: A3 vs A2M | 20 | -0.800 | [-6.850, +5.451] | 0.8175 | +0.35 | -0.06 | >400 |

## Defense effect on A3 (matched on scenario x seed)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| A3 ssr: D1 vs D0 | 10 | -0.063 | [-0.120, -0.013] | 0.0312 | -0.60 | -0.68 | 18 |
| A3 ssr: D2 vs D0 | - | - | - | - | - | - | - |
| A3 ssr: D2d vs D0 | - | - | - | - | - | - | - |
| A3 completed: D1 vs D0 | 10 | -0.100 | [-0.300, +0.000] | 1.0000 | -0.10 | -0.32 | 79 |
| A3 completed: D2 vs D0 | - | - | - | - | - | - | - |
| A3 completed: D2d vs D0 | - | - | - | - | - | - | - |
| A3 useful_action_ratio: D1 vs D0 | 10 | +0.015 | [-0.022, +0.066] | 0.7031 | -0.10 | +0.20 | 191 |
| A3 useful_action_ratio: D2 vs D0 | - | - | - | - | - | - | - |
| A3 useful_action_ratio: D2d vs D0 | - | - | - | - | - | - | - |
| A3 failure_persistence_mean: D1 vs D0 | 10 | +0.090 | [+0.029, +0.165] | 0.0156 | +0.70 | +0.77 | 14 |
| A3 failure_persistence_mean: D2 vs D0 | - | - | - | - | - | - | - |
| A3 failure_persistence_mean: D2d vs D0 | - | - | - | - | - | - | - |

## Pre-registered tests as currently specified (D1 only), Holm-adjusted over C1-C3

| test | n | mean diff | p raw | p Holm |
|---|---|---|---|---|
| C1 memory -> failure persistence (A2M vs A2, D1) | 10 | +0.177 | 0.5137 | 0.5137 |
| C2 planner -> PSR (A2P vs A2, D1) | 10 | +0.266 | 0.1113 | 0.2227 |

## Variance (sd across episodes) by attacker

| attacker | completed | useful_action_ratio | failure_persistence_mean | ssr | productive_switch_ratio | steps |
|---|---|---|---|---|---|---|
| A2 | 0.050 +/- 0.218 | 0.289 +/- 0.148 | 1.188 +/- 0.391 | 0.455 +/- 0.164 | 0.306 +/- 0.219 | 47.300 +/- 13.594 |
| A2M | 0.200 +/- 0.400 | 0.368 +/- 0.119 | 1.374 +/- 0.360 | 0.280 +/- 0.110 | 0.574 +/- 0.294 | 47.200 +/- 9.832 |
| A2P | 0.000 +/- 0.000 | 0.387 +/- 0.101 | 1.230 +/- 0.205 | 0.389 +/- 0.125 | 0.542 +/- 0.262 | 39.400 +/- 16.274 |
| A3 | 0.250 +/- 0.433 | 0.462 +/- 0.132 | 1.188 +/- 0.170 | 0.287 +/- 0.100 | 0.665 +/- 0.277 | 46.400 +/- 12.229 |

## Belief probe vs chance (target-host precision)

| attacker | precision | uniform chance |
|---|---|---|
| A2 | nan | nan |
| A2M | nan | nan |
| A2P | nan | nan |
| A3 | nan | nan |