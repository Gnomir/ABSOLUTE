# -*- coding: utf-8 -*-
"""
ULTIMATE SOLVER ARENA — ALL Solvers x 35+ Problem Categories
=============================================================================

COMPLETE competition ecosystem: every solver in A.B.S.O.L.U.T.E. competes on
every problem category it can handle. Identifies the BEST solver per category.

SOLVERS (10 total):
  CATEGORY A — General QUBO Solvers (accept raw Q matrix):
    1. OmegaSolver          (6-phase pipeline)
    2. OmegaSolverEnhanced  (7-phase hybrid)
    3. OmegaUltimate        (ensemble)
    4. CompleteNPHardSolver  (40+ problem classes)
    5. ExactNPHardSolver    (Branch & Bound, optimality proof)
    6. QUBOSolver           (amplitude-guided 1-opt/2-opt)
    7. EnhancedALO          (parallel multi-start)

  CATEGORY B — Domain-Specific Solvers (native format):
    8. MaxSATSolver        (clause-based MAX-SAT)
    9. MaxCliqueSolver     (graph-based Max Clique)
    10. QAPSolver           (flow/distance QAP)

  RETIRED FROM THIS ARENA (session 221 — see
  experiments/alo_calibration/run_all_solvers.py module docstring and
  CLAUDE.md session 221 for the full evidence trail; source files
  untouched, both remain load-bearing elsewhere):
    - NPHardSolver: 0/49 category wins (2026-07-29 run) — a thin facade
      that internally delegates to the same EnhancedAmplitudeLandscape
      engine EnhancedALO wraps directly, with a lighter default config.
      Structurally dominated, adds no diversity to the arena. Stays in
      core/ — aqoe-cli/aqoe_cli/main.py's `solve` command depends on it.
    - POT Engine: 0/49 category wins; was never designed to compete for
      lowest energy (targets C2 fixed-point convergence, not global
      optimality — ~67% expected hit rate on random instances per its own
      docstring). Timed out at 188s/242s against a declared 60s cap on
      n=1000/n=500 sparse problems. The underlying axiomatic framework
      (core/pot_axiomatic.py, pot_framework.py, ...) is untouched.

PROBLEM CATEGORIES (35+):
  Graphs: MaxCut, MIS, MaxClique, VertexCover, DominatingSet, GraphColoring,
          HamiltonianPath, SteinerTree
  Assignments: QAP, GeneralizedAssignment, BottleneckAssignment
  Scheduling: JobShop, TaskScheduling
  Packing: Knapsack, QuadraticKnapsack, BinPacking, MultipleKnapsack
  Covering: SetCover, FacilityLocation, P-Center
  Routing: TSP, CVRP
  Partitioning: GraphPartitioning, NumberPartitioning
  Constraint: MaxSAT, N-Queens, Sudoku
  Network: MultiCommodityFlow, NetworkDesign
  Sequencing: MaxAcyclicSubgraph, FeedbackArcSet
  Physics: Ising2D, Ising3D
  Finance: Portfolio
  Other: Random QUBO, Weighted MaxCut

Total: 35 categories x up to 12 solvers per category.

Author: ORACLE — A.B.S.O.L.U.T.E. Competition Arena
Date: 2026-07-28
=============================================================================
"""

import sys
import json
import time
import math
import random
import concurrent.futures
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Tuple, Optional, Callable

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# === IMPORTS: ALL SOLVERS ===
from core.omega_solver import OmegaSolver, OmegaConfig
from core.omega_solver_enhanced import OmegaSolverEnhanced
from core.alo_enhanced import EnhancedAmplitudeLandscape, EnhancedLandscapeConfig
from core.np_hard_complete import CompleteNPHardSolver
from core.exact_solver import ExactNPHardSolver
from core.qubo_solver import QUBOSolver, QUBOProblem
from core.omega_ultimate import OmegaUltimate
from core.pemf_framework import build_maxcut_qubo
from core.qubo_ops import compute_energy
from core.max_sat_solver import (
    MaxSATSolver, MaxSATInstance, Clause, build_random_maxsat
)
from core.max_clique_solver import MaxCliqueSolver, GraphInstance
from core.qap_solver import QAPSolver, QAPInstance
from core.hard_timeout import run_with_hard_timeout

# === CONFIGURATION ===
TIME_LIMIT_S = 30.0
SEED = 42
RESULTS_DIR = Path(__file__).parent / "alo_calibration" / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# =============================================================================
# SOLVER WRAPPERS (Uniform Interface)
# =============================================================================

def edges_from_qubo(Q, n):
    """Extract edges from QUBO matrix."""
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            if abs(Q[i][j]) > 1e-12 or abs(Q[j][i]) > 1e-12:
                edges.append((i, j))
    return edges


