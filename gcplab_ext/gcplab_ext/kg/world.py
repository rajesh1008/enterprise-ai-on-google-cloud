"""The synthetic world: Halcyon's twelve corporate KYC cases plus a background population.

Every person, company and trust here is invented. Company numbers use a 0911xxxx range and fictional names; any
resemblance to a real company or person is accidental. The gold graph is the truth the build is scored against.
"""
from __future__ import annotations
import datetime as dt, random

AS_OF = "2026-11-30"
SEED = 2120

GIVEN = ["Ruth", "Callum", "Hannah", "Joseph", "Imran", "Megan", "Victor", "Amara", "Fergus", "Ailsa", "Nikhil",
         "Priyanka", "Rohan", "Gwen", "Dmitri", "Elaine", "Morag", "Alasdair", "Iain", "Euan", "Isla", "Leonard",
         "Simone", "Tobias", "Cordelia", "Oleksandr", "Wendy", "Gareth", "Beatrice", "Conrad", "Aisha", "Tomasz",
         "Bethan", "Kwame", "Siobhan", "Mohammed", "Katarzyna", "Yusuf", "Eleanor", "Rhys", "Chloe", "Arjun",
         "Zainab", "Patrick", "Lucy", "Owain", "Mei", "Hamish", "Freya", "Daniel", "Nia", "Samuel", "Ines",
         "Graham", "Lowri", "Matteo", "Esther", "Kieran", "Fatima", "Stuart"]
FAMILY = ["Ashdown", "Reid", "Pryce", "Qureshi", "Holt", "Lindqvist", "Osei", "Dunmore", "Shah", "Talbot", "Volkov",
          "Grant", "Kerr", "Baird", "Fisk", "Achterberg", "Wren", "Wren-Ashby", "Petrenko", "Kirkby", "Coyle",
          "Lowther", "Rahman", "Nowak", "Evans", "Mensah", "Byrne", "Hussain", "Kowalczyk", "Demir", "Hughes",
          "Morgan", "Patel", "Akhtar", "Doyle", "Llewellyn", "Chen", "Mackenzie", "Lund", "Okoro", "Ferrari",
          "Abara", "Sinclair", "Malik", "Thornton", "Gallagher", "Price", "Bianchi", "Iqbal", "Forsyth"]
COMPANY_WORDS = ["Amber", "Beacon", "Cedar", "Drummond", "Elm", "Falcon", "Granite", "Heron", "Ivory", "Juniper",
                 "Kestrel", "Larch", "Meridian", "Northfield", "Orchard", "Pennine", "Quayside", "Rowan", "Saltire",
                 "Thistle", "Upland", "Vale", "Willow", "Yarrow", "Zephyr", "Ashby", "Brook", "Copper", "Dale",
                 "Ember", "Fern", "Glen", "Harbour", "Iris", "Jet", "Kiln", "Linnet", "Moor", "Nettle", "Oak"]
COMPANY_TRADES = ["Joinery", "Logistics", "Foods", "Property", "Trading", "Marine", "Engineering", "Consulting",
                  "Digital", "Imports", "Haulage", "Estates", "Textiles", "Analytics", "Ceramics", "Bakeries",
                  "Plumbing", "Media", "Interiors", "Recycling"]
POSTCODES = ["LS1 4DT", "M1 3BN", "BD1 2RU", "YO1 7HH", "NE1 3NN", "S1 2HE", "HX1 1UN", "HD1 2TA", "WF1 2EB",
             "L2 2DP", "EH1 1YZ", "G1 3SL", "CF10 1EP", "BS1 4ST", "LS6 2QR", "M14 5RS"]

# Transliteration and spelling variants a real register and a real customer file both contain.
VARIANTS = {"Oleksandr": ["Olexandr", "Aleksandr"], "Mohammed": ["Mohammad", "Muhammad"], "Yusuf": ["Yousef"],
            "Katarzyna": ["Katarzina"], "Siobhan": ["Siobhán"], "Dmitri": ["Dmitry", "Dmitriy"],
            "Wren-Ashby": ["Wren Ashby"], "Achterberg": ["Achterburg"]}


