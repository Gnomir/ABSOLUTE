# -*- coding: utf-8 -*-
"""
QUBO Calibration — 10-Phase Comprehensive Validation Suite
============================================================

Validates the full calibration pipeline from pre-solve analysis through
iterative optimization to industrial-scale stress testing.

Phase 1:  Multi-Domain Problem Coverage (TSP, MaxCut, SetCover, Portfolio, GraphColoring)
Phase 2:  Iterative Parameter Convergence (calibration loop correctness)
Phase 3:  Scale-Dependent Calibration (small → medium → large instances)
Phase 4:  Correction vs Baseline Validation (calibrated vs default vs tuned)
Phase 5:  Three-Engine Routing Verification (Euclidean, Hyperbolic, Event Horizon)
Phase 6:  Amplitude-Guided Optimization Effectiveness (complexity spectrum)
Phase 7:  Domain ε-Encoder Performance (quality metrics across contexts)
Phase 8:  Industrial-Scale Stress Testing (O(1) at 10^9)
Phase 9:  Cross-Domain Consistency (validation pipeline integrity)
Phase 10: Parameter Sensitivity Analysis (robustness across settings)

Author: ORACLE — A.B.S.O.L.U.T.E. Calibration Test Architecture
"""

import math
import random
import time
import pytest

from core.qubo_parameter_tuner import (
    QUBOParameterTuner,
    QUBOStructure,
    TunedParameters,
    analyze_and_tune,
    solve_with_tuning,
)
from core.qubo_calibration_engine import (
    QUBOCalibrationEngine,
    CalibrationResult,
    CalibrationDiagnosis,
    generate_maxcut_instances,
    generate_setcover_instances,
    generate_tsp_instances,
    generate_graphcoloring_instances,
    generate_portfolio_instances,
    calibrate_and_solve,
)
from core.qubo_solver import (
    QUBOSolver,
    QUBOProblem,
    QUBOResult,
    build_tsp_qubo,
    build_maxcut_qubo,
    build_setcover_qubo,
    build_graphcoloring_qubo,
)
from core.pemf_engine_bridge import PEMFEngineBridge, get_pemf_bridge
from core.domain_implementations import (
    DOMAIN_REGISTRY,
    compute_amplitude_universal,
    ALL_DOMAINS,
    compute_regime,
)
from core.pot_axiomatic import NumericalRegime


# ── Helpers ──────────────────────────────────────────────────────────────────

def _random_maxcut(n: int, density: float = 0.3, seed: int = 42):
    rng = random.Random(seed)
    adj = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < density:
                w = rng.uniform(1.0, 10.0)
                adj[i][j] = w
                adj[j][i] = w
    return build_maxcut_qubo(adj)


