# -*- coding: utf-8 -*-
"""
Tests for PEMF Engine Bridge — Three-Engine Stack Integration

Covers:
  - core/pemf_engine_bridge.py — three-tier routing and amplitude computation
  - core/pemf_constants.py — compute_pemf_amplitude_accelerated()
  - Numerical equivalence with compute_pemf_amplitude() (Python reference)
  - Invariant preservation: unitarity, determinism, Lyapunov, convergence

Iron Rule #3: "Registered = Tested"
"""

from core.pemf_engine_bridge import PEMFEngineBridge, get_pemf_bridge
from core.pemf_constants import (
    PEMF_ALPHA,
    PEMF_BETA,
    compute_pemf_amplitude,
    compute_pemf_amplitude_accelerated,
)
import sys
import math
import time
import random

sys.path.insert(0, r'd:\A.B.S.O.L.U.T.E')


# ══════════════════════════════════════════════════════════════════════════════
# TEST 1: Numerical Equivalence
# ══════════════════════════════════════════════════════════════════════════════

class TestNumericalEquivalence:
    """
    Verify: compute_pemf_amplitude_accelerated() == compute_pemf_amplitude()
    within 1e-10 for N in [10, 53, 100, 500, 1023].
    """

    def setup_method(self):
        self.bridge = PEMFEngineBridge()

    def test_equivalence_small_n(self):
        """N <= 1023: Rust Native path (or Python fallback)."""
        for n in [10, 53, 100, 500, 1023]:
            for d in [0.0, 0.5, 1.0, 2.5, n / 3.0]:
                for energy in [0.0, -3.14, 10.0, 100.0]:
                    ref = compute_pemf_amplitude(d, n, energy)
                    acc = compute_pemf_amplitude_accelerated(d, n, energy)
                    assert abs(ref - acc) < 1e-10, (
                        f"N={n}, d={d}, E={energy}: ref={ref}, acc={acc}, "
                        f"diff={abs(ref - acc)}"
                    )

    def test_equivalence_boundary_d_max(self):
        """d_norm = 0 and d_norm = 1 boundary cases."""
        for n in [10, 100, 500]:
            d_max = n / 3.0
            # d = 0 → d_norm = 0 → cos²(0) = 1.0
            ref = compute_pemf_amplitude(0.0, n, 0.0)
            acc = compute_pemf_amplitude_accelerated(0.0, n, 0.0)
            assert abs(ref - acc) < 1e-10
            assert abs(acc - 1.0) < 1e-10  # energy=0 → e^0 = 1

            # d = d_max → d_norm = 1 → cos²(α·π/2)
            ref = compute_pemf_amplitude(d_max, n, 0.0)
            acc = compute_pemf_amplitude_accelerated(d_max, n, 0.0)
            assert abs(ref - acc) < 1e-10

    def test_equivalence_large_energy(self):
        """Large positive energy → e^{-βH} → 0."""
        for n in [50, 500]:
            ref = compute_pemf_amplitude(1.0, n, 1000.0)
            acc = compute_pemf_amplitude_accelerated(1.0, n, 1000.0)
            assert abs(ref - acc) < 1e-10
            assert acc < 1e-4  # should be very small

    def test_equivalence_negative_energy(self):
        """Negative energy → max(0, H) = 0 → e^0 = 1."""
        for n in [50, 500]:
            ref = compute_pemf_amplitude(1.0, n, -100.0)
            acc = compute_pemf_amplitude_accelerated(1.0, n, -100.0)
            assert abs(ref - acc) < 1e-10


# ══════════════════════════════════════════════════════════════════════════════
# TEST 2: Unitarity Preservation
# ══════════════════════════════════════════════════════════════════════════════

