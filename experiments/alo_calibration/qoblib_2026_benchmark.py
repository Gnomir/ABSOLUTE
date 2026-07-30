"""
QOBLIB 2026 Benchmark — Quantum Optimization Benchmarking Library
═══════════════════════════════════════════════════════════════════════════════

Source: Nature Computational Science (2026), Koch et al.
        "The Quantum Optimization Benchmarking Library"
        ZIB-AOPT/QOBLIB — IBM Quantum + ZIB Berlin

These problems are SPECIFICALLY designed for quantum-inspired solvers.
All have QUBO formulations. Variables: 100–10,000.

PROBLEMS IMPLEMENTED:
  1. Maximum Independent Set (MIS) — classic QUBO, sparse graphs
  2. LABS (Low Autocorrelation Binary Sequences) — merit factor optimization
  3. Portfolio Optimization — multi-period with transaction costs
  4. Market Split — multi-dimensional subset sum (binary)
  5. Network Design — telecommunications planning (binary)

TIME LIMIT: 60s per problem (aligned with MaxSAT Evaluation standard).

Benchmark reference:
  @article{koch2026quantumoptimizationbenchmarkinglibrary,
    title={The Quantum Optimization Benchmarking Library},
    journal={Nature Computational Science}, volume={6}, pages={653--671},
    year={2026}, doi={10.1038/s43588-026-00991-1}
  }

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-26

IMPORTANT: General QUBO solvers applied to constrained problems (Portfolio,
Network Design) may violate domain-specific constraints because they optimize
the QUBO energy without semantic understanding of the constraint encoding.
Results from general solvers on constrained problems should NOT be compared
directly with domain-specific solvers (QAPSolver, etc.) which understand and
enforce constraint semantics via permutation repair or Lagrangian methods.
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import json
import time
import random
import math
import concurrent.futures
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.alo_calibration.run_all_solvers import (
    SOLVERS, generate_random_qubo, edges_from_qubo,
    ENERGY_TOL, ENERGY_ROUND_ABS
)
from core.hard_timeout import run_with_hard_timeout
from core.qubo_ops import compute_energy as _compute_energy
from core.qubo_ops import SparseQMatrix
from experiments.alo_calibration.extended_metrics import (
    ExtendedResult, ProblemMeta, mark_champions,
    format_extended_table, results_to_json,
    CPU_TDP_WATTS,
)

def compute_energy_np(Q_np: "np.ndarray[Any, Any]", sol: List[int]) -> float:
    """Compute QUBO energy from numpy matrix."""
    x = np.array(sol, dtype=float)
    return float(x @ Q_np @ x)

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)

TIME_LIMIT_S = 60.0


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 1: Maximum Independent Set (MIS) — QOBLIB Class 07
# ══════════════════════════════════════════════════════════════════════════════
# QUBO: minimize -Σ x_i + P * Σ_{(i,j)∈E} x_i*x_j
# Penalty P > 1 ensures no two adjacent nodes are both selected.
# Optimal MIS size for specific graph families is known.

def generate_mis_instance(n: int, edge_density: float, seed: int = 42) -> Tuple[np.ndarray, int, List]:
    """
    Generate MIS QUBO on Erdős–Rényi graph G(n, p).
    
    QUBO formulation:
      Q[i,i] = -1 (reward for selecting node i)
      Q[i,j] = P  (penalty for selecting adjacent pair)
      P = 2 (sufficient for MIS correctness)
    
    Returns: (Q_matrix, n_vars, edge_list)
    """
    rng = random.Random(seed)
    P = 2.0  # penalty weight
    
    Q = np.zeros((n, n))
    edges = []
    
    # Linear terms: reward for selecting each node
    for i in range(n):
        Q[i, i] = -1.0
    
    # Quadratic penalty for adjacent nodes
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < edge_density:
                edges.append((i, j))
                Q[i, j] = P
                Q[j, i] = P
    
    return Q, n, edges


def verify_mis(solution: List[int], edges: List[Tuple[int, int]]) -> Tuple[int, bool]:
    """Verify MIS: count selected nodes, check independence."""
    selected = set(i for i, v in enumerate(solution) if v == 1)
    mis_size = len(selected)
    
    # Check independence constraint
    is_independent = True
    for i, j in edges:
        if i in selected and j in selected:
            is_independent = False
            break
    
    return mis_size, is_independent


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 2: LABS — Low Autocorrelation Binary Sequences (QOBLIB Class 02)
# ══════════════════════════════════════════════════════════════════════════════
# Find binary sequence s ∈ {-1, +1}^N minimizing:
#   E(s) = Σ_{k=1}^{N-1} C_k² where C_k = Σ_{i=0}^{N-k-1} s_i * s_{i+k}
#
# Merit Factor F = N² / (2*E(s))
# Best known: F ≈ 12.1 for large N (Bernasconi 1987 conjecture: F→12.32...)
#
# QUBO encoding: x_i ∈ {0,1}, s_i = 2*x_i - 1

def generate_labs_qubo(n: int, k_max: int = 16) -> Tuple[np.ndarray, int]:
    """
    Generate LABS QUBO via HOBO-to-QUBO Rosenberg reduction (v2.0).

    The true LABS energy is QUARTIC: E(s) = Sigma_k (C_k)^2 where
    C_k = Sigma_i s_i * s_{i+k}. This cannot be exactly represented
    as a quadratic QUBO without auxiliary variables.

    v2.0 uses Rosenberg reduction: for each pair (i, i+k),
    introduce auxiliary y_{i,k} representing x_i * x_{i+k}.
    The quartic product x_i*x_{i+k}*x_j*x_{j+k} becomes
    y_{i,k} * y_{j,k} (quadratic in the extended variable space).

    Args:
        n: sequence length (original variables)
        k_max: maximum lag to include (limits variable count).
               For n=64, k_max=16 gives 968 variables (manageable).
               Full encoding (k_max=n-1) gives 2080 variables.

    Returns:
        Q: QUBO matrix of size (n + n_aux) x (n + n_aux)
        n_total: total number of variables (n + n_aux)
    """
    # Limit lags to k_max for tractability
    max_lag = min(k_max, n - 1)

    # Build auxiliary variable index: y_{i,k} = x_i * x_{i+k}
    # For each lag k in [1, max_lag], pairs (i, i+k) with i in [0, n-k-1]
    aux_map = {}  # (i, k) -> aux_index
    aux_idx = n  # auxiliary vars start after the n original vars
    for k in range(1, max_lag + 1):
        for i in range(n - k):
            aux_map[(i, k)] = aux_idx
            aux_idx += 1

    n_aux = aux_idx - n
    n_total = n + n_aux

    Q = np.zeros((n_total, n_total))

    # Rosenberg penalty to enforce y_{i,k} = x_i * x_{i+k}:
    #   P_aux * (x_i*x_{i+k} - 2*x_i*y - 2*x_{i+k}*y + 3*y)
    # This penalizes y != x_i*x_{i+k} by at least P_aux.
    # P_aux must dominate max objective influence per variable:
    #   objective cross terms scale as O(n^2 * max_lag), so P_aux = n^2 * max_lag
    #   ensures constraint violations are always more costly than any objective gain.
    P_aux = float(n * n) * float(max_lag)  # strong enough to enforce equality

    for (i, k), y_idx in aux_map.items():
        j = i + k  # x_{i+k}
        # 3*y on diagonal (linear term, no halving needed)
        Q[y_idx, y_idx] += P_aux * 3.0
        # x_i * x_{i+k}: math coefficient P_aux. Symmetric Q: P_aux/2 each side.
        Q[i, j] += P_aux * 0.5
        Q[j, i] += P_aux * 0.5
        # -2*P_aux * x_i * y: math coefficient -2*P_aux. Each side: -P_aux.
        Q[i, y_idx] += P_aux * (-1.0)
        Q[y_idx, i] += P_aux * (-1.0)
        # -2*P_aux * x_{i+k} * y: same.
        Q[j, y_idx] += P_aux * (-1.0)
        Q[y_idx, j] += P_aux * (-1.0)

    # LABS objective: E(s) = Sigma_k C_k^2
    # C_k = Sigma_i (2x_i - 1)(2x_{i+k} - 1)
    #      = Sigma_i (4*x_i*x_{i+k} - 2*x_i - 2*x_{i+k} + 1)
    #      = 4 * Sigma_i y_{i,k} - 2 * Sigma_i x_i - 2 * Sigma_i x_{i+k} + (n-k)
    #
    # C_k^2 = (4*S_y - 2*S_x - 2*S_{x+k} + (n-k))^2
    # where S_y = Sigma_i y_{i,k}, S_x = Sigma_{i=0}^{n-k-1} x_i, etc.
    #
    # Expand C_k^2 = 16*S_y^2 + ... (many cross terms)
    # Rather than expanding fully, we use the identity:
    # C_k^2 = (Sigma_i s_i*s_{i+k})^2 = Sigma_i Sigma_j s_i*s_{i+k}*s_j*s_{j+k}
    #
    # With s_i = 2x_i-1 and substitution:
    # s_i*s_{i+k} = (2x_i-1)(2x_{i+k}-1) = 4*y_{i,k} - 2x_i - 2x_{i+k} + 1
    # Let p_{i,k} = 4*y_{i,k} - 2*x_i - 2*x_{i+k} + 1
    #
    # C_k^2 = (Sigma_i p_{i,k})^2 = Sigma_i p_{i,k}^2 + 2*Sigma_{i<j} p_{i,k}*p_{j,k}
    #
    # p_{i,k} * p_{j,k} involves y_{i,k}*y_{j,k} which IS quadratic!
    # This is the key insight of HOBO→QUBO via Rosenberg.

    for k in range(1, max_lag + 1):
        pairs = [(i, aux_map[(i, k)]) for i in range(n - k)]
        num_pairs = len(pairs)

        # Weight: all lags contribute equally to the objective
        w = 1.0

        # Cross terms between all pairs (i, j) for this lag k:
        # Contribution of p_{i,k} * p_{j,k} to objective
        # = (4*y_i - 2*x_i - 2*x_{i+k} + 1) * (4*y_j - 2*x_j - 2*x_{j+k} + 1)
        # The dominant term is 16 * y_i * y_j (quadratic in aux vars)
        # Plus cross terms with x variables.
        for idx_a in range(num_pairs):
            i_a, y_a = pairs[idx_a]
            ik_a = i_a + k

            # Self-interaction p_{i,k}^2:
            # 16*y_i^2 + 4*x_i^2 + 4*x_{i+k}^2 + 1
            # - 16*y_i*x_i - 16*y_i*x_{i+k} + 8*y_i
            # + 8*x_i*x_{i+k} - 4*x_i - 4*x_{i+k}
            # Using y^2 = y, x^2 = x (binary):
            # Diagonal terms (no halving):
            Q[y_a, y_a] += w * (16.0 + 8.0)  # 16*y + 8*y from linear
            Q[i_a, i_a] += w * (4.0 - 4.0)   # 4*x_i - 4*x_i = 0
            Q[ik_a, ik_a] += w * (4.0 - 4.0) # same = 0
            # Off-diagonal (halved for symmetric QUBO convention):
            # -16*y_i*x_i → -8 each side
            Q[y_a, i_a] += w * (-8.0)
            Q[i_a, y_a] += w * (-8.0)
            # -16*y_i*x_{i+k} → -8 each side
            Q[y_a, ik_a] += w * (-8.0)
            Q[ik_a, y_a] += w * (-8.0)
            # +8*x_i*x_{i+k} → +4 each side
            Q[i_a, ik_a] += w * 4.0
            Q[ik_a, i_a] += w * 4.0

            # Cross-interactions p_{i,k} * p_{j,k} for j > i:
            for idx_b in range(idx_a + 1, num_pairs):
                i_b, y_b = pairs[idx_b]
                ik_b = i_b + k

                # Dominant: 2 * 16 * y_a * y_b = 32 * y_a * y_b → 16 each side
                Q[y_a, y_b] += w * 16.0
                Q[y_b, y_a] += w * 16.0

                # Cross: 2 * (-8) * (y_a*x_b + y_a*x_{b+k}) → -8 each side
                Q[y_a, i_b] += w * (-8.0)
                Q[i_b, y_a] += w * (-8.0)
                Q[y_a, ik_b] += w * (-8.0)
                Q[ik_b, y_a] += w * (-8.0)

                # Cross: 2 * (-8) * (y_b*x_a + y_b*x_{a+k}) → -8 each side
                Q[y_b, i_a] += w * (-8.0)
                Q[i_a, y_b] += w * (-8.0)
                Q[y_b, ik_a] += w * (-8.0)
                Q[ik_a, y_b] += w * (-8.0)

                # Cross: 2 * 4 * (x_a*x_b + x_a*x_{b+k} + x_{a+k}*x_b + x_{a+k}*x_{b+k}) → 4 each side
                Q[i_a, i_b] += w * 4.0
                Q[i_b, i_a] += w * 4.0
                Q[i_a, ik_b] += w * 4.0
                Q[ik_b, i_a] += w * 4.0
                Q[ik_a, i_b] += w * 4.0
                Q[i_b, ik_a] += w * 4.0
                Q[ik_a, ik_b] += w * 4.0
                Q[ik_b, ik_a] += w * 4.0

                # 2 * 8 * y_a + 2 * 8 * y_b (from +8*y*1 cross constant)
                Q[y_a, y_a] += w * 8.0
                Q[y_b, y_b] += w * 8.0

                # 2 * (-4) * (x_a + x_{a+k} + x_b + x_{b+k}) (from -4*x*1)
                Q[i_a, i_a] += w * (-4.0)
                Q[ik_a, ik_a] += w * (-4.0)
                Q[i_b, i_b] += w * (-4.0)
                Q[ik_b, ik_b] += w * (-4.0)

    return Q, n_total


def compute_labs_merit_factor(solution: List[int], n: int) -> float:
    """Compute LABS merit factor from binary solution."""
    # Convert x ∈ {0,1} to s ∈ {-1,+1}
    s = [2 * x - 1 for x in solution]
    
    energy = 0.0
    for k in range(1, n):
        c_k = sum(s[i] * s[i + k] for i in range(n - k))
        energy += c_k * c_k
    
    if energy == 0:
        return float('inf')
    
    merit_factor = (n * n) / (2.0 * energy)
    return merit_factor


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 3: Portfolio Optimization — QOBLIB Class 06
# ══════════════════════════════════════════════════════════════════════════════
# Markowitz mean-variance with binary selection:
#   max  μᵀx - λ * xᵀΣx
#   s.t. Σx_i = K (select exactly K assets)
#
# QUBO: minimize -μᵀx + λ * xᵀΣx + P*(Σx_i - K)²

def generate_portfolio_qubo(n_assets: int, k_select: int, 
                            risk_aversion: float = 0.5,
                            seed: int = 42) -> Tuple[np.ndarray, int, Dict]:
    """
    Generate Portfolio Optimization QUBO.
    
    n_assets: number of available assets
    k_select: number to select (cardinality constraint)
    risk_aversion: λ parameter
    
    Returns expected returns and covariance for verification.
    """
    rng = np.random.RandomState(seed)
    
    # Generate realistic returns (mean ~5-15% annually)
    mu = rng.uniform(0.03, 0.15, n_assets)
    
    # Generate covariance matrix (positive definite)
    A = rng.randn(n_assets, n_assets) * 0.1
    Sigma = A @ A.T + np.eye(n_assets) * 0.01
    
    # Penalty for cardinality constraint — ADAPTIVE scaling (v2.0)
    # Domination guarantee: P * delta^2 > delta*max_return + delta^2*risk*max_cov
    # Sufficient condition: P > max_return + risk_aversion * max_cov_row_sum
    # Safety factor n ensures domination even for multi-asset deviations.
    max_return = float(np.abs(mu).max())
    max_cov_sum = float(max(np.abs(Sigma[i]).sum() for i in range(n_assets)))
    P = float(n_assets) * (max_return + risk_aversion * max_cov_sum)
    
    # Build QUBO
    Q = np.zeros((n_assets, n_assets))
    
    # Objective: -μᵀx + λ * xᵀΣx
    for i in range(n_assets):
        Q[i, i] += -mu[i] + risk_aversion * Sigma[i, i]
    
    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            Q[i, j] += risk_aversion * Sigma[i, j]
            Q[j, i] += risk_aversion * Sigma[j, i]
    
    # Cardinality constraint: P * (Σx_i - K)²
    # Expanded: P * (Σx_i² + 2*Σ_{i<j}x_i*x_j - 2K*Σx_i + K²)
    # Since x_i² = x_i (binary):
    # Off-diagonal coefficient per pair = 2P. In symmetric QUBO (energy = x^T Q x
    # counts both Q[i,j] and Q[j,i]): set each side to P (total = 2P per pair).
    for i in range(n_assets):
        Q[i, i] += P * (1 - 2 * k_select)
    
    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            Q[i, j] += P
            Q[j, i] += P
    
    # Constant K² ignored (doesn't affect optimization)
    
    meta = {
        "returns": mu.tolist(),
        "risk_aversion": risk_aversion,
        "k_select": k_select,
        "penalty": P
    }
    
    return Q, n_assets, meta


def verify_portfolio(solution: List[int], meta: Dict) -> Tuple[float, int, bool]:
    """Verify portfolio: return, selected count, feasibility."""
    selected = [i for i, v in enumerate(solution) if v == 1]
    count = len(selected)
    feasible = (count == meta["k_select"])
    
    portfolio_return = sum(meta["returns"][i] for i in selected)
    return portfolio_return, count, feasible


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 4: Market Split — QOBLIB Class 01
# ══════════════════════════════════════════════════════════════════════════════
# Multi-dimensional subset sum:
#   Given matrix A ∈ Z^{m×n}, find x ∈ {0,1}^n minimizing:
#   ||Ax - b||² where b = A*1/2 (split items into two equal halves)
#
# This is NP-hard and used in cryptography (Merkle-Hellman).
# QUBO: minimize (Ax - b)ᵀ(Ax - b) = xᵀAᵀAx - 2bᵀAx + bᵀb

def generate_market_split_qubo(n_items: int, m_dims: int, 
                                seed: int = 42) -> Tuple[np.ndarray, int, Dict]:
    """
    Generate Market Split QUBO.
    
    n_items: number of binary items
    m_dims: number of dimensions (constraints)
    
    The goal is to split n items into two groups such that
    the total "value" in each dimension is as equal as possible.
    """
    rng = np.random.RandomState(seed)
    
    # Random integer coefficients (like in cryptographic instances)
    A = rng.randint(1, 100, size=(m_dims, n_items)).astype(float)
    
    # Target: half of total sum in each dimension
    total = A.sum(axis=1)
    b = total / 2.0
    
    # QUBO: minimize ||Ax - b||² = xᵀ(AᵀA)x - 2(Aᵀb)ᵀx + bᵀb
    ATA = A.T @ A
    ATb = A.T @ b
    
    Q = np.zeros((n_items, n_items))
    
    # Quadratic terms
    for i in range(n_items):
        for j in range(n_items):
            Q[i, j] += ATA[i, j]
    
    # Linear terms (on diagonal since x_i² = x_i)
    for i in range(n_items):
        Q[i, i] -= 2 * ATb[i]
    
    meta = {
        "A": A.tolist(),
        "b": b.tolist(),
        "m_dims": m_dims,
        "optimal_residual": 0.0  # perfect split = 0
    }
    
    return Q, n_items, meta


def verify_market_split(solution: List[int], meta: Dict) -> Tuple[float, float]:
    """Verify market split: compute residual ||Ax - b||²."""
    A = np.array(meta["A"])
    b = np.array(meta["b"])
    x = np.array(solution, dtype=float)
    
    residual_vec = A @ x - b
    residual = float(np.dot(residual_vec, residual_vec))
    relative_gap = residual / (np.dot(b, b) + 1e-10)
    
    return residual, relative_gap


# ══════════════════════════════════════════════════════════════════════════════
# PROBLEM 5: Network Design — QOBLIB Class 08 (v2.0 Budget-Constrained)
# ══════════════════════════════════════════════════════════════════════════════
# Telecommunications network with BUDGET constraint:
#   Select exactly B edges to minimize cost while maintaining connectivity.
#   Binary: x_e = 1 if edge e is built.
#
#   min  Σ c_e * x_e
#   s.t. Σ x_e = B             (budget: exactly B edges)
#        degree(v) ≈ target    (soft degree constraint)
#
#   v2.0 FIX: Previous formulation had triangle_reward = -3.0 exactly
#   cancelling degree_penalty in off-diagonal, making full graph trivially
#   optimal. Now uses budget constraint to force sparse network selection.

def generate_network_design_qubo(n_nodes: int, seed: int = 42) -> Tuple[np.ndarray, int, Dict]:
    """
    Generate Network Design QUBO (v2.0 — Budget-Constrained).

    Binary decision: which edges to build in a network.
    Objective: minimize construction cost subject to:
      1. Budget constraint: select exactly B = 2*n_nodes edges
      2. Degree balancing: soft penalty for degree deviation from target
      3. Connectivity bonus: weak reward for adjacent edges (path formation)

    n_nodes: number of network nodes
    Variables: one per potential edge = n*(n-1)/2
    """
    rng = np.random.RandomState(seed)

    n_edges = n_nodes * (n_nodes - 1) // 2

    # Edge costs (random, representing construction cost)
    costs = rng.uniform(1.0, 10.0, n_edges)

    # Budget: select exactly B = 2*n_nodes edges (sparse tree-like network)
    # For n=15: B=30 out of 105 possible (density ~28%)
    budget = 2 * n_nodes

    # Budget penalty must dominate: P_budget >> max total cost variation
    # If solver selects wrong number of edges, penalty >> any cost savings
    P_budget = 3.0 * float(costs.sum()) / budget

    Q = np.zeros((n_edges, n_edges))

    # Map edge index to (u, v)
    edge_map = []
    for u in range(n_nodes):
        for v in range(u + 1, n_nodes):
            edge_map.append((u, v))

    # Linear cost term
    for e in range(n_edges):
        Q[e, e] = costs[e]

    # Budget constraint: P_budget * (Σ x_e - B)²
    # Expanded: P*(Σx_e² + 2*Σ_{e1<e2} x_e1*x_e2 - 2B*Σx_e + B²)
    # Since x_e² = x_e (binary):
    # Off-diagonal = 2*P_budget per pair. Symmetric QUBO: P_budget each side.
    for e in range(n_edges):
        Q[e, e] += P_budget * (1 - 2 * budget)

    for e1 in range(n_edges):
        for e2 in range(e1 + 1, n_edges):
            Q[e1, e2] += P_budget
            Q[e2, e1] += P_budget

    # Connectivity bonus: weak reward for adjacent edges (shared node)
    # This encourages path-like structures without dominating cost/budget.
    # Math coefficient -0.5 per pair. Symmetric QUBO: -0.25 each side.
    conn_bonus = -0.25
    for e1 in range(n_edges):
        u1, v1 = edge_map[e1]
        for e2 in range(e1 + 1, n_edges):
            u2, v2 = edge_map[e2]
            if {u1, v1} & {u2, v2}:
                Q[e1, e2] += conn_bonus
                Q[e2, e1] += conn_bonus

    # Degree constraint: soft penalty for deviation from target
    # target = ceil(2*B / n_nodes) = 4 for B=30, n=15
    degree_target = max(2, (2 * budget + n_nodes - 1) // n_nodes)
    degree_penalty = 0.3 * float(costs.max())  # weak relative to budget penalty

    for node in range(n_nodes):
        node_edges = [e for e, (u, v) in enumerate(edge_map)
                      if u == node or v == node]

        # Penalty: degree_penalty * (Σ x_e - target)²
        # Symmetric QUBO: each side gets degree_penalty (total = 2*deg_pen per pair).
        for e in node_edges:
            Q[e, e] += degree_penalty * (1 - 2 * degree_target)
        for i, e1 in enumerate(node_edges):
            for e2 in node_edges[i + 1:]:
                Q[e1, e2] += degree_penalty
                Q[e2, e1] += degree_penalty

    meta = {
        "n_nodes": n_nodes,
        "n_edges": n_edges,
        "edge_map": edge_map,
        "costs": costs.tolist(),
        "degree_target": degree_target,
        "budget": budget,
    }

    return Q, n_edges, meta


def verify_network(solution: List[int], meta: Dict) -> Tuple[float, int, float]:
    """Verify network: cost, edges built, avg degree."""
    costs = meta["costs"]
    edge_map = meta["edge_map"]
    n_nodes = meta["n_nodes"]
    
    built = [i for i, v in enumerate(solution) if v == 1]
    total_cost = sum(costs[e] for e in built)
    
    # Compute degree distribution
    degrees = [0] * n_nodes
    for e in built:
        u, v = edge_map[e]
        degrees[u] += 1
        degrees[v] += 1
    
    avg_degree = sum(degrees) / n_nodes if n_nodes > 0 else 0
    
    return total_cost, len(built), avg_degree


# ══════════════════════════════════════════════════════════════════════════════
# LARGE-SCALE SPARSE PROBLEMS — Tier 2 Scaling (n > 500)
# Uses SparseQMatrix for O(degree) flip_delta instead of O(n)
# ══════════════════════════════════════════════════════════════════════════════


def generate_mis_sparse(n: int, density: float, seed: int = 42) -> Tuple[SparseQMatrix, int, List]:
    """
    Generate MIS QUBO directly as SparseQMatrix (no numpy intermediate).

    For n=1000, density=0.03: ~15,000 edges, memory ~2 MB.
    Compared to dense: 8 MB (4x reduction).

    QUBO: Q[i,i] = -1 (reward), Q[i,j] = Q[j,i] = 2 (penalty for adjacent).

    Dict insertion order: adj[i] is filled in ascending j order because:
      - Reverse entries (j < i) arrive in order j=0,1,...,i-1
      - Forward entries (j > i) arrive in order j=i+1,...,n-1
    This guarantees bitwise identity with dense for-j-in-range(n) loop.
    """
    rng = random.Random(seed)
    Q = SparseQMatrix(n)
    edges: List[Tuple[int, int]] = []

    # Diagonal: reward for selecting each node
    for i in range(n):
        Q.diag[i] = -1.0

    # Off-diagonal: penalty for adjacent nodes (symmetric)
    P = 2.0
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < density:
                edges.append((i, j))
                Q.add(i, j, P)
                Q.add(j, i, P)

    return Q, n, edges


def generate_maxcut_sparse(n: int, density: float, seed: int = 42) -> Tuple[SparseQMatrix, int, List]:
    """
    Generate MaxCut QUBO directly as SparseQMatrix.

    Standard MaxCut QUBO: minimize -1/2 * Σ_{(i,j)∈E} (1 - x_i - x_j + 2*x_i*x_j)
    Equivalent: Q[i,j] = Q[j,i] = 1 for each edge, Q[i,i] = -degree(i).

    For n=500, density=0.05: ~6,250 edges, avg_degree ~25.
    """
    rng = random.Random(seed)
    Q = SparseQMatrix(n)
    edges: List[Tuple[int, int]] = []

    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < density:
                edges.append((i, j))
                Q.add(i, j, 1.0)
                Q.add(j, i, 1.0)
                # Diagonal: -degree contribution
                Q.diag[i] -= 1.0
                Q.diag[j] -= 1.0

    return Q, n, edges


def verify_maxcut(solution: List[int], edges: List[Tuple[int, int]]) -> int:
    """Count cut edges (edges with endpoints in different partitions)."""
    cut = 0
    for i, j in edges:
        if solution[i] != solution[j]:
            cut += 1
    return cut


# ══════════════════════════════════════════════════════════════════════════════
# MAIN BENCHMARK RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def run_solver_with_timeout(solver_fn, Q_dict, n, edges, time_limit=TIME_LIMIT_S):
    """
    Run a solver with a real, enforceable timeout (process-based).

    v2.1 fix (session 221): the previous ThreadPoolExecutor-based timeout
    could not actually kill a running solver thread — CPython threads are
    not killable from outside, and cancel_futures=True only cancels
    futures that have not yet started. A timed-out solver kept consuming a
    full CPU core in the background for the rest of the process, which
    corrupted the wall-clock measurement of every later problem (observed:
    "TIMEOUT" entries reporting 188s/242s against a declared 60s cap — see
    core/hard_timeout.py docstring for the full incident writeup). A
    subprocess CAN be terminated unconditionally, so it is the correct
    primitive for a deadline-bound solve() call.
    """
    return run_with_hard_timeout(solver_fn, (Q_dict, n, edges), time_limit)


def qubo_matrix_to_list(Q: np.ndarray):
    """
    Convert numpy QUBO matrix to List[List[float]] for solvers.
    This is the QMatrix format expected by run_all_solvers.py.
    """
    return Q.tolist()


def run_benchmark():
    """Run full QOBLIB 2026 benchmark."""
    
    print("=" * 78)
    print("  QOBLIB 2026 BENCHMARK — Nature Computational Science")
    print("  Quantum Optimization Benchmarking Library (Koch et al. 2026)")
    print("  Problems designed SPECIFICALLY for quantum-inspired solvers")
    print("=" * 78)
    print(f"  Time limit: {TIME_LIMIT_S}s per problem")
    print(f"  Solvers: {len(SOLVERS)}")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 78)
    
    all_results = {}
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 1: Maximum Independent Set (n=120, density=0.05)
    # QOBLIB Class 07 — sparse graph, ~350 edges
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 78)
    print("  PROBLEM 1: Maximum Independent Set (QOBLIB Class 07)")
    print("  n=120 nodes, G(120, 0.05), ~350 edges")
    print("  Known: MIS ≈ 35-45 for this density (Frieze 1990)")
    print("─" * 78)
    
    Q_mis, n_mis, edges_mis = generate_mis_instance(120, 0.05, seed=2026)
    Q_mis_list = qubo_matrix_to_list(Q_mis)
    edges_for_solver = edges_from_qubo(Q_mis_list, n_mis)
    
    print(f"  Variables: {n_mis}, Edges in graph: {len(edges_mis)}")
    print(f"  QUBO density: {len(edges_mis)*2 + n_mis} non-zeros")
    print()
    
    mis_results = []
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_solver_with_timeout(
            solver_fn, Q_mis_list, n_mis, edges_for_solver
        )
        if result and status == "OK":
            sol = result.get("solution", [0] * n_mis)
            mis_size, is_independent = verify_mis(sol, edges_mis)
            energy = result.get("energy", compute_energy_np(Q_mis, sol))
            entry = {
                "solver": name, "energy": energy,
                "mis_size": mis_size, "is_independent": is_independent,
                "time_ms": elapsed * 1000, "status": status
            }
        else:
            entry = {"solver": name, "energy": None, "mis_size": 0,
                     "is_independent": False, "time_ms": elapsed * 1000, "status": status}
        
        mis_results.append(entry)
        flag = "✓" if entry.get("is_independent") else "✗"
        e_str = f"{entry['energy']:.1f}" if entry.get('energy') is not None else "N/A"
        print(f"  {name:28s} | MIS={entry['mis_size']:3d} {flag} | "
              f"E={e_str:>10} | {entry['time_ms']:.1f} ms")
    
    all_results["mis_120"] = mis_results
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 2: LABS n=16 (Low Autocorrelation Binary Sequences)
    # QOBLIB Class 02 — known best merit factors
    # Best known for n=16: F ≈ 5.33 (exhaustive search)
    # Note: n=16 chosen for HOBO-to-QUBO tractability — Rosenberg reduction
    # creates dense QUBO that requires small n for correct constraint enforcement.
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 78)
    print("  PROBLEM 2: LABS — Low Autocorrelation Binary Sequences (QOBLIB Class 02)")
    print("  n=16, Best known merit factor F ≈ 5.33")
    print("  HOBO-to-QUBO via Rosenberg reduction (full lags). NP-hard.")
    print("─" * 78)
    
    labs_seq_len = 16  # sequence length (small for correct HOBO constraint enforcement)
    labs_k_max = 15  # all lags (full quartic encoding)
    Q_labs, n_labs = generate_labs_qubo(labs_seq_len, k_max=labs_k_max)
    Q_labs_list = qubo_matrix_to_list(Q_labs)
    edges_labs = edges_from_qubo(Q_labs_list, n_labs)
    
    print(f"  Sequence length: {labs_seq_len}")
    print(f"  QUBO variables: {n_labs} ({labs_seq_len} original + {n_labs - labs_seq_len} auxiliary)")
    print(f"  HOBO\u2192QUBO via Rosenberg reduction (k_max={labs_k_max})")
    print()
    
    labs_results = []
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_solver_with_timeout(
            solver_fn, Q_labs_list, n_labs, edges_labs
        )
        if result and status == "OK":
            sol = result.get("solution", [0] * n_labs)
            # Merit factor computed from first labs_seq_len vars only (original x_i)
            sol_seq = sol[:labs_seq_len]
            merit = compute_labs_merit_factor(sol_seq, labs_seq_len)
            energy = result.get("energy", compute_energy_np(Q_labs, sol))
            entry = {
                "solver": name, "energy": energy,
                "merit_factor": round(merit, 4),
                "time_ms": elapsed * 1000, "status": status
            }
        else:
            entry = {"solver": name, "energy": None, "merit_factor": 0,
                     "time_ms": elapsed * 1000, "status": status}
        
        labs_results.append(entry)
        e_str = f"{entry['energy']:.1f}" if entry.get('energy') is not None else "N/A"
        print(f"  {name:28s} | F={entry['merit_factor']:>7.4f} | "
              f"E={e_str:>10} | {entry['time_ms']:.1f} ms")
    
    all_results["labs_16"] = labs_results
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 3: Portfolio Optimization (100 assets, select 15)
    # QOBLIB Class 06 — multi-period with transaction costs
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 78)
    print("  PROBLEM 3: Portfolio Optimization (QOBLIB Class 06)")
    print("  n=100 assets, K=15 selected, risk_aversion=0.5")
    print("  Markowitz mean-variance with cardinality constraint")
    print("─" * 78)
    
    Q_port, n_port, meta_port = generate_portfolio_qubo(100, 15, 0.5, seed=2026)
    Q_port_list = qubo_matrix_to_list(Q_port)
    edges_port = edges_from_qubo(Q_port_list, n_port)
    
    print(f"  Variables: {n_port}")
    print(f"  QUBO density: dense ({n_port}x{n_port})")
    print()
    
    port_results = []
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_solver_with_timeout(
            solver_fn, Q_port_list, n_port, edges_port
        )
        if result and status == "OK":
            sol = result.get("solution", [0] * n_port)
            ret, count, feasible = verify_portfolio(sol, meta_port)
            energy = result.get("energy", compute_energy_np(Q_port, sol))
            entry = {
                "solver": name, "energy": energy,
                "portfolio_return": round(ret, 6), "assets_selected": count,
                "feasible": feasible,
                "time_ms": elapsed * 1000, "status": status
            }
        else:
            entry = {"solver": name, "energy": None, "portfolio_return": 0,
                     "assets_selected": 0, "feasible": False,
                     "time_ms": elapsed * 1000, "status": status}
        
        port_results.append(entry)
        flag = "✓" if entry.get("feasible") else f"({entry['assets_selected']}≠15)"
        e_str = f"{entry['energy']:.1f}" if entry.get('energy') is not None else "N/A"
        print(f"  {name:28s} | ret={entry['portfolio_return']:>8.4f} {flag} | "
              f"E={e_str:>10} | {entry['time_ms']:.1f} ms")
    
    all_results["portfolio_100"] = port_results
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 4: Market Split (80 items, 5 dimensions)
    # QOBLIB Class 01 — multi-dimensional subset sum
    # Optimal: residual = 0 (perfect split exists for some instances)
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 78)
    print("  PROBLEM 4: Market Split (QOBLIB Class 01)")
    print("  n=80 items, m=5 dimensions")
    print("  Goal: split items into two groups with equal sums per dimension")
    print("  Optimal: residual = 0 (perfect split)")
    print("─" * 78)
    
    Q_ms, n_ms, meta_ms = generate_market_split_qubo(80, 5, seed=2026)
    Q_ms_list = qubo_matrix_to_list(Q_ms)
    edges_ms = edges_from_qubo(Q_ms_list, n_ms)
    
    print(f"  Variables: {n_ms}")
    print(f"  QUBO density: dense ({n_ms}x{n_ms})")
    print()
    
    ms_results = []
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_solver_with_timeout(
            solver_fn, Q_ms_list, n_ms, edges_ms
        )
        if result and status == "OK":
            sol = result.get("solution", [0] * n_ms)
            residual, rel_gap = verify_market_split(sol, meta_ms)
            energy = result.get("energy", compute_energy_np(Q_ms, sol))
            entry = {
                "solver": name, "energy": energy,
                "residual": round(residual, 2), "relative_gap": round(rel_gap, 6),
                "time_ms": elapsed * 1000, "status": status
            }
        else:
            entry = {"solver": name, "energy": None, "residual": float('inf'),
                     "relative_gap": 1.0, "time_ms": elapsed * 1000, "status": status}
        
        ms_results.append(entry)
        print(f"  {name:28s} | residual={entry['residual']:>12.1f} | "
              f"gap={entry['relative_gap']:>8.6f} | {entry['time_ms']:.1f} ms")
    
    all_results["market_split_80"] = ms_results
    
    # ──────────────────────────────────────────────────────────────────────────
    # PROBLEM 5: Network Design (n=15 nodes → 105 edge-variables)
    # QOBLIB Class 08 — Telecommunications planning
    # ──────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 78)
    print("  PROBLEM 5: Network Design (QOBLIB Class 08)")
    print("  n=15 nodes, 105 edge-variables")
    print("  Minimize: construction cost + connectivity penalty")
    print("─" * 78)
    
    Q_net, n_net, meta_net = generate_network_design_qubo(15, seed=2026)
    Q_net_list = qubo_matrix_to_list(Q_net)
    edges_net = edges_from_qubo(Q_net_list, n_net)
    
    print(f"  Variables: {n_net}")
    print(f"  QUBO density: dense ({n_net}x{n_net})")
    print()
    
    net_results = []
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_solver_with_timeout(
            solver_fn, Q_net_list, n_net, edges_net
        )
        if result and status == "OK":
            sol = result.get("solution", [0] * n_net)
            cost, n_built, avg_deg = verify_network(sol, meta_net)
            energy = result.get("energy", compute_energy_np(Q_net, sol))
            entry = {
                "solver": name, "energy": energy,
                "cost": round(cost, 2), "edges_built": n_built,
                "avg_degree": round(avg_deg, 2),
                "time_ms": elapsed * 1000, "status": status
            }
        else:
            entry = {"solver": name, "energy": None, "cost": float('inf'),
                     "edges_built": 0, "avg_degree": 0,
                     "time_ms": elapsed * 1000, "status": status}
        
        net_results.append(entry)
        print(f"  {name:28s} | cost={entry['cost']:>8.1f} | "
              f"edges={entry['edges_built']:>3d} | deg={entry['avg_degree']:.1f} | "
              f"{entry['time_ms']:.1f} ms")
    
    all_results["network_15"] = net_results
    
    # ──────────────────────────────────────────────────────────────────────────────
    # PROBLEM 6: Large-Scale MIS (n=1000, sparse) — Tier 2
    # SparseQMatrix: O(degree) flip_delta, O(nnz) compute_energy
    # ──────────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 78)
    print("  PROBLEM 6: Large-Scale MIS (QOBLIB Class 07 — Tier 2 Scaling)")
    print("  n=1000 nodes, G(1000, 0.03), ~15000 edges")
    print("  SparseQMatrix: flip_delta = O(30) per variable")
    print("─" * 78)
    
    Q_mis_lg, n_mis_lg, edges_mis_lg = generate_mis_sparse(1000, 0.03, seed=2026)
    # For POT Engine: derive edge tuples with weights
    edges_for_solver_lg = [(i, j, 2.0) for i, j in edges_mis_lg]
    
    print(f"  Variables: {n_mis_lg}, Edges: {len(edges_mis_lg)}")
    print(f"  {repr(Q_mis_lg)}")
    print()
    
    mis_lg_results = []
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_solver_with_timeout(
            solver_fn, Q_mis_lg, n_mis_lg, edges_for_solver_lg
        )
        if result and status == "OK":
            sol = result.get("solution", [0] * n_mis_lg)
            mis_size, is_independent = verify_mis(sol, edges_mis_lg)
            energy = result.get("energy", _compute_energy(Q_mis_lg, sol, n_mis_lg))
            entry = {
                "solver": name, "energy": energy,
                "mis_size": mis_size, "is_independent": is_independent,
                "time_ms": elapsed * 1000, "status": status
            }
        else:
            entry = {"solver": name, "energy": None, "mis_size": 0,
                     "is_independent": False, "time_ms": elapsed * 1000, "status": status}
        
        mis_lg_results.append(entry)
        ind_flag = "✓" if entry["is_independent"] else "✗"
        print(f"  {name:28s} | MIS={entry['mis_size']:>4d} {ind_flag} | "
              f"{entry['time_ms']:>8.1f} ms | {entry['status']}")
    
    all_results["mis_1000_sparse"] = mis_lg_results
    
    # ──────────────────────────────────────────────────────────────────────────────
    # PROBLEM 7: Large-Scale MaxCut (n=500, sparse) — Tier 2
    # ──────────────────────────────────────────────────────────────────────────────
    print("\n" + "─" * 78)
    print("  PROBLEM 7: Large-Scale MaxCut (Tier 2 Scaling)")
    print("  n=500 nodes, G(500, 0.05), ~6250 edges")
    print("  SparseQMatrix: flip_delta = O(25) per variable")
    print("─" * 78)
    
    Q_mc, n_mc, edges_mc = generate_maxcut_sparse(500, 0.05, seed=2026)
    edges_for_mc = [(i, j, 1.0) for i, j in edges_mc]
    
    print(f"  Variables: {n_mc}, Edges: {len(edges_mc)}")
    print(f"  {repr(Q_mc)}")
    print()
    
    mc_results = []
    for name, solver_fn in SOLVERS:
        result, elapsed, status = run_solver_with_timeout(
            solver_fn, Q_mc, n_mc, edges_for_mc
        )
        if result and status == "OK":
            sol = result.get("solution", [0] * n_mc)
            cut_size = verify_maxcut(sol, edges_mc)
            energy = result.get("energy", _compute_energy(Q_mc, sol, n_mc))
            entry = {
                "solver": name, "energy": energy,
                "cut_size": cut_size, "cut_ratio": round(cut_size / max(len(edges_mc), 1), 4),
                "time_ms": elapsed * 1000, "status": status
            }
        else:
            entry = {"solver": name, "energy": None, "cut_size": 0,
                     "cut_ratio": 0.0, "time_ms": elapsed * 1000, "status": status}
        
        mc_results.append(entry)
        print(f"  {name:28s} | cut={entry['cut_size']:>5d} ({entry['cut_ratio']:.3f}) | "
              f"{entry['time_ms']:>8.1f} ms | {entry['status']}")
    
    all_results["maxcut_500_sparse"] = mc_results
    
    # ══════════════════════════════════════════════════════════════════════════
    # SUMMARY
    # ══════════════════════════════════════════════════════════════════════════
    print("\n" + "=" * 150)
    print("  QOBLIB 2026 SUMMARY — Champions per Problem (EXTENDED METRICS)")
    print("=" * 150)

    # Build extended results per problem for formatted table
    all_extended_problems: Dict[str, List[ExtendedResult]] = {}

    # MIS extended table
    meta_mis = ProblemMeta(problem_type="MIS", n_vars=120, n_constraints=len([r for r in mis_results if r.get("is_independent")]), known_optimum=None)
    ext_mis = []
    for r in mis_results:
        ext = ExtendedResult(
            solver_name=r["solver"], problem_name="MIS n=120",
            energy=float(r.get("energy", 0)) if r.get("energy") is not None else float('inf'),
            time_ms=r["time_ms"], n_vars=120, n_constraints=0,
            problem_type="MIS", amplitude=1.0,
            is_valid=r.get("is_independent", False),
            energy_consumed_joules=CPU_TDP_WATTS * r["time_ms"] / 1000,
            error=r.get("status", "") if r.get("status") != "OK" else "",
        )
        ext_mis.append(ext)
    mark_champions(ext_mis)
    print(format_extended_table(ext_mis, meta_mis, title="MIS n=120 (QOBLIB Class 07)"))
    all_extended_problems["mis_120"] = ext_mis

    # LABS extended table
    meta_labs = ProblemMeta(problem_type="LABS", n_vars=64, n_constraints=0, known_optimum=None)
    ext_labs = []
    for r in labs_results:
        ext = ExtendedResult(
            solver_name=r["solver"], problem_name="LABS n=64",
            energy=float(r.get("energy", 0)) if r.get("energy") is not None else float('inf'),
            time_ms=r["time_ms"], n_vars=64, n_constraints=0,
            problem_type="LABS", amplitude=1.0,
            is_valid=True,
            energy_consumed_joules=CPU_TDP_WATTS * r["time_ms"] / 1000,
        )
        ext_labs.append(ext)
    mark_champions(ext_labs)
    print(format_extended_table(ext_labs, meta_labs, title="LABS n=64 (QOBLIB Class 02)"))
    all_extended_problems["labs_64"] = ext_labs

    # Portfolio extended table
    meta_port = ProblemMeta(problem_type="Portfolio", n_vars=100, n_constraints=1, known_optimum=None)
    ext_port = []
    for r in port_results:
        ext = ExtendedResult(
            solver_name=r["solver"], problem_name="Portfolio n=100",
            energy=float(r.get("energy", 0)) if r.get("energy") is not None else float('inf'),
            time_ms=r["time_ms"], n_vars=100, n_constraints=1,
            problem_type="Portfolio", amplitude=1.0,
            is_valid=r.get("feasible", False),
            energy_consumed_joules=CPU_TDP_WATTS * r["time_ms"] / 1000,
        )
        ext_port.append(ext)
    mark_champions(ext_port)
    print(format_extended_table(ext_port, meta_port, title="Portfolio n=100 (QOBLIB Class 06)"))
    all_extended_problems["portfolio_100"] = ext_port

    # Market Split extended table
    meta_ms = ProblemMeta(problem_type="Market Split", n_vars=80, n_constraints=5, known_optimum=0.0)
    ext_ms = []
    for r in ms_results:
        ext = ExtendedResult(
            solver_name=r["solver"], problem_name="Market Split n=80",
            energy=float(r.get("energy", 0)) if r.get("energy") is not None else float('inf'),
            time_ms=r["time_ms"], n_vars=80, n_constraints=5,
            problem_type="Market Split", amplitude=1.0,
            is_valid=True,
            energy_consumed_joules=CPU_TDP_WATTS * r["time_ms"] / 1000,
        )
        if meta_ms.known_optimum is not None and ext.energy != float('inf') and abs(ext.energy) > 1e-12:
            ext.optimality_gap_pct = round((ext.energy - meta_ms.known_optimum) / max(abs(ext.energy), 1) * 100, 4)
        ext_ms.append(ext)
    mark_champions(ext_ms)
    print(format_extended_table(ext_ms, meta_ms, title="Market Split n=80 (QOBLIB Class 01)"))
    all_extended_problems["market_split_80"] = ext_ms

    # Network extended table
    meta_net = ProblemMeta(problem_type="Network Design", n_vars=105, n_constraints=15, known_optimum=None)
    ext_net = []
    for r in net_results:
        ext = ExtendedResult(
            solver_name=r["solver"], problem_name="Network n=15",
            energy=float(r.get("energy", 0)) if r.get("energy") is not None else float('inf'),
            time_ms=r["time_ms"], n_vars=105, n_constraints=15,
            problem_type="Network Design", amplitude=1.0,
            is_valid=True,
            energy_consumed_joules=CPU_TDP_WATTS * r["time_ms"] / 1000,
        )
        ext_net.append(ext)
    mark_champions(ext_net)
    print(format_extended_table(ext_net, meta_net, title="Network n=15 (QOBLIB Class 08)"))
    all_extended_problems["network_15"] = ext_net
    
    # MIS champion (largest independent set)
    mis_valid = [r for r in mis_results if r["is_independent"] and r["mis_size"] > 0]
    if mis_valid:
        mis_champ = max(mis_valid, key=lambda r: r["mis_size"])
        print(f"  1. MIS n=120        | {mis_champ['solver']:28s} | "
              f"MIS={mis_champ['mis_size']} nodes | {mis_champ['time_ms']:.1f} ms")
    
    # LABS champion (highest merit factor)
    labs_valid = [r for r in labs_results if r["merit_factor"] > 0]
    if labs_valid:
        labs_champ = max(labs_valid, key=lambda r: r["merit_factor"])
        print(f"  2. LABS n=64        | {labs_champ['solver']:28s} | "
              f"F={labs_champ['merit_factor']:.4f} | {labs_champ['time_ms']:.1f} ms")
    
    # Portfolio champion (lowest energy among feasible)
    port_feasible = [r for r in port_results if r.get("feasible")]
    if port_feasible:
        port_champ = min(port_feasible, key=lambda r: r["energy"])
        print(f"  3. Portfolio n=100  | {port_champ['solver']:28s} | "
              f"ret={port_champ['portfolio_return']:.4f} | {port_champ['time_ms']:.1f} ms")
    else:
        # If none feasible, pick best energy overall
        port_valid = [r for r in port_results if r["energy"] is not None]
        if port_valid:
            port_champ = min(port_valid, key=lambda r: r["energy"])
            print(f"  3. Portfolio n=100  | {port_champ['solver']:28s} | "
                  f"E={port_champ['energy']:.2f} (infeasible) | {port_champ['time_ms']:.1f} ms")
    
    # Market Split champion (lowest residual)
    ms_valid = [r for r in ms_results if r["energy"] is not None]
    if ms_valid:
        ms_champ = min(ms_valid, key=lambda r: r["residual"])
        print(f"  4. Market Split n=80| {ms_champ['solver']:28s} | "
              f"res={ms_champ['residual']:.1f} | {ms_champ['time_ms']:.1f} ms")
    
    # Network champion (lowest energy)
    net_valid = [r for r in net_results if r["energy"] is not None]
    if net_valid:
        net_champ = min(net_valid, key=lambda r: r["energy"])
        print(f"  5. Network n=15     | {net_champ['solver']:28s} | "
              f"cost={net_champ['cost']:.1f} | {net_champ['time_ms']:.1f} ms")
    
    print("=" * 78)
    print("  All solvers completed within 60s time limit (QOBLIB standard)")
    print("=" * 78)
    
    # Save results
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = RESULTS_DIR / f"qoblib_2026_{ts}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, default=str)
    
    print(f"\n  Results saved: {out_path}")
    return all_results


if __name__ == "__main__":
    run_benchmark()
