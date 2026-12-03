"""OpenLineage run events for each pipeline run, validated against the OpenLineage 2-0-2 JSON Schema.

On Google Cloud, Dataflow and BigQuery jobs report lineage to the Data Lineage API automatically, and a
custom process can send OpenLineage events with processOpenLineageRunEvent. Two documented limits shape
the design: lineage is retained for 30 days, and custom OpenLineage events do not produce column-level
lineage in Knowledge Catalog. So Halcyon keeps its own copy of every event, with the column lineage, in
its evidence store; these files are that copy.
"""
from __future__ import annotations
import json, pathlib, uuid
from . import contract as ct

HERE = pathlib.Path(__file__).resolve().parent / "lineage_schemas"
PRODUCER = "https://example.invalid/halcyon/gcplab_ext/dataeng"
OL = "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent"
SCHEMA_FACET = "https://openlineage.io/spec/facets/1-2-0/SchemaDatasetFacet.json#/$defs/SchemaDatasetFacet"
COL_FACET = "https://openlineage.io/spec/facets/1-2-0/ColumnLineageDatasetFacet.json#/$defs/ColumnLineageDatasetFacet"
SRC = {"namespace": "hcb://mainframe", "name": "CUSTREC"}
COLUMN_SOURCES = {"account_ref": ["ACCT_NO"], "customer_id": ["CUST_ID"], "surname": ["SURNAME"],
                  "status_code": ["STATUS"], "status": ["STATUS"], "in_arrears": ["ARR_IND"], "balance_pence": ["BAL"],
                  "last_updated": ["LAST_UPD"], "vulnerable": ["VULN"]}


def run_events(scenario: str, contract: dict, counts: dict, event_time: str) -> list[dict]:
    run_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"halcyon/dataeng/{scenario}"))
    job = {"namespace": "halcyon.dataeng", "name": "hcb_custrec_to_analytical_store"}
    fields = [{"name": p["name"], "type": p["physicalType"], "description": p["description"]}
              for p in contract["schema"][0]["properties"]]
    silver = {"namespace": "bigquery", "name": "halcyon-data.silver.hcb_account_state",
              "facets": {"schema": {"_producer": PRODUCER, "_schemaURL": SCHEMA_FACET, "fields": fields},
                         "columnLineage": {"_producer": PRODUCER, "_schemaURL": COL_FACET, "fields": {
                             col: {"inputFields": [{**SRC, "field": f} for f in srcs]} for col, srcs in COLUMN_SOURCES.items()}}}}
    outputs = [silver, {"namespace": "bigquery", "name": "halcyon-data.gold.hcb_product_daily"},
               {"namespace": "bigquery", "name": "halcyon-data.ops.hcb_dead_letters"}]
    base = {"producer": PRODUCER, "schemaURL": OL, "run": {"runId": run_id}, "job": job, "inputs": [SRC]}
    start = {**base, "eventType": "START", "eventTime": event_time}
    end_type = "COMPLETE" if counts.get("recon") != "BREAK_UNEXPLAINED" else "FAIL"
    end = {**base, "eventType": end_type, "eventTime": event_time, "outputs": outputs,
           "run": {"runId": run_id, "facets": {"halcyon_contract": {"_producer": PRODUCER,
                   "_schemaURL": "https://example.invalid/halcyon/facets/ContractRunFacet.json",
                   "contractId": contract["id"], "contractVersion": contract["version"], **counts}}}}
    return [start, end]


def validate(events: list[dict]) -> list[str]:
    import jsonschema
    from referencing import Registry, Resource
    docs = {p.name: json.loads(p.read_text()) for p in HERE.glob("*.json")}
    reg = Registry()
    for d in docs.values():
        reg = reg.with_resource(d["$id"], Resource.from_contents(d))
    main = docs["OpenLineage-2-0-2.json"]
    run_ev = {"$schema": main["$schema"], "$ref": "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent"}
    errs = []
    for e in events:
        errs += [f"run event: {x.message}" for x in jsonschema.Draft202012Validator(run_ev, registry=reg).iter_errors(e)]
        for o in e.get("outputs", []):
            for fname, fs in (("schema", "SchemaDatasetFacet.json"), ("columnLineage", "ColumnLineageDatasetFacet.json")):
                if fname in o.get("facets", {}):
                    sch = {"$schema": main["$schema"], "$ref": docs[fs]["$id"] + f"#/$defs/{fs[:-5]}"}
                    errs += [f"{fname}: {x.message}" for x in
                             jsonschema.Draft202012Validator(sch, registry=reg).iter_errors(o["facets"][fname])]
    return errs
