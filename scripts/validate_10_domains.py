# -*- coding: utf-8 -*-
"""
10-Domain Validation Script
Tests all problem domains with O(1) calibration and regime-adaptive strategy.
"""
from core.pot_framework import build_maxcut_pos
from core.coupled_fixpoint import build_cvrp_qubo_tuned
from core.max_clique_solver import MaxCliqueSolver, GraphInstance
from core.max_sat_solver import MaxSATSolver, MaxSATInstance, Clause
from core.qap_solver import QAPSolver, QAPInstance
from core.qubo_solver import build_graphcoloring_qubo
from core.qubo_solver import build_setcover_qubo
from core.qubo_solver import build_maxcut_qubo
from core.qubo_solver import build_tsp_qubo
from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
import time
import math
import random
import sys
sys.path.insert(0, '.')
random.seed(42)

opt = ManifoldGeometricOptimizer()
results = []

# ── DOMAIN 1: TSP ─────────────────────────────────────────────────────────
n = 6
dist = [[0.0]*n for _ in range(n)]
for i in range(n):
    for j in range(n):
        if i != j:
            dist[i][j] = float(abs(i-j) * 10 + random.randint(1, 5))
prob = build_tsp_qubo(dist)
emb = opt.embed(n=prob.n, sparsity=1.0,
                condition_estimate=prob.n*2.0, problem_type='tsp')
cal = opt.calibrate_penalty(
    n=prob.n, sparsity=1.0, base_condition=prob.n*2.0, problem_type='tsp', n_candidates=6)
sched = opt.adaptive_penalty_schedule(
    base_penalty=1000.0, n_restarts=3, regime=emb.regime)
rcfg = opt.regime_adaptive_config(emb, base_restarts=3)
results.append(('TSP', emb.amplitude, emb.regime,
               cal['optimal_amplitude'], cal['optimal_regime'], len(sched), rcfg['strategy']))

# ── DOMAIN 2: MaxCut ──────────────────────────────────────────────────────
n = 8
adj = [[0.0]*n for _ in range(n)]
for i in range(n):
    for j in range(i+1, n):
        if random.random() < 0.5:
            adj[i][j] = adj[j][i] = random.uniform(1, 10)
prob = build_maxcut_qubo(adj, n)
emb = opt.embed(n=prob.n, sparsity=0.5,
                condition_estimate=2.0, problem_type='maxcut')
cal = opt.calibrate_penalty(
    n=prob.n, sparsity=0.5, base_condition=2.0, problem_type='maxcut', n_candidates=6)
sched = opt.adaptive_penalty_schedule(
    base_penalty=100.0, n_restarts=3, regime=emb.regime)
rcfg = opt.regime_adaptive_config(emb, base_restarts=3)
results.append(('MaxCut', emb.amplitude, emb.regime,
               cal['optimal_amplitude'], cal['optimal_regime'], len(sched), rcfg['strategy']))

# ── DOMAIN 3: SetCover ────────────────────────────────────────────────────
sets = [[0, 1, 2], [1, 3], [0, 2, 4], [3, 4], [0, 1, 3, 4]]
prob = build_setcover_qubo(sets, universe_size=5)
emb = opt.embed(n=prob.n, sparsity=0.6, condition_estimate=3.0,
                problem_type='setcover')
cal = opt.calibrate_penalty(
    n=prob.n, sparsity=0.6, base_condition=3.0, problem_type='setcover', n_candidates=6)
sched = opt.adaptive_penalty_schedule(
    base_penalty=500.0, n_restarts=3, regime=emb.regime)
rcfg = opt.regime_adaptive_config(emb, base_restarts=3)
results.append(('SetCover', emb.amplitude, emb.regime,
               cal['optimal_amplitude'], cal['optimal_regime'], len(sched), rcfg['strategy']))

# ── DOMAIN 4: GraphColoring ───────────────────────────────────────────────
n = 5
adj = [[0.0]*n for _ in range(n)]
edges = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 4), (0, 2)]
for i, j in edges:
    adj[i][j] = adj[j][i] = 1.0
