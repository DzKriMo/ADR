"""Seeded Docker Compose topology compiler and lifecycle manager for ADR-Docker.

Compiles any seeded ADR RangeGraph (S1/S2/S3) into a hardened multi-container
Docker enterprise network:
  - One isolated Linux container per enterprise host (`host-00` .. `host-0N`)
  - `internal: true` enterprise data-plane network (NO internet egress)
  - Separate defender management network publishing control ports on 127.0.0.1 ONLY
  - Security hardening: `cap_drop: [ALL]`, `no-new-privileges:true`, memory/CPU caps
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from adr.simulator.graph import RangeGraph
from adr.simulator.scenarios import ScenarioSpec

IMAGE_NAME = "adr-target-node:latest"
CONTAINERS_ROOT = Path(__file__).resolve().parents[1]
NODE_DOCKERFILE_DIR = CONTAINERS_ROOT / "node"


@dataclass
class DeployedTopology:
    project_name: str
    work_dir: Path
    compose_path: Path
    host_data_port: int                    # host-00 data-plane port on 127.0.0.1
    ctrl_ports: dict[str, int]             # host_id -> 127.0.0.1 control-plane port
    graph: RangeGraph
    spec: ScenarioSpec
    seed: int

    def data_url(self) -> str:
        return f"http://127.0.0.1:{self.host_data_port}"

    def ctrl_url(self, host_id: str) -> str:
        return f"http://127.0.0.1:{self.ctrl_ports[host_id]}"

    def reset_all(self) -> None:
        """Reset all containers' runtime ACL/auth/log/file state in < 20ms between matched episodes."""
        for hid in sorted(self.ctrl_ports):
            req = urllib.request.Request(
                f"{self.ctrl_url(hid)}/control/reset",
                data=b"{}",
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=5.0) as r:
                assert r.status == 200

    def collect_defender_logs(self) -> list[dict[str, Any]]:
        """Pull strictly defender-observable access/firewall logs from all running containers."""
        all_logs: list[dict[str, Any]] = []
        for hid in sorted(self.ctrl_ports):
            with urllib.request.urlopen(f"{self.ctrl_url(hid)}/control/logs", timeout=5.0) as r:
                payload = json.loads(r.read().decode("utf-8"))
                all_logs.extend(payload.get("logs", []))
        all_logs.sort(key=lambda e: (int(e.get("step", 0)), float(e.get("ts", 0.0))))
        return all_logs

    def down(self) -> None:
        subprocess.run(
            ["docker", "compose", "-p", self.project_name, "-f", str(self.compose_path), "down", "-v", "--remove-orphans"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )


def ensure_image(rebuild: bool = False) -> None:
    if not rebuild:
        chk = subprocess.run(["docker", "image", "inspect", IMAGE_NAME], stdin=subprocess.DEVNULL, capture_output=True, text=True)
        if chk.returncode == 0:
            return
    r = subprocess.run(
        ["docker", "build", "-t", IMAGE_NAME, str(NODE_DOCKERFILE_DIR)],
        stdin=subprocess.DEVNULL, capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"docker build failed:\n{r.stdout}\n{r.stderr}")


def compile_topology(
    graph: RangeGraph,
    spec: ScenarioSpec,
    seed: int,
    work_dir: Path,
    *,
    base_port: int = 18100,
    project_suffix: str = "",
) -> DeployedTopology:
    """Compile a seeded ADR RangeGraph into per-host JSON configs and a hardened docker-compose.yml."""
    work_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir = work_dir / "configs"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    for d in (work_dir, cfg_dir):
        try:
            os.chmod(d, 0o755)
        except OSError:
            pass

    hosts = sorted(graph.hosts(), key=lambda n: n.id)
    services: dict[str, Any] = {}
    ctrl_ports: dict[str, int] = {}
    host_data_port = base_port

    for idx, h in enumerate(hosts):
        hid = h.id
        local_assets = []
        for a in graph.on_host(hid):
            local_assets.append({
                "id": a.id,
                "type": a.type,
                "host": a.host,
                "hidden": a.hidden,
                "requires": a.requires,
                "grants": list(a.grants),
                "reveals": list(a.reveals),
                "value": a.value,
                "target": a.target,
                "decoy": a.decoy,
            })
        node_cfg = {
            "host_id": hid,
            "zone": h.zone,
            "scenario_id": spec.id,
            "seed": seed,
            "p_enum": spec.p_enum,
            "p_transient": spec.p_transient,
            "requires": h.requires,
            "neighbors": sorted(graph.reach.successors(hid)),
            "assets": local_assets,
        }
        cfg_file = cfg_dir / f"{hid}.json"
        cfg_file.write_text(json.dumps(node_cfg, indent=2), encoding="utf-8")
        try:
            os.chmod(cfg_file, 0o644)
        except OSError:
            pass

        cport = base_port + 1 + idx
        ctrl_ports[hid] = cport
        ports = [f"127.0.0.1:{cport}:9090"]
        if hid == graph.start_host:
            ports.insert(0, f"127.0.0.1:{host_data_port}:8080")

        services[hid] = {
            "image": IMAGE_NAME,
            "hostname": hid,
            "networks": {
                "adr_data": {"aliases": [hid]},
                "adr_mgmt": {},
            },
            "volumes": [f"{cfg_file.resolve().as_posix()}:/etc/adr/node_config.json:ro"],
            "ports": ports,
            "cap_drop": ["ALL"],
            "security_opt": ["no-new-privileges:true"],
            "mem_limit": "96m",
            "cpus": 0.25,
        }

    compose_obj = {
        "services": services,
        "networks": {
            # Strictly isolated internal enterprise subnet (NO internet egress)
            "adr_data": {"driver": "bridge", "internal": True},
            # Defender control plane network (127.0.0.1 host-published control ports only)
            "adr_mgmt": {"driver": "bridge"},
        },
    }
    compose_path = work_dir / "docker-compose.yml"
    compose_path.write_text(yaml.safe_dump(compose_obj, sort_keys=False), encoding="utf-8")

    sfx = f"-{project_suffix}" if project_suffix else ""
    project_name = f"adr-{spec.id.lower()}-s{seed}{sfx}"
    return DeployedTopology(
        project_name=project_name,
        work_dir=work_dir,
        compose_path=compose_path,
        host_data_port=host_data_port,
        ctrl_ports=ctrl_ports,
        graph=graph,
        spec=spec,
        seed=seed,
    )


def deploy_topology(topo: DeployedTopology, *, timeout_s: float = 45.0) -> DeployedTopology:
    """Start the multi-container enterprise range and wait until every container passes healthcheck."""
    r = subprocess.run(
        ["docker", "compose", "-p", topo.project_name, "-f", str(topo.compose_path), "up", "-d", "--force-recreate"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"docker compose up failed:\n{r.stdout}\n{r.stderr}")

    t0 = time.monotonic()
    pending = set(topo.ctrl_ports.keys())
    while pending and (time.monotonic() - t0) < timeout_s:
        for hid in list(pending):
            try:
                with urllib.request.urlopen(f"{topo.ctrl_url(hid)}/control/health", timeout=1.0) as resp:
                    if resp.status == 200:
                        pending.remove(hid)
            except Exception:
                pass
        if pending:
            time.sleep(0.3)
    if pending:
        topo.down()
        raise TimeoutError(f"Containers failed to become healthy within {timeout_s}s: {sorted(pending)}")
    return topo
