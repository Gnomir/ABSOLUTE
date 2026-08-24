# -*- coding: utf-8 -*-
"""
Manifold Geometric Optimizer Probe -- Untangling the 4th spectral_gap Formula

Not production code. Follow-up to docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md
(the "found but not touched" note about core/manifold_geometric_optimizer.py's
independent spectral_gap formula, actively used to gate a real convergence
decision in core/omega_solver.py).

Formula under test (module docstring, "Cheeger-type inequality on Poincare
disk", never derived anywhere in this codebase):
    lambda_1 >= (1 - R^2) / (4 * kappa * log2(n+1))

This directly drives predict_optimal_passes() (t >= log(1/tolerance)/lambda_1)
and certify()'s convergence_guaranteed boolean (lambda_1 * passes_used >=
log(1/tolerance)). Both are falsifiable claims: does predicted_passes match
how many passes solve() actually needs to converge on REAL QUBO instances,
and does convergence_guaranteed=True actually correspond to reaching a
near-optimal solution?

Method: real Portfolio/MIS QUBO instances (qoblib_2026_benchmark.py). kappa
(condition number) and rho (sparsity) are computed from the REAL matrix
(numpy.linalg.cond, real nonzero count) -- not guessed/default values, since
the caller-supplied defaults (kappa=1.0, sparsity=1.0) would trivially make
the formula behave like a toy case rather than testing it on real structure.
"""

import sys
import os
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from experiments.alo_calibration.qoblib_2026_benchmark import (
    generate_portfolio_qubo,
    generate_mis_instance,
)
from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
from core.qubo_ops import compute_energy


def real_sparsity(Q: np.ndarray) -> float:
    n = Q.shape[0]
    off_diag = Q - np.diag(np.diag(Q))
    nnz = np.count_nonzero(off_diag)
    total = n * n - n
    return nnz / total if total > 0 else 1.0


def real_condition_number(Q: np.ndarray) -> float:
    try:
        cond = np.linalg.cond(Q)
        if not np.isfinite(cond):
            return 1e12
        return float(min(cond, 1e12))
    except np.linalg.LinAlgError:
        return 1e12


def find_true_convergence_passes(optimizer, Q, x_init, embedding, n, max_budget=300, tol_rel=1e-4):
    """
    Real convergence point: run solve() with increasing max_passes budgets,
    find the smallest budget whose final energy is within tol_rel of the
    energy reached at max_budget (self-consistent reference, same approach
    as Phase 1's convergence proxy test).
    """
    ref = optimizer.solve(Q, x_init, embedding, max_passes=max_budget)
    ref_energy = ref["energy"]
    denom = abs(ref_energy) if abs(ref_energy) > 1e-9 else 1.0

    for budget in [1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, max_budget]:
        if budget > max_budget:
            break
        r = optimizer.solve(Q, x_init, embedding, max_passes=budget)
        rel_gap = abs(r["energy"] - ref_energy) / denom
        if rel_gap <= tol_rel:
            return budget, ref_energy, r["energy"]
    return max_budget, ref_energy, ref["energy"]


