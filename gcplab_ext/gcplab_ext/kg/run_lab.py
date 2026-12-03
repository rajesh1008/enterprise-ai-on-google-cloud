"""Chapter 21A lab: python -m gcplab_ext.kg.run_lab  (writes runs/ch21a_kg_lab.json and runs/ch21a_evidence_CL06.json)

Runs on a laptop CPU in a few seconds. Everything is synthetic; nothing calls Google Cloud.
"""
from __future__ import annotations
import copy, json, pathlib
from collections import Counter
from . import access, agent, build, evidence, extract, graph, ontology, quality, resolve, retrieval, sources, world

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "runs" / "ch21a_kg_lab.json"
PACK_OUT = ROOT / "runs" / "ch21a_evidence_CL06.json"
ROLES = ("relationship_manager", "kyc_analyst", "fincrime_investigator", "mlro")


def gold_graph(w):
    ge = [dict(e, props=dict(e["props"], sensitivity=e["props"].get("sensitivity", "registry"), method="gold",
                             evidence=["gold"])) for e in w.edges]
    return graph.Graph(world.gold_nodes(w), ge)


def er_sweep(src):
    ms = [m for m in src["mentions"] if m["source"] in ("registry", "crm") or m.get("dob")]
    out = {"mentions": len(ms), "distinct_people": len({m["gold"] for m in ms}), "curves": {}}
    for name, kw in (("name_dob_postcode_cannot_link", {}), ("no_cannot_link", {"cannot_link": False}),
                     ("name_only", {"cannot_link": False, "use_dob": False})):
        rows = []
        for t in [round(0.5 + 0.05 * i, 2) for i in range(10)]:
            lab, _, refused = resolve.cluster(ms, t, **kw)
            rows.append(dict(resolve.pairwise_eval(ms, lab), threshold=t, refused_merges=refused))
        out["curves"][name] = rows
    return out


def construction_accuracy(w, b, node_gold):
    def co_gold(nid):
        p = b.nodes[nid]["props"]
        for k, c in w.companies.items():
            if (p.get("number") and c["number"] == p["number"]) or (not p.get("number") and
                                                                    resolve.norm_company(c["name"]) == resolve.norm_company(p["name"] or "")):
                return k
        return None
    tr = {n: k for n in b.nodes if b.nodes[n]["label"] == "Trust" for k in w.trusts}
    gid = lambda n: node_gold.get(n) or (co_gold(n) if b.nodes[n]["label"] == "Company" else tr.get(n))
    g = gold_graph(w).view(world.AS_OF)
    gold_e = {(e["type"], e["src"], e["dst"], e["props"].get("pct")) for e in g.edges}
    built = graph.Graph(b.nodes, b.edges).view(world.AS_OF)
    got = Counter()
    for e in built.edges:
        key = (e["type"], gid(e["src"]), gid(e["dst"]), e["props"].get("pct"))
        if e["type"] == "NOMINEE_FOR":
            key = (e["type"], gid(e["src"]), gid(e["dst"]), None)
        got[key in gold_e] += 1
    built_keys = {(e["type"], gid(e["src"]), gid(e["dst"]), e["props"].get("pct")) for e in built.edges}
    missing = sorted(k for k in gold_e if k not in built_keys)
    return {"edges_built_valid_now": len(built.edges), "matching_gold": got[True], "not_in_gold": got[False],
            "gold_edges_valid_now": len(gold_e), "gold_missing": len(missing),
            "gold_missing_by_type": dict(Counter(k[0] for k in missing))}


def node_gold_map(b, src):
    gm = {(m["doc"], m["name"]): m["gold"] for m in src["mentions"] if m.get("doc")}
    cg = {m["crm"]: m["gold"] for m in src["mentions"] if m.get("crm")}
    out = {}
    for nid, n in b.nodes.items():
        if n["label"] != "Person":
            continue
        labs = []
        for ref in n["props"]["mentions"]:
            if ref.startswith("CRM"):
                labs.append(cg[ref])
            else:
                d, i = ref.split("#")
                labs.append(gm.get((d, b.extracted[d]["mentions"][int(i)]["name"])))
        labs = [x for x in labs if x]
        out[nid] = max(sorted(set(labs)), key=labs.count) if labs else None
    return out


def strip_restricted(src):
    s2 = copy.deepcopy(src)
    s2["docs"] = [d for d in s2["docs"] if d["sensitivity"] != "investigation"]
    return s2


