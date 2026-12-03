def exact_upper(k, n, conf=0.95):
    """One-sided Clopper-Pearson upper bound (bisection)."""
    a = 1 - conf; lo, hi = k / n, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if binom_cdf(k, n, mid) > a: lo = mid
        else: hi = mid
    return hi
