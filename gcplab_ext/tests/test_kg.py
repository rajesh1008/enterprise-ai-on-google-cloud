"""Chapter 21A tests: ontology, extraction, entity resolution, ownership reasoning, temporal views, quality checks,
relationship-level access control, screening, evidence packs, retrieval and the static Spanner Graph artefacts."""
import copy, json, pathlib, re
import pytest
from gcplab_ext.kg import (access, agent, build, evidence, extract, graph, ontology, quality, resolve, retrieval,
                           run_lab, sources, world)

ROOT = pathlib.Path(__file__).resolve().parents[1]
GCP = ROOT / "gcp" / "kg"


@pytest.fixture(scope="module")
def env():
    w = world.build()
    src = sources.build_sources(w)
    b = build.build_graph(src)
    return w, src, b, graph.Graph(b.nodes, b.edges)


def co(w, b, ck):
    return b.company_by_number[w.companies[ck]["number"]]


def names(b, ids):
    return sorted(b.nodes[k]["props"]["name"] for k in ids)


# ---------- ontology ----------
def test_ontology_catches_dangling_domain_and_provenance_errors():
    nodes = {"p": {"label": "Person", "props": {"name": "A"}}, "c": {"label": "Company", "props": {"name": "C", "jurisdiction": "GB"}}}
    base = {"pct": 30.0, "sensitivity": "registry", "evidence": ["D1"]}
    edges = [{"id": "e1", "type": "OWNS_SHARES", "src": "p", "dst": "zz", "props": base},
             {"id": "e2", "type": "OWNS_SHARES", "src": "c", "dst": "p", "props": base},
             {"id": "e3", "type": "OWNS_SHARES", "src": "p", "dst": "c", "props": dict(base, evidence=[])},
             {"id": "e4", "type": "OWNS_SHARES", "src": "p", "dst": "c", "props": dict(base, pct=130.0)}]
    kinds = {v["kind"] for v in ontology.validate(nodes, edges)}
    assert kinds == {"dangling_edge", "domain_range", "no_provenance", "pct_out_of_range"}


def test_built_graph_conforms(env):
    w, src, b, G = env
    assert ontology.validate(b.nodes, b.edges) == []


# ---------- extraction and resolution ----------
def test_extractor_is_precise_but_misses_an_unanticipated_phrasing(env):
    s = extract.score(env[1]["docs"])
    assert s["mentions"]["precision"] == 1.0 and s["mentions"]["recall"] < 0.9


def test_jaro_winkler_reference_values():
    assert round(resolve.jaro_winkler("martha", "marhta"), 3) == 0.961
    assert round(resolve.jaro_winkler("dwayne", "duane"), 3) == 0.84


def test_transliteration_and_double_barrelled_names_fold():
    assert resolve.name_sim("PETRENKO, Olexandr", "Oleksandr Petrenko") == 1.0
    assert resolve.name_sim("Cordelia Wren Ashby", "WREN-ASHBY, Cordelia") == 1.0


def test_cannot_link_keeps_namesakes_apart():
    ms = [{"name": "Oleksandr Petrenko", "dob": "1975-03-14", "gold": 1},
          {"name": "PETRENKO, Oleksandr", "dob_my": "03/1975", "gold": 1},
          {"name": "Olexandr Petrenko", "dob": "1962-08-02", "gold": 2},
          {"name": "O. Petrenko", "gold": 3}]
    lab, _, _ = resolve.cluster(ms, 0.5)
    assert lab[0] == lab[1] and lab[0] != lab[2]
    lab2, _, _ = resolve.cluster(ms, 0.5, cannot_link=False, use_dob=False)
    assert lab2[0] == lab2[2]          # name-only merges two different people


# ---------- ownership reasoning ----------
def test_votes_shares_nominee_trust_and_divergence(env):
    w, src, b, G = env
    v = G.view(world.AS_OF)
    u1 = v.ubos(co(w, b, "CL01"))
    assert len(u1) == 2
    grounds = sorted(sorted(g["ground"] for g in x["grounds"]) for x in u1.values())
    assert ["votes_majority_stake", "votes_multiplicative"] in grounds   # Callum: 20% of shares, 55% of votes
    u6 = v.ubos(co(w, b, "CL06"))
    assert len(u6) == 1 and {g["ground"] for g in list(u6.values())[0]["grounds"]} >= {"board_appointment", "shares_multiplicative"}
    assert len(v.ubos(co(w, b, "CL07"))) == 5
    d = v.divergence(co(w, b, "CL03"))
    assert names(b, d["multiplicative_only"]) == ["Amara Osei"] and d["majority_stake_only"] == []


def test_cycle_and_related_party_flags(env):
    w, src, b, G = env
    v = G.view(world.AS_OF)
    assert [co(w, b, "CL04"), co(w, b, "c_dinv")] == sorted(v.cycles()[0])
    f = v.related_party_flags(co(w, b, "CL05"))
    assert len(f) == 1 and f[0]["combined_pct"] == 72.0


def test_valid_time_and_transaction_time(env):
    w, src, b, G = env
    c = co(w, b, "CL08")
    pct = lambda v: sorted(max(g["pct"] for g in x["grounds"]) for x in v.ubos(c).values())
    assert pct(G.view("2025-06-30")) == [100.0]
    assert pct(G.view("2026-03-05", known_on="2026-03-05")) == [100.0]   # not yet told of the sale
    assert pct(G.view("2026-03-05")) == [30.0, 70.0]


