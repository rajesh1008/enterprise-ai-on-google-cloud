-- STATIC (never run). Point-in-time feature retrieval in BigQuery for training sets: one row per
-- application with feature values as of the application timestamp, never later. Mirrors
-- gcplab_ext/dataeng/features.py offline_pit(); the feature table holds one row per account per statement.
-- The documented cutoff is inclusive (features at or before `time`); the lab's is strict (before), so the
-- entity time table holds the decision timestamp minus one microsecond.
SELECT *
FROM ML.ENTITY_FEATURES_AT_TIME(
  TABLE `PROJECT_ID.features.credit_account_statement_features`,   -- entity_id, feature_timestamp, features
  TABLE `PROJECT_ID.features.application_times`,                   -- entity_id, time (application timestamp)
  num_rows => 1,
  ignore_feature_nulls => TRUE);