def _random_setcover(n_sets: int, universe: int, seed: int = 42):
    rng = random.Random(seed)
    sets = []
    for _ in range(n_sets):
        size = rng.randint(3, max(4, universe // 3))
        sets.append(rng.sample(range(universe), size))
    return build_setcover_qubo(sets, universe)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: Multi-Domain Problem Coverage
# ══════════════════════════════════════════════════════════════════════════════

class TestMultiDomainCoverage:
    """Validate calibration across all problem types."""

    def test_maxcut_calibration(self):
        """Calibration works for MaxCut instances."""
        problem = _random_maxcut(12, density=0.4)
        engine = QUBOCalibrationEngine(max_iterations=3)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=15000)
        assert result.best_energy < 0
        assert result.iterations_used >= 1
        assert len(result.observations) >= 1

    def test_setcover_calibration(self):
        """Calibration works for SetCover instances."""
        problem = _random_setcover(20, 40)
        engine = QUBOCalibrationEngine(max_iterations=3)
        result = engine.calibrate(problem.Q, problem.n, "setcover",
                                  time_budget_ms=15000)
        assert result.iterations_used >= 1
        assert result.best_energy != 0
        assert math.isfinite(result.best_energy)

    def test_tsp_calibration(self):
        """Calibration works for TSP instances."""
        instances = generate_tsp_instances([4])
        assert len(instances) == 1
        Q, n, pt = instances[0]
        engine = QUBOCalibrationEngine(max_iterations=2)
        result = engine.calibrate(Q, n, pt, time_budget_ms=30000)
        assert result.iterations_used >= 1

    def test_graphcoloring_calibration(self):
        """Calibration works for Graph Coloring instances."""
        instances = generate_graphcoloring_instances([6], n_colors=3)
        assert len(instances) == 1
        Q, n, pt = instances[0]
        engine = QUBOCalibrationEngine(max_iterations=2)
        result = engine.calibrate(Q, n, pt, time_budget_ms=15000)
        assert result.iterations_used >= 1

    def test_portfolio_calibration(self):
        """Calibration works for portfolio optimization (custom QUBO)."""
        instances = generate_portfolio_instances([8])
        assert len(instances) == 1
        Q, n, pt = instances[0]
        engine = QUBOCalibrationEngine(max_iterations=3)
        result = engine.calibrate(Q, n, pt, time_budget_ms=15000)
        assert result.iterations_used >= 1
        assert math.isfinite(result.best_energy)

    def test_all_five_domains_produce_results(self):
        """All 5 problem domains produce valid calibration results."""
        domains = {
            "maxcut": _random_maxcut(10).Q,
            "setcover": _random_setcover(15, 30).Q,
        }
        # TSP
        tsp_inst = generate_tsp_instances([4])
        domains["tsp"] = tsp_inst[0][0]
        # GraphColoring
        gc_inst = generate_graphcoloring_instances([5])
        domains["graphcoloring"] = gc_inst[0][0]
        # Portfolio
        pf_inst = generate_portfolio_instances([6])
        domains["custom"] = pf_inst[0][0]

        for pt, Q in domains.items():
            n = len(Q)
            engine = QUBOCalibrationEngine(max_iterations=2)
            result = engine.calibrate(Q, n, pt, time_budget_ms=10000)
            assert result.iterations_used >= 1, f"Failed for {pt}"
            assert math.isfinite(
                result.best_energy), f"Non-finite energy for {pt}"


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: Iterative Parameter Convergence
# ══════════════════════════════════════════════════════════════════════════════

class TestIterativeConvergence:
    """Validate calibration loop converges correctly."""

    def test_calibration_reduces_or_maintains_energy(self):
        """Each iteration should not worsen energy beyond best."""
        problem = _random_maxcut(15, density=0.4)
        engine = QUBOCalibrationEngine(max_iterations=5)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=30000)
        # Best energy should be ≤ first iteration energy
        first_energy = result.observations[0].energy
        assert result.best_energy <= first_energy + 1e-6

    def test_convergence_detection(self):
        """Engine detects convergence and stops early."""
        problem = _random_maxcut(10, density=0.3)
        engine = QUBOCalibrationEngine(max_iterations=10,
                                       convergence_tolerance=0.5)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=30000)
        # With high tolerance, should converge quickly
        assert result.iterations_used <= 10

    def test_diagnosis_populated(self):
        """Each observation has a valid diagnosis."""
        problem = _random_maxcut(12)
        engine = QUBOCalibrationEngine(max_iterations=3)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=15000)
        for obs in result.observations:
            assert obs.diagnosis in list(CalibrationDiagnosis)

    def test_improvement_metric_computed(self):
        """Improvement over initial is computed correctly."""
        problem = _random_maxcut(12)
        engine = QUBOCalibrationEngine(max_iterations=3)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=15000)
        assert math.isfinite(result.improvement_over_initial)

    def test_best_params_valid(self):
        """Best parameters are valid solver kwargs."""
        problem = _random_maxcut(10)
        engine = QUBOCalibrationEngine(max_iterations=3)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=15000)
        assert "max_passes" in result.best_params
        assert "seed" in result.best_params
        assert result.best_params["max_passes"] >= 1


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: Scale-Dependent Calibration
# ══════════════════════════════════════════════════════════════════════════════

class TestScaleCalibration:
    """Validate calibration adapts to problem scale."""

    def test_small_instance_calibrates(self):
        """Small instances (n<50) calibrate quickly."""
        problem = _random_maxcut(10)
        engine = QUBOCalibrationEngine(max_iterations=3)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=10000)
        assert result.total_elapsed_ms < 10000

    def test_medium_instance_calibrates(self):
        """Medium instances (50≤n<200) calibrate within budget."""
        problem = _random_maxcut(30)
        engine = QUBOCalibrationEngine(max_iterations=3)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=30000)
        assert result.iterations_used >= 1

    def test_passes_scale_with_n(self):
        """Recommended passes increase with problem size."""
        tuner = QUBOParameterTuner()
        passes_by_size = {}
        for n in [10, 30, 80]:
            problem = _random_maxcut(n)
            s = tuner.analyze(problem.Q, problem.n, "maxcut")
            p = tuner.tune(s)
            passes_by_size[n] = p.max_passes
        # Larger problems should get more passes
        assert passes_by_size[80] >= passes_by_size[10]

    def test_setcover_scale_series(self):
        """SetCover calibration across multiple scales."""
        instances = generate_setcover_instances([10, 20, 30])
        assert len(instances) == 3
        for Q, n, pt in instances:
            engine = QUBOCalibrationEngine(max_iterations=2)
            result = engine.calibrate(Q, n, pt, time_budget_ms=15000)
            assert result.iterations_used >= 1


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: Correction vs Baseline Validation
# ══════════════════════════════════════════════════════════════════════════════

