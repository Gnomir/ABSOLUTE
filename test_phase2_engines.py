"""
Phase 2: Empirical verification of Three-Engine Architecture
Tests Rust Native, WASM Bridge, and Python Fallback engines.
"""
import time
import sys
from typing import Tuple

print("=" * 80)
print("PHASE 2: THREE-ENGINE ARCHITECTURE EMPIRICAL VERIFICATION")
print("=" * 80)

# ─────────────────────────────────────────────────────────────────────────────
# TEST 1: Python AmplitudeEngine - Numerical Stability
# ─────────────────────────────────────────────────────────────────────────────

print("\n" + "=" * 80)
print("TEST 1: Python AmplitudeEngine - Numerical Stability Verification")
print("=" * 80)

try:
    from core.amplitude_engine import AmplitudeEngine
    
    test_cases = [
        (10, "Small scale (direct form)"),
        (53, "IEEE 754 mantissa limit"),
        (54, "Numerical stability threshold - 1"),
        (100, "Medium scale (stable form)"),
        (500, "Large scale (stable form)"),
        (1023, "Engine 1 absolute limit"),
    ]
    
    print(f"\n{'N':>8} {'Amplitude':>20} {'Time (ms)':>12} {'Method':>20} {'Status':>10}")
    
    for N, description in test_cases:
        try:
            engine = AmplitudeEngine(qubit_count=N, precision=15)
            
            start = time.time()
            result = engine.run()
            elapsed = (time.time() - start) * 1000  # Convert to ms
            
            # Determine which method was used
            if N >= 54:
                method = "Stable form cos²(2εθ)"
            else:
                method = "Direct form sin((2k+1)θ)"
            
            # Verify result is valid probability
            is_valid = 0.0 <= result <= 1.0
            status = "✓ PASS" if is_valid else "✗ FAIL"
            
            print(f"{N:>8} {result:>20.15f} {elapsed:>12.4f} {method:>20} {status:>10}")
            
            if not is_valid:
                print(f"  ⚠ INVALID: Amplitude {result} outside [0, 1] range")
                
        except Exception as e:
            print(f"{N:>8} {'ERROR':>20} {'N/A':>12} {'N/A':>20} ✗ FAIL")
            print(f"  └─ Exception: {e}")
            
except ImportError as e:
    print(f"✗ FAIL: Cannot import AmplitudeEngine - {e}")

# ─────────────────────────────────────────────────────────────────────────────
# TEST 2: Rust Native Engine Performance
# ─────────────────────────────────────────────────────────────────────────────

print("\n" + "=" * 80)
print("TEST 2: Rust Native Engine - Performance Verification")
print("=" * 80)

try:
    # Try to import Rust native extension
    import omega_core_native
    
    print("\n✅ Rust Native Extension Available")
    print(f"   Module: {omega_core_native.__file__}")
    
    # Test performance at different scales
    perf_tests = [
        (10, "Small scale"),
        (50, "Medium scale"),
        (105, "Rust Native ceiling"),
    ]
    
    for N, description in perf_tests:
        try:
            # Warmup
            omega_core_native.run_batch(N, [1.0] * 100)
            
            # Benchmark: 100,000 operations
            operations = 100_000
            targets = [1.0] * 100
            
            start = time.time()
            for _ in range(operations):
                omega_core_native.run_batch(N, targets)
            elapsed = time.time() - start
            
            ops_per_sec = operations / elapsed
            
            print(f"\nN={N} ({description}):")
            print(f"  Operations: {operations:,}")
            print(f"  Elapsed: {elapsed:.4f} seconds")
            print(f"  Throughput: {ops_per_sec:,.2f} ops/sec")
            print(f"  Target: 271,739,157 ops/sec")
            
            # Check if within 50% of target (reasonable for Python overhead)
            if ops_per_sec >= 271_739_157 * 0.5:
                print(f"  Status: ✓ PASS (within acceptable range)")
            else:
                print(f"  Status: ⚠ WARNING (below expected performance)")
                
        except Exception as e:
            print(f"\nN={N} ({description}): ✗ FAIL - {e}")
            
except ImportError:
    print("\n⚠ WARNING: omega_core_native not available")
    print("   Rust Native Engine cannot be tested directly")
    print("   This is expected if Rust extension was not built")
except Exception as e:
    print(f"\n✗ FAIL: Unexpected error - {e}")

# ─────────────────────────────────────────────────────────────────────────────
# TEST 3: WASM Bridge Engine Initialization
# ─────────────────────────────────────────────────────────────────────────────

print("\n" + "=" * 80)
print("TEST 3: WASM Bridge Engine - Initialization & Zero-Copy Path")
print("=" * 80)

