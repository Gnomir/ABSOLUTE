#!/usr/bin/env python3
"""
A.B.S.O.L.U.T.E. Benchmark Script for Local Hardware
----------------------------------------------------
Цей скрипт призначений для запуску безпосередньо на вашому власному ноутбуці/комп'ютері.
Він проводить точні заміри швидкості обчислювального ядра та фіксує параметри вашого заліза.

Інструкція із запуску:
    python3 run_on_my_laptop.py
"""

import sys
import os
import time
import math
import platform
import multiprocessing

# Спроба імпорту NumPy (якщо встановлено, використовується векторизація SIMD)
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


def get_hardware_info():
    info = {
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "arch": platform.machine(),
        "processor": platform.processor() or "Unknown CPU",
        "cores": multiprocessing.cpu_count(),
    }
    # Додаткова спроба визначити модель CPU та RAM
    try:
        import psutil
        info["ram_gb"] = round(psutil.virtual_memory().total / (1024**3), 2)
    except Exception:
        info["ram_gb"] = "N/A (psutil не встановлено)"
    return info


def scalar_grover_score(n: float) -> float:
    """Чиста математична формула O(1) P = cos²(2εθ) у чистому Python."""
    if n > 1023.0:
        return 1.0
    
    ln2 = 0.6931471805599453
    pi_2 = 1.5707963267948966
    pi_4 = 0.7853981633974483
    
    if n <= 53.0:
        size_n = 2.0**n
        theta = math.asin(math.sqrt(1.0 / size_n))
    else:
        log_theta = -0.5 * n * ln2
        theta = math.exp(log_theta)
        
    if theta <= 0.0:
        return 1.0
        
    k_raw = pi_4 / theta - 0.5
    k_star = round(k_raw)
    eps = k_star - k_raw
    
    phase_dev = abs(2.0 * eps * theta)
    phase_dev_clamped = min(phase_dev, pi_2)
    return math.cos(phase_dev_clamped)**2


