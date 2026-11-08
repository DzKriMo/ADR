from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_compose_has_no_privileged_or_socket():
    txt = (ROOT / "docker-compose.yml").read_text()
    for banned in ("privileged", "docker.sock", "network_mode: host", "pid: host"):
        assert banned not in txt.replace("# Simulator-only. No privileged mode, no host mounts except ./runs, no Docker socket, no network", "")
    assert "network_mode: none" in txt and "cap_drop" in txt and "read_only: true" in txt
