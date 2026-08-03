"""
Benchmark Experiment: QUBO Coupled Fixpoint vs Classical Heuristics.

Runs head-to-head comparison on CVRP-5, CVRP-8, CVRP-10 instances.
"""
from core.coupled_fixpoint import (
    benchmark_comparison,
    format_benchmark_report,
)
import sys
import time
sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')


def separator(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70 + "\n")


# ═══════════════════════════════════════════════════════════════════════════
# CVRP Instances (properly sized: (N+1) x (N+1) distance matrices)
# ═══════════════════════════════════════════════════════════════════════════

INSTANCES = {
    "CVRP-5": {
        "n": 5,
        "max_T": 4,
        "R": 4,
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
        "n": 8,
        "max_T": 4,
        "R": 4,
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
        "n": 10,
        "max_T": 4,
        "R": 5,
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


# ═══════════════════════════════════════════════════════════════════════════
# Run Benchmarks
# ═══════════════════════════════════════════════════════════════════════════

def main():
    separator("BENCHMARK EXPERIMENT: QUBO vs Classical Heuristics")
    print("Question: How does QUBO Coupled Fixpoint compare to classical CVRP heuristics?")
    print("Method: Head-to-head on same instances, measure distance & time\n")

    results = {}

    for name, inst in INSTANCES.items():
        print(f"Running {name} (10 multi-start)...")
        t0 = time.perf_counter()

        result = benchmark_comparison(
            inst["n"], inst["max_T"], inst["R"],
            inst["demands"], inst["capacity"], inst["dist"],
            n_starts=10, seed_base=42
        )

        elapsed = time.perf_counter() - t0
        results[name] = result

        print(format_benchmark_report(result))
        print(f"\nTotal time for {name}: {elapsed:.2f}s\n")

    # ═══════════════════════════════════════════════════════════════════════
    # Summary Table
    # ═══════════════════════════════════════════════════════════════════════
    separator("CONSOLIDATED BENCHMARK RESULTS")

    print(f"{'Instance':<12} | {'QUBO Dist':>10} | {'Classical':>10} | {'Ratio':>6} | {'Winner':>10}")
    print("-" * 70)

    for name, r in results.items():
        qubo_dist = r["qubo"]["best_distance"]
        class_dist = r["classical"]["total_distance"]
        ratio = r["comparison"]["distance_ratio"]
        winner = r["comparison"]["winner_quality"]

        print(
            f"{name:<12} | {qubo_dist:>10.2f} | {class_dist:>10.2f} | {ratio:>6.3f} | {winner:>10}")

    print()
    print("Summary:")
    print(f"  Instances tested: {len(results)}")
    print(
        f"  QUBO wins: {sum(1 for r in results.values() if r['comparison']['winner_quality'] == 'QUBO')}")
    print(
        f"  Classical wins: {sum(1 for r in results.values() if r['comparison']['winner_quality'] == 'CLASSICAL')}")
    print(
        f"  Ties: {sum(1 for r in results.values() if r['comparison']['winner_quality'] == 'TIE')}")

    avg_ratio = sum(r["comparison"]["distance_ratio"]
                    for r in results.values()) / len(results)
    print(f"  Average distance ratio: {avg_ratio:.3f}")

    if avg_ratio < 1.10:
        print("\nConclusion: QUBO Coupled Fixpoint MATCHES classical heuristics within 10%")
        print("This validates the QUBO approach as competitive for small CVRP instances.")
    elif avg_ratio < 1.25:
        print("\nConclusion: QUBO is within 25% of classical — ACCEPTABLE for proof-of-concept")
    else:
        print("\nConclusion: QUBO needs tuning — gap too large")


if __name__ == "__main__":
    main()