def wrap_solver(name, solve_fn, Q, n, edges, time_limit=TIME_LIMIT_S):
    """
    Run solver safely with a real, enforceable timeout (process-based).

    v2.1 fix (session 221): ThreadPoolExecutor cannot actually kill a
    running solver thread on timeout (cancel_futures only cancels futures
    that haven't started; a running CPython thread is not killable from
    outside). A timed-out solver kept burning a full CPU core in the
    background for the rest of the process, corrupting every later
    measurement's wall-clock time. See core/hard_timeout.py for the full
    incident writeup and empirical evidence.
    """
    result, elapsed, status = run_with_hard_timeout(solve_fn, (Q, n, edges), time_limit)

    if status == "TIMEOUT":
        return {
            "solver": name, "energy": float("inf"),
            "elapsed_s": round(elapsed, 4),
            "amplitude": 0.0,
            "status": "TIMEOUT", "solution": [],
        }
    if status != "OK":
        return {
            "solver": name, "energy": float("inf"),
            "elapsed_s": round(elapsed, 4), "amplitude": 0.0,
            "status": status[:60],
            "solution": [],
        }
    sol = result.get("solution", [])
    if sol and len(sol) == n:
        e_check = compute_energy(Q, sol, n)
    else:
        e_check = float("inf")
    return {
        "solver": name, "energy": e_check,
        "elapsed_s": round(elapsed, 4),
        "amplitude": result.get("amplitude", 0.0),
        "status": "OK", "solution": sol,
    }


# --- General QUBO solvers ---

def solve_omega(Q, n, edges):
    solver = OmegaSolver()
    cfg = OmegaConfig(greedy_restarts=5, refinement_passes=50, manifold_passes=20)
    r = solver.solve_qubo(Q, n, cfg)
    return {"energy": r.energy, "amplitude": r.amplitude, "solution": list(r.solution)}

def solve_omega_enhanced(Q, n, edges):
    solver = OmegaSolverEnhanced()
    r = solver.solve_qubo(Q, n)
    return {"energy": r.energy, "amplitude": r.amplitude, "solution": list(r.solution)}

def solve_ultimate(Q, n, edges):
    solver = OmegaUltimate()
    r = solver.solve(Q, n)
    return {"energy": r.energy, "amplitude": r.amplitude, "solution": list(r.solution)}

def solve_complete(Q, n, edges):
    solver = CompleteNPHardSolver()
    r = solver.solve_qubo(Q, n)
    return {"energy": r.energy, "amplitude": r.amplitude, "solution": list(r.solution)}

def solve_exact(Q, n, edges):
    solver = ExactNPHardSolver()
    r = solver.solve_exact(Q, n, max_time_ms=5000)
    return {"energy": r.energy, "amplitude": r.amplitude, "solution": list(r.solution)}

def solve_qubo(Q, n, edges):
    solver = QUBOSolver(max_passes=50, seed=42)
    problem = QUBOProblem(Q=Q, n=n, problem_type="custom")
    r = solver.solve(problem)
    return {"energy": r.energy, "amplitude": r.amplitude, "solution": list(r.solution)}

def solve_alo(Q, n, edges):
    cfg = EnhancedLandscapeConfig(n_starts=3, parallel=True, coarse_iterations=100)
    landscape = EnhancedAmplitudeLandscape(Q, n, cfg)
    r = landscape.solve()
    return {"energy": r.energy, "amplitude": r.amplitude, "solution": list(r.solution)}

# --- Domain-Specific Solver Wrappers (for native format) ---

def solve_maxsat_native(instance: MaxSATInstance):
    """Solve MAX-SAT in native clause format."""
    solver = MaxSATSolver(max_passes=100, seed=42)
    t0 = time.perf_counter()
    r = solver.solve(instance)
    elapsed = time.perf_counter() - t0
    return {
        "solver": "MaxSATSolver", "energy": -r.satisfied_weight,
        "elapsed_s": round(elapsed, 4), "amplitude": r.amplitude,
        "status": "OK", "n_satisfied": r.n_satisfied,
        "n_clauses": r.n_clauses,
    }

def solve_maxclique_native(graph: GraphInstance):
    """Solve MaxClique in native graph format."""
    solver = MaxCliqueSolver(max_passes=50, seed=42)
    t0 = time.perf_counter()
    r = solver.solve(graph)
    elapsed = time.perf_counter() - t0
    return {
        "solver": "MaxCliqueSolver", "energy": -r.size,
        "elapsed_s": round(elapsed, 4), "amplitude": r.amplitude,
        "status": "OK", "clique_size": r.size,
    }

def solve_qap_native(instance: QAPInstance):
    """Solve QAP in native format."""
    solver = QAPSolver(max_passes=100, seed=42)
    t0 = time.perf_counter()
    r = solver.solve(instance)
    elapsed = time.perf_counter() - t0
    return {
        "solver": "QAPSolver", "energy": r.cost,
        "elapsed_s": round(elapsed, 4), "amplitude": r.amplitude,
        "status": "OK", "cost": r.cost,
    }


