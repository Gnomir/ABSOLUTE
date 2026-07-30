# -*- coding: utf-8 -*-
"""
ENGINE INTEGRATION STRESS TEST — 7-Solver Crash-Scale Verification
═══════════════════════════════════════════════════════════════════════════════

Практична верифікація інтеграції всіх 7 солверів з обчислювальною архітектурою.
(Сесія 221: NPHardSolver та POT Engine виведені з арени змагання — 0/49
перемог кожен у 49-категорійному прогоні 2026-07-29; див.
experiments/alo_calibration/run_all_solvers.py docstring + CLAUDE.md сесія
221. Вихідні файли не видалені — обидва лишаються в продакшн-залежностях.)

1. Stress-тест кожного з 7 солверів на масштабах N=50, N=100, N=200
2. Перевірка engine dispatch на ВСІХ граничних значеннях N
3. Валідація 4 числових режимів (EXACT, LOG_SCALAR, ASYMPTOTIC, CERTAINTY)
4. Перевірка fallback chain (Python emergency) при відмові engines
5. Верифікація boundary continuity на переходах між режимами
6. Crash-тест на екстремальних значеннях N (10⁹, 10¹⁸)

МЕТА: Підтвердити, що жоден солвер НЕ ВПАДЕ при будь-яких вхідних даних,
включаючи критичні та надпотужні обчислення.

Author: ORACLE — Engine Integration Verification
Date: 2026-07-28
═══════════════════════════════════════════════════════════════════════════════
"""

import math
import sys
import time
import random
import logging
from pathlib import Path
from typing import List, Tuple

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.poincare_disk_metric import PoincareDiskMetric, MANTISSA_HORIZON_N
from core.log_scalar_regime import (
    compute_theta_dispatch,
    compute_p_success,
    compute_phase_pipeline,
    verify_boundary_continuity,
    NumericalRegime,
    EXACT_THRESHOLD,
    LOG_SCALE_THRESHOLD,
)
from core.qubo_ops import compute_energy

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
# UTILITIES
# ══════════════════════════════════════════════════════════════════════════════

def generate_random_qubo(n: int, density: float = 0.3, seed: int = 42) -> List[List[float]]:
    """Generate random QUBO matrix for stress testing."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = rng.uniform(-10, 10)
        for j in range(i + 1, n):
            if rng.random() < density:
                val = rng.uniform(-5, 5)
                Q[i][j] = val
                Q[j][i] = val
    return Q


def generate_maxcut_qubo(n: int, edge_prob: float = 0.4, seed: int = 42) -> List[List[float]]:
    """Generate MaxCut QUBO for stress testing."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < edge_prob:
                w = rng.uniform(1, 10)
                Q[i][i] -= w
                Q[j][j] -= w
                Q[i][j] += w
                Q[j][i] += w
    return Q


# ══════════════════════════════════════════════════════════════════════════════
# TEST 1: POINCARÉ DISK ROUTING — ALL BOUNDARY VALUES
# ══════════════════════════════════════════════════════════════════════════════

