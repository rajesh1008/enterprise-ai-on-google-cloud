"""Graph construction: sources -> extraction -> entity resolution -> a provenance-carrying property graph.

Every edge records valid time (valid_from, valid_to), transaction time (recorded_on: when Halcyon was told), the
documents that assert it, the method that produced it and its sensitivity class.
"""
from __future__ import annotations
import datetime as dt, hashlib, json
from . import extract as ex, resolve as rs
from .world import AS_OF


def _day_before(d: str) -> str:
    return (dt.date.fromisoformat(d) - dt.timedelta(days=1)).isoformat()


class Builder:
    def __init__(self, src: dict, er_threshold: float = rs.MATCH, cannot_link: bool = True, use_er: bool = True):
        self.src, self.docs = src, {d["doc_id"]: d for d in src["docs"]}
        self.nodes: dict[str, dict] = {}
        self.edges: list[dict] = []
        self.er_log: list[dict] = []
        self.er_threshold, self.cannot_link, self.use_er = er_threshold, cannot_link, use_er
        self.extracted = {d["doc_id"]: ex.extract(d) for d in src["docs"]}
        self.company_by_number, self.company_by_name = {}, {}

    # ---------- companies and trusts ----------
    def company(self, number=None, name=None, jurisdiction="GB"):
        if number and number in self.company_by_number:
            return self.company_by_number[number]
        key = rs.norm_company(name) if name else None
        if key and key in self.company_by_name:
            return self.company_by_name[key]
        nid = f"co:{number}" if number else f"co:x:{key.replace(' ', '_')}"
        self.nodes[nid] = {"label": "Company", "props": {"name": name, "number": number, "jurisdiction": jurisdiction}}
        if number:
            self.company_by_number[number] = nid
        if key:
            self.company_by_name[key] = nid
        return nid

    def trust(self, name):
        nid = "tr:" + rs.norm_company(name).replace(" ", "_")
        self.nodes.setdefault(nid, {"label": "Trust", "props": {"name": name.title() if name.isupper() else name}})
        return nid

    # ---------- people ----------
    def resolve_people(self):
        ms = []
        for doc_id, out in sorted(self.extracted.items()):
            d = self.docs[doc_id]
            for i, m in enumerate(out["mentions"]):
                if m.get("dob_my") or m.get("dob"):
                    ms.append(dict(m, ref=f"{doc_id}#{i}", doc=doc_id))
        for c in self.src["crm"]:
            ms.append({"name": c["name"], "dob": c["dob"], "postcode": c["postcode"], "nationality": c["nationality"],
                       "ref": c["crm_id"], "connected_to": c["connected_to"]})
        self.mentions = ms
        if self.use_er:
            labels, _, refused = rs.cluster(ms, self.er_threshold, self.cannot_link)
        else:                                              # ablation: exact surface string is identity
            first: dict[str, int] = {}
            labels = [first.setdefault(m["name"], i) for i, m in enumerate(ms)]
            refused = 0
        self.er_refused = refused
        groups: dict[int, list[int]] = {}
        for i, l in enumerate(labels):
            groups.setdefault(l, []).append(i)
        self.person_of_ref = {}
        for l, idx in sorted(groups.items(), key=lambda kv: min(kv[1])):
            mem = [ms[i] for i in idx]
            # Stable identifiers: derived from the person's earliest Halcyon record, or earliest registry mention,
            # so a rebuild, or a build without restricted sources, gives the same person the same id.
            nid = "pe:" + min(m["ref"] for m in mem if m["ref"].startswith("CRM")) if any(
                m["ref"].startswith("CRM") for m in mem) else "pe:" + min(m["ref"] for m in mem)
            crm = [m for m in mem if m["ref"].startswith("CRM")]
            best = (crm or mem)[0]
            dob = next((m["dob"] for m in mem if m.get("dob")), None)
            dob_my = next((m["dob_my"] for m in mem if m.get("dob_my")), None)
            self.nodes[nid] = {"label": "Person", "props": {
                "name": best["name"] if "," not in best["name"] else " ".join(reversed([x.strip().title() if x.isupper() else x.strip() for x in best["name"].split(",", 1)])),
                "dob": dob, "dob_my": dob_my or (dob[5:7] + "/" + dob[:4] if dob else None),
                "mentions": [m["ref"] for m in mem],
                "connected_to": sorted({c for m in mem for c in m.get("connected_to", [])})}}
            for m in mem:
                self.person_of_ref[m["ref"]] = nid

    def person_for(self, ref, name, dob=None, context: set | None = None):
        """Resolve a document mention. Structured mentions were clustered already; others use graph context."""
        if ref in self.person_of_ref:
            return self.person_of_ref[ref], "clustered"
        probe = {"name": name, "dob": dob}
        cands = []
        for nid, n in self.nodes.items():
            if n["label"] != "Person" or n["props"].get("unresolved"):
                continue
            if not self.use_er:
                s = float(name == n["props"]["name"])
            elif dob and n["props"].get("dob"):
                s = rs.pair_score(probe, {"name": n["props"]["name"], "dob": n["props"]["dob"]})
            else:
                s = rs.name_sim(name, n["props"]["name"]) if rs.name_compatible(name, n["props"]["name"]) else 0.0
            if s >= rs.MATCH:
                cands.append((s, nid))
        in_ctx = [c for c in cands if context and set(self.nodes[c[1]]["props"]["connected_to"]) & context]
        if len(in_ctx) == 1:
            pick, band = in_ctx[0][1], "match_in_context"
        elif len(cands) == 1 and cands[0][0] >= 0.95:
            pick, band = cands[0][1], "review_single_candidate"
        else:
            pick, band = None, "unresolved"
        self.er_log.append({"ref": ref, "name": name, "band": band, "candidates": len(cands),
                            "in_context": len(in_ctx), "resolved_to": pick})
        if pick:
            self.person_of_ref[ref] = pick
            return pick, band
        nid = f"pe:u:{ref}"
        self.nodes[nid] = {"label": "Person", "props": {"name": name, "dob": dob, "unresolved": True,
                                                        "mentions": [ref], "connected_to": []}}
        self.person_of_ref[ref] = nid
        return nid, band

    # ---------- edges ----------
    def edge(self, typ, src, dst, doc_id, method, sens, valid_from, valid_to=None, recorded_on=None, **props):
        for e in self.edges:          # corroboration: same assertion from another document
            p = e["props"]
            if (e["type"], e["src"], e["dst"]) == (typ, src, dst) and p.get("pct") == props.get("pct") and \
                    p["valid_from"] <= (valid_from or AS_OF) and (p["valid_to"] is None or (valid_from or AS_OF) <= p["valid_to"]):
                if doc_id not in p["evidence"]:
                    p["evidence"].append(doc_id)
                return e["id"]
        key = json.dumps([typ, src, dst, valid_from, doc_id], separators=(",", ":"))
        e = {"id": "E" + hashlib.sha256(key.encode()).hexdigest()[:10], "type": typ, "src": src, "dst": dst,
             "props": dict(props, valid_from=valid_from, valid_to=valid_to, recorded_on=recorded_on,
                           evidence=[doc_id], method=method, sensitivity=sens)}
        self.edges.append(e)
        return e["id"]

    def build(self):
        self.resolve_people()
        reg = sorted((d for d in self.src["docs"] if d["type"] == "registry_filing"),
                     key=lambda d: (d["payload"]["company_number"], d["effective"]))
        # Companies first, so names resolve to registry numbers.
        for d in reg:
            p = d["payload"]
            self.company(p["company_number"], p["company_name"].title().replace(" Ltd", " Ltd"), "GB")
        by_co: dict[str, list] = {}
        for d in reg:
            by_co.setdefault(d["payload"]["company_number"], []).append(d)
        for num, filings in sorted(by_co.items()):
            co = self.company_by_number[num]
            self.nodes[co]["props"]["registered_office"] = filings[-1]["payload"]["registered_office"]
            open_: dict[tuple, str] = {}
            for k, d in enumerate(filings):
                out = self.extracted[d["doc_id"]]
                pm = iter(i for i, _ in enumerate(out["mentions"]))
                now = {}
                ment_idx = 0
                for r in out["relations"]:
                    h = r["holder"]
                    if h["kind"] == "person":
                        if r["type"] == "OWNS_SHARES":
                            idx = [i for i, m in enumerate(out["mentions"]) if m["name"] == h["name"] and m.get("dob_my") == h["dob_my"]][0]
                        src = self.person_of_ref[f"{d['doc_id']}#{idx}"]
                    elif h["kind"] == "trust":
                        src = self.trust(h["name"])
                    else:
                        src = self.company(h.get("number"), h["name"].title(), h.get("jurisdiction") or "GB")
                    now[(r["type"], src)] = r["pct"]
                for key, pct in now.items():
                    prev = open_.get(key)
                    if prev and self._edge(prev)["props"]["pct"] == pct:
                        self._edge(prev)["props"]["evidence"].append(d["doc_id"])
                        continue
                    if prev:
                        self._edge(prev)["props"].update(valid_to=_day_before(d["effective"]), closed_recorded_on=d["filed_on"])
                    open_[key] = self.edge(key[0], key[1], co, d["doc_id"], "registry_structured", "registry",
                                           d["effective"], None, d["filed_on"], pct=pct)
                for key in [k2 for k2 in open_ if k2 not in now]:
                    self._edge(open_.pop(key))["props"].update(valid_to=_day_before(d["effective"]), closed_recorded_on=d["filed_on"])
        # Customer and investigation documents.
        for d in sorted(self.src["docs"], key=lambda d: d["doc_id"]):
            if d["type"] == "registry_filing":
                continue
            out, did = self.extracted[d["doc_id"]], d["doc_id"]
            sens = "investigation" if d["type"] == "investigation_note" else "customer"
            ctx = self._context(d)
            ref = lambda name: f"{did}#" + str([m["name"] for m in out["mentions"]].index(name))
            for r in out["relations"]:
                t = r["type"]
                if t == "OWNS_SHARES":
                    co = self.company(r["company"].get("number"), r["company"]["name"], r["company"].get("jurisdiction", "GB"))
                    h = r["holder"]
                    if h["kind"] == "person":
                        src, _ = self.person_for(ref(h["name"]), h["name"], h.get("dob"), context=ctx)
                    elif h["kind"] == "trust":
                        src = self.trust(h["name"])
                    else:
                        src = self.company(None, h["name"])
                    self.edge(t, src, co, did, "rules_extractor", sens, r.get("since") or AS_OF, None, AS_OF, pct=r["pct"])
                elif t == "NOMINEE_FOR":
                    nom = self.company(r["holder"].get("number"), r["holder"]["name"])
                    pr, _ = self.person_for(ref(r["principal"]["name"]), r["principal"]["name"], r["principal"].get("dob"), ctx)
                    scope = self.company(None, r["scope"]["name"])
                    self.edge(t, nom, pr, did, "rules_extractor", sens, AS_OF, None, AS_OF, scope=scope)
                elif t == "APPOINTS_BOARD":
                    pr, _ = self.person_for(ref(r["holder"]["name"]), r["holder"]["name"], context=ctx)
                    self.edge(t, pr, self.company(None, r["company"]["name"]), did, "rules_extractor", sens, AS_OF,
                              None, AS_OF, majority=True)
                elif t in ("SETTLOR_OF", "TRUSTEE_OF", "BENEFICIARY_OF", "PROTECTOR_OF"):
                    pr, _ = self.person_for(ref(r["holder"]["name"]), r["holder"]["name"], context=ctx)
                    self.edge(t, pr, self.trust(r["trust"]), did, "rules_extractor", sens, AS_OF, None, AS_OF)
                elif t == "FAMILY_OF":
                    a, _ = self.person_for(ref(r["a"]["name"]), r["a"]["name"], r["a"].get("dob"), ctx)
                    b, _ = self.person_for(ref(r["b"]["name"]), r["b"]["name"], r["b"].get("dob"), ctx)
                    self.edge(t, a, b, did, "rules_extractor", sens, AS_OF, None, AS_OF, relation=r["relation"])
                elif t == "SUSPECTED_CONTROL":
                    pr, _ = self.person_for(ref(r["holder"]["name"]), r["holder"]["name"], r["holder"].get("dob"), ctx)
                    self.edge(t, pr, self.company(None, r["company"]["name"]), did, "investigator_entry", sens,
                              AS_OF, None, AS_OF, case_ref=r["case_ref"])
        return self

    def _edge(self, eid):
        return next(e for e in self.edges if e["id"] == eid)

    def _context(self, d) -> set:
        """Registry numbers of the customer this document was supplied for and its immediate neighbours."""
        names = [m for m in (d["text"],)]
        ctx = set()
        for key, nid in self.company_by_name.items():
            if key and key in rs.norm_company(d["text"]):
                num = self.nodes[nid]["props"].get("number")
                if num:
                    ctx.add(num)
                for e in self.edges:     # companies this one owns or is owned by
                    if e["type"] == "OWNS_SHARES" and nid in (e["src"], e["dst"]):
                        other = e["dst"] if e["src"] == nid else e["src"]
                        n2 = self.nodes[other]["props"].get("number")
                        if n2:
                            ctx.add(n2)
        return ctx


def build_graph(src: dict, **kw) -> Builder:
    return Builder(src, **kw).build()
