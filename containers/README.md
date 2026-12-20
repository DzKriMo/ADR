# ADR-Docker: Containerised Multi-Host Enterprise Range

`containers/` implements **ADR-Docker**, a real isolated multi-container Docker enterprise
range that compiles any seeded ADR topology (`S1`, `S2`, `S3`) into live Linux containers
for **zero-shot Sim-to-Real validation** of defender-observable telemetry and memory
detection — without modifying the frozen `prereg-v1` symbolic simulator in `src/adr/`.

## Architecture

- **One isolated Linux container per host (`host-00` .. `host-0N`)**: built from
  `containers/node/Dockerfile` (`python:3.12-alpine`, unprivileged user `adr`).
- **Dual-plane network isolation**:
  - **Data plane (`adr_data`, `internal: true`, TCP `:8080`)**: zero internet egress.
    Every attacker verb executes real HTTP requests through `host-00 /relay` across
    internal Docker DNS to target host containers, reading real mock dataset/store JSON
    files from `/var/adr/files/*.json`.
  - **Defender control plane (`adr_mgmt`, `127.0.0.1`-only host ports, TCP `:9090`)**:
    enforces live Blue Defender interventions (`/control/isolate`, `/control/block_edge`,
    `/control/revoke_cred`, `/control/escalate`, `/control/insert_decoy`) and exposes
    strictly defender-observable HTTP/firewall logs (`/var/log/adr/access.jsonl`) with
    **zero** attacker-side productivity ground truth (`p_t`).
- **Container hardening**: `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`,
  `mem_limit: 96m`, `cpus: 0.25`.

## Usage

```bash
# Build target node image
docker build -t adr-target-node:latest containers/node

# Run hardening, log-privacy, and live multi-container integration tests
pytest -v tests/test_docker_range.py

# Run Tier-1 Sim-to-Real validation campaign on untouched validation-split seeds
PYTHONPATH=src:containers python -m adr_docker.runner \
    --experiment-id docker-sim2real-val5 \
    --scenarios S1 S2 --n-val-seeds 5 \
    --attackers A0 ARND A1W A1W10 A1W30 A1 \
    --defenders D0 D1 D2
```