def run_instance(label, Q, n, seed):
    print(f"\n--- {label} (n={n}) ---")
    rho = real_sparsity(Q)
    kappa = real_condition_number(Q)
    print(f"  real sparsity rho={rho:.4f}  real condition number kappa={kappa:.4e}")

    optimizer = ManifoldGeometricOptimizer()
    embedding = optimizer.embed(n, sparsity=rho, condition_estimate=kappa)
    print(f"  n_eff={embedding.n_eff:.2f}  R={embedding.poincare_radius:.4f}  "
          f"spectral_gap(formula)={embedding.spectral_gap:.6e}  regime={embedding.regime}")

    predicted_passes = optimizer.predict_optimal_passes(embedding, max_passes=300)
    print(f"  predicted_passes (formula) = {predicted_passes}")

    rng = np.random.RandomState(seed)
    x_init = rng.randint(0, 2, size=n).tolist()

    t0 = time.perf_counter()
    true_passes, ref_energy, _ = find_true_convergence_passes(optimizer, Q.tolist(), x_init, embedding, n)
    t_elapsed = time.perf_counter() - t0
    print(f"  TRUE convergence passes (empirical, tol=1e-4 rel) = {true_passes}  "
          f"(ref_energy={ref_energy:.4f}, probe took {t_elapsed*1000:.1f}ms)")

    result = optimizer.solve(Q.tolist(), x_init, embedding, max_passes=300)
    initial_energy = optimizer._compute_energy(Q.tolist(), x_init, n)
    cert = optimizer.certify(result, embedding, initial_energy)
    print(f"  certify(): convergence_guaranteed={cert.convergence_guaranteed}  "
          f"passes_used={cert.passes_used}  final_energy={cert.energy:.4f}  "
          f"improvement_pct={cert.improvement_pct}%")

    rel_error_passes = abs(predicted_passes - true_passes) / max(true_passes, 1)
    print(f"  rel_error(predicted_passes vs true_passes) = {rel_error_passes*100:.1f}%")

    return {
        "label": label, "n": n, "rho": rho, "kappa": kappa,
        "spectral_gap": embedding.spectral_gap,
        "predicted_passes": predicted_passes,
        "true_passes": true_passes,
        "rel_error_passes": rel_error_passes,
        "convergence_guaranteed": cert.convergence_guaranteed,
        "improvement_pct": cert.improvement_pct,
    }


def main():
    print("=" * 100)
    print("MANIFOLD GEOMETRIC OPTIMIZER PROBE -- real Portfolio/MIS QUBO instances")
    print("=" * 100)

    results = []
    Q, n, _ = generate_portfolio_qubo(12, k_select=4, risk_aversion=0.2, seed=1)
    results.append(run_instance("Portfolio n=12 risk=0.2", Q, n, seed=1))

    Q, n, _ = generate_portfolio_qubo(12, k_select=4, risk_aversion=0.8, seed=2)
    results.append(run_instance("Portfolio n=12 risk=0.8", Q, n, seed=2))

    Q, n, _ = generate_portfolio_qubo(20, k_select=7, risk_aversion=0.5, seed=3)
    results.append(run_instance("Portfolio n=20 risk=0.5", Q, n, seed=3))

    Q, n, edges = generate_mis_instance(15, edge_density=0.2, seed=4)
    results.append(run_instance(f"MIS n=15 density=0.2 ({len(edges)} edges)", Q, n, seed=4))

    Q, n, edges = generate_mis_instance(15, edge_density=0.7, seed=5)
    results.append(run_instance(f"MIS n=15 density=0.7 ({len(edges)} edges)", Q, n, seed=5))

    print("\n" + "=" * 100)
    print("SUMMARY")
    print("=" * 100)
    header = f"{'label':30s} {'kappa':>12} {'spectral_gap':>14} {'pred_passes':>11} {'true_passes':>11} {'rel_err':>9} {'conv_guar':>10} {'improve%':>9}"
    print(header)
    for r in results:
        print(f"{r['label']:30s} {r['kappa']:>12.3e} {r['spectral_gap']:>14.6e} "
              f"{r['predicted_passes']:>11} {r['true_passes']:>11} {r['rel_error_passes']*100:>8.1f}% "
              f"{str(r['convergence_guaranteed']):>10} {r['improvement_pct']:>9.2f}")

    mean_rel_err = np.mean([r["rel_error_passes"] for r in results])
    n_guaranteed = sum(1 for r in results if r["convergence_guaranteed"])
    print(f"\nMean relative error (predicted vs true passes): {mean_rel_err*100:.1f}%")
    print(f"convergence_guaranteed=True for {n_guaranteed}/{len(results)} instances")


if __name__ == "__main__":
    main()
