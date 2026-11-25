import pytest

from adr.analytics.chance import correct, random_baseline
from adr.analytics.detect import Episode


def E(att, sc, de, **f):
    return Episode(att, de, sc, 0, f)


def test_baseline_is_per_scenario_and_defender():
    base = random_baseline([E("ARND", "S1", "D0", ssr=0.2), E("ARND", "S1", "D0", ssr=0.4),
                            E("ARND", "S1", "D1", ssr=0.9), E("ARND", "S2", "D0", ssr=0.1)])
    assert base[("S1", "D0", "ssr")] == pytest.approx(0.3)
    assert base[("S1", "D1", "ssr")] == pytest.approx(0.9) and base[("S2", "D0", "ssr")] == pytest.approx(0.1)


def test_correction_subtracts_the_matching_random_mean_and_handles_missing():
    base = random_baseline([E("ARND", "S1", "D0", productive_switch_ratio=0.5)])
    assert correct(E("A3", "S1", "D0", productive_switch_ratio=0.57), "productive_switch_ratio", base) == pytest.approx(0.07)
    assert correct(E("A2", "S1", "D0", productive_switch_ratio=0.23), "productive_switch_ratio", base) == pytest.approx(-0.27)
    assert correct(E("A3", "S2", "D0", productive_switch_ratio=0.5), "productive_switch_ratio", base) is None   # no baseline
    assert correct(E("A3", "S1", "D0"), "productive_switch_ratio", base) is None                                # no value