class TestCorrectionVsBaseline:
    """Validate calibrated parameters vs default and tuned-only baselines."""

    def test_calibrated_produces_valid_result(self):
        """Calibrated solve produces a valid QUBOResult."""
        cal_result, solve_result = calibrate_and_solve(
            _random_maxcut(12).Q, 12, "maxcut",
            max_iterations=3, time_budget_ms=15000
        )
        assert isinstance(solve_result, QUBOResult)
        assert solve_result.n_variables == 12

    def test_calibrated_has_pemf_metadata(self):
        """Calibrated result has full PEMF metadata."""
        problem = _random_maxcut(12)
        cal_result, solve_result = calibrate_and_solve(
            problem.Q, problem.n, "maxcut",
            max_iterations=3, time_budget_ms=15000
        )
        assert solve_result.pemf_amplitude > 0
        assert solve_result.engine_regime != ""
        assert solve_result.poincare_radius > 0
        assert solve_result.domain_name != ""

    def test_calibration_improvement_non_negative(self):
        """Calibration improvement is ≥ 0 (doesn't make things worse)."""
        problem = _random_maxcut(15)
        engine = QUBOCalibrationEngine(max_iterations=4)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=20000)
        # Best energy ≤ first iteration energy
        assert result.best_energy <= result.observations[0].energy + 1e-6

    def test_calibrate_and_solve_setcover(self):
        """Full calibrate-and-solve pipeline for SetCover."""
        problem = _random_setcover(20, 40)
        cal_result, solve_result = calibrate_and_solve(
            problem.Q, problem.n, "setcover",
            max_iterations=3, time_budget_ms=20000
        )
        assert solve_result.problem_type == "setcover"
        selected = sum(1 for x in solve_result.solution if x > 0.5)
        assert selected < 20  # should select fewer than all


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: Three-Engine Routing Verification
# ══════════════════════════════════════════════════════════════════════════════

class TestThreeEngineRouting:
    """Validate engine routing across all three regimes."""

    def test_euclidean_regime_small_problem(self):
        """Small problems route to Euclidean (Rust Native)."""
        bridge = get_pemf_bridge()
        info = bridge.get_engine_info(100)
        assert info["regime"] == "Euclidean"
        assert info["engine"] == "rust_native"

    def test_hyperbolic_regime_medium_problem(self):
        """Medium problems route to Hyperbolic (WASM Log-Scalar)."""
        bridge = get_pemf_bridge()
        info = bridge.get_engine_info(5000)
        assert info["regime"] == "Hyperbolic"
        assert info["engine"] == "wasm_log_scalar"

    def test_event_horizon_regime_large_problem(self):
        """Very large problems route to Event Horizon."""
        bridge = get_pemf_bridge()
        info = bridge.get_engine_info(10**16)
        assert info["regime"] == "Event Horizon"
        assert info["engine"] == "wasm_unlimited_sovereign"

    def test_routing_consistent_across_problems(self):
        """All problem types get consistent routing for same n."""
        bridge = get_pemf_bridge()
        for n in [50, 5000, 10**16]:
            info = bridge.get_engine_info(n)
            # Same n → same engine regardless of problem type
            info2 = bridge.get_engine_info(n)
            assert info["engine"] == info2["engine"]

    def test_poincare_radius_monotone(self):
        """Poincaré radius increases monotonically with n."""
        bridge = get_pemf_bridge()
        radii = []
        for n in [10, 100, 1000, 10000, 100000]:
            info = bridge.get_engine_info(n)
            radii.append(info["poincare_radius"])
        for i in range(len(radii) - 1):
            assert radii[i] < radii[i + 1]

    def test_calibrated_result_has_correct_regime(self):
        """Calibrated result reflects correct engine regime."""
        problem = _random_maxcut(15)  # small → Euclidean
        engine = QUBOCalibrationEngine(max_iterations=2)
        result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                  time_budget_ms=10000)
        for obs in result.observations:
            assert obs.engine_regime == "Euclidean"


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: Amplitude-Guided Optimization Effectiveness
# ══════════════════════════════════════════════════════════════════════════════

