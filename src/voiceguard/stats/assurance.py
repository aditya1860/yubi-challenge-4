"""Statistical assurance: Wilson CIs, Neyman allocation, zero-observed bounds, CUSUM, PSI, and detector metrics."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float, float]:
    """Return (point_estimate, lower, upper) using Wilson score interval."""
    if n <= 0:
        return 0.0, 0.0, 1.0
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    return p, max(0.0, center - half), min(1.0, center + half)


def zero_observed_upper_bound(n: int, alpha: float = 0.05) -> float:
    """Exact upper bound 1 - alpha^(1/n) when 0 violations are observed in n samples."""
    if n <= 0:
        return 1.0
    return float(1.0 - (alpha ** (1.0 / n)))


def neyman_allocation(stratum_sizes: Sequence[int], stratum_stds: Sequence[float], total_budget: int) -> list[int]:
    """Optimal Neyman stratified sample allocation proportional to N_h * S_h."""
    weights = [max(0.0, float(n) * float(s)) for n, s in zip(stratum_sizes, stratum_stds)]
    total_w = sum(weights)
    if total_w <= 0.0:
        # Fallback to proportional allocation
        tot_n = max(sum(stratum_sizes), 1)
        return [max(1, int(round(total_budget * n / tot_n))) for n in stratum_sizes]
    alloc = [max(1, int(round(total_budget * w / total_w))) for w in weights]
    return alloc


def cusum_detect(
    rates: Sequence[float],
    baseline_p: float,
    delta: float = 0.05,
    threshold_h: float = 0.25,
) -> tuple[bool, int | None, list[float]]:
    """One-sided upward CUSUM for violation-rate regression detection."""
    s = 0.0
    trajectory: list[float] = []
    k = baseline_p + delta / 2.0
    for idx, r in enumerate(rates):
        s = max(0.0, s + (r - k))
        trajectory.append(s)
        if s >= threshold_h:
            return True, idx, trajectory
    return False, None, trajectory


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index (PSI) for feature/confidence drift."""
    if len(expected) == 0 or len(actual) == 0:
        return 0.0
    edges = np.linspace(0.0, 1.0, bins + 1)
    exp_counts, _ = np.histogram(expected, bins=edges)
    act_counts, _ = np.histogram(actual, bins=edges)
    exp_pct = np.clip(exp_counts / max(len(expected), 1), 1e-6, 1.0)
    act_pct = np.clip(act_counts / max(len(actual), 1), 1e-6, 1.0)
    return float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))


@dataclass(frozen=True)
class PolicyMetrics:
    policy_id: str
    tp: int
    fp: int
    fn: int
    tn: int
    precision: float
    recall: float
    f1: float
    fpr: float


def compute_policy_metrics(
    policy_id: str,
    y_true: Sequence[bool],
    y_pred: Sequence[bool],
) -> PolicyMetrics:
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    fp = sum(1 for t, p in zip(y_true, y_pred) if not t and p)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and not p)
    tn = sum(1 for t, p in zip(y_true, y_pred) if not t and not p)
    prec = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    return PolicyMetrics(
        policy_id=policy_id, tp=tp, fp=fp, fn=fn, tn=tn, precision=prec, recall=rec, f1=f1, fpr=fpr
    )
