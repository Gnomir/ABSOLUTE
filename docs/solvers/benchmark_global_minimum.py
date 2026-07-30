"""
Global-Minimum Verification Benchmark — 9 solvers vs brute-force E*
═══════════════════════════════════════════════════════════════════════════════

Answers the Inventor's question: do the solvers actually REACH the global
minimum, and does any solver report energy BELOW it (impossible => bug)?

Method:
  1. For small n (<= 16) compute the TRUE global minimum E* by exhaustive
     Gray-code enumeration of all 2^n binary vectors with O(n) bit-flip
     energy deltas (convention: E = sum_ij Q_ij x_i x_j, full double sum).
  2. The delta formula is cross-checked against core.qubo_ops.compute_energy
     on 200 random masks per problem (assert => convention mismatch is fatal).
  3. Run all 9 solvers from the canonical SOLVERS roster on the identical Q.
  4. Report per-solver gap = E - E*; HIT if |gap| <= tau (I1 tolerance);
     VIOLATION if E < E* - tau (below global minimum => accounting bug).

Exit code: 0 = no violations and no solver errors; 1 otherwise.
"""

import sys
import random
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.alo_calibration.run_all_solvers import (          # noqa: E402
    SOLVERS, generate_random_qubo, generate_maxcut_edges,
    edges_from_qubo, ENERGY_TOL, ENERGY_ROUND_ABS)
from core.pemf_framework import build_maxcut_qubo                  # noqa: E402
from core.qubo_ops import compute_energy                           # noqa: E402

QMatrix = List[List[float]]


def tau(e_ref: float) -> float:
    """I1 tolerance: 5e-7 absolute + 1e-9 * max(1, |E*|) relative."""
    return ENERGY_ROUND_ABS + ENERGY_TOL * max(1.0, abs(e_ref))


def brute_force_min(Q: QMatrix, n: int) -> Tuple[float, List[int]]:
    """TRUE global minimum via Gray-code scan of all 2^n vectors.

    Energy convention: E = sum_ij Q_ij x_i x_j (full double sum), so a flip
    of bit k (old -> new) changes E by (new-old)*(Q_kk + sum_{j!=k}(Q_kj+Q_jk)x_j).
    """
    x = [0] * n
    e = 0.0                      # E(0...0) = 0
    best_e, best_x = e, list(x)
    prev_gray = 0
    for g in range(1, 1 << n):
        gray = g ^ (g >> 1)
        k = (gray ^ prev_gray).bit_length() - 1   # single bit flipped
        prev_gray = gray
        old = x[k]
        new = 1 - old
        cross = 0.0
        row_k = Q[k]
        for j in range(n):
            if j != k and x[j]:
                cross += row_k[j] + Q[j][k]
        e += (new - old) * (Q[k][k] + cross)
        x[k] = new
        if e < best_e:
            best_e, best_x = e, list(x)
    return best_e, best_x


def verify_convention(Q: QMatrix, n: int, seed: int = 7) -> None:
    """Cross-check the delta-scan convention against compute_energy (200 masks)."""
    rng = random.Random(seed)
    for _ in range(200):
        x = [rng.randint(0, 1) for _ in range(n)]
        e_direct = compute_energy(Q, x, n)
        e_manual = sum(Q[i][j] * x[i] * x[j]
                       for i in range(n) for j in range(n))
        assert abs(e_direct - e_manual) <= 1e-9 * max(1.0, abs(e_manual)), (
            f"CONVENTION MISMATCH: compute_energy={e_direct} manual={e_manual}")


def main() -> int:
    """Run global-minimum verification for all 9 solvers on 6 small problems."""
    def make_maxcut(n: int) -> Tuple[QMatrix, List[Tuple[int, int, float]]]:
        edges = generate_maxcut_edges(n)
        return build_maxcut_qubo(n, edges), edges

    problems: List[Tuple[str, QMatrix, Any]] = []
    for n in (10, 12, 14, 16):
        problems.append((f"random_qubo_{n}", generate_random_qubo(n), None))
    for n in (10, 14):
        q_mat, mc_edges = make_maxcut(n)
        problems.append((f"maxcut_{n}", q_mat, mc_edges))

    print("=" * 100)
    print("  GLOBAL-MINIMUM VERIFICATION — brute force E* vs 9 solvers")
    print("=" * 100)

    violations = 0
    errors = 0
    hits_per_solver: Dict[str, int] = {name: 0 for name, _ in SOLVERS}
    rows_md: List[str] = []

    for prob_name, q_mat, maybe_edges in problems:
        n = len(q_mat)
        edges = maybe_edges if maybe_edges is not None else edges_from_qubo(q_mat, n)

        verify_convention(q_mat, n)
        t0 = time.perf_counter()
        e_star, _ = brute_force_min(q_mat, n)
        bf_ms = (time.perf_counter() - t0) * 1000
        t = tau(e_star)

        print(f"\n  {prob_name}  (n={n}, 2^{n}={1 << n} vectors, "
              f"brute force {bf_ms:.0f} ms)")
        print(f"  TRUE GLOBAL MINIMUM  E* = {e_star:.6f}   tau = {t:.2e}")
        print(f"  {'solver':22s} {'E':>12s} {'gap':>12s} {'verdict':>10s}")

        for solver_name, solver_fn in SOLVERS:
            try:
                r = solver_fn(q_mat, n, edges)
                solution = [int(v) for v in r["solution"]]
                e_check = compute_energy(q_mat, solution, n)   # honest recompute
                gap = e_check - e_star
                if gap < -t:
                    verdict = "VIOLATION!"        # below global min => bug
                    violations += 1
                elif abs(gap) <= t:
                    verdict = "HIT"
                    hits_per_solver[solver_name] += 1
                else:
                    verdict = "miss"
                print(f"  {solver_name:22s} {e_check:>12.6f} "
                      f"{gap:>12.6f} {verdict:>10s}")
                rows_md.append(
                    f"| {prob_name} | {solver_name} | {e_check:.6f} "
                    f"| {e_star:.6f} | {gap:+.6f} | {verdict} |")
            except Exception as exc:                        # noqa: BLE001
                errors += 1
                print(f"  {solver_name:22s} ERROR: {type(exc).__name__}: {exc}")
                rows_md.append(
                    f"| {prob_name} | {solver_name} | ERROR | {e_star:.6f} "
                    f"| — | ERROR |")

    print("\n" + "=" * 100)
    print("  SUMMARY — hits (global minimum reached) out of "
          f"{len(problems)} problems:")
    for name, _ in SOLVERS:
        print(f"    {name:22s} {hits_per_solver[name]}/{len(problems)}")
    print(f"\n  VIOLATIONS (energy below E*): {violations}  "
          f"| solver errors: {errors}")
    print("=" * 100)

    out = Path(__file__).parent / "global_minimum_table.md"
    header = ("| Problem | Solver | E | E* (brute force) | gap | verdict |\n"
              "|---|---|---|---|---|---|\n")
    out.write_text(header + "\n".join(rows_md) + "\n", encoding="utf-8")
    print(f"  Markdown table saved: {out}")

    return 0 if (violations == 0 and errors == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