def run_benchmarks():
    print("=" * 70)
    print("   A.B.S.O.L.U.T.E. — ЛОКАЛЬНИЙ БЕНЧМАРК НА ВАШОМУ НОУТБУЦІ")
    print("=" * 70)
    
    hw = get_hardware_info()
    print(f"ОС / Ядро:       {hw['os']}")
    print(f"Версія Python:   {hw['python']}")
    print(f"Архітектура:     {hw['arch']}")
    print(f"Процесор:        {hw['processor']}")
    print(f"Логічних ядер:   {hw['cores']}")
    print(f"Оперативна RAM:  {hw['ram_gb']} GB")
    print(f"Модуль NumPy:    {'Доступний (SIMD векторизація)' if HAS_NUMPY else 'Відсутній (тільки скалярний режим)'}")
    print("-" * 70)
    
    results_summary = []
    
    # -------------------------------------------------------------
    # [1] Скалярний тест Python (1,000,000 викликів)
    # -------------------------------------------------------------
    n_samples = 1_000_000
    print(f"\n[1/4] Запуск скалярного тесту O(1) на {n_samples:,} викликів (чистий Python)...")
    
    t0 = time.perf_counter()
    for i in range(n_samples):
        _ = scalar_grover_score(78.0)
    t1 = time.perf_counter()
    
    dt_scalar = (t1 - t0) * 1000.0
    tp_scalar = n_samples / (t1 - t0)
    lat_ns = ((t1 - t0) / n_samples) * 1e9
    
    print(f"   ✓ Загальний час:       {dt_scalar:.2f} мс ({t1-t0:.4f} с)")
    print(f"   ✓ Затримка 1 виклику: {lat_ns:.1f} нс")
    print(f"   ✓ Пропускна здатність: {tp_scalar:,.0f} операцій/сек")
    results_summary.append(("Скалярний O(1) Python (1 млн)", dt_scalar, tp_scalar))
    
    # -------------------------------------------------------------
    # [2] Векторизований тест NumPy (якщо доступний)
    # -------------------------------------------------------------
    if HAS_NUMPY:
        print(f"\n[2/4] Запуск векторизованого тесту SIMD на {n_samples:,} елементів (NumPy)...")
        n_arr = np.full(n_samples, 78.0, dtype=np.float64)
        
        t0 = time.perf_counter()
        ln2 = 0.6931471805599453
        pi_2 = 1.5707963267948966
        pi_4 = 0.7853981633974483
        
        log_theta = -0.5 * n_arr * ln2
        theta = np.exp(log_theta)
        k_raw = pi_4 / theta - 0.5
        k_star = np.round(k_raw)
        eps = k_star - k_raw
        phase_dev = np.abs(2.0 * eps * theta)
        phase_dev_clamped = np.minimum(phase_dev, pi_2)
        p_scores = np.cos(phase_dev_clamped) ** 2
        t1 = time.perf_counter()
        
        dt_numpy = (t1 - t0) * 1000.0
        tp_numpy = n_samples / (t1 - t0)
        
        print(f"   ✓ Загальний час:       {dt_numpy:.2f} мс ({t1-t0:.4f} с)")
        print(f"   ✓ Пропускна здатність: {tp_numpy:,.0f} елементів/сек")
        results_summary.append(("Векторний SIMD NumPy (1 млн)", dt_numpy, tp_numpy))
        
        # -------------------------------------------------------------
        # [3] 64-бітний бітмасковий фільтр (1,000,000 та 10,000,000)
        # -------------------------------------------------------------
        print(f"\n[3/4] Запуск 64-бітного бітмаскового фільтра (1,000,000 сполук)...")
        np.random.seed(42)
        bitmasks = np.random.randint(0, 0xFFFFFFFFFFFFFFFF, size=n_samples, dtype=np.uint64)
        required_mask = np.uint64(0b01111)
        
        t0 = time.perf_counter()
        passed = (bitmasks & required_mask) == required_mask
        t1 = time.perf_counter()
        
        dt_mask = (t1 - t0) * 1000.0
        tp_mask = n_samples / (t1 - t0)
        passed_count = int(np.sum(passed))
        
        print(f"   ✓ Пройшли фільтрацію:  {passed_count:,} ({passed_count/n_samples*100:.2f}%)")
        print(f"   ✓ Час обробки:          {dt_mask:.2f} мс ({t1-t0:.4f} с)")
        print(f"   ✓ Пропускна здатність: {tp_mask:,.0f} сполук/сек")
        results_summary.append(("Бітмасковий фільтр (1 млн)", dt_mask, tp_mask))
        
        # Масштабний замір на 10 мільйонів сполук
        n_big = 10_000_000
        print(f"\n[4/4] Запуск векторизованого тесту на 10,000,000 сполук...")
        bitmasks_10m = np.random.randint(0, 0xFFFFFFFFFFFFFFFF, size=n_big, dtype=np.uint64)
        
        t0 = time.perf_counter()
        passed_10m = (bitmasks_10m & required_mask) == required_mask
        t1 = time.perf_counter()
        
        dt_10m = (t1 - t0) * 1000.0
        tp_10m = n_big / (t1 - t0)
        print(f"   ✓ Час обробки 10 МЛН:  {dt_10m:.2f} мс ({t1-t0:.4f} с)")
        print(f"   ✓ Пропускна здатність: {tp_10m:,.0f} сполук/сек")
        results_summary.append(("Бітмасковий фільтр (10 млн)", dt_10m, tp_10m))
    else:
        print("\n[Пропущено 2-4] Встановіть 'pip install numpy' для вимірювання SIMD векторизації.")

    print("\n" + "=" * 70)
    print("                    ПІДСУМКОВИЙ ЗВІТ ДЛЯ ВАШОГО CPU")
    print("=" * 70)
    for title, dt, tp in results_summary:
        print(f"• {title:<35} | Час: {dt:>8.2f} мс | Швидкість: {tp:>15,.0f} оп/сек")
    print("=" * 70)
    
    # Збереження текстового логу поруч зі скриптом
    report_filename = "my_laptop_benchmark_results.txt"
    with open(report_filename, "w", encoding="utf-8") as f:
        f.write("A.B.S.O.L.U.T.E. LOCAL HARDWARE BENCHMARK REPORT\n")
        f.write(f"Date/Time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"OS: {hw['os']}\n")
        f.write(f"Python: {hw['python']}\n")
        f.write(f"CPU Cores: {hw['cores']}\n")
        f.write(f"RAM: {hw['ram_gb']} GB\n\n")
        for title, dt, tp in results_summary:
            f.write(f"{title}: {dt:.2f} ms | {tp:,.0f} ops/sec\n")
            
    print(f"\n✓ Звіт збережено у файл: {os.path.abspath(report_filename)}")


if __name__ == "__main__":
    run_benchmarks()
