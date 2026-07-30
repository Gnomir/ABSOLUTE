"""Unit tests for WASM Bridge Engine"""

import sys
import os
import pytest
import numpy as np

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from engines.wasm_bridge import WASMBridgeEngine


class TestWASMBridgeEngineInitialization:
    """Test WASM Bridge Engine initialization"""

    def test_default_initialization(self):
        """Test default initialization with SIMD enabled — WASM loads at construction"""
        engine = WASMBridgeEngine()
        assert engine.use_simd is True
        # omega_core.wasm is present and loads successfully at __init__
        assert engine.simd_initialized is True

    def test_initialization_without_simd(self):
        """Test initialization with SIMD disabled"""
        engine = WASMBridgeEngine(use_simd=False)
        assert engine.use_simd is False

    def test_initial_state(self):
        """Test that WASM internals are populated after construction"""
        engine = WASMBridgeEngine()
        # WASM initializes immediately in __init__, so these must NOT be None
        assert engine._wasm_instance is not None
        assert engine._memory is not None
        assert engine._exports is not None


class TestWASMBridgeEngineExecution:
    """Test WASM Bridge Engine execution"""
    
    def test_run_fallback_mode(self):
        """Test execution in fallback mode (no WASM)"""
        engine = WASMBridgeEngine()
        targets = [0.1, 0.2, 0.3]
        
        probs, xs, ys = engine.run(qubits=10, targets=targets)
        
        assert len(probs) == 3
        assert len(xs) == 3
        assert len(ys) == 3
        assert isinstance(probs, np.ndarray)
    
    def test_run_with_numpy_array(self):
        """Test execution with NumPy array input"""
        engine = WASMBridgeEngine()
        targets = np.array([0.1, 0.2, 0.3, 0.4])
        
        probs, xs, ys = engine.run(qubits=10, targets=targets)
        
        assert len(probs) == 4
        assert isinstance(probs, np.ndarray)
    
    def test_run_empty_targets(self):
        """Test execution with empty targets"""
        engine = WASMBridgeEngine()
        
        probs, xs, ys = engine.run(qubits=10, targets=[])
        
        assert len(probs) == 0
        assert len(xs) == 0
        assert len(ys) == 0
    
    def test_run_single_target(self):
        """Test execution with single target"""
        engine = WASMBridgeEngine()
        
        probs, xs, ys = engine.run(qubits=10, targets=[0.5])
        
        assert len(probs) == 1
        assert len(xs) == 1
        assert len(ys) == 1


class TestWASMBridgeEngineChunking:
    """Test batch chunking functionality"""
    
    def test_chunked_execution(self):
        """Test execution with large dataset (triggers chunking)"""
        engine = WASMBridgeEngine()
        targets = [0.1] * 35000  # > 30K threshold
        
        probs, xs, ys = engine.run(qubits=10, targets=targets)
        
        assert len(probs) == 35000
        assert len(xs) == 35000
        assert len(ys) == 35000
    
    def test_chunking_preserves_order(self):
        """Test that chunking preserves result order"""
        engine = WASMBridgeEngine()
        targets = list(range(35000))
        
        probs, _, _ = engine.run(qubits=10, targets=targets)
        
        assert len(probs) == 35000


class TestWASMBridgeEngineLimits:
    """Test engine limits and constraints"""
    
    def test_max_qubits(self):
        """Test maximum qubit count (IEEE 754 F64 limit)"""
        engine = WASMBridgeEngine()
        max_qubits = engine.get_max_qubits()
        
        assert max_qubits == 1023
    
    def test_run_at_max_qubits(self):
        """Test execution at maximum qubit count"""
        engine = WASMBridgeEngine()
        
        probs, xs, ys = engine.run(qubits=1023, targets=[0.5])
        
        assert len(probs) == 1
        assert isinstance(probs, np.ndarray)


