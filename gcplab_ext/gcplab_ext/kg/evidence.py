"""Evidence packs: everything an auditor needs to re-derive a KYC ownership decision, hashed end to end."""
from __future__ import annotations
import hashlib, json
from .sources import sha256 as doc_hash

TOOL_VERSIONS = {"ontology": None, "extractor": "rules-1.3", "resolver": "er-2.1 (match>=0.85, review>=0.70)",
                 "ubo_policy": "ADR-021A v1"}


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def make_pack(case: dict, docs_by_id: dict) -> dict:
    cited = sorted({d for e in case["edges_cited"] for d in e["evidence"]})
    pack = dict(case, documents=[{"doc_id": d, "type": docs_by_id[d]["type"], "sha256": docs_by_id[d]["sha256"],
                                  "sensitivity": docs_by_id[d]["sensitivity"],
                                  "excerpt": docs_by_id[d]["text"][:160]} for d in cited])
    pack["pack_sha256"] = hashlib.sha256(canonical(pack)).hexdigest()
    return pack


def verify(pack: dict, docs_by_id: dict) -> list[str]:
    """Return problems; an empty list means every cited document is unchanged and the pack is intact."""
    probs = []
    body = {k: v for k, v in pack.items() if k != "pack_sha256"}
    if hashlib.sha256(canonical(body)).hexdigest() != pack["pack_sha256"]:
        probs.append("pack hash mismatch")
    for d in pack["documents"]:
        src = docs_by_id.get(d["doc_id"])
        if src is None:
            probs.append(f"{d['doc_id']} missing")
        elif doc_hash(src) != d["sha256"]:
            probs.append(f"{d['doc_id']} changed since the decision")
    return probs
