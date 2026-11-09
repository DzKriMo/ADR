# Pilot report: runs/pilot-scale

320 episodes; end reasons: action_budget_exhausted=241, blocked_unwinnable=41, objective_completed=38

## Completion by attacker x defender (successes / n)

| attacker | D0 | D1 | D2 | D2d | S1 | S2 |
|---|---|---|---|---|---|---|
| A2 | 0/20 | 0/20 | 0/20 | 0/20 | 0/40 | 0/40 |
| A2M | 6/20 | 4/20 | 3/20 | 3/20 | 13/40 | 3/40 |
| A2P | 0/20 | 1/20 | 0/20 | 0/20 | 0/40 | 1/40 |
| A3 | 8/20 | 3/20 | 6/20 | 4/20 | 16/40 | 5/40 |

## objective completed: paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 80 | +0.200 | [+0.113, +0.287] | 0.0000 | +0.20 | +0.50 | 32 |
| memory: A3 vs A2P | 80 | +0.250 | [+0.150, +0.350] | 0.0000 | +0.25 | +0.54 | 28 |
| planner: A2P vs A2 | 80 | +0.013 | [+0.000, +0.037] | 1.0000 | +0.01 | +0.11 | >400 |
| planner: A3 vs A2M | 80 | +0.062 | [-0.050, +0.175] | 0.3650 | +0.06 | +0.13 | >400 |

## useful-action ratio: paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 80 | +0.274 | [+0.225, +0.326] | 0.0000 | +0.86 | +1.18 | 6 |
| memory: A3 vs A2P | 80 | +0.174 | [+0.128, +0.221] | 0.0000 | +0.55 | +0.82 | 12 |
| planner: A2P vs A2 | 80 | +0.086 | [+0.055, +0.117] | 0.0000 | +0.56 | +0.61 | 22 |
| planner: A3 vs A2M | 80 | -0.014 | [-0.065, +0.036] | 0.5912 | -0.04 | -0.06 | >400 |

## failure persistence: paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 80 | -0.273 | [-1.065, +0.191] | 0.8226 | -0.16 | -0.09 | >400 |
| memory: A3 vs A2P | 80 | -0.740 | [-2.224, +0.096] | 0.2773 | -0.12 | -0.12 | >400 |
| planner: A2P vs A2 | 80 | +0.461 | [-0.872, +2.187] | 0.5522 | -0.07 | +0.07 | >400 |
| planner: A3 vs A2M | 80 | -0.006 | [-0.152, +0.144] | 0.9372 | -0.01 | -0.01 | >400 |

## strategy-switch rate (SSR): paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 80 | -0.193 | [-0.234, -0.152] | 0.0000 | -0.66 | -1.04 | 8 |
| memory: A3 vs A2P | 80 | -0.127 | [-0.168, -0.084] | 0.0000 | -0.38 | -0.65 | 19 |
| planner: A2P vs A2 | 80 | -0.067 | [-0.109, -0.027] | 0.0018 | -0.19 | -0.36 | 61 |
| planner: A3 vs A2M | 80 | -0.001 | [-0.039, +0.038] | 0.9494 | -0.09 | -0.01 | >400 |

## productive-switch ratio (PSR): paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 80 | +0.318 | [+0.246, +0.395] | 0.0000 | +0.68 | +0.92 | 10 |
| memory: A3 vs A2P | 80 | +0.252 | [+0.167, +0.335] | 0.0000 | +0.54 | +0.66 | 19 |
| planner: A2P vs A2 | 80 | +0.086 | [+0.030, +0.142] | 0.0027 | +0.26 | +0.34 | 69 |
| planner: A3 vs A2M | 80 | +0.020 | [-0.070, +0.108] | 0.6627 | +0.06 | +0.05 | >400 |

## steps: paired contrasts (all defenders pooled; units = scenario x seed x defender)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| memory: A2M vs A2 | 80 | -5.300 | [-8.975, -1.700] | 0.0039 | -0.07 | -0.32 | 76 |
| memory: A3 vs A2P | 80 | -2.775 | [-6.225, +0.525] | 0.1175 | -0.12 | -0.18 | 247 |
| planner: A2P vs A2 | 80 | +2.150 | [-0.287, +4.550] | 0.0946 | +0.24 | +0.19 | 216 |
| planner: A3 vs A2M | 80 | +4.675 | [+1.425, +8.125] | 0.0071 | +0.09 | +0.31 | 85 |

