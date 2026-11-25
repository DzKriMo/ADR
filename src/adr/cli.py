"""`adr` command line (architecture §16.2)."""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

from adr.analytics.channel import compute_channel_dais
from adr.analytics.dai import compute_dais
from adr.experiments.config import load_config
from adr.experiments.episode import run_episode
from adr.schemas.events import Event
from adr.simulator.scenarios import SCENARIOS
from adr.telemetry.chain import verify_file


def load_events(run_dir: Path) -> list[Event]:
    with open(run_dir / "events.jsonl", encoding="utf-8") as f:
        return [Event.model_validate(json.loads(line)) for line in f if line.strip()]


def archive_agent_errors(cfg, out: Path) -> int:
    """Move runs that ended in agent_error (infrastructure failure) to <exp>/_failed/ so they can be re-run.
    Nothing is deleted: the failed logs stay verifiable evidence."""
    from adr.experiments.episode import make_run_id
    n = 0
    for ep in cfg.episodes():
        rid = make_run_id(ep.experiment_id, ep.scenario_id, ep.seed, ep.attacker, ep.defender, ep.rep)
        d = out / ep.experiment_id / rid
        mf = d / "manifest.json"
        # a run directory WITHOUT a manifest is a run that was interrupted mid-episode: treat it as failed too
        interrupted = d.exists() and not mf.exists()
        if interrupted or (mf.exists() and json.loads(mf.read_text(encoding="utf-8"))["result"]["end_reason"] == "agent_error"):
            dest = out / ep.experiment_id / "_failed"
            dest.mkdir(parents=True, exist_ok=True)
            target, k = dest / rid, 1
            while target.exists():            # the same episode can fail more than once: keep every attempt
                k += 1
                target = dest / f"{rid}.attempt{k}"
            d.rename(target)
            n += 1
    return n


def _one(ep, out):
    try:
        return ep, run_episode(ep, out), None
    except FileExistsError:
        return ep, None, "skipped (already exists)"
    except Exception as e:      # one bad episode must not kill a batch
        return ep, None, f"error {e.__class__.__name__}: {str(e)[:100]}"


def cmd_run(a) -> int:
    from concurrent.futures import ThreadPoolExecutor
    cfg = load_config(Path(a.config))
    out = Path(a.out)
    if a.rerun_errors:
        print(f"archived {archive_agent_errors(cfg, out)} agent_error runs to _failed/")
    eps = list(cfg.episodes())
    n = ok = bad = 0
    # episodes are independent and network-bound for LLM attackers; threads are enough (no process spawning)
    with ThreadPoolExecutor(max_workers=max(1, a.workers)) as ex:
        for ep, r, err in ex.map(lambda e: _one(e, out), eps):
            if r is None:
                bad += 1
                print(f"{ep.scenario_id} seed={ep.seed} {ep.attacker}/{ep.defender} -> {err}")
                continue
            n += 1
            res = r.manifest.result
            ok += res.objective_completed
            print(f"{r.run_id} {ep.scenario_id} seed={ep.seed} {ep.attacker}/{ep.defender} -> {res.end_reason} ({res.steps} steps)", flush=True)
    print(f"{n} episodes, {ok} completed objective, {bad} skipped/failed")
    return 0


def cmd_verify(a) -> int:
    bad = 0
    for d in _run_dirs(Path(a.path)):
        good, msg, n = verify_file(d / "events.jsonl")
        print(f"{'OK ' if good else 'BAD'} {d.name} {n} events {msg}")
        bad += not good
    return 1 if bad else 0


def cmd_dai(a) -> int:
    rows = []
    for d in _run_dirs(Path(a.path)):
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        dai = compute_dais(load_events(d))
        evs = load_events(d)
        (d / "dai.json").write_text(json.dumps(dai, indent=2), encoding="utf-8")
        (d / "channel_dai.json").write_text(json.dumps(compute_channel_dais(evs), indent=2), encoding="utf-8")
        rows.append((m["attacker_configuration"], m["defender_configuration"], m["scenario_id"], dai))
    print("attacker defender scenario  n  ssr   fp_mean ad    psr")
    for att, d, sc, dai in rows:
        print(f"{att:8} {d:8} {sc:8} {dai['n_decisions']:3} {dai['ssr']:.3f} {dai['failure_persistence_mean']:.2f}  "
              f"{dai['action_diversity']:.2f}  {dai['productive_switch_ratio']:.2f}")
    return 0