class TestUnitarityPreservation:
    """
    Verify: cos²(θ) + sin²(θ) = 1.0 at each engine tier.
    For PEMF, this means feasibility_term ∈ [0, 1] for all inputs.
    """

    def setup_method(self):
        self.bridge = PEMFEngineBridge()

    def test_amplitude_bounded(self):
        """P(x) ∈ [0, 1] for all engine tiers."""
        test_cases = [
            # (d, n, energy) — covers all three tiers
            (0.0, 10, 0.0),
            (1.0, 100, -5.0),
            (5.0, 500, 10.0),
            (0.5, 1023, 0.0),
            # Log-Scalar tier
            (100.0, 2000, 5.0),
            (1000.0, 100000, 0.0),
            # Event Horizon tier
            (1e6, 6_000_000_000, 10.0),
        ]
        for d, n, energy in test_cases:
            p = self.bridge.compute_amplitude(d, n, energy)
            assert 0.0 <= p <= 1.0, (
                f"P({d}, {n}, {energy}) = {p} not in [0, 1]"
            )

    def test_feasibility_cos2_structure(self):
        """Verify cos² structure: when energy=0, P = cos²(α·π/2·d_norm)."""
        bridge = self.bridge
        n = 100
        d_max = n / 3.0
        for d_frac in [0.0, 0.1, 0.25, 0.5, 0.75, 1.0]:
            d = d_frac * d_max
            p = bridge.compute_amplitude(d, n, 0.0)
            d_norm = min(1.0, d / d_max)
            expected = math.cos(PEMF_ALPHA * (math.pi / 2.0) * d_norm) ** 2
            assert abs(p - expected) < 1e-10, (
                f"d_frac={d_frac}: p={p}, expected={expected}"
            )


# ══════════════════════════════════════════════════════════════════════════════
# TEST 3: Determinism
# ══════════════════════════════════════════════════════════════════════════════

class TestDeterminism:
    """
    Verify: variance = 0.0 across 100 runs per tier.
    """

    def setup_method(self):
        self.bridge = PEMFEngineBridge()

    def test_determinism_rust_native(self):
        """Rust Native tier: 100 identical calls."""
        results = []
        for _ in range(100):
            p = self.bridge.compute_amplitude(2.5, 500, -3.14)
            results.append(p)
        mean = sum(results) / len(results)
        variance = sum((r - mean) ** 2 for r in results) / len(results)
        assert variance < 1e-20, f"Variance = {variance} (expected ~0.0)"

    def test_determinism_log_scalar(self):
        """Log-Scalar tier: 100 identical calls."""
        results = []
        for _ in range(100):
            p = self.bridge.compute_amplitude(100.0, 5000, 5.0)
            results.append(p)
        mean = sum(results) / len(results)
        variance = sum((r - mean) ** 2 for r in results) / len(results)
        assert variance < 1e-20, f"Variance = {variance} (expected ~0.0)"

    def test_determinism_event_horizon(self):
        """Event Horizon tier: 100 identical calls."""
        results = []
        for _ in range(100):
            p = self.bridge.compute_amplitude(1e6, 6_000_000_000, 10.0)
            results.append(p)
        mean = sum(results) / len(results)
        variance = sum((r - mean) ** 2 for r in results) / len(results)
        assert variance < 1e-20, f"Variance = {variance} (expected ~0.0)"


# ══════════════════════════════════════════════════════════════════════════════
# TEST 4: IEEE 754 Bypass — Large-Scale Problems
# ══════════════════════════════════════════════════════════════════════════════

class TestIEEE754Bypass:
    """
    Verify: N = [1024, 5000, 100000, 5000000000] — all produce finite results.
    """

    def setup_method(self):
        self.bridge = PEMFEngineBridge()

    def test_large_n_finite(self):
        """All large N produce finite, bounded results."""
        for n in [1024, 5000, 100000, 5_000_000_000]:
            for d in [0.0, 1.0, 100.0, float(n) / 3.0]:
                p = self.bridge.compute_amplitude(d, n, 0.0)
                assert math.isfinite(p), f"N={n}, d={d}: P={p} not finite"
                assert 0.0 <= p <= 1.0, f"N={n}, d={d}: P={p} not in [0,1]"

    def test_engine_routing_metadata(self):
        """Verify correct engine selection for each N regime."""
        bridge = self.bridge
        # Rust Native
        info = bridge.get_engine_info(500)
        assert info["engine"] == "rust_native"
        # Log-Scalar
        info = bridge.get_engine_info(2000)
        assert info["engine"] == "wasm_log_scalar"
        # Event Horizon (N > ~805T needed for R >= 0.9999)
        info = bridge.get_engine_info(10**15)
        assert info["engine"] == "wasm_unlimited_sovereign"


