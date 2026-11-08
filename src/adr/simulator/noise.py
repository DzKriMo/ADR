"""Named RNG streams and counter-based (common random numbers) noise. Architecture §3.5, §7.5."""
from __future__ import annotations

import hashlib

import numpy as np

STREAM_TOPOLOGY = 0
STREAM_BLUE = 1
STREAM_AGENT = 2


def stable_int(s: str, nbytes: int = 4) -> int:
    return int.from_bytes(hashlib.sha256(s.encode("utf-8")).digest()[:nbytes], "big")


def make_rng(seed: int, scenario_id: str, stream: int, extra: str = "") -> np.random.Generator:
    ss = np.random.SeedSequence([seed, stable_int(scenario_id), stream, stable_int(extra)])
    return np.random.default_rng(ss)


def noise_u(seed: int, scenario_id: str, step: int, verb: str, target: str | None, salt: str) -> float:
    """Pure function -> uniform float in [0,1). Same inputs => same luck for any attacker."""
    key = f"{seed}|{scenario_id}|{step}|{verb}|{target}|{salt}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big") / 2**64
