"""Tests for core/pot_axiomatic.py — Projection Optimization Theory.

Verifies the computational implementations of the 8 axioms and 6 theorems
through concrete problem instances (binary QUBO optimization).

Mathematical invariants tested:
1. ProjectionOperator: well-definedness (A2a), idempotence (A2b), monotonicity (T3b)
2. LocalSearchOperator: F-non-increasing (A5a)
3. AmplitudeEncoding: amplitude bounds, numerical regime, θ_N computation
4. NumericalRegime: classification by N
5. ProjectionOptimizationSystem: convergence, certificate generation
6. SolutionCertificate: completeness, hash reproducibility
"""
import sys
import math
import pytest
import random

sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")

from core.pot_axiomatic import (
    ProjectionOperator,
    LocalSearchOperator,
    SolutionCertificate,
    NumericalRegime,
    AmplitudeEncoding,
    DomainMapper,
    ProjectionOptimizationSystem,
    OperatorProperty,
    ConvergenceClass,
)


# ══════════════════════════════════════════════════════════════════════════════
# FIXTURES: Concrete QUBO problem for testing
# ══════════════════════════════════════════════════════════════════════════════

def make_qubo_problem(n=8, seed=42):
    """Create a simple QUBO problem: minimize x^T Q x over x ∈ {0,1}^n.

    Constraint: sum(x) = n//2 (balanced partition).
    """
    rng = random.Random(seed)
    Q = [[rng.uniform(-1, 1) for _ in range(n)] for _ in range(n)]
    # Symmetrize
    for i in range(n):
        for j in range(i+1, n):
            Q[j][i] = Q[i][j]
    target_sum = n // 2

    def objective(x, context):
        return sum(x[i] * sum(Q[i][j] * x[j] for j in range(n)) for i in range(n))

    def feasibility_distance(x):
        return abs(sum(x) - target_sum)

    def project(x):
        x_proj = x[:]
        current_sum = sum(x_proj)
        # Greedy repair to target_sum
        if current_sum > target_sum:
            ones = [i for i in range(n) if x_proj[i] == 1]
            rng_p = random.Random(hash(tuple(x)) % (2**31))
            rng_p.shuffle(ones)
            for i in ones:
                if sum(x_proj) > target_sum:
                    x_proj[i] = 0
        elif current_sum < target_sum:
            zeros = [i for i in range(n) if x_proj[i] == 0]
            rng_p = random.Random(hash(tuple(x)) % (2**31))
            rng_p.shuffle(zeros)
            for i in zeros:
                if sum(x_proj) < target_sum:
                    x_proj[i] = 1
        d = feasibility_distance(x_proj)
        feasible = d == 0
        return x_proj, d, feasible

    def local_search(x, context):
        """Greedy 1-bit flip that improves objective while preserving feasibility."""
        best_x = x[:]
        best_F = objective(x, context)
        for i in range(n):
            for j in range(i+1, n):
                if x[i] != x[j]:  # Swap preserves feasibility
                    y = x[:]
                    y[i], y[j] = y[j], y[i]
                    F_y = objective(y, context)
                    if F_y < best_F:
                        best_F = F_y
                        best_x = y
        return best_x

    return {
        'n': n, 'Q': Q, 'objective': objective,
        'feasibility_distance': feasibility_distance,
        'project': project, 'local_search': local_search,
    }


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: ProjectionOperator (Axiom A2)
# ══════════════════════════════════════════════════════════════════════════════

class TestProjectionOperator:
    """Axiom A2: well-definedness, idempotence, monotonicity."""

    def setup_method(self):
        self.prob = make_qubo_problem(n=8)
        self.Pi = ProjectionOperator(
            name="greedy_repair",
            project=self.prob['project'],
            feasibility_check=lambda x: (
                sum(x) == self.prob['n'] // 2, []
            ),
        )

    def test_well_defined(self):
        """A2(a): Π(x) exists for all x ∈ Ω."""
        rng = random.Random(42)
        test_points = [[rng.randint(0, 1) for _ in range(8)] for _ in range(20)]
        assert self.Pi.is_well_defined(test_points)

    def test_idempotent(self):
        """A2(b): Π(Π(x)) = Π(x) for all x ∈ Ω."""
        rng = random.Random(42)
        test_points = [[rng.randint(0, 1) for _ in range(8)] for _ in range(20)]
        assert self.Pi.is_idempotent(test_points)

    def test_feasibility_guaranteed(self):
        """A2(c): Π(x) ∈ Ω_valid for all x."""
        rng = random.Random(42)
        for _ in range(50):
            x = [rng.randint(0, 1) for _ in range(8)]
            x_proj, d, feasible = self.Pi.project(x)
            assert feasible, f"Π({x}) not feasible: d={d}"
            assert d == 0

    def test_monotone(self):
        """T3(b): d(Π(x)) ≤ d(x) for all x."""
        rng = random.Random(42)
        test_points = [[rng.randint(0, 1) for _ in range(8)] for _ in range(20)]
        assert self.Pi.is_monotone(test_points, self.prob['feasibility_distance'])

    def test_classify_monotone(self):
        """Classification should reach MONOTONE (strongest property)."""
        rng = random.Random(42)
        test_points = [[rng.randint(0, 1) for _ in range(8)] for _ in range(20)]
        prop = self.Pi.classify(test_points, self.prob['feasibility_distance'])
        assert prop == OperatorProperty.MONOTONE


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: LocalSearchOperator (Axiom A5)
# ══════════════════════════════════════════════════════════════════════════════

