-- Chapter 21A: relationship-level access control. STATIC: never applied.
-- Spanner fine-grained access control grants privileges on tables, columns, views and change streams to database
-- roles (documentation read 1 December 2026). Row-level filtering of graph elements uses definer's-rights views,
-- as Spanner's "graphs from SQL views" documentation describes. How these grants interact on a live database has
-- not been tested by us; check in a sandbox before relying on it.

CREATE ROLE kyc_analyst;
CREATE ROLE relationship_manager;
CREATE ROLE fincrime_investigator;

-- Relationship managers: no full date of birth, registry and customer relationships only.
CREATE VIEW EntityForRm SQL SECURITY DEFINER AS
  SELECT e.entity_id, e.kind, e.name, e.company_number, e.jurisdiction, e.registered_office,
         e.dob_month_year, e.pep, e.unresolved
  FROM Entity e;

CREATE VIEW HoldingVisible SQL SECURITY DEFINER AS
  SELECT h.entity_id, h.company_id, h.edge_id, h.measure, h.pct, h.valid_from, h.valid_to,
         h.recorded_on, h.closed_recorded_on, h.sensitivity, h.evidence
  FROM Holding h
  WHERE h.sensitivity IN ('registry', 'customer');

CREATE VIEW DocumentVisible SQL SECURITY DEFINER AS
  SELECT d.doc_id, d.doc_type, d.sensitivity, d.sha256, d.body, d.effective, d.filed_on
  FROM Document d
  WHERE d.sensitivity IN ('registry', 'customer');

GRANT SELECT ON VIEW EntityForRm TO ROLE relationship_manager;
GRANT SELECT ON VIEW HoldingVisible TO ROLE relationship_manager, kyc_analyst;
GRANT SELECT ON VIEW DocumentVisible TO ROLE relationship_manager, kyc_analyst;
GRANT SELECT ON TABLE Entity TO ROLE kyc_analyst, fincrime_investigator;
GRANT SELECT ON TABLE Holding, Relationship, Document, DocumentAbout TO ROLE fincrime_investigator;
GRANT SELECT ON TABLE InvestigationLink TO ROLE fincrime_investigator;

CREATE PROPERTY GRAPH RmGraph
  NODE TABLES (
    EntityForRm AS Entity KEY (entity_id)
  )
  EDGE TABLES (
    HoldingVisible AS Holds KEY (entity_id, company_id, edge_id)
      SOURCE KEY (entity_id) REFERENCES Entity (entity_id)
      DESTINATION KEY (company_id) REFERENCES Entity (entity_id)
  );

CREATE PROPERTY GRAPH FincrimeGraph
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
    InvestigationLink AS SuspectedControl
      SOURCE KEY (entity_id) REFERENCES Entity (entity_id)
      DESTINATION KEY (company_id) REFERENCES Entity (entity_id),
    DocumentAbout AS About
      SOURCE KEY (doc_id) REFERENCES Document (doc_id)
      DESTINATION KEY (entity_id) REFERENCES Entity (entity_id)
  );
