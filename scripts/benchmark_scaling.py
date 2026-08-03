# -*- coding: utf-8 -*-
"""
Scaling Benchmark: Measure how each domain scales with problem size.
Tests n = 5, 10, 20, 50, 100, 200, 500 (where applicable).
3 runs per size for statistical significance.
"""
import time, random, sys, statistics
sys.path.insert(0, '.')

from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
opt = ManifoldGeometricOptimizer()
N_RUNS = 3

def bench_tsp(n, rng):
    from core.qubo_solver import build_tsp_qubo
    dist = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                dist[i][j] = rng.uniform(1, 100)
    prob = build_tsp_qubo(dist)
    t0 = time.perf_counter()
    emb = opt.embed(n=prob.n, sparsity=1.0, condition_estimate=prob.n*2.0, problem_type='tsp')
    cal = opt.calibrate_penalty(n=prob.n, sparsity=1.0, base_condition=prob.n*2.0, problem_type='tsp', n_candidates=6)
    return (time.perf_counter()-t0)*1000, emb.amplitude, emb.regime, cal['optimal_regime']

def bench_maxcut(n, rng):
    from core.qubo_solver import build_maxcut_qubo
    adj = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1, n):
            if rng.random() < 0.5:
                adj[i][j] = adj[j][i] = rng.uniform(1, 10)
    prob = build_maxcut_qubo(adj, n)
    t0 = time.perf_counter()
    emb = opt.embed(n=prob.n, sparsity=0.5, condition_estimate=2.0, problem_type='maxcut')
    cal = opt.calibrate_penalty(n=prob.n, sparsity=0.5, base_condition=2.0, problem_type='maxcut', n_candidates=6)
    return (time.perf_counter()-t0)*1000, emb.amplitude, emb.regime, cal['optimal_regime']

def bench_setcover(n_sets, rng):
    from core.qubo_solver import build_setcover_qubo
    n_elem = max(3, n_sets // 2)
    sets = []
    for _ in range(n_sets):
        k = rng.randint(1, min(4, n_elem))
        s = rng.sample(range(n_elem), k)
        sets.append(s)
    prob = build_setcover_qubo(sets, universe_size=n_elem)
    t0 = time.perf_counter()
    emb = opt.embed(n=prob.n, sparsity=0.6, condition_estimate=3.0, problem_type='setcover')
    cal = opt.calibrate_penalty(n=prob.n, sparsity=0.6, base_condition=3.0, problem_type='setcover', n_candidates=6)
    return (time.perf_counter()-t0)*1000, emb.amplitude, emb.regime, cal['optimal_regime']

def bench_graphcolor(n, rng):
    from core.qubo_solver import build_graphcoloring_qubo
    adj = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1, n):
            if rng.random() < 0.4:
                adj[i][j] = adj[j][i] = 1.0
    k = min(3, n)
    prob = build_graphcoloring_qubo(adj, n_colors=k, n_nodes=n)
    t0 = time.perf_counter()
    emb = opt.embed(n=prob.n, sparsity=0.4, condition_estimate=5.0, problem_type='graphcoloring')
    cal = opt.calibrate_penalty(n=prob.n, sparsity=0.4, base_condition=5.0, problem_type='graphcoloring', n_candidates=6)
    return (time.perf_counter()-t0)*1000, emb.amplitude, emb.regime, cal['optimal_regime']

def bench_qap(n, rng):
    from core.qap_solver import QAPSolver, QAPInstance
    flow = [[rng.uniform(1,10) for _ in range(n)] for _ in range(n)]
    dist = [[rng.uniform(1,20) for _ in range(n)] for _ in range(n)]
    for i in range(n):
        flow[i][i] = 0; dist[i][i] = 0
    solver = QAPSolver(n_restarts=2, max_passes=5)
    t0 = time.perf_counter()
    result = solver.solve(QAPInstance(flow=flow, distance=dist, n=n))
    return (time.perf_counter()-t0)*1000, result.amplitude, 'SOLVED', 'SOLVED'

