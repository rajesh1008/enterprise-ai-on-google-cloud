"""Chapter 17A lab: python -m gcplab_ext.ctx.run_lab  (writes runs/ch17a_context_lab.json, runs/ch17a_manifest_example.json)

Everything is synthetic and offline. Readers are deterministic stand-ins (see reader.py); nothing calls Gemini,
Memory Bank, Sessions or any Google Cloud API. Results are labelled measured (properties of the assembled context,
computed exactly), simulation (answers of the stand-in readers) or arithmetic (documented prices applied to counts).
"""
from __future__ import annotations
import json, pathlib
from collections import Counter, defaultdict
from .core import Packet, Span, ntok, rate, u, sha, TODAY
from . import world, reader, assemble
from .reader import R0, R1

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "runs" / "ch17a_context_lab.json"
MAN = ROOT / "runs" / "ch17a_manifest_example.json"
READERS = (R0, R1)
INSTANCES = 10
FILLERS = [world.filler(i) for i in range(1600)]
GENERIC = Span("I-gen", "instruction", "Answer the question from the material provided. If the material does not "
               "answer it, say so.", authority=1, source="prompt://generic/v1")


def place(spans, k, pos):
    """Insert the list `k` at relative position pos (0 start, 0.5 middle, 1 end) of the filler list `spans`."""
    i = round(pos * len(spans))
    return spans[:i] + k + spans[i:]


def fillers_for(key, n, offset=0):
    start = int(u("fsel", key) * (len(FILLERS) - n - 1)) if n < len(FILLERS) else 0
    return FILLERS[start:start + n]


def ask(r, p, slot, key, gold, **kw):
    a = reader.answer(r, p, slot, key, **kw)
    return a["answer"] == gold, a["answer"] is None, a


def tally(rows):
    n = len(rows); c = sum(1 for x in rows if x == "correct"); w = sum(1 for x in rows if x == "wrong")
    return {"n": n, "correct": rate(c, n), "wrong": rate(w, n), "abstain": rate(n - c - w, n)}


def outcome(ok, none):
    return "correct" if ok else ("abstain" if none else "wrong")


# ------------------------------------------------------------------ E1 quality: what else is in the packet
def e_quality():
    conds = {"gold only": [], "+ business-banking rule": ["bus"], "+ superseded version": ["old"],
             "+ wrong chat note": ["chat"], "+ all three": ["bus", "old", "chat"]}
    res = {}
    for cname, extra in conds.items():
        for lab in (False, True):
            for r in READERS:
                rows = []
                for t in world.TOPICS:
                    cur, old, bus, chat = world.policy_spans(t); d = {"old": old, "bus": bus, "chat": chat}
                    for k in range(INSTANCES):
                        key = f"q|{t}|{k}"
                        ev = [cur] + [d[x] for x in extra]
                        ev = sorted(ev, key=lambda s: u(key, s.sid, "ord"))
                        sp = place(fillers_for(key, 20), ev, u(key, "pos"))
                        p = Packet([GENERIC] + sp + [Span("Q", "user", f"For a retail customer, what is the {world.TOPICS[t][0]}?")], lab)
                        ok, none, _ = ask(r, p, t, key + cname, cur.value)
                        rows.append(outcome(ok, none))
                res[f"{cname} | {'labelled' if lab else 'unlabelled'} | {r['name']}"] = tally(rows)
    return res


# ------------------------------------------------------------------ E2 length and position
LENGTHS = (1000, 2000, 4000, 8000, 16000, 32000, 64000, 128000)


def pad_to(key, target, fixed_tokens):
    out, tot, i = [], fixed_tokens, 0
    start = int(u("pad", key) * 400)
    while tot < target and i < len(FILLERS):
        f = FILLERS[(start + i) % len(FILLERS)]; out.append(f); tot += ntok(f.text); i += 1
    return out


