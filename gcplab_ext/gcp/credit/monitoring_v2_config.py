"""Chapter 5A: Model Monitoring v2 configuration for the PD model.

STATUS: statically reviewed against the Model Monitoring v2 'Run monitoring jobs' page
(read 1 December 2026). Model Monitoring v2 is in Preview (Pre-GA terms); v1 is GA and
attached to endpoints. NOT executed: needs a registered model version and BigQuery
tables. Thresholds mirror the offline lab's PSI/JSD findings, expressed as
Jensen-Shannon divergence because that is the numeric metric v2 supports.
"""
from vertexai.resources.preview import ml_monitoring  # noqa: F401  (google-cloud-aiplatform)

FEATURE_THRESHOLDS = {"log_income": 0.002, "bureau_score_norm": 0.002, "debt_to_income": 0.002}

FEATURE_DRIFT_SPEC = dict(
    categorical_metric_type="l_infinity",
    numeric_metric_type="jensen_shannon_divergence",
    default_categorical_alert_threshold=0.01,
    default_numeric_alert_threshold=0.002,
    feature_alert_thresholds=FEATURE_THRESHOLDS,
)
PREDICTION_OUTPUT_DRIFT_SPEC = dict(
    numeric_metric_type="jensen_shannon_divergence",
    default_numeric_alert_threshold=0.001,
)
# Wire-up (sketch): ml_monitoring.ModelMonitor.create(model_name=..., model_version_id=...,
#   training_dataset=MonitoringInput(table_uri="bq://PROJECT.DATASET.v_pd_training"),
#   tabular_objective_spec=TabularObjective(feature_drift_spec=DataDriftSpec(**FEATURE_DRIFT_SPEC),
#                                           prediction_output_drift_spec=DataDriftSpec(**PREDICTION_OUTPUT_DRIFT_SPEC)))
# then model_monitor.create_schedule(cron="0 6 * * 1", target_dataset=MonitoringInput(table_uri=...)).
