"""Vector-only retrieval, vector retrieval with multi-hop chaining, and GraphRAG, scored on a labelled question set.

The vector index is TF-IDF (scikit-learn), a local stand-in for an embedding index: it runs offline and is exactly
repeatable. It is not a claim about how Vertex AI embeddings or Spanner's vector search would score.
"""
from __future__ import annotations
import math, re
from sklearn.feature_extraction.text import TfidfVectorizer
from . import access, extract as ex, quality, resolve as rs
from .graph import Graph, THRESHOLD
from .world import AS_OF, full_name


class VectorIndex:
    def __init__(self, docs):
        self.docs = docs
        self.vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        self.m = self.vec.fit_transform([d["text"] for d in docs])

    def search(self, q, k=5):
        s = (self.m @ self.vec.transform([q]).T).toarray().ravel()
        order = sorted(range(len(s)), key=lambda i: (-s[i], self.docs[i]["doc_id"]))
        return [self.docs[i] for i in order[:k]]


def _about(d, company_name):
    key = rs.norm_company(company_name)
    if d["type"] == "registry_filing":
        return rs.norm_company(d["payload"]["company_name"]) == key
    m = re.match(r"(?:Register of members of|Certificate of incumbency for) (.+?) \(", d["text"])
    return bool(m) and rs.norm_company(m[1]) == key


def _holdings(d):
    return [(r["holder"], r["pct"]) for r in ex.extract(d)["relations"] if r["type"] == "OWNS_SHARES"]


def vector_ubo(idx: VectorIndex, company: str, chain: bool, k=5):
    """Read the best-ranked ownership document about the company; with chain=True, follow corporate holders by
    issuing a fresh search for each and multiplying, as an agentic retriever without a graph would."""
    q = f"Who are the beneficial owners of {company}? shareholders of {company}"
    hits = idx.search(q, k)
    docs_used = [d["doc_id"] for d in hits]
    best = next((d for d in hits if _about(d, company) and _holdings(d)), None)
    if best is None:
        return {}, docs_used
    out: dict[tuple, float] = {}

    def add(d, factor, depth):
        for h, pct in _holdings(d):
            eff = pct * factor / 100
            if chain and h["kind"] == "company" and depth < 3:
                sub = next((x for x in idx.search(f"shareholders of {h['name']}", k) if _about(x, h["name"]) and _holdings(x)), None)
                if sub is not None:
                    docs_used.append(sub["doc_id"])
                    add(sub, eff, depth + 1)
                    continue
            out[(d["doc_id"], h["name"], h["kind"])] = out.get((d["doc_id"], h["name"], h["kind"]), 0) + eff
    add(best, 100.0, 0)
    return {key: v for key, v in out.items() if v > THRESHOLD}, docs_used


def questions(w, src, gold: Graph, n_background=30) -> list[dict]:
    qs = []
    cases = [c["case"] for c in w.cases]
    layered = sorted({e["dst"] for e in w.edges if e["type"] == "OWNS_SHARES" and e["src"] in w.companies and e["dst"].startswith("bc")})
    rest = [c for c in sorted(w.background["companies"]) if c not in layered]
    bg = (layered + rest[::4])[:n_background]
    g_now = gold.view(AS_OF)
    for ck in cases + bg:
        qs.append({"qid": f"U-{ck}", "kind": "ubo_current", "company": ck, "as_of": AS_OF,
                   "gold": sorted(g_now.ubos(ck))})
    for ch in [{"company": "CL08", "changed_on": "2026-03-01"}] + w.changed:
        ck = ch["company"]
        before = (__import__("datetime").date.fromisoformat(ch["changed_on"]) - __import__("datetime").timedelta(days=1)).isoformat()
        for when in (before, AS_OF):
            qs.append({"qid": f"T-{ck}-{when}", "kind": "ubo_temporal", "company": ck, "as_of": when,
                       "gold": sorted(gold.view(when).ubos(ck))})
    pep_ids = {k for k, p in w.persons.items() if p["pep"]}
    for ck in cases + bg:
        hood = {n for n in g_now.neighbourhood(ck) if n in w.persons}
        linked = bool(g_now.pep_links(hood, pep_ids))
        qs.append({"qid": f"P-{ck}", "kind": "pep_link", "company": ck, "as_of": AS_OF, "gold": linked})
    for d in src["docs"]:
        if d["type"] == "onboarding_form":
            ck = d["subject"]
            qs.append({"qid": f"F-{ck}", "kind": "registered_office", "company": ck, "as_of": AS_OF,
                       "gold": w.companies[ck]["address"]})
    for ck in cases:
        edges = {(e["src"], e["dst"]) for p in g_now.ubos(ck).values() for path in p["paths"] for e in
                 (gold.by_id[x] for x in path)}
        gold_docs = set()
        for d in src["docs"]:
            for r in d.get("gold_relations", []):
                if (r["src"], r["dst"]) in edges or (r["type"] == "NOMINEE_FOR" and (r["dst"], r["src"]) in edges) \
                        or ((r["dst"], r["src"]) in edges and r["type"] != "OWNS_SHARES"):
                    if d["type"] == "registry_filing":
                        latest = max((x for x in src["docs"] if x["type"] == "registry_filing" and x["subject"] == d["subject"]
                                      and x["effective"] <= AS_OF), key=lambda x: x["effective"])
                        if latest["doc_id"] != d["doc_id"]:
                            continue
                    gold_docs.add(d["doc_id"])
        qs.append({"qid": f"E-{ck}", "kind": "evidence", "company": ck, "as_of": AS_OF, "gold": sorted(gold_docs)})
    return qs


