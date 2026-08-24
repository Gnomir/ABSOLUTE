# -*- coding: utf-8 -*-
"""
Multi-Target M-Estimation Probe -- Real QUBO Instances

Not production code. Exploratory probe for the "incredible" direction chosen
in docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md (item #3 of the
partner's theoretical-paradigms register). See the plan at
C:/Users/Lenovo/.claude/plans/jazzy-watching-corbato.md, Phase 2.

Confirmed scoping fact (found while re-reading the codebase before writing
this script): the M>1 gap is a PURE THEORY gap. The live production pipeline
(core/qubo_amplitude_bridge.py::qubo_to_amplitude) never needs M at all -- it
maps a single candidate's energy to N_eff and uses the standard single-target
angle theta = arcsin(sqrt(1/2^N_eff)). M never appears. So this experiment is
not "unblocking a broken feature" -- it is a standalone question: can M(threshold)
-- the count of near-optimal states below an energy threshold -- be ESTIMATED
classically (polynomial time, no O(sqrt(2^N)) Quantum Amplitude Estimation /
Quantum Counting) well enough to plug into the exact single-target Grover
formula theta_M = arcsin(sqrt(M/2^n))?

Method tested: model E(x) = x^T Q x for x ~ Uniform({0,1}^n) as approximately
Gaussian (justified by a CLT-type argument: E(x) is a sum of many pairwise
Bernoulli-correlated terms). Mean mu has a simple closed form (derived below,
O(n^2), NOT sampled). Std sigma is estimated via a SMALL Monte Carlo sample
budget (poly-time, NOT enumeration) -- honestly labeled as an estimate, not a
closed form, since a fully closed-form Bernoulli-chaos variance formula was
not hand-derived for this pass (deliberate -- avoiding an unverified hand
derivation, consistent with this session's WORK_DISCIPLINE.md principle 1).

Ground truth: for small n (<=20), brute-force enumerate the FULL 2^n energy
distribution and compute the TRUE M(threshold) exactly, for direct comparison.
"""

import sys
import os
import itertools
import time
from typing import Tuple

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from experiments.alo_calibration.qoblib_2026_benchmark import (
    generate_portfolio_qubo,
    generate_mis_instance,
)

try:
    from scipy.stats import norm as _norm
    _PHI = _norm.cdf
except ImportError:
    import math as _math
    def _PHI(z):
        return 0.5 * (1.0 + _math.erf(z / _math.sqrt(2.0)))


def closed_form_mean(Q: np.ndarray) -> float:
    """
    E[E(x)] for x_i ~ iid Bernoulli(1/2), E(x) = x^T Q x.
    E[x_i^2] = E[x_i] = 1/2 (Bernoulli idempotency).
    mu = (1/4)*(S + Tr(Q)), where S = sum of ALL entries of Q.
    Derivation:
      E[E(x)] = sum_i Q_ii*E[x_i] + sum_{i!=j} Q_ij*E[x_i]*E[x_j]   (independence)
              = (1/2)*Tr(Q) + (1/4)*(S - Tr(Q))
              = (1/4)*S + (1/4)*Tr(Q)
    """
    S = float(Q.sum())
    trQ = float(np.trace(Q))
    return 0.25 * (S + trQ)


def monte_carlo_std(Q: np.ndarray, n: int, n_samples: int, seed: int) -> float:
    """Polynomial-time (NOT enumeration) estimate of std(E(x)) via random sampling."""
    rng = np.random.RandomState(seed)
    X = rng.randint(0, 2, size=(n_samples, n)).astype(float)
    energies = np.einsum('si,ij,sj->s', X, Q, X)
    return float(energies.std())


def brute_force_distribution(Q: np.ndarray, n: int) -> np.ndarray:
    """Exact enumeration of E(x) for ALL 2^n binary vectors. Only for small n."""
    all_x = np.array(list(itertools.product([0, 1], repeat=n)), dtype=float)
    energies = np.einsum('si,ij,sj->s', all_x, Q, all_x)
    return energies


def true_M(energies: np.ndarray, threshold: float) -> int:
    """Exact count of states with E(x) <= threshold (brute force, ground truth)."""
    return int(np.sum(energies <= threshold))


def gaussian_M_estimate(n: int, mu: float, sigma: float, threshold: float) -> float:
    """Gaussian-model estimate: M_hat = 2^n * Phi((threshold - mu) / sigma)."""
    if sigma <= 0:
        return 0.0
    z = (threshold - mu) / sigma
    return (2.0 ** n) * _PHI(z)


