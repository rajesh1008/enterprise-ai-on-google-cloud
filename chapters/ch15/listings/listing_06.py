cited = sorted({c for cl in claims for c in (cl.get("cites") or [])}
               | set(ID_RE.findall(answer)))
row.update(
    fabricated=[c for c in cited if c not in DOC],
    outside_context=[c for c in cited if c in DOC and c not in ctx_ids],
    cites_gold=(gold in cited) if gold else None,
    key_in_cited=any(key.lower() in DOC[c]["text"].lower()
                     for c in cited if c in DOC) if key else None,
)