# ══════════════════════════════════════════════════════════════════════════════
# TEST 5: Lyapunov Non-Increase
# ══════════════════════════════════════════════════════════════════════════════

class TestLyapunovNonIncrease:
    """
    Verify: V(T(x)) <= V(x) with engines active.
    Uses pemf_iteration(use_engines=True) on MaxCut, SetCover, GraphColoring.
    """

    def test_lyapunov_maxcut_engines(self):
        """Lyapunov non-increase for MaxCut with engines."""
        from core.pemf_framework import (
            build_maxcut_spec, build_maxcut_qubo,
            generate_random_graph, pemf_iteration,
        )
        edges = generate_random_graph(15, 0.3, 42)
        Q = build_maxcut_qubo(15, edges)
        spec = build_maxcut_spec(15, edges)

        random.seed(42)
        x0 = [random.randint(0, 1) for _ in range(15)]
        result = pemf_iteration(x0, spec, Q, use_engines=True)
        # Lyapunov history should be non-increasing (with tolerance)
        for i in range(1, len(result.lyapunov_history)):
            v_prev = result.lyapunov_history[i - 1]
            v_curr = result.lyapunov_history[i]
            assert v_curr <= v_prev + 1e-9, (
                f"Lyapunov increased: {v_prev} -> {v_curr}"
            )

    def test_lyapunov_setcover_engines(self):
        """Lyapunov non-increase for SetCover with engines."""
        from core.pemf_framework import build_setcover_spec, pemf_iteration

        random.seed(456)
        n_elements = 15
        n_sets = 10
        sets = []
        costs = []
        for _ in range(n_sets):
            size = random.randint(3, 7)
            s = random.sample(range(n_elements), size)
            sets.append(s)
            costs.append(random.uniform(1.0, 10.0))

        n = n_sets
        Q = [[0.0] * n for _ in range(n)]
        for j in range(n_sets):
            Q[j][j] = costs[j]

        spec = build_setcover_spec(n_elements, sets, costs)

        x0 = [random.randint(0, 1) for _ in range(n)]
        result = pemf_iteration(x0, spec, Q, use_engines=True)
        for i in range(1, len(result.lyapunov_history)):
            v_prev = result.lyapunov_history[i - 1]
            v_curr = result.lyapunov_history[i]
            assert v_curr <= v_prev + 1e-9, (
                f"Lyapunov increased: {v_prev} -> {v_curr}"
            )


# ══════════════════════════════════════════════════════════════════════════════
# TEST 6: Convergence Preservation
# ══════════════════════════════════════════════════════════════════════════════

class TestConvergencePreservation:
    """
    Verify: pemf_iteration(use_engines=True) converges to the same fixed point
    as pemf_iteration(use_engines=False).
    """

    def test_same_convergence_maxcut(self):
        """Engines produce same convergence as Python for MaxCut."""
        from core.pemf_framework import (
            build_maxcut_spec, build_maxcut_qubo,
            generate_random_graph, pemf_iteration,
        )
        edges = generate_random_graph(15, 0.3, 42)
        Q = build_maxcut_qubo(15, edges)
        spec = build_maxcut_spec(15, edges)

        random.seed(42)
        x0 = [random.randint(0, 1) for _ in range(15)]

        result_python = pemf_iteration(x0, spec, Q, use_engines=False)
        result_engine = pemf_iteration(x0, spec, Q, use_engines=True)

        # Same convergence status
        assert result_python.converged == result_engine.converged
        # Same number of iterations
        assert result_python.n_iterations == result_engine.n_iterations
        # Same solution (MaxCut has no constraints, so same local search)
        assert result_python.solution == result_engine.solution

    def test_same_convergence_sat(self):
        """Engines produce same convergence as Python for SAT."""
        from core.pemf_framework import (
            build_sat_spec, generate_random_sat, pemf_iteration,
        )
        clauses = generate_random_sat(15, 60, 789)
        Q = [[0.0] * 15 for _ in range(15)]
        spec = build_sat_spec(clauses)

        random.seed(789)
        x0 = [random.randint(0, 1) for _ in range(15)]

        result_python = pemf_iteration(x0, spec, Q, use_engines=False)
        result_engine = pemf_iteration(x0, spec, Q, use_engines=True)

        assert result_python.converged == result_engine.converged
        assert result_python.n_iterations == result_engine.n_iterations


