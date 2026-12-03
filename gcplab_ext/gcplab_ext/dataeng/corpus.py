"""Retrieval corpus construction with source-level provenance, incremental maintenance and ownership.

Chapter 23 governs the corpus *registry* (owners, approvers, review dates, withdrawal). This module is the
data pipeline underneath it: it turns registry-approved document versions into chunks, gives every chunk
the provenance needed to cite and audit it (document, version, content hash, source location, owner,
approver, access group, pipeline run), maintains the index incrementally when documents change, and
reconciles the index back to the registry. The documents are the synthetic 48-document Halcyon policy
library used in Chapters 21 and 23.
"""
from __future__ import annotations
import copy, hashlib, json, pathlib, re

FIX = pathlib.Path(__file__).resolve().parent / "fixtures" / "policy_library.json"
CORPORA = {  # corpus: (owner, access group) -- the Chapter 23 heads of function and groups
    "lending": ("Ruth Pemberton", "grp-lending-staff"), "mortgages": ("Alun Price", "grp-mortgage-staff"),
    "fincrime": ("Priya Raman", "grp-fincrime-analysts"), "payments": ("Leila Haddad", "grp-payments-ops"),
    "service": ("Sian Morris", "grp-service-staff"), "operations": ("Carys Lloyd", "grp-ops-staff"),
}
APPROVER = "Carys Lloyd"
PROVENANCE_FIELDS = ("doc_id", "doc_version", "chunk_index", "content_hash", "source_uri", "corpus", "owner",
                     "approver", "access_group", "effective_from", "pipeline_run")
CHUNK_WORDS = 60


def norm(t: str) -> str:
    return " ".join(t.split())


def h(t: str) -> str:
    return hashlib.sha256(norm(t).encode()).hexdigest()[:16]


def registry_v1() -> dict:
    docs = json.loads(FIX.read_text())
    reg = {}
    for d in docs:
        owner, group = CORPORA[d["segment"]]
        reg[d["id"]] = {"doc_id": d["id"], "title": d["title"], "text": d["text"], "corpus": d["segment"],
                        "version": 1, "status": "current", "owner": owner,
                        "approver": APPROVER if owner != APPROVER else "Priya Raman", "author": owner,
                        "access_group": group, "effective_from": "2026-10-01"}
    return reg


def chunks_for(doc: dict, run: str) -> list[dict]:
    words = norm(doc["text"]).split()
    out = []
    for i in range(0, len(words), CHUNK_WORDS):
        text = " ".join(words[i:i + CHUNK_WORDS])
        ch = h(text)
        out.append({"chunk_id": hashlib.sha256(f"{doc['doc_id']}|{i // CHUNK_WORDS}|{ch}".encode()).hexdigest()[:16],
                    "text": text, "doc_id": doc["doc_id"], "doc_version": doc["version"], "chunk_index": i // CHUNK_WORDS,
                    "content_hash": ch, "doc_content_hash": h(doc["text"]),
                    "source_uri": f"dms://policies/{doc['doc_id']}/v{doc['version']}", "corpus": doc["corpus"],
                    "owner": doc["owner"], "approver": doc["approver"], "access_group": doc["access_group"],
                    "effective_from": doc["effective_from"], "pipeline_run": run})
    return out


def publishable(doc: dict) -> tuple[bool, str]:
    if doc["status"] != "current":
        return False, "not current"
    if doc["approver"] == doc["author"]:
        return False, "four-eyes: approver is the author"
    return True, ""


def build(reg: dict, run: str) -> tuple[dict, list]:
    index, held = {}, []
    for d in sorted(reg.values(), key=lambda d: d["doc_id"]):
        ok, why = publishable(d)
        if not ok:
            if d["status"] == "current":
                held.append({"doc_id": d["doc_id"], "reason": why})
            continue
        for c in chunks_for(d, run):
            index[c["chunk_id"]] = c
    return index, held


META = ("doc_version", "source_uri", "owner", "approver", "access_group", "effective_from", "pipeline_run")


