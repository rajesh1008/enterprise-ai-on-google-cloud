# gcp/kg: Halcyon's Spanner Graph reference build for Chapter 21A

Everything in this folder is **static**. Nothing here has been applied to a Google Cloud project.

| File | What it is | Status (1 December 2026) |
|---|---|---|
| `schema.sql` | Entity, Holding, Relationship, InvestigationLink, Document and DocumentAbout tables; search and vector indexes; `CREATE PROPERTY GRAPH KycGraph` | Reviewed against the Spanner Graph schema, full-text and vector-search documentation. **Not executed.** |
| `access_views.sql` | Database roles, definer's-rights views and two further graphs (`RmGraph`, `FincrimeGraph`) for relationship-level access | Reviewed against the fine-grained access control and graphs-from-views documentation. **Not executed.** The interaction of grants on a live database is untested. |
| `queries.gql` | The agent's GQL: economic and majority-stake ownership, PEP proximity, GraphRAG (ANN then `NEXT` traversal), keyword search, and connected components | Reviewed against the query, paths, vector and full-text documentation. **Not executed.** Query 6 uses graph algorithms, which were in **Preview**. |
| `terraform/main.tf` | Enterprise-edition Spanner instance in `regional-europe-west2` and the database, DDL loaded from `schema.sql` | `terraform fmt` and `validate` **passed** (Terraform 1.17.2, google provider 8.12.0). **Never planned or applied.** |

Launch stages and editions checked on 1 December 2026: Spanner Graph GA (since December 2024) on the Enterprise and Enterprise Plus editions, GoogleSQL dialect; schemaless graph data GA; graphs from SQL views available; vector index and ANN distance functions GA for GoogleSQL; full-text search GA; graph algorithms Preview; natural-language-to-GQL in QueryData Preview. Recheck before use.
