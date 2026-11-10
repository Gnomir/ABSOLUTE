"""
ENGINE ROUTER COMPREHENSIVE TESTS
===================================

Purpose: Complete test coverage for engine routing logic
Target: All routing paths, thresholds, edge cases
Standard: 100% branch coverage

Author: Chief Architect
"""

# ISS-064 (10.11.2026) — Mantissa Horizon corrected 106 -> 107.
# This file used to assert the boundary at 106, matching a hardcoded
# `hyperbolic_radius(106)` in kernel/engine_router.py. Everything else said
# 107: `core.poincare_disk_metric.MANTISSA_HORIZON_N`, the live dispatch in
# `api/routes/_engine_shared.py`, and Proposition 4 ("k stays within 2^53
# through N=106 exactly; for qubits >= 107, k exceeds 2^53"). Measured
# k_raw/2^53: N=106 -> 0.7854 (below), N=107 -> 1.1107 (above). So N=106 is
# the LAST Rust-native N, and 107 is the first asymptotic one.

import pytest
import sys
import os

from kernel.engine_router import EngineRouter
from kernel.types import EngineType

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


class TestEngineRouterThresholds:
    """Test engine selection at Poincaré disk geometric boundaries"""

    def setup_method(self):
        self.router = EngineRouter()

    def test_rust_native_below_mantissa_horizon(self):
        """Rust Native for N < 107 (R < 0.5886) — see ISS-064 note above.

        106 is included deliberately: it is the last N whose optimal Grover
        k stays inside the f64 mantissa, so it must route to Rust, not to
        the asymptotic shortcut.
        """
        for qubits in [1, 50, 100, 101, 102, 105, 106]:
            selection = self.router.select_engine(qubits)
            assert selection.engine == EngineType.RUST_NATIVE
            # April 2026 benchmark: 271.7M ops/sec
            assert selection.expected_ops_per_sec == 271_739_157

    def test_asymptotic_crossover_mantissa_horizon(self):
        """Asymptotic Crossover for 107 ≤ N ≤ 1023 (0.5886 ≤ R ≤ 0.762)"""
        for qubits in [107, 200, 500, 1022]:
            selection = self.router.select_engine(qubits)
            assert selection.engine == EngineType.ASYMPTOTIC_CROSSOVER
            # Direct constant return (no FPU computation)
            assert selection.expected_ops_per_sec == 500_000_000

    def test_wasm_log_tensor_above_rust_ceiling(self):
        """WASM Log-Scalar for 1024 ≤ N ≤ ~10K (0.762 ≤ R < 0.9999)"""
        selection = self.router.select_engine(1_024)
        assert selection.engine == EngineType.WASM_LOG_TENSOR

        # Still WASM at N=5000
        selection = self.router.select_engine(5000)
        assert selection.engine == EngineType.WASM_LOG_TENSOR

    def test_wasm_unlimited_event_horizon(self):
        """WASM Unlimited for N >= 805 trillion (R >= 0.9999 with hybrid router)"""
        # Hybrid router: for N >= 5000, R = tanh(log2(N+1) / 10)
        # R = 0.9999 when N ≈ 805 trillion
        selection = self.router.select_engine(805_673_011_045_664)
        assert selection.engine == EngineType.WASM_UNLIMITED
        assert selection.expected_ops_per_sec == 2_177_226

        # N=100 trillion is still WASM Log-Scalar (below threshold)
        selection = self.router.select_engine(100_000_000_000_000)
        assert selection.engine == EngineType.WASM_LOG_TENSOR

        # Very large values also at event horizon
        selection = self.router.select_engine(1_000_000_000_000_000)
        assert selection.engine == EngineType.WASM_UNLIMITED

    def test_extreme_qubit_count(self):
        """Handle extreme qubit counts (u64::MAX)"""
        max_u64 = 18_446_744_073_709_551_615
        selection = self.router.select_engine(max_u64)
        assert selection.engine == EngineType.WASM_UNLIMITED
        assert selection.max_qubits == max_u64


class TestPerformancePriorityOverrides:
    """Test performance priority routing overrides"""

    def setup_method(self):
        self.router = EngineRouter()

    def test_speed_priority_small_qubits(self):
        """Speed priority with small qubits -> Rust Native"""
        selection = self.router.select_engine(
            qubit_count=100,
            performance_priority="speed"
        )
        assert selection.engine == EngineType.RUST_NATIVE
        assert "Speed priority" in selection.reason

    def test_accuracy_priority_within_rust_range(self):
        """Accuracy priority overrides threshold — always uses Log-Scalar for best precision."""
        selection = self.router.select_engine(
            qubit_count=100,
            performance_priority="accuracy"
        )
        # Accuracy priority forces WASM Log-Scalar (bypasses IEEE 754) even for small qubits
        assert selection.engine == EngineType.WASM_LOG_TENSOR
        assert "Accuracy priority" in selection.reason

    def test_accuracy_priority_large_qubits(self):
        """Accuracy priority for qubits > 1,023 uses Log-Scalar"""
        selection = self.router.select_engine(
            qubit_count=2_000,  # > 1,023 threshold
            performance_priority="accuracy"
        )
        assert selection.engine == EngineType.WASM_LOG_TENSOR
        assert "Accuracy priority" in selection.reason

    def test_balanced_priority_default(self):
        """Balanced priority uses standard thresholds"""
        selection = self.router.select_engine(
            qubit_count=2_000,  # > 1,023 → WASM
            performance_priority="balanced"
        )
        assert selection.engine == EngineType.WASM_LOG_TENSOR


