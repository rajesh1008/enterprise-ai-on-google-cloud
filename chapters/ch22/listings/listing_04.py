def rogan_gladen(observed, sens, spec):
    d = sens + spec - 1
    return max(0.0, min(1.0, (observed + spec - 1) / d)) if d > 0 else float("nan")

checks = {"judge_validated": kappa_note >= 0.6 and sens_unsupported >= 0.7,
          "corrected_fail_rate_le_22pct": corr <= 0.22,
          "unsupported_not_worse_by_3pts": corr_u <= baseline_corr_u + 0.03}
