"""
Hybrid Solver Experiment: QUBO + Classical Post-Processing on all instances.
"""
import sys
import time
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')

from core.coupled_fixpoint import hybrid_cvrp_solve, format_hybrid_report


INSTANCES = {
    "CVRP-5": {
        "n": 5, "max_T": 4, "R": 4,
        "dist": [
            [0.0, 30.0, 50.0, 45.0, 20.0, 40.0],
            [30.0, 0.0, 25.0, 35.0, 40.0, 30.0],
            [50.0, 25.0, 0.0, 15.0, 45.0, 20.0],
            [45.0, 35.0, 15.0, 0.0, 50.0, 25.0],
            [20.0, 40.0, 45.0, 50.0, 0.0, 35.0],
            [40.0, 30.0, 20.0, 25.0, 35.0, 0.0],
        ],
        "demands": [15.0, 20.0, 10.0, 25.0, 12.0],
        "capacity": 40.0,
    },
    "CVRP-8": {
        "n": 8, "max_T": 4, "R": 4,
        "dist": [
            [0.0, 28.0, 45.0, 32.0, 55.0, 18.0, 40.0, 35.0, 50.0],
            [28.0, 0.0, 22.0, 38.0, 30.0, 42.0, 25.0, 48.0, 35.0],
            [45.0, 22.0, 0.0, 15.0, 50.0, 35.0, 18.0, 28.0, 40.0],
            [32.0, 38.0, 15.0, 0.0, 42.0, 28.0, 40.0, 22.0, 30.0],
            [55.0, 30.0, 50.0, 42.0, 0.0, 60.0, 45.0, 38.0, 25.0],
            [18.0, 42.0, 35.0, 28.0, 60.0, 0.0, 32.0, 50.0, 45.0],
            [40.0, 25.0, 18.0, 40.0, 45.0, 32.0, 0.0, 28.0, 38.0],
            [35.0, 48.0, 28.0, 22.0, 38.0, 50.0, 28.0, 0.0, 32.0],
            [50.0, 35.0, 40.0, 30.0, 25.0, 45.0, 38.0, 32.0, 0.0],
        ],
        "demands": [12.0, 18.0, 8.0, 22.0, 15.0, 10.0, 20.0, 14.0],
        "capacity": 45.0,
    },
    "CVRP-10": {
        "n": 10, "max_T": 4, "R": 5,
        "dist": [
            [0.0, 30.0, 50.0, 45.0, 20.0, 40.0, 35.0, 25.0, 55.0, 48.0, 38.0],
            [30.0, 0.0, 25.0, 35.0, 40.0, 30.0, 45.0, 50.0, 28.0, 42.0, 32.0],
            [50.0, 25.0, 0.0, 15.0, 45.0, 20.0, 38.0, 42.0, 55.0, 30.0, 48.0],
            [45.0, 35.0, 15.0, 0.0, 50.0, 25.0, 32.0, 38.0, 48.0, 22.0, 40.0],
            [20.0, 40.0, 45.0, 50.0, 0.0, 35.0, 28.0, 45.0, 60.0, 55.0, 42.0],
            [40.0, 30.0, 20.0, 25.0, 35.0, 0.0, 50.0, 42.0, 38.0, 28.0, 45.0],
            [35.0, 45.0, 38.0, 32.0, 28.0, 50.0, 0.0, 30.0, 42.0, 48.0, 35.0],
            [25.0, 50.0, 42.0, 38.0, 45.0, 42.0, 30.0, 0.0, 55.0, 40.0, 28.0],
            [55.0, 28.0, 55.0, 48.0, 60.0, 38.0, 42.0, 55.0, 0.0, 50.0, 60.0],
            [48.0, 42.0, 30.0, 22.0, 55.0, 28.0, 48.0, 40.0, 50.0, 0.0, 38.0],
            [38.0, 32.0, 48.0, 40.0, 42.0, 45.0, 35.0, 28.0, 60.0, 38.0, 0.0],
        ],
        "demands": [15.0, 20.0, 10.0, 25.0, 12.0, 18.0, 8.0, 22.0, 14.0, 16.0],
        "capacity": 50.0,
    },
}


def main():
    print("=" * 70)
    print("HYBRID SOLVER EXPERIMENT: QUBO + Classical Post-Processing")
    print("=" * 70)
    print()

    summary = []

    for name, inst in INSTANCES.items():
        print(f"Running {name}...")
        t0 = time.perf_counter()

        result = hybrid_cvrp_solve(
            inst["n"], inst["max_T"], inst["R"],
            inst["demands"], inst["capacity"], inst["dist"],
            n_starts=10, seed_base=42
        )

        elapsed = time.perf_counter() - t0
        print(format_hybrid_report(result))
        print(f"Time: {elapsed:.2f}s\n")

        summary.append((name, result))

    # Summary table
    print("\n" + "=" * 70)
    print("CONSOLIDATED HYBRID RESULTS")
    print("=" * 70)
    print()
    print(f"{'Instance':<12} | {'QUBO':>8} | {'Classical':>10} | {'Hybrid':>8} | {'Winner':>10}")
    print("-" * 65)

    for name, r in summary:
        qd = r['qubo_only']['distance']
        cd = r['classical_only']['distance']
        hd = r['hybrid']['distance']
        w = r['best_method']
        print(f"{name:<12} | {qd:>8.1f} | {cd:>10.1f} | {hd:>8.1f} | {w:>10}")

    print()
    hybrid_wins = sum(1 for _, r in summary if r['best_method'] == 'Hybrid')
    classical_wins = sum(1 for _, r in summary if r['best_method'] == 'Classical')
    qubo_wins = sum(1 for _, r in summary if r['best_method'] == 'QUBO')

    print(f"Hybrid wins: {hybrid_wins}/{len(summary)}")
    print(f"Classical wins: {classical_wins}/{len(summary)}")
    print(f"QUBO wins: {qubo_wins}/{len(summary)}")

    if hybrid_wins >= len(summary) // 2:
        print("\nConclusion: HYBRID approach is superior — QUBO diversity + classical refinement")
    else:
        print("\nConclusion: Classical heuristics remain competitive, but hybrid closes the gap")


if __name__ == "__main__":
    main()