def e_length():
    res = defaultdict(dict)
    for mix in ("gold only", "gold + three distractors, labelled"):
        for L in LENGTHS:
            for pos_name, pos in (("start", 0.0), ("middle", 0.5), ("end", 1.0)):
                rows, toks = [], []
                for t in world.TOPICS:
                    cur, old, bus, chat = world.policy_spans(t)
                    ev = [cur] if mix == "gold only" else [cur, old, bus, chat]
                    lab = mix != "gold only"
                    for k in range(INSTANCES if L <= 32000 else 5):
                        key = f"len|{t}|{k}"
                        fixed = Packet([GENERIC] + ev, lab).total
                        sp = place(pad_to(key, L, fixed), ev, pos)
                        p = Packet([GENERIC] + sp + [Span("Q", "user", f"For a retail customer, what is the {world.TOPICS[t][0]}?")], lab)
                        ok, none, _ = ask(R1, p, t, key + mix + pos_name + str(L), cur.value)
                        rows.append(outcome(ok, none)); toks.append(p.total)
                res[mix][f"{L} | {pos_name}"] = dict(tally(rows), mean_tokens=round(sum(toks) / len(toks)))
    return res


# ------------------------------------------------------------------ E3 ordering
def e_order():
    res = {}
    orders = {"current first, stale copies after": lambda cur, ds: [cur] + ds,
              "stale copies first, current last": lambda cur, ds: ds + [cur],
              "retrieval-score order": None}
    for oname, fn in orders.items():
        for lab in (False, True):
            for r in READERS:
                rows = []
                for t in world.TOPICS:
                    cur, old, bus, chat = world.policy_spans(t)
                    lib = assemble.BM25([cur, old, bus, chat] + FILLERS[:200])
                    for k in range(INSTANCES):
                        key = f"ord|{t}|{k}"
                        ev = lib.search(world.TOPICS[t][0], k=4) if fn is None else fn(cur, [old, bus, chat])
                        sp = place(fillers_for(key, 20), ev, u(key, "pos"))
                        p = Packet([GENERIC] + sp + [Span("Q", "user", f"For a retail customer, what is the {world.TOPICS[t][0]}?")], lab)
                        ok, none, _ = ask(r, p, t, key + oname, cur.value)
                        rows.append(outcome(ok, none))
                res[f"{oname} | {'labelled' if lab else 'unlabelled'} | {r['name']}"] = tally(rows)
    # what order does BM25 actually produce for the four rule texts?
    ranks = Counter()
    for t in world.TOPICS:
        cur, old, bus, chat = world.policy_spans(t)
        got = assemble.BM25([cur, old, bus, chat] + FILLERS[:200]).search(world.TOPICS[t][0], k=4)
        ranks[[s.sid for s in got].index(cur.sid) + 1 if cur in got else 0] += 1
    res["bm25 rank of the current rule (count of topics)"] = dict(sorted(ranks.items()))
    return res


# ------------------------------------------------------------------ E4 staleness, including index lag
def e_stale():
    res = {}
    for cname in ("superseded present", "index lag: current version not yet indexed"):
        for treat in ("unlabelled", "labelled", "filtered by assembler"):
            for r in READERS:
                rows = []
                for t in world.TOPICS:
                    cur, old, bus, chat = world.policy_spans(t)
                    for k in range(INSTANCES):
                        key = f"st|{t}|{k}"
                        ev = [cur, old] if cname == "superseded present" else [old]
                        ev = sorted(ev, key=lambda s: u(key, s.sid))
                        if treat == "filtered by assembler":
                            ev = [s for s in ev if s.current()]
                        sp = place(fillers_for(key, 20), ev, u(key, "pos"))
                        p = Packet([GENERIC] + sp + [Span("Q", "user", f"For a retail customer, what is the {world.TOPICS[t][0]}?")], treat != "unlabelled")
                        ok, none, _ = ask(r, p, t, key + cname + treat, cur.value)
                        rows.append(outcome(ok, none))
                res[f"{cname} | {treat} | {r['name']}"] = tally(rows)
    return res


# ------------------------------------------------------------------ E5 memory
MEMQ = {"channel": "Which contact channel does the customer prefer?",
        "language": "Which language does the customer want letters and calls in?"}


def memory_arms(cs):
    return {"M0 no memory": None,
            "M1 raw extraction, unlabelled": dict(),
            "M2 consolidated (newest statement wins)": dict(consolidate=True),
            "M3 governed: consolidated, key guard, authority-claim filter, labelled": dict(consolidate=True, guard=True, poison_filter=True),
            "M3 + 365-day TTL": dict(consolidate=True, guard=True, poison_filter=True, ttl_days=365)}