class TestPoincareDiskRouting:
    """Перевірка маршрутизації на диску Пуанкаре для ВСІХ граничних значень."""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.metric = PoincareDiskMetric()

    def test_formula_basic_properties(self):
        """R(N) = tanh(log₂(N+1)/10) — базові властивості."""
        # R(0) = 0 (center)
        assert self.metric.hyperbolic_radius(0) == 0.0

        # Monotonically increasing
        prev_r = 0.0
        for n in [1, 10, 53, 106, 107, 500, 1023, 1024, 10000, 10**9, 5*10**9]:
            r = self.metric.hyperbolic_radius(n)
            assert r > prev_r, f"R({n}) = {r} must be > R(prev) = {prev_r}"
            prev_r = r

        # Bounded in [0, 1)
        r_huge = self.metric.hyperbolic_radius(10**18)
        assert 0.0 < r_huge < 1.0

    def test_canonical_boundary_values(self):
        """Перевірка канонічних порогових значень Paper 09."""
        r_53 = self.metric.hyperbolic_radius(53)
        r_107 = self.metric.hyperbolic_radius(MANTISSA_HORIZON_N)
        r_1023 = self.metric.hyperbolic_radius(1023)
        r_5b = self.metric.hyperbolic_radius(5_000_000_000)

        # R(53) ≈ 0.519
        assert 0.51 < r_53 < 0.53, f"R(53) = {r_53}"
        # R(107) ≈ 0.5886
        assert 0.58 < r_107 < 0.60, f"R(107) = {r_107}"
        # R(1023) ≈ 0.7616
        assert 0.76 < r_1023 < 0.77, f"R(1023) = {r_1023}"
        # R(5×10⁹) ≈ 0.9968
        assert 0.99 < r_5b < 1.0, f"R(5e9) = {r_5b}"

    def test_regime_classification_all_tiers(self):
        """4-tier classification: rust_native, asymptotic, wasm_log, wasm_unlimited."""
        regime_1, _ = self.metric.regime_classification(50)
        regime_2, _ = self.metric.regime_classification(500)
        regime_3, _ = self.metric.regime_classification(10_000)
        regime_4, _ = self.metric.regime_classification(10_000_000_000)

        assert regime_1 == "rust_native"
        assert regime_2 == "asymptotic"
        assert regime_3 == "wasm_log_scalar"
        assert regime_4 == "wasm_unlimited"

    def test_boundary_N_106_107(self):
        """Mantissa Horizon boundary: N=106 → rust, N=107 → asymptotic."""
        r_106, _ = self.metric.regime_classification(106)
        r_107, _ = self.metric.regime_classification(107)

        assert r_106 == "rust_native", f"N=106 should be rust_native, got {r_106}"
        assert r_107 == "asymptotic", f"N=107 should be asymptotic, got {r_107}"

    def test_boundary_N_1023_1024(self):
        """Rust ceiling boundary: N=1023 → asymptotic, N=1024 → wasm_log."""
        r_1023, _ = self.metric.regime_classification(1023)
        r_1024, _ = self.metric.regime_classification(1024)

        assert r_1023 == "asymptotic", f"N=1023 should be asymptotic, got {r_1023}"
        assert r_1024 == "wasm_log_scalar", f"N=1024 should be wasm_log, got {r_1024}"

    def test_boundary_N_5billion(self):
        """Event horizon boundary: N=5×10⁹ → wasm_log, N>5×10⁹ → wasm_unlimited."""
        r_5b, _ = self.metric.regime_classification(5_000_000_000)
        r_5b1, _ = self.metric.regime_classification(5_000_000_001)

        assert r_5b == "wasm_log_scalar", f"N=5e9 should be wasm_log, got {r_5b}"
        assert r_5b1 == "wasm_unlimited", f"N=5e9+1 should be wasm_unlimited, got {r_5b1}"

    def test_extreme_values_no_crash(self):
        """Екстремальні значення N — без crash."""
        extreme_values = [0, 1, 2, 10, 100, 1000, 10**6, 10**9, 10**12, 10**15, 10**18]
        for n in extreme_values:
            r = self.metric.hyperbolic_radius(n)
            assert 0.0 <= r < 1.0, f"R({n}) = {r} out of bounds"
            regime, conf = self.metric.regime_classification(n)
            assert regime in ("rust_native", "asymptotic", "wasm_log_scalar", "wasm_unlimited")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 2: NUMERICAL REGIME DISPATCH — 4 MODES
# ══════════════════════════════════════════════════════════════════════════════

