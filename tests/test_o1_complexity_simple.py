"""
EMPIRICAL VERIFICATION: O(1) Complexity - Windows Compatible
Tests whether drug screening is truly O(1) or O(M)
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def main():
    print("=" * 80)
    print("EMPIRICAL VERIFICATION: O(1) COMPLEXITY FOR DRUG SCREENING")
    print("=" * 80)

    try:
        from api.routes._engine_shared import _amplitude
    except ImportError as e:
        print(f"Cannot import _amplitude: {e}")
        return

    print("\nTesting amplitude computation time for different qubit counts...")
    print("(Each compound uses ~20 qubits, so M compounds = M*20 qubits)\n")

    compound_counts = [1, 10, 50, 100, 500, 1000]

    print(f"{'Compounds':<15} {'Qubits':<15} {'Time (ms)':<15} {'Time/Compound (us)':<20}")
    print("-" * 65)

    times = []
    for m in compound_counts:
        qubits = m * 20  # Assume 20 qubits per compound

        # Measure time
        t0 = time.perf_counter()
        prob, x, y, engine = _amplitude(qubits)
        elapsed_ms = (time.perf_counter() - t0) * 1000

        time_per_compound_us = (elapsed_ms / m) * 1000 if m > 0 else 0

        print(
            f"{m:<15,} {qubits:<15,} {elapsed_ms:<15.6f} {time_per_compound_us:<20.3f}")
        times.append((m, elapsed_ms))

    # Analyze scaling
    print(f"\nSCALING ANALYSIS:")

    if len(times) >= 2:
        m1, t1 = times[0]
        m2, t2 = times[-1]

        compound_increase = m2 / m1
        time_increase = t2 / t1 if t1 > 0 else float('inf')

        print(
            f"  Compound count: {m1} -> {m2} ({compound_increase:.1f}x increase)")
        print(
            f"  Time: {t1:.6f}ms -> {t2:.6f}ms ({time_increase:.2f}x increase)")
        print()

        if time_increase < 2.0:
            print(
                "  VERDICT: APPROXIMATELY O(1) - time doesn't scale with compound count")
            print("  REASON: Single _amplitude() call for total qubits")
        elif abs(time_increase - compound_increase) < compound_increase * 0.3:
            print("  VERDICT: LINEAR O(M) - time scales with compound count")
            print("  REASON: Each compound processed individually")
        else:
            print(
                f"  VERDICT: INTERMEDIATE - scaling factor {time_increase:.2f}x vs {compound_increase:.1f}x expected")

    print(f"\n{'=' * 80}")
    print("MATHEMATICAL ANALYSIS")
    print("=" * 80)
    print("""
TWO DIFFERENT OPERATIONS:

1. Quantum Oracle (per compound):
   - Computing amplitude for ONE molecule
   - Time: O(1) - constant, analytical formula
   - Status: CORRECTLY O(1)

2. Database Screening (all compounds):
   - Iterating through M compounds
   - Time: O(M) - linear in number of compounds
   - Implementation: Python for-loop
   - Status: If implemented as loop, it's O(M)

CURRENT IMPLEMENTATION:
The _amplitude() function is called ONCE with total_qubits = M * qubits_per_compound.
This is O(1) for the amplitude computation itself.

However, if the API loops through compounds individually:
  for compound in compounds:
      _amplitude(compound_qubits)
Then it becomes O(M).

VERDICT:
- Oracle call: O(1) per call
- M oracle calls: O(M) total
- Documentation should clarify: "O(1) per compound, O(M) for M compounds"
""")


if __name__ == "__main__":
    main()