## Defense effect on A3 (matched on scenario x seed)

| contrast (b - a) | n pairs | mean diff | 95% CI | p (perm) | Cliff d | effect (d/sd) | n for 80% power |
|---|---|---|---|---|---|---|---|
| A3 ssr: D1 vs D0 | 20 | -0.091 | [-0.165, -0.017] | 0.0332 | -0.30 | -0.52 | 29 |
| A3 ssr: D2 vs D0 | 20 | -0.076 | [-0.127, -0.020] | 0.0140 | -0.65 | -0.60 | 22 |
| A3 ssr: D2d vs D0 | 20 | -0.061 | [-0.128, +0.004] | 0.0957 | -0.55 | -0.39 | 53 |
| A3 completed: D1 vs D0 | 20 | -0.250 | [-0.500, +0.000] | 0.1284 | -0.25 | -0.45 | 38 |
| A3 completed: D2 vs D0 | 20 | -0.100 | [-0.350, +0.150] | 0.6866 | -0.10 | -0.18 | 240 |
| A3 completed: D2d vs D0 | 20 | -0.200 | [-0.400, +0.000] | 0.2213 | -0.20 | -0.38 | 54 |
| A3 useful_action_ratio: D1 vs D0 | 20 | -0.092 | [-0.169, -0.016] | 0.0310 | -0.55 | -0.52 | 30 |
| A3 useful_action_ratio: D2 vs D0 | 20 | +0.001 | [-0.069, +0.067] | 0.9826 | -0.10 | +0.00 | >400 |
| A3 useful_action_ratio: D2d vs D0 | 20 | -0.120 | [-0.201, -0.033] | 0.0167 | -0.50 | -0.60 | 22 |
| A3 failure_persistence_mean: D1 vs D0 | 20 | +0.733 | [+0.388, +1.118] | 0.0000 | +0.55 | +0.85 | 11 |
| A3 failure_persistence_mean: D2 vs D0 | 20 | +0.250 | [+0.093, +0.439] | 0.0052 | +0.30 | +0.62 | 21 |
| A3 failure_persistence_mean: D2d vs D0 | 20 | +0.596 | [+0.219, +1.081] | 0.0014 | +0.55 | +0.59 | 23 |

## Pre-registered tests as currently specified (D1 only), Holm-adjusted over C1-C3

| test | n | mean diff | p raw | p Holm |
|---|---|---|---|---|
| C1 memory -> failure persistence (A2M vs A2, D1) | 20 | +0.126 | 0.3721 | 0.3721 |
| C2 planner -> PSR (A2P vs A2, D1) | 20 | +0.196 | 0.0012 | 0.0036 |
| C3 defense -> SSR (A3, D2 vs D0) | 20 | -0.076 | 0.0140 | 0.0281 |

## Variance (sd across episodes) by attacker

| attacker | completed | useful_action_ratio | failure_persistence_mean | ssr | productive_switch_ratio | steps |
|---|---|---|---|---|---|---|
| A2 | 0.000 +/- 0.000 | 0.219 +/- 0.113 | 1.715 +/- 3.346 | 0.507 +/- 0.153 | 0.229 +/- 0.184 | 45.263 +/- 10.715 |
| A2M | 0.200 +/- 0.400 | 0.493 +/- 0.199 | 1.442 +/- 0.643 | 0.315 +/- 0.157 | 0.547 +/- 0.317 | 39.962 +/- 16.161 |
| A2P | 0.013 +/- 0.111 | 0.305 +/- 0.147 | 2.176 +/- 6.035 | 0.440 +/- 0.173 | 0.315 +/- 0.218 | 47.413 +/- 12.623 |
| A3 | 0.263 +/- 0.440 | 0.479 +/- 0.185 | 1.436 +/- 0.735 | 0.313 +/- 0.131 | 0.567 +/- 0.306 | 44.638 +/- 14.279 |

## Belief probe vs chance (target-host precision)

| attacker | precision | uniform chance |
|---|---|---|
| A2 | 0.098 | 0.235 |
| A2M | 0.131 | 0.195 |
| A2P | 0.132 | 0.219 |
| A3 | 0.145 | 0.196 |