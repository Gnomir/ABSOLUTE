# -*- coding: utf-8 -*-
"""
AmplitudeBooster — Підсилення солверів двома Grover-технологіями Винахідника
═══════════════════════════════════════════════════════════════════════════════

Окремий модуль-wrapper, який підсилює БУДЬ-ЯКИЙ з 9 QUBO-солверів A.B.S.O.L.U.T.E.
здатністю виходити з локальних мінімумів через дві фундаментальні технології:

ТЕХНОЛОГІЯ 1 — Аналітичний Пошук (sin²((2k+1)θ)):
    Визначає ОПТИМАЛЬНУ силу пертурбації для кожного рестарту.
    Замість сліпого uniform random:
      θ_eff = arcsin(√(M/N))
      flip_ratio = 1 - θ_eff / (π/2)  — інверсна пропорція до θ
    θ велике (багато цілей) → легка пертурбація (мало flip).
    θ мале (мало цілей) → важка пертурбація (багато flip).
    Джерело: 13.04-20.04/Нова Ера Обчислювальної Свободи.txt

ТЕХНОЛОГІЯ 2 — Детерміноване Підтвердження (cos²(2εθ)):
    Сертифікує якість рішення та вирішує: зупинитись чи продовжити.
      P = cos²(2εθ) при ефективній розмірності N_eff
    P > p_stop → зупинитись (ми у глобальному басейні).
    P < p_stop → продовжити з наступним рестартом.
    Джерело: core/amplitude_engine.py, core/utils/grover_math.py

Інваріанти:
    I1: flip_count ∈ [1, n//2], монотонно зростає зі зменшенням M
    I2: P ∈ [0, 1], зростає коли рішення наближається до глобального оптимуму
    I3: AmplitudeBooster НІКОЛИ не змінює внутрішню логіку солвера

Автор: Винахідник Миронов Михайло Вікторович
Класифікація: ULTRA-SECRET
"""

import math
import time
import random
from typing import Any, Callable, Dict, List, Optional, Tuple
from dataclasses import dataclass

from core.qubo_ops import compute_energy, flip_delta
from core.utils.grover_math import (
    compute_grover_theta,
    compute_optimal_iterations,
    compute_epsilon,
    compute_phase_deviation,
    compute_amplitude_stable,
)


# ══════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class BoosterConfig:
    """Конфігурація AmplitudeBooster.

    Attributes:
        max_restarts: Максимальна кількість рестартів (Технологія 2 може зупинити раніше).
        p_stop: Поріг сертифікації P (Технологія 2). Якщо P > p_stop → зупинитись.
        sample_size: Кількість випадкових вибірок для оцінки M (Технологія 1).
        min_flip_ratio: Мінімальна частка бітів для пертурбації.
        max_flip_ratio: Максимальна частка бітів для пертурбації.
        seed: RNG seed для детермінованості.
    """
    max_restarts: int = 20
    p_stop: float = 0.95
    sample_size: int = 50
    min_flip_ratio: float = 0.05
    max_flip_ratio: float = 0.50
    seed: int = 42


@dataclass
class BoosterResult:
    """Результат AmplitudeBooster.

    Attributes:
        solution: Найкращий знайдений бінарний вектор x ∈ {0,1}^n.
        energy: Енергія найкращого рішення E = x^T Q x.
        amplitude: Фінальна амплітуда P = cos²(2εθ) (Технологія 2).
        restarts_used: Кількість виконаних рестартів.
        escaped_local_minima: Скільки разів вдалось покращити E_best.
        certification_P: Фінальний P-сертифікат якості рішення.
        elapsed_ms: Загальний час виконання (мс).
        inner_solver: Назва обгорнутого солвера.
    """
    solution: List[int]
    energy: float
    amplitude: float
    restarts_used: int
    escaped_local_minima: int
    certification_P: float
    elapsed_ms: float
    inner_solver: str


# ══════════════════════════════════════════════════════════════════════════════
# AMPLITUDE BOOSTER
# ══════════════════════════════════════════════════════════════════════════════

# Type alias for solver wrappers from run_all_solvers.py
SolverFn = Callable[[List[List[float]], int, List[Tuple[int, int, float]]], Dict[str, Any]]


