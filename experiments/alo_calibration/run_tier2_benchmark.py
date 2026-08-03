"""Tier 2 Scaling Benchmark — MIS n=1000 + MaxCut n=500 (SparseQMatrix).

Time limit: 60s per solver (aligned with QOBLIB MaxSAT standard).
Runs each solver sequentially with soft timeout checking.
"""
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.alo_calibration.qoblib_2026_benchmark import (
    generate_mis_sparse, generate_maxcut_sparse, verify_mis, verify_maxcut
)
from experiments.alo_calibration.run_all_solvers import SOLVERS
from core.qubo_ops import compute_energy

TIME_LIMIT = 60.0  # seconds per solver (soft — checked post-execution)


def run_solver_timed(solver_fn, Q, n, edges_w):
    """Run solver with timing and exception handling."""
    t0 = time.perf_counter()
    try:
        result = solver_fn(Q, n, edges_w)
        elapsed = time.perf_counter() - t0
        if elapsed > TIME_LIMIT:
            return result, elapsed, "OVERTIME"  # completed but exceeded limit
        return result, elapsed, "OK"
    except Exception as ex:
        elapsed = time.perf_counter() - t0
        return None, elapsed, f"ERROR: {type(ex).__name__}: {str(ex)[:80]}"


def main():
    print("=" * 70)
    print("  TIER 2 SCALING BENCHMARK — SparseQMatrix")
    print(f"  Time limit: {TIME_LIMIT:.0f}s (soft)")
    print("=" * 70)

    # ─── MIS n=1000 ───
    Q, n, edges = generate_mis_sparse(1000, 0.03, seed=2026)
    edges_w = [(i, j, 2.0) for i, j in edges]
    print(f"\n  MIS n=1000 | edges={len(edges)} | {repr(Q)}")
    print("-" * 70)

    results_mis = []
    for name, fn in SOLVERS:
        r, el, status = run_solver_timed(fn, Q, n, edges_w)
        if r is not None:
            sol = r["solution"]
            ms, ind = verify_mis(sol, edges)
            e = compute_energy(Q, sol, n)
            flag = "\u2713" if ind else "\u2717"
            print(f"  {name:28s} | MIS={ms:>4d} {flag} | E={e:>8.1f} | {el:>7.1f}s | {status}")
            results_mis.append({"solver": name, "mis": ms, "independent": ind,
                                "time_s": el, "status": status})
        else:
            print(f"  {name:28s} | {status:45s} | {el:>7.1f}s")
            results_mis.append({"solver": name, "mis": 0, "independent": False,
                                "time_s": el, "status": status})

    ok_mis = [r for r in results_mis if r["status"] in ("OK", "OVERTIME")]
    best_mis = max((r for r in ok_mis if r["independent"]), key=lambda r: r["mis"], default=None)
    if best_mis:
        print(f"\n  CHAMPION: {best_mis['solver']} — MIS={best_mis['mis']} in {best_mis['time_s']:.1f}s")
    print(f"  Completed: {len(ok_mis)}/9 | Within 60s: {sum(1 for r in ok_mis if r['status']=='OK')}/9")

    # ─── MaxCut n=500 ───
    Q2, n2, edges2 = generate_maxcut_sparse(500, 0.05, seed=2026)
    edges_w2 = [(i, j, 1.0) for i, j in edges2]
    print(f"\n  MaxCut n=500 | edges={len(edges2)} | {repr(Q2)}")
    print("-" * 70)

    results_mc = []
    for name, fn in SOLVERS:
        r, el, status = run_solver_timed(fn, Q2, n2, edges_w2)
        if r is not None:
            sol = r["solution"]
            cut = verify_maxcut(sol, edges2)
            e = compute_energy(Q2, sol, n2)
            ratio = cut / max(len(edges2), 1)
            print(f"  {name:28s} | cut={cut:>5d} ({ratio:.3f}) | E={e:>9.1f} | {el:>7.1f}s | {status}")
            results_mc.append({"solver": name, "cut": cut, "ratio": ratio,
                               "time_s": el, "status": status})
        else:
            print(f"  {name:28s} | {status:45s} | {el:>7.1f}s")
            results_mc.append({"solver": name, "cut": 0, "ratio": 0,
                               "time_s": el, "status": status})

    ok_mc = [r for r in results_mc if r["status"] in ("OK", "OVERTIME")]
    best_mc = max(ok_mc, key=lambda r: r["cut"], default=None)
    if best_mc:
        print(f"\n  CHAMPION: {best_mc['solver']} — cut={best_mc['cut']} ({best_mc['ratio']:.3f}) in {best_mc['time_s']:.1f}s")
    print(f"  Completed: {len(ok_mc)}/9 | Within 60s: {sum(1 for r in ok_mc if r['status']=='OK')}/9")

    # ─── Summary ───
    all_completed = len(ok_mis) + len(ok_mc)
    errored = [r["solver"] for r in results_mis + results_mc if r["status"].startswith("ERROR")]
    print("\n" + "=" * 70)
    print(f"  BENCHMARK COMPLETE: {all_completed}/18 solver runs produced results")
    if not errored:
        print("  I2 INVARIANT: PASS — all 9 solvers accepted SparseQMatrix (0 errors)")
    else:
        print(f"  I2 PARTIAL: {len(set(errored))} solvers had errors: {sorted(set(errored))}")
    overtime = [r["solver"] for r in results_mis + results_mc if r["status"] == "OVERTIME"]
    if overtime:
        print(f"  OVERTIME (>{TIME_LIMIT:.0f}s): {sorted(set(overtime))}")
    print("=" * 70)


if __name__ == "__main__":
    main()
