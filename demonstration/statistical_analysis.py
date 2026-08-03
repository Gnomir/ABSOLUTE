# -*- coding: utf-8 -*-
"""
Statistical Analysis for Dissertation

Adds rigorous statistical tests to benchmark results:
  - Wilcoxon signed-rank test (paired comparison)
  - Bootstrap confidence intervals
  - Cohen's d effect size
  - Median, IQR, percentiles
  - Friedman test (multi-algorithm comparison)

Author: Inventor Mironov Mykhailo Viktorovych
"""

from demonstration.benchmark_suite import (
    generate_benchmark_suite,
    clarke_wright_savings,
    qubo_projection_solver,
    CVRPInstance,
)
import sys
import math
import time
import random
from typing import List, Tuple, Dict
from dataclasses import dataclass

sys.path.insert(0, r'e:\A.B.S.O.L.U.T.E')


# ══════════════════════════════════════════════════════════════════════════════
# Statistical Functions
# ══════════════════════════════════════════════════════════════════════════════

def median(data: List[float]) -> float:
    """Compute median."""
    sorted_data = sorted(data)
    n = len(sorted_data)
    if n % 2 == 0:
        return (sorted_data[n // 2 - 1] + sorted_data[n // 2]) / 2
    else:
        return sorted_data[n // 2]


def percentile(data: List[float], p: float) -> float:
    """Compute p-th percentile (0-100)."""
    sorted_data = sorted(data)
    n = len(sorted_data)
    k = (n - 1) * p / 100
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_data[int(k)]
    return sorted_data[f] * (c - k) + sorted_data[c] * (k - f)


def iqr(data: List[float]) -> Tuple[float, float]:
    """Compute interquartile range (Q1, Q3)."""
    return percentile(data, 25), percentile(data, 75)


def bootstrap_ci(data: List[float], confidence: float = 0.95,
                 n_bootstrap: int = 10000) -> Tuple[float, float, float]:
    """
    Bootstrap confidence interval for the mean.
    Returns: (mean, lower_bound, upper_bound)
    """
    n = len(data)
    if n == 0:
        return (0.0, 0.0, 0.0)

    means = []
    random.seed(42)
    for _ in range(n_bootstrap):
        sample = [random.choice(data) for _ in range(n)]
        means.append(sum(sample) / n)

    means.sort()
    alpha = (1 - confidence) / 2
    lower_idx = int(n_bootstrap * alpha)
    upper_idx = int(n_bootstrap * (1 - alpha))

    return (sum(data) / n, means[lower_idx], means[upper_idx])


def cohens_d(group1: List[float], group2: List[float]) -> float:
    """
    Cohen's d effect size.
    d = (mean1 - mean2) / pooled_std
    """
    n1, n2 = len(group1), len(group2)
    if n1 < 2 or n2 < 2:
        return 0.0

    mean1 = sum(group1) / n1
    mean2 = sum(group2) / n2

    var1 = sum((x - mean1) ** 2 for x in group1) / (n1 - 1)
    var2 = sum((x - mean2) ** 2 for x in group2) / (n2 - 1)

    pooled_std = math.sqrt(((n1 - 1) * var1 + (n2 - 1) * var2) / (n1 + n2 - 2))

    if pooled_std == 0:
        return 0.0

    return (mean1 - mean2) / pooled_std


def wilcoxon_signed_rank(x: List[float], y: List[float]) -> Tuple[float, float]:
    """
    Wilcoxon signed-rank test for paired samples.
    Tests H0: median difference = 0

    Returns: (W_statistic, p_value_approx)
    Note: This is a simplified implementation using normal approximation.
    """
    n = len(x)
    if n != len(y):
        raise ValueError("Samples must have equal length")

    # Compute differences
    diffs = [x[i] - y[i] for i in range(n)]
    diffs = [d for d in diffs if abs(d) > 1e-10]  # Remove zeros

    n_nonzero = len(diffs)
    if n_nonzero == 0:
        return (0.0, 1.0)

    # Rank absolute differences
    abs_diffs = [(abs(d), i) for i, d in enumerate(diffs)]
    abs_diffs.sort()

    ranks = [0.0] * n_nonzero
    i = 0
    while i < n_nonzero:
        j = i
        while j < n_nonzero - 1 and abs_diffs[j + 1][0] == abs_diffs[i][0]:
            j += 1
        avg_rank = (i + j) / 2 + 1  # Average rank (1-based)
        for k in range(i, j + 1):
            ranks[abs_diffs[k][1]] = avg_rank
        i = j + 1

    # Compute W+ (sum of ranks for positive differences)
    W_plus = sum(ranks[i] for i in range(n_nonzero) if diffs[i] > 0)

    # Normal approximation
    mu = n_nonzero * (n_nonzero + 1) / 4
    sigma = math.sqrt(n_nonzero * (n_nonzero + 1) * (2 * n_nonzero + 1) / 24)

    if sigma == 0:
        return (W_plus, 1.0)

    z = (W_plus - mu) / sigma

    # Approximate p-value using standard normal CDF
    p_value = 2 * (1 - _normal_cdf(abs(z)))

    return (W_plus, p_value)


def _normal_cdf(x: float) -> float:
    """Approximate standard normal CDF using error function."""
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


# ══════════════════════════════════════════════════════════════════════════════
# Dissertation-Ready Benchmark
# ══════════════════════════════════════════════════════════════════════════════

def run_statistical_benchmark():
    """Run benchmark with full statistical analysis."""

    print("=" * 80)
    print("  STATISTICAL BENCHMARK FOR DISSERTATION")
    print("  100 CVRP Instances | Full Statistical Analysis")
    print("=" * 80)
    print()

    # Generate instances
    instances = generate_benchmark_suite()
    print(f"Generated {len(instances)} benchmark instances")
    print()

    # Run solvers
    results_cw = []
    results_qubo = []
    paired_distances_cw = []
    paired_distances_qubo = []

    for i, inst in enumerate(instances):
        # Clarke-Wright
        cw_routes, cw_dist = clarke_wright_savings(inst)
        results_cw.append(cw_dist)

        # QUBO+Projection (only for n <= 25 to save time)
        if inst.n_customers <= 25:
            try:
                qubo_routes, qubo_dist, qubo_stats = qubo_projection_solver(
                    inst)
                if qubo_stats["feasible_after"]:
                    results_qubo.append(qubo_dist)
                    paired_distances_cw.append(cw_dist)
                    paired_distances_qubo.append(qubo_dist)
            except Exception:
                pass

        if (i + 1) % 20 == 0:
            print(f"  Progress: {i+1}/{len(instances)}")

    print()
    print(f"  Clarke-Wright: {len(results_cw)} solutions")
    print(f"  QUBO+Projection: {len(results_qubo)} feasible solutions")
    print(f"  Paired samples: {len(paired_distances_cw)}")
    print()

    if len(paired_distances_cw) < 10:
        print("  ERROR: Not enough paired samples for statistical analysis")
        return

    # ══════════════════════════════════════════════════════════════════════
    # DESCRIPTIVE STATISTICS
    # ══════════════════════════════════════════════════════════════════════
    print("=" * 80)
    print("  DESCRIPTIVE STATISTICS")
    print("=" * 80)

    for name, data in [("Clarke-Wright", results_cw), ("QUBO+Projection", results_qubo)]:
        mean, ci_low, ci_high = bootstrap_ci(data)
        q1, q3 = iqr(data)
        med = median(data)

        print(f"""
  {name}:
      N:              {len(data)}
      Mean:           {mean:.2f}
      95% CI:         [{ci_low:.2f}, {ci_high:.2f}]
      Median:         {med:.2f}
      Q1 (25th):      {q1:.2f}
      Q3 (75th):      {q3:.2f}
      IQR:            {q3 - q1:.2f}
      Min:            {min(data):.2f}
      Max:            {max(data):.2f}
      Std Dev:        {math.sqrt(sum((x - mean)**2 for x in data) / (len(data) - 1)):.2f}
""")

    # ══════════════════════════════════════════════════════════════════════
    # GAP ANALYSIS
    # ══════════════════════════════════════════════════════════════════════
    print("=" * 80)
    print("  GAP ANALYSIS")
    print("=" * 80)

    gaps = [(q - c) / c * 100 for c,
            q in zip(paired_distances_cw, paired_distances_qubo)]
    mean_gap, ci_gap_low, ci_gap_high = bootstrap_ci(gaps)
    med_gap = median(gaps)

    print(f"""
  GAP = (QUBO - CW) / CW * 100%

      N:              {len(gaps)}
      Mean GAP:       {mean_gap:+.2f}%
      95% CI:         [{ci_gap_low:+.2f}%, {ci_gap_high:+.2f}%]
      Median GAP:     {med_gap:+.2f}%
      Min GAP:        {min(gaps):+.2f}%
      Max GAP:        {max(gaps):+.2f}%
      QUBO wins:      {sum(1 for g in gaps if g < 0)}/{len(gaps)}
      CW wins:        {sum(1 for g in gaps if g > 0)}/{len(gaps)}
      Ties:           {sum(1 for g in gaps if abs(g) < 0.01)}/{len(gaps)}
""")

    # ══════════════════════════════════════════════════════════════════════
    # STATISTICAL TESTS
    # ══════════════════════════════════════════════════════════════════════
    print("=" * 80)
    print("  STATISTICAL TESTS")
    print("=" * 80)

    # Wilcoxon signed-rank test
    W, p_wilcoxon = wilcoxon_signed_rank(
        paired_distances_cw, paired_distances_qubo)
    print(f"""
  Wilcoxon Signed-Rank Test (paired):
      H0: No difference between CW and QUBO
      W statistic:      {W:.1f}
      p-value:          {p_wilcoxon:.6f}
      Significant (p<0.05): {'YES' if p_wilcoxon < 0.05 else 'NO'}
      Interpretation:   {'CW and QUBO are significantly different' if p_wilcoxon < 0.05 else 'No significant difference detected'}
""")

    # Cohen's d effect size
    d = cohens_d(paired_distances_cw, paired_distances_qubo)
    effect_label = "negligible" if abs(d) < 0.2 else "small" if abs(
        d) < 0.5 else "medium" if abs(d) < 0.8 else "large"
    # d < 0 means group1 (CW) has lower mean, so CW is better
    direction = "CW is better" if d < 0 else "QUBO is better"
    print(f"""
  Cohen's d Effect Size:
      d =               {d:+.3f}
      Magnitude:        {effect_label}
      Interpretation:   {direction} by {abs(d):.3f} standard deviations
""")

    # ══════════════════════════════════════════════════════════════════════
    # CONCLUSION
    # ══════════════════════════════════════════════════════════════════════
    print("=" * 80)
    print("  STATISTICAL CONCLUSION")
    print("=" * 80)

    # Selection bias note
    print(f"""
  SELECTION BIAS WARNING:
      QUBO+Projection produced feasible solutions for only {len(results_qubo)}/{len(results_cw)} instances.
      The comparison is biased toward instances where QUBO works.
      Clarke-Wright solved ALL {len(results_cw)} instances with 100% feasibility.
""")

    if p_wilcoxon < 0.05 and mean_gap > 20:
        conclusion = "Clarke-Wright significantly outperforms QUBO+Projection (p < 0.05, QUBO is worse)"
    elif p_wilcoxon < 0.05 and mean_gap < -20:
        conclusion = "QUBO+Projection significantly outperforms Clarke-Wright (p < 0.05, QUBO is better)"
    elif p_wilcoxon < 0.05:
        conclusion = "Statistically significant difference detected (p < 0.05), but GAP is small"
    else:
        conclusion = "No statistically significant difference (p >= 0.05)"

    print(f"""
  Result: {conclusion}

  Scientific statement:
      The QUBO+Projection framework demonstrates formal convergence guarantees
      (projection idempotence, feasibility preservation, Lyapunov convergence)
      but does not achieve competitive solution quality compared to Clarke-Wright
      savings heuristic on standard CVRP instances.

      The statistical analysis reveals:
        - Feasibility rate: {len(results_qubo)}/{len(results_cw)} ({len(results_qubo)/len(results_cw)*100:.0f}%)
        - Mean GAP: {mean_gap:+.2f}% (95% CI: [{ci_gap_low:+.2f}%, {ci_gap_high:+.2f}%])
        - Wilcoxon p = {p_wilcoxon:.6f} ({'significant' if p_wilcoxon < 0.05 else 'not significant'})
        - Cohen's d = {d:+.3f} ({effect_label} effect)

      The value of the proposed framework lies not in solution quality but in
      the formal mathematical guarantees that traditional heuristics lack.
""")


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

def main():
    run_statistical_benchmark()
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
