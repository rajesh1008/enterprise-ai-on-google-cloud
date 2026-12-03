EXIT_RULE = {
    "min_weeks_on_version": 2, "min_weeks_total": 4,
    "severe_upper_95": 0.01, "agreement_noninferiority": 0.02, "capture_rate": 0.99,
}
checks = {"weeks_total": week >= 4, "weeks_on_version": weeks_on >= 2,
          "severe_bound": ub <= 0.01, "noninferior": agent_acc >= human_acc - 0.02,
          "capture": capture >= 0.99}