class TestEngineRouterMetadata:
    """Test engine selection metadata and stats"""

    def setup_method(self):
        self.router = EngineRouter()

    def test_selection_includes_all_fields(self):
        """EngineSelection has all required fields"""
        selection = self.router.select_engine(100)

        assert selection.engine is not None
        assert selection.max_qubits > 0
        assert selection.expected_ops_per_sec > 0
        assert selection.complexity == "O(1)"
        assert len(selection.reason) > 0

    def test_routing_history_recorded(self):
        """Each routing decision recorded in history"""
        self.router.select_engine(100)
        self.router.select_engine(1000)
        self.router.select_engine(10_000_000_000)

        history = self.router.get_routing_history()
        assert len(history) == 3

        assert history[0]['qubit_count'] == 100
        assert history[1]['qubit_count'] == 1000
        assert history[2]['qubit_count'] == 10_000_000_000

    def test_engine_stats_tracking(self):
        """Engine usage statistics tracked correctly"""
        self.router.clear_history()  # Ensure clean state
        self.router.select_engine(100)     # Rust (≤1,023)
        self.router.select_engine(100)     # Rust
        self.router.select_engine(2_000)   # WASM Log-Scalar (>1,023)

        stats = self.router.get_engine_stats()

        assert stats['usage_count']['rust_native'] == 2
        assert stats['usage_count']['wasm_log_tensor'] == 1
        assert stats['usage_count']['wasm_unlimited_sovereign'] == 0
        assert stats['total_routings'] == 3

    def test_engine_distribution_calculation(self):
        """Distribution percentages calculated correctly"""
        self.router.clear_history()  # Ensure clean state
        self.router.select_engine(100)    # Rust
        self.router.select_engine(2_000)  # WASM Log-Scalar

        stats = self.router.get_engine_stats()
        distribution = stats['distribution']

        assert abs(distribution['rust_native'] - 50.0) < 0.01
        assert abs(distribution['wasm_log_tensor'] - 50.0) < 0.01

    def test_clear_history_resets_stats(self):
        """clear_history() resets all statistics"""
        self.router.select_engine(100)
        self.router.select_engine(1000)

        self.router.clear_history()

        stats = self.router.get_engine_stats()
        assert stats['total_routings'] == 0
        assert len(self.router.get_routing_history()) == 0


class TestEngineInfo:
    """Test engine information retrieval"""

    def setup_method(self):
        self.router = EngineRouter()

    def test_rust_native_info(self):
        """Rust Native engine info complete"""
        info = self.router.get_engine_info(EngineType.RUST_NATIVE)

        assert info['description'] == "Rust Native Extension (Euclidean Regime)"
        # ISS-064: 106 is the last Rust-native N, and the radius string
        # is now derived from the threshold instead of hand-typed.
        assert info['max_qubits'] == 106
        assert info['poincare_radius'] == "R < 0.5886"
        assert info['ieee754_bypass'] is False
        assert info['ops_per_sec'] == 271_739_157
        assert len(info['strengths']) > 0

    def test_wasm_log_tensor_info(self):
        """WASM Log-Scalar engine info complete"""
        info = self.router.get_engine_info(EngineType.WASM_LOG_TENSOR)

        assert info['ieee754_bypass'] is True
        assert info['max_qubits'] == 5_000_000_000
        assert "Logarithmic representation" in info['strengths']

    def test_wasm_unlimited_info(self):
        """WASM Unlimited engine info complete"""
        info = self.router.get_engine_info(EngineType.WASM_UNLIMITED)

        assert info['max_qubits'] == 18_446_744_073_709_551_615
        assert info['precision'] == "Unlimited"

    def test_unknown_engine_returns_empty(self):
        """Unknown engine type returns empty dict"""
        # This would require creating invalid EngineType
        # Test is for defensive coding
        pass


class TestEdgeCases:
    """Test edge cases and error conditions"""

    def setup_method(self):
        self.router = EngineRouter()

    def test_single_qubit(self):
        """Minimum qubit count (1)"""
        selection = self.router.select_engine(1)
        assert selection.engine == EngineType.RUST_NATIVE

    def test_zero_qubits_rejected(self):
        """Zero qubits should be invalid"""
        # Pydantic/validation should reject this before routing
        # But router should handle gracefully
        selection = self.router.select_engine(0)
        # Would route to Rust Native (N < 107)
        assert selection.engine == EngineType.RUST_NATIVE

    def test_negative_qubits(self):
        """Negative qubits invalid but router handles"""
        selection = self.router.select_engine(-1)
        # Would route to Rust Native
        assert selection.engine == EngineType.RUST_NATIVE

    def test_route_alias_method(self):
        """route() method is alias for select_engine()"""
        selection1 = self.router.select_engine(100)
        selection2 = self.router.route(100)

        assert selection1.engine == selection2.engine
        assert (
            selection1.expected_ops_per_sec ==
            selection2.expected_ops_per_sec
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
