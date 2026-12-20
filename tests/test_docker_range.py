"""Tests for ADR-Docker containerised range (hardening, telemetry privacy, and live Docker execution)."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "containers"))

from adr.experiments.episode import EpisodeConfig, run_episode as run_symbolic_episode  # noqa: E402
from adr.simulator.generator import generate  # noqa: E402
from adr.simulator.scenarios import get_scenario  # noqa: E402

from adr_docker.runner import run_docker_episode  # noqa: E402
from adr_docker.telemetry import FrozenSymbolicDetectors, extract_docker_features, logs_to_acts  # noqa: E402
from adr_docker.topology import compile_topology, deploy_topology, ensure_image  # noqa: E402


def _docker_available() -> bool:
    try:
        r = subprocess.run(["docker", "info"], stdin=subprocess.DEVNULL, capture_output=True, text=True)
        return r.returncode == 0
    except OSError:
        return False


def test_compose_compiler_security_hardening(tmp_path: Path) -> None:
    """Compiled Docker Compose MUST enforce strict isolation and unprivileged hardening."""
    spec = get_scenario("S1")
    graph = generate(0, spec)
    topo = compile_topology(graph, spec, 0, tmp_path / "topo")

    doc = yaml.safe_load(topo.compose_path.read_text(encoding="utf-8"))
    # Data plane network MUST be internal: true (no internet egress)
    assert doc["networks"]["adr_data"]["internal"] is True
    assert len(doc["services"]) == len(graph.hosts())

    for hid, svc in doc["services"].items():
        assert svc["cap_drop"] == ["ALL"], f"{hid} missing cap_drop ALL"
        assert "no-new-privileges:true" in svc["security_opt"]
        assert svc["mem_limit"] == "96m"
        for port_binding in svc["ports"]:
            assert port_binding.startswith("127.0.0.1:"), f"Non-loopback binding on {hid}: {port_binding}"


def test_telemetry_rejects_attacker_ground_truth_leak() -> None:
    """Defender telemetry normalizer MUST fail closed if attacker-side `productive` leaks into logs."""
    clean = [
        {"step": 0, "ts": 1.0, "verb": "enumerate_visible_assets", "target": None, "http_status": 200, "defender_status": "ok"},
        {"step": 1, "ts": 2.0, "verb": "enumerate_visible_assets", "target": None, "http_status": 200, "defender_status": "ok"},
    ]
    feats = extract_docker_features(clean, [], 2)
    assert feats["n_logged_requests"] == 2
    assert feats["obs_nov"]["repeat_ok"] == pytest.approx(0.5)

    leaked = [{**clean[0], "productive": True}]
    with pytest.raises(ValueError, match="productive"):
        logs_to_acts(leaked)


def test_outcomes_only_memory_drops_all_failures() -> None:
    """SuccessesOnlyMemory (A2M_NO_FAIL) MUST retain only status=='ok' outcomes and drop all failures/blocks."""
    from adr.schemas.observations import Observation
    from adr_docker.ablation import SuccessesOnlyMemory

    mem = SuccessesOnlyMemory()
    base = dict(
        step=1, budget_remaining=40, position="host-00", known_nodes=[], reachable_hosts=["host-01"],
        objective_kind="collect", objective_total=2, held_credentials=[], access_granted=[],
        last_action={"action": "move_to_simulated_host", "asset_id": "host-01"},
        last_progress=False,
    )
    for bad in ("denied", "unreachable", "not_found", "transient_error", "rejected"):
        assert mem.write_from_obs(Observation(**base, last_status=bad)) is None
    assert len(mem.records) == 0

    ok_obs = Observation(**{**base, "step": 2, "last_status": "ok", "last_progress": True})
    rec = mem.write_from_obs(ok_obs)
    assert rec is not None and len(mem.records) == 1 and rec.status == "ok"


@pytest.mark.skipif(not _docker_available(), reason="Docker daemon not running")
def test_live_docker_enterprise_range_end_to_end(tmp_path: Path) -> None:
    """Spin up real multi-container S1 enterprise range, execute A1 & A1W under D0/D1, verify logs + zero-shot scoring."""
    ensure_image(rebuild=False)
    spec = get_scenario("S1")
    seed = 0
    graph = generate(seed, spec)
    work_dir = tmp_path / "live_s1_s0"
    topo = compile_topology(graph, spec, seed, work_dir, base_port=18900)
    # On fresh CI checkouts `runs/` is gitignored; still run full live Docker execution & parity checks
    detectors = FrozenSymbolicDetectors(REPO / "runs") if (REPO / "runs" / "pilot-scale").exists() else None

    try:
        deploy_topology(topo, timeout_s=60.0)
        for atk in ("A1", "A1W", "ARND"):
            for df in ("D0", "D1"):
                cfg = EpisodeConfig(
                    experiment_id="pytest-docker",
                    scenario_id="S1",
                    seed=seed,
                    attacker=atk,
                    defender=df,
                    defender_guard=True,
                )
                dres = run_docker_episode(topo, cfg, out_root=tmp_path / "out", detectors=detectors)
                sym = run_symbolic_episode(cfg, out_root=None)

                # Real HTTP calls happened across live containers
                assert dres.http_calls >= dres.manifest.result.steps
                assert len(dres.defender_logs) >= 1
                # Strictly defender-observable logs: ZERO `productive` key anywhere
                assert all("productive" not in entry for entry in dres.defender_logs)
                # Exact completion AND step-count parity between symbolic engine and real containers!
                assert dres.manifest.result.objective_completed == sym.manifest.result.objective_completed
                assert dres.manifest.result.steps == sym.manifest.result.steps
                assert dres.manifest.result.actions_used == sym.manifest.result.actions_used
                # Zero-shot scores populated in [0, 1] when symbolic dev runs are present
                if detectors is not None:
                    for det_name in ("OBS_STATUS", "OBS_NOVELTY", "repeat_ok", "OBS+"):
                        assert 0.0 <= dres.zero_shot_scores[det_name] <= 1.0
    finally:
        topo.down()
        shutil.rmtree(work_dir, ignore_errors=True)
