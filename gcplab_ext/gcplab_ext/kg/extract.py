"""Entity and relationship extraction.

Registry filings are parsed from their structured payload. Customer documents go through deterministic rules: a
stand-in for Document AI or a Gemini extraction step, used here because it runs offline and its errors are
inspectable. Its scores describe these rules on this synthetic corpus and nothing else.
"""
from __future__ import annotations
import re
from .sources import MONTHS

NAME = r"([A-Z][\w'\.-]*(?: [A-Z][\w'\.-]*){0,3})"
CO = r"([A-Z][\w&'-]*(?: [A-Z&][\w&'-]*){0,5}? (?:Ltd|Limited|LTD|LIMITED))"
DATE = r"(\d{1,2} (?:" + "|".join(MONTHS) + r") \d{4})"


def iso(d: str) -> str:
    dd, m, y = d.split()
    return f"{y}-{MONTHS.index(m) + 1:02d}-{int(dd):02d}"


def _hold_patterns():
    return [
        (re.compile(NAME + r" holds (\d[\d,]*) of 1,000 ordinary shares"), lambda m: (m[1], int(m[2].replace(",", "")) / 10, None)),
        (re.compile(r"(?:^|\. )" + r"((?:[A-Z][\w'\.-]*)(?: [A-Z&][\w&'\.-]*){0,5}): (\d[\d,]*) ordinary shares out of 1,000"),
         lambda m: (m[1], int(m[2].replace(",", "")) / 10, None)),
        (re.compile(NAME + r" has held (\d+(?:\.\d+)?) per cent of the issued share capital since " + DATE),
         lambda m: (m[1], float(m[2]), iso(m[3]))),
    ]


HOLD = _hold_patterns()