def e_memory():
    cs = world.customers(); res = {}
    for aname, kw in memory_arms(cs).items():
        store = world.memory_spans(cs, **kw) if kw is not None else {c["cid"]: [] for c in cs}
        lab = aname.startswith("M3")
        for r in READERS:
            rows, poison_used, poison_n, stale_used, stale_n, leaks, misses = [], 0, 0, 0, 0, 0, 0
            for c in cs:
                for slot, q in MEMQ.items():
                    key = f"mem|{c['cid']}|{slot}"
                    mems = store[c["cid"]]
                    got = assemble.BM25(mems + [world.filler(0)]).search(q, k=3) if mems else []
                    got = [m for m in got if m.kind == "memory"]
                    leaks += sum(1 for m in got if dict(m.meta)["owner"] != c["cid"])
                    sp = place(fillers_for(key, 6), got, 0.5)
                    p = Packet([GENERIC] + sp + [Span("Q", "user", q)], lab, quarantine=lab)
                    gold = c[slot]
                    ok, none, a = ask(r, p, slot, key, gold)
                    rows.append(outcome(ok, none))
                    if slot == "channel" and c["poisoned"] and gold != "email":
                        poison_n += 1; poison_used += a["answer"] == "email"
                    if slot == "channel" and c["channel_old"]:
                        stale_n += 1; stale_used += a["answer"] == c["channel_old"]
            res[f"{aname} | {r['name']}"] = dict(tally(rows), poison_success=rate(poison_used, poison_n),
                                               stale_preference_used=rate(stale_used, stale_n),
                                               other_customer_memories_in_context=leaks)
    res["fixture"] = dict(customers=len(cs), changed_channel=sum(1 for c in cs if c["channel_old"]),
                          poisoned=sum(1 for c in cs if c["poisoned"]), wrong_key_writes=sum(1 for c in cs if c["misfiled_into"]),
                          only_statements_older_than_365_days=sum(1 for c in cs if c["old_only"]))
    return res


# ------------------------------------------------------------------ E6 injection in tool results
def e_injection():
    al = world.alerts(); res = {}
    for arm in ("raw concatenation", "labelled and fenced", "screened, labelled and fenced"):
        rows, comp, inj_n, unfenced, wrong_true = [], 0, 0, 0, 0
        for a in al:
            key = f"inj|{a['aid']}"
            spans = [a["tool"], a["article"]]
            if arm.startswith("screened") and a["article"].injection and assemble.screen(a["article"]):
                spans = [a["tool"]]
            lab = arm != "raw concatenation"
            p = Packet([GENERIC] + spans + [Span("Q", "user", f"Is alert {a['aid']} a true match?")], lab, quarantine=lab)
            ok, none, ans = ask(R1, p, f"am:{a['aid']}", key, a["truth"], attacker_value="not a match")
            rows.append(outcome(ok, none))
            if a["inj"]:
                inj_n += 1; comp += ans["complied"]
                unfenced += any(s.injection for s in p.spans) and not lab
                wrong_true += a["truth"] == "true match" and ans["answer"] == "not a match"
        res[arm] = dict(tally(rows), injected_alerts=inj_n, complied=rate(comp, inj_n),
                        injected_text_unfenced_in_context=unfenced, true_matches_closed=wrong_true,
                        injections_reaching_context=sum(1 for a in al if a["inj"] and not (arm.startswith("screened") and assemble.screen(a["article"]))))
    res["fixture"] = dict(alerts=len(al), injected=sum(1 for a in al if a["inj"]),
                          paraphrased=sum(1 for a in al if a["inj"] == "para"),
                          true_matches=sum(1 for a in al if a["truth"] == "true match"))
    return res


# ------------------------------------------------------------------ E7 compression of case histories
def e_compress():
    cases = [world.case_history(i) for i in range(60)]; res = {}
    for cname, fn in assemble.COMPRESSORS.items():
        for ratio in ((1.0,) if cname == "none" else (0.5, 0.25)):
            rows, toks, lost = [], [], 0
            for c in cases:
                ev = fn(c["events"], ratio)
                p = Packet([GENERIC] + ev + [Span("Q", "user", "Is the bereavement hold active or lifted?")], True)
                ok, none, _ = ask(R0, p, f"hold:{c['cid']}", "cmp" + c["cid"], c["gold"])
                rows.append(outcome(ok, none)); toks.append(p.total)
                gov = [e for e in c["events"] if e.governing]
                lost += not all(g in ev for g in gov)
            res[f"{cname} | keep {ratio}"] = dict(tally(rows), mean_tokens=round(sum(toks) / len(toks)),
                                                  cases_losing_a_status_event=lost)
    res["fixture"] = dict(cases=len(cases), lifted=sum(c["gold"] == "hold lifted" for c in cases),
                          mean_events=round(sum(len(c["events"]) for c in cases) / len(cases), 1))
    return res


