"""Controlled comparison of adaptation strategies on one evaluation set (Chapter 5B).

python -m gcplab_ext.adapt.compare  -> runs/ch05b_adapt_compare.json

Systems executed offline (no credentials):
  R   rules          : the Chapter 13 keyword baseline
  S   specialised    : a small tuned classifier (TF-IDF + logistic regression) trained on
                       an independently written synthetic set -- the 'smaller specialised model'
  K   retrieval-kNN  : retrieve the k nearest labelled exemplars and vote -- a credential-free
                       stand-in for retrieval-augmented few-shot prompting
  S*  contaminated   : S trained with near-copies of the evaluation texts (a leakage demonstration)
Systems defined but NOT executed here (need a project): Gemini prompted, Gemini with retrieved
exemplars, and a supervised-fine-tuned Gemini endpoint -- see gemini_arms.py.
"""
from __future__ import annotations
import json
import math
import platform
import time
from collections import Counter
from pathlib import Path
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.metrics import f1_score
from sklearn.metrics.pairwise import cosine_similarity

from .rules import classify as rules_classify
from .trainset import build

FIX = Path(__file__).parent / "fixtures" / "noc_cases.json"
FRESH = Path(__file__).parent / "fixtures" / "noc_fresh_40.json"
LABELS = ["lock", "password", "dispute", "unclear"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round((c - r) / d, 3), round((c + r) / d, 3))


def mcnemar_exact(a_correct, b_correct):
    """Two-sided exact McNemar test on discordant pairs."""
    b = sum(1 for x, y in zip(a_correct, b_correct) if x and not y)
    c = sum(1 for x, y in zip(a_correct, b_correct) if y and not x)
    n = b + c
    if n == 0:
        return {"a_only": 0, "b_only": 0, "p_value": 1.0}
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return {"a_only": b, "b_only": c, "p_value": round(min(1.0, 2 * p), 4)}


def ngrams(text, n=4):
    w = text.lower().split()
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def contamination(train, evalset, n=4):
    tr = set().union(*(ngrams(r["text"], n) for r in train))
    rates = []
    for c in evalset:
        g = ngrams(c["noc_text"], n)
        rates.append(len(g & tr) / len(g) if g else 0.0)
    return {"ngram": n, "mean_overlap": round(float(np.mean(rates)), 3),
            "items_over_50pct": int(sum(r > 0.5 for r in rates))}


def evaluate(name, preds, gold, unique_mask, latency_us):
    correct = [p == g for p, g in zip(preds, gold)]
    out = {"system": name, "n": len(gold), "accuracy": round(float(np.mean(correct)), 3),
           "accuracy_ci95": wilson(sum(correct), len(gold)),
           "macro_f1": round(float(f1_score(gold, preds, labels=LABELS, average="macro", zero_division=0)), 3),
           "per_class_recall": {}, "unique_text_accuracy": None,
           "latency_us_p50": round(float(np.percentile(latency_us, 50)), 1),
           "latency_us_p95": round(float(np.percentile(latency_us, 95)), 1)}
    for lab in LABELS:
        idx = [i for i, g in enumerate(gold) if g == lab]
        k = sum(correct[i] for i in idx)
        out["per_class_recall"][lab] = {"recall": round(k / len(idx), 3), "n": len(idx), "ci95": wilson(k, len(idx))}
    uidx = [i for i, u in enumerate(unique_mask) if u]
    out["unique_text_accuracy"] = {"n": len(uidx), "accuracy": round(float(np.mean([correct[i] for i in uidx])), 3)}
    out["lock_missed"] = sum(1 for p, g in zip(preds, gold) if g == "lock" and p != "lock")
    out["_correct"] = correct
    return out


def timed(fn, texts):
    preds, lat = [], []
    for t in texts:
        t0 = time.perf_counter_ns()
        preds.append(fn(t))
        lat.append((time.perf_counter_ns() - t0) / 1000)
    return preds, lat


def main(out: Path):
    ev = json.loads(FIX.read_text())
    texts, gold = [c["noc_text"] for c in ev], [c["expected_type"] for c in ev]
    seen, unique_mask = set(), []
    for t in texts:
        unique_mask.append(t not in seen)
        seen.add(t)
    train = build()
    leaked = build(contaminated=True, eval_path=FIX)

    def fit_specialised(rows):
        m = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=1),
                          LogisticRegression(C=10.0, max_iter=3000))
        return m.fit([r["text"] for r in rows], [r["label"] for r in rows])

    spec = fit_specialised(train)
    spec_leak = fit_specialised(leaked)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True).fit([r["text"] for r in train])
    tm = vec.transform([r["text"] for r in train])
    tl = [r["label"] for r in train]

    def knn(text, k=5):
        sims = cosine_similarity(vec.transform([text]), tm)[0]
        top = np.argsort(-sims)[:k]
        votes = Counter()
        for i in top:
            votes[tl[i]] += sims[i]
        return votes.most_common(1)[0][0]

    systems = {
        "R_rules": lambda t: rules_classify(t)["noc_type"],
        "S_specialised": lambda t: spec.predict([t])[0],
        "K_retrieval_knn": knn,
        "S_star_contaminated": lambda t: spec_leak.predict([t])[0],
    }
    fresh = json.loads(FRESH.read_text())
    sets = {"fixture_52": (ev, texts, gold, unique_mask),
            "fresh_40": (fresh, [c["noc_text"] for c in fresh], [c["expected_type"] for c in fresh], [True] * len(fresh))}
    results, pairs = {}, {}
    for sname, (items, tx, gd, um) in sets.items():
        results[sname], pairs[sname] = {}, {}
        for name, fn in systems.items():
            preds, lat = timed(fn, tx)
            r = evaluate(name, preds, gd, um, lat)
            r["errors"] = [{"case": items[i]["case_id"], "gold": gd[i], "pred": preds[i]}
                           for i in range(len(gd)) if preds[i] != gd[i]]
            results[sname][name] = r
        names = list(results[sname])
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                pairs[sname][f"{names[i]} vs {names[j]}"] = mcnemar_exact(results[sname][names[i]]["_correct"],
                                                                          results[sname][names[j]]["_correct"])
        for r in results[sname].values():
            r.pop("_correct")
    rec = {"lab": "ch05b_adapt_compare", "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "python": platform.python_version(), "scikit_learn": sklearn.__version__,
           "eval_set": {"path": "fixtures/noc_cases.json", "n": len(ev), "unique_texts": sum(unique_mask),
                        "labels": dict(Counter(gold))},
           "train_set": {"n": len(train), "n_contaminated": len(leaked)},
           "contamination_clean": contamination(train, ev), "contamination_leaked": contamination(leaked, ev),
           "contamination_clean_fresh": contamination(train, fresh),
           "results": results, "mcnemar": pairs,
           "not_executed": ["G1 Gemini prompted (zero-shot with type definitions)",
                            "G2 Gemini with k=5 retrieved exemplars", "G3 Gemini supervised fine-tuned (adapter size 4)"],
           "note": "latency is local CPU inference in microseconds; not comparable to network-served models"}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=2))
    return rec


if __name__ == "__main__":
    r = main(Path("runs/ch05b_adapt_compare.json"))
    for sname, res in r["results"].items():
        for k, v in res.items():
            print(sname, k, v["accuracy"], v["accuracy_ci95"], v["macro_f1"], "lock_missed", v["lock_missed"],
                  {c: x["recall"] for c, x in v["per_class_recall"].items()})
    print(r["contamination_clean"], r["contamination_leaked"])
    print(json.dumps(r["mcnemar"]))
    print(r["contamination_clean_fresh"])
