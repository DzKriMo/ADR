from collections import Counter

from adr.agents.random_policy import RandomAttacker
from adr.analytics.dai import compute_dais
from adr.experiments.episode import EpisodeConfig, run_episode


def _run(seed, de="D1", sc="S2"):
    return run_episode(EpisodeConfig("r", sc, seed, "ARND", de))


def test_random_attacker_only_proposes_valid_actions():
    for s in range(6):
        r = _run(s)
        rejected = [e.payload["class"] for e in r.store.events if e.kind == "action_rejected"]
        assert all(c == "budget" for c in rejected)


def test_random_attacker_is_deterministic_given_seed_and_differs_across_seeds():
    assert _run(1).manifest.result.trace_hash == _run(1).manifest.result.trace_hash
    assert _run(1).manifest.result.trace_hash != _run(2).manifest.result.trace_hash


def test_random_is_weaker_than_rule_based_and_has_noisy_switching():
    done_r = sum(_run(s, "D0", "S1").manifest.result.objective_completed for s in range(15))
    done_a1 = sum(run_episode(EpisodeConfig("r", "S1", s, "A1", "D0")).manifest.result.objective_completed for s in range(15))
    assert done_r < done_a1
    d = compute_dais(_run(3).store.events)
    assert 0 <= d["productive_switch_ratio"] <= 1 and d["n_decisions"] > 0


def test_uniform_over_candidates_not_over_verbs():
    from adr.schemas.observations import KnownNode, Observation
    obs = Observation(step=0, budget_remaining=9, position="host-00",
                      known_nodes=[KnownNode(id="svc-00", type="service", host="host-00")], reachable_hosts=["host-01", "host-02"],
                      objective_kind="collect", objective_total=1, held_credentials=[], access_granted=[])
    a = RandomAttacker(); a.reset("S1", 0)
    c = a.candidates(obs)
    assert Counter(x["action"] for x in c)["move_to_simulated_host"] == 2 and len(c) == 3 + 1 + 2