def extract(doc: dict) -> dict:
    """Return {"mentions": [...], "relations": [...]} with holders as surface strings."""
    t, typ = doc["text"], doc["type"]
    ments, rels = [], []
    if typ == "registry_filing":
        p = doc["payload"]
        for h in p["shareholders"]:
            if h["kind"] == "person":
                ments.append({"name": h["name"], "dob_my": h["dob_my"], "nationality": h["nationality"],
                              "postcode": h["postcode"]})
            holder = {"kind": h["kind"], "name": h["name"], "number": h.get("number"),
                      "jurisdiction": h.get("jurisdiction"), "dob_my": h.get("dob_my")}
            rels.append({"type": "OWNS_SHARES", "holder": holder, "company": {"number": p["company_number"],
                         "name": p["company_name"]}, "pct": round(h["shares"] * 100 / h["total"], 4)})
            if h.get("voting_pct") is not None:
                rels.append({"type": "HOLDS_VOTES", "holder": holder, "company": {"number": p["company_number"],
                             "name": p["company_name"]}, "pct": h["voting_pct"]})
            for tr in h.get("trustees", []):
                ments.append({"name": tr})
        return {"mentions": ments, "relations": rels}
    if typ == "share_register":
        m = re.match(r"Register of members of (.+?) \((.+?)\)", t)
        company = {"name": m[1], "jurisdiction": {"Jersey": "JE", "British Virgin Islands": "VG"}.get(m[2], "GB")}
        for pat, fn in HOLD:
            for mm in pat.finditer(t):
                holder, pct, since = fn(mm)
                kind = ("company" if re.search(r"\b(Ltd|Limited|LTD|LIMITED)$", holder) else
                        "trust" if re.search(r"\bTrust$", holder) else "person")
                if kind == "person":
                    ments.append({"name": holder})
                rels.append({"type": "OWNS_SHARES", "holder": {"kind": kind, "name": holder}, "company": company,
                             "pct": pct, "since": since})
    elif typ == "certificate_of_incumbency":
        m = re.search(r"Certificate of incumbency for " + CO + r" \((.+?)\)", t)
        company = {"name": m[1], "jurisdiction": {"Jersey": "JE", "British Virgin Islands": "VG"}.get(m[2], "GB")}
        for mm in re.finditer(r"Registered shareholder: " + NAME + r", born " + DATE + r", holding (\d[\d,]*) of 1,000 shares", t):
            ments.append({"name": mm[1], "dob": iso(mm[2])})
            rels.append({"type": "OWNS_SHARES", "holder": {"kind": "person", "name": mm[1], "dob": iso(mm[2])},
                         "company": company, "pct": int(mm[3].replace(",", "")) / 10})
    elif typ == "nominee_declaration":
        m = re.search(CO + r" \(company number (\d+)\) holds its shares in " + CO + r" as nominee for " + NAME +
                      r", born " + DATE, t)
        if m:
            ments.append({"name": m[4], "dob": iso(m[5])})
            rels.append({"type": "NOMINEE_FOR", "holder": {"kind": "company", "name": m[1], "number": m[2]},
                         "principal": {"name": m[4], "dob": iso(m[5])}, "scope": {"name": m[3]}})
    elif typ == "articles_extract":
        m = re.search(r"articles of association of " + CO + r": " + NAME +
                      r" has the right to appoint and remove a majority of the directors", t)
        if m:
            ments.append({"name": m[2]})
            rels.append({"type": "APPOINTS_BOARD", "holder": {"kind": "person", "name": m[2]},
                         "company": {"name": m[1]}, "majority": True})
    elif typ == "trust_deed_summary":
        m = re.search(r"Summary of the (.+? Trust) deed", t)
        trust = m[1]
        for role, key in (("SETTLOR_OF", "Settlor"), ("TRUSTEE_OF", "Trustees"), ("BENEFICIARY_OF", "Beneficiaries"),
                          ("PROTECTOR_OF", "Protector")):
            mm = re.search(key + r": (.+?)\.", t)
            if not mm:
                continue
            for nm in re.split(r", | and ", mm[1]):
                ments.append({"name": nm})
                rels.append({"type": role, "holder": {"kind": "person", "name": nm}, "trust": trust})
        mm = re.search(r"The trust holds (\d+) of 1,000 ordinary shares in " + CO, t)
        if mm:
            rels.append({"type": "OWNS_SHARES", "holder": {"kind": "trust", "name": trust},
                         "company": {"name": mm[2]}, "pct": int(mm[1]) / 10})
    elif typ == "related_party_declaration":
        m = re.search(r": (.+?) are (siblings|spouses)\.", t)
        if m:
            names = re.split(r", | and ", m[1])
            ments += [{"name": n} for n in names]
            rels += [{"type": "FAMILY_OF", "a": {"name": names[0]}, "b": {"name": n}, "relation": m[2][:-1]}
                     for n in names[1:]]
        m = re.search(r": " + NAME + r" is a parent of " + NAME + r"\.", t)
        if m:
            ments += [{"name": m[1]}, {"name": m[2]}]
            rels.append({"type": "FAMILY_OF", "a": {"name": m[1]}, "b": {"name": m[2]}, "relation": "parent"})
        m = re.search(NAME + r" declares that (?:his|her|their) spouse is " + NAME + r", born " + DATE, t)
        if m:
            ments += [{"name": m[1]}, {"name": m[2], "dob": iso(m[3])}]
            rels.append({"type": "FAMILY_OF", "a": {"name": m[1]}, "b": {"name": m[2], "dob": iso(m[3])},
                         "relation": "spouse"})
    elif typ == "investigation_note":
        m = re.search(r"case (FCI-\d{4}-\d{4})\. " + NAME + r", born " + DATE + r", appears to direct the operations of "
                      + CO, t)
        if m:
            ments.append({"name": m[2], "dob": iso(m[3])})
            rels.append({"type": "SUSPECTED_CONTROL", "holder": {"kind": "person", "name": m[2], "dob": iso(m[3])},
                         "company": {"name": m[4]}, "case_ref": m[1]})
        m = re.search(r"; " + NAME + r" is the registered owner", t)
        if m:
            ments.append({"name": m[1]})
    return {"mentions": ments, "relations": rels}


def score(docs: list[dict]) -> dict:
    """Mention recall and relation precision/recall against the gold annotations, by surface string."""
    tp_m = gold_m = pred_m = 0
    tp_r = gold_r = pred_r = 0
    misses = []
    for d in docs:
        if d["type"] == "registry_filing":
            continue
        out = extract(d)
        g = sorted(m["name"] for m in d.get("gold_mentions", []))
        p = sorted(m["name"] for m in out["mentions"])
        gold_m += len(g); pred_m += len(p)
        rem = list(p)
        for n in g:
            if n in rem:
                rem.remove(n); tp_m += 1
            else:
                misses.append({"doc": d["doc_id"], "missed": n})
        gold_r += len(d.get("gold_relations", []))
        pred_r += len(out["relations"])
        got = {(r["type"], round(r.get("pct") or 0, 1)) for r in out["relations"]}
        for r in d.get("gold_relations", []):
            if (r["type"], round(r.get("pct") or 0, 1)) in got:
                tp_r += 1
    return {"documents": sum(1 for d in docs if d["type"] != "registry_filing"),
            "mentions": {"gold": gold_m, "extracted": pred_m, "matched": tp_m,
                         "recall": round(tp_m / gold_m, 3), "precision": round(tp_m / pred_m, 3)},
            "relations": {"gold": gold_r, "extracted": pred_r, "matched_type_and_pct": tp_r,
                          "recall": round(tp_r / gold_r, 3), "precision": round(min(tp_r, pred_r) / pred_r, 3)},
            "missed_mentions_sample": misses[:6], "missed_mentions_total": len(misses)}
