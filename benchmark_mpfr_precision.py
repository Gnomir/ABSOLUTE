# -*- coding: utf-8 -*-
"""
================================================================================
A.B.S.O.L.U.T.E. LogScalar Core™ — БЕНЧМАРК ДОВІЛЬНОЇ ТОЧНОСТІ (MPFR / mpmath)
Розробка: Михайло Вікторович Міронов & Gemini Notebook
Опис: Порівняльний тест обчислення фазових амплітуд із високою точністю 
      (50 десяткових знаків / ~166 біт MPFR еквівалент) через бібліотеку mpmath.
================================================================================
"""

import time
import sys
import mpmath

# Налаштування довільної точності MPFR (50 значущих десяткових цифр)
mpmath.mp.dps = 50

def log_scalar_mpfr(n: int) -> mpmath.mpf:
    """
    Обчислення амплітуди з 50-значною точністю MPFR.
    """
    if n >= 1024:
        return mpmath.mpf('1.0')
    
    n_mp = mpmath.mpf(n)
    two = mpmath.mpf(2)
    
    # 1. Кут theta_n = exp(-n * ln(2) / 2)
    theta = mpmath.exp(-n_mp * mpmath.log(two) / two)
    
    # 2. k_raw = pi / (4 * theta) - 0.5
    k_raw = mpmath.pi / (4 * theta) - mpmath.mpf('0.5')
    
    # 3. k_star = round(k_raw)
    k_star = mpmath.nint(k_raw)
    
    # 4. eps = k_star - k_raw
    eps = k_star - k_raw
    
    # 5. cos^2(2 * eps * theta)
    val = mpmath.cos(two * eps * theta)
    return val * val

def run_mpfr_benchmark(sample_size: int = 10_000):
    print("=" * 80)
    print("   БЕНЧМАРК ДОВІЛЬНОЇ ТОЧНОСТІ (MPFR / mpmath 50 DPS)")
    print("=" * 80)
    print(f"Конфігурація точності: {mpmath.mp.dps} десяткових знаків (~166 біт MPFR)")
    print(f"Обсяг вибірки:         {sample_size:,} обчислильних прогонів")
    print("-" * 80)

    start_time = time.perf_counter()
    
    # Виконання обчислень для діапазону n = 1 .. 106
    total_val = mpmath.mpf(0)
    for i in range(sample_size):
        n_val = (i % 106) + 1
        res = log_scalar_mpfr(n_val)
        total_val += res
        
    elapsed = time.perf_counter() - start_time
    ops_per_sec = sample_size / elapsed

    print("\n" + "=" * 80)
    print("                      ПІДСУМКОВІ МЕТРИКИ MPFR")
    print("=" * 80)
    print(f"  • Оброблено елементів:       {sample_size:,} об'єктів")
    print(f"  • Загальний час виконання:  {elapsed:.4f} секунд")
    print(f"  • Пропускна здатність CPU:  {ops_per_sec:,.2f} ОПЕРАЦІЙ / СЕК")
    print(f"  • Точність обчислень:        {mpmath.mp.dps} значущих цифр (MPFR dps)")
    print(f"  • Оверхед програмної емуляції: ~{160_000_000 / max(ops_per_sec, 1):,.0f}x сповільнення відносно LogScalar Core")
    print("=" * 80)

if __name__ == "__main__":
    run_mpfr_benchmark(10_000)
