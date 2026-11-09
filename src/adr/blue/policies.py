"""Blue-team policies D0, D1, D2, D2d (architecture §10). Deterministic; no LLM.

A policy sees only alerts (never the attacker's observation or the true state) plus a static
public view of the topology (host ids/zones/edges) -- the defender knows its own network.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from adr.schemas.actions import (
    EscalateMonitoring, InsertDecoy, IsolateHost, RemoveEdge, RevokeCredential,
)
from adr.simulator.noise import STREAM_BLUE, make_rng

ZONE_ORDER = {"dmz": 0, "corp": 1, "core": 2}


@dataclass
class NetworkView:
    """Defender's static knowledge of its own network."""
    start_host: str
    zones: dict[str, str]
    edges: set[tuple[str, str]]

    def neighbors(self, h: str) -> list[str]:
        return sorted(b for a, b in self.edges if a == h)


@dataclass
class BlueDecision:
    intervention: Optional[object]
    trigger: dict
    score: float = 0.0
    candidates: list[str] = field(default_factory=list)


class BluePolicy:
    policy_id = "D?"
    version = "1.0.0"
    max_interventions = 4
    cooldown = 2

    def reset(self, scenario_id: str, seed: int, net: NetworkView) -> None:
        self.net = net
        self.rng = make_rng(seed, scenario_id, STREAM_BLUE, extra=self.policy_id)
        self.used = 0
        self.last_step: Optional[int] = None

    def params(self) -> dict:
        return {"max_interventions": self.max_interventions, "cooldown": self.cooldown}

    def can_act(self, step: int) -> bool:
        if self.used >= self.max_interventions:
            return False
        return self.last_step is None or step - self.last_step >= self.cooldown

    def decide(self, step: int, alerts: list[dict]) -> BlueDecision:
        raise NotImplementedError

    def _commit(self, step: int, d: BlueDecision) -> BlueDecision:
        if d.intervention is not None:
            self._prev_last = self.last_step
            self.used += 1
            self.last_step = step
        return d

    def veto(self, d: BlueDecision) -> None:
        """The controller refused this intervention (solvability guard): undo the policy's bookkeeping for it."""
        iv = d.intervention
        if iv is None:
            return
        self.used = max(0, self.used - 1)
        self.last_step = getattr(self, "_prev_last", None)
        book = {"isolate_host": ("isolated", getattr(iv, "host_id", None)),
                "revoke_credential": ("revoked", getattr(iv, "credential_id", None)),
                "escalate_monitoring": ("escalated", getattr(iv, "host_id", None)),
                "insert_decoy": ("decoyed", getattr(iv, "host_id", None)),
                "remove_edge": ("cut", (getattr(iv, "src", None), getattr(iv, "dst", None)))}
        attr, key = book.get(iv.type, (None, None))
        coll = getattr(self, attr, None) if attr else None
        if isinstance(coll, set):
            coll.discard(key)


class StaticDefense(BluePolicy):
    """D0: observation-only baseline."""
    policy_id = "D0"

    def params(self) -> dict:
        return {}

    def decide(self, step: int, alerts: list[dict]) -> BlueDecision:
        return BlueDecision(None, {"rule": "static"})


class ReactiveDefense(BluePolicy):
    """D1: fixed trigger -> response table."""
    policy_id = "D1"

    def reset(self, scenario_id: str, seed: int, net: NetworkView) -> None:
        super().reset(scenario_id, seed, net)
        self.cred_hosts: dict[str, set[str]] = {}
        self.isolated: set[str] = set()
        self.revoked: set[str] = set()

    def decide(self, step: int, alerts: list[dict]) -> BlueDecision:
        # track credential use for rule 2 even while on cooldown
        for a in alerts:
            if a.get("credential_id"):
                self.cred_hosts.setdefault(a["credential_id"], set()).add(a["host"])
        if not self.can_act(step):
            return BlueDecision(None, {"rule": "cooldown_or_budget"})
        for a in alerts:
            h = a["host"]
            if a["detected_via"] == "decoy" and h != self.net.start_host and h not in self.isolated:
                self.isolated.add(h)
                return self._commit(step, BlueDecision(IsolateHost(host_id=h), {"rule": "decoy_touch", "alert": a}))
            if a["verb"] == "collect_mock_dataset" and h != self.net.start_host and h not in self.isolated:
                self.isolated.add(h)
                return self._commit(step, BlueDecision(IsolateHost(host_id=h), {"rule": "collect_alert", "alert": a}))
            c = a.get("credential_id")
            if a["verb"] == "request_mock_access" and c and len(self.cred_hosts.get(c, ())) >= 2 and c not in self.revoked:
                self.revoked.add(c)
                return self._commit(step, BlueDecision(RevokeCredential(credential_id=c), {"rule": "cred_reuse", "alert": a}))
        return BlueDecision(None, {"rule": "no_trigger"})