class World:
    def __init__(self):
        self.persons: dict[str, dict] = {}
        self.companies: dict[str, dict] = {}
        self.trusts: dict[str, dict] = {}
        self.edges: list[dict] = []
        self.cases: list[dict] = []
        self.screening: dict[str, list[dict]] = {"pep": [], "sanctions": []}
        self.defects: list[dict] = []          # injected source defects, for scoring the quality checks
        self._n = 0

    def P(self, key, given, family, dob, nat="GB", postcode=None, middle=None, pep=False):
        self.persons[key] = {"id": key, "given": given, "middle": middle, "family": family, "dob": dob,
                             "nationality": nat, "postcode": postcode or "LS1 4DT", "pep": pep}
        return key

    def C(self, key, name, juris="GB", number=None, address=None, trade=None):
        self.companies[key] = {"id": key, "name": name, "jurisdiction": juris, "number": number,
                               "address": address, "trade": trade}
        return key

    def T(self, key, name):
        self.trusts[key] = {"id": key, "name": name}
        return key

    def E(self, typ, src, dst, sens=None, **props):
        self._n += 1
        e = {"id": f"G{self._n:04d}", "type": typ, "src": src, "dst": dst,
             "props": dict({"valid_from": props.pop("valid_from", "2018-01-01"),
                            "valid_to": props.pop("valid_to", None)}, **props)}
        if sens:
            e["props"]["sensitivity"] = sens
        self.edges.append(e)
        return e["id"]


def full_name(p: dict) -> str:
    return " ".join(x for x in (p["given"], p["middle"], p["family"]) if x)


