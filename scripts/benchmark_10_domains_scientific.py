# -*- coding: utf-8 -*-
"""
10-Domain Reproducible Benchmark — Scientific Data Collection
Runs each domain 3 times, collects timing statistics.
"""
from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
import time
import math
import random
import sys
import statistics
sys.path.insert(0, '.')

opt = ManifoldGeometricOptimizer()

N_RUNS = 3  # reproducibility runs


def run_all_domains(seed):
    """Run all 10 domains with given seed, return list of (domain, amplitude, regime, cal_amp, cal_reg, time_ms)."""
    random.seed(seed)
    results = []

    # Domain 1: TSP
    from core.qubo_solver import build_tsp_qubo
    n = 6
    dist = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                dist[i][j] = float(abs(i-j) * 10 + random.randint(1, 5))
    prob = build_tsp_qubo(dist)
    t0 = time.perf_counter()
    emb = opt.embed(n=prob.n, sparsity=1.0,
                    condition_estimate=prob.n*2.0, problem_type='tsp')
    cal = opt.calibrate_penalty(
        n=prob.n, sparsity=1.0, base_condition=prob.n*2.0, problem_type='tsp', n_candidates=6)
    t1 = time.perf_counter()
    results.append(('TSP', emb.amplitude, emb.regime,
                   cal['optimal_amplitude'], cal['optimal_regime'], (t1-t0)*1000))

    # Domain 2: MaxCut
    from core.qubo_solver import build_maxcut_qubo
    n = 8
    adj = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1, n):
            if random.random() < 0.5:
                adj[i][j] = adj[j][i] = random.uniform(1, 10)
    prob = build_maxcut_qubo(adj, n)
    t0 = time.perf_counter()
    emb = opt.embed(n=prob.n, sparsity=0.5,
                    condition_estimate=2.0, problem_type='maxcut')
    cal = opt.calibrate_penalty(
        n=prob.n, sparsity=0.5, base_condition=2.0, problem_type='maxcut', n_candidates=6)
    t1 = time.perf_counter()
    results.append(('MaxCut', emb.amplitude, emb.regime,
                   cal['optimal_amplitude'], cal['optimal_regime'], (t1-t0)*1000))

    # Domain 3: SetCover
    from core.qubo_solver import build_setcover_qubo
    sets = [[0, 1, 2], [1, 3], [0, 2, 4], [3, 4], [0, 1, 3, 4]]
    prob = build_setcover_qubo(sets, universe_size=5)
    t0 = time.perf_counter()
    emb = opt.embed(n=prob.n, sparsity=0.6,
                    condition_estimate=3.0, problem_type='setcover')
    cal = opt.calibrate_penalty(
        n=prob.n, sparsity=0.6, base_condition=3.0, problem_type='setcover', n_candidates=6)
    t1 = time.perf_counter()
    results.append(('SetCover', emb.amplitude, emb.regime,
                   cal['optimal_amplitude'], cal['optimal_regime'], (t1-t0)*1000))

    # Domain 4: GraphColoring
    from core.qubo_solver import build_graphcoloring_qubo
    n = 5
    adj = [[0.0]*n for _ in range(n)]
    edges = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 4), (0, 2)]
    for i, j in edges:
        adj[i][j] = adj[j][i] = 1.0
    prob = build_graphcoloring_qubo(adj, n_colors=3, n_nodes=n)
    t0 = time.perf_counter()
    emb = opt.embed(n=prob.n, sparsity=0.4,
                    condition_estimate=5.0, problem_type='graphcoloring')
    cal = opt.calibrate_penalty(
        n=prob.n, sparsity=0.4, base_condition=5.0, problem_type='graphcoloring', n_candidates=6)
    t1 = time.perf_counter()
    results.append(('GraphColor', emb.amplitude, emb.regime,
                   cal['optimal_amplitude'], cal['optimal_regime'], (t1-t0)*1000))

    # Domain 5: Custom QUBO
    n = 20
    Q = [[0.0]*n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -random.uniform(1, 5)
        for j in range(i+1, n):
            if random.random() < 0.3:
                Q[i][j] = random.uniform(-2, 2)
    t0 = time.perf_counter()
    emb = opt.embed(n=n, sparsity=0.3, condition_estimate=4.0,
                    problem_type='custom')
    cal = opt.calibrate_penalty(
        n=n, sparsity=0.3, base_condition=4.0, problem_type='custom', n_candidates=6)
    t1 = time.perf_counter()
    results.append(('CustomQUBO', emb.amplitude, emb.regime,
                   cal['optimal_amplitude'], cal['optimal_regime'], (t1-t0)*1000))

    # Domain 6: QAP (full solver)
    from core.qap_solver import QAPSolver, QAPInstance
    n = 5
    flow = [[random.uniform(1, 10) for _ in range(n)] for _ in range(n)]
    dist_m = [[random.uniform(1, 20) for _ in range(n)] for _ in range(n)]
    for i in range(n):
        flow[i][i] = 0
        dist_m[i][i] = 0
    solver = QAPSolver(n_restarts=3, max_passes=10)
    t0 = time.perf_counter()
    result = solver.solve(QAPInstance(flow=flow, distance=dist_m, n=n))
    t1 = time.perf_counter()
    results.append(('QAP', result.amplitude, 'SOLVED',
                   result.amplitude, 'SOLVED', (t1-t0)*1000))

    # Domain 7: MaxSAT (full solver)
    from core.max_sat_solver import MaxSATSolver, MaxSATInstance, Clause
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
    t1 = time.perf_counter()
    results.append(('MaxSAT', result.amplitude, 'SOLVED',
                   result.amplitude, 'SOLVED', (t1-t0)*1000))

    # Domain 8: MaxClique (full solver)
    from core.max_clique_solver import MaxCliqueSolver, GraphInstance
    n = 15
    edges_list = []
    for i in range(n):
        for j in range(i+1, n):
            if random.random() < 0.4:
                edges_list.append((i, j))
    graph = GraphInstance(n=n, edges=edges_list, name="random_gnp_15")
    solver = MaxCliqueSolver(n_restarts=3, max_passes=10)
    t0 = time.perf_counter()
    result = solver.solve(graph)
    t1 = time.perf_counter()
    results.append(('MaxClique', result.amplitude, 'SOLVED',
                   result.amplitude, 'SOLVED', (t1-t0)*1000))

    # Domain 9: CVRP
    from core.coupled_fixpoint import build_cvrp_qubo_tuned
    n_cust = 4
    demands = [float(random.randint(1, 5)) for _ in range(n_cust)]
    capacity = sum(demands) * 0.7
    n_tot = n_cust + 1
    cvrp_dist = [[0.0]*n_tot for _ in range(n_tot)]
    for i in range(n_tot):
        for j in range(n_tot):
            if i != j:
                cvrp_dist[i][j] = random.uniform(10, 100)
    t0 = time.perf_counter()
    Q_c, n_c, meta = build_cvrp_qubo_tuned(
        dist=cvrp_dist, demands=demands, capacity=capacity, penalty_factor=5.0)
    emb = opt.embed(n=n_c, sparsity=1.0,
                    condition_estimate=10.0, problem_type='cvrp')
    cal = opt.calibrate_penalty(
        n=n_c, sparsity=1.0, base_condition=10.0, problem_type='cvrp', n_candidates=6)
    t1 = time.perf_counter()
    results.append(('CVRP', emb.amplitude, emb.regime,
                   cal['optimal_amplitude'], cal['optimal_regime'], (t1-t0)*1000))

    # Domain 10: POT Framework
    from core.pot_framework import build_maxcut_pos
    n = 6
    edges_p = [(i, j, random.uniform(1, 5)) for i in range(n)
               for j in range(i+1, n) if random.random() < 0.4]
    pot_sys = build_maxcut_pos(n_nodes=n, edges=edges_p)
    pot_n = pot_sys.n_variables
    t0 = time.perf_counter()
    emb = opt.embed(n=pot_n, sparsity=0.4,
                    condition_estimate=3.0, problem_type='maxcut')
    cal = opt.calibrate_penalty(
        n=pot_n, sparsity=0.4, base_condition=3.0, problem_type='maxcut', n_candidates=6)
    t1 = time.perf_counter()
    results.append(('POT-MaxCut', emb.amplitude, emb.regime,
                   cal['optimal_amplitude'], cal['optimal_regime'], (t1-t0)*1000))

    return results


# Collect data across N_RUNS
all_runs = []
for run_idx in range(N_RUNS):
    seed = 42 + run_idx * 1000  # different seeds for independent runs
    run_data = run_all_domains(seed)
    all_runs.append(run_data)

# Output structured data for report
print("=" * 100)
print("  SCIENTIFIC DATA COLLECTION — 10-DOMAIN VALIDATION")
print("  Runs: %d | Seed sequence: %s" %
      (N_RUNS, [42 + i*1000 for i in range(N_RUNS)]))
print("=" * 100)

for run_idx, run_data in enumerate(all_runs):
    print("\n  --- RUN %d (seed=%d) ---" % (run_idx + 1, 42 + run_idx * 1000))
    print("  %-12s %10s %14s %10s %14s %12s" %
          ("Domain", "Amplitude", "Regime", "Cal Amp", "Cal Regime", "Time (ms)"))
    print("  " + "-" * 80)
    for r in run_data:
        domain, amp, reg, cal_amp, cal_reg, t_ms = r
        print("  %-12s %10.6f %14s %10.6f %14s %12.4f" %
              (domain, amp, reg, cal_amp, cal_reg, t_ms))

# Statistical summary
print("\n" + "=" * 100)
print("  STATISTICAL SUMMARY (across %d runs)" % N_RUNS)
print("=" * 100)
domains = [r[0] for r in all_runs[0]]
for d_idx, domain in enumerate(domains):
    times = [all_runs[run][d_idx][5] for run in range(N_RUNS)]
    amps = [all_runs[run][d_idx][1] for run in range(N_RUNS)]
    mean_t = statistics.mean(times)
    std_t = statistics.stdev(times) if len(times) > 1 else 0.0
    mean_a = statistics.mean(amps)
    std_a = statistics.stdev(amps) if len(amps) > 1 else 0.0
    print("  %-12s  P=%.6f (std=%.2e)  t=%.4f ms (std=%.4f)" %
          (domain, mean_a, std_a, mean_t, std_t))

print("\n" + "=" * 100)
print("  DATA COLLECTION COMPLETE")
print("=" * 100)