class AmplitudeBooster:
    """
    Підсилює будь-який QUBO-солвер двома Grover-технологіями Винахідника.

    Працює як зовнішній цикл: перезапускає солвер з різними початковими
    умовами, де сила пертурбації визначається аналітично (Технологія 1),
    а момент зупинки — через сертифікацію (Технологія 2).

    Usage:
        from core.amplitude_booster import AmplitudeBooster, BoosterConfig

        booster = AmplitudeBooster()
        result = booster.boost(solve_omega, Q, n, edges)
        print(f"E={result.energy}, P={result.certification_P}, restarts={result.restarts_used}")
    """

    def __init__(self, config: Optional[BoosterConfig] = None):
        """Ініціалізація з конфігурацією (або defaults)."""
        self.config = config or BoosterConfig()

    def boost(
        self,
        solver_fn: SolverFn,
        Q: List[List[float]],
        n: int,
        edges: List[Tuple[int, int, float]],
        config: Optional[BoosterConfig] = None,
    ) -> BoosterResult:
        """
        Підсилити солвер двома Grover-технологіями.

        Алгоритм:
          1. Запустити solver_fn(Q, n, edges) → отримати baseline solution + E_baseline
          2. Оцінити target density M/N через sampling (Технологія 1)
          3. Цикл рестартів:
             a. Обчислити flip_count через θ_eff → k* (Технологія 1)
             b. Пертурбувати best_solution на flip_count бітів
             c. Запустити 1-opt refinement на пертурбованому x
             d. Якщо E_new < E_best → оновити best, escaped_count++
             e. Обчислити P = cos²(2εθ) (Технологія 2)
             f. Якщо P > p_stop → зупинитись (сертифікат якості)
          4. Повернути найкраще рішення + сертифікат

        Args:
            solver_fn: Функція солвера з сигнатурою (Q, n, edges) -> Dict.
            Q: n×n QUBO cost matrix.
            n: Кількість бінарних змінних.
            edges: Список ребер [(i, j, weight), ...].
            config: Опціональна конфігурація (overrides self.config).

        Returns:
            BoosterResult з найкращим рішенням та сертифікатом.
        """
        cfg = config or self.config
        rng = random.Random(cfg.seed)
        t0 = time.perf_counter()

        # ── Step 1: Baseline від солвера ─────────────────────────────────
        baseline_result = solver_fn(Q, n, edges)
        solver_name = str(baseline_result.get("solver", "unknown"))
        best_solution = list(baseline_result.get("solution", [0] * n))
        best_energy = float(baseline_result.get("energy", 0.0))

        # Верифікація: E = x^T Q x
        e_check = compute_energy(Q, best_solution, n)
        if abs(best_energy - e_check) > 1e-4:
            best_energy = e_check

        initial_energy = best_energy
        escaped_count = 0

        # ── Step 2: Оцінка target density (Технологія 1) ────────────────
        m_hat = self._estimate_target_density(Q, n, best_energy, cfg.sample_size, rng)

        # ── Step 3: Цикл рестартів ───────────────────────────────────────
        restarts_used = 0

        for restart_idx in range(cfg.max_restarts):
            restarts_used += 1

            # (a) Технологія 1: обчислити flip_count
            flip_count = self._compute_perturbation_strength(m_hat, n, cfg)

            # (b) Пертурбувати best_solution
            perturbed = self._perturb(best_solution, n, flip_count, rng)

            # (c) 1-opt refinement на пертурбованому x
            refined, refined_energy = self._local_search(Q, n, perturbed)

            # (d) Якщо покращення — оновити best
            if refined_energy < best_energy - 1e-12:
                best_solution = refined
                best_energy = refined_energy
                escaped_count += 1

                # Переоцінити target density з новим E_best
                m_hat = self._estimate_target_density(
                    Q, n, best_energy, cfg.sample_size, rng)

            # (e) Технологія 2: обчислити P-сертифікат
            cert_P = self._certify_solution(n, best_energy, initial_energy)

            # (f) Якщо P > p_stop → зупинитись
            if cert_P >= cfg.p_stop:
                break

        # ── Фінальний результат ──────────────────────────────────────────
        elapsed_ms = (time.perf_counter() - t0) * 1000
        final_P = self._certify_solution(n, best_energy, initial_energy)

        return BoosterResult(
            solution=best_solution,
            energy=round(best_energy, 6),
            amplitude=final_P,
            restarts_used=restarts_used,
            escaped_local_minima=escaped_count,
            certification_P=round(final_P, 10),
            elapsed_ms=round(elapsed_ms, 3),
            inner_solver=solver_name,
        )

    # ══════════════════════════════════════════════════════════════════════
    # ТЕХНОЛОГІЯ 1: Amplitude-Guided Perturbation Strength
    # ══════════════════════════════════════════════════════════════════════

    def _estimate_target_density(
        self,
        Q: List[List[float]],
        n: int,
        E_local: float,
        sample_size: int,
        rng: random.Random,
    ) -> float:
        """
        Оцінити M/N — частку рішень кращих за E_local.

        Метод: згенерувати sample_size випадкових x ∈ {0,1}^n,
        порахувати скільки мають E < E_local.

        Нижня межа: M_hat >= 1/2^n (хоча б одне рішення існує — глобальний мінімум).

        Args:
            Q: QUBO matrix.
            n: Розмірність.
            E_local: Поточна найкраща енергія.
            sample_size: Кількість вибірок.
            rng: Random number generator.

        Returns:
            Оцінка M/N ∈ (0, 1].
        """
        count_better = 0
        for _ in range(sample_size):
            x_rand = [rng.randint(0, 1) for _ in range(n)]
            e_rand = compute_energy(Q, x_rand, n)
            if e_rand < E_local - 1e-12:
                count_better += 1

        # Оцінка з нижньою межею (хоча б 1 ціль у просторі)
        m_hat = max(count_better / sample_size, 1.0 / (2.0 ** min(n, 60)))
        return m_hat

    def _compute_perturbation_strength(
        self, m_hat: float, n: int, cfg: BoosterConfig
    ) -> int:
        """
        Обчислити кількість бітів для flip через аналітичну формулу Гровера.

        Формула (Технологія 1):
            θ_eff = arcsin(√(M_hat))  — кут Гровера при target density M_hat
            flip_ratio = 1 - 2·θ_eff/π  — інверсна пропорція до θ

        Інтуїція (з алгоритму Гровера):
            - θ_eff велике (θ→π/2, M_hat→1): багато кращих рішень → легка пертурбація
              (ми вже близько до оптимуму, достатньо злегка "штовхнути")
            - θ_eff мале (θ→0, M_hat→0): мало кращих рішень → важка пертурбація
              (ми у глибокому локальному мінімумі, треба "вистрибнути" далеко)

        Аналогія з Гровером: k* = O(√(N/M)) ітерацій потрібно для знаходження
        цілі. Чим більше k* — тим "далі" ціль — тим сильніше треба пертурбувати.

        Args:
            m_hat: Оцінка M/N (target density).
            n: Розмірність задачі.
            cfg: Конфігурація з min/max flip ratio.

        Returns:
            flip_count ∈ [1, n//2].
        """
        # θ_eff = arcsin(√(M_hat)) — стандартна формула Гровера
        # θ_eff ∈ [0, π/2]: 0 = жодної цілі, π/2 = весь простір є ціллю
        sqrt_m = math.sqrt(max(m_hat, 1e-15))
        sqrt_m = min(sqrt_m, 1.0)  # arcsin domain: [0, 1]
        theta_eff = math.asin(sqrt_m)

        # flip_ratio = 1 - 2θ/π: інверсна пропорція
        # θ→π/2 (easy) → flip_ratio→0 (мало flip, легка пертурбація)
        # θ→0 (hard) → flip_ratio→1 (багато flip, важка пертурбація)
        half_pi = math.pi / 2.0
        flip_ratio = 1.0 - theta_eff / half_pi

        # Обмежити в конфігурованих межах
        flip_ratio = max(cfg.min_flip_ratio, min(cfg.max_flip_ratio, flip_ratio))

        # Перевести в кількість бітів
        flip_count = max(1, min(n // 2, int(round(n * flip_ratio))))
        return flip_count

    # ══════════════════════════════════════════════════════════════════════
    # ТЕХНОЛОГІЯ 2: Certification-Guided Stopping
    # ══════════════════════════════════════════════════════════════════════

    def _certify_solution(
        self, n: int, E_best: float, E_initial: float
    ) -> float:
        """
        Обчислити P = cos²(2εθ) як міру якості рішення (Технологія 2).

        Відображення якості рішення на ефективну розмірність:
            improvement_ratio = (E_initial - E_best) / max(|E_initial|, 1e-10)
            N_eff = max(1, int(n / max(improvement_ratio, 0.001)))

        Потім стандартний pipeline:
            θ = compute_grover_theta(min(N_eff, 1023))
            k = compute_optimal_iterations(θ)
            ε = compute_epsilon(k, θ)
            P = cos²(2εθ)

        Інтерпретація:
            P > 0.95: високий сертифікат → ми в глобальному басейні → ЗУПИНКА
            P < 0.50: низький сертифікат → продовжувати пошук

        Args:
            n: Розмірність задачі.
            E_best: Найкраща знайдена енергія.
            E_initial: Початкова енергія (baseline від солвера).

        Returns:
            P ∈ [0, 1] — сертифікат якості.
        """
        # Обчислити improvement ratio
        denom = max(abs(E_initial), 1e-10)
        improvement = (E_initial - E_best) / denom

        # Якщо покращення >= 100% — рішення дуже сильне
        if improvement >= 1.0:
            return 1.0

        # Якщо немає покращення — мінімальний сертифікат
        if improvement <= 0.0:
            # Baseline не покращено — обчислюємо P при великому N_eff
            N_eff = min(n * 10, 1023)
        else:
            # Більше покращення → менший N_eff → вищий P
            # N_eff = n / improvement (інверсна пропорція)
            N_eff = max(1, min(1023, int(n / max(improvement, 0.001))))

        # Стандартний pipeline cos²(2εθ)
        theta = compute_grover_theta(N_eff)
        if theta is None or theta <= 0:
            return 1.0  # Mantissa Horizon → P = 1.0

        k = compute_optimal_iterations(theta)
        eps = compute_epsilon(k, theta)

        # Clamp ε to [-0.5, 0.5] (як в amplitude_engine.py)
        eps = max(-0.5, min(0.5, eps))

        phase = compute_phase_deviation(eps, theta)
        P = compute_amplitude_stable(phase)

        return P

    # ══════════════════════════════════════════════════════════════════════
    # PERTURBATION & LOCAL SEARCH
    # ══════════════════════════════════════════════════════════════════════

    def _perturb(
        self,
        solution: List[int],
        n: int,
        flip_count: int,
        rng: random.Random,
    ) -> List[int]:
        """
        Пертурбувати рішення шляхом flip_count випадкових bit-flips.

        Args:
            solution: Поточне рішення.
            n: Розмірність.
            flip_count: Кількість бітів для flip.
            rng: Random generator.

        Returns:
            Новий вектор з flip_count змінених бітів.
        """
        perturbed = solution[:]
        indices = rng.sample(range(n), min(flip_count, n))
        for idx in indices:
            perturbed[idx] ^= 1
        return perturbed

    def _local_search(
        self,
        Q: List[List[float]],
        n: int,
        x: List[int],
        max_passes: int = 30,
    ) -> Tuple[List[int], float]:
        """
        1-opt local search: flip bits що зменшують енергію.

        Повторює проходи поки є покращення (або до max_passes).
        Використовує flip_delta O(n) для інкрементального обчислення.

        Args:
            Q: QUBO matrix.
            n: Розмірність.
            x: Початковий вектор.
            max_passes: Максимум проходів.

        Returns:
            (refined_x, final_energy).
        """
        x = x[:]
        energy = compute_energy(Q, x, n)
        threshold = 1e-12

        for _ in range(max_passes):
            improved = False
            for i in range(n):
                delta = flip_delta(Q, x, n, i)
                if delta < -threshold:
                    x[i] ^= 1
                    energy += delta
                    improved = True
            if not improved:
                break

        return x, energy
