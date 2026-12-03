"""Render the gold world into the sources Halcyon actually holds: registry filings, customer documents, CRM
records, an investigation note and screening lists. Every mention keeps its gold identity for scoring only."""
from __future__ import annotations
import datetime as dt, hashlib, json, random
from .world import World, full_name, VARIANTS, AS_OF

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def long_date(d: str) -> str:
    y, m, dd = d.split("-")
    return f"{int(dd)} {MONTHS[int(m) - 1]} {y}"


def sha256(doc: dict) -> str:
    body = doc["text"] + "\n" + json.dumps(doc.get("payload"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _variant(rng, p: dict, style: str) -> str:
    g, m, f = p["given"], p["middle"], p["family"]
    if g in VARIANTS and rng.random() < 0.5:
        g = rng.choice(VARIANTS[g])
    if f in VARIANTS and rng.random() < 0.5:
        f = rng.choice(VARIANTS[f])
    if rng.random() < 0.04 and len(f) > 4:              # a keying error
        i = rng.randint(1, len(f) - 3)
        f = f[:i] + f[i + 1] + f[i] + f[i + 2:]
    if style == "registry":
        return f"{f.upper()}, {g}{' ' + m if m and rng.random() < 0.8 else ''}"
    if style == "initial" and rng.random() < 0.3:
        return f"{g[0]}. {f}"
    return " ".join(x for x in (g, m if m and rng.random() < 0.5 else None, f) if x)


def _company_variant(rng, name: str) -> str:
    r = rng.random()
    if r < 0.25:
        return name.replace(" Ltd", " Limited")
    if r < 0.35:
        return name.upper()
    return name


def edges_at(w: World, when: str, types=("OWNS_SHARES", "HOLDS_VOTES")):
    return [e for e in w.edges if e["type"] in types and e["props"]["valid_from"] <= when
            and (e["props"]["valid_to"] is None or when <= e["props"]["valid_to"])]


def build_sources(w: World, seed: int = 7) -> dict:
    rng = random.Random(seed)
    docs, crm, mentions, defects = [], [], [], [{"company": "CL12", "kind": "share_sum_over_100"}]
    multi = sorted(ck for ck in w.background["companies"]
                   if sum(1 for e in w.edges if e["dst"] == ck and e["type"] == "OWNS_SHARES") >= 2)
    keying_errors = set(multi[5:40:17])               # registry filings with a mistyped holding
    for ck in sorted(keying_errors):
        defects.append({"company": ck, "kind": "share_sum_over_100"})
    node = lambda k: w.persons.get(k) or w.companies.get(k) or w.trusts.get(k)

    def add(doc):
        doc["doc_id"] = f"D{len(docs) + 1:04d}"
        for m in doc.get("gold_mentions", []):
            m["doc"] = doc["doc_id"]
            m["mid"] = f"M{len(mentions) + 1:05d}"
            mentions.append(m)
        doc["sha256"] = sha256(doc)
        docs.append(doc)
        return doc["doc_id"]

    # 1. Registry filings: a snapshot at each date the ownership of a UK company changed.
    for ck, c in sorted(w.companies.items()):
        if not c["number"]:
            continue
        dates = sorted({e["props"]["valid_from"] for e in w.edges if e["dst"] == ck and e["type"] == "OWNS_SHARES"})
        for eff in dates:
            holders, ments, rels = [], [], []
            for e in sorted(edges_at(w, eff), key=lambda e: e["id"]):
                if e["dst"] != ck or e["type"] != "OWNS_SHARES":
                    continue
                h = node(e["src"])
                votes = next((v["props"]["pct"] for v in edges_at(w, eff, ("HOLDS_VOTES",))
                              if v["src"] == e["src"] and v["dst"] == ck), None)
                pct = e["props"]["pct"]
                if ck == "CL12" and e["src"] == "p_conrad":
                    pct = 50.0                                    # the keying error behind CL12
                if ck in keying_errors and not holders:
                    pct = min(pct + 15.0, 95.0)
                rec = {"shares": int(pct * 10), "total": 1000, "voting_pct": votes}
                if e["src"] in w.persons:
                    nm = _variant(rng, h, "registry")
                    rec.update(kind="person", name=nm, dob_my=h["dob"][5:7] + "/" + h["dob"][:4],
                               nationality=h["nationality"], postcode=h["postcode"])
                    ments.append({"name": nm, "dob_my": rec["dob_my"], "nationality": h["nationality"],
                                  "postcode": h["postcode"], "gold": e["src"], "source": "registry"})
                elif e["src"] in w.trusts:
                    trustees = [x["src"] for x in w.edges if x["type"] == "TRUSTEE_OF" and x["dst"] == e["src"]]
                    rec.update(kind="trust", name=h["name"].upper(),
                               trustees=[_variant(rng, w.persons[t], "registry") for t in trustees])
                else:
                    rec.update(kind="company", name=h["name"].upper(), number=h["number"],
                               jurisdiction=h["jurisdiction"])
                holders.append(rec)
                rels.append({"type": "OWNS_SHARES", "src": e["src"], "dst": ck, "pct": e["props"]["pct"]})
                if votes is not None:
                    rels.append({"type": "HOLDS_VOTES", "src": e["src"], "dst": ck, "pct": votes})
            filed = (dt.date.fromisoformat(eff) + dt.timedelta(days=rng.randint(3, 20))).isoformat()
            payload = {"company_number": c["number"], "company_name": c["name"].upper(), "effective": eff,
                       "filed_on": filed, "registered_office": c["address"], "shareholders": holders}
            text = (f"Confirmation statement for {c['name'].upper()} (company number {c['number']}), effective "
                    f"{long_date(eff)}, filed {long_date(filed)}. Registered office: {c['address']}. Shareholders: "
                    + "; ".join(f"{h['name']} {h['shares']} of {h['total']} shares" for h in holders) + ".")
            add({"type": "registry_filing", "sensitivity": "registry", "subject": ck, "effective": eff,
                 "filed_on": filed, "text": text, "payload": payload, "gold_relations": rels, "gold_mentions": ments})

    # 2. Customer documents.
    templates = [
        lambda h, n, pct, since: f"{h} holds {n} of 1,000 ordinary shares ({pct:g}%).",
        lambda h, n, pct, since: f"{h}: {n} ordinary shares out of 1,000 in issue.",
        lambda h, n, pct, since: f"{h} has held {pct:g} per cent of the issued share capital since {long_date(since)}.",
        lambda h, n, pct, since: f"The shareholding of {h} stands at {pct:g}%.",
    ]

    def register_doc(ck, phr_rng, conflict=False):
        c = w.companies[ck]
        lines, ments, rels = [], [], []
        if conflict:
            defects.append({"company": ck, "kind": "conflicting_sources"})
        for e in sorted(edges_at(w, AS_OF), key=lambda e: e["id"]):
            if e["dst"] != ck or e["type"] != "OWNS_SHARES":
                continue
            h = node(e["src"])
            nm = _variant(rng, h, "initial") if e["src"] in w.persons else _company_variant(rng, h["name"])
            pct = e["props"]["pct"]
            shown = pct - 5.0 if conflict and not lines else pct   # the customer's copy disagrees with the registry
            lines.append(phr_rng.choice(templates[:3] if conflict else templates)(nm, int(shown * 10), shown, e["props"]["valid_from"]))
            if e["src"] in w.persons:
                ments.append({"name": nm, "gold": e["src"], "source": "document"})
            rels.append({"type": "OWNS_SHARES", "src": e["src"], "dst": ck, "pct": pct})
        juris = {"GB": "England and Wales", "JE": "Jersey", "VG": "British Virgin Islands"}[c["jurisdiction"]]
        text = (f"Register of members of {_company_variant(rng, c['name'])} ({juris}), supplied by the customer, as at "
                f"{long_date(AS_OF)}. " + " ".join(lines))
        return add({"type": "share_register", "sensitivity": "customer", "subject": ck, "text": text,
                    "gold_relations": rels, "gold_mentions": ments})

    phr = random.Random(seed + 1)
    for ck in ["c_calderh", "c_kestrel", "CL03", "CL06", "CL07", "CL10", "CL12"]:
        register_doc(ck, phr)
    reg_cos = sorted(w.background["companies"])[::3]
    conflicted = {c for c in reg_cos if c in multi and c not in keying_errors and c not in {x["company"] for x in w.changed}}
    conflicted = set(sorted(conflicted)[2:12:5])
    for ck in reg_cos:
        register_doc(ck, phr, conflict=ck in conflicted)

    def prose(typ, subject, text, rels, ments, sens="customer"):
        return add({"type": typ, "sensitivity": sens, "subject": subject, "text": text, "gold_relations": rels,
                    "gold_mentions": ments})

    pd = lambda k: w.persons[k]
    prose("nominee_declaration", "CL06",
          f"Declaration of nominee shareholding. Harbour Nominees Ltd (company number 09110106) holds its shares in "
          f"Fenwick Marine Services Ltd as nominee for Dmitry Volkov, born {long_date(pd('p_dmitri')['dob'])}. "
          f"Harbour Nominees Ltd has no beneficial interest in those shares.",
          [{"type": "NOMINEE_FOR", "src": "c_harbour", "dst": "p_dmitri"}],
          [{"name": "Dmitry Volkov", "dob": pd("p_dmitri")["dob"], "gold": "p_dmitri", "source": "document"}])
    prose("certificate_of_incumbency", "c_kestrel",
          f"Certificate of incumbency for Kestrel Holdings Ltd (British Virgin Islands), issued by its registered agent "
          f"on {long_date('2026-10-12')}. Registered shareholder: Oleksandr Petrenko, born "
          f"{long_date(pd('p_oleks')['dob'])}, holding 1,000 of 1,000 shares.",
          [{"type": "OWNS_SHARES", "src": "p_oleks", "dst": "c_kestrel", "pct": 100.0}],
          [{"name": "Oleksandr Petrenko", "dob": pd("p_oleks")["dob"], "gold": "p_oleks", "source": "document"}])
    prose("articles_extract", "CL06",
          "Extract from the articles of association of Fenwick Marine Services Ltd: Dmitri Volkov has the right to "
          "appoint and remove a majority of the directors.",
          [{"type": "APPOINTS_BOARD", "src": "p_dmitri", "dst": "CL06", "majority": True}],
          [{"name": "Dmitri Volkov", "gold": "p_dmitri", "source": "document"}])
    prose("trust_deed_summary", "t_glen",
          "Summary of the Glenrothes Family Trust deed, supplied by the trustees. Settlor: Alasdair Kerr. Trustees: "
          "Morag Kerr and Iain Baird. Beneficiaries: Euan Kerr and Isla Kerr. The trust holds 600 of 1,000 ordinary "
          "shares in Glenrothes Engineering Ltd.",
          [{"type": "SETTLOR_OF", "src": "p_alasdair", "dst": "t_glen"},
           {"type": "TRUSTEE_OF", "src": "p_morag", "dst": "t_glen"},
           {"type": "TRUSTEE_OF", "src": "p_iain", "dst": "t_glen"},
           {"type": "BENEFICIARY_OF", "src": "p_euan", "dst": "t_glen"},
           {"type": "BENEFICIARY_OF", "src": "p_isla", "dst": "t_glen"},
           {"type": "OWNS_SHARES", "src": "t_glen", "dst": "CL07", "pct": 60.0}],
          [{"name": n, "gold": g, "source": "document"} for n, g in
           (("Alasdair Kerr", "p_alasdair"), ("Morag Kerr", "p_morag"), ("Iain Baird", "p_iain"),
            ("Euan Kerr", "p_euan"), ("Isla Kerr", "p_isla"))])
    prose("related_party_declaration", "CL05",
          "Related-party declaration for Eastgate Trading Ltd: Nikhil Shah, Priyanka Shah and Rohan Shah are siblings.",
          [{"type": "FAMILY_OF", "src": "p_nikhil", "dst": "p_priyanka", "relation": "sibling"},
           {"type": "FAMILY_OF", "src": "p_nikhil", "dst": "p_rohan", "relation": "sibling"}],
          [{"name": n, "gold": g, "source": "document"} for n, g in
           (("Nikhil Shah", "p_nikhil"), ("Priyanka Shah", "p_priyanka"), ("Rohan Shah", "p_rohan"))])
    prose("related_party_declaration", "CL09",
          f"Related-party declaration for Ilkley Digital Ltd: Tobias Wren declares that his spouse is Cordelia "
          f"Wren Ashby, born {long_date(pd('p_cordelia')['dob'])}, who holds a public function.",
          [{"type": "FAMILY_OF", "src": "p_tobias", "dst": "p_cordelia", "relation": "spouse"}],
          [{"name": "Tobias Wren", "gold": "p_tobias", "source": "document"},
           {"name": "Cordelia Wren Ashby", "dob": pd("p_cordelia")["dob"], "gold": "p_cordelia", "source": "document"}])
    prose("investigation_note", "CL11",
          f"Financial crime case FCI-2026-0412. Gareth Coyle, born {long_date(pd('p_gareth')['dob'])}, appears to "
          f"direct the operations of Kirkby Haulage Ltd; Wendy Kirkby is the registered owner. Do not disclose outside "
          f"financial crime.",
          [{"type": "SUSPECTED_CONTROL", "src": "p_gareth", "dst": "CL11", "case_ref": "FCI-2026-0412"}],
          [{"name": "Gareth Coyle", "dob": pd("p_gareth")["dob"], "gold": "p_gareth", "source": "document"},
           {"name": "Wendy Kirkby", "gold": "p_wendy", "source": "document"}], sens="investigation")
    # Related-party declarations collected for background customers.
    for e in w.edges:
        if e["type"] != "FAMILY_OF" or not e["src"].startswith(("bp", "bn")):
            continue
        held = sorted(x["dst"] for x in w.edges if x["type"] == "OWNS_SHARES" and x["src"] in (e["src"], e["dst"])
                      and x["dst"] in w.companies)
        a, b_ = w.persons[e["src"]], w.persons[e["dst"]]
        an, bn = _variant(rng, a, "crm"), _variant(rng, b_, "crm")
        rel = e["props"]["relation"]
        claim = f"{an} is a parent of {bn}." if rel == "parent" else f"{an} and {bn} are {rel}s."
        where = w.companies[held[0]]["name"] if held else "a personal account"
        prose("related_party_declaration", held[0] if held else None, f"Related-party declaration for {where}: {claim}",
              [{"type": "FAMILY_OF", "src": e["src"], "dst": e["dst"], "relation": rel}],
              [{"name": an, "gold": e["src"], "source": "document"}, {"name": bn, "gold": e["dst"], "source": "document"}])
    # Onboarding forms carry the facts a plain search answers well.
    for ck in [f"CL{i:02d}" for i in range(1, 13)] + sorted(w.background["companies"])[1::4]:
        c = w.companies[ck]
        prose("onboarding_form", ck,
              f"Corporate onboarding form. Company: {c['name']} (company number {c['number']}). Registered office: "
              f"{c['address']}. Nature of business: {c['trade'] or 'holding company'}.", [], [])
    # Local news that mentions the right names in the wrong role, the distractors a vector search finds.
    news = [("CL03", "Calder Valley Foods opens a second bakery line; managing director Megan Holt thanked Calder "
                     "Holdings for its support. The Jersey parent's shareholders were not named."),
            ("CL06", "Fenwick Marine Services wins a harbour maintenance contract. Elaine Grant, who owns Harbour "
                     "Nominees Ltd, attended the signing."),
            ("CL08", "Leonard Fisk founded Harrowgate Consulting in 2019 and remains its sole shareholder, the firm's "
                     "2025 brochure says."),
            ("CL10", "Jesmond Imports expands its warehouse. A spokesperson said Kestrel Holdings Ltd remains the "
                     "owner of the business.")]
    for ck, t in news:
        prose("news_item", ck, "Local news (synthetic). " + t, [], [])

    # 3. CRM person records: every case person and most of the background. Halcyon records the connected parties
    # of each corporate customer at onboarding, so a case person's record names the customer it is connected to.
    connected: dict[str, set] = {}
    for case in w.cases:
        frontier, seen = [case["case"]], {case["case"]}
        while frontier:
            n = frontier.pop()
            for e in w.edges:
                if e["dst"] == n and e["type"] != "SUSPECTED_CONTROL" and e["src"] not in seen:
                    seen.add(e["src"]); frontier.append(e["src"])
                if e["type"] == "NOMINEE_FOR" and e["src"] == n and e["dst"] not in seen:
                    seen.add(e["dst"]); frontier.append(e["dst"])
        for k in seen:
            if k in w.persons:
                connected.setdefault(k, set()).add(w.companies[case["case"]]["number"])
    for e in w.edges:
        if e["type"] == "OWNS_SHARES" and e["src"].startswith(("bp", "bn")) and w.companies.get(e["dst"], {}).get("number"):
            connected.setdefault(e["src"], set()).add(w.companies[e["dst"]]["number"])
    for k, p in sorted(w.persons.items()):
        if k.startswith(("bp", "bn")) and rng.random() < 0.4:
            continue
        nm = _variant(rng, p, "crm")
        crm.append({"crm_id": f"CRM{len(crm) + 1:05d}", "name": nm, "dob": p["dob"], "postcode": p["postcode"],
                    "nationality": p["nationality"], "connected_to": sorted(connected.get(k, ()))})
        mentions.append({"mid": f"M{len(mentions) + 1:05d}", "doc": None, "crm": crm[-1]["crm_id"], "name": nm,
                         "dob": p["dob"], "postcode": p["postcode"], "nationality": p["nationality"], "gold": k,
                         "source": "crm"})
    return {"docs": docs, "crm": crm, "mentions": mentions, "screening": w.screening, "defects": defects}