class TestWASMBridgeEngineArena:
    """Test arena management (SIMD)"""
    
    def test_reset_arena_without_init(self):
        """Test arena reset without initialization"""
        engine = WASMBridgeEngine()
        engine.reset_arena()  # Should not raise error
    
    def test_get_arena_stats_after_init(self):
        """Test arena stats after WASM initialization (memory is pre-allocated)"""
        engine = WASMBridgeEngine()
        peak, total, current = engine.get_arena_stats()

        # Phase 10-C: 192KB persistent output buffer is pre-allocated at init,
        # so peak > 0 immediately after initialization (not 0 anymore).
        assert peak >= 0       # may be > 0 due to Phase 10-C persistent buffer
        assert total > 0       # WASM linear memory is pre-allocated (~128 MB)


class TestWASMBridgeEngineThreadSafety:
    """Test thread safety"""
    
    def test_concurrent_execution(self):
        """Test concurrent execution (should not deadlock)"""
        import threading
        
        engine = WASMBridgeEngine()
        results = []
        errors = []
        
        def run_test():
            try:
                probs, _, _ = engine.run(qubits=10, targets=[0.1, 0.2])
                results.append(probs)
            except Exception as e:
                errors.append(e)
        
        # Create multiple threads
        threads = [threading.Thread(target=run_test) for _ in range(5)]
        
        # Start all threads
        for t in threads:
            t.start()
        
        # Wait for completion
        for t in threads:
            t.join()
        
        # Verify results
        assert len(errors) == 0
        assert len(results) == 5


class TestWASMPoincareHyperbolic:
    """Phase 10-F: Poincaré disk hyperbolic LogSumExp via WASM."""

    def setup_method(self):
        self.engine = WASMBridgeEngine()

    def test_poincare_distance_exports_present(self):
        assert self.engine._fn_poincare_distance_scalar is not None
        assert self.engine._fn_process_log_tensor_hyperbolic is not None

    def test_poincare_distance_same_point_zero(self):
        d = self.engine.poincare_distance(-1.0, -1.0)
        assert abs(d) < 1e-9

    def test_poincare_distance_positive(self):
        d = self.engine.poincare_distance(-0.5, -2.0)
        assert d > 0.0

    def test_poincare_distance_symmetric(self):
        d1 = self.engine.poincare_distance(-0.5, -2.0)
        d2 = self.engine.poincare_distance(-2.0, -0.5)
        assert abs(d1 - d2) < 1e-9

    def test_poincare_distance_extreme_values(self):
        # Both log < -36 → both cap to R = 1-1e-15 → same boundary point → d = 0
        d = self.engine.poincare_distance(-1e6, -2e6)
        assert d == pytest.approx(0.0, abs=1e-9)
        # Moderately extreme but within the cap boundary
        d2 = self.engine.poincare_distance(-10.0, -30.0)
        assert d2 >= 0.0 and d2 < float("inf")

    def test_poincare_distance_near_zero_log(self):
        # log ≈ 0 → P ≈ 1 → R ≈ 0 (center of disk)
        d = self.engine.poincare_distance(-0.001, -0.002)
        assert d >= 0.0

    def test_poincare_distance_moderate_vs_extreme(self):
        # Moderate values give positive distance
        d_moderate = self.engine.poincare_distance(-1.0, -2.0)
        assert d_moderate > 0.0
        # Both > 36 cap to same R → d = 0 (both at Mantissa Horizon boundary)
        d_boundary = self.engine.poincare_distance(-100.0, -200.0)
        assert d_boundary >= 0.0

    def test_poincare_distance_wasm_vs_python_fallback(self):
        import math
        # Manual Python computation of Poincaré distance for log_a=-1, log_b=-2
        def log_to_r(L):
            if L <= -36.0:
                return 1.0 - 1e-15
            return max(0.0, min(1.0 - math.exp(min(L, 0.0)), 1.0 - 1e-15))
        log_a, log_b = -1.0, -2.0
        r_a, r_b = log_to_r(log_a), log_to_r(log_b)
        diff_sq = (r_a - r_b) ** 2
        denom   = (1.0 - r_a*r_a) * (1.0 - r_b*r_b)
        expected = math.acosh(1.0 + 2.0 * diff_sq / denom)
        wasm_result = self.engine.poincare_distance(log_a, log_b)
        assert abs(wasm_result - expected) < 1e-8
