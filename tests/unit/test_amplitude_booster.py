# -*- coding: utf-8 -*-
"""
Tests for AmplitudeBooster — двотехнологічний підсилювач солверів.

Тести:
  1. test_perturbation_strength_monotonic: більше M → менший flip_count
  2. test_certification_improves_with_energy: кращий E → вищий P
  3. test_booster_improves_baseline: AmplitudeBooster дає E <= baseline
  4. test_determinism: fixed seed → однаковий результат двічі
  5. test_respects_max_restarts: не перевищує config.max_restarts
  6. test_stops_on_high_P: зупиняється раніше коли P > p_stop
"""
import sys
import random
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.amplitude_booster import AmplitudeBooster, BoosterConfig, BoosterResult
from core.qubo_ops import compute_energy


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _generate_qubo(n: int, seed: int = 42):
    """Generate a random symmetric QUBO matrix."""
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        Q[i][i] = rng.uniform(-2.0, 2.0)
        for j in range(i + 1, n):
            val = rng.uniform(-1.0, 1.0)
            Q[i][j] = val
            Q[j][i] = val
    return Q


def _edges_from_qubo(Q, n):
    """Derive edge list from QUBO off-diagonal."""
    return [(i, j, Q[i][j]) for i in range(n)
            for j in range(i + 1, n) if Q[i][j] != 0.0]


def _dummy_solver(Q, n, edges):  # type: ignore[override]
    """Minimal solver: greedy bit-set, no refinement (intentionally weak)."""
    x = [0] * n
    for i in range(n):
        contrib = Q[i][i]
        for j in range(i):
            contrib += (Q[j][i] + Q[i][j]) * x[j]
        if contrib < 0:
            x[i] = 1
    energy: float = compute_energy(Q, x, n)
    return {"solver": "DummySolver", "energy": energy, "solution": x,
            "amplitude": 0.5, "elapsed_ms": 0.1}


# ══════════════════════════════════════════════════════════════════════════════
# TEST 1: Perturbation strength monotonicity (Технологія 1)
# ══════════════════════════════════════════════════════════════════════════════

class TestPerturbationStrength:
    """Інваріант I1: більше M/N → менший flip_count (і навпаки)."""

    def test_perturbation_strength_monotonic(self):
        """More targets (high M/N) → fewer flips (light perturbation)."""
        booster = AmplitudeBooster()
        cfg = booster.config
        n = 50

        # M/N = 0.5 (many targets) → should give small flip_count
        flip_high_m = booster._compute_perturbation_strength(0.5, n, cfg)

        # M/N = 0.01 (few targets) → should give larger flip_count
        flip_low_m = booster._compute_perturbation_strength(0.01, n, cfg)

        # M/N = 0.0001 (very few targets) → even larger
        flip_very_low_m = booster._compute_perturbation_strength(0.0001, n, cfg)

        # Monotonicity: flip_high_m <= flip_low_m <= flip_very_low_m
        assert flip_high_m <= flip_low_m, (
            f"High M should give fewer flips: {flip_high_m} > {flip_low_m}")
        assert flip_low_m <= flip_very_low_m, (
            f"Lower M should give more flips: {flip_low_m} > {flip_very_low_m}")

        # All in valid range
        assert 1 <= flip_high_m <= n // 2
        assert 1 <= flip_low_m <= n // 2
        assert 1 <= flip_very_low_m <= n // 2


# ══════════════════════════════════════════════════════════════════════════════
# TEST 2: Certification improves with energy (Технологія 2)
# ══════════════════════════════════════════════════════════════════════════════

class TestCertification:
    """Інваріант I2: кращий E → вищий P."""

    def test_certification_improves_with_energy(self):
        """Better energy improvement → higher certification P."""
        booster = AmplitudeBooster()
        n = 20
        E_initial = -5.0

        # Невелике покращення
        P_small = booster._certify_solution(n, E_best=-6.0, E_initial=E_initial)

        # Значне покращення
        P_large = booster._certify_solution(n, E_best=-15.0, E_initial=E_initial)

        # Більше покращення → вищий P
        assert P_large >= P_small, (
            f"Larger improvement should give higher P: {P_large} < {P_small}")

        # P завжди в [0, 1]
        assert 0.0 <= P_small <= 1.0
        assert 0.0 <= P_large <= 1.0

    def test_no_improvement_gives_lower_P(self):
        """No improvement (E_best == E_initial) → lower P."""
        booster = AmplitudeBooster()
        n = 20
        E_initial = -10.0

        # Немає покращення
        P_none = booster._certify_solution(n, E_best=E_initial, E_initial=E_initial)

        # Є покращення
        P_some = booster._certify_solution(n, E_best=-15.0, E_initial=E_initial)

        assert P_some >= P_none, (
            f"Some improvement should have higher P: {P_some} < {P_none}")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 3: Booster improves baseline
