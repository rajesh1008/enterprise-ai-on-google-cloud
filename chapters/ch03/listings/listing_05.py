# gcplab/governance/lab.py: the serve-time registry gate
def gate(src_keys, reg):
    """A chunk may be served only if its doc@version is registered and active."""
    active = {f"{r['doc_id']}@{r['version']}" for r in reg.values() if r["status"] == "active"}
    return [s in active for s in src_keys]
