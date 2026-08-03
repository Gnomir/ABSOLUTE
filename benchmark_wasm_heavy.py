import time
import numpy as np
import sys

# Ensure utf-8 encoding is used
if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

try:
    from engines.wasm_bridge import WASMBridgeEngine
except ImportError as e:
    print(f"[ERROR] Import failed: {e}")
    sys.exit(1)

def main():
    print("======================================================================")
    print("WASM UNLIMITED (BIG DECIMAL) HEAVY DETERMINISM BENCHMARK")
    print("======================================================================")

    try:
        engine = WASMBridgeEngine(use_simd=True)
        if not engine.simd_initialized:
            print("[WARN] WASM SIMD not initialized. Using fallback.")
    except Exception as e:
        print(f"[ERROR] Failed to initialize WASMBridgeEngine: {e}")
        return

    # Very heavy task: 5 Billion qubits
    qubits = 5_000_000_000
    batch_size = 10000
    
    print(f"Configuration:")
    print(f"  Qubits:      {qubits:,} (Ultra-Heavy, requires WASM Unlimited)")
    print(f"  Batch Size:  {batch_size:,}")
    print()

    # Generate pseudo-random targets
    np.random.seed(42)
    targets = np.random.uniform(1.0, 1000.0, batch_size)

    print("Running Run 1...")
    start_time = time.perf_counter()
    probs1, xs1, ys1 = engine.run(qubits, targets)
    time1 = time.perf_counter() - start_time
    print(f"Run 1 completed in {time1:.4f} seconds.")

    print("Running Run 2 (to verify 100% reproducibility)...")
    start_time = time.perf_counter()
    probs2, xs2, ys2 = engine.run(qubits, targets)
    time2 = time.perf_counter() - start_time
    print(f"Run 2 completed in {time2:.4f} seconds.")

    print("\nVerifying determinism...")
    
    # 100% exact match verification
    probs_match = np.array_equal(probs1, probs2)
    xs_match = np.array_equal(xs1, xs2)
    ys_match = np.array_equal(ys1, ys2)

    if probs_match and xs_match and ys_match:
        print("[OK] 100% REPRODUCIBLE RESULT (Exact Match)")
        print(f"  Sample Probability [0]: {probs1[0]}")
        print(f"  Sample Amplitude X [0]: {xs1[0]}")
        print(f"  Sample Amplitude Y [0]: {ys1[0]}")
        print("[OK] STATUS: PASSED")
    else:
        print("[FAIL] Results diverged!")
        print(f"  Match status: Probs={probs_match}, Xs={xs_match}, Ys={ys_match}")
        print("[FAIL] STATUS: FAILED")

    print("======================================================================")
    print("BENCHMARK COMPLETE")
    print("======================================================================")

if __name__ == "__main__":
    main()