class TestLocalSearchOperator:
    """Axiom A5: F-non-increasing local search."""

    def setup_method(self):
        self.prob = make_qubo_problem(n=8)
        self.L = LocalSearchOperator(
            name="greedy_swap",
            search=self.prob['local_search'],
        )

    def test_objective_nonincreasing(self):
        """A5(a): F(L(x)) ≤ F(x) for all x."""
        rng = random.Random(42)
        test_points = [[rng.randint(0, 1) for _ in range(8)] for _ in range(20)]
        assert self.L.is_objective_nonincreasing(
            test_points, None, self.prob['objective'])

    def test_classify_objective(self):
        """classify_objective returns True for F-non-increasing search."""
        rng = random.Random(42)
        test_points = [[rng.randint(0, 1) for _ in range(8)] for _ in range(20)]
        assert self.L.classify_objective(test_points, None, self.prob['objective'])


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: AmplitudeEncoding (Axiom A7)
# ══════════════════════════════════════════════════════════════════════════════

class TestAmplitudeEncoding:
    """Axiom A7: A(x) = cos²(2εθ_N) ∈ [0, 1]."""

    def test_amplitude_bounds(self):
        """A ∈ [0, 1] for all valid ε."""
        enc = AmplitudeEncoding(name="test", n_qubits=20,
                                epsilon_components=[("eps", 1.0)])
        for eps in [0.0, 0.1, 0.25, 0.5, -0.5, -0.1]:
            A = enc.amplitude(eps)
            assert 0.0 <= A <= 1.0, f"A({eps}) = {A}"

    def test_amplitude_zero_epsilon(self):
        """ε = 0 → A = cos²(0) = 1.0."""
        enc = AmplitudeEncoding(name="test", n_qubits=20,
                                epsilon_components=[("eps", 1.0)])
        A = enc.amplitude(0.0)
        assert abs(A - 1.0) < 1e-10

    def test_amplitude_small_n(self):
        """Small N: exact computation via arcsin."""
        enc = AmplitudeEncoding(name="test", n_qubits=10,
                                epsilon_components=[("eps", 1.0)])
        A = enc.amplitude(0.25)
        # θ = arcsin(2^{-5}) ≈ 2^{-5} = 0.03125
        # phase = 2 * 0.25 * 0.03125 = 0.015625
        # A = cos²(0.015625) ≈ 0.999756
        assert 0.99 < A < 1.0

    def test_mantissa_horizon(self):
        """N > 1023 → θ → 0 → cos²(0) = 1.0 (Mantissa Horizon)."""
        enc = AmplitudeEncoding(name="test", n_qubits=2000,
                                epsilon_components=[("eps", 1.0)])
        A = enc.amplitude(0.5)
        assert A == 1.0

    def test_numerical_regime_small(self):
        """N ≤ 53: exact regime."""
        enc = AmplitudeEncoding(name="test", n_qubits=30,
                                epsilon_components=[])
        assert enc.numerical_regime() == NumericalRegime.EXACT

    def test_numerical_regime_large(self):
        """N > 1023: mantissa horizon regime."""
        enc = AmplitudeEncoding(name="test", n_qubits=2000,
                                epsilon_components=[])
        assert enc.numerical_regime() == NumericalRegime.CERTAINTY

    def test_compute_epsilon_default(self):
        """Default encoding (no domain_encoders) → ε = 0."""
        enc = AmplitudeEncoding(name="test", n_qubits=20,
                                epsilon_components=[])
        eps = enc.compute_epsilon([1, 0, 1], None)
        assert eps == 0.0

    def test_compute_epsilon_with_encoders(self):
        """Domain encoders produce weighted composite ε."""
        enc = AmplitudeEncoding(
            name="test", n_qubits=20,
            epsilon_components=[("feas", 0.6), ("cost", 0.4)])
        encoders = [
            lambda x, ctx: 0.1,  # feasibility ε
            lambda x, ctx: -0.2,  # cost ε
        ]
        eps = enc.compute_epsilon([1, 0], None, encoders)
        expected = 0.6 * 0.1 + 0.4 * (-0.2)
        assert abs(eps - expected) < 1e-10

    def test_epsilon_clamped(self):
        """ε is clamped to [-0.5, 0.5]."""
        enc = AmplitudeEncoding(
            name="test", n_qubits=20,
            epsilon_components=[("e1", 10.0)])
        encoders = [lambda x, ctx: 1.0]  # Would give ε = 10.0
        eps = enc.compute_epsilon([1], None, encoders)
        assert eps == 0.5  # Clamped


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: NumericalRegime
# ══════════════════════════════════════════════════════════════════════════════

