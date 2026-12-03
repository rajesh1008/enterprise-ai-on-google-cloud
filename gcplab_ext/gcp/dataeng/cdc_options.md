# CDC from HCB: options considered (static note, 1 December 2026)

Datastream's documented sources are MySQL, Oracle, PostgreSQL, SQL Server, MongoDB, Spanner and
Salesforce (with further SaaS sources in Preview); its destinations are BigQuery, Cloud Storage and
Iceberg tables. **There is no mainframe (Db2 for z/OS, VSAM or IMS) source**, so HCB's changes cannot
come through Datastream directly.

Options for Halcyon, none executed:

1. **Vendor mainframe CDC** (log-based capture on z/OS) publishing to Pub/Sub or Managed Service for
   Apache Kafka in `europe-west2`. Gives commit sequence numbers and before/after images.
2. **The Chapter 28 integration layer** emitting change events from its CUSTINQ adapter. Simpler, but
   polling-based: it misses intermediate states and adds load to a system rated at four requests a second.
3. **Nightly unload** of the account file plus the control-totals file, loaded in batch. The fallback
   and, today, the reconciliation reference.

Whichever is chosen, the contract in `gcplab_ext/dataeng/contracts/` and the reconciliation to HCB's
control totals apply unchanged.