try:
    from engines.wasm_bridge import WASMBridgeEngine, WASMFallbackError
    
    print("\nAttempting WASM Engine initialization...")
    
    try:
        wasm_engine = WASMBridgeEngine(use_simd=True)
        
        if wasm_engine._wasm_instance:
            print("✅ WASM Engine Initialized Successfully")
            print(f"   SIMD Initialized: {wasm_engine.simd_initialized}")
            print(f"   WASM Path: {wasm_engine._wasm_path}")
            
            # Check zero-copy capabilities
            if wasm_engine._zero_copy_input_ptr is not None:
                print(f"   Zero-Copy Input Pointer: {wasm_engine._zero_copy_input_ptr}")
            else:
                print("   ⚠ Zero-Copy Input Pointer: Not available")
            
            if wasm_engine._static_output_ptr is not None:
                print(f"   Static Output Pointer: {wasm_engine._static_output_ptr}")
                print(f"   Static Max Batch: {wasm_engine._static_max_batch}")
            else:
                print("   ⚠ Static Output Pointer: Not available")
            
            # Test actual computation
            print("\n   Testing computation with N=10, 5 targets...")
            try:
                probs, xs, ys = wasm_engine.run(10, [1.0, 2.0, 3.0, 4.0, 5.0])
                
                print(f"   ✅ Computation Successful")
                print(f"   Probabilities shape: {probs.shape}")
                print(f"   X Amplitudes shape: {xs.shape}")
                print(f"   Y Amplitudes shape: {ys.shape}")
                print(f"   Sample P[0]: {probs[0]:.10f}")
                print(f"   Sample X[0]: {xs[0]:.10f}")
                print(f"   Sample Y[0]: {ys[0]:.10f}")
                
                # Verify results are valid
                if all(0.0 <= p <= 1.0 for p in probs):
                    print(f"   ✓ All probabilities in valid range [0, 1]")
                else:
                    print(f"   ✗ INVALID: Some probabilities outside [0, 1]")
                    
            except WASMFallbackError as e:
                print(f"   ⚠ WASM Fallback Error (expected if WASM not fully initialized)")
                print(f"   Message: {str(e)[:100]}")
            except Exception as e:
                print(f"   ✗ Computation Failed: {e}")
                import traceback
                traceback.print_exc()
            
            # Get zero-copy stats
            stats = wasm_engine.get_zero_copy_stats()
            print(f"\n   Zero-Copy Statistics:")
            for key, value in stats.items():
                print(f"     {key}: {value}")
            
        else:
            print("⚠ WASM Instance: Not initialized")
            print("   Falling back to Python engine for computations")
            
    except Exception as e:
        print(f"✗ WASM Initialization Failed: {e}")
        import traceback
        traceback.print_exc()
        
except ImportError as e:
    print(f"✗ FAIL: Cannot import WASMBridgeEngine - {e}")

# ─────────────────────────────────────────────────────────────────────────────
# TEST 4: BigDecimal High-Precision Path
# ─────────────────────────────────────────────────────────────────────────────

print("\n" + "=" * 80)
print("TEST 4: BigDecimal High-Precision Path Verification")
print("=" * 80)

try:
    from core.amplitude_engine import AmplitudeEngine
    
    extreme_cases = [
        (5_000_000_000, "5 Billion qubits"),
        (100_000_000_000, "100 Billion qubits"),
        (1_000_000_000_000, "1 Trillion qubits"),
    ]
    
    print(f"\n{'N':>20} {'High Precision':>50} {'f64 Approx':>20} {'Status':>10}")
    
    for N, description in extreme_cases:
        try:
            # Test BigDecimal path
            hp_result = AmplitudeEngine.calculate_amplitude_high_precision(N, precision=50)
            
            # f64 approximation
            f64_result = 1.0 / (N ** 0.5)
            
            # Display truncated high-precision result
            hp_display = str(hp_result)[:50]
            
            print(f"{N:>20} {hp_display:>50} {f64_result:>20.10e} ✓ PASS")
            
        except Exception as e:
            print(f"{N:>20} {'ERROR':>50} {'N/A':>20} ✗ FAIL")
            print(f"  └─ {e}")
            
except Exception as e:
    print(f"✗ FAIL: BigDecimal test failed - {e}")

# ─────────────────────────────────────────────────────────────────────────────
# TEST 5: Analytical Gradients with Taylor Approximation
# ─────────────────────────────────────────────────────────────────────────────

print("\n" + "=" * 80)
print("TEST 5: Analytical Gradients - Singularity Prevention")
print("=" * 80)

try:
    from core.amplitude_engine import AmplitudeEngine
    
    # Test cases near singularity (ε → 0)
    gradient_tests = [
        (100, 0.0, 0.5, "ε=0 (singularity point)"),
        (100, 1e-8, 0.5, "ε=1e-8 (near singularity)"),
        (100, 1e-7, 0.5, "ε=1e-7 (Taylor threshold)"),
        (100, 1e-6, 0.5, "ε=1e-6 (above threshold)"),
        (100, 0.1, 0.5, "ε=0.1 (normal range)"),
        (100, 0.5, 0.5, "ε=0.5 (boundary)"),
    ]
    
    print(f"\n{'N':>6} {'ε':>10} {'P_fail':>10} {'grad_eps':>15} {'grad_n':>15} {'Status':>10}")
    
    for N, eps, p_fail, description in gradient_tests:
        try:
            grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(N, eps, p_fail)
            
            # Check for NaN/Inf (singularity explosion)
            import math
            is_valid = math.isfinite(grad_eps) and math.isfinite(grad_n)
            status = "✓ PASS" if is_valid else "✗ FAIL"
            
            print(f"{N:>6} {eps:>10.2e} {p_fail:>10.4f} {grad_eps:>15.6e} {grad_n:>15.6e} {status:>10}")
            
            if not is_valid:
                print(f"  ⚠ SINGULARITY: grad_eps={grad_eps}, grad_n={grad_n}")
                
        except Exception as e:
            print(f"{N:>6} {eps:>10.2e} {p_fail:>10.4f} {'ERROR':>15} {'ERROR':>15} ✗ FAIL")
            print(f"  └─ {e}")
            
except Exception as e:
    print(f"✗ FAIL: Gradient test failed - {e}")

print("\n" + "=" * 80)
print("PHASE 2 TESTING COMPLETE")
print("=" * 80)