# ══════════════════════════════════════════════════════════════════════════════

class TestBoosterImproves:
    """AmplitudeBooster дає E <= baseline (або рівне)."""

    def test_booster_improves_baseline(self):
        """Boosted result should be <= greedy baseline energy."""
        n = 20
        Q = _generate_qubo(n, seed=77)
        edges = _edges_from_qubo(Q, n)

        # Baseline без booster
        baseline = _dummy_solver(Q, n, edges)
        baseline_energy = float(baseline["energy"])

        # З booster
        booster = AmplitudeBooster(BoosterConfig(max_restarts=10, seed=42))
        result = booster.boost(_dummy_solver, Q, n, edges)

        # Booster має дати рівне або краще
        assert result.energy <= baseline_energy + 1e-10, (
            f"Booster energy {result.energy} > baseline {baseline_energy}")

        # Результат має бути валідний
        assert len(result.solution) == n
        assert all(v in (0, 1) for v in result.solution)

        # Верифікація: E == x^T Q x
        e_verify = compute_energy(Q, result.solution, n)
        assert abs(result.energy - e_verify) < 1e-4, (
            f"Energy mismatch: reported={result.energy}, computed={e_verify}")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 4: Determinism
# ══════════════════════════════════════════════════════════════════════════════

class TestDeterminism:
    """Fixed seed → ідентичний результат."""

    def test_determinism(self):
        """Same seed → identical energy and solution."""
        n = 15
        Q = _generate_qubo(n, seed=99)
        edges = _edges_from_qubo(Q, n)
        cfg = BoosterConfig(max_restarts=5, seed=42)

        booster1 = AmplitudeBooster(cfg)
        result1 = booster1.boost(_dummy_solver, Q, n, edges)

        booster2 = AmplitudeBooster(cfg)
        result2 = booster2.boost(_dummy_solver, Q, n, edges)

        assert result1.energy == result2.energy, (
            f"Non-deterministic: {result1.energy} != {result2.energy}")
        assert result1.solution == result2.solution
        assert result1.restarts_used == result2.restarts_used


# ══════════════════════════════════════════════════════════════════════════════
# TEST 5: Respects max_restarts
# ══════════════════════════════════════════════════════════════════════════════

class TestMaxRestarts:
    """Не перевищує config.max_restarts."""

    def test_respects_max_restarts(self):
        """restarts_used <= max_restarts."""
        n = 10
        Q = _generate_qubo(n, seed=55)
        edges = _edges_from_qubo(Q, n)

        cfg = BoosterConfig(max_restarts=3, p_stop=0.9999, seed=42)
        booster = AmplitudeBooster(cfg)
        result = booster.boost(_dummy_solver, Q, n, edges)

        assert result.restarts_used <= cfg.max_restarts, (
            f"Used {result.restarts_used} > max {cfg.max_restarts}")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 6: Stops on high P
# ══════════════════════════════════════════════════════════════════════════════

class TestStopsOnHighP:
    """Зупиняється раніше коли P > p_stop."""

    def test_stops_on_high_P(self):
        """Low p_stop → fewer restarts (stops earlier)."""
        n = 20
        Q = _generate_qubo(n, seed=33)
        edges = _edges_from_qubo(Q, n)

        # Дуже низький поріг → зупиняється швидко
        cfg_low = BoosterConfig(max_restarts=20, p_stop=0.01, seed=42)
        booster_low = AmplitudeBooster(cfg_low)
        result_low = booster_low.boost(_dummy_solver, Q, n, edges)

        # Дуже високий поріг → більше рестартів
        cfg_high = BoosterConfig(max_restarts=20, p_stop=0.9999, seed=42)
        booster_high = AmplitudeBooster(cfg_high)
        result_high = booster_high.boost(_dummy_solver, Q, n, edges)

        # Низький поріг повинен дати менше рестартів
        assert result_low.restarts_used <= result_high.restarts_used, (
            f"Low p_stop used MORE restarts: {result_low.restarts_used} > {result_high.restarts_used}")