def theta_from_M(M: float, n: int) -> float:
    """theta = arcsin(sqrt(M/2^n)), clamped to a valid domain."""
    ratio = max(0.0, min(1.0, M / (2.0 ** n)))
    return float(np.arcsin(np.sqrt(ratio)))


def run_instance(label: str, Q: np.ndarray, n: int, mc_samples: int, seed: int):
    print(f"\n--- {label} (n={n}) ---")

    t0 = time.perf_counter()
    energies = brute_force_distribution(Q, n)
    t_enum = time.perf_counter() - t0
    true_mu, true_sigma = float(energies.mean()), float(energies.std())

    mu_hat = closed_form_mean(Q)
    t0 = time.perf_counter()
    sigma_hat = monte_carlo_std(Q, n, mc_samples, seed)
    t_mc = time.perf_counter() - t0

    print(f"  enumeration: {2**n} states in {t_enum*1000:.2f}ms | MC std estimate ({mc_samples} samples): {t_mc*1000:.2f}ms")
    print(f"  true mean={true_mu:.4f}  closed-form mean_hat={mu_hat:.4f}  "
          f"(rel err {abs(mu_hat-true_mu)/max(abs(true_mu),1e-9)*100:.3f}%)")
    print(f"  true std ={true_sigma:.4f}  MC std_hat        ={sigma_hat:.4f}  "
          f"(rel err {abs(sigma_hat-true_sigma)/max(true_sigma,1e-9)*100:.3f}%)")

    # Percentile thresholds relative to the TRUE distribution's own quantiles,
    # so we test "would the Gaussian model correctly predict how many states
    # beat a given real cutoff" at several realistic cutoff severities.
    results = []
    for k in (0.0, 1.0, 2.0, 3.0):
        threshold = true_mu - k * true_sigma
        m_true = true_M(energies, threshold)
        m_hat = gaussian_M_estimate(n, mu_hat, sigma_hat, threshold)
        theta_true = theta_from_M(max(m_true, 1e-9), n)
        theta_hat = theta_from_M(max(m_hat, 1e-9), n)
        rel_err_M = abs(m_hat - m_true) / max(m_true, 1.0)
        rel_err_theta = abs(theta_hat - theta_true) / max(theta_true, 1e-12)
        results.append({
            "k_sigma": k, "threshold": threshold,
            "M_true": m_true, "M_hat": m_hat, "rel_err_M": rel_err_M,
            "theta_true": theta_true, "theta_hat": theta_hat, "rel_err_theta": rel_err_theta,
        })
        print(f"    threshold=mu-{k}sigma: M_true={m_true:>8d}  M_hat={m_hat:>12.2f}  "
              f"rel_err_M={rel_err_M*100:>7.2f}%  rel_err_theta={rel_err_theta*100:>7.3f}%")

    return results


def main():
    print("=" * 100)
    print("MULTI-TARGET M ESTIMATION PROBE -- Gaussian energy-landscape model vs brute-force ground truth")
    print("=" * 100)

    all_results = []

    Q, n, _ = generate_portfolio_qubo(16, k_select=5, risk_aversion=0.5, seed=10)
    all_results += run_instance("Portfolio n=16 risk=0.5", Q, n, mc_samples=500, seed=10)

    Q, n, _ = generate_portfolio_qubo(18, k_select=6, risk_aversion=0.2, seed=11)
    all_results += run_instance("Portfolio n=18 risk=0.2", Q, n, mc_samples=500, seed=11)

    Q, n, _ = generate_mis_instance(16, edge_density=0.3, seed=12)
    all_results += run_instance("MIS n=16 density=0.3", Q, n, mc_samples=500, seed=12)

    Q, n, _ = generate_mis_instance(18, edge_density=0.6, seed=13)
    all_results += run_instance("MIS n=18 density=0.6", Q, n, mc_samples=500, seed=13)

    print("\n" + "=" * 100)
    print("SUMMARY -- relative error of theta (the quantity that actually feeds the amplitude formula)")
    print("=" * 100)
    by_k = {}
    for r in all_results:
        by_k.setdefault(r["k_sigma"], []).append(r["rel_err_theta"])
    for k, errs in sorted(by_k.items()):
        print(f"  threshold = mu - {k}*sigma : mean rel_err_theta = {np.mean(errs)*100:6.2f}%  "
              f"max = {np.max(errs)*100:6.2f}%  (n={len(errs)} instances)")


if __name__ == "__main__":
    main()
