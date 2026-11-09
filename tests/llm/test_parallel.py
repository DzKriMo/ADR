import json
from pathlib import Path

from adr.cli import main


def _hashes(root: Path):
    return {p.parent.name: json.loads(p.read_text())["result"]["trace_hash"] for p in root.rglob("manifest.json")}


def test_parallel_workers_give_identical_traces(tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text("experiment_id: par-test\nscenarios: [S1]\nattackers: [A0, A1, A2M, A3]\ndefenders: [D0, D2]\n"
                   "seeds: {split: dev, count: 3}\nmodel: {provider: fake, model_id: fake-heuristic, cache_mode: live}\n")
    assert main(["run", "--config", str(cfg), "--out", str(tmp_path / "w1"), "--workers", "1"]) == 0
    assert main(["run", "--config", str(cfg), "--out", str(tmp_path / "w4"), "--workers", "4"]) == 0
    a, b = _hashes(tmp_path / "w1"), _hashes(tmp_path / "w4")
    assert len(a) == 4 * 2 * 3 and a == b


def test_rerun_skips_existing_runs(tmp_path, capsys):
    cfg = tmp_path / "c.yaml"
    cfg.write_text("experiment_id: skip-test\nscenarios: [S1]\nattackers: [A0]\ndefenders: [D0]\nseeds: {split: dev, count: 2}\n")
    main(["run", "--config", str(cfg), "--out", str(tmp_path)])
    main(["run", "--config", str(cfg), "--out", str(tmp_path)])
    assert "0 episodes, 0 completed objective, 2 skipped/failed" in capsys.readouterr().out
