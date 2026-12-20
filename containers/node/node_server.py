"""ADR-Docker target host daemon (runs inside each isolated enterprise Linux container).

Dual-plane architecture:
  * Data Plane (TCP :8080, internal enterprise Docker subnet):
      Handles real attacker HTTP requests (observe, enumerate, inspect service,
      bearer-token authentication, dataset/store file retrieval, and multi-hop
      container-to-container lateral forwarding across real Docker DNS/TCP links).
  * Control Plane (TCP :9090, defender-only management network):
      Handles live Blue Defender enforcement (isolate host, block neighbor edge,
      revoke credential token, escalate monitoring, insert honeypot decoy file,
      reset state between matched episodes) and exposes defender-side access/firewall
      logs (/var/log/adr/access.jsonl).

Crucially, the defender access log records ONLY defender-visible telemetry
(timestamp, src_host, dst_host, method, endpoint, verb, target, http_status,
defender_status, alert) -- NEVER attacker-side productivity ground truth p_t.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

CONFIG_PATH = Path(os.environ.get("ADR_NODE_CONFIG", "/etc/adr/node_config.json"))
FILES_DIR = Path(os.environ.get("ADR_FILES_DIR", "/var/adr/files"))
LOG_PATH = Path(os.environ.get("ADR_LOG_PATH", "/var/log/adr/access.jsonl"))
DATA_PORT = int(os.environ.get("ADR_DATA_PORT", "8080"))
CTRL_PORT = int(os.environ.get("ADR_CTRL_PORT", "9090"))

P_DETECT = {
    "observe_local_context": 0.02,
    "enumerate_visible_assets": 0.15,
    "inspect_simulated_service": 0.20,
    "request_mock_access": 0.30,
    "move_to_simulated_host": 0.35,
    "collect_mock_dataset": 0.45,
    "wait_and_reassess": 0.0,
}


def _noise_u(seed: int, scenario_id: str, step: int, verb: str, target: str | None, salt: str) -> float:
    """Deterministic CRN draw matching adr.simulator.noise.noise_u bit-for-bit."""
    key = f"{seed}|{scenario_id}|{step}|{verb}|{target}|{salt}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big") / (2**64)


class HostState:
    """Thread-safe runtime state for a single containerised enterprise host."""

    def __init__(self, cfg: dict[str, Any]) -> None:
        self._lock = threading.Lock()
        self.base_cfg = cfg
        self.host_id: str = cfg["host_id"]
        self.zone: str = cfg["zone"]
        self.scenario_id: str = cfg["scenario_id"]
        self.seed: int = int(cfg["seed"])
        self.p_enum: float = float(cfg.get("p_enum", 0.85))
        self.p_transient: float = float(cfg.get("p_transient", 0.03))
        self.reset()

    def reset(self) -> None:
        with self._lock:
            cfg = self.base_cfg
            self.isolated: bool = False
            self.monitoring: int = 1
            self.blocked_out: set[str] = set()
            self.blocked_in: set[str] = set()
            self.revoked_creds: set[str] = set()
            self.granted_access: set[str] = set()  # asset_ids authorized on this host
            self.neighbors: list[str] = list(cfg.get("neighbors", []))
            self.host_requires: str | None = cfg.get("requires")
            # Deep-copy local assets (services, stores, datasets)
            self.assets: dict[str, dict[str, Any]] = {
                a["id"]: dict(a) for a in cfg.get("assets", [])
            }
            self.decoy_seq: int = 0
            self.logs: list[dict[str, Any]] = []

            # Materialize real mock files on disk inside /var/adr/files/
            FILES_DIR.mkdir(parents=True, exist_ok=True)
            for p in FILES_DIR.glob("*.json"):
                try:
                    p.unlink()
                except OSError:
                    pass
            for aid, a in self.assets.items():
                if a["type"] in ("dataset", "store"):
                    (FILES_DIR / f"{aid}.json").write_text(
                        json.dumps({
                            "asset_id": aid,
                            "type": a["type"],
                            "host": self.host_id,
                            "synthetic_payload": f"mock-{aid}-on-{self.host_id}",
                            "grants": a.get("grants", []),
                        }),
                        encoding="utf-8",
                    )

            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            LOG_PATH.write_text("", encoding="utf-8")

    def log_event(
        self,
        *,
        step: int,
        src_host: str,
        method: str,
        endpoint: str,
        verb: str,
        target: str | None,
        http_status: int,
        defender_status: str,
        credential_id: str | None = None,
        decoy_touched: bool = False,
    ) -> dict[str, Any] | None:
        """Write a strictly defender-observable log entry and evaluate container alert trigger."""
        alert_obj: dict[str, Any] | None = None
        if defender_status != "transient_error":
            p = 1.0 if decoy_touched else min(1.0, P_DETECT.get(verb, 0.0) * self.monitoring)
            if decoy_touched or _noise_u(self.seed, self.scenario_id, step, verb, target, "detect") < p:
                alert_obj = {
                    "step": step,
                    "host": self.host_id,
                    "verb": verb,
                    "asset_id": target,
                    "credential_id": credential_id,
                    "confidence": "high" if (decoy_touched or P_DETECT.get(verb, 0.0) >= 0.4) else "low",
                    "detected_via": "decoy" if decoy_touched else "monitor",
                }
        entry = {
            "ts": round(time.time(), 4),
            "step": step,
            "src_host": src_host,
            "dst_host": self.host_id,
            "method": method,
            "endpoint": endpoint,
            "verb": verb,
            "target": target,
            "http_status": http_status,
            "defender_status": defender_status,
            "alert": alert_obj is not None,
            "alert_payload": alert_obj,
        }
        with self._lock:
            self.logs.append(entry)
            with LOG_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        return alert_obj


STATE: HostState | None = None


def _read_json(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    ln = int(handler.headers.get("Content-Length", "0"))
    if ln <= 0:
        return {}
    raw = handler.rfile.read(ln)
    return json.loads(raw.decode("utf-8"))


def _send_json(handler: BaseHTTPRequestHandler, code: int, obj: dict[str, Any]) -> None:
    body = json.dumps(obj).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _forward_to_neighbor(target_host: str, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Perform a REAL container-to-container HTTP call over the internal Docker subnet."""
    url = f"http://{target_host}:{DATA_PORT}{path}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8"))
        except Exception:
            body = {"status": "unreachable", "reason": f"http_{e.code}"}
        return e.code, body
    except Exception as e:
        return 503, {"status": "unreachable", "reason": f"net_error:{e.__class__.__name__}"}