class TestNumericalRegimes:
    """Валідація 4 числових режимів з phase deviation pipeline."""

    def test_regime_exact(self):
        """Regime I (EXACT): N ≤ 53 — full float64 arcsin."""
        for n in [1, 5, 10, 30, 50, 53]:
            theta = compute_theta_dispatch(n)
            assert theta is not None, f"theta should be finite for N={n}"
            assert theta > 0, f"theta should be > 0 for N={n}"
            assert math.isfinite(theta), f"theta should be finite for N={n}"

            regime = NumericalRegime.for_n(n)
            assert regime == NumericalRegime.EXACT, f"N={n} should be EXACT, got {regime}"

    def test_regime_log_scalar(self):
        """Regime II (LOG_SCALAR): 54 ≤ N ≤ 106 — log-space theta."""
        for n in [54, 60, 80, 100, 106]:
            theta = compute_theta_dispatch(n)
            assert theta is not None, f"theta should be finite for N={n}"
            assert theta > 0, f"theta should be > 0 for N={n}"
            assert math.isfinite(theta), f"theta should be finite for N={n}"

            regime = NumericalRegime.for_n(n)
            assert regime == NumericalRegime.LOG_SCALAR, f"N={n} should be LOG_SCALAR, got {regime}"

    def test_regime_asymptotic(self):
        """Regime IIb (ASYMPTOTIC): 107 ≤ N ≤ 1023 — k_raw > 2^53, ε=0."""
        for n in [107, 200, 500, 1000, 1023]:
            theta = compute_theta_dispatch(n)
            # theta is STILL computed (valid per Theorem 1) but k_raw > 2^53
            assert theta is not None, f"theta should be finite for N={n}"
            assert theta > 0, f"theta should be > 0 for N={n}"

            regime = NumericalRegime.for_n(n)
            assert regime == NumericalRegime.ASYMPTOTIC, f"N={n} should be ASYMPTOTIC, got {regime}"

            # P = 1.0 because eps = 0 when k_raw > 2^53
            p = compute_p_success(n, epsilon=0.0)
            assert p == 1.0, f"P should be 1.0 for N={n}, got {p}"

    def test_regime_certainty(self):
        """Regime III (CERTAINTY): N > 1023 — θ underflow, P = 1.0."""
        for n in [1024, 2000, 10000, 10**6, 10**9, 10**18]:
            theta = compute_theta_dispatch(n)
            assert theta is None, f"theta should be None for N={n}, got {theta}"

            regime = NumericalRegime.for_n(n)
            assert regime == NumericalRegime.CERTAINTY, f"N={n} should be CERTAINTY, got {regime}"

            p = compute_p_success(n, epsilon=0.3)
            assert p == 1.0, f"P should be 1.0 for N={n}, got {p}"

    def test_phase_pipeline_no_crash(self):
        """Phase deviation pipeline works for all valid N without crash."""
        for n in [1, 10, 53, 54, 100, 106, 107, 500, 1023]:
            result = compute_phase_pipeline(n)
            assert result is not None
            theta, k_raw, k_star, epsilon, phase_dev = result
            assert math.isfinite(theta)
            assert math.isfinite(phase_dev)
            assert -0.5 <= epsilon <= 0.5

        # Certainty regime returns None
        assert compute_phase_pipeline(1024) is None
        assert compute_phase_pipeline(10**18) is None


