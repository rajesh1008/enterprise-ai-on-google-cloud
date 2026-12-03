"""Traversal and relationship reasoning over the built graph: temporal views, ownership arithmetic under two
attribution methods, control, nominee look-through, trusts, related parties, cycles and PEP proximity."""
from __future__ import annotations
import hashlib, json
from .ontology import OWNERSHIP_TYPES, TRUST_ROLES

THRESHOLD = 25.0
MAX_DEPTH = 8


class Graph:
    def __init__(self, nodes: dict, edges: list[dict]):
        self.nodes, self.edges = nodes, edges
        self.by_id = {e["id"]: e for e in edges}

    def view(self, as_of: str, visible=None, known_on: str | None = None) -> "Graph":
        """Edges valid on as_of (valid time), optionally only those Halcyon had recorded by known_on
        (transaction time), and only those whose sensitivity the caller may see."""
        es = []
        for e in self.edges:
            p = e["props"]
            if visible is not None and p["sensitivity"] not in visible:
                continue
            if p["valid_from"] and p["valid_from"] > as_of:
                continue
            if known_on and p.get("recorded_on") and p["recorded_on"] > known_on:
                continue
            valid_to = p["valid_to"]
            if known_on and p.get("closed_recorded_on") and p["closed_recorded_on"] > known_on:
                valid_to = None            # on known_on, Halcyon had not yet been told the holding had ended
            if valid_to and valid_to < as_of:
                continue
            es.append(e)
        return Graph(self.nodes, es)

    def snapshot_hash(self) -> str:
        body = json.dumps(sorted((e["id"], e["type"], e["src"], e["dst"], e["props"].get("pct")) for e in self.edges))
        return hashlib.sha256(body.encode()).hexdigest()

    def in_edges(self, n, types):
        return [e for e in self.edges if e["dst"] == n and e["type"] in types]

    def label(self, n):
        return self.nodes[n]["label"]

    # ---------- structure ----------
    def cycles(self, types=OWNERSHIP_TYPES) -> list[list[str]]:
        """Strongly connected components of size > 1 in the ownership subgraph (Tarjan)."""
        adj: dict[str, list[str]] = {}
        for e in self.edges:
            if e["type"] in types:
                adj.setdefault(e["src"], []).append(e["dst"])
        index, low, stack, on, out, c = {}, {}, [], set(), [], [0]

        def strong(v):
            index[v] = low[v] = c[0]; c[0] += 1
            stack.append(v); on.add(v)
            for w in adj.get(v, []):
                if w not in index:
                    strong(w); low[v] = min(low[v], low[w])
                elif w in on:
                    low[v] = min(low[v], index[w])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop(); on.discard(w); comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    out.append(sorted(comp))
        for v in sorted(adj):
            if v not in index:
                strong(v)
        return sorted(out)

    def nominee_principal(self, holder, target):
        for e in self.edges:
            if e["type"] == "NOMINEE_FOR" and e["src"] == holder and e["props"].get("scope") in (target, None):
                return e
        return None

    def upward_paths(self, target, typ):
        """All simple ownership paths ending at target, as edge lists from the ultimate holder downwards.
        A nominee's holding is attributed to its principal and the walk stops there."""
        out = []

        def walk(node, path, seen):
            if len(path) >= MAX_DEPTH:
                return
            for e in sorted(self.in_edges(node, (typ,)), key=lambda e: e["id"]):
                h = e["src"]
                if h in seen:
                    continue
                nom = self.nominee_principal(h, node)
                if nom:
                    out.append([nom, e] + path)
                    continue
                if self.label(h) == "Person":
                    out.append([e] + path)
                elif self.label(h) == "Trust":
                    out.append([e] + path)
                else:
                    walk(h, [e] + path, seen | {h})
        walk(target, [], {target})
        return out

    @staticmethod
    def holder_of(path):
        first = path[0]
        return first["dst"] if first["type"] == "NOMINEE_FOR" else first["src"]

    @staticmethod
    def share_edges(path):
        return [e for e in path if e["type"] in OWNERSHIP_TYPES]

    def multiplicative(self, target, typ="OWNS_SHARES") -> dict:
        """Economic view: multiply percentages along each simple path and add the paths."""
        acc: dict[str, dict] = {}
        for p in self.upward_paths(target, typ):
            v = 100.0
            for e in self.share_edges(p):
                v *= e["props"]["pct"] / 100
            r = acc.setdefault(self.holder_of(p), {"pct": 0.0, "paths": []})
            r["pct"] += v
            r["paths"].append([e["id"] for e in p])
        return {k: dict(v, pct=round(v["pct"], 4)) for k, v in acc.items()}

    def majority_stake(self, holder, entity, typ) -> bool:
        return any(e["src"] == holder and e["props"]["pct"] > 50 for e in self.in_edges(entity, (typ,))) or any(
            e["src"] == holder and e["props"].get("majority") for e in self.in_edges(entity, ("APPOINTS_BOARD",)))

    def attributed(self, target, typ="OWNS_SHARES") -> dict:
        """Majority-stake view (the approach of Companies Act 2006 Schedule 1A, paragraphs 9 and 18): an indirect
        holding counts in full, but only through entities in which the holder has a majority stake."""
        acc: dict[str, dict] = {}
        for p in self.upward_paths(target, typ):
            se = self.share_edges(p)
            ok = all(self.majority_stake(a["src"], a["dst"], typ) for a in se[:-1])
            if not ok:
                continue
            r = acc.setdefault(self.holder_of(p), {"pct": 0.0, "paths": []})
            r["pct"] += se[-1]["props"]["pct"]
            r["paths"].append([e["id"] for e in p])
        return {k: dict(v, pct=round(v["pct"], 4)) for k, v in acc.items()}

    def board_control(self, target) -> dict:
        out = {}
        for e in self.in_edges(target, ("APPOINTS_BOARD",)):
            if e["props"].get("majority") and self.label(e["src"]) == "Person":
                out[e["src"]] = [[e["id"]]]
        return out

    def trust_persons(self, trust) -> dict:
        return {e["src"]: e for e in self.in_edges(trust, TRUST_ROLES)}

    def family(self, person) -> list[dict]:
        return [e for e in self.edges if e["type"] == "FAMILY_OF" and person in (e["src"], e["dst"])]

    def ubos(self, target) -> dict:
        """Halcyon policy (ADR-021A): the union of every ground, each recorded with its paths."""
        res: dict[str, dict] = {}

        def add(pid, ground, pct, paths):
            r = res.setdefault(pid, {"grounds": [], "paths": []})
            r["grounds"].append({"ground": ground, "pct": pct})
            for p in paths:
                if p not in r["paths"]:
                    r["paths"].append(p)
        for typ, tag in (("OWNS_SHARES", "shares"), ("HOLDS_VOTES", "votes")):
            for k, v in self.multiplicative(target, typ).items():
                if v["pct"] > THRESHOLD:
                    if self.label(k) == "Trust":
                        for pid, e in sorted(self.trust_persons(k).items()):
                            add(pid, f"trust_{e['type'].split('_')[0].lower()}_{tag}", v["pct"], [p + [e["id"]] for p in v["paths"]])
                    else:
                        add(k, f"{tag}_multiplicative", v["pct"], v["paths"])
            for k, v in self.attributed(target, typ).items():
                if v["pct"] > THRESHOLD and self.label(k) == "Person":
                    add(k, f"{tag}_majority_stake", v["pct"], v["paths"])
        for k, paths in self.board_control(target).items():
            add(k, "board_appointment", None, paths)
        return res

    def divergence(self, target) -> dict:
        m = {k for k, v in self.multiplicative(target).items() if v["pct"] > THRESHOLD and self.label(k) == "Person"}
        a = {k for k, v in self.attributed(target).items() if v["pct"] > THRESHOLD and self.label(k) == "Person"}
        return {"multiplicative_only": sorted(m - a), "majority_stake_only": sorted(a - m)}

    def related_party_flags(self, target) -> list[dict]:
        """Family members each at or below the threshold whose combined holding exceeds it."""
        eff = {k: v["pct"] for k, v in self.multiplicative(target).items() if self.label(k) == "Person"}
        flags, seen = [], set()
        for pid in sorted(eff):
            if pid in seen:
                continue
            group, frontier = {pid}, [pid]
            while frontier:
                x = frontier.pop()
                for e in self.family(x):
                    y = e["dst"] if e["src"] == x else e["src"]
                    if y in eff and y not in group:
                        group.add(y); frontier.append(y)
            seen |= group
            tot = sum(eff[g] for g in group)
            if len(group) > 1 and tot > THRESHOLD and all(eff[g] <= THRESHOLD for g in group):
                flags.append({"members": sorted(group), "combined_pct": round(tot, 4)})
        return flags

    def pep_links(self, persons, pep_ids: set, hops: int = 1) -> list[dict]:
        out = []
        for pid in sorted(persons):
            if pid in pep_ids:
                out.append({"person": pid, "pep": pid, "via": []})
            for e in self.family(pid):
                y = e["dst"] if e["src"] == pid else e["src"]
                if y in pep_ids:
                    out.append({"person": pid, "pep": y, "via": [e["id"]]})
        return out

    def neighbourhood(self, target) -> set:
        """Every node on an ownership, nominee, control or trust path into target."""
        nodes = {target}
        for typ in OWNERSHIP_TYPES:
            for p in self.upward_paths(target, typ):
                for e in p:
                    nodes |= {e["src"], e["dst"]}
                    if self.label(e["src"]) == "Trust":
                        nodes |= set(self.trust_persons(e["src"]))
        for e in self.in_edges(target, ("APPOINTS_BOARD", "SUSPECTED_CONTROL")):
            nodes.add(e["src"])
        return nodes