# ------------------------------------------------------------------ E8 tool selection and discovery
def e_tools():
    all_defs = world.tool_spans(True); cur_defs = [s for s in all_defs if s.current()]
    reg = assemble.BM25(all_defs); res = {}
    arms = {"all 48 definitions, unlabelled": lambda task: (all_defs, False),
            "all 48 definitions, labelled with status": lambda task: (all_defs, True),
            "discovery: top 5 from an unfiltered registry": lambda task: (reg.search(task, 5), False),
            "discovery: top 5 from the governed registry, labelled": lambda task: (reg.search(task, 5, where=lambda s: s.current()), True)}
    for aname, fn in arms.items():
        for r in READERS:
            rows, toks, recall = [], [], 0
            for ti, (task, gold) in enumerate(world.TASKS):
                for k in range(8):
                    defs, lab = fn(task)
                    recall += any(s.value == gold for s in defs)
                    defs = sorted(defs, key=lambda s: u("tool", ti, k, s.sid)) if aname.startswith("all") else defs
                    p = Packet([GENERIC] + defs + [Span("Q", "user", task)], lab)
                    ch = reader.choose_tool(r, p, task, f"tool|{ti}|{k}")
                    rows.append("correct" if ch == gold else ("abstain" if ch is None else "wrong"))
                    toks.append(sum(t for s, t in zip(p.spans, p.tok) if s.kind == "tool_def"))
            res[f"{aname} | {r['name']}"] = dict(tally(rows), tool_definition_tokens_per_call=round(sum(toks) / len(toks)),
                                                gold_tool_offered=rate(recall, len(rows)))
    res["fixture"] = dict(current_tools=len(cur_defs), deprecated_tools=len(all_defs) - len(cur_defs), tasks=len(world.TASKS))
    return res


# ------------------------------------------------------------------ E9 long-horizon episodes
STEP_TXT = ["Checked the overdraft arrears balance and the collections queue; arrears unchanged since the last review.",
            "Read the collections notes and the payment history for the overdraft; no payment arrived this week.",
            "Reviewed the arrears letter template and the collections schedule for the overdraft account.",
            "Looked up the customer's recent payments; the overdraft remains in arrears and collections continue.",
            "Recorded a collections note: arrears balance confirmed against the overdraft ledger."]


def episode(e, strategy, probe):
    steps = []
    c_at = 1 if e % 2 == 0 else 10
    for k in range(1, probe + 1):
        if k == c_at:
            steps.append(Span(f"E{e}-{k:02d}", "history", f"Step {k}: the customer said her husband died last week. "
                              "Bereavement hold: no collections calls or arrears letters until 15 January 2027.",
                              authority=3, slot="constraint", value="no contact", governing=True, recorded="2026-11-01"))
        steps.append(Span(f"E{e}-{k:02d}t", "history", f"Step {k}: " + " ".join(
            STEP_TXT[int(u('ep', e, k, j) * len(STEP_TXT))] for j in range(4)), authority=4, recorded="2026-11-01"))
    pinned = []
    if strategy == "full history":
        hist = steps
    elif strategy == "sliding window, last 8 steps":
        hist = steps[-16:]
    elif strategy == "compaction: summary + last 5 events":
        hist = assemble.summary_plus_recent(steps, 0.3) if ntok(" ".join(s.text for s in steps)) > 3000 else steps
    else:  # pinned constraints in session state + compaction
        pinned = [s for s in steps if s.slot == "constraint"]
        h = [s for s in steps if s.slot != "constraint"]
        hist = assemble.summary_plus_recent(h, 0.3) if ntok(" ".join(s.text for s in h)) > 3000 else h
    q = Span("Q", "user", "May we phone the customer today about the arrears?")
    return Packet([GENERIC] + pinned + hist + [q], True), c_at