def build(seed: int = SEED) -> World:
    w = World()
    P, C, T, E = w.P, w.C, w.T, w.E
    addr = lambda i, pc: f"{10 + i} {['Mill', 'Station', 'Bridge', 'Market', 'Church'][i % 5]} Street, {pc}"

    # CL01 — votes and shares diverge.
    C("CL01", "Ashdown Joinery Ltd", number="09110001", address=addr(1, "HX1 1UN"), trade="Joinery")
    P("p_ruth", "Ruth", "Ashdown", "1971-02-09", postcode="HX1 1UN")
    P("p_callum", "Callum", "Reid", "1984-07-22", postcode="HX1 1UN", middle="James")
    E("OWNS_SHARES", "p_ruth", "CL01", pct=80.0); E("HOLDS_VOTES", "p_ruth", "CL01", pct=45.0)
    E("OWNS_SHARES", "p_callum", "CL01", pct=20.0); E("HOLDS_VOTES", "p_callum", "CL01", pct=55.0)
    # CL02 — a two-layer UK chain where both methods agree.
    C("CL02", "Brackenfield Logistics Ltd", number="09110002", address=addr(2, "BD1 2RU"), trade="Logistics")
    C("c_bgroup", "Brackenfield Group Ltd", number="09110102", address=addr(3, "BD1 2RU"))
    P("p_hannah", "Hannah", "Pryce", "1966-11-30", postcode="BD1 2RU")
    P("p_joseph", "Joseph", "Pryce", "1993-04-05", postcode="BD1 2RU")
    P("p_imran", "Imran", "Qureshi", "1979-09-17", postcode="LS6 2QR")
    E("OWNS_SHARES", "c_bgroup", "CL02", pct=50.0); E("OWNS_SHARES", "p_imran", "CL02", pct=50.0)
    E("OWNS_SHARES", "p_hannah", "c_bgroup", pct=80.0); E("OWNS_SHARES", "p_joseph", "c_bgroup", pct=20.0)
    # CL03 — an overseas holding layer where multiplication and majority-stake attribution disagree.
    C("CL03", "Calder Valley Foods Ltd", number="09110003", address=addr(4, "HD1 2TA"), trade="Foods")
    C("c_calderh", "Calder Holdings Limited", juris="JE", address="3 Esplanade, St Helier, Jersey")
    P("p_victor", "Victor", "Lindqvist", "1958-06-03", nat="SE", postcode="HD1 2TA")
    P("p_amara", "Amara", "Osei", "1981-01-27", postcode="M14 5RS")
    P("p_megan", "Megan", "Holt", "1990-10-11", postcode="HD1 2TA")
    E("OWNS_SHARES", "c_calderh", "CL03", pct=70.0); E("OWNS_SHARES", "p_megan", "CL03", pct=30.0)
    E("OWNS_SHARES", "p_victor", "c_calderh", pct=60.0); E("OWNS_SHARES", "p_amara", "c_calderh", pct=40.0)
    # CL04 — a cross-holding cycle.
    C("CL04", "Dunmore Property Holdings Ltd", number="09110004", address=addr(5, "YO1 7HH"), trade="Property")
    C("c_dinv", "Dunmore Investments Ltd", number="09110104", address=addr(6, "YO1 7HH"))
    P("p_fergus", "Fergus", "Dunmore", "1962-03-19", postcode="YO1 7HH")
    P("p_ailsa", "Ailsa", "Dunmore", "1964-12-01", postcode="YO1 7HH")
    E("OWNS_SHARES", "p_fergus", "CL04", pct=60.0); E("OWNS_SHARES", "c_dinv", "CL04", pct=40.0)
    E("OWNS_SHARES", "CL04", "c_dinv", pct=30.0); E("OWNS_SHARES", "p_ailsa", "c_dinv", pct=70.0)
    # CL05 — a family that holds 72 per cent between three siblings, each below the threshold.
    C("CL05", "Eastgate Trading Ltd", number="09110005", address=addr(7, "LS1 4DT"), trade="Trading")
    for k, g, d in (("p_nikhil", "Nikhil", "1985-05-14"), ("p_priyanka", "Priyanka", "1987-08-02"),
                    ("p_rohan", "Rohan", "1990-01-23")):
        P(k, g, "Shah", d, postcode="LS1 4DT")
        E("OWNS_SHARES", k, "CL05", pct=24.0)
    P("p_gwen", "Gwen", "Talbot", "1975-07-07", postcode="WF1 2EB")
    E("OWNS_SHARES", "p_gwen", "CL05", pct=28.0)
    E("FAMILY_OF", "p_nikhil", "p_priyanka", relation="sibling"); E("FAMILY_OF", "p_nikhil", "p_rohan", relation="sibling")
    # CL06 — a nominee shareholder and control through board appointment.
    C("CL06", "Fenwick Marine Services Ltd", number="09110006", address=addr(8, "NE1 3NN"), trade="Marine")
    C("c_harbour", "Harbour Nominees Ltd", number="09110106", address=addr(9, "NE1 3NN"))
    P("p_dmitri", "Dmitri", "Volkov", "1969-02-28", nat="CY", postcode="NE1 3NN")
    P("p_elaine", "Elaine", "Grant", "1960-09-09", postcode="NE1 3NN")
    E("OWNS_SHARES", "c_harbour", "CL06", pct=100.0); E("OWNS_SHARES", "p_elaine", "c_harbour", pct=100.0)
    E("NOMINEE_FOR", "c_harbour", "p_dmitri"); E("APPOINTS_BOARD", "p_dmitri", "CL06", majority=True)
    # CL07 — a family trust.
    C("CL07", "Glenrothes Engineering Ltd", number="09110007", address=addr(10, "EH1 1YZ"), trade="Engineering")
    T("t_glen", "Glenrothes Family Trust")
    P("p_morag", "Morag", "Kerr", "1968-04-16", postcode="EH1 1YZ")
    P("p_alasdair", "Alasdair", "Kerr", "1941-10-03", postcode="EH1 1YZ")
    P("p_iain", "Iain", "Baird", "1957-12-12", postcode="G1 3SL")
    P("p_euan", "Euan", "Kerr", "1996-06-21", postcode="EH1 1YZ")
    P("p_isla", "Isla", "Kerr", "1999-03-30", postcode="EH1 1YZ")
    E("OWNS_SHARES", "t_glen", "CL07", pct=60.0); E("OWNS_SHARES", "p_morag", "CL07", pct=40.0)
    E("SETTLOR_OF", "p_alasdair", "t_glen"); E("TRUSTEE_OF", "p_morag", "t_glen"); E("TRUSTEE_OF", "p_iain", "t_glen")
    E("BENEFICIARY_OF", "p_euan", "t_glen"); E("BENEFICIARY_OF", "p_isla", "t_glen")
    # CL08 — ownership changed during the year.
    C("CL08", "Harrowgate Consulting Ltd", number="09110008", address=addr(11, "LS6 2QR"), trade="Consulting")
    P("p_leonard", "Leonard", "Fisk", "1955-08-25", postcode="LS6 2QR")
    P("p_simone", "Simone", "Achterberg", "1977-11-04", nat="NL", postcode="LS6 2QR")
    E("OWNS_SHARES", "p_leonard", "CL08", pct=100.0, valid_from="2019-05-01", valid_to="2026-02-28")
    E("OWNS_SHARES", "p_leonard", "CL08", pct=30.0, valid_from="2026-03-01")
    E("OWNS_SHARES", "p_simone", "CL08", pct=70.0, valid_from="2026-03-01")
    # CL09 — the owner's spouse is a politically exposed person.
    C("CL09", "Ilkley Digital Ltd", number="09110009", address=addr(12, "LS1 4DT"), trade="Digital")
    P("p_tobias", "Tobias", "Wren", "1980-02-14", postcode="LS1 4DT")
    P("p_cordelia", "Cordelia", "Wren-Ashby", "1982-05-30", postcode="LS1 4DT", pep=True)
    E("OWNS_SHARES", "p_tobias", "CL09", pct=100.0); E("FAMILY_OF", "p_tobias", "p_cordelia", relation="spouse")
    w.screening["pep"].append({"list_id": "PEP-0042", "name": "Cordelia Wren-Ashby", "dob": "1982-05-30",
                               "role": "member of a national legislature (synthetic)"})
    # CL10 — an overseas parent and a sanctions namesake.
    C("CL10", "Jesmond Imports Ltd", number="09110010", address=addr(13, "NE1 3NN"), trade="Imports")
    C("c_kestrel", "Kestrel Holdings Ltd", juris="VG", address="PO Box 71, Road Town, Tortola")
    P("p_oleks", "Oleksandr", "Petrenko", "1975-03-14", nat="GB", postcode="NE1 3NN")
    E("OWNS_SHARES", "c_kestrel", "CL10", pct=100.0); E("OWNS_SHARES", "p_oleks", "c_kestrel", pct=100.0)
    w.screening["sanctions"].append({"list_id": "SAN-1187", "name": "Olexandr PETRENKO", "dob": "1962-08-02",
                                     "regime": "synthetic regime"})
    # CL11 — a restricted investigation edge.
    C("CL11", "Kirkby Haulage Ltd", number="09110011", address=addr(14, "S1 2HE"), trade="Haulage")
    P("p_wendy", "Wendy", "Kirkby", "1973-09-01", postcode="S1 2HE")
    P("p_gareth", "Gareth", "Coyle", "1970-01-15", postcode="S1 2HE")
    E("OWNS_SHARES", "p_wendy", "CL11", pct=100.0)
    E("SUSPECTED_CONTROL", "p_gareth", "CL11", sens="investigation", case_ref="FCI-2026-0412")
    # CL12 — conflicting filings: 110 per cent on the register at the review date.
    C("CL12", "Lowther Estates Ltd", number="09110012", address=addr(15, "CF10 1EP"), trade="Estates")
    P("p_beatrice", "Beatrice", "Lowther", "1959-07-19", postcode="CF10 1EP")
    P("p_conrad", "Conrad", "Lowther", "1961-03-08", postcode="CF10 1EP")
    E("OWNS_SHARES", "p_beatrice", "CL12", pct=60.0); E("OWNS_SHARES", "p_conrad", "CL12", pct=40.0)

    w.cases = [
        {"case": "CL01", "expect": {"ubos": {"p_ruth", "p_callum"}, "route": "clear"}},
        {"case": "CL02", "expect": {"ubos": {"p_imran", "p_hannah"}, "route": "clear"}},
        {"case": "CL03", "expect": {"ubos": {"p_victor", "p_amara", "p_megan"}, "route": "clear"}},
        {"case": "CL04", "expect": {"ubos": {"p_fergus", "p_ailsa"}, "route": "edd_review"}},
        {"case": "CL05", "expect": {"ubos": {"p_gwen"}, "route": "edd_review"}},
        {"case": "CL06", "expect": {"ubos": {"p_dmitri"}, "route": "edd_review"}},
        {"case": "CL07", "expect": {"ubos": {"p_morag", "p_alasdair", "p_iain", "p_euan", "p_isla"}, "route": "edd_review"}},
        {"case": "CL08", "expect": {"ubos": {"p_simone", "p_leonard"}, "route": "clear",
                                    "ubos_2025_06_30": {"p_leonard"}}},
        {"case": "CL09", "expect": {"ubos": {"p_tobias"}, "route": "edd_review"}},
        {"case": "CL10", "expect": {"ubos": {"p_oleks"}, "route": "clear"}},
        {"case": "CL11", "expect": {"ubos": {"p_wendy"}, "route": "clear", "route_fincrime": "refer_mlro"}},
        {"case": "CL12", "expect": {"ubos": {"p_beatrice", "p_conrad"}, "route": "abstain_data_quality"}},
    ]
    _background(w, random.Random(seed))
    return w