def plan(index: dict, reg: dict, run: str, previous_reg: dict | None = None) -> dict:
    """Incremental maintenance. Chunks are keyed by content, so a document whose text is unchanged after
    normalisation keeps its chunks (and embeddings) and only has its metadata updated; a held change keeps
    the previously published version live."""
    target, held = {}, []
    for d in sorted(reg.values(), key=lambda d: d["doc_id"]):
        ok, why = publishable(d)
        if not ok and d["status"] == "current" and previous_reg and d["doc_id"] in previous_reg:
            held.append({"doc_id": d["doc_id"], "reason": why, "kept_version": previous_reg[d["doc_id"]]["version"]})
            d = previous_reg[d["doc_id"]]
            ok = publishable(d)[0]
        elif not ok and d["status"] == "current":
            held.append({"doc_id": d["doc_id"], "reason": why}); continue
        if not ok:
            continue
        for c in chunks_for(d, run):
            target[c["chunk_id"]] = c
    upsert = sorted(k for k in target.keys() - index.keys())
    delete = sorted(k for k in index.keys() - target.keys())
    meta = sorted(k for k in target.keys() & index.keys() if any(index[k][f] != target[k][f] for f in META if f != "pipeline_run"))
    unchanged = len(target.keys() & index.keys()) - len(meta)
    return {"target": target, "upsert": upsert, "delete": delete, "metadata_only": meta, "unchanged": unchanged, "held": held}


def apply(index: dict, p: dict) -> dict:
    new = {k: v for k, v in index.items() if k not in set(p["delete"])}
    for k in p["upsert"] + p["metadata_only"]:
        new[k] = p["target"][k]
    return new


def naive_rebuild(index: dict, reg: dict, run: str) -> dict:
    """The first Halcyon builder: append chunks for any document whose DMS version changed, never delete,
    and keep the access group recorded at first ingestion."""
    new = dict(index)
    seen = {(c["doc_id"], c["doc_version"]) for c in index.values()}
    first_acl = {}
    for c in index.values():
        first_acl.setdefault(c["doc_id"], c["access_group"])
    for d in reg.values():
        if d["status"] != "current" or (d["doc_id"], d["version"]) in seen:
            continue
        for c in chunks_for(d, run):
            c = dict(c, access_group=first_acl.get(d["doc_id"], d["access_group"]))
            new[c["chunk_id"] + f":v{d['version']}"] = c
    return new


def reconcile(index: dict, reg: dict) -> dict:
    """Index against registry: every live chunk traces to a current, approved document version, with the
    registry's access group; every current document is fully present; nothing else is in the index."""
    current = {k: d for k, d in reg.items() if d["status"] == "current"}
    missing_prov = [k for k, c in index.items() if any(not c.get(f) and c.get(f) != 0 for f in PROVENANCE_FIELDS)]
    orphans = [k for k, c in index.items() if c.get("doc_id") not in reg]
    withdrawn = [k for k, c in index.items() if c.get("doc_id") in reg and reg[c["doc_id"]]["status"] != "current"]
    stale_version = [k for k, c in index.items() if c.get("doc_id") in current
                     and c.get("doc_version") != current[c["doc_id"]]["version"]]
    acl_mismatch = [k for k, c in index.items() if c.get("doc_id") in current
                    and c.get("access_group") != current[c["doc_id"]]["access_group"]]
    incomplete = []
    for k, d in current.items():
        if not publishable(d)[0]:
            continue
        have = {c["content_hash"] for c in index.values() if c.get("doc_id") == k and c.get("doc_version") == d["version"]}
        want = {c["content_hash"] for c in chunks_for(d, "x")}
        if have != want:
            incomplete.append(k)
    findings = {"chunks": len(index), "missing_provenance": len(missing_prov), "orphans": len(orphans),
                "withdrawn_still_indexed": len(withdrawn), "stale_version": len(stale_version),
                "acl_mismatch": len(acl_mismatch), "documents_incomplete": len(incomplete)}
    findings["clean"] = all(v == 0 for k, v in findings.items() if k != "chunks")
    return findings


