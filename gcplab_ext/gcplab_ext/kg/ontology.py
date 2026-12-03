"""Halcyon's KYC ownership ontology, version 1.2.0.

A small, explicit schema: node classes, relationship types with domain and range, required properties and the
sensitivity class every relationship carries. Validation is the first quality check the graph build runs.
"""
from __future__ import annotations

VERSION = "1.2.0"

NODE_CLASSES = {
    "Person": {"required": ["name"], "description": "A natural person. Only natural persons can be beneficial owners."},
    "Company": {"required": ["name", "jurisdiction"], "description": "A body corporate, UK or overseas."},
    "Trust": {"required": ["name"], "description": "An express trust or similar legal arrangement."},
}

# type: (domain classes, range classes, required properties, default sensitivity, meaning)
RELATIONSHIPS = {
    "OWNS_SHARES": (("Person", "Company", "Trust"), ("Company",), ("pct",), "registry",
                    "Holds a percentage of the issued shares, directly, over a validity interval."),
    "HOLDS_VOTES": (("Person", "Company", "Trust"), ("Company",), ("pct",), "registry",
                    "Holds a percentage of voting rights where they differ from shares."),
    "APPOINTS_BOARD": (("Person", "Company"), ("Company",), ("majority",), "customer",
                       "Holds the right to appoint or remove directors."),
    "NOMINEE_FOR": (("Person", "Company"), ("Person",), (), "customer",
                    "The source node holds its interests as nominee for the target person."),
    "SETTLOR_OF": (("Person",), ("Trust",), (), "customer", "Settled the trust."),
    "TRUSTEE_OF": (("Person", "Company"), ("Trust",), (), "customer", "Acts as trustee."),
    "BENEFICIARY_OF": (("Person",), ("Trust",), (), "customer", "Named beneficiary."),
    "PROTECTOR_OF": (("Person",), ("Trust",), (), "customer", "Holds powers to appoint or remove trustees."),
    "DIRECTOR_OF": (("Person",), ("Company",), (), "registry", "Appointed director."),
    "FAMILY_OF": (("Person",), ("Person",), ("relation",), "customer", "Close family relationship."),
    "SUSPECTED_CONTROL": (("Person",), ("Company",), ("case_ref",), "investigation",
                          "An investigator's working hypothesis. Never shown outside financial crime."),
}

SENSITIVITY = ("registry", "customer", "investigation")
OWNERSHIP_TYPES = ("OWNS_SHARES", "HOLDS_VOTES")
TRUST_ROLES = ("SETTLOR_OF", "TRUSTEE_OF", "BENEFICIARY_OF", "PROTECTOR_OF")


def validate(nodes: dict, edges: list[dict]) -> list[dict]:
    """Return a list of violations; an empty list means the graph conforms to the ontology."""
    out = []
    for nid, n in sorted(nodes.items()):
        spec = NODE_CLASSES.get(n["label"])
        if spec is None:
            out.append({"kind": "unknown_class", "id": nid, "detail": n["label"]})
            continue
        for p in spec["required"]:
            if n["props"].get(p) in (None, ""):
                out.append({"kind": "missing_node_property", "id": nid, "detail": p})
    for e in edges:
        spec = RELATIONSHIPS.get(e["type"])
        if spec is None:
            out.append({"kind": "unknown_relationship", "id": e["id"], "detail": e["type"]})
            continue
        dom, rng, req, _, _ = spec
        s, d = nodes.get(e["src"]), nodes.get(e["dst"])
        if s is None or d is None:
            out.append({"kind": "dangling_edge", "id": e["id"], "detail": e["src"] if s is None else e["dst"]})
            continue
        if s["label"] not in dom or d["label"] not in rng:
            out.append({"kind": "domain_range", "id": e["id"], "detail": f'{s["label"]}-{e["type"]}->{d["label"]}'})
        for p in req:
            if e["props"].get(p) is None:
                out.append({"kind": "missing_edge_property", "id": e["id"], "detail": p})
        if e["type"] in OWNERSHIP_TYPES and not (0 < (e["props"].get("pct") or 0) <= 100):
            out.append({"kind": "pct_out_of_range", "id": e["id"], "detail": e["props"].get("pct")})
        if e["props"].get("sensitivity") not in SENSITIVITY:
            out.append({"kind": "missing_sensitivity", "id": e["id"], "detail": e["props"].get("sensitivity")})
        if not e["props"].get("evidence"):
            out.append({"kind": "no_provenance", "id": e["id"], "detail": e["type"]})
    return out


def describe() -> dict:
    return {"version": VERSION, "classes": sorted(NODE_CLASSES),
            "relationships": {k: {"domain": list(v[0]), "range": list(v[1]), "required": list(v[2]),
                                  "sensitivity": v[3], "meaning": v[4]} for k, v in sorted(RELATIONSHIPS.items())}}