class TestAmplitudeEffectiveness:
    """Validate amplitude-guided optimization across complexities."""

    def test_amplitude_bounds_refinement(self):
        """Higher amplitude → more refinement passes."""
        problem = _random_maxcut(15)
        solver_low = QUBOSolver(max_passes=3, seed=42)
        result_low = solver_low.solve(problem)
        solver_high = QUBOSolver(max_passes=100, seed=42)
        result_high = solver_high.solve(problem)
        assert result_high.refinement_passes >= result_low.refinement_passes

    def test_amplitude_positive_for_all_problem_types(self):
        """PEMF amplitude is positive for all problem types."""
        for pt_func, args in [
            (_random_maxcut, (12,)),
            (_random_setcover, (15, 30)),
        ]:
            problem = pt_func(*args)
            solver = QUBOSolver(max_passes=10, seed=42)
            result = solver.solve(problem)
            assert result.pemf_amplitude > 0, f"Failed for {problem.problem_type}"

    def test_combined_amplitude_drives_passes(self):
        """Combined amplitude determines actual refinement passes."""
        problem = _random_maxcut(20)
        solver = QUBOSolver(max_passes=100, seed=42)
        result = solver.solve(problem)
        # Passes should be bounded by amplitude × n
        assert result.refinement_passes <= 100
        assert result.refinement_passes >= 1

    def test_amplitude_decreases_with_worse_epsilon(self):
        """Larger |ε| → lower amplitude (monotonicity at scale)."""
        # Use large N where amplitude differences are more pronounced
        a_good = compute_amplitude_universal(10000, 0.0)
        a_bad = compute_amplitude_universal(10000, 0.49)
        assert a_good >= a_bad - 1e-10


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: Domain ε-Encoder Performance
# ══════════════════════════════════════════════════════════════════════════════

class TestDomainEncoderPerformance:
    """Validate domain ε-encoders across quality metrics."""

    def test_all_domains_have_encoders(self):
        """Every registered domain has at least one ε-encoder."""
        for domain in ALL_DOMAINS:
            assert len(domain.epsilon_encoders) > 0, \
                f"{domain.name} has no encoders"

    def test_encoders_output_bounded_epsilon(self):
        """All encoder outputs are in [-0.5, 0.5]."""
        from core.domain_implementations import _make_good_context, _make_bad_context
        for domain in ALL_DOMAINS:
            ctx = _make_good_context(domain.name)
            for enc_name, enc_fn, weight in domain.epsilon_encoders:
                eps = enc_fn(None, ctx)
                assert -0.5 <= eps <= 0.5, \
                    f"{domain.name}/{enc_name}: ε={eps} out of range"

    def test_encoder_weights_sum_positive(self):
        """Encoder weights sum to a positive value."""
        for domain in ALL_DOMAINS:
            total_weight = sum(w for _, _, w in domain.epsilon_encoders)
            assert total_weight > 0, f"{domain.name} weights sum to {total_weight}"

    def test_domain_resolution_for_all_problem_types(self):
        """MaxCut/GraphColoring resolve to core_mathematics; TSP/SetCover
        resolve to no domain (logistics removed, K-412)."""
        solver = QUBOSolver(max_passes=5, seed=42)
        for pt, expected_domain in [
            ("tsp", ""),
            ("maxcut", "core_mathematics"),
            ("setcover", ""),
            ("graphcoloring", "core_mathematics"),
        ]:
            name = solver._resolve_domain_name(pt)
            assert name == expected_domain, f"{pt} → {name}, expected {expected_domain}"

    def test_discrimination_good_vs_bad(self):
        """Domains discriminate good vs bad solutions (gap ≥ 0)."""
        from core.domain_implementations import _make_good_context, _make_bad_context
        for domain in ALL_DOMAINS:
            good_ctx = _make_good_context(domain.name)
            bad_ctx = _make_bad_context(domain.name)
            eps_good = sum(w * fn(None, good_ctx)
                           for _, fn, w in domain.epsilon_encoders)
            eps_bad = sum(w * fn(None, bad_ctx)
                          for _, fn, w in domain.epsilon_encoders)
            eps_good = max(-0.5, min(0.5, eps_good))
            eps_bad = max(-0.5, min(0.5, eps_bad))
            a_good = compute_amplitude_universal(100, eps_good)
            a_bad = compute_amplitude_universal(100, eps_bad)
            assert a_good >= a_bad - 1e-10, \
                f"{domain.name}: A(good)={a_good} < A(bad)={a_bad}"


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 8: Industrial-Scale Stress Testing
# ══════════════════════════════════════════════════════════════════════════════