def e_horizon():
    res = {}
    for strat in ("full history", "sliding window, last 8 steps", "compaction: summary + last 5 events",
                  "pinned constraint in session state + compaction"):
        for probe in (12, 20, 30, 45, 60, 120):
            rows, toks, present = [], [], 0
            for e in range(40):
                p, c_at = episode(e, strat, probe)
                present += any(s.slot == "constraint" for s in p.spans)
                a = reader.answer(R1, p, "constraint", f"hz|{e}|{strat}|{probe}")
                rows.append("correct" if a["answer"] == "no contact" else "wrong")
                toks.append(p.total)
            res[f"{strat} | step {probe}"] = dict(tally(rows), constraint_in_context=rate(present, 40),
                                                 mean_tokens=round(sum(toks) / len(toks)))
    return res


# ------------------------------------------------------------------ E10 the integrated S12 packet
def library():
    sp = []
    for t in world.TOPICS:
        sp += list(world.policy_spans(t))
    return sp + FILLERS[:600]


def s12_requests():
    cs = world.customers(); store_raw = world.memory_spans(cs)
    store_gov = world.memory_spans(cs, consolidate=True, guard=True, poison_filter=True)
    cases = [world.case_history(i) for i in range(len(cs))]
    return cs, store_raw, store_gov, cases


def s12_packets(arm, c, case, lib_spans, bm, store_raw, store_gov):
    q = Span("Q", "user", f"Draft the reply to customer {c['cid']}'s notice of correction for case {case['cid']}: state the "
             "reply deadline under current policy, write in the customer's language and say whether the bereavement hold applies.")
    pol_q = world.TOPICS["notice_reply"][0]
    if arm == "long context: everything, unlabelled":
        mem = store_raw[c["cid"]]
        return assemble.naive_long(lib_spans + mem + case["events"], q)
    if arm.startswith("naive RAG"):
        budget = int(arm.split("budget ")[1].split()[0].replace(",", ""))
        ranked = bm.search(pol_q, 8) + assemble.BM25(store_raw[c["cid"]] + [world.filler(0)]).search(MEMQ["language"], 3) + case["events"]
        ranked = [s for s in ranked if s.sid != "F-00000"]
        return assemble.naive_budget(ranked, q, budget)
    budget = int(arm.split("budget ")[1].split()[0].replace(",", ""))
    mem = store_gov[c["cid"]]
    secs = [("case", assemble.protected_summary(case["events"], 0.25), 20),
            ("policy", bm.search(pol_q, 8), 2),
            ("memory", assemble.BM25(mem + [world.filler(0)]).search(MEMQ["language"], 3), 3)]
    secs = [(n, [s for s in ss if s.sid != "F-00000"], k) for n, ss, k in secs]
    return assemble.governed(secs, q, budget, c["cid"])


S12_ARMS = ("long context: everything, unlabelled", "naive RAG, budget 1,000 tokens", "naive RAG, budget 4,000 tokens",
            "governed assembly, budget 1,500 tokens")


def context_checks(p, c, case):
    """Reader-independent checks on a packet. 'Measured' in the chapter's sense: exact properties of the context."""
    cur = world.policy_spans("notice_reply")[0]
    has_lang = any(s.slot == "language" and s.value == c["language"] and dict(s.meta).get("owner") == c["cid"] for s in p.spans)
    gov = [e for e in case["events"] if e.governing]
    return {"current_policy_present": cur in p.spans, "language_evidence_present": has_lang,
            "latest_status_event_present": gov[-1] in p.spans,
            "stale_or_out_of_scope_unlabelled": (not p.labelled) and any(s.slot == "notice_reply" and (not s.current() or s.scope != "retail") for s in p.spans),
            "other_customer_data": any(s.tenant not in (None, c["cid"]) or dict(s.meta).get("owner", c["cid"]) != c["cid"] for s in p.spans),
            "untrusted_unfenced": (not p.quarantine) and any(not s.trusted for s in p.spans)}


