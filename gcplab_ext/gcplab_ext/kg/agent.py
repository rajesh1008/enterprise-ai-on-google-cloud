"""The KYC beneficial-ownership investigation agent. Deterministic: every step is a tool call with a logged input
and output, and the route follows ADR-021A. A language model could phrase the summary; it does not decide."""
from __future__ import annotations
from . import access, evidence, quality, screening
from .graph import Graph

ROUTES = ("clear", "edd_review", "refer_mlro", "abstain_data_quality")


def investigate(G: Graph, b, src: dict, company_number: str, role: str, as_of: str, known_on: str | None = None) -> dict:
    log = []
    co = b.company_by_number.get(company_number)
    log.append({"tool": "resolve_customer", "input": company_number, "output": co})
    v = G.view(as_of, visible=access.edges_visible(role), known_on=known_on)
    hood = v.neighbourhood(co)
    log.append({"tool": "traverse_ownership", "input": {"as_of": as_of, "known_on": known_on, "role": role},
                "output": {"nodes": len(hood), "snapshot": v.snapshot_hash()[:16]}})
    q = quality.run(v, as_of, scope=hood)
    errors = [x for x in q if x["severity"] == "error"]
    log.append({"tool": "quality_checks", "output": {"errors": len(errors), "warnings": len(q) - len(errors)}})
    ubos = v.ubos(co)
    div = v.divergence(co)
    rp = v.related_party_flags(co)
    cyc = [c for c in v.cycles() if set(c) & hood]
    used = {eid for r in ubos.values() for p in r["paths"] for eid in p}
    nominee = any(v.by_id[e]["type"] == "NOMINEE_FOR" for e in used)
    trust = any(G.nodes[n]["label"] == "Trust" for n in hood)
    overseas = sorted(n for n in hood if G.nodes[n]["label"] == "Company" and G.nodes[n]["props"].get("jurisdiction") not in (None, "GB"))
    log.append({"tool": "compute_ubos", "output": {"ubos": len(ubos), "divergence": div, "related_party": len(rp),
                                                   "cycles": len(cyc), "nominee": nominee, "trust": trust}})
    persons = sorted(n for n in hood if G.nodes[n]["label"] == "Person")
    fam = sorted({x for p in persons for e in v.family(p) for x in (e["src"], e["dst"])} - set(persons))
    scr, pep_ids, sanc = {}, set(), []
    for p in persons + fam:
        props = access.person_view(role, G.nodes[p]["props"])
        pe = screening.screen(props, src["screening"]["pep"])
        sa = screening.screen(props, src["screening"]["sanctions"])
        if pe or sa:
            scr[p] = {"pep": pe, "sanctions": sa, "name_only_sanctions": screening.name_only(props, src["screening"]["sanctions"])}
        if any(x["decision"] in ("match", "review") for x in pe):   # a review-band hit still needs a person
            pep_ids.add(p)
        sanc += [dict(x, person=p) for x in sa if x["decision"] != "discounted_dob_conflict"]
    pep = v.pep_links(set(ubos) | set(persons), pep_ids)
    log.append({"tool": "screen", "output": {"screened": len(persons) + len(fam), "pep_links": len(pep),
                                             "sanctions_open": len(sanc)}})
    susp = v.in_edges(co, ("SUSPECTED_CONTROL",))
    reasons = []
    if errors:
        route = "abstain_data_quality"; reasons = sorted({x["check"] for x in errors})
    elif sanc or susp:
        route = "refer_mlro"; reasons = (["sanctions_review"] if sanc else []) + (["restricted_investigation_link"] if susp else [])
    else:
        reasons = (["ownership_cycle"] if cyc else []) + (["related_party_aggregate"] if rp else []) + \
                  (["nominee_arrangement"] if nominee else []) + (["trust_in_structure"] if trust else []) + \
                  (["pep_link"] if pep else [])
        route = "edd_review" if reasons else "clear"
    if not ubos and route == "clear":
        route, reasons = "abstain_data_quality", ["no_beneficial_owner_found"]
    log.append({"tool": "decide", "output": {"route": route, "reasons": reasons}})
    cited = set(used) | {e for x in pep for e in x["via"]} | {e["id"] for e in susp}
    for f in rp:
        cited |= {e["id"] for m in f["members"] for e in v.family(m)}
    for x in errors:
        if isinstance(x.get("detail"), dict) and x["detail"].get("edge"):
            cited.add(x["detail"]["edge"])
        if x["check"] == "share_sum_over_100":
            cited |= {e["id"] for e in v.in_edges(x["id"], ("OWNS_SHARES",))}
    edges_cited = [{"id": e, "type": G.by_id[e]["type"], "src": G.by_id[e]["src"], "dst": G.by_id[e]["dst"],
                    **{k: G.by_id[e]["props"].get(k) for k in ("pct", "valid_from", "valid_to", "recorded_on",
                                                                "method", "sensitivity", "evidence")}}
                   for e in sorted(cited)]
    er = [x for x in b.er_log if x["resolved_to"] in set(ubos) | set(persons)]
    case = {"customer": company_number, "role": role, "access_group": access.GROUP.get(role), "as_of": as_of,
            "known_on": known_on, "ontology": "1.2.0", "snapshot_sha256": v.snapshot_hash(),
            "route": route, "reasons": reasons,
            "ubos": {k: {"name": G.nodes[k]["props"]["name"], "grounds": r["grounds"], "paths": r["paths"]}
                     for k, r in sorted(ubos.items())},
            "method_divergence": div, "related_party": rp, "pep_links": pep, "screening": scr,
            "quality": q, "overseas_layers": overseas, "edges_cited": edges_cited, "entity_resolution": er,
            "tool_log": log, "tools": dict(evidence.TOOL_VERSIONS, ontology="1.2.0")}
    return evidence.make_pack(case, {d["doc_id"]: d for d in src["docs"]})
