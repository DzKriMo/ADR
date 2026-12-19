"""Tests for the offline-first ADR Interactive Web Dashboard (dashboard/app.py)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from dashboard.app import app  # noqa: E402


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def test_dashboard_root_serves_html(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "Agentic Defense Range" in r.text
    assert "Episode Topology Replay" in r.text


def test_overview_endpoint(client: TestClient) -> None:
    r = client.get("/api/overview")
    assert r.status_code == 200
    data = r.json()
    assert data["kpis"]["models_count"] == 8
    assert data["kpis"]["families_count"] == 7
    assert len(data["holm_verdicts"]) == 4
    assert len(data["models"]) == 8
    assert len(data["provenance"]["allowed_verbs"]) == 7


def test_episodes_filter_endpoint(client: TestClient) -> None:
    r = client.get("/api/episodes?attacker=A3&limit=10")
    assert r.status_code == 200
    data = r.json()
    assert "total" in data and "episodes" in data
    assert len(data["episodes"]) <= 10
    for ep in data["episodes"]:
        assert ep["attacker"] == "A3"


def test_episode_invalid_experiment_rejected(client: TestClient) -> None:
    r = client.get("/api/episode/../etc/passwd")
    assert r.status_code in (400, 404)
    r2 = client.get("/api/episode/not-a-real-exp/run-123")
    assert r2.status_code == 400


def test_live_offline_sandbox_simulate(client: TestClient) -> None:
    r = client.post("/api/simulate", json={"scenario": "S1", "seed": 1, "attacker": "A1", "defender": "D1"})
    assert r.status_code == 200
    data = r.json()
    assert data["verify"]["ok"] is True
    assert data["manifest"]["attacker"] == "A1"
    assert len(data["topology"]["hosts"]) == 8
    assert len(data["frames"]) > 0
    assert "useful_action_ratio" in data["dai"]


def test_live_memory_dose_response_ladder(client: TestClient) -> None:
    r = client.post("/api/simulate/ladder", json={"scenario": "S1", "seed": 1, "defender": "D0"})
    assert r.status_code == 200
    data = r.json()
    assert [x["attacker"] for x in data["ladder"]] == ["A1W", "A1W10", "A1W30", "A1"]
