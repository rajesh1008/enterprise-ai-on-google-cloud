"""Screening against the synthetic PEP and sanctions lists, with the same resolution rules as the graph.
A name-only screen is kept alongside for comparison."""
from __future__ import annotations
from . import resolve as rs


def screen(person: dict, entries: list[dict]) -> list[dict]:
    out = []
    for x in entries:
        ns = rs.name_sim(person["name"], x["name"])
        if ns < 0.85:
            continue
        rel = rs.dob_relation({"dob": person.get("dob"), "dob_my": person.get("dob_my")}, {"dob": x["dob"]})
        s = rs.pair_score({"name": person["name"], "dob": person.get("dob"), "dob_my": person.get("dob_my")},
                          {"name": x["name"], "dob": x["dob"]})
        decision = "discounted_dob_conflict" if rel == "conflict" else ("match" if s >= rs.MATCH else "review")
        out.append({"list_id": x["list_id"], "list_name": x["name"], "name_similarity": ns, "dob": rel,
                    "score": s, "decision": decision})
    return out


def name_only(person: dict, entries: list[dict]) -> list[str]:
    return [x["list_id"] for x in entries if rs.name_sim(person["name"], x["name"]) >= 0.85]