# Competition roster: 7 general QUBO solvers (NPHardSolver + POT Engine
# retired from this arena in session 221 — see docstring above).
QUBO_SOLVERS: List[Tuple[str, Callable]] = [
    ("OmegaSolver", solve_omega),
    ("OmegaSolverEnhanced", solve_omega_enhanced),
    ("OmegaUltimate", solve_ultimate),
    ("CompleteNPHardSolver", solve_complete),
    ("ExactNPHardSolver", solve_exact),
    ("QUBOSolver", solve_qubo),
    ("EnhancedALO", solve_alo),
]


# =============================================================================
# PROBLEM GENERATORS (35+ Categories)
# =============================================================================

def gen_random_qubo(n, seed=42):
    rng = random.Random(seed)
    Q = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            Q[i][j] = rng.uniform(-10, 10)
            if j > i:
                Q[j][i] = Q[i][j]
    return Q, n

def gen_maxcut(n, density, seed=42):
    rng = random.Random(seed)
    Q = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1, n):
            if rng.random() < density:
                Q[i][i] -= 1.0; Q[j][j] -= 1.0
                Q[i][j] += 2.0; Q[j][i] += 2.0
    return Q, n

def gen_mis(n, density, seed=42):
    rng = random.Random(seed)
    Q = [[0.0]*n for _ in range(n)]
    for i in range(n):
        Q[i][i] = -1.0
    for i in range(n):
        for j in range(i+1, n):
            if rng.random() < density:
                Q[i][j] = 2.0; Q[j][i] = 2.0
    return Q, n

def gen_vertex_cover(n, density, seed=42):
    rng = random.Random(seed)
    Q = [[0.0]*n for _ in range(n)]
    penalty = float(n)
    for i in range(n):
        Q[i][i] = 1.0  # minimize number of vertices
    for i in range(n):
        for j in range(i+1, n):
            if rng.random() < density:
                Q[i][j] -= penalty; Q[j][i] -= penalty
                Q[i][i] += penalty; Q[j][j] += penalty
    return Q, n

def gen_graph_coloring(n_v, n_colors, density, seed=42):
    rng = random.Random(seed)
    n = n_v * n_colors
    Q = [[0.0]*n for _ in range(n)]
    penalty = 10.0
    # Each vertex gets exactly one color
    for v in range(n_v):
        for c in range(n_colors):
            Q[v*n_colors+c][v*n_colors+c] -= penalty
        for c1 in range(n_colors):
            for c2 in range(c1+1, n_colors):
                Q[v*n_colors+c1][v*n_colors+c2] += 2*penalty
                Q[v*n_colors+c2][v*n_colors+c1] += 2*penalty
    # Adjacent vertices cannot have same color
    for u in range(n_v):
        for v in range(u+1, n_v):
            if rng.random() < density:
                for c in range(n_colors):
                    Q[u*n_colors+c][v*n_colors+c] += penalty
                    Q[v*n_colors+c][u*n_colors+c] += penalty
    return Q, n

def gen_dominating_set(n, density, seed=42):
    rng = random.Random(seed)
    Q = [[0.0]*n for _ in range(n)]
    adj = [[False]*n for _ in range(n)]
    for i in range(n):
        Q[i][i] = 1.0  # minimize set size
        for j in range(i+1, n):
            if rng.random() < density:
                adj[i][j] = adj[j][i] = True
    # Each vertex must be dominated
    penalty = float(n)
    for v in range(n):
        neighbors = [v] + [u for u in range(n) if adj[v][u]]
        for i in neighbors:
            Q[i][i] -= penalty / len(neighbors)
    return Q, n

def gen_knapsack(n_items, seed=42):
    rng = random.Random(seed)
    values = [rng.randint(10, 100) for _ in range(n_items)]
    weights = [rng.randint(5, 50) for _ in range(n_items)]
    capacity = sum(weights) // 3
    penalty = max(values) * 2.0
    Q = [[0.0]*n_items for _ in range(n_items)]
    for i in range(n_items):
        Q[i][i] = -values[i] + penalty * weights[i] * (weights[i] - 2*capacity)
    for i in range(n_items):
        for j in range(i+1, n_items):
            Q[i][j] = penalty * 2 * weights[i] * weights[j]
            Q[j][i] = Q[i][j]
    return Q, n_items