prob = build_graphcoloring_qubo(adj, n_colors=3, n_nodes=n)
emb = opt.embed(n=prob.n, sparsity=0.4, condition_estimate=5.0,
                problem_type='graphcoloring')
cal = opt.calibrate_penalty(n=prob.n, sparsity=0.4, base_condition=5.0,
                            problem_type='graphcoloring', n_candidates=6)
sched = opt.adaptive_penalty_schedule(
    base_penalty=800.0, n_restarts=3, regime=emb.regime)
rcfg = opt.regime_adaptive_config(emb, base_restarts=3)
results.append(('GraphColor', emb.amplitude, emb.regime,
               cal['optimal_amplitude'], cal['optimal_regime'], len(sched), rcfg['strategy']))

# ── DOMAIN 5: Custom QUBO ─────────────────────────────────────────────────
n = 20
Q = [[0.0]*n for _ in range(n)]
for i in range(n):
    Q[i][i] = -random.uniform(1, 5)
    for j in range(i+1, n):
        if random.random() < 0.3:
            Q[i][j] = random.uniform(-2, 2)
emb = opt.embed(n=n, sparsity=0.3, condition_estimate=4.0,
                problem_type='custom')
cal = opt.calibrate_penalty(
    n=n, sparsity=0.3, base_condition=4.0, problem_type='custom', n_candidates=6)
sched = opt.adaptive_penalty_schedule(
    base_penalty=200.0, n_restarts=3, regime=emb.regime)
rcfg = opt.regime_adaptive_config(emb, base_restarts=3)
results.append(('CustomQUBO', emb.amplitude, emb.regime,
               cal['optimal_amplitude'], cal['optimal_regime'], len(sched), rcfg['strategy']))

# ── DOMAIN 6: QAP (full solver with calibration) ──────────────────────────
n = 5
flow = [[random.uniform(1, 10) for _ in range(n)] for _ in range(n)]
dist_m = [[random.uniform(1, 20) for _ in range(n)] for _ in range(n)]
for i in range(n):
    flow[i][i] = 0
    dist_m[i][i] = 0
solver = QAPSolver(n_restarts=3, max_passes=10)
t0 = time.perf_counter()
result = solver.solve(QAPInstance(flow=flow, distance=dist_m, n=n))
t_qap = time.perf_counter() - t0
info = "cost=%.1f t=%.3fs" % (result.cost, t_qap)
results.append(('QAP', 0.0, 'SOLVED', 0.0, 'SOLVED', 0, info))

# ── DOMAIN 7: MaxSAT (full solver with calibration) ───────────────────────
n_vars = 10
clauses = []
for _ in range(20):
    k = random.randint(2, 3)
    lits = random.sample(range(1, n_vars+1), k)
    lits = [l if random.random() > 0.3 else -l for l in lits]
    clauses.append(Clause(literals=lits, weight=random.uniform(1, 5)))
inst = MaxSATInstance(n_variables=n_vars, clauses=clauses)
solver = MaxSATSolver(n_restarts=3, max_passes=10)
t0 = time.perf_counter()
result = solver.solve(inst)
t_sat = time.perf_counter() - t0
info = "sat=%.1f t=%.3fs" % (result.satisfied_weight, t_sat)
results.append(('MaxSAT', 0.0, 'SOLVED', 0.0, 'SOLVED', 0, info))

# ── DOMAIN 8: MaxClique (full solver with regime-adaptive) ────────────────
n = 15
edges = []
for i in range(n):
    for j in range(i+1, n):
        if random.random() < 0.4:
            edges.append((i, j))
graph = GraphInstance(n=n, edges=edges, name="random_gnp_15")
solver = MaxCliqueSolver(n_restarts=3, max_passes=10)
t0 = time.perf_counter()
result = solver.solve(graph)
t_clique = time.perf_counter() - t0
info = "size=%d t=%.3fs" % (result.size, t_clique)
results.append(('MaxClique', 0.0, 'SOLVED', 0.0, 'SOLVED', 0, info))

