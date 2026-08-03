# -*- coding: utf-8 -*-
"""
Solver Input Validation — Comprehensive Validation for NP-Hard Solvers
═══════════════════════════════════════════════════════════════════════════════

Validates all inputs before solver execution:
  - Problem type validation
  - Matrix dimension validation
  - Parameter bounds checking
  - Edge probability validation
  - Seed validation
  - QUBO matrix structure validation

Author: ORACLE — Projection Optimization Theory
Date: July 2026
═══════════════════════════════════════════════════════════════════════════════
"""

from typing import List, Any, Optional


# ══════════════════════════════════════════════════════════════════════════════
# VALIDATION ERRORS
# ══════════════════════════════════════════════════════════════════════════════

class SolverValidationError(ValueError):
    """Raised when solver input validation fails."""
    pass


# ══════════════════════════════════════════════════════════════════════════════
# VALIDATION FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

VALID_PROBLEM_TYPES = {
    "qubo", "maxcut", "mis", "vertex_cover", "dominating_set",
    "graph_coloring", "hamiltonian_path", "steiner_tree", "minimum_bandwidth",
    "qap", "generalized_assignment", "bottleneck_assignment",
    "job_shop", "task_scheduling",
    "knapsack", "quadratic_knapsack", "bin_packing", "multiple_knapsack",
    "set_cover", "facility_location", "p_center",
    "tsp", "cvrp", "traveling_purchaser", "orienteering",
    "graph_partitioning", "number_partitioning",
    "maxsat", "n_queens", "sudoku",
    "multi_commodity_flow", "network_design",
    "max_acyclic_subgraph", "feedback_arc_set", "minimum_linear_arrangement",
}


def validate_problem_type(problem_type: str) -> str:
    """Validate problem type."""
    if problem_type not in VALID_PROBLEM_TYPES:
        raise SolverValidationError(
            f"Invalid problem type: {problem_type}. "
            f"Valid types: {sorted(VALID_PROBLEM_TYPES)}"
        )
    return problem_type


def validate_n(n: int, min_val: int = 5, max_val: int = 10000) -> int:
    """Validate problem size."""
    if not isinstance(n, int):
        raise SolverValidationError(f"n must be integer, got {type(n).__name__}")
    if n < min_val:
        raise SolverValidationError(f"n must be >= {min_val}, got {n}")
    if n > max_val:
        raise SolverValidationError(f"n must be <= {max_val}, got {n}")
    return n


def validate_edge_prob(edge_prob: float) -> float:
    """Validate edge probability."""
    if not isinstance(edge_prob, (int, float)):
        raise SolverValidationError(f"edge_prob must be numeric, got {type(edge_prob).__name__}")
    if edge_prob < 0.1 or edge_prob > 0.9:
        raise SolverValidationError(f"edge_prob must be in [0.1, 0.9], got {edge_prob}")
    return edge_prob


def validate_seed(seed: int) -> int:
    """Validate random seed."""
    if not isinstance(seed, int):
        raise SolverValidationError(f"seed must be integer, got {type(seed).__name__}")
    if seed < 0:
        raise SolverValidationError(f"seed must be >= 0, got {seed}")
    return seed


def validate_qubo_matrix(Q: List[List[float]], n: int) -> None:
    """Validate QUBO matrix structure."""
    if not isinstance(Q, list):
        raise SolverValidationError(f"Q must be list, got {type(Q).__name__}")
    
    if len(Q) != n:
        raise SolverValidationError(f"Q has {len(Q)} rows, expected {n}")
    
    for i, row in enumerate(Q):
        if not isinstance(row, list):
            raise SolverValidationError(f"Q[{i}] must be list, got {type(row).__name__}")
        if len(row) != n:
            raise SolverValidationError(f"Q[{i}] has {len(row)} columns, expected {n}")
        for j, val in enumerate(row):
            if not isinstance(val, (int, float)):
                raise SolverValidationError(f"Q[{i}][{j}] must be numeric, got {type(val).__name__}")
            if not (-1e10 <= val <= 1e10):
                raise SolverValidationError(f"Q[{i}][{j}] out of range: {val}")


def validate_n_colors(n_colors: int) -> int:
    """Validate number of colors for graph coloring."""
    if not isinstance(n_colors, int):
        raise SolverValidationError(f"n_colors must be integer, got {type(n_colors).__name__}")
    if n_colors < 2:
        raise SolverValidationError(f"n_colors must be >= 2, got {n_colors}")
    if n_colors > 100:
        raise SolverValidationError(f"n_colors must be <= 100, got {n_colors}")
    return n_colors


def validate_max_time_ms(max_time_ms: int) -> int:
    """Validate maximum time in milliseconds."""
    if not isinstance(max_time_ms, int):
        raise SolverValidationError(f"max_time_ms must be integer, got {type(max_time_ms).__name__}")
    if max_time_ms < 1000:
        raise SolverValidationError(f"max_time_ms must be >= 1000 (1 second), got {max_time_ms}")
    if max_time_ms > 3600000:
        raise SolverValidationError(f"max_time_ms must be <= 3600000 (1 hour), got {max_time_ms}")
    return max_time_ms


def validate_solver_args(problem_type: str, args: dict) -> dict:
    """
    Validate all solver arguments for a given problem type.
    
    Returns validated args dict.
    Raises SolverValidationError if any validation fails.
    """
    validated = {}
    
    # Common parameters
    validated["n"] = validate_n(args.get("n", 100))
    validated["seed"] = validate_seed(args.get("seed", 42))
    
    # Problem-specific parameters
    if problem_type in {"maxcut", "mis", "vertex_cover", "dominating_set", 
                        "max_clique", "graph_partitioning", "hamiltonian_path",
                        "steiner_tree", "minimum_bandwidth"}:
        validated["edge_prob"] = validate_edge_prob(args.get("edge_prob", 0.3))
    
    if problem_type == "graph_coloring":
        validated["n_colors"] = validate_n_colors(args.get("n_colors", 10))
        validated["edge_prob"] = validate_edge_prob(args.get("edge_prob", 0.2))
    
    if problem_type == "qap":
        validated["n"] = validate_n(args.get("n", 20), min_val=2, max_val=50)
    
    if problem_type == "tsp":
        validated["n"] = validate_n(args.get("n", 50), min_val=3, max_val=100)
    
    if problem_type == "maxsat":
        validated["n_vars"] = validate_n(args.get("n_vars", 200), min_val=10, max_val=1000)
        validated["n_clauses"] = validate_n(args.get("n_clauses", 800), min_val=10, max_val=5000)
    
    if problem_type == "set_cover":
        validated["n_elements"] = validate_n(args.get("n_elements", 100), min_val=10, max_val=1000)
        validated["n_sets"] = validate_n(args.get("n_sets", 30), min_val=5, max_val=100)
    
    return validated


# ══════════════════════════════════════════════════════════════════════════════
# MODULE METADATA
# ══════════════════════════════════════════════════════════════════════════════

__version__ = "1.0.0"
__author__ = "ORACLE — Projection Optimization Theory"
__date__ = "2026-07-11"
__status__ = "PRODUCTION READY"

__all__ = [
    "SolverValidationError",
    "validate_problem_type",
    "validate_n",
    "validate_edge_prob",
    "validate_seed",
    "validate_qubo_matrix",
    "validate_n_colors",
    "validate_max_time_ms",
    "validate_solver_args",
    "VALID_PROBLEM_TYPES",
]