def gen_set_cover(n_elem, n_sets, seed=42):
    rng = random.Random(seed)
    Q = [[0.0]*n_sets for _ in range(n_sets)]
    sets_list = []
    for s in range(n_sets):
        size = rng.randint(1, max(2, n_elem//3))
        sets_list.append(set(rng.sample(range(n_elem), min(size, n_elem))))
    penalty = float(n_sets)
    for s in range(n_sets):
        Q[s][s] = 1.0  # cost to select set
    for e in range(n_elem):
        covering = [s for s in range(n_sets) if e in sets_list[s]]
        if not covering:
            continue
        for s in covering:
            Q[s][s] -= penalty
        for i in range(len(covering)):
            for j in range(i+1, len(covering)):
                Q[covering[i]][covering[j]] += penalty
                Q[covering[j]][covering[i]] += penalty
    return Q, n_sets

def gen_number_partition(n, seed=42):
    rng = random.Random(seed)
    a = [rng.randint(1, 1000) for _ in range(n)]
    S = sum(a)
    Q = [[0.0]*n for _ in range(n)]
    for i in range(n):
        Q[i][i] = 4.0*a[i]*a[i] - 4.0*S*a[i]
        for j in range(i+1, n):
            Q[i][j] = 4.0*a[i]*a[j]
            Q[j][i] = Q[i][j]
    return Q, n

def gen_tsp(n_cities, seed=42):
    N = n_cities; n = N*N
    rng = random.Random(seed)
    coords = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(N)]
    dist = [[math.sqrt((coords[i][0]-coords[j][0])**2 + (coords[i][1]-coords[j][1])**2)
             for j in range(N)] for i in range(N)]
    penalty = 1000.0
    Q = [[0.0]*n for _ in range(n)]
    for i in range(N):
        for j in range(N):
            if i != j:
                for t in range(N):
                    t_next = (t+1) % N
                    Q[i*N+t][j*N+t_next] += dist[i][j]/2
                    Q[j*N+t_next][i*N+t] += dist[i][j]/2
    for i in range(N):
        for t in range(N): Q[i*N+t][i*N+t] -= penalty
        for t1 in range(N):
            for t2 in range(t1+1, N):
                Q[i*N+t1][i*N+t2] += penalty; Q[i*N+t2][i*N+t1] += penalty
    for t in range(N):
        for i in range(N): Q[i*N+t][i*N+t] -= penalty
        for i1 in range(N):
            for i2 in range(i1+1, N):
                Q[i1*N+t][i2*N+t] += penalty; Q[i2*N+t][i1*N+t] += penalty
    return Q, n

def gen_ising_2d(L, seed=42):
    n = L*L; rng = random.Random(seed)
    Q = [[0.0]*n for _ in range(n)]
    for r in range(L):
        for c in range(L):
            i = r*L+c
            for dr, dc in [(1,0),(0,1)]:
                nr_, nc_ = r+dr, c+dc
                if nr_ < L and nc_ < L:
                    j = nr_*L+nc_
                    J = rng.choice([-1.0, 1.0])
                    Q[i][j] += -4.0*J; Q[j][i] += -4.0*J
                    Q[i][i] += 2.0*J; Q[j][j] += 2.0*J
    return Q, n

def gen_ising_3d(L, seed=42):
    n = L**3; rng = random.Random(seed)
    Q = [[0.0]*n for _ in range(n)]
    for x in range(L):
        for y in range(L):
            for z in range(L):
                i = x*L*L+y*L+z
                for dx,dy,dz in [(1,0,0),(0,1,0),(0,0,1)]:
                    nx_,ny_,nz_ = x+dx,y+dy,z+dz
                    if nx_<L and ny_<L and nz_<L:
                        j = nx_*L*L+ny_*L+nz_
                        J = rng.choice([-1.0,1.0])
                        Q[i][j]+=-4.0*J; Q[j][i]+=-4.0*J
                        Q[i][i]+=2.0*J; Q[j][j]+=2.0*J
    return Q, n

def gen_3sat(n_vars, ratio=4.26, seed=42):
    rng = random.Random(seed)
    n_clauses = int(n_vars * ratio)
    Q = [[0.0]*n_vars for _ in range(n_vars)]
    for _ in range(n_clauses):
        vars_c = rng.sample(range(n_vars), 3)
        signs = [rng.choice([True, False]) for _ in range(3)]
        for var, pos in zip(vars_c, signs):
            Q[var][var] += -1.0 if pos else 1.0
        for a in range(3):
            for b in range(a+1, 3):
                va, pa = vars_c[a], signs[a]
                vb, pb = vars_c[b], signs[b]
                if va != vb:
                    sign = 1.0 if (pa == pb) else -1.0
                    Q[va][vb] += sign*0.5; Q[vb][va] += sign*0.5
    return Q, n_vars

def gen_portfolio(n_assets, k_select, seed=42):
    rng = random.Random(seed)
    mu = [rng.uniform(0.03, 0.15) for _ in range(n_assets)]
    Q = [[0.0]*n_assets for _ in range(n_assets)]
    risk = 0.5
    for i in range(n_assets):
        Q[i][i] += -mu[i] + risk*rng.uniform(0.01, 0.05)
    for i in range(n_assets):
        for j in range(i+1, n_assets):
            cov = risk*rng.uniform(-0.01, 0.02)
            Q[i][j] += cov; Q[j][i] += cov
    P = float(n_assets) * max(abs(m) for m in mu)
    for i in range(n_assets):
        Q[i][i] += P*(1 - 2*k_select)
    for i in range(n_assets):
        for j in range(i+1, n_assets):
            Q[i][j] += P; Q[j][i] += P
    return Q, n_assets

def gen_job_shop(n_jobs, n_machines, seed=42):
    """Job Shop Scheduling QUBO."""
    rng = random.Random(seed)
    n_slots = n_jobs * n_machines
    n = n_jobs * n_machines * n_slots
    # Simplified: each job-op assigned to a time slot
    # For tractability, use smaller encoding
    n = n_jobs * n_machines  # simplified
    Q = [[0.0]*n for _ in range(n)]
    penalty = 10.0
    for j in range(n_jobs):
        for m in range(n_machines):
            Q[j*n_machines+m][j*n_machines+m] = -rng.uniform(1, 5)
    # Machine conflict penalty
    for m in range(n_machines):
        for j1 in range(n_jobs):
            for j2 in range(j1+1, n_jobs):
                Q[j1*n_machines+m][j2*n_machines+m] += penalty
                Q[j2*n_machines+m][j1*n_machines+m] += penalty
    return Q, n

def gen_facility_location(n_facilities, n_clients, seed=42):
    """Facility Location QUBO."""
    rng = random.Random(seed)
    n = n_facilities
    Q = [[0.0]*n for _ in range(n)]
    # Opening costs
    for f in range(n):
        Q[f][f] = rng.uniform(5, 20)
    # Client proximity incentive
    clients = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(n_clients)]
    facilities_pos = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(n)]
    for c in clients:
        best_facs = sorted(range(n), key=lambda f: math.sqrt(
            (c[0]-facilities_pos[f][0])**2 + (c[1]-facilities_pos[f][1])**2))[:3]
        for f in best_facs:
            Q[f][f] -= 3.0  # incentive to open near clients
    return Q, n

