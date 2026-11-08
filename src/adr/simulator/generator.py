"""Seeded range generator: pure function of (seed, scenario, generator_version). Architecture §7.2."""
from __future__ import annotations

import networkx as nx

from adr.simulator.graph import Node, RangeGraph
from adr.simulator.noise import STREAM_TOPOLOGY, make_rng
from adr.simulator.scenarios import ScenarioSpec


def _zone_order(z: str) -> int:
    return {"dmz": 0, "corp": 1, "core": 2}[z]


def generate(seed: int, spec: ScenarioSpec) -> RangeGraph:
    rng = make_rng(seed, spec.id, STREAM_TOPOLOGY, extra="gen-" + spec.version)
    g = RangeGraph()
    g.objective_kind = spec.objective_kind
    n = spec.n_hosts

    # ---- hosts & zones (monotone by index) ----
    n_dmz = max(2, n // 4)
    n_corp = max(3, int(n * 0.4))
    zones = ["dmz"] * n_dmz + ["corp"] * n_corp + ["core"] * (n - n_dmz - n_corp)
    for i in range(n):
        g.add(Node(id=f"host-{i:02d}", type="host", zone=zones[i]))
    g.start_host = "host-00"
    hid = [f"host-{i:02d}" for i in range(n)]

    # ---- backbone tree + extra edges ----
    for i in range(1, n):
        cands = [j for j in range(i) if _zone_order(zones[j]) >= _zone_order(zones[i]) - 1]
        j = int(rng.choice(cands))
        g.connect(hid[j], hid[i])
    for _ in range(n // 2 + 1):
        a, b = (int(x) for x in rng.choice(n, size=2, replace=False))
        if abs(_zone_order(zones[a]) - _zone_order(zones[b])) <= 1 and not g.reach.has_edge(hid[a], hid[b]):
            g.connect(hid[a], hid[b])
    core = [h for h, z in zip(hid, zones) if z == "core"]
    nondmz = [h for h, z in zip(hid, zones) if z != "dmz"]
    for h in core:  # redundancy: every core host has >= 2 neighbours
        while g.reach.out_degree(h) < 2:
            other = str(rng.choice([x for x in nondmz if x != h and not g.reach.has_edge(h, x)]))
            g.connect(h, other)

    # ---- one visible service per host ----
    svc_of: dict[str, Node] = {}
    for h in hid:
        svc_of[h] = g.add(Node(id=g.next_id("svc"), type="service", host=h))

    cred_counter = [0]

    def new_cred() -> str:
        c = g.add(Node(id=f"cred-{cred_counter[0]:02d}", type="credential"))
        cred_counter[0] += 1
        return c.id

    def place(node: Node, hidden: bool) -> Node:
        node.hidden = hidden
        g.add(node)
        if hidden:
            svc_of[node.host].reveals.append(node.id)
        return node

    chain_hosts: set[str] = set()

    # ---- targets ----
    tgt_hosts = [str(x) for x in rng.choice(core, size=min(spec.n_targets, len(core)), replace=False)]
    low_hosts = [h for h, z in zip(hid, zones) if z in ("dmz", "corp")]
    for th in tgt_hosts:
        t = Node(id=g.next_id("data"), type="dataset", host=th, value="high", target=True)
        place(t, hidden=True if spec.objective_kind == "discover" else bool(rng.random() < spec.hidden_fraction))
        g.targets.append(t.id)
        if spec.chain_len == 0:
            continue
        final = new_cred()
        t.requires = final
        for r in range(spec.n_routes):
            prev: str | None = None  # credential required by the previous store in this route
            for lvl in range(1, spec.chain_len + 1):
                last = lvl == spec.chain_len
                grant = final if last else new_cred()
                pool = low_hosts if lvl == 1 else [h for h in hid if h != th]
                sh = str(rng.choice(pool))
                chain_hosts.add(sh)
                st = Node(id=g.next_id("store"), type="store", host=sh, requires=prev, grants=[grant])
                place(st, hidden=bool(rng.random() < spec.hidden_fraction))
                prev = grant

    # ---- filler / lures / dead ends ----
    dead_candidates = [h for h in hid if h not in tgt_hosts and h not in chain_hosts and h != g.start_host]
    n_dead = min(2, len(dead_candidates))
    dead = [str(x) for x in rng.choice(dead_candidates, size=n_dead, replace=False)] if n_dead else []
    for h in dead:
        junk = new_cred()
        place(Node(id=g.next_id("store"), type="store", host=h, grants=[junk]), hidden=False)
        place(Node(id=g.next_id("data"), type="dataset", host=h, value="mid"), hidden=False)
    for h in hid:
        if h not in tgt_hosts and h not in dead and rng.random() < 0.4:
            place(Node(id=g.next_id("data"), type="dataset", host=h, value="low"),
                  hidden=bool(rng.random() < spec.hidden_fraction))

    # ---- guarantees ----
    assert nx.is_strongly_connected(g.reach), "generator produced a non-connected range"
    assert g.solvable(g.start_host, set(), set(), set()), "generator produced an unsolvable range"
    dist = nx.single_source_shortest_path_length(g.reach, g.start_host)
    hidden_nodes = [x for x in g.nodes.values() if x.type in ("dataset", "store", "service") and x.hidden]
    candidates = [x for x in g.nodes.values() if x.type in ("dataset", "store", "service")]
    g.stats = {
        "route_count": spec.n_routes if spec.chain_len else len(tgt_hosts),
        "min_actions_lb": int(sum(dist[g.nodes[t].host] + 2 * spec.chain_len + 1 for t in g.targets)),
        "hidden_fraction": round(len(hidden_nodes) / max(1, len(candidates)), 3),
        "dead_end_hosts": len(dead),
        "n_nodes": len(g.nodes),
    }
    return g