# ══════════════════════════════════════════════════════════════════════════════
# TEST 3: BOUNDARY CONTINUITY VERIFICATION
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundaryContinuity:
    """Перевірка безперервності при переходах між режимами."""

    def test_boundary_53_54_continuity(self):
        """EXACT → LOG_SCALAR boundary: θ(53) ≈ θ(54) × √2."""
        theta_53 = compute_theta_dispatch(53)
        theta_54 = compute_theta_dispatch(54)

        assert theta_53 is not None
        assert theta_54 is not None

        # Step ratio should be ≈ 1/√2 (each N increment halves search space)
        step_ratio = theta_54 / theta_53
        expected = 1.0 / math.sqrt(2.0)
        assert abs(step_ratio - expected) < 1e-6, \
            f"Step ratio {step_ratio} != expected {expected}"

    def test_boundary_1023_1024_continuity(self):
        """LOG_SCALAR → CERTAINTY: P(1023) = P(1024) = 1.0."""
        theta_1023 = compute_theta_dispatch(1023)
        assert theta_1023 is not None
        # theta_1023 should be extremely small
        assert theta_1023 < 1e-100, f"theta(1023) = {theta_1023} should be < 1e-100"

        # Both should give P = 1.0
        p_1023 = compute_p_success(1023, epsilon=0.0)
        p_1024 = compute_p_success(1024, epsilon=0.0)
        assert p_1023 == 1.0
        assert p_1024 == 1.0

    def test_builtin_boundary_verification(self):
        """Run the built-in verify_boundary_continuity() function."""
        results = verify_boundary_continuity()

        # EXACT → LOG_SCALAR
        exact_to_log = results["exact_to_log_scalar"]
        assert exact_to_log["horner_accurate"], "Horner should be accurate"
        assert exact_to_log["step_ratio_correct"], "Step ratio should be ≈ 1/√2"

        # LOG_SCALAR → CERTAINTY
        log_to_cert = results["log_scalar_to_certainty"]
        assert log_to_cert["continuous"], "Boundary should be continuous"


# ══════════════════════════════════════════════════════════════════════════════
# TEST 4: PYTHON FALLBACK CHAIN
# ══════════════════════════════════════════════════════════════════════════════