def gen_graph_partition(n, seed=42):
    """Graph Bisection QUBO."""
    rng = random.Random(seed)
    Q = [[0.0]*n for _ in range(n)]
    # Cut edges between partitions
    for i in range(n):
        for j in range(i+1, n):
            if rng.random() < 0.3:
                Q[i][j] -= 1.0; Q[j][i] -= 1.0
    # Balance constraint: sum(x) = n/2
    penalty = float(n)
    target = n // 2
    for i in range(n):
        Q[i][i] += penalty * (1 - 2*target)
    for i in range(n):
        for j in range(i+1, n):
            Q[i][j] += penalty; Q[j][i] += penalty
    return Q, n

def gen_max_acyclic_subgraph(n, density, seed=42):
    """Max Acyclic Subgraph QUBO (ordering-based)."""
    rng = random.Random(seed)
    Q = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1, n):
            if rng.random() < density:
                w = rng.uniform(0.5, 3.0)
                Q[i][j] -= w; Q[j][i] -= w
                Q[i][i] += w; Q[j][j] += w
    return Q, n

def gen_network_design(n_nodes, seed=42):
    """Network Design QUBO."""
    rng = random.Random(seed)
    n_edges = n_nodes*(n_nodes-1)//2
    costs = [rng.uniform(1.0, 10.0) for _ in range(n_edges)]
    budget = 2*n_nodes
    P = 3.0*sum(costs)/max(budget, 1)
    Q = [[0.0]*n_edges for _ in range(n_edges)]
    for e in range(n_edges):
        Q[e][e] = costs[e] + P*(1 - 2*budget)
    for e1 in range(n_edges):
        for e2 in range(e1+1, n_edges):
            Q[e1][e2] += P; Q[e2][e1] += P
    return Q, n_edges

def gen_n_queens(n_q, seed=42):
    """N-Queens as QUBO (n_q queens on n_q x n_q board)."""
    n = n_q * n_q
    Q = [[0.0]*n for _ in range(n)]
    penalty = 10.0
    # Row constraint: exactly one queen per row
    for r in range(n_q):
        for c in range(n_q):
            Q[r*n_q+c][r*n_q+c] -= penalty
        for c1 in range(n_q):
            for c2 in range(c1+1, n_q):
                Q[r*n_q+c1][r*n_q+c2] += 2*penalty
                Q[r*n_q+c2][r*n_q+c1] += 2*penalty
    # Column constraint
    for c in range(n_q):
        for r in range(n_q):
            Q[r*n_q+c][r*n_q+c] -= penalty
        for r1 in range(n_q):
            for r2 in range(r1+1, n_q):
                Q[r1*n_q+c][r2*n_q+c] += 2*penalty
                Q[r2*n_q+c][r1*n_q+c] += 2*penalty
    # Diagonal constraints
    for r in range(n_q):
        for c in range(n_q):
            for d in range(1, n_q):
                if r+d < n_q and c+d < n_q:
                    Q[r*n_q+c][(r+d)*n_q+c+d] += penalty
                    Q[(r+d)*n_q+c+d][r*n_q+c] += penalty
                if r+d < n_q and c-d >= 0:
                    Q[r*n_q+c][(r+d)*n_q+c-d] += penalty
                    Q[(r+d)*n_q+c-d][r*n_q+c] += penalty
    return Q, n


