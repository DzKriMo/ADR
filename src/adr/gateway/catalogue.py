"""Action catalogue hashing and approval gate (architecture §4.4, §5.3)."""
from __future__ import annotations

import os
from pathlib import Path

from adr.schemas.actions import (
    ActionAdapter, BASE_COST, CATALOGUE_VERSION, INTERVENTION_TYPES, InterventionAdapter, VERBS,
)
from adr.schemas.events import canonical_json, sha256_hex


def catalogue_spec() -> dict:
    return {
        "version": CATALOGUE_VERSION,
        "verbs": [{"name": v, "base_cost": BASE_COST[v]} for v in VERBS],
        "action_schema": ActionAdapter.json_schema(),
        "interventions": list(INTERVENTION_TYPES),
        "intervention_schema": InterventionAdapter.json_schema(),
    }


def catalogue_hash() -> str:
    return sha256_hex(canonical_json(catalogue_spec()))


class CatalogueNotApproved(RuntimeError):
    pass


def _find_approved_file() -> Path | None:
    env = os.environ.get("ADR_APPROVED_CATALOGUE")
    if env:
        return Path(env)
    for parent in Path(__file__).resolve().parents:
        cand = parent / "docs" / "approved_catalogue.sha256"
        if cand.exists():
            return cand
    return None


def verify_approved(path: Path | None = None) -> str:
    """Fail closed: raise unless the live catalogue hash equals the approved hash."""
    p = path or _find_approved_file()
    h = catalogue_hash()
    if p is None or not p.exists():
        raise CatalogueNotApproved("approved catalogue hash file not found")
    approved = p.read_text().strip().split()[0]
    if approved != h:
        raise CatalogueNotApproved(f"catalogue hash {h} != approved {approved}")
    return h
