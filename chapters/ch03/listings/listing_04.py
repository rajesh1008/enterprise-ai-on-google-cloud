# The five steps as one function (gcplab/governance/lab.py runs them inline in main, timing each)
def propagate(change, reg, index, caches, embed, probe_questions):
    steps = []
    # 1 registry: the only place status is decided
    for doc in change["superseded"]:
        reg[doc]["status"] = "superseded"; reg[doc + "@2.0"] = new_row(doc, "2.0")
    for doc in change["withdrawn"]:
        reg[doc]["status"] = "withdrawn"
    active = {f"{r['doc_id']}@{r['version']}" for r in reg.values() if r["status"] == "active"}
    # 2 index: delete every chunk whose doc@version is no longer active
    steps.append(("delete", index.delete_where(lambda r: f"{r['doc']}@{r['ver']}" not in active)))
    # 3 index: embed and upsert the new versions, with registry metadata on every chunk
    steps.append(("upsert", upsert_versions(index, embed, [d for d in change["superseded"]])))
    # 4 caches: purge every entry whose sources include a version that is no longer active
    steps.append(("purge", sum(c.purge_sources(all_versions() - active) for c in caches)))
    # 5 probe: ask the labeled questions for the changed documents; no inactive chunk may appear
    steps.append(("probe", probe(index, probe_questions, active)))
    return steps
