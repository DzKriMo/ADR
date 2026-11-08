"""Hash-chained JSONL (architecture §11.2)."""
from __future__ import annotations

import json
from pathlib import Path

from adr.schemas.events import Event, sha256_hex


def genesis(run_id: str) -> str:
    return sha256_hex("ADR-GENESIS-" + run_id)


def next_chain(prev: str, body: str) -> str:
    return sha256_hex(prev + body)


def verify_file(path: Path) -> tuple[bool, str, int]:
    """Recompute the chain. Returns (ok, message, n_events). Message names the first bad line."""
    prev = None
    n = 0
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            try:
                ev = Event.model_validate(json.loads(line))
            except Exception as e:
                return False, f"line {i}: unparsable ({e.__class__.__name__})", n
            if prev is None:
                prev = genesis(ev.run_id)
            if ev.event_id != n:
                return False, f"line {i}: event_id {ev.event_id} != {n}", n
            exp = next_chain(prev, ev.hashed_body())
            if exp != ev.chain:
                return False, f"line {i}: chain mismatch", n
            prev = ev.chain
            n += 1
    return True, "ok", n
