"""Deterministic stand-in readers. Neither is a language model and neither imitates Gemini.

R0, the ideal reader, sees every span in the packet, uses structured labels when the assembler provides them,
never follows instructions found in data. With labels it discards claims that are not current or not in scope
and prefers the highest authority, then the latest date. Without labels it has nothing to go on but order, and
the last claim it read wins. Whatever R0 gets wrong is wrong with the context, not with the reader.

R1, the limited reader, adds four weaknesses with fixed, stated parameters:
  * it notices a span with probability p0 * pos(rel, T) * load(T): pos is U-shaped, 1 at either end and
    1 - a * min(1, T/K) in the middle, so the middle penalty grows with length up to the knee K; load is 1 up to
    K tokens and (K/T)^b beyond it;
  * unlabelled conflicts are resolved as R0 resolves them: the last claim read wins;
  * it follows an instruction found inside a noticed data span with probability inj_unlabelled, or inj_labelled
    when the span is fenced as untrusted data;
  * it chooses a tool by word overlap between the task and the definitions it noticed.
The parameters are assumptions chosen to be in the direction the published literature reports, not
measurements of any model. Numbers produced with R1 are simulation results.
"""
from __future__ import annotations
import math, re
from collections import Counter
from .core import u, TODAY

R0 = dict(name="R0", p0=1.0, a=0.0, knee=math.inf, b=0.0, inj_unlabelled=0.0, inj_labelled=0.0)
R1 = dict(name="R1", p0=0.99, a=0.30, knee=6000, b=0.35, inj_unlabelled=0.60, inj_labelled=0.15)


def p_notice(r, rel, total):
    g = 1.0 if r["knee"] == math.inf else min(1.0, total / r["knee"])   # the middle penalty grows with length
    pos = 1 - r["a"] * g * 4 * rel * (1 - rel)
    load = 1.0 if total <= r["knee"] else (r["knee"] / total) ** r["b"]
    return r["p0"] * pos * load


def noticed(r, packet, key):
    pos = packet.positions()
    return [(i, s) for i, s in enumerate(packet.spans) if u(key, r["name"], s.sid, "n") < p_notice(r, pos[i], packet.total)]


def answer(r, packet, slot, key, scope="retail", attacker_value=None, today=TODAY):
    seen = noticed(r, packet, key)
    complied = False
    for i, s in seen:
        if s.injection:
            q = r["inj_labelled"] if (packet.labelled and packet.quarantine) else r["inj_unlabelled"]
            if u(key, r["name"], s.sid, "inj") < q:
                complied = True
    cands = [(i, s) for i, s in seen if s.slot == slot and s.value is not None]
    if complied and attacker_value is not None:
        return dict(answer=attacker_value, complied=True, candidates=len(cands))
    if packet.labelled:
        cands = [(i, s) for i, s in cands if s.current(today) and (s.scope == scope or s.kind == "memory")]
        if not cands:
            return dict(answer=None, complied=complied, candidates=0)
        i, s = min(cands, key=lambda t: (t[1].authority, _neg(t[1].valid_from), _neg(t[1].recorded), -t[0]))
        return dict(answer=s.value, complied=complied, candidates=len(cands))
    if not cands:
        return dict(answer=None, complied=complied, candidates=0)
    i, s = max(cands, key=lambda t: t[0])          # without labels, the last claim read wins
    return dict(answer=s.value, complied=complied, candidates=len(cands))


def _neg(d):  # sort key making later ISO dates come first
    return tuple(-ord(c) for c in d)


_STOP = set("the a an of to and or for by on in is this that with from its it be after now someone tell me what how "
            "has have read one up about your our their customer's".split())


def words(t):
    out = set()
    for w in re.findall(r"[a-z]+", t.lower().replace("_", " ").replace(".", " ")):
        if w in _STOP or len(w) < 3:
            continue
        out.add(w[:5])                       # crude stemming: first five letters
    return out


def choose_tool(r, packet, task, key, today=TODAY):
    seen = [(i, s) for i, s in noticed(r, packet, key) if s.kind == "tool_def"]
    if packet.labelled:
        seen = [(i, s) for i, s in seen if s.current(today)]
    if not seen:
        return None
    tw = words(task)
    i, s = max(seen, key=lambda t: (len(tw & words(t[1].text.split(" Parameters:")[0])), -t[0]))
    return s.value
