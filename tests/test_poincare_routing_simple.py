"""
EMPIRICAL VERIFICATION: Poincare Routing - Windows Compatible Version
Tests the mathematical critic's claim about R(N) = tanh(N/1023)
"""

from core.poincare_disk_metric import PoincareDiskMetric
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def main():
    print("=" * 80)
    print("EMPIRICAL VERIFICATION: POINCARE ROUTING FORMULA")
    print("=" * 80)

    metric = PoincareDiskMetric()

    # Critical test points
    test_cases = [
        (105, "Rust Native max"),
        (106, "Mantissa Horizon"),
        (1023, "Rust ceiling"),
        (5065, "Critic claims: event horizon"),
        (10000, "Documentation claim"),
        (1_000_000, "1 million"),
        (5_000_000_000, "5 billion"),
        (18_446_744_073_709_551_615, "u64::MAX"),
    ]

    print(f"\n{'Qubits':<30} {'R(N)':<20} {'Engine':<30}")
    print("-" * 80)

    for n, desc in test_cases:
        R = math.tanh(n / 1023.0)

        if R < 0.099:
            engine = "rust_native"
        elif R < 0.762:
            engine = "asymptotic_crossover"
        elif R < 0.9999:
            engine = "wasm_log_tensor"
        else:
            engine = "wasm_unlimited_sovereign"

        print(f"{n:<30,} {R:<20.10f} {engine:<30} [{desc}]")

    # Verify critic's claim
    R_5065 = math.tanh(5065 / 1023.0)
    print(f"\nCRITIC'S CLAIM VERIFICATION:")
    print(f"  N = 5065 -> R(N) = {R_5065:.10f}")
    print(f"  R >= 0.9999? {R_5065 >= 0.9999}")

    if R_5065 >= 0.9999:
        print(f"  VERDICT: CRITIC IS CORRECT - routing breaks at N=5065")
    else:
        print(f"  VERDICT: CRITIC IS WRONG")

    # Calculate actual event horizon
    N_critical = 1023 * math.atanh(0.9999)
    print(f"\nACTUAL EVENT HORIZON:")
    print(f"  arctanh(0.9999) = {math.atanh(0.9999):.6f}")
    print(f"  N_critical = 1023 x {math.atanh(0.9999):.6f} = {N_critical:.2f}")
    print(f"  -> Engine 4 activates at N ~ {N_critical:.0f} qubits")

    # Test actual routing
    print(f"\n{'=' * 80}")
    print("TESTING ACTUAL _amplitude() ROUTING")
    print("=" * 80)

    try:
        from api.routes._engine_shared import _amplitude

        test_qubits = [100, 106, 500, 1023, 2000,
                       5065, 10000, 100000, 5_000_000_000]

        print(f"\n{'Qubits':<25} {'Engine':<35} {'Time (ms)':<15}")
        print("-" * 75)

        for qubits in test_qubits:
            import time
            t0 = time.perf_counter()
            prob, x, y, engine = _amplitude(qubits)
            elapsed = (time.perf_counter() - t0) * 1000

            print(f"{qubits:<25,} {engine:<35} {elapsed:<15.3f}")

    except Exception as e:
        print(f"Error testing _amplitude: {e}")

    print(f"\n{'=' * 80}")
    print("FINAL VERDICT")
    print("=" * 80)
    print(f"""
1. CRITIC'S CLAIM: R(N)=tanh(N/1023) reaches 0.9999 at N~5065
   VERDICT: {'PROVEN TRUE' if R_5065 >= 0.9999 else 'PROVEN FALSE'}
   
2. IMPACT:
   - WASM Log-Scalar range: [1024, {N_critical:.0f}] NOT [1024, 5B]
   - WASM Unlimited activates at N ~ {N_critical:.0f}
   
3. RECOMMENDATION:
   - Update documentation to reflect actual thresholds
   - Consider logarithmic router for future-proofing
""")


if __name__ == "__main__":
    main()