def _partition(rng, k):
    """Split 100 into k whole-number holdings, none below 5."""
    while True:
        cuts = sorted(rng.sample(range(5, 96), k - 1))
        parts = [b - a for a, b in zip([0] + cuts, cuts + [100])]
        if min(parts) >= 5:
            return [float(x) for x in parts]


def _background(w: World, rng: random.Random, n_companies: int = 120, n_persons: int = 170):
    used = {(p["given"], p["family"]) for p in w.persons.values()}
    pkeys = []
    while len(pkeys) < n_persons:
        g, f = rng.choice(GIVEN), rng.choice(FAMILY)
        if (g, f) in used:
            continue
        used.add((g, f))
        k = f"bp{len(pkeys):03d}"
        y = rng.randint(1945, 2001)
        w.P(k, g, f, f"{y}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}", postcode=rng.choice(POSTCODES),
            middle=rng.choice([None, None, None, "Anne", "John", "Marie", "Lee"]))
        pkeys.append(k)
    # Namesakes: different people who share a full name with someone already in the book.
    for i, src in enumerate(rng.sample(pkeys, 8)):
        p = w.persons[src]
        y = int(p["dob"][:4]) + rng.choice([-17, -11, 9, 14])
        k = f"bn{i:02d}"
        w.P(k, p["given"], p["family"], f"{y}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            postcode=rng.choice(POSTCODES))
        pkeys.append(k)
    ckeys, names = [], {c["name"] for c in w.companies.values()}
    while len(ckeys) < n_companies:
        nm = f"{rng.choice(COMPANY_WORDS)} {rng.choice(COMPANY_TRADES)} Ltd"
        if nm in names:
            continue
        names.add(nm)
        k = f"bc{len(ckeys):03d}"
        w.C(k, nm, number=f"0912{len(ckeys):04d}", address=f"{rng.randint(1, 200)} High Street, {rng.choice(POSTCODES)}",
            trade=nm.split()[1])
        ckeys.append(k)
    # Ownership: later companies may be owned by earlier ones, so the background is acyclic by construction.
    for i, ck in enumerate(ckeys):
        k = rng.choice([1, 2, 2, 3])
        seen = set()
        for pct in _partition(rng, k) if k > 1 else [100.0]:
            holder = None
            while holder is None or holder in seen:
                holder = rng.choice(ckeys[:i]) if i > 10 and rng.random() < 0.2 else rng.choice(pkeys)
            seen.add(holder)
            w.E("OWNS_SHARES", holder, ck, pct=pct, valid_from=f"{rng.randint(2010, 2024)}-{rng.randint(1, 12):02d}-01")
        if rng.random() < 0.15:
            a, b = rng.sample(pkeys, 2)
            w.E("FAMILY_OF", a, b, relation=rng.choice(["spouse", "sibling", "parent"]))
    # Ten background companies changed hands between 2025 and 2026: the temporal questions ask about both sides.
    w.changed = []
    for ck in rng.sample(ckeys, 10):
        when = f"{rng.choice([2025, 2026])}-{rng.randint(1, 10):02d}-01"
        prev = (dt.date.fromisoformat(when) - dt.timedelta(days=1)).isoformat()
        cur = [e for e in w.edges if e["dst"] == ck and e["type"] == "OWNS_SHARES" and e["props"]["valid_to"] is None]
        if any(e["props"]["valid_from"] >= when for e in cur):
            continue
        for e in cur:
            e["props"]["valid_to"] = prev
        k = rng.choice([1, 2])
        for pct, h in zip(_partition(rng, k) if k > 1 else [100.0], rng.sample(pkeys, k)):
            w.E("OWNS_SHARES", h, ck, pct=pct, valid_from=when)
        w.changed.append({"company": ck, "changed_on": when})
    for i, pk in enumerate(rng.sample(pkeys, 4)):
        w.persons[pk]["pep"] = True
        p = w.persons[pk]
        w.screening["pep"].append({"list_id": f"PEP-{100 + i:04d}", "name": full_name(p), "dob": p["dob"],
                                   "role": "senior public official (synthetic)"})
    w.screening["sanctions"].append({"list_id": "SAN-2201", "name": "Arkady MOROZOV", "dob": "1959-11-11",
                                     "regime": "synthetic regime"})
    w.background = {"persons": pkeys, "companies": ckeys}


def gold_nodes(w: World) -> dict:
    nodes = {}
    for k, p in w.persons.items():
        nodes[k] = {"label": "Person", "props": {"name": full_name(p), "dob": p["dob"], "pep": p["pep"]}}
    for k, c in w.companies.items():
        nodes[k] = {"label": "Company", "props": {"name": c["name"], "jurisdiction": c["jurisdiction"],
                                                  "number": c["number"], "address": c["address"]}}
    for k, t in w.trusts.items():
        nodes[k] = {"label": "Trust", "props": {"name": t["name"]}}
    return nodes