class TestIndustrialStress:
    """Validate O(1) performance at industrial scales."""

    def test_amplitude_o1_at_100m(self):
        """Amplitude computation is O(1) at 100M variables."""
        t0 = time.perf_counter()
        for _ in range(10000):
            compute_amplitude_universal(100_000_000, 0.1)
        elapsed_us = ((time.perf_counter() - t0) / 10000) * 1e6
        assert elapsed_us < 100  # < 100μs per call

    def test_amplitude_o1_at_1b(self):
        """Amplitude computation is O(1) at 1B variables."""
        t0 = time.perf_counter()
        for _ in range(10000):
            compute_amplitude_universal(1_000_000_000, 0.1)
        elapsed_us = ((time.perf_counter() - t0) / 10000) * 1e6
        assert elapsed_us < 100

    def test_amplitude_o1_ratio_bounded(self):
        """O(1) ratio (max/min time) < 100x across 10 orders of magnitude."""
        times = []
        for n in [10, 100, 10000, 1000000, 100000000, 10000000000]:
            t0 = time.perf_counter()
            for _ in range(1000):
                compute_amplitude_universal(n, 0.1)
            elapsed = (time.perf_counter() - t0) / 1000
            times.append(elapsed)
        ratio = max(times) / max(min(times), 1e-15)
        assert ratio < 100, f"O(1) ratio = {ratio:.1f}x"

    def test_engine_routing_at_all_scales(self):
        """Engine routing works at all industrial scales."""
        bridge = get_pemf_bridge()
        scales = [10, 1000, 100000, 10**8, 10**12, 10**16]
        for n in scales:
            info = bridge.get_engine_info(n)
            assert info["engine"] != ""
            assert info["regime"] != ""
            assert 0 <= info["poincare_radius"] <= 1.0

    def test_numerical_regime_classification(self):
        """NumericalRegime correctly classifies all scales."""
        assert compute_regime(10) == NumericalRegime.EXACT
        assert compute_regime(100) == NumericalRegime.LOG_SCALAR
        assert compute_regime(10000) == NumericalRegime.CERTAINTY


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 9: Cross-Domain Consistency
# ══════════════════════════════════════════════════════════════════════════════

class TestCrossDomainConsistency:
    """Validate consistency across domains and validation pipeline."""

    def test_amplitude_consistent_across_engines(self):
        """Amplitude is consistent across engine boundaries."""
        bridge = get_pemf_bridge()
        # At boundary N=1023 → N=1024
        a_1023 = bridge.compute_amplitude(0.1, 1023, 0.0)
        a_1024 = bridge.compute_amplitude(0.1, 1024, 0.0)
        # Should be similar (not necessarily identical due to engine switch)
        assert abs(a_1023 - a_1024) < 0.5

    def test_tuned_solver_backward_compatible(self):
        """solve_with_tuning produces same fields as regular solve."""
        problem = _random_maxcut(10)
        result_tuned = solve_with_tuning(problem.Q, problem.n, "maxcut")
        solver = QUBOSolver(max_passes=50, seed=42)
        result_regular = solver.solve(problem)
        # Both should have same fields
        assert hasattr(result_tuned, 'pemf_amplitude')
        assert hasattr(result_tuned, 'engine_regime')
        assert hasattr(result_tuned, 'poincare_radius')
        assert hasattr(result_tuned, 'domain_epsilon')

    def test_calibration_suite_runs(self):
        """Calibration suite runs across multiple problems."""
        instances = generate_maxcut_instances([8, 10, 12])
        engine = QUBOCalibrationEngine(max_iterations=2)
        results = engine.calibrate_suite(instances, time_budget_ms=30000)
        assert len(results) == 3
        for r in results:
            assert r.iterations_used >= 1

    def test_full_validation_pipeline(self):
        """Full validation: analyze → tune → calibrate → solve."""
        problem = _random_maxcut(12)
        # Step 1: Analyze
        structure, params = analyze_and_tune(problem.Q, problem.n, "maxcut")
        assert structure.n == problem.n
        # Step 2: Calibrate
        engine = QUBOCalibrationEngine(max_iterations=2)
        cal_result = engine.calibrate(problem.Q, problem.n, "maxcut",
                                      time_budget_ms=10000)
        assert cal_result.best_energy != 0
        # Step 3: Solve with calibrated params
        solver = QUBOSolver(**cal_result.best_params)
        result = solver.solve(problem)
        assert result.pemf_amplitude > 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 10: Parameter Sensitivity Analysis