def wilson(k, n, z=1.96):
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(c - h, 3), round(c + h, 3)]


def evaluate(w, src, b, G: Graph, gold: Graph, role="kyc_analyst", agent_mod=None) -> dict:
    docs = access.docs_visible(role, src["docs"])
    idx = VectorIndex(docs)
    gold_of_mention = {(m["doc"], m["name"]): m["gold"] for m in src["mentions"] if m.get("doc")}
    node_gold = {}
    crm_gold = {m["crm"]: m["gold"] for m in src["mentions"] if m.get("crm")}
    for nid, n in b.nodes.items():
        if n["label"] != "Person":
            continue
        labels = []
        for ref in n["props"]["mentions"]:
            if ref.startswith("CRM"):
                labels.append(crm_gold[ref])
            else:
                doc, i = ref.split("#")
                nm = b.extracted[doc]["mentions"][int(i)]["name"]
                labels.append(gold_of_mention.get((doc, nm)))
        labels = [x for x in labels if x]
        node_gold[nid] = max(set(labels), key=labels.count) if labels else None
    qs = questions(w, src, gold)
    rows = []
    for q in qs:
        c = w.companies[q["company"]]
        num, name = c["number"], c["name"]
        r = {"qid": q["qid"], "kind": q["kind"]}
        if q["kind"] in ("ubo_current", "ubo_temporal"):
            gold_set = set(q["gold"])
            for arm, chain in (("vector", False), ("vector_chain", True)):
                ans, used = vector_ubo(idx, name, chain)
                ids = {gold_of_mention.get((d, n)) if kind == "person" else f"company:{n}" for (d, n, kind) in ans}
                r[arm] = ids == gold_set
            v = G.view(q["as_of"], visible=access.edges_visible(role))
            co = b.company_by_number[num]
            errs = [x for x in quality.run(v, q["as_of"], scope=v.neighbourhood(co)) if x["severity"] == "error"]
            r["graphrag"] = "abstain" if errs else {node_gold.get(k) for k in v.ubos(co)} == gold_set
        elif q["kind"] == "pep_link":
            hits = idx.search(f"Is {name} connected to a politically exposed person? public function spouse family", 5)
            pep_names = [rs.fold(x["name"]) for x in src["screening"]["pep"]]
            vec = any("public function" in d["text"] and _about_any(d, name) for d in hits) or any(
                any(pn in rs.fold(d["text"]) for pn in pep_names) for d in hits if _about_any(d, name))
            r["vector"] = r["vector_chain"] = vec == q["gold"]
            pack = agent_mod.investigate(G, b, src, num, role, AS_OF)
            r["graphrag"] = bool(pack["pep_links"]) == q["gold"]
            r["graphrag_route"] = pack["route"]
        elif q["kind"] == "registered_office":
            hits = idx.search(f"What is the registered office of {name}?", 5)
            got = None
            for d in hits:
                m = re.search(r"Registered office: (.+?)\. ", d["text"] + " ")
                if m and _about_any(d, name):
                    got = m[1]; break
            r["vector"] = r["vector_chain"] = got == q["gold"]
            r["graphrag"] = b.nodes[b.company_by_number[num]]["props"].get("registered_office") == q["gold"]
        elif q["kind"] == "evidence":
            gold_docs = set(q["gold"])
            k = min(5, len(gold_docs))
            hits = [d["doc_id"] for d in idx.search(f"Which documents evidence the ownership and control of {name}?", 5)]
            pack = agent_mod.investigate(G, b, src, num, role, AS_OF)
            cited = [d["doc_id"] for d in sorted(pack["documents"], key=lambda d: (d["type"] != "registry_filing", d["doc_id"]))][:5]
            r["vector"] = r["vector_chain"] = round(len(set(hits) & gold_docs) / k, 3) if k else 1.0
            r["graphrag"] = round(len(set(cited) & gold_docs) / k, 3) if k else 1.0
        rows.append(r)
    summary = {}
    for kind in ("ubo_current", "ubo_temporal", "pep_link", "registered_office", "evidence"):
        rs_ = [x for x in rows if x["kind"] == kind]
        summary[kind] = {"n": len(rs_)}
        for arm in ("vector", "vector_chain", "graphrag"):
            if kind == "evidence":
                summary[kind][arm] = {"mean_recall_at_5": round(sum(x[arm] for x in rs_) / len(rs_), 3)}
            else:
                k = sum(x[arm] is True for x in rs_)
                ab = sum(x[arm] == "abstain" for x in rs_)
                summary[kind][arm] = {"correct": k, "abstained": ab, "wrong": len(rs_) - k - ab,
                                      "accuracy": round(k / len(rs_), 3), "wilson95": wilson(k, len(rs_))}
    return {"role": role, "questions": len(rows), "summary": summary, "rows": rows}


def _about_any(d, name):
    return rs.norm_company(name) in rs.norm_company(d["text"])