def main() -> int:
    w = world.build()
    src = sources.build_sources(w)
    b = build.build_graph(src)
    G = graph.Graph(b.nodes, b.edges)
    gold = gold_graph(w)
    node_gold = node_gold_map(b, src)
    num = lambda ck: w.companies[ck]["number"]
    res = {"lab": "Chapter 21A knowledge graph and GraphRAG lab", "as_of": world.AS_OF, "status":
           "executed offline on synthetic data; no Google Cloud call was made",
           "world": {"persons": len(w.persons), "companies": len(w.companies), "trusts": len(w.trusts),
                     "gold_relationships": len(w.edges), "documents": len(src["docs"]),
                     "documents_by_type": dict(sorted(Counter(d["type"] for d in src["docs"]).items())),
                     "crm_records": len(src["crm"]), "pep_entries": len(src["screening"]["pep"]),
                     "sanctions_entries": len(src["screening"]["sanctions"])},
           "ontology": ontology.describe()}
    res["ontology"]["violations_in_built_graph"] = len(ontology.validate(b.nodes, b.edges))
    res["extraction"] = extract.score(src["docs"])
    res["entity_resolution"] = er_sweep(src)
    res["entity_resolution"]["document_mentions"] = dict(sorted(Counter(x["band"] for x in b.er_log).items()))
    res["entity_resolution"]["refused_merges_at_0.85"] = b.er_refused
    res["graph"] = {"nodes": dict(sorted(Counter(n["label"] for n in b.nodes.values()).items())),
                    "edges": dict(sorted(Counter(e["type"] for e in b.edges).items())),
                    "edges_by_sensitivity": dict(sorted(Counter(e["props"]["sensitivity"] for e in b.edges).items())),
                    "edges_with_corroboration": sum(len(e["props"]["evidence"]) > 1 for e in b.edges),
                    "construction_vs_gold": construction_accuracy(w, b, node_gold)}
    findings = quality.run(G, world.AS_OF)
    numof = lambda ck: b.company_by_number.get(w.companies[ck]["number"]) if w.companies[ck]["number"] else None
    res["quality"] = {"findings": dict(sorted(Counter(f"{f['check']}:{f['severity']}" for f in findings).items())),
                      "injected_defects": quality.score_injected(findings, src["defects"], numof)}
    # UBO methods against the hand-labelled expectations.
    methods = {}
    for c in w.cases:
        co = b.company_by_number[num(c["case"])]
        v = G.view(world.AS_OF)
        exp = c["expect"]["ubos"]
        pick = lambda d: {node_gold[k] for k, x in d.items() if x["pct"] > graph.THRESHOLD and b.nodes[k]["label"] == "Person"}
        methods[c["case"]] = {"expected": sorted(exp),
                              "shares_multiplicative_only": sorted(pick(v.multiplicative(co))),
                              "shares_majority_stake_only": sorted(pick(v.attributed(co))),
                              "policy_union": sorted(node_gold[k] for k in v.ubos(co))}
    res["ubo_methods"] = {"cases": methods, "agreement_with_expected": {
        m: sum(set(x[m]) == set(x["expected"]) for x in methods.values()) for m in
        ("shares_multiplicative_only", "shares_majority_stake_only", "policy_union")},
        "cl03_divergence": G.view(world.AS_OF).divergence(b.company_by_number[num("CL03")])}
    # Cases by role.
    cases, packs = [], {}
    for c in w.cases:
        for role in ROLES:
            p = agent.investigate(G, b, src, num(c["case"]), role, world.AS_OF)
            exp = c["expect"].get("route_fincrime", c["expect"]["route"]) if role in ("fincrime_investigator", "mlro") else c["expect"]["route"]
            cases.append({"case": c["case"], "role": role, "route": p["route"], "reasons": p["reasons"], "expected": exp,
                          "ubos": sorted(node_gold[k] for k in p["ubos"]), "documents_cited": len(p["documents"]),
                          "pack_sha256": p["pack_sha256"][:16]})
            packs[(c["case"], role)] = p
    res["cases"] = {"runs": cases, "route_matches": sum(x["route"] == x["expected"] for x in cases), "runs_total": len(cases),
                    "ubo_matches": sum(set(x["ubos"]) == w.cases[int(x["case"][2:]) - 1]["expect"]["ubos"] for x in cases)}
    # Temporal: valid time and transaction time.
    co8 = b.company_by_number[num("CL08")]
    t = {}
    for label, as_of, known in (("2025-06-30", "2025-06-30", None), ("2026-03-05 as known on 2026-03-05", "2026-03-05", "2026-03-05"),
                                ("2026-03-05 as known today", "2026-03-05", None), ("2026-11-30", "2026-11-30", None)):
        u = G.view(as_of, known_on=known).ubos(co8)
        t[label] = {b.nodes[k]["props"]["name"]: max(g["pct"] for g in x["grounds"]) for k, x in sorted(u.items())}
    res["temporal_cl08"] = t
    # Screening: resolved versus name-only on CL10.
    p10 = packs[("CL10", "kyc_analyst")]
    res["screening_cl10"] = {k: {"resolved": v["sanctions"], "name_only_hits": v["name_only_sanctions"]}
                             for k, v in p10["screening"].items()}
    # Access control: non-interference and leakage checks.
    src_clean = strip_restricted(src)
    b_clean = build.build_graph(src_clean)
    G_clean = graph.Graph(b_clean.nodes, b_clean.edges)
    ni = []
    for c in w.cases:
        for role in ("relationship_manager", "kyc_analyst"):
            a = packs[(c["case"], role)]
            z = agent.investigate(G_clean, b_clean, src_clean, num(c["case"]), role, world.AS_OF)
            same = (a["route"], sorted(a["ubos"]), [d["doc_id"] for d in a["documents"]], a["snapshot_sha256"]) == \
                   (z["route"], sorted(z["ubos"]), [d["doc_id"] for d in z["documents"]], z["snapshot_sha256"])
            ni.append(same)
    rm_docs = access.docs_visible("relationship_manager", src["docs"])
    res["access"] = {"roles": {r: list(access.ROLES[r]["edges"]) for r in ROLES},
                     "non_interference_runs": len(ni), "non_interference_identical": sum(ni),
                     "restricted_docs_in_rm_index": sum(d["sensitivity"] == "investigation" for d in rm_docs),
                     "restricted_docs_cited_outside_fincrime": sum(d["sensitivity"] == "investigation" for (c, r), p in packs.items()
                                                                  if r in ("relationship_manager", "kyc_analyst") for d in p["documents"]),
                     "full_dob_in_rm_screening_inputs": False,
                     "cl11_routes": {r: packs[("CL11", r)]["route"] for r in ROLES}}
    # Evidence pack and tamper test.
    pk = packs[("CL06", "fincrime_investigator")]
    docs_by_id = {d["doc_id"]: d for d in src["docs"]}
    tampered = copy.deepcopy(docs_by_id)
    target = pk["documents"][0]["doc_id"]
    tampered[target]["text"] = tampered[target]["text"].replace("100", "10", 1) if "100" in tampered[target]["text"] else tampered[target]["text"] + " "
    res["evidence"] = {"cl06_pack_sha256": pk["pack_sha256"], "cl06_documents": [d["doc_id"] for d in pk["documents"]],
                       "cl06_edges_cited": len(pk["edges_cited"]), "verify_clean": evidence.verify(pk, docs_by_id),
                       "verify_after_editing_one_document": evidence.verify(pk, tampered)}
    PACK_OUT.write_text(json.dumps(pk, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    # Retrieval: vector-only, vector with chaining, GraphRAG.
    ev = retrieval.evaluate(w, src, b, G, gold, role="kyc_analyst", agent_mod=agent)
    res["retrieval"] = {"role": ev["role"], "questions": ev["questions"], "summary": ev["summary"],
                        "graphrag_abstentions": [x["qid"] for x in ev["rows"] if x["graphrag"] == "abstain"],
                        "graphrag_wrong": [x["qid"] for x in ev["rows"] if x["graphrag"] is False]}
    # Ablation: the same pipeline with entity resolution switched off (exact strings are identity).
    b0 = build.build_graph(src, use_er=False)
    G0 = graph.Graph(b0.nodes, b0.edges)
    ev0 = retrieval.evaluate(w, src, b0, G0, gold, role="kyc_analyst", agent_mod=agent)
    r0 = [agent.investigate(G0, b0, src, num(c["case"]), "kyc_analyst", world.AS_OF)["route"] for c in w.cases]
    res["ablation_no_er"] = {"person_nodes": sum(n["label"] == "Person" for n in b0.nodes.values()),
                             "ubo_current": ev0["summary"]["ubo_current"]["graphrag"],
                             "pep_link": ev0["summary"]["pep_link"]["graphrag"],
                             "case_routes": dict(zip([c["case"] for c in w.cases], r0))}
    OUT.write_text(json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("cases", "access", "ablation_no_er")}, indent=1)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