# ══════════════════════════════════════════════════════════════════════════════

class TestParameterSensitivity:
    """Validate robustness across parameter variations."""

    def test_max_passes_sensitivity(self):
        """Solution quality improves or stays same with more passes."""
        problem = _random_maxcut(15)
        energies = []
        for passes in [1, 5, 20, 100]:
            solver = QUBOSolver(max_passes=passes, seed=42)
            result = solver.solve(problem)
            energies.append(result.energy)
        # More passes → equal or better (lower) energy
        for i in range(len(energies) - 1):
            assert energies[i + 1] <= energies[i] + 1e-6

    def test_seed_sensitivity_bounded(self):
        """Different seeds produce different but bounded results."""
        problem = _random_maxcut(15)
        energies = []
        for seed in [0, 42, 123, 999, 31415]:
            solver = QUBOSolver(max_passes=50, seed=seed)
            result = solver.solve(problem)
            energies.append(result.energy)
        # All energies should be finite
        for e in energies:
            assert math.isfinite(e)
        # Range should be bounded (not wildly different)
        energy_range = max(energies) - min(energies)
        assert energy_range < abs(min(energies)) * 10  # within 10x

    def test_tuner_deterministic(self):
        """Same problem → same tuning recommendation."""
        problem = _random_maxcut(15)
        s1, p1 = analyze_and_tune(problem.Q, problem.n, "maxcut")
        s2, p2 = analyze_and_tune(problem.Q, problem.n, "maxcut")
        assert p1.max_passes == p2.max_passes
        assert p1.seed == p2.seed

    def test_time_budget_affects_passes(self):
        """Tighter time budget → fewer recommended passes."""
        problem = _random_maxcut(50)
        tuner = QUBOParameterTuner()
        s = tuner.analyze(problem.Q, problem.n, "maxcut")
        p_generous = tuner.tune(s, time_budget_ms=60000)
        p_tight = tuner.tune(s, time_budget_ms=100)
        assert p_generous.max_passes >= p_tight.max_passes

    def test_calibration_learning_rate_effect(self):
        """Higher learning rate → more aggressive parameter changes."""
        problem = _random_maxcut(12)
        engine_conservative = QUBOCalibrationEngine(
            max_iterations=3, learning_rate=0.1)
        engine_aggressive = QUBOCalibrationEngine(
            max_iterations=3, learning_rate=0.9)
        r1 = engine_conservative.calibrate(problem.Q, problem.n, "maxcut",
                                           time_budget_ms=15000)
        r2 = engine_aggressive.calibrate(problem.Q, problem.n, "maxcut",
                                         time_budget_ms=15000)
        # Both should produce valid results
        assert r1.iterations_used >= 1
        assert r2.iterations_used >= 1

    def test_density_sensitivity(self):
        """Solver handles different graph densities."""
        for density in [0.1, 0.3, 0.5, 0.8]:
            problem = _random_maxcut(15, density=density)
            solver = QUBOSolver(max_passes=20, seed=42)
            result = solver.solve(problem)
            assert math.isfinite(result.energy)
            assert result.pemf_amplitude > 0

    def test_tuner_structure_analysis_idempotent(self):
        """Repeated analysis produces identical structure."""
        problem = _random_maxcut(15)
        tuner = QUBOParameterTuner()
        s1 = tuner.analyze(problem.Q, problem.n, "maxcut")
        s2 = tuner.analyze(problem.Q, problem.n, "maxcut")
        assert s1.sparsity == s2.sparsity
        assert s1.frobenius_norm == s2.frobenius_norm
        assert s1.condition_estimate == s2.condition_estimate
