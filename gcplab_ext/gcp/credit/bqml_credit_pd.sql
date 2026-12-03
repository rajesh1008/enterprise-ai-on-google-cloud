-- Chapter 5A: the same credit model in BigQuery ML.
-- STATUS: statically reviewed against the BigQuery ML CREATE MODEL, ML.EVALUATE and
-- ML.EXPLAIN_PREDICT reference pages (read 1 December 2026). NOT executed by the book's
-- build: it needs a project, a dataset in europe-west2 and the synthetic table loaded
-- from runs/ch05a_work (see README). Replace @project and @dataset before running.

-- 1. Point-in-time training view: only applications whose 12-month label has matured
--    by the training cut-off, and only features as they were at application time.
CREATE OR REPLACE VIEW `@project.@dataset.v_pd_training` AS
SELECT
  application_id,
  month_label,
  LN(GREATEST(annual_income, 1000))                 AS log_income,
  LEAST(GREATEST(debt_to_income, 0), 1)             AS debt_to_income,
  LEAST(months_at_address, 240) / 12                AS months_at_address_capped,
  LEAST(open_credit_lines, 15)                      AS open_credit_lines,
  LEAST(GREATEST(revolving_utilisation, 0), 1)      AS revolving_utilisation,
  LEAST(missed_payments_12m, 6)                     AS missed_payments_12m,
  bureau_score / bureau_scale * 999 / 100           AS bureau_score_norm,
  LN(loan_amount)                                   AS log_loan_amount,
  term_months / 12                                  AS term_years,
  IF(product = 'card', 1.0, 0.0)                    AS is_card,
  IF(product = 'overdraft', 1.0, 0.0)               AS is_overdraft,
  default_12m,
  CASE WHEN month_label <= '2024-06' THEN 'TRAIN'
       WHEN month_label <= '2024-12' THEN 'EVAL'
       ELSE 'TEST' END                              AS split_col
FROM `@project.@dataset.applications`
WHERE month_label <= '2025-06';   -- labels for later applications have not matured

-- 2. Logistic regression, registered to Model Registry with an alias.
CREATE OR REPLACE MODEL `@project.@dataset.pd_personal_lr`
OPTIONS (
  MODEL_TYPE = 'LOGISTIC_REG',
  INPUT_LABEL_COLS = ['default_12m'],
  DATA_SPLIT_METHOD = 'CUSTOM',
  DATA_SPLIT_COL = 'is_eval',
  L2_REG = 1.0,
  ENABLE_GLOBAL_EXPLAIN = TRUE,
  MODEL_REGISTRY = 'VERTEX_AI',
  VERTEX_AI_MODEL_ID = 'halcyon-pd-personal',
  VERTEX_AI_MODEL_VERSION_ALIASES = ['candidate']
) AS
SELECT * EXCEPT (application_id, month_label, split_col),
       split_col = 'EVAL' AS is_eval
FROM `@project.@dataset.v_pd_training`
WHERE split_col IN ('TRAIN', 'EVAL');

-- 3. Boosted-tree challenger (XGBoost) with the same split.
CREATE OR REPLACE MODEL `@project.@dataset.pd_personal_bt`
OPTIONS (
  MODEL_TYPE = 'BOOSTED_TREE_CLASSIFIER',
  INPUT_LABEL_COLS = ['default_12m'],
  DATA_SPLIT_METHOD = 'CUSTOM',
  DATA_SPLIT_COL = 'is_eval',
  MAX_TREE_DEPTH = 4,
  LEARN_RATE = 0.05,
  ENABLE_GLOBAL_EXPLAIN = TRUE,
  MODEL_REGISTRY = 'VERTEX_AI',
  VERTEX_AI_MODEL_ID = 'halcyon-pd-personal-bt'
) AS
SELECT * EXCEPT (application_id, month_label, split_col),
       split_col = 'EVAL' AS is_eval
FROM `@project.@dataset.v_pd_training`
WHERE split_col IN ('TRAIN', 'EVAL');

-- 4. Out-of-time evaluation: the number that goes into the validation report.
SELECT 'lr' AS model, * FROM ML.EVALUATE(MODEL `@project.@dataset.pd_personal_lr`,
  (SELECT * EXCEPT (application_id, month_label, split_col) FROM `@project.@dataset.v_pd_training` WHERE split_col = 'TEST'))
UNION ALL
SELECT 'bt', * FROM ML.EVALUATE(MODEL `@project.@dataset.pd_personal_bt`,
  (SELECT * EXCEPT (application_id, month_label, split_col) FROM `@project.@dataset.v_pd_training` WHERE split_col = 'TEST'));

-- 5. Per-application attributions for reviewer evidence (top three features).
SELECT application_id, predicted_default_12m, probability, top_feature_attributions
FROM ML.EXPLAIN_PREDICT(MODEL `@project.@dataset.pd_personal_lr`,
  (SELECT * FROM `@project.@dataset.v_pd_training` WHERE split_col = 'TEST' LIMIT 100),
  STRUCT(3 AS top_k_features));
