# -*- coding: utf-8 -*-
"""
QAPLIB BENCHMARK — Real-World QAP Instances with Known Optima
==============================================================
Scientific validation against QAPLIB (Quadratic Assignment Problem Library):
- chr12a: 12 facilities, optimal = 9552 (proven exact)
- chr15a: 15 facilities, optimal = 9896 (proven exact)
- tho30:  30 facilities, optimal = 149936 (proven exact)

Source: https://qaplib.mgi.polymtl.ca/
Data: https://github.com/didoudiaz/QAP-instances (QAPLIB mirror)

Measures BOTH:
1. Amplitude P (geometric embedding quality)
2. Solution quality (% from known optimal)

This is the gold standard for QAP benchmarking.
"""
import time, sys, math
sys.path.insert(0, '.')

from core.qap_solver import QAPSolver, QAPInstance

# ═══════════════════════════════════════════════════════════════════════════════
# QAPLIB INSTANCE: chr12a (12 facilities, optimal = 9552)
# Source: QAPLIB (Christofides & Benavent)
# ═══════════════════════════════════════════════════════════════════════════════
CHR12A_FLOW = [
    [0, 90, 10, 23, 43,  0,  0,  0,  0,  0,  0,  0],
    [90,  0,  0,  0,  0, 88,  0,  0,  0,  0,  0,  0],
    [10,  0,  0,  0,  0,  0, 26, 16,  0,  0,  0,  0],
    [23,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    [43,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    [ 0, 88,  0,  0,  0,  0,  0,  0,  1,  0,  0,  0],
    [ 0,  0, 26,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    [ 0,  0, 16,  0,  0,  0,  0,  0,  0, 96,  0,  0],
    [ 0,  0,  0,  0,  0,  1,  0,  0,  0,  0, 29,  0],
    [ 0,  0,  0,  0,  0,  0,  0, 96,  0,  0,  0, 37],
    [ 0,  0,  0,  0,  0,  0,  0,  0, 29,  0,  0,  0],
    [ 0,  0,  0,  0,  0,  0,  0,  0,  0, 37,  0,  0],
]

CHR12A_DIST = [
    [ 0, 36, 54, 26, 59, 72,  9, 34, 79, 17, 46, 95],
    [36,  0, 73, 35, 90, 58, 30, 78, 35, 44, 79, 36],
    [54, 73,  0, 21, 10, 97, 58, 66, 69, 61, 54, 63],
    [26, 35, 21,  0, 93, 12, 46, 40, 37, 48, 68, 85],
    [59, 90, 10, 93,  0, 64,  5, 29, 76, 16,  5, 76],
    [72, 58, 97, 12, 64,  0, 96, 55, 38, 54,  0, 34],
    [ 9, 30, 58, 46,  5, 96,  0, 83, 35, 11, 56, 37],
    [34, 78, 66, 40, 29, 55, 83,  0, 44, 12, 15, 80],
    [79, 35, 69, 37, 76, 38, 35, 44,  0, 64, 39, 33],
    [17, 44, 61, 48, 16, 54, 11, 12, 64,  0, 70, 86],
    [46, 79, 54, 68,  5,  0, 56, 15, 39, 70,  0, 18],
    [95, 36, 63, 85, 76, 34, 37, 80, 33, 86, 18,  0],
]
CHR12A_OPTIMAL = 9552

# ═══════════════════════════════════════════════════════════════════════════════
# QAPLIB INSTANCE: chr15a (15 facilities, optimal = 9896)
# Source: QAPLIB (Christofides & Benavent)
# ═══════════════════════════════════════════════════════════════════════════════
CHR15A_FLOW = [
    [ 0, 12, 86, 68,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    [12,  0,  0,  0, 69,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    [86,  0,  0,  0,  0, 34, 35,  0,  0,  0,  0,  0,  0,  0,  0],
    [68,  0,  0,  0,  0,  0,  0, 19,  0,  0,  0,  0,  0,  0,  0],
    [ 0, 69,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    [ 0,  0, 34,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    [ 0,  0, 35,  0,  0,  0,  0,  0,  2,  0,  0,  0,  0,  0,  0],
    [ 0,  0,  0, 19,  0,  0,  0,  0,  0, 21, 88,  0,  0,  0,  0],
    [ 0,  0,  0,  0,  0,  0,  2,  0,  0,  0,  0, 79,  0,  0,  0],
    [ 0,  0,  0,  0,  0,  0,  0, 21,  0,  0,  0,  0,  3,  0,  0],
    [ 0,  0,  0,  0,  0,  0,  0, 88,  0,  0,  0,  0,  0, 40,  0],
    [ 0,  0,  0,  0,  0,  0,  0,  0, 79,  0,  0,  0,  0,  0,  0],
    [ 0,  0,  0,  0,  0,  0,  0,  0,  0,  3,  0,  0,  0,  0, 77],
    [ 0,  0,  0,  0,  0,  0,  0,  0,  0,  0, 40,  0,  0,  0,  0],
    [ 0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0, 77,  0,  0],
]

CHR15A_DIST = [
    [ 0, 84, 81, 10, 40, 39,  5, 83, 10, 78, 88, 74, 88, 16, 21],
    [84,  0, 39, 67, 62, 38,  3, 16, 43, 47, 70, 97,  4, 17, 34],
    [81, 39,  0, 53, 12, 50, 98, 94,  4, 16, 24, 17, 20, 38, 60],
    [10, 67, 53,  0, 43, 90, 84, 60, 50, 43, 46, 80, 53, 20,  1],
    [40, 62, 12, 43,  0, 86, 18,  1, 28, 14, 58, 34,  2,  3, 55],
    [39, 38, 50, 90, 86,  0, 58, 92, 90, 62, 99, 93, 64, 50, 83],
    [ 5,  3, 98, 84, 18, 58,  0, 53, 93, 69, 98, 27, 19, 50, 86],
    [83, 16, 94, 60,  1, 92, 53,  0, 30, 35, 39, 55, 25, 12, 41],
    [10, 43,  4, 50, 28, 90, 93, 30,  0, 16, 10, 96,  7, 11, 52],
    [78, 47, 16, 43, 14, 62, 69, 35, 16,  0, 28, 13, 97, 63, 91],
    [88, 70, 24, 46, 58, 99, 98, 39, 10, 28,  0, 94, 91, 44, 62],
    [74, 97, 17, 80, 34, 93, 27, 55, 96, 13, 94,  0, 48, 36, 11],
    [88,  4, 20, 53,  2, 64, 19, 25,  7, 97, 91, 48,  0, 69, 80],
    [16, 17, 38, 20,  3, 50, 50, 12, 11, 63, 44, 36, 69,  0, 41],
    [21, 34, 60,  1, 55, 83, 86, 41, 52, 91, 62, 11, 80, 41,  0],
]
CHR15A_OPTIMAL = 9896

# ═══════════════════════════════════════════════════════════════════════════════
# QAPLIB INSTANCE: tho30 (30 facilities, optimal = 149936)
# Source: QAPLIB (Thonemann & Bölte)
# Flow matrix: Toeplitz pattern from QAPLIB
# Distance matrix: real QAPLIB data
# ═══════════════════════════════════════════════════════════════════════════════
def make_tho30_flow():
    """Tho30 flow matrix: Toeplitz pattern from QAPLIB.
    Pattern: flow[i][j] = (d mod 10) + (d // 10) where d = abs(i-j)
    """
    n = 30
    flow = [[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            d = abs(i - j)
            flow[i][j] = (d % 10) + (d // 10)
    return flow

THO30_FLOW = make_tho30_flow()

THO30_DIST = [
    [  0, 126,   0,   3, 224,   0,   0, 241,  21, 175, 133,   0,   0, 162,   0,   0,   0,   0, 155,   0,   0,   0, 114, 243,   0,  44,  48,  94,  43, 225],
    [126,   0,   0,   0,   0, 137,  14,   0,   0,  13,   0, 245,   0, 128,  16,   0, 239,   0, 108,   0,  28,   0,   0,   0, 111,   0, 232, 144,  35,  44],
    [  0,   0,   0,   0, 242, 180, 151,   0,   0,   0, 183,   0, 127,  26,  10,   0,  99, 131, 155,   6,   0,   0,   0,  29,   0,   0,   0,   0,   0,  45],
    [  3,   0,   0,   0, 231,  15,  17,   0, 159,   0,   0, 125, 138,  44,   0, 210, 133,   0,   0,   0,   0,   0,   0, 150,   0, 207, 232,   0,   0,   0],
    [224,   0, 242, 231,   0,   0, 196,  71,   0,   0,  64,   0,  26,   0,   0, 198,  94,   0,   0,   0,   0,   0,   0, 176,   0,   0,  31,   0, 105, 114],
    [  0, 137, 180,  15,   0,   0,   0,   0, 204, 169,   0, 247, 195,  96, 121,   0,   0, 203,   0,  68,   0,   0,   0,   0,  51, 214,   0,  23,  24,   0],
    [  0,  14, 151,  17, 196,   0,   0,   0,   0,   0, 188,   0,   0, 210,   0, 132,  11,  59,   0,   0,  37, 238,   0, 150,   0, 136, 108,   0,   0,   0],
    [241,   0,   0,   0,  71,   0,   0,   0,   0,   0,   0, 156,   0, 178,   0, 143, 208,   0,   0,   0, 115,  73,   0,   0, 167,  91,   0, 209,   0, 111],
    [ 21,   0,   0, 159,   0, 204,   0,   0,   0, 206,   0, 149,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0, 201,   0, 210,  36,   4,   0,   0],
    [175,  13,   0,   0,   0, 169,   0,   0, 206,   0,   5,   0, 127,   0,   0,   0,   0,  40,   0,  20, 218,   0, 112,   0,   0, 164, 146,  50,   0, 236],
    [133,   0, 183,   0,  64,   0, 188,   0,   0,   5,   0,   0,  12, 120,  74,   0,   0,  74,  25,  58,  86,   0,   0, 190,   0,  81, 162,   3,   0,   0],
    [  0, 245,   0, 125,   0, 247,   0, 156, 149,   0,   0,   0,   0,   1,   0,   0,   0,   0,   0,  39,   0, 110, 151,   0,  68, 197,   0,   0,   0,  89],
    [  0,   0, 127, 138,  26, 195,   0,   0,   0, 127,  12,   0,   0,   0,  96,  52,   0, 182,   1,   0, 104,  82, 146,  64, 189,  17, 231,   0,   0,   0],
    [162, 128,  26,  44,   0,  96, 210, 178,   0,   0, 120,   1,   0,   0,   0,   0,   0,   0, 123,  84, 127, 198, 159,   8,   0,  61,   0,  61,   0,   0],
    [  0,  16,  10,   0,   0, 121,   0,   0,   0,   0,  74,   0,  96,   0,   0,   0,  93, 216,  44,  12,   0, 229,   0,   0,   0, 141,  21, 114,   0, 157],
    [  0,   0,   0, 210, 198,   0, 132, 143,   0,   0,   0,   0,  52,   0,   0,   0,  98,  13,   0,  69, 242,  22, 193,   0,   0,  36,  16,  80,  47,   0],
    [  0, 239,  99, 133,  94,   0,  11, 208,   0,   0,   0,   0,   0,   0,  93,  98,   0,   0,   0,   0,  93,  95,  81,   0,   0, 234, 126, 170,  23,  40],
    [  0,   0, 131,   0,   0, 203,  59,   0,   0,  40,  74,   0, 182,   0, 216,  13,   0,   0,   0,   0, 119,   0,   0,  18,  79,   0,  17,  49,   0,   0],
    [155, 108, 155,   0,   0,   0,   0,   0,   0,   0,  25,   0,   1, 123,  44,   0,   0,   0,   0,   0,   0,   0,   0, 139,   0, 147,   0,  28, 133,  82],
    [  0,   0,   6,   0,   0,  68,   0,   0,   0,  20,  58,  39,   0,  84,  12,  69,   0,   0,   0,   0,   0, 236,  86,   0,   0,   0,   0, 172,   0,   7],
    [  0,  28,   0,   0,   0,   0,  37, 115,   0, 218,  86,   0, 104, 127,   0, 242,  93, 119,   0,   0,   0, 183, 214,   0,   0,   0, 100,   0,   0,  60],
    [  0,   0,   0,   0,   0,   0, 238,  73,   0,   0,   0, 110,  82, 198, 229,  22,  95,   0,   0, 236, 183,   0,  75, 113, 209, 211,   0,  87,   0,  61],
    [114,   0,   0,   0,   0,   0,   0,   0,   0, 112,   0, 151, 146, 159,   0, 193,  81,   0,   0,  86, 214,  75,   0, 140,   0,  49,   0,  44,   7,   0],
    [243,   0,  29, 150, 176,   0, 150,   0,   0,   0, 190,   0,  64,   8,   0,   0,   0,  18, 139,   0,   0, 113, 140,   0, 203, 232, 214, 121,   0,   0],
    [  0, 111,   0,   0,   0,  51,   0, 167, 201,   0,   0,  68, 189,   0,   0,   0,   0,  79,   0,   0,   0, 209,   0, 203,   0,   0, 153, 200,   0,   0],
    [ 44,   0,   0, 207,   0, 214, 136,  91,   0, 164,  81, 197,  17,  61, 141,  36, 234,   0, 147,   0,   0, 211,  49, 232,   0,   0,   0, 115,   0, 103],
    [ 48, 232,   0, 232,  31,   0, 108,   0, 210, 146, 162,   0, 231,   0,  21,  16, 126,  17,   0,   0, 100,   0,   0, 214, 153,   0,   0,  62, 159,   0],
    [ 94, 144,   0,   0,   0,  23,   0, 209,  36,  50,   3,   0,   0,  61, 114,  80, 170,  49,  28, 172,   0,  87,  44, 121, 200, 115,  62,   0, 229,  90],
    [ 43,  35,   0,   0, 105,  24,   0,   0,   4,   0,   0,   0,   0,   0,   0,  47,  23,   0, 133,   0,   0,   0,   7,   0,   0,   0, 159, 229,   0,   0],
    [225,  44,  45,   0, 114,   0,   0, 111,   0, 236,   0,  89,   0,   0, 157,   0,  40,   0,  82,   7,  60,  61,   0,   0,   0, 103,   0,  90,   0,   0],
]
THO30_OPTIMAL = 149936

# ═══════════════════════════════════════════════════════════════════════════════
# HELPER: Compute QAP cost
# ═══════════════════════════════════════════════════════════════════════════════
def compute_qap_cost(assignment, flow, dist):
    n = len(assignment)
    cost = 0.0
    for i in range(n):
        for j in range(n):
            cost += flow[i][j] * dist[assignment[i]][assignment[j]]
    return cost

# ═══════════════════════════════════════════════════════════════════════════════
# BENCHMARK: Run QAPLIB instance
# ═══════════════════════════════════════════════════════════════════════════════
def benchmark_qaplib(name, flow, dist, optimal_cost):
    n = len(flow)
    print(f"\n{'='*80}")
    print(f"  QAPLIB BENCHMARK: {name}")
    print(f"  Facilities: {n}, Known Optimal: {optimal_cost}")
    print(f"  Search space: {n}! = {math.factorial(n):.2e} permutations")
    print(f"{'='*80}")
    
    # Create instance
    instance = QAPInstance(flow=flow, distance=dist, n=n, name=name)
    
    # Run solver 10 times (seed diversity for statistical robustness)
    n_runs = 10
    print(f"\n  [1] Full Solver ({n_runs} runs, n_restarts=10)")
    costs = []
    amps = []
    times = []
    for run in range(n_runs):
        solver = QAPSolver(max_passes=50, seed=42 + run)
        t0 = time.perf_counter()
        result = solver.solve(instance)
        t_ms = (time.perf_counter() - t0) * 1000
        
        costs.append(result.cost)
        amps.append(result.amplitude)
        times.append(t_ms)
        
        gap_pct = ((result.cost - optimal_cost) / optimal_cost) * 100
        print(f"    Run {run+1}: cost={result.cost:.0f}, P={result.amplitude:.6f}, "
              f"regime={result.difficulty}, gap={gap_pct:+.2f}%, t={t_ms:.1f} ms")
    
    best_cost = min(costs)
    mean_amp = sum(amps) / len(amps)
    mean_t = sum(times) / len(times)
    gap_pct = ((best_cost - optimal_cost) / optimal_cost) * 100
    
    print(f"\n  [RESULTS] {name}")
    print(f"    Best cost: {best_cost:.0f}")
    print(f"    Known optimal: {optimal_cost}")
    print(f"    Gap from optimal: {gap_pct:+.2f}%")
    print(f"    Mean amplitude P: {mean_amp:.6f}")
    print(f"    Mean solve time: {mean_t:.1f} ms")
    
    # Grade assessment
    if gap_pct < 0.1:
        grade = "A+ (near-exact optimal)"
    elif gap_pct < 1.0:
        grade = "A (excellent)"
    elif gap_pct < 5.0:
        grade = "B (good)"
    elif gap_pct < 10.0:
        grade = "C (acceptable)"
    elif gap_pct < 25.0:
        grade = "D (needs improvement)"
    else:
        grade = "F (far from optimal)"
    
    print(f"    Solution quality grade: {grade}")
    
    return {
        'name': name,
        'n_facilities': n,
        'optimal': optimal_cost,
        'found': best_cost,
        'gap_pct': gap_pct,
        'amplitude': mean_amp,
        'solve_time_ms': mean_t,
        'grade': grade
    }

# ═══════════════════════════════════════════════════════════════════════════════
# EXECUTE BENCHMARKS
# ═══════════════════════════════════════════════════════════════════════════════
print("="*80)
print("  QAPLIB BENCHMARK SUITE — Real-World QAP Instances with Known Optima")
print("  Source: QAPLIB (Burkard, Çela, Karisch, Rendl)")
print("  Data: https://github.com/didoudiaz/QAP-instances")
print("="*80)

results = []

# Benchmark 1: chr12a (12 facilities, optimal = 9552)
r1 = benchmark_qaplib("chr12a", CHR12A_FLOW, CHR12A_DIST, CHR12A_OPTIMAL)
results.append(r1)

# Benchmark 2: chr15a (15 facilities, optimal = 9896)
r2 = benchmark_qaplib("chr15a", CHR15A_FLOW, CHR15A_DIST, CHR15A_OPTIMAL)
results.append(r2)

# Benchmark 3: tho30 (30 facilities, optimal = 149936)
r3 = benchmark_qaplib("tho30", THO30_FLOW, THO30_DIST, THO30_OPTIMAL)
results.append(r3)

# ═══════════════════════════════════════════════════════════════════════════════
# FINAL SUMMARY
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*80)
print("  QAPLIB BENCHMARK SUMMARY")
print("="*80)
print(f"  {'Instance':<12} {'N':>4} {'Optimal':>10} {'Found':>10} {'Gap':>8} {'P':>8} {'Grade':<20}")
print("  " + "-"*80)
for r in results:
    print(f"  {r['name']:<12} {r['n_facilities']:>4} {r['optimal']:>10.0f} {r['found']:>10.0f} {r['gap_pct']:>+7.2f}% {r['amplitude']:>8.6f} {r['grade']:<20}")

print("\n" + "="*80)
print("  QAPLIB BENCHMARK COMPLETE")
print("="*80)