# ---------- quality ----------
def test_quality_checks_find_every_injected_defect(env):
    w, src, b, G = env
    f = quality.run(G, world.AS_OF)
    s = quality.score_injected(f, src["defects"], lambda ck: co(w, b, ck))
    assert s["detected"] == s["injected"] == 6


# ---------- agent, access and screening ----------
@pytest.mark.parametrize("role", ["relationship_manager", "kyc_analyst", "fincrime_investigator", "mlro"])
def test_routes_match_expectations(env, role):
    w, src, b, G = env
    for c in w.cases:
        exp = c["expect"].get("route_fincrime", c["expect"]["route"]) if role in ("fincrime_investigator", "mlro") else c["expect"]["route"]
        assert agent.investigate(G, b, src, w.companies[c["case"]]["number"], role, world.AS_OF)["route"] == exp, c["case"]


def test_restricted_edges_do_not_change_or_leak_into_other_roles(env):
    w, src, b, G = env
    clean = run_lab.strip_restricted(src)
    bc = build.build_graph(clean)
    Gc = graph.Graph(bc.nodes, bc.edges)
    for c in w.cases:
        n = w.companies[c["case"]]["number"]
        for role in ("relationship_manager", "kyc_analyst"):
            a = agent.investigate(G, b, src, n, role, world.AS_OF)
            z = agent.investigate(Gc, bc, clean, n, role, world.AS_OF)
            assert a["pack_sha256"] == z["pack_sha256"]
            assert all(d["sensitivity"] != "investigation" for d in a["documents"])
    assert not any(d["sensitivity"] == "investigation" for d in access.docs_visible("relationship_manager", src["docs"]))


def test_relationship_manager_never_sees_full_date_of_birth():
    assert "dob" not in access.person_view("relationship_manager", {"name": "X", "dob": "1970-01-01", "dob_my": "01/1970"})


def test_sanctions_namesake_is_discounted_but_name_only_screen_hits(env):
    w, src, b, G = env
    p = agent.investigate(G, b, src, "09110010", "kyc_analyst", world.AS_OF)
    (s,) = p["screening"].values()
    assert s["sanctions"][0]["decision"] == "discounted_dob_conflict" and s["name_only_sanctions"] == ["SAN-1187"]
    assert p["route"] == "clear"


# ---------- evidence ----------
def test_evidence_pack_verifies_and_detects_an_edited_document(env):
    w, src, b, G = env
    p = agent.investigate(G, b, src, "09110006", "fincrime_investigator", world.AS_OF)
    docs = {d["doc_id"]: d for d in src["docs"]}
    assert evidence.verify(p, docs) == []
    t = copy.deepcopy(docs)
    t[p["documents"][0]["doc_id"]]["text"] += " amended"
    assert evidence.verify(p, t) == [f"{p['documents'][0]['doc_id']} changed since the decision"]
    p2 = dict(p, route="clear")
    assert "pack hash mismatch" in evidence.verify(p2, docs)


# ---------- retrieval ----------
def test_graphrag_abstains_rather_than_answering_wrong(env):
    w, src, b, G = env
    gold = run_lab.gold_graph(w)
    r = retrieval.evaluate(w, src, b, G, gold, agent_mod=agent)
    s = r["summary"]
    assert s["ubo_current"]["graphrag"]["wrong"] == 0 and s["ubo_temporal"]["graphrag"]["wrong"] == 0
    assert s["ubo_current"]["vector_chain"]["correct"] < s["ubo_current"]["graphrag"]["correct"]
    assert s["registered_office"]["vector"]["correct"] == s["registered_office"]["graphrag"]["correct"]


def test_run_record_is_byte_identical_on_rerun(tmp_path, monkeypatch):
    outs = []
    for i in range(2):
        monkeypatch.setattr(run_lab, "OUT", tmp_path / f"r{i}.json")
        monkeypatch.setattr(run_lab, "PACK_OUT", tmp_path / f"p{i}.json")
        run_lab.main()
        outs.append(((tmp_path / f"r{i}.json").read_bytes(), (tmp_path / f"p{i}.json").read_bytes()))
    assert outs[0] == outs[1]


# ---------- static Google Cloud artefacts ----------
def test_static_spanner_graph_artefacts():
    ddl = (GCP / "schema.sql").read_text()
    assert "CREATE PROPERTY GRAPH KycGraph" in ddl and "INTERLEAVE IN PARENT" in ddl
    assert "SQL SECURITY DEFINER" in (GCP / "access_views.sql").read_text()
    gql = (GCP / "queries.gql").read_text()
    assert re.search(r"->\{1,\s*6\}", gql) and "valid_to IS NULL OR" in gql
    tf = (GCP / "terraform" / "main.tf").read_text()
    assert re.search(r'edition\s+=\s+"ENTERPRISE"', tf)
    assert "regional-europe-west2" in tf
    for f in GCP.rglob("*"):
        if f.is_file() and ".terraform" not in f.parts:
            t = f.read_text(errors="ignore")
            assert not re.search(r"(AIza[0-9A-Za-z_-]{20,}|BEGIN PRIVATE KEY|\"private_key\")", t), f