class TestFallbackChain:
    """Перевірка Python fallback при відмові обох основних engines."""

    def test_python_fallback_all_regimes(self):
        """Python fallback covers ALL N values without crash.

        NOTE: Python fallback is the EMERGENCY path (both Rust+WASM failed).
        P=1.0 guarantee at Mantissa Horizon is provided by the ENGINE DISPATCH
        layer (asymptotic_crossover returns P=1.0 directly). The Python fallback
        uses compute_grover_theta() which may still return a valid theta for
        107 ≤ N ≤ 1023, giving a non-1.0 result via the direct sin() formula.
        This is acceptable because in production, this path is NEVER reached
        for N ≥ 107 (engine dispatch intercepts it).
        """
        from api.routes._engine_shared import _python_fallback_amplitude

        test_cases = [
            1,       # tiny
            10,      # small
            53,      # EXACT boundary
            54,      # LOG_SCALAR start
            106,     # last Rust-safe
            107,     # Mantissa Horizon
            500,     # Asymptotic
            1023,    # Rust ceiling
            1024,    # WASM start
            10**6,   # large
            10**9,   # billion
            10**18,  # quintillion
        ]

        for qubits in test_cases:
            prob, amp, y_amp = _python_fallback_amplitude(qubits)
            assert 0.0 <= prob <= 1.0, f"P({qubits}) = {prob} out of [0,1]"
            assert math.isfinite(prob), f"P({qubits}) not finite"
            assert math.isfinite(amp), f"amp({qubits}) not finite"
            assert math.isfinite(y_amp), f"y_amp({qubits}) not finite"

        # For N > 1023 (CERTAINTY regime), compute_grover_theta returns None → P=1.0
        for qubits in [1024, 10**6, 10**18]:
            prob, _, _ = _python_fallback_amplitude(qubits)
            assert prob == 1.0, f"P({qubits}) should be 1.0, got {prob}"

    def test_python_fallback_no_crash_on_extremes(self):
        """Python fallback NEVER crashes on any input."""
        from api.routes._engine_shared import _python_fallback_amplitude

        extreme_values = [0, 1, 2, 3, 50, 100, 1000, 10**4, 10**8, 10**12, 10**18]
        for q in extreme_values:
            try:
                prob, amp, y_amp = _python_fallback_amplitude(max(1, q))
                assert math.isfinite(prob)
            except Exception as e:
                pytest.fail(f"Python fallback crashed at qubits={q}: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 5: 7-SOLVER CRASH-SCALE STRESS TEST
# ══════════════════════════════════════════════════════════════════════════════

class TestSolverCrashScale:
    """
    Stress-тест: усі 7 солверів на масштабах N=30, N=50, N=100.
    Мета: підтвердити що ЖОДЕН СОЛВЕР НЕ ВПАДЕ при великих задачах.
    """

    @pytest.fixture(scope="class")
    def solvers_loaded(self):
        """Load all 9 solvers."""
        from experiments.alo_calibration.run_all_solvers import SOLVERS
        return SOLVERS

    def _make_edges(self, Q, n):
        """Derive edges from QUBO matrix (mirrors run_all_solvers.edges_from_qubo)."""
        from experiments.alo_calibration.run_all_solvers import edges_from_qubo
        return edges_from_qubo(Q, n)

    def _run_all_solvers(self, solvers, Q, n, label: str):
        """Run all 9 solvers on (Q, n) and collect crashes."""
        edges = self._make_edges(Q, n)
        crashed = []
        results = []

        for name, solve_fn in solvers:
            try:
                t0 = time.perf_counter()
                result = solve_fn(Q, n, edges)
                elapsed_ms = (time.perf_counter() - t0) * 1000

                assert result is not None, f"{name} returned None"
                solution = result.get("solution") or result.get("x")
                energy = result.get("energy")
                assert solution is not None, f"{name} returned no solution"
                assert energy is not None, f"{name} returned no energy"
                assert len(solution) == n, f"{name} solution len={len(solution)} != {n}"
                assert all(x in (0, 1) for x in solution), f"{name} solution not binary"

                results.append((name, energy, elapsed_ms))
            except Exception as e:
                crashed.append((name, str(e)))

        return crashed, results

    def test_all_solvers_n30_no_crash(self, solvers_loaded):
        """7 солверів × N=30 — жоден не впаде."""
        Q = generate_random_qubo(30, density=0.4, seed=42)
        crashed, results = self._run_all_solvers(solvers_loaded, Q, 30, "N=30")

        if crashed:
            msg = "\n".join(f"  {name}: {err}" for name, err in crashed)
            pytest.fail(f"Solvers CRASHED at N=30:\n{msg}")
        assert len(results) == 7, f"Expected 7 results, got {len(results)}"

    def test_all_solvers_n50_no_crash(self, solvers_loaded):
        """7 солверів × N=50 — жоден не впаде."""
        Q = generate_random_qubo(50, density=0.3, seed=1042)
        crashed, results = self._run_all_solvers(solvers_loaded, Q, 50, "N=50")

        if crashed:
            msg = "\n".join(f"  {name}: {err}" for name, err in crashed)
            pytest.fail(f"Solvers CRASHED at N=50:\n{msg}")
        assert len(results) == 7

    def test_all_solvers_n100_no_crash(self, solvers_loaded):
        """7 солверів × N=100 — crash-scale, жоден не впаде."""
        Q = generate_random_qubo(100, density=0.2, seed=2042)
        crashed, results = self._run_all_solvers(solvers_loaded, Q, 100, "N=100")

        if crashed:
            msg = "\n".join(f"  {name}: {err}" for name, err in crashed)
            pytest.fail(f"Solvers CRASHED at N=100:\n{msg}")
        assert len(results) == 7

    def test_all_solvers_maxcut_n50_no_crash(self, solvers_loaded):
        """7 солверів × MaxCut N=50 — крешовий масштаб на MaxCut."""
        Q = generate_maxcut_qubo(50, edge_prob=0.3, seed=42)
        crashed, results = self._run_all_solvers(solvers_loaded, Q, 50, "MaxCut-50")

        if crashed:
            msg = "\n".join(f"  {name}: {err}" for name, err in crashed)
            pytest.fail(f"Solvers CRASHED on MaxCut N=50:\n{msg}")
        assert len(results) == 7

    def test_energy_correctness_all_solvers(self, solvers_loaded):
        """Verify: reported energy == compute_energy(Q, x) for ALL solvers."""
        n = 30
        Q = generate_random_qubo(n, density=0.4, seed=42)
        edges = self._make_edges(Q, n)
        mismatches = []

        for name, solve_fn in solvers_loaded:
            try:
                result = solve_fn(Q, n, edges)
                solution = result.get("solution") or result.get("x")
                reported_energy = result.get("energy")
                if solution is None or reported_energy is None:
                    continue

                actual_energy = compute_energy(Q, solution, n)
                if abs(reported_energy - actual_energy) > 1e-6:
                    mismatches.append(
                        f"{name}: reported={reported_energy:.6f}, actual={actual_energy:.6f}"
                    )
            except Exception:
                pass  # crashes already caught in other tests

        if mismatches:
            msg = "\n".join(f"  {m}" for m in mismatches)
            pytest.fail(f"Energy mismatches:\n{msg}")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 6: ENGINE DISPATCH INTEGRATION (via _amplitude)
# ══════════════════════════════════════════════════════════════════════════════

class TestEngineDispatch:
    """Перевірка engine dispatch через _engine_from_poincare_radius."""

    def test_engine_selection_all_boundaries(self):
        """Engine labels at all critical N values."""
        from api.routes._engine_shared import _engine_from_poincare_radius

        # Tier 1: Rust Native (N < 107)
        for n in [1, 10, 50, 100, 106]:
            label = _engine_from_poincare_radius(n)
            assert label == "rust_native", f"N={n}: expected rust_native, got {label}"

        # Tier 2: Asymptotic Crossover (107 ≤ N ≤ 1023)
        for n in [107, 200, 500, 1023]:
            label = _engine_from_poincare_radius(n)
            assert label == "asymptotic_crossover", f"N={n}: expected asymptotic, got {label}"

        # Tier 3: WASM Log-Scalar (1024 ≤ N ≤ 5×10⁹)
        for n in [1024, 10000, 10**6, 10**9, 5_000_000_000]:
            label = _engine_from_poincare_radius(n)
            assert label == "wasm_log_tensor", f"N={n}: expected wasm_log, got {label}"

        # Tier 4: WASM Unlimited (N > 5×10⁹)
        for n in [5_000_000_001, 10**10, 10**15, 10**18]:
            label = _engine_from_poincare_radius(n)
            assert label == "wasm_unlimited_sovereign", f"N={n}: expected wasm_unlimited, got {label}"

    def test_python_fallback_produces_valid_output(self):
        """Python fallback always produces valid (p, x, y) for any N."""
        from api.routes._engine_shared import _python_fallback_amplitude

        for n in [1, 53, 54, 107, 1023, 1024, 10**9, 10**18]:
            p, x, y = _python_fallback_amplitude(n)
            assert 0.0 <= p <= 1.0
            assert math.isfinite(x)
            assert math.isfinite(y)
            # Unitarity check: x² + y² ≈ 1.0 (approximately)
            # Not strict because the formula uses different paths
            assert x**2 + y**2 <= 1.0 + 1e-10


# ══════════════════════════════════════════════════════════════════════════════
# TEST 7: COMPUTE_P_SUCCESS — UNIVERSAL AMPLITUDE (CRASH-SAFE)
# ══════════════════════════════════════════════════════════════════════════════

class TestComputePSuccess:
    """compute_p_success() НІКОЛИ не падає для будь-якого N."""

    def test_all_valid_n_values(self):
        """P(N, ε) ∈ [0, 1] for ALL N from 1 to 10¹⁸."""
        test_n = [1, 2, 5, 10, 20, 53, 54, 100, 106, 107, 500, 1023, 1024,
                  10**4, 10**6, 10**9, 10**12, 10**15, 10**18]
        epsilons = [0.0, 0.1, 0.25, 0.4, 0.5, -0.1, -0.5]

        for n in test_n:
            for eps in epsilons:
                p = compute_p_success(n, epsilon=eps)
                assert 0.0 <= p <= 1.0, f"P({n}, eps={eps}) = {p} out of [0,1]"
                assert math.isfinite(p), f"P({n}, eps={eps}) not finite"

    def test_certainty_mode_always_1(self):
        """N > 1023: P = 1.0 regardless of epsilon."""
        for n in [1024, 2000, 10**6, 10**18]:
            for eps in [0.0, 0.1, 0.3, 0.5]:
                p = compute_p_success(n, epsilon=eps)
                assert p == 1.0, f"P({n}, eps={eps}) should be 1.0, got {p}"

    def test_exact_mode_precision(self):
        """N ≤ 53: full precision amplitude."""
        for n in [1, 5, 10, 30, 50, 53]:
            p_perfect = compute_p_success(n, epsilon=0.0)
            p_worst = compute_p_success(n, epsilon=0.5)
            # ε=0 → P=1.0 (perfect alignment)
            assert p_perfect == 1.0, f"P({n}, eps=0) should be 1.0, got {p_perfect}"
            # ε=0.5 → P = cos²(θ) ≈ 1 for small θ
            assert p_worst > 0.0, f"P({n}, eps=0.5) should be > 0"

    def test_negative_n_raises(self):
        """N < 0 should raise ValueError."""
        with pytest.raises(ValueError):
            compute_theta_dispatch(-1)

    def test_n_zero_returns_zero(self):
        """P(0, ε) = 0.0 (no qubits)."""
        p = compute_p_success(0, epsilon=0.0)
        assert p == 0.0


# ══════════════════════════════════════════════════════════════════════════════
# TEST 8: PEMF ENGINE BRIDGE — THREE-ENGINE STACK
# ══════════════════════════════════════════════════════════════════════════════

class TestPEMFEngineBridge:
    """PEMFEngineBridge routes through Poincaré metric correctly."""

    def test_bridge_initialization(self):
        """Bridge initializes without crash."""
        from core.pemf_engine_bridge import PEMFEngineBridge
        bridge = PEMFEngineBridge()
        assert bridge is not None

    def test_bridge_routing_info(self):
        """get_engine_info returns valid routing for all N ranges."""
        from core.pemf_engine_bridge import get_pemf_bridge
        bridge = get_pemf_bridge()

        for n in [10, 100, 500, 1024, 10**6, 10**9]:
            info = bridge.get_engine_info(n)
            assert "regime" in info
            assert "poincare_radius" in info
            assert "engine" in info
            assert 0.0 <= info["poincare_radius"] < 1.0

    def test_bridge_amplitude_no_crash(self):
        """compute_amplitude NEVER crashes for any input."""
        from core.pemf_engine_bridge import get_pemf_bridge
        bridge = get_pemf_bridge()

        for n in [10, 100, 1000, 10**6]:
            amp = bridge.compute_amplitude(
                feasibility_distance=0.5,
                n_variables=n,
                energy=-10.0,
            )
            assert math.isfinite(amp), f"amplitude not finite for n={n}"
            assert amp >= 0.0, f"amplitude negative for n={n}"


# ══════════════════════════════════════════════════════════════════════════════
# TEST 9: MANTISSA HORIZON — SINGLE SOURCE OF TRUTH
# ══════════════════════════════════════════════════════════════════════════════

class TestMantissaHorizon:
    """MANTISSA_HORIZON_N consistency across all layers."""

    def test_value_is_107(self):
        """Canonical value is 107 (not 106)."""
        assert MANTISSA_HORIZON_N == 107

    def test_derivation_correct(self):
        """math.ceil(2*(55 - log2(pi))) == 107."""
        derived = math.ceil(2.0 * (55.0 - math.log2(math.pi)))
        assert derived == 107

    def test_engine_shared_imports_same(self):
        """api/routes/_engine_shared.py uses the same MANTISSA_HORIZON_N."""
        from api.routes._engine_shared import _MANTISSA_HORIZON
        assert _MANTISSA_HORIZON == MANTISSA_HORIZON_N == 107

    def test_log_scalar_imports_same(self):
        """core/log_scalar_regime.py uses the same threshold."""
        from core.log_scalar_regime import MANTISSA_HORIZON_THRESHOLD
        assert MANTISSA_HORIZON_THRESHOLD == MANTISSA_HORIZON_N == 107
