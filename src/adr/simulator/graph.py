"""Typed attributed range graph (architecture §6). The only module touching NetworkX."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import networkx as nx

from adr.schemas.events import canonical_json, sha256_hex

ZONES = ("dmz", "corp", "core")


@dataclass
class Node:
    id: str
    type: str                       # host | service | credential | dataset | store
    host: Optional[str] = None      # containing host (non-host nodes)
    zone: Optional[str] = None      # hosts only
    requires: Optional[str] = None  # credential id needed (None = open)
    hidden: bool = False
    decoy: bool = False
    value: str = "low"
    target: bool = False
    grants: list[str] = field(default_factory=list)    # stores
    reveals: list[str] = field(default_factory=list)   # services
    isolated: bool = False          # hosts, mutable
    monitoring: int = 1             # hosts, mutable
    revoked: bool = False           # credentials, mutable

    def to_dict(self) -> dict:
        return dict(self.__dict__)


class RangeGraph:
    def __init__(self) -> None:
        self.nodes: dict[str, Node] = {}
        self.reach = nx.DiGraph()            # host -> host, attr blocked
        self.start_host: str = "host-00"
        self.targets: list[str] = []
        self.objective_kind: str = "collect"  # discover | collect
        self.stats: dict = {}

    # ---- construction -------------------------------------------------
    def add(self, node: Node) -> Node:
        if node.id in self.nodes:
            raise ValueError(f"duplicate node {node.id}")
        self.nodes[node.id] = node
        if node.type == "host":
            self.reach.add_node(node.id)
        return node

    def connect(self, a: str, b: str, both: bool = True) -> None:
        self.reach.add_edge(a, b, blocked=False)
        if both:
            self.reach.add_edge(b, a, blocked=False)

    def next_id(self, prefix: str) -> str:
        n = max((int(i.split("-")[1]) for i in self.nodes if i.startswith(prefix + "-")), default=-1)
        return f"{prefix}-{n + 1:02d}"

    # ---- queries ------------------------------------------------------
    def hosts(self) -> list[Node]:
        return sorted((n for n in self.nodes.values() if n.type == "host"), key=lambda n: n.id)

    def on_host(self, host_id: str) -> list[Node]:
        return sorted((n for n in self.nodes.values() if n.host == host_id and n.type != "host"), key=lambda n: n.id)

    def edge_open(self, a: str, b: str) -> bool:
        return self.reach.has_edge(a, b) and not self.reach[a][b]["blocked"]

    def open_neighbors(self, a: str) -> list[str]:
        return sorted(b for b in self.reach.successors(a) if not self.reach[a][b]["blocked"])

    # ---- solvability closure (full knowledge) -------------------------
    def solvable(self, pos: str, held: set[str], discovered: set[str], collected: set[str]) -> bool:
        """Can the objective still be reached from (pos, held, ...) given current blocks/revocations?"""
        def usable(c: str) -> bool:
            return c in self.nodes and not self.nodes[c].revoked

        held = {c for c in held if usable(c)}
        hosts = {pos}
        changed = True
        while changed:
            changed = False
            for h in list(hosts):
                for b in self.open_neighbors(h):
                    nb = self.nodes[b]
                    if b in hosts or nb.isolated:
                        continue
                    if nb.requires is None or nb.requires in held:
                        hosts.add(b)
                        changed = True
                for n in self.on_host(h):
                    if n.type == "store" and not n.decoy and (n.requires is None or n.requires in held):
                        new = {c for c in n.grants if usable(c)} - held
                        if new:
                            held |= new
                            changed = True
        if self.objective_kind == "discover":
            return all(t in discovered or self.nodes[t].host in hosts for t in self.targets)
        return all(
            t in collected
            or (self.nodes[t].host in hosts and (self.nodes[t].requires is None or self.nodes[t].requires in held))
            for t in self.targets
        )

    # ---- snapshot -----------------------------------------------------
    def snapshot(self) -> dict:
        return {
            "nodes": {k: v.to_dict() for k, v in sorted(self.nodes.items())},
            "edges": sorted([a, b, bool(d["blocked"])] for a, b, d in self.reach.edges(data=True)),
        }

    def state_hash(self) -> str:
        return sha256_hex(canonical_json(self.snapshot()))