def retrieve(index: dict, query: str, groups: set[str], k: int = 3) -> list[dict]:
    """Token-overlap retrieval with access trimming: enough to show what a citation carries."""
    q = set(re.findall(r"[a-z0-9:]+", query.lower()))
    scored = []
    for c in index.values():
        if c.get("access_group") not in groups:
            continue
        t = set(re.findall(r"[a-z0-9:]+", c.get("text", "").lower()))
        scored.append((len(q & t), c.get("doc_id", "?"), c.get("chunk_index", 0), c))
    scored.sort(key=lambda x: (-x[0], x[1], x[2]))
    return [{"doc_id": c.get("doc_id"), "doc_version": c.get("doc_version"), "chunk_index": c.get("chunk_index"),
             "content_hash": c.get("content_hash"), "source_uri": c.get("source_uri"), "score": s,
             "excerpt": c.get("text", "")[:120]} for s, _, _, c in scored[:k]]


def day_two(reg: dict) -> dict:
    """The change batch the DMS publishes on day two."""
    r = copy.deepcopy(reg)
    m = r["MOR-03"]; m["text"] = m["text"].replace("60 days before", "90 days before"); m["version"] = 2
    m["effective_from"] = "2026-12-01"
    p = r["PAY-02"]; p["status"] = "withdrawn"
    new = copy.deepcopy(p); new.update(doc_id="PAY-09", title="CHAPS Settlement Procedures (December 2026)", status="current",
                                       version=1, effective_from="2026-12-01",
                                       text=p["text"].replace("4:00 PM", "3:30 PM"))
    r["PAY-09"] = new
    l = r["LEN-04"]; l["text"] = l["text"].replace(". ", ".  \n"); l["version"] = 2          # reflow only
    f = r["FIN-05"]; f["access_group"] = "grp-fincrime-kyc"                                     # narrower audience
    o = r["OPE-05"]; o["text"] = o["text"] + " Exceptions require written approval."; o["version"] = 2
    o["approver"] = o["author"]                                                                 # self-approved
    return r


def run() -> dict:
    reg1 = registry_v1()
    idx1, held1 = build(reg1, "corpus-run-1")
    rec1 = reconcile(idx1, reg1)
    reg2 = day_two(reg1)
    p = plan(idx1, reg2, "corpus-run-2", previous_reg=reg1)
    idx2 = apply(idx1, p)
    rec2 = reconcile(idx2, {**reg2, "OPE-05": reg1["OPE-05"]})
    naive = naive_rebuild(idx1, reg2, "naive-run-2")
    rec_naive = reconcile(naive, reg2)
    injected = dict(idx2); injected["manual-upload-0001"] = {"chunk_id": "manual-upload-0001", "text": "CHAPS cut-off is 5:00 PM.",
                                                              "access_group": "grp-payments-ops"}
    rec_inj = reconcile(injected, {**reg2, "OPE-05": reg1["OPE-05"]})
    q = "What is the CHAPS cut-off time for same-day settlement?"
    g = {"grp-payments-ops"}
    return {"documents": len(reg1), "chunks_v1": len(idx1), "held_v1": held1, "reconcile_v1": rec1,
            "day_two": {"upsert": len(p["upsert"]), "delete": len(p["delete"]), "metadata_only": len(p["metadata_only"]),
                        "unchanged": p["unchanged"], "held": p["held"],
                        "upsert_docs": sorted({p["target"][k]["doc_id"] for k in p["upsert"]}),
                        "delete_docs": sorted({idx1[k]["doc_id"] for k in p["delete"]}),
                        "metadata_docs": sorted({p["target"][k]["doc_id"] for k in p["metadata_only"]})},
            "chunks_v2": len(idx2), "reconcile_v2": rec2, "naive_append_only": rec_naive, "manual_upload_injected": rec_inj,
            "query": q, "governed_top3": retrieve(idx2, q, g), "naive_top3": retrieve(naive, q, g),
            "cut_off_times_cited": {name: sorted({t for c in retrieve(ix, q, g) for t in re.findall(r"\d{1,2}:\d{2} [AP]M",
                                     next(x["text"] for x in ix.values() if x.get("content_hash") == c["content_hash"]
                                          and x.get("doc_id") == c["doc_id"]))})
                                    for name, ix in (("governed", idx2), ("naive", naive))},
            "embeddings_avoided_by_content_keys": p["unchanged"] + len(p["metadata_only"])}
