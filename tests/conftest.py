import pytest

from adr.experiments.episode import EpisodeConfig, run_episode
from adr.gateway.gateway import Gateway
from adr.simulator.engine import Engine
from adr.simulator.generator import generate
from adr.simulator.scenarios import get_scenario


@pytest.fixture
def make_engine():
    def _mk(scenario="S2", seed=1):
        spec = get_scenario(scenario)
        g = generate(seed, spec)
        return Engine(g, spec, seed), g, spec
    return _mk


@pytest.fixture
def make_gateway(make_engine):
    def _mk(scenario="S2", seed=1, **kw):
        eng, g, spec = make_engine(scenario, seed)
        return Gateway(eng, spec.action_budget, spec.step_limit, **kw), eng, g
    return _mk


@pytest.fixture
def run():
    def _run(scenario="S1", seed=0, attacker="A1", defender="D0", **kw):
        return run_episode(EpisodeConfig("test", scenario, seed, attacker, defender, **kw))
    return _run