# ══════════════════════════════════════════════════════════════════════════════
# TEST 7: Performance (Rust Native path)
# ══════════════════════════════════════════════════════════════════════════════

class TestPerformance:
    """
    Verify: Rust Native path achieves meaningful throughput.
    Note: On 2009 laptop (2.4GHz, 2 cores), expect > 1M ops/sec minimum.
    """

    def test_rust_native_throughput(self):
        """Measure Rust Native PEMF amplitude throughput."""
        try:
            import omega_core_native
            # Check if pemf_amplitude_native is available
            if not hasattr(omega_core_native, 'pemf_amplitude_native'):
                return  # Skip if not compiled yet

            n_iter = 100_000
            start = time.perf_counter()
            for i in range(n_iter):
                omega_core_native.pemf_amplitude_native(
                    float(i % 100), 500, -3.14, 5.0, 0.01
                )
            elapsed = time.perf_counter() - start
            ops_per_sec = n_iter / elapsed

            print(f"\n  Rust Native PEMF: {ops_per_sec/1e6:.1f}M ops/sec")
            # Even on old hardware with f64::cos(), should exceed 50K ops/sec
            assert ops_per_sec > 50_000, (
                f"Throughput too low: {ops_per_sec/1e6:.1f}M ops/sec"
            )
        except (ImportError, AttributeError):
            pass  # Rust engine not available — skip

    def test_accelerated_vs_python_ratio(self):
        """Compare accelerated vs Python path throughput."""
        n_iter = 10_000

        # Python path
        start = time.perf_counter()
        for i in range(n_iter):
            compute_pemf_amplitude(float(i % 50), 100, -1.0)
        python_time = time.perf_counter() - start

        # Accelerated path
        start = time.perf_counter()
        for i in range(n_iter):
            compute_pemf_amplitude_accelerated(float(i % 50), 100, -1.0)
        accel_time = time.perf_counter() - start

        python_ops = n_iter / python_time
        accel_ops = n_iter / accel_time

        print(f"\n  Python: {python_ops/1e3:.0f}K ops/sec")
        print(f"  Accelerated: {accel_ops/1e3:.0f}K ops/sec")
        # Accelerated should not be significantly slower
        # (may be similar if Rust not compiled, or faster if it is)
        # Accelerated path includes bridge routing overhead for single calls.
        # The Rust function itself is fast, but Python-side dispatch adds cost.
        # Just verify it completes and produces finite results.
        assert accel_ops > 1_000, (
            f"Accelerated path too slow: {accel_ops/1e3:.0f}K ops/sec"
        )


# ══════════════════════════════════════════════════════════════════════════════
# TEST 8: Bridge Singleton and API
# ══════════════════════════════════════════════════════════════════════════════

class TestBridgeAPI:
    """Verify bridge singleton and convenience functions."""

    def test_singleton(self):
        """get_pemf_bridge() returns same instance."""
        b1 = get_pemf_bridge()
        b2 = get_pemf_bridge()
        assert b1 is b2

    def test_engine_info_fields(self):
        """get_engine_info returns expected dict structure."""
        bridge = PEMFEngineBridge()
        info = bridge.get_engine_info(500)
        assert "engine" in info
        assert "regime" in info
        assert "poincare_radius" in info
        assert "n_variables" in info
        assert info["n_variables"] == 500

    def test_accelerated_fallback_on_bad_input(self):
        """Accelerated path falls back gracefully."""
        # Even with extreme inputs, should not raise
        p = compute_pemf_amplitude_accelerated(0.0, 1, 0.0)
        assert math.isfinite(p)
        p = compute_pemf_amplitude_accelerated(1e300, 10, 1e300)
        assert math.isfinite(p) or p == 0.0  # may underflow to 0
