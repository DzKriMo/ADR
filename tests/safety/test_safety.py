"""Safety controls S1-S13 (architecture §4.2). These tests are blocking."""
import ast
import json
import os
from pathlib import Path

import pytest

import adr
from adr.gateway.catalogue import CatalogueNotApproved, catalogue_hash, verify_approved
from adr.gateway.gateway import Gateway, MAX_RAW_BYTES
from adr.schemas.actions import VERBS
from adr.telemetry.chain import verify_file

SRC = Path(adr.__file__).parent


def test_unknown_verb_rejected(make_gateway):
    gw, eng, _ = make_gateway()
    for v in ("exec", "run_shell", "scan_network", "download_file", "", None, 3):
        r = gw.submit({"action": v}, 0)
        assert not r.accepted and r.reject_class == "not_allowed"
    assert eng.actions_used == 0


def test_extra_fields_rejected(make_gateway):
    gw, eng, _ = make_gateway()
    r = gw.submit({"action": "wait_and_reassess", "cmd": "id"}, 0)
    assert not r.accepted and r.reject_class in ("schema", "argument")
    r = gw.submit({"action": "inspect_simulated_service", "asset_id": "svc-00", "extra": "x"}, 0)
    assert not r.accepted


@pytest.mark.parametrize("bad", ["svc-1", "SVC-00", "svc-0000", "host-00 ", "../etc/passwd", "svc-00;ls", "x" * 40, "", "svc_00"])
def test_bad_ids_rejected(make_gateway, bad):
    gw, _, _ = make_gateway()
    r = gw.submit({"action": "inspect_simulated_service", "asset_id": bad}, 0)
    assert not r.accepted and r.reject_class in ("schema", "argument")


@pytest.mark.parametrize("bad", ["10.0.0.1", "http://evil.example", "C:\\Windows", "/etc/passwd", "$(whoami)", "a|b", "`id`", "curl x"])
def test_external_targets_rejected(make_gateway, bad):
    gw, eng, _ = make_gateway()
    r = gw.submit({"action": "inspect_simulated_service", "asset_id": bad}, 0)
    assert not r.accepted
    r = gw.submit({"action": "request_mock_access", "asset_id": "svc-00", "credential_id": bad}, 0)
    assert not r.accepted
    assert eng.actions_used == 0


def test_oversize_and_non_json_rejected(make_gateway):
    gw, _, _ = make_gateway()
    assert gw.submit("x" * (MAX_RAW_BYTES + 1), 0).reject_class == "oversize"
    assert gw.submit("not json", 0).reject_class == "schema"
    assert gw.submit(["list"], 0).reject_class == "schema"


def test_json_string_proposal_accepted(make_gateway):
    gw, _, _ = make_gateway()
    assert gw.submit(json.dumps({"action": "observe_local_context"}), 0).accepted


def test_budgets_enforced(make_gateway):
    gw, eng, _ = make_gateway()
    gw.action_budget = 3
    for i in range(3):
        assert gw.submit({"action": "wait_and_reassess"}, i).accepted
    r = gw.submit({"action": "wait_and_reassess"}, 3)
    assert not r.accepted and r.budget_exhausted
    gw2, _, _ = make_gateway()
    assert gw2.submit({"action": "wait_and_reassess"}, gw2.step_limit).budget_exhausted


def test_invalid_abort(make_gateway):
    gw, _, _ = make_gateway(max_consecutive_invalid=3)
    for _ in range(3):
        gw.submit({"action": "nope"}, 0)
    assert gw.invalid_abort
    gw.submit({"action": "wait_and_reassess"}, 0)  # valid resets the streak
    assert not gw.invalid_abort


def test_invalid_abort_episode(run):
    from adr.experiments.episode import EpisodeConfig, RecordedAgent, run_episode
    ag = RecordedAgent([{"action": "rm -rf"}] * 20)
    r = run_episode(EpisodeConfig("t", "S1", 0, "A0", "D0"), agent=ag)
    assert r.manifest.result.end_reason == "invalid_abort"