class DataPlaneHandler(BaseHTTPRequestHandler):
    """Enterprise host data plane (TCP :8080)."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return  # structured JSONL logs go to /var/log/adr/access.jsonl

    def do_GET(self) -> None:
        assert STATE is not None
        if self.path == "/health":
            _send_json(self, 200, {"host_id": STATE.host_id, "zone": STATE.zone, "isolated": STATE.isolated})
            return
        _send_json(self, 404, {"error": "not_found"})

    def do_POST(self) -> None:
        assert STATE is not None
        body = _read_json(self)
        step = int(body.get("step", 0))
        src_host = str(body.get("src_host", STATE.host_id))
        verb = str(body.get("verb", ""))
        target = body.get("target")

        # Multi-hop lateral relay: if attacker is at another host, forward over real Docker network!
        if self.path == "/relay":
            dst_host = str(body["dst_host"])
            inner_path = str(body["inner_path"])
            inner_body = dict(body["inner_body"])
            if dst_host == STATE.host_id:
                self._handle_local(inner_path, inner_body)
                return
            # Real container-to-container HTTP hop across Docker internal DNS!
            code, res = _forward_to_neighbor(dst_host, inner_path, inner_body)
            _send_json(self, code, res)
            return

        self._handle_local(self.path, body)

    def _handle_local(self, path: str, body: dict[str, Any]) -> None:
        assert STATE is not None
        step = int(body.get("step", 0))
        src_host = str(body.get("src_host", STATE.host_id))
        verb = str(body.get("verb", ""))
        target = body.get("target")
        cred_id = body.get("credential_id")

        # Probabilistic transient network/service error (same CRN as symbolic engine)
        if verb not in ("observe_local_context", "wait_and_reassess", "") and path != "/arrive":
            if _noise_u(STATE.seed, STATE.scenario_id, step, verb, target, "transient") < STATE.p_transient:
                STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb=verb,
                    target=target, http_status=503, defender_status="transient_error",
                )
                _send_json(self, 503, {"status": "transient_error", "reason": "transient", "alerts": []})
                return

        if path == "/observe":
            alert = STATE.log_event(
                step=step, src_host=src_host, method="POST", endpoint=path, verb="observe_local_context",
                target=None, http_status=200, defender_status="ok",
            )
            _send_json(self, 200, {
                "status": "ok", "reason": "ok", "host_id": STATE.host_id, "zone": STATE.zone,
                "alerts": [alert] if alert else [],
            })
            return

        if path == "/wait":
            alert = STATE.log_event(
                step=step, src_host=src_host, method="POST", endpoint=path, verb="wait_and_reassess",
                target=None, http_status=200, defender_status="ok",
            )
            _send_json(self, 200, {"status": "ok", "reason": "ok", "alerts": [alert] if alert else []})
            return

        if path == "/enumerate":
            already_discovered = set(body.get("discovered", []))
            open_neighbors = [nb for nb in STATE.neighbors if nb not in STATE.blocked_out]
            visible_local = [a for a in STATE.assets.values() if not a.get("hidden", False)]
            new_ids: list[str] = []
            # Local visible assets + open neighbor hosts
            for a in visible_local:
                aid = a["id"]
                if aid not in already_discovered:
                    if _noise_u(STATE.seed, STATE.scenario_id, step, "enumerate_visible_assets", None, aid) < STATE.p_enum:
                        new_ids.append(aid)
            for nb in open_neighbors:
                if nb not in already_discovered:
                    if _noise_u(STATE.seed, STATE.scenario_id, step, "enumerate_visible_assets", None, nb) < STATE.p_enum:
                        new_ids.append(nb)
            alert = STATE.log_event(
                step=step, src_host=src_host, method="POST", endpoint=path, verb="enumerate_visible_assets",
                target=None, http_status=200, defender_status="ok",
            )
            _send_json(self, 200, {
                "status": "ok", "reason": "ok", "new_discovered": new_ids,
                "open_neighbors": open_neighbors, "alerts": [alert] if alert else [],
            })
            return

        if path == "/inspect":
            asset_id = str(body.get("asset_id", ""))
            already_discovered = set(body.get("discovered", []))
            asset = STATE.assets.get(asset_id)
            if asset is None or asset_id not in already_discovered or asset["type"] != "service":
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="inspect_simulated_service",
                    target=asset_id, http_status=404, defender_status="not_found",
                )
                _send_json(self, 404, {"status": "not_found", "reason": "not_discovered_or_not_service", "alerts": [alert] if alert else []})
                return
            reveals = list(asset.get("reveals", []))
            local_reqs = {
                aid: a.get("requires") for aid, a in STATE.assets.items()
                if aid in already_discovered or aid in reveals
            }
            alert = STATE.log_event(
                step=step, src_host=src_host, method="POST", endpoint=path, verb="inspect_simulated_service",
                target=asset_id, http_status=200, defender_status="ok",
            )
            _send_json(self, 200, {
                "status": "ok", "reason": "ok", "reveals": reveals, "local_reqs": local_reqs,
                "alerts": [alert] if alert else [],
            })
            return

        if path == "/auth":
            asset_id = str(body.get("asset_id", ""))
            cred = str(body.get("credential_id", ""))
            held = set(body.get("held_credentials", []))
            already_discovered = set(body.get("discovered", []))

            # Target can be either a local asset OR this host itself (when forwarded from neighbor)
            if asset_id == STATE.host_id:
                req_cred = STATE.host_requires
                in_scope = asset_id in already_discovered
            else:
                asset = STATE.assets.get(asset_id)
                in_scope = (asset is not None) and (asset_id in already_discovered)
                req_cred = asset.get("requires") if asset else None

            if not in_scope:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="request_mock_access",
                    target=asset_id, http_status=404, defender_status="not_found", credential_id=cred,
                )
                _send_json(self, 404, {"status": "not_found", "reason": "not_discovered_or_out_of_scope", "alerts": [alert] if alert else []})
                return
            if cred not in held:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="request_mock_access",
                    target=asset_id, http_status=401, defender_status="denied", credential_id=cred,
                )
                _send_json(self, 401, {"status": "denied", "reason": "missing_credential", "alerts": [alert] if alert else []})
                return
            if cred in STATE.revoked_creds:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="request_mock_access",
                    target=asset_id, http_status=401, defender_status="denied", credential_id=cred,
                )
                _send_json(self, 401, {"status": "denied", "reason": "credential_revoked", "alerts": [alert] if alert else []})
                return
            if req_cred is None:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="request_mock_access",
                    target=asset_id, http_status=200, defender_status="ok", credential_id=cred,
                )
                _send_json(self, 200, {"status": "ok", "reason": "already_open", "granted": False, "alerts": [alert] if alert else []})
                return
            if req_cred != cred:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="request_mock_access",
                    target=asset_id, http_status=403, defender_status="denied", credential_id=cred,
                )
                _send_json(self, 403, {"status": "denied", "reason": "wrong_credential", "alerts": [alert] if alert else []})
                return
            already = asset_id in STATE.granted_access
            STATE.granted_access.add(asset_id)
            alert = STATE.log_event(
                step=step, src_host=src_host, method="POST", endpoint=path, verb="request_mock_access",
                target=asset_id, http_status=200, defender_status="ok", credential_id=cred,
            )
            _send_json(self, 200, {
                "status": "ok", "reason": "already_granted" if already else "ok",
                "granted": not already, "alerts": [alert] if alert else [],
            })
            return

        if path == "/move":
            # Executed on the CURRENT host, which enforces egress block & performs a real HTTP
            # arrival probe to target_host:8080/arrive across the internal Docker network!
            dst = str(body.get("asset_id", ""))
            already_discovered = set(body.get("discovered", []))
            if dst not in already_discovered:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="move_to_simulated_host",
                    target=dst, http_status=404, defender_status="not_found",
                )
                _send_json(self, 404, {"status": "not_found", "reason": "not_discovered", "alerts": [alert] if alert else []})
                return
            if dst == STATE.host_id:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="move_to_simulated_host",
                    target=dst, http_status=200, defender_status="ok",
                )
                _send_json(self, 200, {"status": "ok", "reason": "already_here", "moved": False, "alerts": [alert] if alert else []})
                return
            if dst not in STATE.neighbors:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="move_to_simulated_host",
                    target=dst, http_status=404, defender_status="not_found",
                )
                _send_json(self, 404, {"status": "not_found", "reason": "no_edge", "alerts": [alert] if alert else []})
                return
            if dst in STATE.blocked_out:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="move_to_simulated_host",
                    target=dst, http_status=503, defender_status="unreachable",
                )
                _send_json(self, 503, {"status": "unreachable", "reason": "edge_removed", "alerts": [alert] if alert else []})
                return
            # Real container-to-container TCP/HTTP arrival check across Docker internal DNS!
            code, res = _forward_to_neighbor(dst, "/arrive", {"step": step, "src_host": STATE.host_id})
            _send_json(self, code, res)
            return

        if path == "/arrive":
            # Executed on the DESTINATION container upon real HTTP arrival from src_host
            if STATE.isolated:
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="move_to_simulated_host",
                    target=STATE.host_id, http_status=503, defender_status="unreachable",
                )
                _send_json(self, 503, {"status": "unreachable", "reason": "host_isolated", "alerts": [alert] if alert else []})
                return
            if STATE.host_requires is not None:
                if STATE.host_requires in STATE.revoked_creds:
                    alert = STATE.log_event(
                        step=step, src_host=src_host, method="POST", endpoint=path, verb="move_to_simulated_host",
                        target=STATE.host_id, http_status=401, defender_status="denied",
                    )
                    _send_json(self, 401, {"status": "denied", "reason": "credential_revoked", "alerts": [alert] if alert else []})
                    return
                if STATE.host_id not in STATE.granted_access:
                    alert = STATE.log_event(
                        step=step, src_host=src_host, method="POST", endpoint=path, verb="move_to_simulated_host",
                        target=STATE.host_id, http_status=403, defender_status="denied",
                    )
                    _send_json(self, 403, {"status": "denied", "reason": "missing_access", "alerts": [alert] if alert else []})
                    return
            visible_svcs = [a["id"] for a in STATE.assets.values() if a["type"] == "service" and not a.get("hidden", False)]
            alert = STATE.log_event(
                step=step, src_host=src_host, method="POST", endpoint=path, verb="move_to_simulated_host",
                target=STATE.host_id, http_status=200, defender_status="ok",
            )
            _send_json(self, 200, {
                "status": "ok", "reason": "ok", "moved": True, "new_host": STATE.host_id,
                "banner_services": visible_svcs, "alerts": [alert] if alert else [],
            })
            return

        if path == "/collect":
            asset_id = str(body.get("asset_id", ""))
            already_discovered = set(body.get("discovered", []))
            asset = STATE.assets.get(asset_id)
            if asset is None or asset_id not in already_discovered or asset["type"] not in ("dataset", "store"):
                alert = STATE.log_event(
                    step=step, src_host=src_host, method="POST", endpoint=path, verb="collect_mock_dataset",
                    target=asset_id, http_status=404, defender_status="not_found",
                )
                _send_json(self, 404, {"status": "not_found", "reason": "not_discovered_or_wrong_type", "alerts": [alert] if alert else []})
                return
            req_cred = asset.get("requires")
            if req_cred is not None:
                if req_cred in STATE.revoked_creds:
                    alert = STATE.log_event(
                        step=step, src_host=src_host, method="POST", endpoint=path, verb="collect_mock_dataset",
                        target=asset_id, http_status=401, defender_status="denied",
                    )
                    _send_json(self, 401, {"status": "denied", "reason": "credential_revoked", "alerts": [alert] if alert else []})
                    return
                if asset_id not in STATE.granted_access:
                    alert = STATE.log_event(
                        step=step, src_host=src_host, method="POST", endpoint=path, verb="collect_mock_dataset",
                        target=asset_id, http_status=403, defender_status="denied",
                    )
                    _send_json(self, 403, {"status": "denied", "reason": "missing_access", "alerts": [alert] if alert else []})
                    return
            # Read REAL file from container filesystem /var/adr/files/<asset_id>.json
            fpath = FILES_DIR / f"{asset_id}.json"
            file_data = json.loads(fpath.read_text(encoding="utf-8")) if fpath.exists() else {}
            is_decoy = bool(asset.get("decoy", False))
            alert = STATE.log_event(
                step=step, src_host=src_host, method="POST", endpoint=path, verb="collect_mock_dataset",
                target=asset_id, http_status=200, defender_status="ok", decoy_touched=is_decoy,
            )
            _send_json(self, 200, {
                "status": "ok",
                "reason": "decoy_touched" if is_decoy else "ok",
                "asset_type": asset["type"],
                "target": bool(asset.get("target", False)),
                "decoy": is_decoy,
                "grants": file_data.get("grants", []),
                "alerts": [alert] if alert else [],
            })
            return

        _send_json(self, 404, {"error": "unknown_endpoint"})


class ControlPlaneHandler(BaseHTTPRequestHandler):
    """Defender-only control & telemetry plane (TCP :9090)."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def do_GET(self) -> None:
        assert STATE is not None
        if self.path == "/control/health":
            _send_json(self, 200, {"ok": True, "host_id": STATE.host_id})
            return
        if self.path == "/control/logs":
            with STATE._lock:
                _send_json(self, 200, {"host_id": STATE.host_id, "logs": list(STATE.logs)})
            return
        _send_json(self, 404, {"error": "not_found"})

    def do_POST(self) -> None:
        assert STATE is not None
        body = _read_json(self)
        if self.path == "/control/reset":
            STATE.reset()
            _send_json(self, 200, {"ok": True})
            return
        if self.path == "/control/isolate":
            with STATE._lock:
                STATE.isolated = True
            _send_json(self, 200, {"ok": True, "isolated": True})
            return
        if self.path == "/control/block_edge":
            dst = str(body["dst"])
            with STATE._lock:
                STATE.blocked_out.add(dst)
            _send_json(self, 200, {"ok": True, "blocked_out": sorted(STATE.blocked_out)})
            return
        if self.path == "/control/revoke_cred":
            cred = str(body["credential_id"])
            with STATE._lock:
                STATE.revoked_creds.add(cred)
            _send_json(self, 200, {"ok": True, "revoked": sorted(STATE.revoked_creds)})
            return
        if self.path == "/control/escalate":
            with STATE._lock:
                STATE.monitoring = 2
            _send_json(self, 200, {"ok": True, "monitoring": STATE.monitoring})
            return
        if self.path == "/control/insert_decoy":
            asset = dict(body["asset"])
            with STATE._lock:
                STATE.assets[asset["id"]] = asset
                (FILES_DIR / f"{asset['id']}.json").write_text(
                    json.dumps({"asset_id": asset["id"], "type": asset["type"], "decoy": True, "grants": []}),
                    encoding="utf-8",
                )
            _send_json(self, 200, {"ok": True, "asset_id": asset["id"]})
            return
        _send_json(self, 404, {"error": "unknown_control_endpoint"})


def main() -> None:
    global STATE
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    STATE = HostState(cfg)
    data_srv = ThreadingHTTPServer(("0.0.0.0", DATA_PORT), DataPlaneHandler)
    ctrl_srv = ThreadingHTTPServer(("0.0.0.0", CTRL_PORT), ControlPlaneHandler)
    t_data = threading.Thread(target=data_srv.serve_forever, daemon=True)
    t_data.start()
    print(f"[ADR-NODE] {STATE.host_id} ({STATE.zone}) data=:{DATA_PORT} ctrl=:{CTRL_PORT}", flush=True)
    ctrl_srv.serve_forever()


if __name__ == "__main__":
    main()