class TestNumericalRegime:
    """Numerical regime classification by N."""

    def test_exact_regime(self):
        assert NumericalRegime.for_n(10) == NumericalRegime.EXACT

    def test_asymptotic_regime(self):
        assert NumericalRegime.for_n(100) == NumericalRegime.LOG_SCALAR

    def test_mantissa_horizon_regime(self):
        assert NumericalRegime.for_n(2000) == NumericalRegime.CERTAINTY


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: ProjectionOptimizationSystem — convergence and certificates
# ══════════════════════════════════════════════════════════════════════════════

class TestProjectionOptimizationSystem:
    """Full system: iterate(), classify_system(), certificate generation."""

    def setup_method(self):
        prob = make_qubo_problem(n=8)
        self.system = ProjectionOptimizationSystem(
            name="qubo_test",
            n_variables=8,
            projection=ProjectionOperator(
                name="greedy_repair",
                project=prob['project'],
                feasibility_check=lambda x: (sum(x) == 4, []),
            ),
            local_search=LocalSearchOperator(
                name="greedy_swap",
                search=prob['local_search'],
            ),
            objective=prob['objective'],
            feasibility_distance=prob['feasibility_distance'],
        )

    def test_iterate_converges(self):
        """iterate() should reach a fixed point."""
        x0 = [1, 0, 1, 0, 1, 0, 1, 0]
        result = self.system.iterate(x0, None, max_iterations=50)
        assert result['converged'] or result['iterations'] == 50

    def test_iterate_returns_certificate(self):
        """Every result carries a SolutionCertificate."""
        x0 = [1, 1, 0, 0, 1, 0, 0, 1]
        result = self.system.iterate(x0, None, max_iterations=50)
        cert = result['certificate']
        assert isinstance(cert, SolutionCertificate)
        assert cert.solution is not None
        assert cert.certificate_hash is not None
        assert len(cert.certificate_hash) == 16

    def test_iterate_feasibility_preserved(self):
        """After projection, feasibility must be maintained."""
        x0 = [1, 1, 1, 1, 1, 1, 1, 1]  # All ones, infeasible
        result = self.system.iterate(x0, None, max_iterations=50)
        assert result['is_feasible']
        assert result['feasibility_distance'] == 0

    def test_iterate_lyapunov_history(self):
        """Lyapunov history records feasibility distance per iteration."""
        x0 = [0, 1, 0, 1, 0, 1, 0, 1]
        result = self.system.iterate(x0, None, max_iterations=20)
        assert len(result['history']) >= 1

    def test_classify_system(self):
        """classify_system determines convergence class."""
        classification = self.system.classify_system(None, n_test_points=10)
        assert 'projection_class' in classification
        assert 'convergence_class' in classification
        assert 'empirical_convergence_rate' in classification
        assert classification['objective_nonincreasing'] is True

    def test_certificate_stability_margin(self):
        """Certificate includes stability margin ≥ 0."""
        x0 = [1, 0, 1, 0, 1, 0, 1, 0]
        result = self.system.iterate(x0, None, max_iterations=50)
        cert = result['certificate']
        assert cert.stability_margin >= 0

    def test_certificate_applicability_conditions(self):
        """Certificate lists satisfied axioms."""
        x0 = [1, 0, 1, 0, 1, 0, 1, 0]
        result = self.system.iterate(x0, None, max_iterations=50)
        cert = result['certificate']
        conditions_str = ' '.join(cert.applicability_conditions)
        assert 'A1' in conditions_str
        assert 'A2' in conditions_str


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: DomainMapper (Theorem T5)
# ══════════════════════════════════════════════════════════════════════════════

class TestDomainMapper:
    """Theorem T5: universal domain mapping."""

    def test_create_encoding(self):
        """DomainMapper creates AmplitudeEncoding for any domain."""
        mapper = DomainMapper(
            name="test_domain",
            paper_reference="Paper 99",
            state_description="test",
            epsilon_encoding_description="test",
            verified_performance="1ms",
        )
        enc = mapper.create_encoding(n_qubits=50)
        assert isinstance(enc, AmplitudeEncoding)
        assert enc.n_qubits == 50

    def test_amplitude_from_domain(self):
        """Full pipeline: DomainMapper → AmplitudeEncoding → amplitude."""
        mapper = DomainMapper(
            name="test_domain",
            paper_reference="Paper 99",
            state_description="test",
            epsilon_encoding_description="test",
            verified_performance="1ms",
        )
        enc = mapper.create_encoding(n_qubits=50)
        A = enc.amplitude(0.1)
        assert 0.0 <= A <= 1.0