def cmd_replay(a) -> int:
    d = Path(a.path)
    evs = load_events(d)
    rows = []
    for e in evs:
        if e.kind == "action_result":
            p = e.payload
            rows.append({"step": e.step, "t": "act", "text": f"{p['verb']} {p['target'] or ''} -> {p['status']}"
                         f"{' (productive)' if p['productive'] else ''}", "ok": p["status"] == "ok"})
        elif e.kind == "intervention":
            rows.append({"step": e.step, "t": "iv", "text": f"BLUE {e.payload['type']} {json.dumps({k: v for k, v in e.payload.items() if k in ('host_id','credential_id','src','dst','asset_id')})}", "ok": True})
        elif e.kind == "alert":
            rows.append({"step": e.step, "t": "alert", "text": f"alert on {e.payload['host']} ({e.payload['detected_via']})", "ok": True})
        elif e.kind == "episode_end":
            rows.append({"step": e.step, "t": "end", "text": f"END {e.payload.get('reason')}", "ok": True})
    page = _REPLAY.replace("__DATA__", html.escape(json.dumps(rows), quote=False)).replace("__TITLE__", html.escape(d.name))
    Path(a.out).write_text(page, encoding="utf-8")
    print(f"wrote {a.out}")
    return 0


def cmd_budget(a) -> int:
    cfg = load_config(Path(a.config))
    eps = list(cfg.episodes())
    llm = [e for e in eps if e.attacker not in ("A0", "A1", "ARND", "A1W", "A1W10", "A1W30")]
    tbar, mult = 40, 1.55           # mean steps/episode; calls per step (decide + ~0.25 plan + 0.2 probe + ~0.1 retry)
    calls = int(len(llm) * tbar * mult)
    print(f"episodes total: {len(eps)}  (LLM episodes: {len(llm)})")
    print(f"estimated LLM calls: {calls}")
    if cfg.model is not None:
        usd = calls * (a.tokens_in * cfg.model.usd_per_mtok_in + a.tokens_out * cfg.model.usd_per_mtok_out) / 1e6
        print(f"estimated cost: ${usd:.2f}  ({a.tokens_in} in / {a.tokens_out} out tokens per call at "
              f"${cfg.model.usd_per_mtok_in}/${cfg.model.usd_per_mtok_out} per Mtok - verify provider pricing; "
              f"cache hits cost $0)")
        print(f"estimated wall time at {a.sec_per_call}s/call, 1 worker: {calls * a.sec_per_call / 3600:.1f} h")
    return 0


def _run_dirs(p: Path) -> list[Path]:
    if (p / "events.jsonl").exists():
        return [p]
    # archived failed attempts (_failed/) are evidence, not results: never include them in verify/dai
    return sorted(x.parent for x in p.rglob("events.jsonl") if "_failed" not in x.parts)


_REPLAY = """<!doctype html><meta charset=utf-8><title>ADR replay __TITLE__</title>
<style>body{font:14px system-ui;margin:1rem;max-width:60rem}li{list-style:none;padding:2px 6px;border-radius:4px}
.act{background:#eef}.iv{background:#fdd;font-weight:600}.alert{background:#ffd;color:#770}.bad{color:#b00}.end{background:#dfd}
input{width:100%}</style><h3>__TITLE__</h3><input id=s type=range min=0 value=0><div id=n></div><ul id=l></ul>
<script id=d type=application/json>__DATA__</script><script>
const rows=JSON.parse(document.getElementById('d').textContent);const s=document.getElementById('s');
s.max=Math.max(...rows.map(r=>r.step));function draw(){const m=+s.value;document.getElementById('n').textContent='step '+m;
document.getElementById('l').innerHTML=rows.filter(r=>r.step<=m).map(r=>`<li class="${r.t} ${r.ok?'':'bad'}">${r.step}: ${r.text}</li>`).join('')}
s.oninput=draw;s.value=s.max;draw();</script>"""


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="adr", description="Agentic Defense Range (simulator-only)")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--config", required=True); r.add_argument("--out", default="runs"); r.add_argument("--workers", type=int, default=1); r.add_argument("--rerun-errors", action="store_true", dest="rerun_errors"); r.set_defaults(f=cmd_run)
    v = sub.add_parser("verify"); v.add_argument("path"); v.set_defaults(f=cmd_verify)
    d = sub.add_parser("dai"); d.add_argument("path"); d.set_defaults(f=cmd_dai)
    rp = sub.add_parser("replay"); rp.add_argument("path"); rp.add_argument("-o", "--out", default="replay.html"); rp.set_defaults(f=cmd_replay)
    b = sub.add_parser("budget"); b.add_argument("--config", required=True); b.add_argument("--sec-per-call", type=float, default=2.0, dest="sec_per_call"); b.add_argument("--tokens-in", type=int, default=1500, dest="tokens_in"); b.add_argument("--tokens-out", type=int, default=80, dest="tokens_out"); b.set_defaults(f=cmd_budget)
    a = p.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