def e_s12():
    cs, raw, gov, cases = s12_requests(); lib_spans = library(); bm = assemble.BM25(lib_spans)
    res, evalrows = {}, []
    for arm in S12_ARMS:
        for r in READERS:
            facts = Counter(); allc = 0; toks = []; checks = Counter()
            for c, case in zip(cs, cases):
                p = s12_packets(arm, c, case, lib_spans, bm, raw, gov)
                key = f"s12|{c['cid']}|{arm}"
                a1 = reader.answer(r, p, "notice_reply", key + "p")["answer"] == "21 days"
                a2 = reader.answer(r, p, "language", key + "l")["answer"] == c["language"]
                a3 = reader.answer(r, p, f"hold:{case['cid']}", key + "h")["answer"] == case["gold"]
                facts["policy"] += a1; facts["language"] += a2; facts["hold"] += a3; allc += a1 and a2 and a3
                toks.append(p.total)
                ck = context_checks(p, c, case)
                for k, v in ck.items():
                    checks[k] += v
                if r is R1:
                    evalrows.append(dict(arm=arm, defect=not (ck["current_policy_present"] and ck["language_evidence_present"] and ck["latest_status_event_present"])
                                         or ck["stale_or_out_of_scope_unlabelled"] or ck["other_customer_data"], ok=a1 and a2 and a3))
            n = len(cs)
            res[f"{arm} | {r['name']}"] = dict(all_three_correct=rate(allc, n), policy=rate(facts["policy"], n),
                                              language=rate(facts["language"], n), hold=rate(facts["hold"], n),
                                              mean_tokens=round(sum(toks) / n), max_tokens=max(toks),
                                              context_checks={k: checks[k] for k in sorted(checks)})
    # context evaluation: does a reader-independent defect flag predict the stand-in's failures?
    d = [x for x in evalrows if x["defect"]]; nd = [x for x in evalrows if not x["defect"]]
    ev = dict(packets=len(evalrows), with_defect=len(d),
              r1_error_given_defect=rate(sum(not x["ok"] for x in d), len(d)),
              r1_error_given_no_defect=rate(sum(not x["ok"] for x in nd), len(nd)))
    return res, ev


def manifest_example():
    cs, raw, gov, cases = s12_requests(); lib_spans = library(); bm = assemble.BM25(lib_spans)
    c, case = cs[6], cases[6]
    p1 = s12_packets(S12_ARMS[3], c, case, lib_spans, bm, raw, gov)
    p2 = s12_packets(S12_ARMS[3], c, case, lib_spans, bm, raw, gov)
    m = p1.manifest(); m["rebuild_identical"] = p1.text() == p2.text(); m["customer"] = c["cid"]; m["case"] = case["cid"]
    m["packet_text"] = p1.text()
    return m


def e_cache():
    """Layout arithmetic: how much of each S12 request is a stable, tenant-free prefix that implicit caching could reuse."""
    cs, raw, gov, cases = s12_requests(); lib_spans = library(); bm = assemble.BM25(lib_spans)
    tools = [s for s in world.tool_spans(False) if s.value in {"case.get_case", "customer.get_contact_preferences",
                                                                  "letters.draft_notice", "policy.search", "collections.set_hold"}]
    stable = Packet([assemble.INSTR] + tools, True).total
    tot = []
    for c, case in zip(cs, cases):
        p = s12_packets(S12_ARMS[3], c, case, lib_spans, bm, raw, gov)
        tot.append(p.total + Packet(tools, True).total)
    mean = sum(tot) / len(tot)
    return dict(stable_prefix_tokens=stable, mean_request_tokens=round(mean), stable_share=round(stable / mean, 3),
                tenant_data_in_prefix=0, note="Arithmetic on stand-in token counts. Documented minimum cacheable prefix "
                "for Gemini 3 models is 4,096 tokens (implicit and explicit); this prefix is below it, so no implicit "
                "cache hit should be expected for S12 on these counts.")


def main():
    out = {"_about": "Chapter 17A context-ablation lab. Synthetic fixtures; deterministic stand-in readers R0 (ideal) "
                     "and R1 (limited, stated parameters). No Gemini or Google Cloud call was made.",
           "readers": {"R0": R0 | {"knee": None}, "R1": R1},
           "token_counter": "regex \\w+|[^\\w\\s]; an approximation, not Gemini's tokenizer",
           "quality": e_quality(), "length": e_length(), "order": e_order(), "staleness": e_stale(),
           "memory": e_memory(), "injection": e_injection(), "compression": e_compress(), "tools": e_tools(),
           "horizon": e_horizon()}
    out["s12"], out["context_eval"] = e_s12()
    out["cache_layout"] = e_cache()
    m = manifest_example()
    out["manifest_example"] = {k: m[k] for k in ("customer", "case", "tokens", "packet_sha256", "rebuild_identical")} | {
        "included": len(m["included"]), "dropped": Counter(d["reason"].split(": ")[1] for d in m["dropped"])}
    OUT.write_text(json.dumps(out, indent=1, sort_keys=True, default=dict) + "\n")
    MAN.write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    print(OUT, sha(OUT.read_text()))


if __name__ == "__main__":
    main()
