"""Reconciliation: the analytical store against HCB's end-of-day control totals.

A data-quality rule says a value looks right; a reconciliation says the data adds up to what the system
of record says it holds. Breaks are reported by product with the open items that could explain them
(dead-lettered events, quarantined rows, gaps in the commit sequence). A break with no open item is
'unexplained' and is the serious case: something was lost or changed silently.
"""
from __future__ import annotations
from .events import product_of


def reconcile(run: dict, controls: dict) -> dict:
    target = run["gold"]
    dlq_keys = {d["key"] for d in run["dlq"] if not d["key"].startswith("HALTEST")}
    open_items = {"dead_letters": len([d for d in run["dlq"] if not d["key"].startswith("HALTEST")]),
                  "quarantined": run["quarantined"], "sequence_gaps": len(run["sequence_gaps"])}
    rows = {}
    for p, src in controls["by_product"].items():
        tgt = target.get(p, {"accounts": 0, "balance_pence": 0})
        dc, db = tgt["accounts"] - src["accounts"], tgt["balance_pence"] - src["balance_pence"]
        dlq_here = sorted(k for k in dlq_keys if product_of(k) == p)
        if dc == 0 and db == 0:
            status = "MATCH"
        elif dlq_here or open_items["quarantined"] or open_items["sequence_gaps"]:
            status = "BREAK_EXPLAINED"
        else:
            status = "BREAK_UNEXPLAINED"
        rows[p] = {"source_accounts": src["accounts"], "target_accounts": tgt["accounts"], "diff_accounts": dc,
                   "source_balance_pence": src["balance_pence"], "target_balance_pence": tgt["balance_pence"],
                   "diff_balance_pence": db, "dead_letter_accounts": len(dlq_here), "status": status}
    overall = ("MATCH" if all(r["status"] == "MATCH" for r in rows.values()) else
               "BREAK_UNEXPLAINED" if any(r["status"] == "BREAK_UNEXPLAINED" for r in rows.values()) else "BREAK_EXPLAINED")
    return {"overall": overall, "by_product": rows, "open_items": open_items}


def against_truth(run: dict, truth: dict, events: list[dict] | None = None) -> dict:
    """Lab-only scoring against the synthetic truth, which a real pipeline never has.

    'misread' rows hold a status the source did not mean when it sent that event (wrong meaning);
    'stale' rows are correct for an earlier event but behind the end-of-day truth (held back)."""
    silver = {r["account_ref"]: r for r in run["silver"]}
    t = {k: v for k, v in truth.items() if not k.startswith("HALTEST")}
    missing = sorted(t.keys() - silver.keys())
    extra = sorted(silver.keys() - t.keys())
    status_wrong = sorted(k for k in t.keys() & silver.keys() if silver[k]["status"] != t[k]["status"])
    bal_wrong = sorted(k for k in t.keys() & silver.keys() if silver[k]["balance_pence"] != t[k]["balance_pence"])
    deceased_missed = sorted(k for k in status_wrong if t[k]["status"] == "deceased")
    dormant_as_active = sorted(k for k in status_wrong if t[k]["status"] == "dormant" and silver[k]["status"] == "active")
    misread = None
    if events is not None:
        meant = {e["event_id"]: e.get("_true_status") for e in events}
        misread = sum(1 for r in run["silver"] if meant.get(r["event_id"]) not in (None, r["status"]))
    return {"rows_misread": misread, "accounts_missing": len(missing), "accounts_extra": len(extra), "status_wrong": len(status_wrong),
            "balance_wrong": len(bal_wrong), "deceased_shown_as_not_deceased": len(deceased_missed),
            "dormant_shown_as_active": len(dormant_as_active)}
