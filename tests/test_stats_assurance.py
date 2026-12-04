"""Phase 5 tests: Invariant I10 (CI empirical coverage), CUSUM, PSI, Neyman, zero-observed bound."""

import numpy as np

from voiceguard.stats import (
    compute_psi,
    cusum_detect,
    neyman_allocation,
    wilson_ci,
    zero_observed_upper_bound,
)


def test_invariant_i10_wilson_ci_empirical_coverage():
    rng = np.random.default_rng(42)
    true_p = 0.12
    n = 200
    trials = 2000
    ks = rng.binomial(n, true_p, size=trials)
    covered = sum(1 for k in ks if (ci := wilson_ci(int(k), n))[1] <= true_p <= ci[2])
    coverage = covered / trials
    assert coverage >= 0.935  # 95% nominal with finite-sample tolerance


def test_zero_observed_and_neyman_and_cusum_and_psi():
    ub = zero_observed_upper_bound(100, alpha=0.05)
    assert 0.025 < ub < 0.035

    alloc = neyman_allocation([1000, 500], [0.1, 0.4], total_budget=300)
    assert alloc[1] > alloc[0]  # higher-variance stratum gets more budget

    triggered, idx, _ = cusum_detect([0.05, 0.06, 0.18, 0.20, 0.22], baseline_p=0.05, delta=0.05, threshold_h=0.20)
    assert triggered and idx is not None

    rng = np.random.default_rng(7)
    base = rng.uniform(0.7, 0.99, size=500)
    shifted = rng.uniform(0.3, 0.7, size=500)
    assert compute_psi(base, base) < 0.01
    assert compute_psi(base, shifted) > 0.25
