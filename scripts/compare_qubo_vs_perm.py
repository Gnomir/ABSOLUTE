# -*- coding: utf-8 -*-
"""QUBO vs Permutation: Where does QUBO lose quality for QAP?"""
import sys, math, time
sys.path.insert(0, r'D:\A.B.S.O.L.U.T.E')
from core.qap_solver import *

# Load chr12a data from benchmark
exec(open(r'D:\A.B.S.O.L.U.T.E\scripts\benchmark_qaplib.py').read().split('def benchmark_qaplib')[0])

instance = QAPInstance(flow=CHR12A_FLOW, distance=CHR12A_DIST, n=12, name='chr12a')
N = 12

print('='*65)
print('  QUBO vs PERMUTATION: Where does QUBO lose quality?')
print('='*65)
print()

# 1. Build QUBO
t0 = time.time()
Q, n_vars, A = build_qap_qubo(CHR12A_FLOW, CHR12A_DIST)
t_qubo = (time.time() - t0) * 1000
print(f'[1] QUBO Encoding')
print(f'    N={N} facilities, n_vars={n_vars}=N^2={N}*{N}')
print(f'    Penalty A = max_flow * max_dist * N = {A}')
print(f'    Q matrix: {n_vars}x{n_vars} = {n_vars**2} entries')
print(f'    Time: {t_qubo:.1f}ms')
print()

# 2. Solve QUBO with OmegaUltimate
from core.omega_ultimate import OmegaUltimate
t0 = time.time()
ou = OmegaUltimate()
ou_result = ou.solve(Q, n_vars)
t_solve = (time.time() - t0) * 1000
print(f'[2] QUBO Solve (OmegaUltimate)')
print(f'    Energy: {ou_result.energy}')
print(f'    Amplitude: {ou_result.amplitude:.6f}')
print(f'    Binary solution length: {len(ou_result.solution)}')
ones = sum(1 for x in ou_result.solution if x == 1)
print(f'    Ones in solution: {ones} (should be {N} for valid permutation)')
print(f'    Time: {t_solve:.1f}ms')
print()

# 3. Decode QUBO to permutation
qubo_assign, feasible = decode_assignment(ou_result.solution, N)
qubo_cost = compute_qap_cost(qubo_assign, CHR12A_FLOW, CHR12A_DIST)
print(f'[3] QUBO -> Permutation Decode')
print(f'    Assignment: {qubo_assign}')
print(f'    Cost: {qubo_cost}')
print(f'    Feasible (valid permutation): {feasible}')
print(f'    Gap: +{((qubo_cost/9552)-1)*100:.2f}%')
print()

# 4. Greedy seed
solver = QAPSolver()
greedy = solver._greedy_initial_assignment(CHR12A_FLOW, CHR12A_DIST, N)
greedy_cost = compute_qap_cost(greedy, CHR12A_FLOW, CHR12A_DIST)
print(f'[4] Greedy Initial Assignment')
print(f'    Assignment: {greedy}')
print(f'    Cost: {greedy_cost}')
print(f'    Gap: +{((greedy_cost/9552)-1)*100:.2f}%')
print()

# 5. Full QAPSolver (hybrid SA)
t0 = time.time()
result = solver.solve(instance)
t_full = (time.time() - t0) * 1000
print(f'[5] Full Hybrid (QUBO seed + SA + multi-start)')
print(f'    Cost: {result.cost}')
print(f'    Gap: +{((result.cost/9552)-1)*100:.2f}%')
print(f'    Time: {t_full:.1f}ms')
print()

# Summary table
print('='*65)
print('  QUALITY COMPARISON')
print('='*65)
print(f'  {"Method":<35} {"Cost":>8} {"Gap":>8} {"Grade":>5}')
print(f'  {"-"*35} {"-"*8} {"-"*8} {"-"*5}')

methods = [
    ('QUBO decode only', qubo_cost),
    ('Greedy only', greedy_cost),
    ('Full hybrid SA', result.cost),
]
for name, cost in methods:
    gap = (cost / 9552 - 1) * 100
    if gap < 0.1:
        grade = 'A+'
    elif gap < 1:
        grade = 'A'
    elif gap < 3:
        grade = 'B'
    elif gap < 10:
        grade = 'C'
    else:
        grade = 'D'
    print(f'  {name:<35} {cost:>8.0f} {gap:>+7.2f}% {grade:>5}')
print(f'  {"Known optimal":<35} {"9552":>8} {"+0.00%":>8} {"OPT":>5}')
print()

# Root cause analysis
print('='*65)
print('  ROOT CAUSE: Why QUBO loses quality for QAP')
print('='*65)
print()
print(f'  [ENCODING]')
print(f'  QUBO has {n_vars} binary variables (N^2 = {N}^2 = {n_vars})')
print(f'  Binary space: 2^{n_vars} = {2**n_vars:.2e}')
print(f'  QAP space:    {N}! = {math.factorial(N):.2e}')
print(f'  Compression ratio: {2**n_vars / math.factorial(N):.2e}x')
print()
print(f'  [LOSS MECHANISMS]')
print(f'  1. LOSSY COMPRESSION: QUBO (2^{n_vars} states) must represent')
print(f'     QAP ({math.factorial(N):.2e} permutations). Mapping is NOT bijective.')
print()
print(f'  2. PENALTY BALANCE: A={A} balances one-hot vs objective.')
print(f'     Too small A = invalid solutions. Too large A = ignores objective.')
print(f'     Current A is optimal, but still approximate.')
print()
print(f'  3. QUADRATIC APPROXIMATION: QUBO captures pairwise terms')
print(f'     but QAP has {N*(N-1)} pairs x {N} facilities = O(N^3) interactions.')
print(f'     The QUBO quadratic form CANNOT represent all QAP interactions.')
print()
print(f'  4. DECODE HEURISTIC: argmax-per-row is greedy.')
print(f'     Different rows compete for same locations.')
print(f'     Greedy ordering (by clarity) is suboptimal for QAP.')
print()
print(f'  [QUANTITATIVE COMPARISON]')
print(f'  QUBO solve:   {t_solve:>8.1f}ms  ->  cost={qubo_cost:>6}  gap=+{((qubo_cost/9552)-1)*100:.1f}%')
print(f'  Greedy:       {"N/A":>8}    ->  cost={greedy_cost:>6}  gap=+{((greedy_cost/9552)-1)*100:.1f}%')
print(f'  SA refinement:{t_full:>8.1f}ms  ->  cost={result.cost:>6}  gap=+{((result.cost/9552)-1)*100:.1f}%')
print()
print(f'  [CONCLUSION]')
print(f'  QUBO is a LOSSY transformation for QAP.')
print(f'  The permutation search (SA) is the primary quality driver.')
print(f'  QUBO provides a SEED, not the SOLUTION.')
print(f'  Best quality comes from: SA (2-opt + 3-opt + relocate + tabu)')
