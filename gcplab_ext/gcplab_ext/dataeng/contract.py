"""Data contracts: load and validate them, apply them to records, and classify changes between versions.

The contracts in `contracts/` are written to the Open Data Contract Standard (ODCS) v3.2.0 and validated
against its published JSON Schema (vendored here, Apache 2.0). A contract is versioned with semantic
versioning: a breaking change needs a new major version, an additive change a new minor version. The
classifier below is what a pull request check would run before a producer may ship a change.
"""
from __future__ import annotations
import base64, datetime as dt, json, pathlib
import yaml
from . import copybook as cb

HERE = pathlib.Path(__file__).resolve().parent / "contracts"
SCHEMA = HERE / "odcs-json-schema-v3.2.0.json"


def load(version: str) -> dict:
    return yaml.safe_load((HERE / f"hcb_account_state.v{version}.yaml").read_text())


def schema_errors(contract: dict) -> list[str]:
    import jsonschema
    s = json.loads(SCHEMA.read_text())
    v = jsonschema.validators.validator_for(s)(s)
    return [e.message for e in v.iter_errors(contract)]


def props(contract: dict) -> dict:
    return {p["name"]: p for p in contract["schema"][0]["properties"]}


def custom(contract: dict, name: str):
    return next(c["value"] for c in contract.get("customProperties", []) if c["property"] == name)


def status_map(contract: dict) -> dict:
    return {e["value"]: e["description"] for e in props(contract)["status_code"]["enum"]}


def tags(contract: dict) -> dict:
    """Column -> policy tag, as the contract declares it (applied as BigQuery policy tags in the static artefacts)."""
    return {n: next(c["value"] for c in p["customProperties"] if c["property"] == "policyTag") for n, p in props(contract).items()}


def apply(event: dict, contract: dict, business_date: dt.date) -> tuple[str, dict]:
    """Decode one CDC event under a contract. Returns ("ok", row) or ("dlq", reason-record).

    Structural failures (length, zoned decimal, Julian date) and contract failures (a status code the
    contract does not define, a header the contract does not accept) both go to the dead-letter table;
    neither is silently defaulted."""
    base = {"event_id": event["event_id"], "key": event["key"], "commit_seq": event["commit_seq"], "op": event["op"]}
    if event["copybook"] != custom(contract, "sourceHeader"):
        return "dlq", {**base, "reason": f"header {event['copybook']} not accepted by contract {contract['version']}"}
    if event["op"] == "d":
        return "ok", {**base, "deleted": True}
    try:
        f = cb.split(base64.b64decode(event["record"]))
        bal = cb.unoverpunch(f["BAL"])
        upd = cb.from_julian(f["LAST_UPD"])
    except cb.DecodeError as e:
        return "dlq", {**base, "reason": f"structural: {e}"}
    smap = status_map(contract)
    code = f["STATUS"]
    if code not in smap:
        return "dlq", {**base, "reason": f"contract: status_code {code!r} not in contract {contract['version']}"}
    if upd > business_date:
        return "dlq", {**base, "reason": f"contract: last_updated {upd} after business date"}
    if f["ACCT_NO"].strip() != event["key"]:
        return "dlq", {**base, "reason": "contract: ACCT_NO does not match event key"}
    row = {**base, "deleted": False, "account_ref": f["ACCT_NO"].strip(), "customer_id": f["CUST_ID"].strip(),
           "surname": f["SURNAME"].strip(), "status_code": code, "status": smap[code], "in_arrears": f["ARR_IND"] == "Y",
           "balance_pence": bal, "last_updated": upd.isoformat(), "vulnerable": f["VULN"] == "V"}
    return "ok", row


def classify_change(old: dict, new: dict) -> dict:
    """Classify the difference between two contract versions and check the version bump is sufficient."""
    po, pn = props(old), props(new)
    changes = []
    for n in po.keys() - pn.keys():
        changes.append(("breaking", f"property removed: {n}"))
    for n in pn.keys() - po.keys():
        changes.append(("breaking" if pn[n].get("required") else "additive",
                        f"property added: {n} ({'required' if pn[n].get('required') else 'optional'})"))
    for n in po.keys() & pn.keys():
        a, b = po[n], pn[n]
        if a.get("logicalType") != b.get("logicalType") or a.get("physicalType") != b.get("physicalType"):
            changes.append(("breaking", f"type changed: {n}"))
        if not a.get("required") and b.get("required"):
            changes.append(("breaking", f"now required: {n}"))
        if a.get("classification") != b.get("classification"):
            changes.append(("governance", f"classification changed: {n}"))
        ea = {e["value"]: e.get("description") for e in a.get("enum", [])}
        eb = {e["value"]: e.get("description") for e in b.get("enum", [])}
        for v in ea.keys() - eb.keys():
            changes.append(("breaking", f"enum value removed: {n}={v}"))
        for v in eb.keys() - ea.keys():
            changes.append(("additive-notify", f"enum value added: {n}={v}"))
        for v in ea.keys() & eb.keys():
            if ea[v] != eb[v]:
                changes.append(("breaking", f"semantic redefinition: {n}={v} was {ea[v]!r}, now {eb[v]!r}"))
    if custom(old, "sourceHeader") != custom(new, "sourceHeader"):
        changes.append(("notice", f"source header {custom(old, 'sourceHeader')} -> {custom(new, 'sourceHeader')}"))
    kinds = {k for k, _ in changes}
    need = "major" if "breaking" in kinds else "minor" if kinds & {"additive", "additive-notify", "governance"} else "patch"
    vo = [int(x) for x in old["version"].split(".")]
    vn = [int(x) for x in new["version"].split(".")]
    got = "major" if vn[0] > vo[0] else "minor" if vn[1] > vo[1] else "patch" if vn[2] > vo[2] else "none"
    rank = {"none": 0, "patch": 1, "minor": 2, "major": 3}
    header_ok = ("breaking" not in kinds) or custom(old, "sourceHeader") != custom(new, "sourceHeader")
    return {"from": old["version"], "to": new["version"], "changes": [{"kind": k, "change": c} for k, c in sorted(changes)],
            "required_bump": need, "actual_bump": got, "bump_sufficient": rank[got] >= rank[need],
            "header_changed_for_breaking": header_ok, "allowed": rank[got] >= rank[need] and header_ok}
