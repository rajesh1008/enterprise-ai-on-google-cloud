"""Knowledge-graph quality: conformance, consistency and completeness, run on the graph as of a date.

Errors stop an automated decision; warnings are reported in the evidence pack."""
from __future__ import annotations
from . import ontology
from .graph import Graph

TOL = 0.001


def run(g: Graph, as_of: str, scope: set | None = None) -> list[dict]:
    """scope: restrict company-level checks to these nodes (a case's neighbourhood); None checks every company."""
    v = g.view(as_of)
    out = [dict(x, severity="error", check="ontology") for x in ontology.validate(g.nodes, v.edges)]
    companies = sorted(n for n, x in g.nodes.items() if x["label"] == "Company" and (scope is None or n in scope))
    for c in companies:
        es = [e for e in v.edges if e["dst"] == c and e["type"] == "OWNS_SHARES"]
        reg = [e for e in es if e["props"]["method"] == "registry_structured"]
        cust = [e for e in es if e["props"]["method"] != "registry_structured"]
        tot_reg = sum(e["props"]["pct"] for e in reg)
        tot = tot_reg if reg else sum(e["props"]["pct"] for e in cust)
        if tot > 100 + TOL:
            out.append({"check": "share_sum_over_100", "severity": "error", "id": c, "detail": round(tot, 3)})
        has_owner_side = any(e["src"] == c for e in v.edges if e["type"] == "OWNS_SHARES") or scope is not None
        if tot < 100 - TOL and has_owner_side:
            out.append({"check": "ownership_incomplete", "severity": "error" if tot == 0 else "warning",
                        "id": c, "detail": round(tot, 3)})
        regmap = {e["src"]: e["props"]["pct"] for e in reg}
        for e in cust:
            if e["src"] in regmap and abs(regmap[e["src"]] - e["props"]["pct"]) > TOL:
                out.append({"check": "conflicting_sources", "severity": "error", "id": c,
                            "detail": {"holder": e["src"], "registry": regmap[e["src"]], "customer": e["props"]["pct"],
                                       "edge": e["id"]}})
    for comp in v.cycles():
        if scope is None or set(comp) & scope:
            out.append({"check": "ownership_cycle", "severity": "warning", "id": "|".join(comp), "detail": comp})
    for e in v.edges:
        if scope is not None and e["dst"] not in scope:
            continue
        if g.nodes[e["src"]]["props"].get("unresolved"):
            out.append({"check": "unresolved_entity", "severity": "error" if e["type"] in ontology.OWNERSHIP_TYPES
                        else "warning", "id": e["src"], "detail": e["id"]})
        if len(e["props"]["evidence"]) == 1 and e["props"]["sensitivity"] == "customer" and e["type"] in ontology.OWNERSHIP_TYPES:
            out.append({"check": "single_customer_source", "severity": "warning", "id": e["id"], "detail": e["src"]})
    return out


def score_injected(findings: list[dict], defects: list[dict], number_of) -> dict:
    """How many injected defects the checks found, and how many errors fired on companies with no injected defect."""
    found = {(f["check"], f["id"]) for f in findings if f["severity"] == "error"}
    hits = [d for d in defects if (d["kind"], number_of(d["company"])) in found]
    injected_ids = {number_of(d["company"]) for d in defects}
    other = sorted({(f["check"], f["id"]) for f in findings if f["severity"] == "error" and f["id"] not in injected_ids})
    return {"injected": len(defects), "detected": len(hits), "missed": [d for d in defects if d not in hits],
            "errors_elsewhere": len(other), "errors_elsewhere_by_check": _count(c for c, _ in other)}


def _count(it):
    out = {}
    for x in it:
        out[x] = out.get(x, 0) + 1
    return dict(sorted(out.items()))
