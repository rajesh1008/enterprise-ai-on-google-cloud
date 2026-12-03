-- Chapter 21A: Halcyon KYC ownership graph on Spanner Graph (GoogleSQL dialect).
-- STATIC: reviewed against Spanner Graph documentation read on 1 December 2026. Never applied to a database.
-- Spanner Graph needs an Enterprise or Enterprise Plus edition instance. Synthetic names only, no customer data.

CREATE TABLE Entity (
  entity_id          STRING(64) NOT NULL,   -- stable, content-derived id from the graph build
  kind               STRING(16) NOT NULL,   -- person | company | trust
  name               STRING(512) NOT NULL,
  company_number     STRING(16),
  jurisdiction       STRING(2),
  registered_office  STRING(512),
  dob_month_year     STRING(7),              -- MM/YYYY: what the public register shows
  dob                DATE,                   -- full date: column-level grant to KYC and financial crime only
  pep                BOOL,
  unresolved         BOOL NOT NULL DEFAULT (FALSE),
  ontology_version   STRING(16) NOT NULL,
) PRIMARY KEY (entity_id);

-- Ownership and voting edges, interleaved in the holder so traversal from a holder stays local.
CREATE TABLE Holding (
  entity_id           STRING(64) NOT NULL,   -- the holder (source)
  company_id          STRING(64) NOT NULL,   -- the company held (destination)
  edge_id             STRING(16) NOT NULL,
  measure             STRING(8) NOT NULL,    -- shares | votes
  pct                 FLOAT64 NOT NULL,
  valid_from          DATE NOT NULL,         -- valid time
  valid_to            DATE,
  recorded_on         DATE NOT NULL,         -- transaction time: when Halcyon was told
  closed_recorded_on  DATE,
  sensitivity         STRING(16) NOT NULL,   -- registry | customer
  method              STRING(32) NOT NULL,
  evidence            ARRAY<STRING(16)> NOT NULL,
  CONSTRAINT FK_HoldingCompany FOREIGN KEY (company_id) REFERENCES Entity (entity_id),
  CONSTRAINT CK_Pct CHECK (pct > 0 AND pct <= 100),
) PRIMARY KEY (entity_id, company_id, edge_id),
  INTERLEAVE IN PARENT Entity ON DELETE CASCADE;

-- Nominee, board-appointment, trust-role and family relationships.
CREATE TABLE Relationship (
  entity_id    STRING(64) NOT NULL,
  other_id     STRING(64) NOT NULL,
  rel_id       STRING(16) NOT NULL,
  rel_type     STRING(32) NOT NULL,          -- NOMINEE_FOR | APPOINTS_BOARD | SETTLOR_OF | TRUSTEE_OF | ...
  scope_id     STRING(64),                   -- for NOMINEE_FOR: the company the nomination covers
  relation     STRING(16),                   -- for FAMILY_OF
  valid_from   DATE NOT NULL,
  valid_to     DATE,
  recorded_on  DATE NOT NULL,
  sensitivity  STRING(16) NOT NULL,
  evidence     ARRAY<STRING(16)> NOT NULL,
  CONSTRAINT FK_RelOther FOREIGN KEY (other_id) REFERENCES Entity (entity_id),
) PRIMARY KEY (entity_id, other_id, rel_id),
  INTERLEAVE IN PARENT Entity ON DELETE CASCADE;

-- Investigators' working hypotheses live in their own table so that table-level grants keep them apart.
CREATE TABLE InvestigationLink (
  entity_id    STRING(64) NOT NULL,
  company_id   STRING(64) NOT NULL,
  link_id      STRING(16) NOT NULL,
  case_ref     STRING(32) NOT NULL,
  recorded_on  DATE NOT NULL,
  evidence     ARRAY<STRING(16)> NOT NULL,
  CONSTRAINT FK_InvCompany FOREIGN KEY (company_id) REFERENCES Entity (entity_id),
) PRIMARY KEY (entity_id, company_id, link_id),
  INTERLEAVE IN PARENT Entity ON DELETE CASCADE;

-- Documents: the evidence base, searchable by keyword and by embedding.
CREATE TABLE Document (
  doc_id       STRING(16) NOT NULL,
  doc_type     STRING(32) NOT NULL,
  sensitivity  STRING(16) NOT NULL,
  sha256       STRING(64) NOT NULL,
  body         STRING(MAX) NOT NULL,
  body_tokens  TOKENLIST AS (TOKENIZE_FULLTEXT(body)) STORED HIDDEN,
  embedding    ARRAY<FLOAT32>(vector_length=>768),
  effective    DATE,
  filed_on     DATE,
) PRIMARY KEY (doc_id);

CREATE TABLE DocumentAbout (
  doc_id     STRING(16) NOT NULL,
  entity_id  STRING(64) NOT NULL,
  CONSTRAINT FK_AboutEntity FOREIGN KEY (entity_id) REFERENCES Entity (entity_id),
) PRIMARY KEY (doc_id, entity_id),
  INTERLEAVE IN PARENT Document ON DELETE CASCADE;

CREATE SEARCH INDEX DocumentText ON Document(body_tokens) STORING (doc_type, sensitivity);

CREATE VECTOR INDEX DocumentEmbedding
  ON Document(embedding)
  WHERE embedding IS NOT NULL
  OPTIONS (distance_type = 'COSINE', tree_depth = 2, num_leaves = 1000);

-- The analysts' graph: registry and customer relationships only. The financial crime graph adds
-- InvestigationLink and is defined in access_views.sql over definer's-rights views.
CREATE PROPERTY GRAPH KycGraph
  NODE TABLES (
    Entity,
    Document
  )
  EDGE TABLES (
    Holding AS Holds
      SOURCE KEY (entity_id) REFERENCES Entity (entity_id)
      DESTINATION KEY (company_id) REFERENCES Entity (entity_id),
    Relationship AS Related
      SOURCE KEY (entity_id) REFERENCES Entity (entity_id)
      DESTINATION KEY (other_id) REFERENCES Entity (entity_id),
    DocumentAbout AS About
      SOURCE KEY (doc_id) REFERENCES Document (doc_id)
      DESTINATION KEY (entity_id) REFERENCES Entity (entity_id)
  );