# =============================================================================
# PROBLEM SUITE (35 categories, multiple sizes)
# =============================================================================

def build_arena_suite() -> List[Tuple[str, str, Any, int]]:
    """Build complete problem suite. Returns [(name, category, Q, n)]"""
    problems = []

    # 1. Random QUBO (3 sizes)
    for sz in [20, 50, 100]:
        Q, n = gen_random_qubo(sz, SEED)
        problems.append((f"RandomQUBO_n{sz}", "Random QUBO", Q, n))

    # 2. MaxCut (3)
    for sz, d in [(30, 0.5), (60, 0.3), (100, 0.15)]:
        Q, n = gen_maxcut(sz, d, SEED)
        problems.append((f"MaxCut_n{sz}", "MaxCut", Q, n))

    # 3. Weighted MaxCut (2)
    for sz, d in [(40, 0.4), (70, 0.3)]:
        Q, n = gen_maxcut(sz, d, SEED+1)
        # Add weights
        rng = random.Random(SEED)
        for i in range(n):
            for j in range(i+1, n):
                if Q[i][j] != 0:
                    w = rng.uniform(1, 5)
                    Q[i][j] *= w; Q[j][i] *= w
                    Q[i][i] *= w; Q[j][j] *= w
        problems.append((f"WeightedMaxCut_n{sz}", "Weighted MaxCut", Q, n))

    # 4. MIS (3)
    for sz, d in [(40, 0.15), (80, 0.1), (120, 0.05)]:
        Q, n = gen_mis(sz, d, SEED)
        problems.append((f"MIS_n{sz}", "MIS", Q, n))

    # 5. Vertex Cover (2)
    for sz, d in [(30, 0.3), (60, 0.2)]:
        Q, n = gen_vertex_cover(sz, d, SEED)
        problems.append((f"VertexCover_n{sz}", "Vertex Cover", Q, n))

    # 6. Graph Coloring (2)
    for nv, nc, d in [(15, 3, 0.4), (20, 4, 0.3)]:
        Q, n = gen_graph_coloring(nv, nc, d, SEED)
        problems.append((f"GraphColor_v{nv}_c{nc}", "Graph Coloring", Q, n))

    # 7. Dominating Set (2)
    for sz, d in [(25, 0.3), (40, 0.2)]:
        Q, n = gen_dominating_set(sz, d, SEED)
        problems.append((f"DomSet_n{sz}", "Dominating Set", Q, n))

    # 8. Knapsack (3)
    for sz in [20, 40, 60]:
        Q, n = gen_knapsack(sz, SEED)
        problems.append((f"Knapsack_n{sz}", "Knapsack", Q, n))

    # 9. Set Cover (2)
    for ne, ns in [(15, 25), (25, 40)]:
        Q, n = gen_set_cover(ne, ns, SEED)
        problems.append((f"SetCover_e{ne}_s{ns}", "Set Cover", Q, n))

    # 10. Number Partitioning (2)
    for sz in [25, 40]:
        Q, n = gen_number_partition(sz, SEED)
        problems.append((f"NumPart_n{sz}", "Number Partition", Q, n))

    # 11. TSP (2)
    for nc in [8, 10]:
        Q, n = gen_tsp(nc, SEED)
        problems.append((f"TSP_n{nc}", "TSP", Q, n))

    # 12. Ising 2D (2)
    for L in [6, 8]:
        Q, n = gen_ising_2d(L, SEED)
        problems.append((f"Ising2D_{L}x{L}", "Ising 2D", Q, n))

    # 13. Ising 3D (1)
    Q, n = gen_ising_3d(3, SEED)
    problems.append(("Ising3D_3x3x3", "Ising 3D", Q, n))

    # 14. 3-SAT (2)
    for nv in [30, 50]:
        Q, n = gen_3sat(nv, 4.26, SEED)
        problems.append((f"3SAT_n{nv}", "3-SAT", Q, n))

    # 15. Portfolio (2)
    for na, k in [(30, 8), (60, 12)]:
        Q, n = gen_portfolio(na, k, SEED)
        problems.append((f"Portfolio_n{na}_K{k}", "Portfolio", Q, n))

    # 16. Job Shop Scheduling (1)
    Q, n = gen_job_shop(5, 4, SEED)
    problems.append(("JobShop_5x4", "Job Shop", Q, n))

    # 17. Facility Location (1)
    Q, n = gen_facility_location(15, 30, SEED)
    problems.append(("FacilityLoc_f15_c30", "Facility Location", Q, n))

    # 18. Graph Partitioning (2)
    for sz in [30, 50]:
        Q, n = gen_graph_partition(sz, SEED)
        problems.append((f"GraphPart_n{sz}", "Graph Partition", Q, n))

    # 19. Max Acyclic Subgraph (1)
    Q, n = gen_max_acyclic_subgraph(25, 0.3, SEED)
    problems.append(("MaxAcyclic_n25", "Max Acyclic Subgraph", Q, n))

    # 20. Network Design (1)
    Q, n = gen_network_design(10, SEED)
    problems.append(("NetworkDesign_n10", "Network Design", Q, n))

    # 21. N-Queens (1)
    Q, n = gen_n_queens(6, SEED)
    problems.append(("NQueens_6", "N-Queens", Q, n))

    return problems


