# gcplab/evidence/pack.py (excerpt): verification walks the chain and stops at the first broken link.
def verify(pack):
    prev = GENESIS
    for i, e in enumerate(pack):
        if e.get("seq") != i:
            return {"ok": False, "at": i, "why": "sequence gap (record removed or inserted)"}
        if e.get("prev") != prev:
            return {"ok": False, "at": i, "why": "previous-hash mismatch (record removed, inserted or reordered)"}
        if digest({k: v for k, v in e.items() if k != "hash"}) != e.get("hash"):
            return {"ok": False, "at": i, "why": "content hash mismatch (record edited)"}
        prev = e["hash"]
    return {"ok": True, "records": len(pack), "head": prev}