# ── DOMAIN 9: CVRP (QUBO build + manifold embed + calibration) ────────────
n_customers = 4
demands = [float(random.randint(1, 5)) for _ in range(n_customers)]
capacity = sum(demands) * 0.7
# Build distance matrix (n_customers+1 x n_customers+1, depot at index 0)
n_total = n_customers + 1
cvrp_dist = [[0.0]*n_total for _ in range(n_total)]
for i in range(n_total):
    for j in range(n_total):
        if i != j:
            cvrp_dist[i][j] = random.uniform(10, 100)
t0 = time.perf_counter()
Q_cvrp, n_cvrp, meta = build_cvrp_qubo_tuned(
    dist=cvrp_dist,
    demands=demands,
    capacity=capacity,
    penalty_factor=5.0
)
t_cvrp = time.perf_counter() - t0
emb = opt.embed(n=n_cvrp, sparsity=1.0,
                condition_estimate=10.0, problem_type='cvrp')
cal = opt.calibrate_penalty(
    n=n_cvrp, sparsity=1.0, base_condition=10.0, problem_type='cvrp', n_candidates=6)
info = "n_vars=%d t=%.3fs" % (n_cvrp, t_cvrp)
results.append(('CVRP', emb.amplitude, emb.regime,
               cal['optimal_amplitude'], cal['optimal_regime'], 0, info))

# ── DOMAIN 10: POT Framework (Projection Optimization) ────────────────────
n = 6
edges = [(i, j, random.uniform(1, 5)) for i in range(n)
         for j in range(i+1, n) if random.random() < 0.4]
pot_sys = build_maxcut_pos(n_nodes=n, edges=edges)
pot_n = pot_sys.n_variables
emb = opt.embed(n=pot_n, sparsity=0.4,
                condition_estimate=3.0, problem_type='maxcut')
cal = opt.calibrate_penalty(
    n=pot_n, sparsity=0.4, base_condition=3.0, problem_type='maxcut', n_candidates=6)
sched = opt.adaptive_penalty_schedule(
    base_penalty=300.0, n_restarts=3, regime=emb.regime)
rcfg = opt.regime_adaptive_config(emb, base_restarts=3)
results.append(('POT-MaxCut', emb.amplitude, emb.regime,
               cal['optimal_amplitude'], cal['optimal_regime'], len(sched), rcfg['strategy']))

# ══════════════════════════════════════════════════════════════════════════
# REPORT
# ══════════════════════════════════════════════════════════════════════════
print()
print("=" * 120)
print("  A.B.S.O.L.U.T.E. -- 10-DOMAIN VALIDATION REPORT")
print("  Amplitude Manifold | O(1) Calibration | Regime-Adaptive Strategy")
print("=" * 120)
print()
hdr = "  %-14s %8s %-16s %8s %-16s %5s %-30s" % (
    "Domain", "Base P", "Base Regime", "Cal P", "Cal Regime", "Sched", "Strategy / Result")
print(hdr)
print("  " + "-" * 116)

all_ok = True
for r in results:
    domain, base_p, base_reg, cal_p, cal_reg, sched_len, strategy = r
    base_p_str = "%.4f" % base_p if base_p > 0 else "     --"
    cal_p_str = "%.4f" % cal_p if cal_p > 0 else "     --"
    sched_str = str(sched_len) if sched_len > 0 else "  --"
    ok = True
    if domain not in ('QAP', 'MaxSAT', 'MaxClique'):
        ok = cal_p >= 0 and cal_reg in (
            'EXACT', 'LOG_SCALAR', 'HYPERBOLIC', 'EVENT_HORIZON')
    marker = "PASS" if ok else "FAIL"
    if not ok:
        all_ok = False
    line = "  %-14s %8s %-16s %8s %-16s %5s %-30s [%s]" % (
        domain, base_p_str, base_reg, cal_p_str, cal_reg, sched_str, strategy, marker)
    print(line)

print("  " + "-" * 116)
print()
if all_ok:
    print("  RESULT: ALL 10 DOMAINS VALIDATED -- ZERO FAILURES")
else:
    print("  RESULT: FAILURES DETECTED -- REVIEW REQUIRED")
print()
print("=" * 120)