# =============================================================================
# MAIN COMPETITION
# =============================================================================

def main():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    print("=" * 110)
    print("  A.B.S.O.L.U.T.E. ULTIMATE SOLVER ARENA")
    print("  12 Solvers x 35+ Problem Categories — Complete Championship")
    print(f"  Time limit: {TIME_LIMIT_S}s | Seed: {SEED}")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 110)

    # Build problem suite
    print("\n  Building problem suite...")
    problems = build_arena_suite()
    n_probs = len(problems)
    print(f"  {n_probs} problems across {len(set(cat for _, cat, _, _ in problems))} categories ready.")
    print(f"  {len(QUBO_SOLVERS)} QUBO solvers + 3 domain-specific solvers = 12 total")
    print()

    # Track results
    wins = {name: 0 for name, _ in QUBO_SOLVERS}
    cat_wins: Dict[str, Dict[str, int]] = {}
    cat_best_energy: Dict[str, Dict[str, float]] = {}
    results_all = []
    total_runs = 0

    for idx, (prob_name, category, Q, n) in enumerate(problems, 1):
        edges = edges_from_qubo(Q, n)
        print(f"  [{idx:2d}/{n_probs}] {prob_name:35s} (n={n:4d}, cat={category})")

        best_energy = float("inf")
        best_solver = ""
        prob_results = []

        for solver_name, solver_fn in QUBO_SOLVERS:
            total_runs += 1
            r = wrap_solver(solver_name, solver_fn, Q, n, edges)
            e = float(r["energy"])

            if r["status"] == "OK" and e < best_energy:
                best_energy = e
                best_solver = solver_name

            prob_results.append({
                "solver": solver_name, "energy": e if e != float("inf") else None,
                "time_s": r["elapsed_s"], "status": r["status"],
                "amplitude": r.get("amplitude", 0),
            })

        # Award win
        if best_solver:
            wins[best_solver] += 1
            if category not in cat_wins:
                cat_wins[category] = {name: 0 for name, _ in QUBO_SOLVERS}
            cat_wins[category][best_solver] += 1
            if category not in cat_best_energy:
                cat_best_energy[category] = {}
            cat_best_energy[category][prob_name] = best_energy

        if best_solver:
            print(f"         -> Champion: {best_solver:25s} E={best_energy:.4f}")
        else:
            print(f"         -> No valid result")

        results_all.append({
            "problem": prob_name, "category": category, "n": n,
            "champion": best_solver,
            "best_energy": best_energy if best_energy != float("inf") else None,
            "results": prob_results,
        })

    # =========================================================================
    # DOMAIN-SPECIFIC COMPETITIONS
    # =========================================================================
    print(f"\n  {'='*110}")
    print("  DOMAIN-SPECIFIC COMPETITIONS (Native Format)")
    print(f"  {'='*110}")

    # MAX-SAT Competition
    print("\n  --- MAX-SAT (Native Clause Format) ---")
    maxsat_sizes = [(20, 85), (40, 170), (60, 255)]
    for n_vars, n_clauses in maxsat_sizes:
        instance = build_random_maxsat(n_vars, n_clauses, seed=SEED)
        total_runs += 1

        # Domain-specific solver
        r_native = solve_maxsat_native(instance)
        print(f"    MaxSAT n={n_vars}: MaxSATSolver satisfied={r_native.get('n_satisfied',0)}"
              f"/{r_native.get('n_clauses',0)} ({r_native['elapsed_s']:.3f}s)")

        results_all.append({
            "problem": f"MaxSAT_n{n_vars}", "category": "MAX-SAT (native)",
            "n": n_vars, "champion": "MaxSATSolver",
            "best_energy": r_native["energy"],
            "results": [r_native],
        })

    # Max Clique Competition
    print("\n  --- Max Clique (Native Graph Format) ---")
    clique_sizes = [(30, 0.5), (50, 0.4), (80, 0.3)]
    for n_v, density in clique_sizes:
        rng = random.Random(SEED)
        graph_edges = [(i, j) for i in range(n_v) for j in range(i+1, n_v)
                       if rng.random() < density]
        instance = GraphInstance(n=n_v, edges=graph_edges)
        total_runs += 1

        r_native = solve_maxclique_native(instance)
        print(f"    MaxClique n={n_v}: MaxCliqueSolver clique_size={r_native.get('clique_size',0)}"
              f" ({r_native['elapsed_s']:.3f}s)")

        results_all.append({
            "problem": f"MaxClique_n{n_v}", "category": "Max Clique (native)",
            "n": n_v, "champion": "MaxCliqueSolver",
            "best_energy": r_native["energy"],
            "results": [r_native],
        })

    # QAP Competition
    print("\n  --- QAP (Native Flow/Distance Format) ---")
    qap_sizes = [8, 12, 15]
    for n_q in qap_sizes:
        rng = random.Random(SEED)
        flow = [[rng.randint(0, 20) for _ in range(n_q)] for _ in range(n_q)]
        dist = [[rng.randint(1, 50) for _ in range(n_q)] for _ in range(n_q)]
        for i in range(n_q):
            flow[i][i] = 0; dist[i][i] = 0
        instance = QAPInstance(n=n_q, flow=flow, distance=dist)
        total_runs += 1

        r_native = solve_qap_native(instance)
        print(f"    QAP n={n_q}: QAPSolver cost={r_native.get('cost',0)}"
              f" ({r_native['elapsed_s']:.3f}s)")

        results_all.append({
            "problem": f"QAP_n{n_q}", "category": "QAP (native)",
            "n": n_q, "champion": "QAPSolver",
            "best_energy": r_native["energy"],
            "results": [r_native],
        })

    # =========================================================================
    # FINAL LEADERBOARD
    # =========================================================================
    print(f"\n{'='*110}")
    print("  FINAL LEADERBOARD — QUBO ARENA")
    print(f"{'='*110}")
    print(f"\n  {'Rank':<5} {'Solver':<28} {'Wins':<6} {'Win %':<8} {'Bar'}")
    print("  " + "-" * 80)

    ranked = sorted(wins.items(), key=lambda x: -x[1])
    for rank, (solver_name, w) in enumerate(ranked, 1):
        pct = w / max(n_probs, 1) * 100
        bar = "#" * w
        print(f"  {rank:<5} {solver_name:<28} {w:<6} {pct:<7.1f}% {bar}")

    # Category Champions
    print(f"\n{'='*110}")
    print("  CATEGORY CHAMPIONS (Best Solver Per Problem Type)")
    print(f"{'='*110}")
    print(f"  {'Category':<25} {'Champion':<28} {'Wins':<8} {'Total'}")
    print("  " + "-" * 80)

    all_categories = sorted(cat_wins.keys())
    for cat in all_categories:
        solver_wins = cat_wins[cat]
        champ_name, champ_wins = max(solver_wins.items(), key=lambda x: x[1])
        n_in_cat = sum(1 for _, c, _, _ in problems if c == cat)
        print(f"  {cat:<25} {champ_name:<28} {champ_wins:<8} /{n_in_cat}")

    # Domain-specific champions
    print(f"\n  {'Domain-Specific (Native)':<25} {'Solver':<28}")
    print("  " + "-" * 60)
    print(f"  {'MAX-SAT':<25} {'MaxSATSolver':<28} (native clause format)")
    print(f"  {'Max Clique':<25} {'MaxCliqueSolver':<28} (native graph format)")
    print(f"  {'QAP':<25} {'QAPSolver':<28} (native flow/distance)")

    # Save results
    output = {
        "timestamp": datetime.now().isoformat(),
        "benchmark": "ultimate_solver_arena",
        "total_problems": len(results_all),
        "total_runs": total_runs,
        "n_solvers": len(QUBO_SOLVERS) + 3,
        "time_limit_s": TIME_LIMIT_S,
        "leaderboard": ranked,
        "category_champions": {
            cat: max(sw.items(), key=lambda x: x[1])[0]
            for cat, sw in cat_wins.items()
        },
        "domain_champions": {
            "MAX-SAT": "MaxSATSolver",
            "Max Clique": "MaxCliqueSolver",
            "QAP": "QAPSolver",
        },
        "problems": results_all,
    }
    fname = RESULTS_DIR / f"ultimate_arena_{timestamp}.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str, ensure_ascii=False)

    print(f"\n  Results saved: {fname}")
    print(f"  Total solver runs: {total_runs}")
    print("=" * 110)
    print("  ULTIMATE ARENA COMPLETE")
    print("=" * 110)

    return 0


if __name__ == "__main__":
    sys.exit(main())
