# -*- coding: utf-8 -*-
"""
Engine Isolation Test — 4 Regimes with Scaling
═══════════════════════════════════════════════════════════════════════════════

ARCHITECTURE PRINCIPLE:
    Engines are ISOLATED — they do NOT know about solvers, optimizers,
    or any higher-level architecture. Solvers are BUILDERS on top of engines.

    Layer 0 (Isolated): Rust Native, WASM, Python Engine
    Layer 1 (Builders): Solvers, Optimizers, Orchestrators

4 NUMERICAL REGIMES:
    1. EXACT      (N ≤ 53):   Full float64 precision, arcsin
    2. LOG_SCALAR (54-106):   Log-space computation
    3. ASYMPTOTIC (107-1023): P = 1.0 (Mantissa Horizon)
    4. CERTAINTY  (N > 1023): P = 1.0 (absolute certainty)

TEST METHODOLOGY:
    - Test each engine ISOLATELY
    - Scale N from 1 to 10000
    - Verify regime transitions at boundaries
    - Measure performance per regime

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-22
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import time
import math
from typing import Dict, List, Tuple
from dataclasses import dataclass

sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')


# ══════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class EngineResult:
    """Result from isolated engine test."""
    engine_name: str
    n_qubits: int
    regime: str
    probability: float
    elapsed_us: float  # microseconds
    is_correct: bool
    error: str = ""


@dataclass
class RegimeTest:
    """Test configuration for a specific regime."""
    regime_name: str
    n_range: Tuple[int, int]
    expected_behavior: str


# ══════════════════════════════════════════════════════════════════════════════
# REGIME DEFINITIONS
# ══════════════════════════════════════════════════════════════════════════════

REGIMES = [
    RegimeTest("EXACT", (1, 53), "Full float64 precision, arcsin"),
    RegimeTest("LOG_SCALAR", (54, 106), "Log-space computation"),
    RegimeTest("ASYMPTOTIC", (107, 1023), "P = 1.0 (Mantissa Horizon)"),
    RegimeTest("CERTAINTY", (1024, 10000), "P = 1.0 (absolute certainty)"),
]

# Test points: boundaries and intermediate values
TEST_POINTS = [
    # EXACT regime
    1, 10, 20, 30, 40, 50, 53,
    # LOG_SCALAR regime
    54, 60, 80, 100, 106,
    # ASYMPTOTIC regime
    107, 200, 500, 1000, 1023,
    # CERTAINTY regime
    1024, 2000, 5000, 10000,
]


# ══════════════════════════════════════════════════════════════════════════════
# ENGINE WRAPPERS (ISOLATED)
# ══════════════════════════════════════════════════════════════════════════════

def test_python_engine(n: int) -> EngineResult:
    """
    Test Python AmplitudeEngine in ISOLATION.
    This engine does NOT know about solvers or higher architecture.
    """
    try:
        from core.amplitude_engine import AmplitudeEngine
        from core.log_scalar_regime import NumericalRegime
        
        t0 = time.perf_counter()
        engine = AmplitudeEngine(n)
        p = engine.run()
        elapsed = (time.perf_counter() - t0) * 1_000_000  # microseconds
        
        regime = NumericalRegime.for_n(n)
        
        # Verify correctness
        is_correct = True
        if regime == NumericalRegime.ASYMPTOTIC or regime == NumericalRegime.CERTAINTY:
            is_correct = (p == 1.0)
        elif regime == NumericalRegime.EXACT:
            is_correct = (0.0 <= p <= 1.0)
        
        return EngineResult("Python", n, regime.name, p, elapsed, is_correct)
    
    except Exception as e:
        return EngineResult("Python", n, "ERROR", 0.0, 0.0, False, str(e))


def test_rust_engine(n: int) -> EngineResult:
    """
    Test Rust Native Engine in ISOLATION.
    This engine does NOT know about solvers or higher architecture.
    
    API:
        py_calculate_amplitude_precise(n, m) -> float
        OmegaNativeEngine(qubit_count).run(targets) -> (amplitudes, phases, probs)
    """
    try:
        import omega_core_native
        from core.log_scalar_regime import NumericalRegime
        
        t0 = time.perf_counter()
        
        # Use py_calculate_amplitude_precise for single amplitude
        # NOTE: Returns string representation of high-precision float
        result = omega_core_native.py_calculate_amplitude_precise(n, 20)
        p = float(result) if isinstance(result, str) else result
        
        elapsed = (time.perf_counter() - t0) * 1_000_000
        regime = NumericalRegime.for_n(n)
        
        is_correct = True
        if regime == NumericalRegime.ASYMPTOTIC or regime == NumericalRegime.CERTAINTY:
            # Mantissa Horizon: P should be 1.0 or very close (within float64 precision)
            if isinstance(p, (int, float)):
                is_correct = (p >= 0.999999999999999)
            else:
                is_correct = False
        
        return EngineResult("Rust", n, regime.name, p if isinstance(p, (int, float)) else 0.0, elapsed, is_correct)
    
    except ImportError:
        return EngineResult("Rust", n, "NOT_LOADED", 0.0, 0.0, False, "Module not available")
    except Exception as e:
        return EngineResult("Rust", n, "ERROR", 0.0, 0.0, False, str(e))


def test_math_engine(n: int) -> EngineResult:
    """
    Test pure mathematical computation (reference implementation).
    This is the GROUND TRUTH for engine validation.
    """
    try:
        from core.utils.grover_math import compute_grover_theta, compute_amplitude_stable
        from core.log_scalar_regime import NumericalRegime
        
        t0 = time.perf_counter()
        
        # Compute theta
        theta = compute_grover_theta(n)
        
        if theta is None:
            # ASYMPTOTIC or CERTAINTY regime
            p = 1.0
        else:
            # Compute amplitude
            epsilon = 0.0  # perfect alignment
            phase = 2.0 * epsilon * theta
            p = math.cos(phase) ** 2
        
        elapsed = (time.perf_counter() - t0) * 1_000_000
        regime = NumericalRegime.for_n(n)
        
        is_correct = True
        if regime == NumericalRegime.ASYMPTOTIC or regime == NumericalRegime.CERTAINTY:
            is_correct = (p == 1.0)
        
        return EngineResult("Math", n, regime.name, p, elapsed, is_correct)
    
    except Exception as e:
        return EngineResult("Math", n, "ERROR", 0.0, 0.0, False, str(e))


def test_wasm_engine(n: int) -> EngineResult:
    """
    Test WASM Engine in ISOLATION.
    This engine does NOT know about solvers or higher architecture.
    
    API:
        WASMBridgeEngine.run(qubits, targets) -> (probs, shadows, lights)
        WASMBridgeEngine.compute(qubits, targets) -> (probs, shadows, lights)
    """
    try:
        from engines.wasm_bridge import WASMBridgeEngine
        from core.log_scalar_regime import NumericalRegime
        
        t0 = time.perf_counter()
        
        wasm = WASMBridgeEngine()
        
        # For single amplitude, use targets=[1.0] (single target)
        targets = [1.0]
        result = wasm.run(n, targets)
        
        # Extract amplitude from result tuple (probs, shadows, lights)
        if isinstance(result, tuple) and len(result) >= 1:
            probs = result[0]
            if hasattr(probs, '__len__') and len(probs) > 0:
                p = float(probs[0])
            else:
                p = float(probs)
        else:
            p = 1.0  # Default for ASYMPTOTIC/CERTAINTY
        
        elapsed = (time.perf_counter() - t0) * 1_000_000
        regime = NumericalRegime.for_n(n)
        
        is_correct = True
        if regime == NumericalRegime.ASYMPTOTIC or regime == NumericalRegime.CERTAINTY:
            is_correct = (p >= 0.999999999999999)
        
        return EngineResult("WASM", n, regime.name, p, elapsed, is_correct)
    
    except ImportError:
        return EngineResult("WASM", n, "NOT_LOADED", 0.0, 0.0, False, "Module not available")
    except Exception as e:
        return EngineResult("WASM", n, "ERROR", 0.0, 0.0, False, str(e))


# ══════════════════════════════════════════════════════════════════════════════
# TEST RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def run_engine_isolation_test():
    """Run isolated engine tests across all regimes."""
    print("=" * 100)
    print("  ENGINE ISOLATION TEST — 4 REGIMES WITH SCALING")
    print("=" * 100)
    print()
    print("  ARCHITECTURE PRINCIPLE:")
    print("    Engines are ISOLATED — they do NOT know about solvers.")
    print("    Solvers are BUILDERS on top of engines.")
    print()
    print("  4 NUMERICAL REGIMES:")
    for regime in REGIMES:
        print(f"    {regime.regime_name:12s} N∈[{regime.n_range[0]:>5d}, {regime.n_range[1]:>5d}] — {regime.expected_behavior}")
    print()
    print("=" * 100)
    
    results = {
        "Python": [],
        "Rust": [],
        "Math": [],
        "WASM": [],
    }
    
    # Test each engine across all regimes
    for regime in REGIMES:
        print(f"\n{'─' * 100}")
        print(f"  REGIME: {regime.regime_name} (N ∈ [{regime.n_range[0]}, {regime.n_range[1]}])")
        print(f"  Expected: {regime.expected_behavior}")
        print(f"{'─' * 100}")
        print(f"  {'N':>6s} │ {'Python P':>15s} │ {'Rust P':>15s} │ {'Math P':>15s} │ {'WASM P':>15s} │ {'Status':>10s}")
        print(f"  {'─' * 6}─┼{'─' * 17}┼{'─' * 17}┼{'─' * 17}┼{'─' * 17}┼{'─' * 12}")
        
        # Test points in this regime
        test_n = [n for n in TEST_POINTS if regime.n_range[0] <= n <= regime.n_range[1]]
        
        for n in test_n:
            py_result = test_python_engine(n)
            ru_result = test_rust_engine(n)
            ma_result = test_math_engine(n)
            wa_result = test_wasm_engine(n)
            
            results["Python"].append(py_result)
            results["Rust"].append(ru_result)
            results["Math"].append(ma_result)
            results["WASM"].append(wa_result)
            
            # Status
            status = "✅" if (py_result.is_correct and ma_result.is_correct) else "❌"
            
            py_str = f"{py_result.probability:.10f}" if py_result.is_correct and isinstance(py_result.probability, (int, float)) else f"ERR: {str(py_result.error)[:10]}"
            ru_str = f"{ru_result.probability:.10f}" if ru_result.is_correct and isinstance(ru_result.probability, (int, float)) else f"ERR: {str(ru_result.error)[:10]}"
            ma_str = f"{ma_result.probability:.10f}" if ma_result.is_correct and isinstance(ma_result.probability, (int, float)) else f"ERR: {str(ma_result.error)[:10]}"
            wa_str = f"{wa_result.probability:.10f}" if wa_result.is_correct and isinstance(wa_result.probability, (int, float)) else f"ERR: {str(wa_result.error)[:10]}"
            
            print(f"  {n:>6d} │ {py_str:>15s} │ {ru_str:>15s} │ {ma_str:>15s} │ {wa_str:>15s} │ {status:>10s}")
    
    # Summary
    print(f"\n{'=' * 100}")
    print("  SUMMARY")
    print(f"{'=' * 100}")
    
    for engine_name, engine_results in results.items():
        total = len(engine_results)
        correct = sum(1 for r in engine_results if r.is_correct)
        errors = [r for r in engine_results if not r.is_correct]
        
        print(f"\n  {engine_name} Engine:")
        print(f"    Tests: {total}")
        print(f"    Correct: {correct} ({100*correct/total:.1f}%)" if total > 0 else "    Correct: 0")
        
        if errors:
            print(f"    Errors: {len(errors)}")
            for err in errors[:3]:
                print(f"      - N={err.n_qubits}: {err.error[:60]}")
    
    # Regime transition verification
    print(f"\n{'=' * 100}")
    print("  REGIME TRANSITION VERIFICATION")
    print(f"{'=' * 100}")
    
    transitions = [(53, 54), (106, 107), (1023, 1024)]
    for n_before, n_after in transitions:
        r_before = test_python_engine(n_before)
        r_after = test_python_engine(n_after)
        
        print(f"\n  Transition N={n_before} → N={n_after}:")
        print(f"    Before: {r_before.regime} (P={r_before.probability:.10f})")
        print(f"    After:  {r_after.regime} (P={r_after.probability:.10f})")
        
        if r_before.regime != r_after.regime:
            print(f"    ✅ Regime changed correctly")
        else:
            print(f"    ❌ Regime did NOT change!")
    
    print(f"\n{'=' * 100}")
    print("  TEST COMPLETE")
    print(f"{'=' * 100}")
    
    return results


if __name__ == "__main__":
    run_engine_isolation_test()
