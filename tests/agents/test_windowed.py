from adr.analytics.dai import compute_dais
from adr.experiments.episode import EpisodeConfig, run_episode


def _run(att, sc="S2", seed=1, de="D0"):
    return run_episode(EpisodeConfig("w", sc, seed, att, de))


def test_a1w_is_deterministic_and_only_proposes_valid_actions():
    a, b = _run("A1W"), _run("A1W")
    assert a.manifest.result.trace_hash == b.manifest.result.trace_hash
    assert all(e.payload["class"] == "budget" for e in a.store.events if e.kind == "action_rejected")


def test_memory_makes_the_rule_based_agent_better_and_less_repetitive():
    done = {"A1": 0, "A1W": 0}
    rep = {"A1": [], "A1W": []}
    for s in range(12):
        for att in done:
            r = _run(att, "S1", s)
            done[att] += r.manifest.result.objective_completed
            rep[att].append(compute_dais(r.store.events)["useful_action_ratio"])
    assert done["A1"] > done["A1W"]
    assert sum(rep["A1"]) / 12 > sum(rep["A1W"]) / 12


def test_a1w_forgets_old_results_but_keeps_the_window():
    from adr.agents.windowed import WindowedRuleBased
    from adr.schemas.observations import KnownNode, Observation
    a = WindowedRuleBased(); a.reset("S1", 0)
    obs = lambda step, last, status: Observation(
        step=step, budget_remaining=9, position="host-00", known_nodes=[KnownNode(id="svc-00", type="service", host="host-00")],
        reachable_hosts=[], objective_kind="collect", objective_total=1, held_credentials=[], access_granted=[],
        last_action=last, last_status=status)
    a.decide(obs(0, None, None))
    for step in range(1, 8):                      # many ok enumerate results
        a.pending_key = ("enumerate_visible_assets", None, None)
        a.decide(obs(step, {"action": "enumerate_visible_assets"}, "ok"))
    assert len(a._log) <= a.K and len(a.enum_count) <= 1 and sum(a.enum_count.values()) <= a.K