def bench_maxsat(n_vars, rng):
    from core.max_sat_solver import MaxSATSolver, MaxSATInstance, Clause
    n_clauses = n_vars * 3
    clauses = []
    for _ in range(n_clauses):
        k = rng.randint(2, 3)
        lits = rng.sample(range(1, n_vars+1), min(k, n_vars))
        lits = [l if rng.random() > 0.3 else -l for l in lits]
        clauses.append(Clause(literals=lits, weight=rng.uniform(1, 5)))
    inst = MaxSATInstance(n_variables=n_vars, clauses=clauses)
    solver = MaxSATSolver(n_restarts=2, max_passes=5)
    t0 = time.perf_counter()
    result = solver.solve(inst)
    return (time.perf_counter()-t0)*1000, result.amplitude, 'SOLVED', 'SOLVED'

def bench_maxclique(n, rng):
    from core.max_clique_solver import MaxCliqueSolver, GraphInstance
    edges = []
    for i in range(n):
        for j in range(i+1, n):
            if rng.random() < 0.4:
                edges.append((i, j))
    graph = GraphInstance(n=n, edges=edges, name="gnp_%d" % n)
    solver = MaxCliqueSolver(n_restarts=2, max_passes=5)
    t0 = time.perf_counter()
    result = solver.solve(graph)
    return (time.perf_counter()-t0)*1000, result.amplitude, 'SOLVED', 'SOLVED'

def bench_custom_qubo(n, rng):
    Q = [[0.0]*n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -rng.uniform(1, 5)
        for j in range(i+1, n):
            if rng.random() < 0.3:
                Q[i][j] = rng.uniform(-2, 2)
    t0 = time.perf_counter()
    emb = opt.embed(n=n, sparsity=0.3, condition_estimate=4.0, problem_type='custom')
    cal = opt.calibrate_penalty(n=n, sparsity=0.3, base_condition=4.0, problem_type='custom', n_candidates=6)
    return (time.perf_counter()-t0)*1000, emb.amplitude, emb.regime, cal['optimal_regime']

# Define scaling sizes per domain
DOMAINS = {
    'TSP':        {'func': bench_tsp,        'sizes': [5, 10, 20, 50, 100]},
    'MaxCut':     {'func': bench_maxcut,     'sizes': [5, 10, 20, 50, 100, 200, 500]},
    'SetCover':   {'func': bench_setcover,   'sizes': [5, 10, 20, 50, 100, 200]},
    'GraphColor': {'func': bench_graphcolor, 'sizes': [5, 10, 20, 50, 100]},
    'QAP':        {'func': bench_qap,        'sizes': [3, 5, 8, 10, 15]},
    'MaxSAT':     {'func': bench_maxsat,     'sizes': [5, 10, 20, 50, 100]},
    'MaxClique':  {'func': bench_maxclique,  'sizes': [10, 20, 50, 100, 200]},
    'CustomQUBO': {'func': bench_custom_qubo,'sizes': [10, 20, 50, 100, 200, 500, 1000]},
}

print("=" * 110)
print("  SCALING BENCHMARK — Problem Size vs. Execution Time")
print("  %d runs per (domain, size) pair" % N_RUNS)
print("=" * 110)

for domain_name, cfg in DOMAINS.items():
    func = cfg['func']
    sizes = cfg['sizes']
    print("\n  --- %s ---" % domain_name)
    print("  %-8s %12s %10s %14s %14s" % ("N", "Time (ms)", "std (ms)", "Base Regime", "Cal Regime"))
    print("  " + "-" * 65)

    for n in sizes:
        times = []
        last_result = None
        for run in range(N_RUNS):
            rng = random.Random(42 + run * 100 + n)
            t_ms, amp, base_reg, cal_reg = func(n, rng)
            times.append(t_ms)
            last_result = (amp, base_reg, cal_reg)

        mean_t = statistics.mean(times)
        std_t = statistics.stdev(times) if len(times) > 1 else 0.0
        amp, base_reg, cal_reg = last_result
        print("  %-8d %12.3f %10.3f %14s %14s" % (n, mean_t, std_t, base_reg, cal_reg))

print("\n" + "=" * 110)
print("  SCALING BENCHMARK COMPLETE")
print("=" * 110)
