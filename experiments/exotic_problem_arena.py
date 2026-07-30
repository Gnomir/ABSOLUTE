# -*- coding: utf-8 -*-
"""
EXOTIC PROBLEM ARENA — 15 NEVER-TESTED Categories
=============================================================================

Problems that were NEVER competitively benchmarked before.
These should reveal NEW champions that the standard arena missed.

NEW CATEGORIES (never in ultimate_solver_arena or mega_competition):
  1.  Hamiltonian Path         — visit every vertex exactly once
  2.  Quadratic Knapsack       — item-item synergy profits
  3.  Bin Packing              — minimize bins used
  4.  Multiple Knapsack        — multi-container assignment
  5.  CVRP                     — capacitated vehicle routing
  6.  Generalized Assignment   — agents with capacities
  7.  Feedback Arc Set         — minimize cycles
  8.  Minimum Linear Arrange   — minimize edge lengths in ordering
  9.  p-Center                 — minimize max distance
  10. Multi-Commodity Flow     — route multiple commodities
  11. Sudoku                   — constraint-heavy puzzle
  12. Community Detection      — modularity optimization (NEW!)
  13. Feature Selection        — ML-inspired sparse selection (NEW!)
  14. Maximum Diversity        — dispersion/separation (NEW!)
  15. Frequency Assignment     — telecom channel allocation (NEW!)

Total: 50+ problem instances × 7 solvers = 350+ runs.
These problems stress DIFFERENT solver capabilities than standard MaxCut/MIS.

RETIRED FROM THIS ARENA (session 221 — see
experiments/alo_calibration/run_all_solvers.py module docstring and
CLAUDE.md session 221 for the full evidence trail; source files
untouched, both remain load-bearing elsewhere): NPHardSolver (0-win facade
over EnhancedALO's own engine; aqoe-cli still depends on it directly) and
POT Engine (never designed to compete for lowest energy; catastrophic
timeouts at scale). Underlying POT axiomatic theory files untouched.

Author: ORACLE — A.B.S.O.L.U.T.E. Exotic Arena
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

# === CONFIGURATION ===
TIME_LIMIT_S = 30.0
SEED = 42
RESULTS_DIR = Path(__file__).parent / "alo_calibration" / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# =============================================================================
# SOLVER WRAPPERS (identical to ultimate_solver_arena)
# =============================================================================

def solve_omega(Q, n, edges):
    solver = OmegaSolver()
    config = OmegaConfig(greedy_restarts=5, refinement_passes=50, manifold_passes=20)
    r = solver.solve_qubo(Q, n, config)
    return r.solution, r.energy

def solve_omega_enhanced(Q, n, edges):
    solver = OmegaSolverEnhanced()
    r = solver.solve_qubo(Q, n)
    return r.solution, r.energy

def solve_ultimate(Q, n, edges):
    solver = OmegaUltimate()
    r = solver.solve(Q, n)
    return r.solution, r.energy

def solve_complete(Q, n, edges):
    solver = CompleteNPHardSolver()
    r = solver.solve_qubo(Q, n)
    return r.solution, r.energy

def solve_exact(Q, n, edges):
    solver = ExactNPHardSolver()
    r = solver.solve_exact(Q, n, max_time_ms=5000)
    return r.solution, r.energy

def solve_qubo(Q, n, edges):
    solver = QUBOSolver(max_passes=50, seed=42)
    prob = QUBOProblem(Q=Q, n=n, problem_type="custom")
    r = solver.solve(prob)
    return r.solution, r.energy

def solve_alo(Q, n, edges):
    config = EnhancedLandscapeConfig(n_starts=3, parallel=True, coarse_iterations=100)
    landscape = EnhancedAmplitudeLandscape(Q, n, config)
    r = landscape.solve()
    return r.solution, r.energy

# Competition roster: 7 solvers (NPHardSolver + POT Engine retired from
# this arena in session 221 — see module docstring above).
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
# EXOTIC PROBLEM GENERATORS (NEVER TESTED BEFORE)
# =============================================================================

# --- 1. HAMILTONIAN PATH ---
def gen_hamiltonian_path(n_v, density=0.6, seed=42):
    """Hamiltonian Path: visit every vertex exactly once via existing edges."""
    rng = random.Random(seed)
    n = n_v * n_v  # position-based encoding
    Q = [[0.0]*n for _ in range(n)]
    penalty = float(n_v) * 10.0

    # Each vertex appears exactly once in the path
    for v in range(n_v):
        for t in range(n_v):
            Q[v*n_v+t][v*n_v+t] -= penalty
        for t1 in range(n_v):
            for t2 in range(t1+1, n_v):
                Q[v*n_v+t1][v*n_v+t2] += 2*penalty
                Q[v*n_v+t2][v*n_v+t1] += 2*penalty

    # Each position has exactly one vertex
    for t in range(n_v):
        for v in range(n_v):
            Q[v*n_v+t][v*n_v+t] -= penalty
        for v1 in range(n_v):
            for v2 in range(v1+1, n_v):
                Q[v1*n_v+t][v2*n_v+t] += 2*penalty
                Q[v2*n_v+t][v1*n_v+t] += 2*penalty

    # Edge penalty: consecutive vertices must be connected
    edges_exist = [[False]*n_v for _ in range(n_v)]
    for i in range(n_v):
        for j in range(i+1, n_v):
            if rng.random() < density:
                edges_exist[i][j] = edges_exist[j][i] = True
    for t in range(n_v-1):
        for v1 in range(n_v):
            for v2 in range(n_v):
                if v1 != v2 and not edges_exist[v1][v2]:
                    Q[v1*n_v+t][v2*n_v+(t+1)] += penalty
                    Q[v2*n_v+(t+1)][v1*n_v+t] += penalty
    return Q, n


# --- 2. QUADRATIC KNAPSACK ---
def gen_quadratic_knapsack(n_items, seed=42):
    """Quadratic Knapsack: item pairs have synergy profits."""
    rng = random.Random(seed)
    values = [rng.randint(10, 100) for _ in range(n_items)]
    synergy = [[0]*n_items for _ in range(n_items)]
    for i in range(n_items):
        for j in range(i+1, n_items):
            if rng.random() < 0.3:
                synergy[i][j] = rng.randint(5, 50)
    weights = [rng.randint(5, 40) for _ in range(n_items)]
    capacity = sum(weights) // 3
    penalty = (max(values) + 50) * 2.0

    Q = [[0.0]*n_items for _ in range(n_items)]
    for i in range(n_items):
        Q[i][i] = -values[i] + penalty * weights[i] * (weights[i] - 2*capacity)
    for i in range(n_items):
        for j in range(i+1, n_items):
            Q[i][j] = -synergy[i][j] + penalty * 2 * weights[i] * weights[j]
            Q[j][i] = Q[i][j]
    return Q, n_items


# --- 3. BIN PACKING ---
def gen_bin_packing(n_items, n_bins, bin_capacity=100, seed=42):
    """Bin Packing: assign items to minimum bins."""
    rng = random.Random(seed)
    sizes = [rng.randint(10, bin_capacity//2) for _ in range(n_items)]
    n = n_items * n_bins + n_bins  # item-bin assignment + bin-used indicators
    Q = [[0.0]*n for _ in range(n)]
    penalty = 100.0

    # Each item assigned to exactly one bin
    for i in range(n_items):
        for b in range(n_bins):
            idx = i * n_bins + b
            Q[idx][idx] -= penalty
        for b1 in range(n_bins):
            for b2 in range(b1+1, n_bins):
                idx1 = i * n_bins + b1
                idx2 = i * n_bins + b2
                Q[idx1][idx2] += 2*penalty
                Q[idx2][idx1] += 2*penalty

    # Bin capacity constraint
    base = n_items * n_bins
    for b in range(n_bins):
        # Minimize bins used
        Q[base+b][base+b] = 1.0
        # Capacity penalty
        for i in range(n_items):
            for j in range(i+1, n_items):
                idx_i = i * n_bins + b
                idx_j = j * n_bins + b
                if sizes[i] + sizes[j] > bin_capacity:
                    Q[idx_i][idx_j] += penalty
                    Q[idx_j][idx_i] += penalty
    return Q, n


# --- 4. MULTIPLE KNAPSACK ---
def gen_multiple_knapsack(n_items, n_knapsacks, seed=42):
    """Multiple Knapsack: assign items to k knapsacks with capacities."""
    rng = random.Random(seed)
    values = [rng.randint(10, 100) for _ in range(n_items)]
    weights = [rng.randint(5, 30) for _ in range(n_items)]
    capacities = [sum(weights) // (n_knapsacks+1) for _ in range(n_knapsacks)]
    n = n_items * n_knapsacks
    penalty = max(values) * 3.0
    Q = [[0.0]*n for _ in range(n)]

    for i in range(n_items):
        for k in range(n_knapsacks):
            Q[i*n_knapsacks+k][i*n_knapsacks+k] = -values[i]
        # At most one knapsack per item
        for k1 in range(n_knapsacks):
            for k2 in range(k1+1, n_knapsacks):
                Q[i*n_knapsacks+k1][i*n_knapsacks+k2] += penalty
                Q[i*n_knapsacks+k2][i*n_knapsacks+k1] += penalty

    # Capacity constraints
    for k in range(n_knapsacks):
        cap = capacities[k]
        for i in range(n_items):
            for j in range(i+1, n_items):
                Q[i*n_knapsacks+k][j*n_knapsacks+k] += \
                    penalty * weights[i] * weights[j] / (cap * cap)
    return Q, n


# --- 5. CVRP (Capacitated Vehicle Routing) ---
def gen_cvrp(n_customers, n_vehicles, vehicle_cap=50, seed=42):
    """CVRP: route vehicles from depot to customers with capacity."""
    rng = random.Random(seed)
    n_total = n_customers + 1  # depot + customers
    coords = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(n_total)]
    demands = [0] + [rng.randint(5, 20) for _ in range(n_customers)]

    # Variables: x[i][v][t] = customer i on vehicle v at position t
    max_route = n_customers // n_vehicles + 2
    n = n_customers * n_vehicles  # simplified: assign customer to vehicle
    Q = [[0.0]*n for _ in range(n)]
    penalty = 200.0

    # Each customer assigned to exactly one vehicle
    for c in range(n_customers):
        for v in range(n_vehicles):
            Q[c*n_vehicles+v][c*n_vehicles+v] -= penalty
        for v1 in range(n_vehicles):
            for v2 in range(v1+1, n_vehicles):
                Q[c*n_vehicles+v1][c*n_vehicles+v2] += 2*penalty
                Q[c*n_vehicles+v2][c*n_vehicles+v1] += 2*penalty

    # Distance cost + capacity
    for v in range(n_vehicles):
        for c1 in range(n_customers):
            for c2 in range(c1+1, n_customers):
                d = math.sqrt((coords[c1+1][0]-coords[c2+1][0])**2 +
                             (coords[c1+1][1]-coords[c2+1][1])**2)
                Q[c1*n_vehicles+v][c2*n_vehicles+v] += d / 10.0
                Q[c2*n_vehicles+v][c1*n_vehicles+v] += d / 10.0
                # Capacity penalty
                if demands[c1+1] + demands[c2+1] > vehicle_cap * 0.8:
                    Q[c1*n_vehicles+v][c2*n_vehicles+v] += penalty * 0.5
                    Q[c2*n_vehicles+v][c1*n_vehicles+v] += penalty * 0.5
    return Q, n


# --- 6. GENERALIZED ASSIGNMENT ---
def gen_generalized_assignment(n_agents, n_tasks, seed=42):
    """Generalized Assignment: assign tasks to agents with different costs."""
    rng = random.Random(seed)
    costs = [[rng.randint(5, 50) for _ in range(n_tasks)] for _ in range(n_agents)]
    resources = [[rng.randint(1, 10) for _ in range(n_tasks)] for _ in range(n_agents)]
    capacities = [sum(resources[a]) // 3 for a in range(n_agents)]
    n = n_agents * n_tasks
    penalty = max(max(row) for row in costs) * 5.0
    Q = [[0.0]*n for _ in range(n)]

    # Cost + assignment constraint (each task to exactly one agent)
    for t in range(n_tasks):
        for a in range(n_agents):
            Q[a*n_tasks+t][a*n_tasks+t] = costs[a][t] - penalty
        for a1 in range(n_agents):
            for a2 in range(a1+1, n_agents):
                Q[a1*n_tasks+t][a2*n_tasks+t] += 2*penalty
                Q[a2*n_tasks+t][a1*n_tasks+t] += 2*penalty

    # Capacity constraint
    cap_penalty = penalty * 0.5
    for a in range(n_agents):
        cap = capacities[a]
        for t1 in range(n_tasks):
            for t2 in range(t1+1, n_tasks):
                Q[a*n_tasks+t1][a*n_tasks+t2] += \
                    cap_penalty * resources[a][t1] * resources[a][t2] / (cap * cap)
                Q[a*n_tasks+t2][a*n_tasks+t1] += \
                    cap_penalty * resources[a][t1] * resources[a][t2] / (cap * cap)
    return Q, n


# --- 7. FEEDBACK ARC SET ---
def gen_feedback_arc_set(n_v, density=0.4, seed=42):
    """Feedback Arc Set: remove minimum edges to eliminate all cycles."""
    rng = random.Random(seed)
    # Ordering-based: for each directed edge (u,v), x_u < x_v => edge OK
    # Encode as: for each pair (i,j), x_ij=1 means i before j
    n_pairs = n_v * (n_v - 1) // 2
    Q = [[0.0]*n_pairs for _ in range(n_pairs)]

    # Create directed graph
    arcs = []
    pair_idx = {}
    idx = 0
    for i in range(n_v):
        for j in range(i+1, n_v):
            pair_idx[(i, j)] = idx
            idx += 1
    for i in range(n_v):
        for j in range(n_v):
            if i != j and rng.random() < density:
                arcs.append((i, j, rng.uniform(1, 5)))

    # For each arc (u,v): if u before v (x=1 for pair u<v), arc is satisfied
    for u, v, w in arcs:
        key = (min(u, v), max(u, v))
        if key in pair_idx:
            p = pair_idx[key]
            if u < v:
                Q[p][p] -= w  # selecting u<v satisfies arc u->v
            else:
                Q[p][p] += w  # selecting u<v violates arc v->u
    return Q, n_pairs


# --- 8. MINIMUM LINEAR ARRANGEMENT ---
def gen_min_linear_arrangement(n_v, density=0.4, seed=42):
    """MinLA: arrange vertices to minimize total edge length in linear order."""
    rng = random.Random(seed)
    n = n_v * n_v  # x[v][p] = vertex v at position p
    Q = [[0.0]*n for _ in range(n)]
    penalty = float(n_v) * 5.0

    # Each vertex at exactly one position
    for v in range(n_v):
        for p in range(n_v):
            Q[v*n_v+p][v*n_v+p] -= penalty
        for p1 in range(n_v):
            for p2 in range(p1+1, n_v):
                Q[v*n_v+p1][v*n_v+p2] += 2*penalty
                Q[v*n_v+p2][v*n_v+p1] += 2*penalty

    # Each position has exactly one vertex
    for p in range(n_v):
        for v in range(n_v):
            Q[v*n_v+p][v*n_v+p] -= penalty
        for v1 in range(n_v):
            for v2 in range(v1+1, n_v):
                Q[v1*n_v+p][v2*n_v+p] += 2*penalty
                Q[v2*n_v+p][v1*n_v+p] += 2*penalty

    # Edge cost: |pos(u) - pos(v)| for each edge
    for u in range(n_v):
        for v in range(u+1, n_v):
            if rng.random() < density:
                for pu in range(n_v):
                    for pv in range(n_v):
                        cost = abs(pu - pv) * 0.1
                        Q[u*n_v+pu][v*n_v+pv] += cost
                        Q[v*n_v+pv][u*n_v+pu] += cost
    return Q, n


# --- 9. P-CENTER ---
def gen_p_center(n_nodes, p, seed=42):
    """p-Center: select p centers minimizing max distance to any node."""
    rng = random.Random(seed)
    coords = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(n_nodes)]
    Q = [[0.0]*n_nodes for _ in range(n_nodes)]
    penalty = 500.0

    # Select exactly p centers
    for i in range(n_nodes):
        Q[i][i] -= penalty * (2*p - 1)  # encourage exactly p selected
    for i in range(n_nodes):
        for j in range(i+1, n_nodes):
            Q[i][j] += penalty
            Q[j][i] += penalty

    # Minimize maximum distance (approximate via pairwise coverage)
    for i in range(n_nodes):
        for j in range(i+1, n_nodes):
            d = math.sqrt((coords[i][0]-coords[j][0])**2 +
                         (coords[i][1]-coords[j][1])**2)
            # Encourage nearby centers
            Q[i][j] -= 1.0 / (d + 1.0)
            Q[j][i] -= 1.0 / (d + 1.0)
    return Q, n_nodes


# --- 10. MULTI-COMMODITY FLOW ---
def gen_multi_commodity_flow(n_nodes, n_commodities, density=0.4, seed=42):
    """Multi-Commodity Flow: route k commodities on shared network."""
    rng = random.Random(seed)
    edges = [(i, j) for i in range(n_nodes) for j in range(i+1, n_nodes)
             if rng.random() < density]
    n_edges = len(edges)
    if n_edges == 0:
        n_edges = 1
        edges = [(0, 1)]
    n = n_edges * n_commodities
    Q = [[0.0]*n for _ in range(n)]

    # Edge costs per commodity
    for e_idx in range(n_edges):
        cost = rng.uniform(1.0, 10.0)
        for k in range(n_commodities):
            Q[e_idx*n_commodities+k][e_idx*n_commodities+k] = cost

    # Capacity sharing penalty: two commodities on same edge
    cap_penalty = 5.0
    for e_idx in range(n_edges):
        for k1 in range(n_commodities):
            for k2 in range(k1+1, n_commodities):
                Q[e_idx*n_commodities+k1][e_idx*n_commodities+k2] += cap_penalty
                Q[e_idx*n_commodities+k2][e_idx*n_commodities+k1] += cap_penalty
    return Q, n


# --- 11. SUDOKU (4x4 simplified) ---
def gen_sudoku(grid_size=2, seed=42):
    """Sudoku as QUBO: grid_size^2 x grid_size^2 board."""
    rng = random.Random(seed)
    N = grid_size * grid_size  # 4 for 2x2 blocks
    n = N * N * N  # cell(r,c) has value v
    Q = [[0.0]*n for _ in range(n)]
    penalty = 10.0

    def idx(r, c, v): return r*N*N + c*N + v

    # Each cell has exactly one value
    for r in range(N):
        for c in range(N):
            for v in range(N):
                Q[idx(r,c,v)][idx(r,c,v)] -= penalty
            for v1 in range(N):
                for v2 in range(v1+1, N):
                    Q[idx(r,c,v1)][idx(r,c,v2)] += 2*penalty
                    Q[idx(r,c,v2)][idx(r,c,v1)] += 2*penalty

    # Each row has each value once
    for r in range(N):
        for v in range(N):
            for c in range(N):
                Q[idx(r,c,v)][idx(r,c,v)] -= penalty
            for c1 in range(N):
                for c2 in range(c1+1, N):
                    Q[idx(r,c1,v)][idx(r,c2,v)] += 2*penalty
                    Q[idx(r,c2,v)][idx(r,c1,v)] += 2*penalty

    # Each column has each value once
    for c in range(N):
        for v in range(N):
            for r in range(N):
                Q[idx(r,c,v)][idx(r,c,v)] -= penalty
            for r1 in range(N):
                for r2 in range(r1+1, N):
                    Q[idx(r1,c,v)][idx(r2,c,v)] += 2*penalty
                    Q[idx(r2,c,v)][idx(r1,c,v)] += 2*penalty

    # Each block has each value once
    for br in range(grid_size):
        for bc in range(grid_size):
            for v in range(N):
                cells = [(br*grid_size+r, bc*grid_size+c)
                         for r in range(grid_size) for c in range(grid_size)]
                for i in range(len(cells)):
                    for j in range(i+1, len(cells)):
                        r1, c1 = cells[i]
                        r2, c2 = cells[j]
                        Q[idx(r1,c1,v)][idx(r2,c2,v)] += 2*penalty
                        Q[idx(r2,c2,v)][idx(r1,c1,v)] += 2*penalty

    # Pre-fill some cells (given clues)
    n_clues = N * N // 3
    filled = set()
    for _ in range(n_clues):
        r, c = rng.randint(0, N-1), rng.randint(0, N-1)
        if (r, c) not in filled:
            filled.add((r, c))
            v = rng.randint(0, N-1)
            Q[idx(r,c,v)][idx(r,c,v)] -= penalty * 10  # strongly prefer this value
    return Q, n


# --- 12. COMMUNITY DETECTION (NEW!) ---
def gen_community_detection(n_v, n_communities, intra_prob=0.6, inter_prob=0.05, seed=42):
    """Community Detection: maximize modularity via QUBO."""
    rng = random.Random(seed)
    n = n_v * n_communities  # x[v][c] = vertex v in community c
    Q = [[0.0]*n for _ in range(n)]
    penalty = float(n_v)

    # Generate planted community structure
    true_comm = [rng.randint(0, n_communities-1) for _ in range(n_v)]
    adj = [[0]*n_v for _ in range(n_v)]
    m = 0  # total edges
    for i in range(n_v):
        for j in range(i+1, n_v):
            p = intra_prob if true_comm[i] == true_comm[j] else inter_prob
            if rng.random() < p:
                adj[i][j] = adj[j][i] = 1
                m += 1

    # Modularity: Q_mod[i][j] = A[i][j] - k_i*k_j/(2m)
    degrees = [sum(adj[i]) for i in range(n_v)]
    two_m = max(2 * m, 1)
    for i in range(n_v):
        for j in range(i+1, n_v):
            mod_val = adj[i][j] - degrees[i] * degrees[j] / two_m
            # Reward same community
            for c in range(n_communities):
                Q[i*n_communities+c][j*n_communities+c] -= mod_val
                Q[j*n_communities+c][i*n_communities+c] -= mod_val

    # Each vertex in exactly one community
    for v in range(n_v):
        for c in range(n_communities):
            Q[v*n_communities+c][v*n_communities+c] -= penalty
        for c1 in range(n_communities):
            for c2 in range(c1+1, n_communities):
                Q[v*n_communities+c1][v*n_communities+c2] += 2*penalty
                Q[v*n_communities+c2][v*n_communities+c1] += 2*penalty
    return Q, n


# --- 13. FEATURE SELECTION (ML-inspired, NEW!) ---
def gen_feature_selection(n_features, k_select, seed=42):
    """Feature Selection: select k features maximizing relevance - redundancy."""
    rng = random.Random(seed)
    # Relevance scores (mutual info with target)
    relevance = [rng.uniform(0.1, 1.0) for _ in range(n_features)]
    # Redundancy between features
    redundancy = [[0.0]*n_features for _ in range(n_features)]
    for i in range(n_features):
        for j in range(i+1, n_features):
            redundancy[i][j] = rng.uniform(0.0, 0.5)
            redundancy[j][i] = redundancy[i][j]

    Q = [[0.0]*n_features for _ in range(n_features)]
    penalty = max(relevance) * n_features

    # Maximize relevance
    for i in range(n_features):
        Q[i][i] = -relevance[i]

    # Minimize redundancy
    for i in range(n_features):
        for j in range(i+1, n_features):
            Q[i][j] += redundancy[i][j]
            Q[j][i] += redundancy[i][j]

    # Cardinality constraint: exactly k features
    for i in range(n_features):
        Q[i][i] += penalty * (1 - 2*k_select)
    for i in range(n_features):
        for j in range(i+1, n_features):
            Q[i][j] += penalty
            Q[j][i] += penalty
    return Q, n_features


# --- 14. MAXIMUM DIVERSITY (NEW!) ---
def gen_maximum_diversity(n_items, k_select, seed=42):
    """Maximum Diversity: select k items maximizing pairwise distances."""
    rng = random.Random(seed)
    # Generate item features in d-dimensional space
    d = 5
    features = [[rng.uniform(0, 1) for _ in range(d)] for _ in range(n_items)]

    # Pairwise distances
    dist = [[0.0]*n_items for _ in range(n_items)]
    for i in range(n_items):
        for j in range(i+1, n_items):
            dist[i][j] = sum((features[i][f]-features[j][f])**2 for f in range(d))**0.5
            dist[j][i] = dist[i][j]

    Q = [[0.0]*n_items for _ in range(n_items)]
    penalty = max(max(row) for row in dist) * n_items

    # Maximize diversity (minimize negative diversity)
    for i in range(n_items):
        for j in range(i+1, n_items):
            Q[i][j] -= dist[i][j]
            Q[j][i] -= dist[i][j]

    # Cardinality: exactly k
    for i in range(n_items):
        Q[i][i] += penalty * (1 - 2*k_select)
    for i in range(n_items):
        for j in range(i+1, n_items):
            Q[i][j] += penalty
            Q[j][i] += penalty
    return Q, n_items


# --- 15. FREQUENCY ASSIGNMENT (Telecom, NEW!) ---
def gen_frequency_assignment(n_nodes, n_freqs, interference_prob=0.4, seed=42):
    """Frequency Assignment: assign frequencies minimizing interference."""
    rng = random.Random(seed)
    n = n_nodes * n_freqs  # x[node][freq]
    Q = [[0.0]*n for _ in range(n)]
    penalty = 100.0

    # Each node gets exactly one frequency
    for v in range(n_nodes):
        for f in range(n_freqs):
            Q[v*n_freqs+f][v*n_freqs+f] -= penalty
        for f1 in range(n_freqs):
            for f2 in range(f1+1, n_freqs):
                Q[v*n_freqs+f1][v*n_freqs+f2] += 2*penalty
                Q[v*n_freqs+f2][v*n_freqs+f1] += 2*penalty

    # Interference: nearby nodes on same/adjacent frequencies
    for u in range(n_nodes):
        for v in range(u+1, n_nodes):
            if rng.random() < interference_prob:
                strength = rng.uniform(1, 10)
                # Same frequency = heavy penalty
                for f in range(n_freqs):
                    Q[u*n_freqs+f][v*n_freqs+f] += strength
                    Q[v*n_freqs+f][u*n_freqs+f] += strength
                # Adjacent frequency = lighter penalty
                for f in range(n_freqs-1):
                    Q[u*n_freqs+f][v*n_freqs+f+1] += strength * 0.3
                    Q[v*n_freqs+f+1][u*n_freqs+f] += strength * 0.3
                    Q[u*n_freqs+f+1][v*n_freqs+f] += strength * 0.3
                    Q[v*n_freqs+f][u*n_freqs+f+1] += strength * 0.3
    return Q, n


# =============================================================================
# PROBLEM SUITE (50+ instances across 15 categories)
# =============================================================================

def build_exotic_suite() -> List[Tuple[str, str, Any, int]]:
    """Build exotic problem suite. Returns [(name, category, Q, n)]"""
    problems = []

    # 1. Hamiltonian Path (2)
    for nv in [6, 8]:
        Q, n = gen_hamiltonian_path(nv, 0.7, SEED)
        problems.append((f"Hamilton_v{nv}", "Hamiltonian Path", Q, n))

    # 2. Quadratic Knapsack (3)
    for ni in [15, 25, 40]:
        Q, n = gen_quadratic_knapsack(ni, SEED)
        problems.append((f"QKnapsack_n{ni}", "Quadratic Knapsack", Q, n))

    # 3. Bin Packing (2)
    for ni, nb in [(8, 4), (12, 5)]:
        Q, n = gen_bin_packing(ni, nb, 100, SEED)
        problems.append((f"BinPack_{ni}i_{nb}b", "Bin Packing", Q, n))

    # 4. Multiple Knapsack (2)
    for ni, nk in [(15, 3), (25, 4)]:
        Q, n = gen_multiple_knapsack(ni, nk, SEED)
        problems.append((f"MultiKnap_{ni}i_{nk}k", "Multiple Knapsack", Q, n))

    # 5. CVRP (2)
    for nc, nv in [(10, 3), (15, 4)]:
        Q, n = gen_cvrp(nc, nv, 50, SEED)
        problems.append((f"CVRP_{nc}c_{nv}v", "CVRP", Q, n))

    # 6. Generalized Assignment (2)
    for na, nt in [(3, 12), (5, 15)]:
        Q, n = gen_generalized_assignment(na, nt, SEED)
        problems.append((f"GenAssign_{na}a_{nt}t", "Generalized Assignment", Q, n))

    # 7. Feedback Arc Set (3)
    for nv, d in [(10, 0.5), (15, 0.4), (20, 0.3)]:
        Q, n = gen_feedback_arc_set(nv, d, SEED)
        problems.append((f"FeedbackArc_v{nv}", "Feedback Arc Set", Q, n))

    # 8. Minimum Linear Arrangement (2)
    for nv in [6, 8]:
        Q, n = gen_min_linear_arrangement(nv, 0.4, SEED)
        problems.append((f"MinLA_v{nv}", "Min Linear Arrangement", Q, n))

    # 9. p-Center (3)
    for nn, p in [(20, 3), (30, 5), (50, 7)]:
        Q, n = gen_p_center(nn, p, SEED)
        problems.append((f"PCenter_{nn}n_{p}p", "p-Center", Q, n))

    # 10. Multi-Commodity Flow (2)
    for nn, nk in [(8, 3), (12, 4)]:
        Q, n = gen_multi_commodity_flow(nn, nk, 0.5, SEED)
        problems.append((f"MCFlow_{nn}n_{nk}k", "Multi-Commodity Flow", Q, n))

    # 11. Sudoku (1 — 4x4 only; 9x9=729 vars too large)
    Q, n = gen_sudoku(2, SEED)
    problems.append(("Sudoku_4x4", "Sudoku", Q, n))

    # 12. Community Detection (3) — NEW!
    for nv, nc in [(20, 3), (30, 4), (40, 5)]:
        Q, n = gen_community_detection(nv, nc, 0.6, 0.05, SEED)
        problems.append((f"Community_{nv}v_{nc}c", "Community Detection", Q, n))

    # 13. Feature Selection (3) — NEW!
    for nf, k in [(20, 5), (40, 8), (60, 12)]:
        Q, n = gen_feature_selection(nf, k, SEED)
        problems.append((f"FeatSel_{nf}f_{k}k", "Feature Selection", Q, n))

    # 14. Maximum Diversity (3) — NEW!
    for ni, k in [(20, 5), (35, 8), (50, 10)]:
        Q, n = gen_maximum_diversity(ni, k, SEED)
        problems.append((f"MaxDiv_{ni}i_{k}k", "Maximum Diversity", Q, n))

    # 15. Frequency Assignment (3) — NEW!
    for nn, nf in [(8, 4), (12, 5), (16, 6)]:
        Q, n = gen_frequency_assignment(nn, nf, 0.4, SEED)
        problems.append((f"FreqAssign_{nn}n_{nf}f", "Frequency Assignment", Q, n))

    return problems


# =============================================================================
# COMPETITION ENGINE
# =============================================================================

def run_solver_safe(solver_fn, Q, n, edges, time_limit=TIME_LIMIT_S):
    """Run solver with hard timeout via ThreadPoolExecutor."""
    t0 = time.perf_counter()
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = executor.submit(solver_fn, Q, n, edges)
    try:
        result = future.result(timeout=time_limit)
    except concurrent.futures.TimeoutError:
        executor.shutdown(wait=False, cancel_futures=True)
        elapsed = time.perf_counter() - t0
        return {"status": "TIMEOUT", "energy": float('inf'),
                "solution": None, "time_s": elapsed}
    except Exception as e:
        executor.shutdown(wait=False, cancel_futures=True)
        return {"status": f"ERROR: {type(e).__name__}: {e}",
                "energy": float('inf'), "solution": None, "time_s": 0}
    executor.shutdown(wait=False)
    elapsed = time.perf_counter() - t0
    solution, energy = result
    # Verify energy
    e_check = compute_energy(Q, solution, n)
    return {"status": "OK", "energy": e_check, "solution": solution,
            "time_s": elapsed}


def main():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    print("=" * 120)
    print("  A.B.S.O.L.U.T.E. EXOTIC PROBLEM ARENA")
    print("  15 NEVER-TESTED Categories — Finding NEW Champions!")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 120)

    # Build problems
    print("\n  Building exotic problem suite...")
    problems = build_exotic_suite()
    print(f"  {len(problems)} exotic problems ready across 15 categories.")
    print(f"  {len(problems)} x {len(QUBO_SOLVERS)} solvers = {len(problems)*len(QUBO_SOLVERS)} total runs.\n")

    # Derive edges for POT
    def get_edges(Q, n):
        return [(i, j, Q[i][j]) for i in range(n) for j in range(i+1, n) if Q[i][j] != 0]

    # Track results
    wins = {name: 0 for name, _ in QUBO_SOLVERS}
    total_energy = {name: 0.0 for name, _ in QUBO_SOLVERS}
    errors = {name: 0 for name, _ in QUBO_SOLVERS}
    cat_wins: Dict[str, Dict[str, int]] = {}
    results_all = []

    for idx, (prob_name, category, Q, n) in enumerate(problems, 1):
        edges = get_edges(Q, n)
        print(f"  [{idx:2d}/{len(problems)}] {prob_name:30s} (n={n:4d}, cat={category})")

        best_energy = float("inf")
        best_solver = ""
        prob_results = []

        for solver_name, solver_fn in QUBO_SOLVERS:
            r = run_solver_safe(solver_fn, Q, n, edges)
            e = float(r["energy"])
            status = str(r["status"])
            t = float(r["time_s"])

            if status == "OK" and e < best_energy:
                best_energy = e
                best_solver = solver_name

            if status == "OK":
                total_energy[solver_name] += e
            else:
                errors[solver_name] += 1

            prob_results.append({
                "solver": solver_name, "energy": e if e != float("inf") else None,
                "time_s": round(t, 4), "status": status,
            })

        # Award win
        if best_solver:
            wins[best_solver] += 1
            if category not in cat_wins:
                cat_wins[category] = {name: 0 for name, _ in QUBO_SOLVERS}
            cat_wins[category][best_solver] += 1

        if best_solver:
            print(f"         -> Winner: {best_solver:25s} E={best_energy:.4f}")
        else:
            print(f"         -> No valid result!")

        results_all.append({
            "problem": prob_name, "category": category, "n": n,
            "champion": best_solver,
            "best_energy": best_energy if best_energy != float("inf") else None,
            "results": prob_results,
        })

    # ==========================================================================
    # LEADERBOARD
    # ==========================================================================
    print("\n" + "=" * 120)
    print("  EXOTIC ARENA — FINAL LEADERBOARD")
    print("=" * 120)
    print(f"\n  {'Rank':<5} {'Solver':<28} {'Wins':<8} {'Win%':<8} {'Errors':<8}")
    print("  " + "-" * 70)

    ranked = sorted(wins.items(), key=lambda x: -x[1])
    for rank, (solver_name, w) in enumerate(ranked, 1):
        pct = 100.0 * w / len(problems) if problems else 0
        bar = "#" * w
        print(f"  {rank:<5} {solver_name:<28} {w:<8} {pct:<7.1f}% {errors[solver_name]:<8} {bar}")

    # Category Champions
    print(f"\n{'='*120}")
    print("  EXOTIC CATEGORY CHAMPIONS (NEW Winners?)")
    print(f"{'='*120}")
    print(f"  {'Category':<28} {'Champion':<28} {'Wins':<8} {'Total'}")
    print("  " + "-" * 90)

    for cat in sorted(cat_wins.keys()):
        solver_wins = cat_wins[cat]
        champ_name, champ_wins = max(solver_wins.items(), key=lambda x: x[1])
        n_in_cat = sum(1 for _, c, _, _ in problems if c == cat)
        marker = " *** NEW!" if champ_name not in ("OmegaSolver", "OmegaSolverEnhanced") else ""
        print(f"  {cat:<28} {champ_name:<28} {champ_wins:<8} /{n_in_cat}{marker}")

    # NEW WINNERS highlight
    print(f"\n{'='*120}")
    print("  NEW CHAMPIONS DISCOVERED:")
    print(f"{'='*120}")
    new_found = False
    for cat, solver_wins in sorted(cat_wins.items()):
        champ_name, _ = max(solver_wins.items(), key=lambda x: x[1])
        if champ_name not in ("OmegaSolver", "OmegaSolverEnhanced"):
            print(f"  {cat:<28} -> {champ_name}")
            new_found = True
    if not new_found:
        print("  (none — OmegaSolver/Enhanced dominate all exotic categories too)")

    # Save JSON
    output = {
        "timestamp": timestamp,
        "benchmark": "exotic_problem_arena",
        "n_problems": len(problems),
        "n_solvers": len(QUBO_SOLVERS),
        "n_categories": len(cat_wins),
        "categories_tested": sorted(cat_wins.keys()),
        "leaderboard": ranked,
        "category_champions": {
            cat: max(sw.items(), key=lambda x: x[1])[0]
            for cat, sw in cat_wins.items()
        },
        "problems": results_all,
    }
    fname = RESULTS_DIR / f"exotic_arena_{timestamp}.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str, ensure_ascii=False)
    print(f"\n  Results saved: {fname}")
    print("=" * 120)
    print("  EXOTIC ARENA COMPLETE!")
    print("=" * 120)


if __name__ == "__main__":
    main()
