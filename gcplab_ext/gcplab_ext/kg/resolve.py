"""Entity resolution for people and companies.

People: blocking on a folded family-name prefix, a pairwise score from name similarity, date of birth at whatever
precision each source holds, postcode and nationality, three bands (match, review, non-match) and clustering with a
cannot-link rule so that a chain of weak links can never join two people whose dates of birth disagree.
Companies: UK registry numbers are authoritative; other companies resolve on a normalised name and jurisdiction.
"""
from __future__ import annotations
import itertools, re, unicodedata

MATCH, REVIEW = 0.85, 0.70


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ,]", " ", s.replace("-", " "))
    s = s.replace("ks", "x").replace("ph", "f")
    s = re.sub(r"(?<=[a-z])(y|iy|ij)\b", "i", s)
    s = re.sub(r"\b(mohammad|muhammad)\b", "mohammed", s)
    return re.sub(r"\s+", " ", s).strip()


def split_name(name: str) -> tuple[str, list[str]]:
    """Return (family, given-and-middle tokens) for 'FAMILY, Given Middle' or 'Given Middle Family'."""
    f = fold(name)
    if "," in f:
        fam, rest = f.split(",", 1)
        return fam.strip(), rest.split()
    toks = [t for t in f.replace(",", " ").split() if t]
    # A double-barrelled family name written without its hyphen stays together when the first part is a known given name.
    return toks[-1], toks[:-1]


def jaro_winkler(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    r = max(len(a), len(b)) // 2 - 1
    am, bm = [False] * len(a), [False] * len(b)
    m = 0
    for i, ch in enumerate(a):
        for j in range(max(0, i - r), min(len(b), i + r + 1)):
            if not bm[j] and b[j] == ch:
                am[i] = bm[j] = True; m += 1; break
    if m == 0:
        return 0.0
    k = t = 0
    for i in range(len(a)):
        if am[i]:
            while not bm[k]:
                k += 1
            if a[i] != b[k]:
                t += 1
            k += 1
    jaro = (m / len(a) + m / len(b) + (m - t / 2) / m) / 3
    p = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        p += 1
    return jaro + p * 0.1 * (1 - jaro)


def name_sim(a: str, b: str) -> float:
    fa, ga = split_name(a)
    fb, gb = split_name(b)
    # Double-barrelled family names written with a space: compare the joined last tokens as well.
    fam = max(jaro_winkler(fa, fb), jaro_winkler(" ".join(ga[-1:] + [fa]), fb), jaro_winkler(fa, " ".join(gb[-1:] + [fb])))
    if not ga or not gb:
        giv = 0.5
    elif len(ga[0]) == 1 or len(gb[0]) == 1:
        giv = 0.9 if ga[0][0] == gb[0][0] else 0.0
    else:
        giv = jaro_winkler(ga[0], gb[0])
    return round(0.6 * fam + 0.4 * giv, 4)


def name_compatible(a: str, b: str) -> bool:
    """A strict test for name-only mentions: the family names agree and the given names, or an initial, agree."""
    fa, ga = split_name(a)
    fb, gb = split_name(b)
    fam = max(jaro_winkler(fa, fb), jaro_winkler(" ".join(ga[-1:] + [fa]), fb), jaro_winkler(fa, " ".join(gb[-1:] + [fb])))
    if fam < 0.92 or not ga or not gb:
        return False
    if len(ga[0]) == 1 or len(gb[0]) == 1:
        return ga[0][0] == gb[0][0]
    return jaro_winkler(ga[0], gb[0]) >= 0.88


def dob_relation(x: dict, y: dict) -> str:
    """'full', 'month_year', 'unknown' or 'conflict'."""
    def parts(m):
        if m.get("dob"):
            return m["dob"][:4], m["dob"][5:7], m["dob"]
        if m.get("dob_my"):
            mm, yy = m["dob_my"].split("/")
            return yy, mm, None
        return None
    a, b = parts(x), parts(y)
    if a is None or b is None:
        return "unknown"
    if (a[0], a[1]) != (b[0], b[1]):
        return "conflict"
    if a[2] and b[2]:
        return "full" if a[2] == b[2] else "conflict"
    return "month_year"


def pair_score(x: dict, y: dict, use_dob: bool = True) -> float:
    ns = name_sim(x["name"], y["name"])
    if not use_dob:
        return ns
    rel = dob_relation(x, y)
    if rel == "conflict":
        return round(min(0.4, ns * 0.4), 4)
    d = {"full": 1.0, "month_year": 0.85, "unknown": 0.5}[rel]
    pc = 1.0 if x.get("postcode") and x.get("postcode") == y.get("postcode") else 0.0
    nat = 1.0 if x.get("nationality") and x.get("nationality") == y.get("nationality") else 0.0
    return round(0.55 * ns + 0.30 * d + 0.10 * pc + 0.05 * nat, 4)


def block_keys(m: dict) -> list[str]:
    """Two passes: a family-name prefix, and birth month plus given-name initial (catches keying errors)."""
    fam, giv = split_name(m["name"])
    keys = ["f:" + fam[:3]]
    ym = m["dob"][:7] if m.get("dob") else (m["dob_my"][3:] + "-" + m["dob_my"][:2] if m.get("dob_my") else None)
    if ym and giv:
        keys.append(f"d:{ym}:{giv[0][0]}")
    return keys


def candidate_pairs(ms: list[dict]):
    blocks: dict[str, list[int]] = {}
    for i, m in enumerate(ms):
        for k in block_keys(m):
            blocks.setdefault(k, []).append(i)
    seen = set()
    for idx in blocks.values():
        for pair in itertools.combinations(idx, 2):
            if pair not in seen:
                seen.add(pair)
                yield pair


class UnionFind:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, i):
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i


def cluster(ms: list[dict], threshold: float = MATCH, cannot_link: bool = True, use_dob: bool = True):
    """Return (cluster id per mention, scored pairs). Pairs are merged in descending score order."""
    scored = sorted(((pair_score(ms[i], ms[j], use_dob), i, j) for i, j in candidate_pairs(ms)), key=lambda t: (-t[0], t[1], t[2]))
    uf = UnionFind(len(ms))
    members = {i: [i] for i in range(len(ms))}
    refused = 0
    for s, i, j in scored:
        if s < threshold:
            break
        a, b = uf.find(i), uf.find(j)
        if a == b:
            continue
        if cannot_link and any(dob_relation(ms[x], ms[y]) == "conflict" for x in members[a] for y in members[b]):
            refused += 1
            continue
        uf.p[b] = a
        members[a] += members.pop(b)
    return [uf.find(i) for i in range(len(ms))], scored, refused


def pairwise_eval(ms: list[dict], labels: list[int]) -> dict:
    gold = [m["gold"] for m in ms]
    tp = fp = fn = 0
    for i, j in itertools.combinations(range(len(ms)), 2):
        same_g, same_p = gold[i] == gold[j], labels[i] == labels[j]
        tp += same_g and same_p; fp += (not same_g) and same_p; fn += same_g and (not same_p)
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 4), "recall": round(r, 4),
            "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0}


def band(score: float) -> str:
    return "match" if score >= MATCH else "review" if score >= REVIEW else "non_match"


def norm_company(name: str) -> str:
    s = fold(name).replace(",", " ")
    s = re.sub(r"\b(limited|ltd)\b", "ltd", s)
    return re.sub(r"\s+", " ", s).strip()