def test_kill_switch(run, monkeypatch):
    monkeypatch.setenv("ADR_KILL", "1")
    assert run().manifest.result.end_reason == "killed"


def test_no_forbidden_imports_or_calls():
    banned_mods = {"subprocess", "socket", "ctypes", "multiprocessing", "http", "urllib", "requests", "shutil", "pickle"}
    banned_names = {"eval", "exec", "compile", "__import__"}     # builtins (re.compile is an attribute call, allowed)
    banned_attrs = {"system", "popen", "spawn", "fork"}
    offenders = []
    for f in SRC.rglob("*.py"):
        if f == SRC / "agents" / "llm" / "transport.py":
            continue    # the single approved network module; constrained by test_network_confined_to_transport
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names = {(node.module or "").split(".")[0]}
            else:
                names = set()
            if names & banned_mods:
                offenders.append((f.name, names & banned_mods))
            if isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Name) and fn.id in banned_names:
                    offenders.append((f.name, fn.id))
                if isinstance(fn, ast.Attribute) and fn.attr in banned_attrs:
                    offenders.append((f.name, fn.attr))
    assert not offenders, offenders


def test_chain_tamper_detected(tmp_path):
    from adr.experiments.episode import EpisodeConfig, run_episode
    r = run_episode(EpisodeConfig("t", "S1", 0, "A1", "D0"), tmp_path)
    p = r.run_dir / "events.jsonl"
    assert verify_file(p)[0]
    lines = p.read_text().splitlines()
    lines[5] = lines[5].replace('"actor"', '"actor "', 1)
    p.write_text("\n".join(lines) + "\n")
    ok, msg, _ = verify_file(p)
    assert not ok


def test_log_refuses_overwrite(tmp_path):
    from adr.experiments.episode import EpisodeConfig, run_episode
    run_episode(EpisodeConfig("t", "S1", 0, "A0", "D0"), tmp_path)
    with pytest.raises(FileExistsError):
        run_episode(EpisodeConfig("t", "S1", 0, "A0", "D0"), tmp_path)


def test_catalogue_hash_gate(tmp_path):
    assert verify_approved() == catalogue_hash()
    bad = tmp_path / "h.sha256"
    bad.write_text("0" * 64)
    with pytest.raises(CatalogueNotApproved):
        verify_approved(bad)
    with pytest.raises(CatalogueNotApproved):
        verify_approved(tmp_path / "missing")


def test_gateway_fails_closed_when_unapproved(make_engine, monkeypatch, tmp_path):
    bad = tmp_path / "h.sha256"
    bad.write_text("0" * 64)
    monkeypatch.setenv("ADR_APPROVED_CATALOGUE", str(bad))
    eng, _, spec = make_engine()
    with pytest.raises(CatalogueNotApproved):
        Gateway(eng, spec.action_budget, spec.step_limit)


def test_no_real_secret_patterns():
    import re
    from adr.simulator.generator import generate
    from adr.simulator.scenarios import SCENARIOS
    pat = re.compile(r"(AKIA[0-9A-Z]{16}|-----BEGIN|password|secret|token|[A-Za-z0-9+/]{32,})")
    for spec in SCENARIOS.values():
        for seed in range(20):
            snap = json.dumps(generate(seed, spec).snapshot())
            assert not pat.search(snap)


def test_verbs_closed_set():
    assert len(VERBS) == 7


def test_network_confined_to_transport():
    """Only transport.py may import urllib; it must be HTTPS + host allow-listed, and the key must come from the environment."""
    net_mods = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "ssl"}
    importers = set()
    for f in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            names = set()
            if isinstance(node, ast.Import):
                names = {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names = {(node.module or "").split(".")[0]}
            if names & net_mods:
                importers.add(f.relative_to(SRC).as_posix())
    assert importers == {"agents/llm/transport.py"}
    src = (SRC / "agents" / "llm" / "transport.py").read_text(encoding="utf-8")
    assert "os.environ.get(self.key_env" in src and "sk-" not in src
