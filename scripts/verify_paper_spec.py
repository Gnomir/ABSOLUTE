"""
Paper Specification Verification Script
Compares all 3 engines against PAPER_01 / PAPER_09 exact specification.
"""
import math
import sys
sys.path.insert(0, '.')

# Reference values from PAPER_01 Table (line 204-212)
paper_ref = {
    4: 0.9613189697635904,
    10: 0.9994612447444079,
    54: 1.0,
    100: 1.0,
    1000: 1.0,
}


def exact_P(n):
    """Reference implementation per PAPER_01 section 3.2."""
    if n <= 53:
        theta = math.asin(1.0 / math.sqrt(2**n))
    elif n <= 1023:
        theta = math.exp(-n * math.log(2) / 2)
    else:
        return 1.0
    k_raw = math.pi / (4 * theta) - 0.5
    k = round(k_raw)
    eps = k - k_raw
    phase_dev = 2 * eps * theta
    return math.cos(phase_dev) ** 2


test_points = [2, 4, 10, 53, 54, 100, 500, 1023, 1024, 5000]

print("=" * 72)
print("PAPER_01 / PAPER_09 Specification Verification")
print("=" * 72)

# Python reference
print("\n--- Python Reference (PAPER_01 formula) ---")
header = "{:>6} | {:>22} | {:>22} | {:>6}".format(
    "n", "Paper_01_ref", "exact_P(n)", "Match")
print(header)
print("-" * 65)
for n in test_points:
    ref = paper_ref.get(n, None)
    computed = exact_P(n)
    ref_str = "{:.16f}".format(ref) if ref else "N/A"
    match = "YES" if (ref is None or abs(computed - ref) < 1e-15) else "NO"
    print("{:>6} | {:>22} | {:>22} | {:>6}".format(
        n, ref_str, "{:.16f}".format(computed), match))

# Rust engine
print("\n--- Rust Native Engine ---")
try:
    from omega_core_native import fast_approx_phase
    for n in test_points[:8]:
        p = fast_approx_phase(n, 1.0)
        ref = exact_P(n)
        div = abs(p - ref)
        status = "OK" if div < 1e-12 else "DIV={:.2e}".format(div)
        print("  n={:>5}: P={:.16f} ref={:.16f} [{}]".format(
            n, p, ref, status))
except Exception as e:
    print("  ERROR: {}".format(e))

# WASM engine
print("\n--- WASM Engine ---")
try:
    from engines.wasm_bridge import WASMBridgeEngine
    bridge = WASMBridgeEngine(use_simd=True)
    for n in test_points[:8]:
        result = bridge.run(qubits=n, targets=[1.0])
        p = result[0][0]
        ref = exact_P(n)
        div = abs(p - ref)
        status = "OK" if div < 1e-12 else "DIV={:.2e}".format(div)
        print("  n={:>5}: P={:.16f} ref={:.16f} [{}]".format(
            n, p, ref, status))
except Exception as e:
    print("  ERROR: {}".format(e))

print("\n" + "=" * 72)