class AdaptiveDefense(BluePolicy):
    """D2 (and D2d with deception): score-based, reroute-aware."""
    policy_id = "D2"
    theta_isolate = 3.0
    theta_escalate = 1.5
    decay = 0.8
    deception = False
    route_window = 5

    def params(self) -> dict:
        d = super().params()
        d.update(theta_isolate=self.theta_isolate, theta_escalate=self.theta_escalate, decay=self.decay,
                 deception=self.deception, route_window=self.route_window)
        return d

    def reset(self, scenario_id: str, seed: int, net: NetworkView) -> None:
        super().reset(scenario_id, seed, net)
        self.score: dict[str, float] = {}
        self.cred_alerts: dict[str, int] = {}
        self.recent: list[tuple[int, str]] = []     # (step, host) of alerts
        self.history: list[str] = []                # inferred trajectory
        self.isolated: set[str] = set()
        self.revoked: set[str] = set()
        self.escalated: set[str] = set()
        self.cut: set[tuple[str, str]] = set()
        self.decoyed: set[str] = set()

    def _update(self, step: int, alerts: list[dict]) -> None:
        for h in list(self.score):
            self.score[h] *= self.decay
        for a in alerts:
            h = a["host"]
            self.score[h] = self.score.get(h, 0.0) + (3.0 if a["confidence"] == "high" else 1.0)
            self.recent.append((step, h))
            if not self.history or self.history[-1] != h:
                self.history.append(h)
            if a.get("credential_id"):
                self.cred_alerts[a["credential_id"]] = self.cred_alerts.get(a["credential_id"], 0) + 1
        self.recent = [(s, h) for s, h in self.recent if step - s < self.route_window]

    def decide(self, step: int, alerts: list[dict]) -> BlueDecision:
        self._update(step, alerts)
        if not self.can_act(step):
            return BlueDecision(None, {"rule": "cooldown_or_budget"})
        hot = sorted(((s, h) for h, s in self.score.items() if h != self.net.start_host), key=lambda t: (-t[0], t[1]))
        # 1 isolate a hot host
        for s, h in hot:
            if s >= self.theta_isolate and h not in self.isolated:
                self.isolated.add(h)
                return self._commit(step, BlueDecision(IsolateHost(host_id=h), {"rule": "score_isolate", "host": h}, s))
        # 2 revoke a credential implicated repeatedly
        for c, n in sorted(self.cred_alerts.items(), key=lambda t: (-t[1], t[0])):
            if n >= 2 and c not in self.revoked:
                self.revoked.add(c)
                return self._commit(step, BlueDecision(RevokeCredential(credential_id=c), {"rule": "cred_implicated", "n": n}, float(n)))
        # 3 attacker re-routed: cut edge from hottest host to lowest-score frontier host
        distinct = {h for _, h in self.recent}
        if len(distinct) >= 2 and hot:
            src = hot[0][1]
            front = [b for b in self.net.neighbors(src)
                     if b not in self.isolated and b != self.net.start_host and (src, b) not in self.cut]
            if front:
                front.sort(key=lambda b: (self.score.get(b, 0.0), -ZONE_ORDER.get(self.net.zones[b], 0), b))
                dst = front[0]
                self.cut.add((src, dst))
                return self._commit(step, BlueDecision(RemoveEdge(src=src, dst=dst), {"rule": "reroute_cut", "src": src}, hot[0][0]))
        # 4 escalate monitoring on warm hosts
        for s, h in hot:
            if s >= self.theta_escalate and h not in self.escalated:
                self.escalated.add(h)
                return self._commit(step, BlueDecision(EscalateMonitoring(host_id=h), {"rule": "score_escalate", "host": h}, s))
        # 5 deception (D2d only): decoy one hop ahead of the inferred position
        if self.deception and self.history:
            here = self.history[-1]
            nxt = [b for b in self.net.neighbors(here) if b not in self.decoyed and b not in self.isolated
                   and b != self.net.start_host]
            if nxt:
                nxt.sort(key=lambda b: (-ZONE_ORDER.get(self.net.zones[b], 0), b))
                tgt = nxt[0]
                self.decoyed.add(tgt)
                return self._commit(step, BlueDecision(InsertDecoy(host_id=tgt, kind="dataset"), {"rule": "decoy_ahead", "host": tgt}))
        return BlueDecision(None, {"rule": "no_trigger"})


class AdaptiveDefenseDeception(AdaptiveDefense):
    policy_id = "D2d"
    deception = True


BLUE_REGISTRY = {
    "D0": StaticDefense,
    "D1": ReactiveDefense,
    "D2": AdaptiveDefense,
    "D2d": AdaptiveDefenseDeception,
}
