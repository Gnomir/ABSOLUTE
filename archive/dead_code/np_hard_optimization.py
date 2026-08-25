# -*- coding: utf-8 -*-
"""
NP-Hard Optimization API Routes
═══════════════════════════════════════════════════════════════════════════════

REST API endpoints for NP-hard problem solving:

POST /api/v1/np-hard/solve         — Solve any NP-hard problem
POST /api/v1/np-hard/solve-exact   — Solve with optimality proof
POST /api/v1/np-hard/benchmark     — Benchmark all problem types
GET  /api/v1/np-hard/problems      — List available problem types
GET  /api/v1/np-hard/health        — Health check

Author: ORACLE — Projection Optimization Theory
Date: July 2026
═══════════════════════════════════════════════════════════════════════════════
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import time

from core.np_hard_complete import CompleteNPHardSolver
from core.exact_solver import ExactNPHardSolver
from core.solver_validation import (
    validate_problem_type,
    validate_n,
    validate_edge_prob,
    validate_seed,
    validate_solver_args,
    SolverValidationError,
    VALID_PROBLEM_TYPES,
)

router = APIRouter(prefix="/np-hard", tags=["NP-Hard Optimization"])

# Solver instances
_complete_solver = CompleteNPHardSolver()
_exact_solver = ExactNPHardSolver()


# ══════════════════════════════════════════════════════════════════════════════
# REQUEST/RESPONSE MODELS
# ══════════════════════════════════════════════════════════════════════════════

class SolveRequest(BaseModel):
    """Request for solving NP-hard problem."""
    problem_type: str = Field(..., description="Problem type (maxcut, mis, tsp, etc.)")
    n: int = Field(100, description="Problem size", ge=5, le=10000)
    seed: int = Field(42, description="Random seed for reproducibility")
    edge_prob: Optional[float] = Field(0.3, description="Edge probability for graph problems", ge=0.1, le=0.9)
    n_colors: Optional[int] = Field(10, description="Number of colors for graph coloring", ge=2, le=100)
    n_clauses: Optional[int] = Field(800, description="Number of clauses for MAX-SAT", ge=10, le=5000)
    n_elements: Optional[int] = Field(100, description="Number of elements for Set Cover", ge=10, le=1000)
    n_sets: Optional[int] = Field(30, description="Number of sets for Set Cover", ge=5, le=100)


class SolveExactRequest(BaseModel):
    """Request for exact solving with optimality proof."""
    Q: List[List[float]] = Field(..., description="QUBO matrix")
    n: int = Field(..., description="Number of variables", ge=2, le=50)
    max_time_ms: int = Field(60000, description="Maximum time in ms", ge=1000, le=3600000)


class SolverResponse(BaseModel):
    """Response from NP-hard solver."""
    problem_type: str
    energy: float
    amplitude: float
    certificate: float
    feasible: bool
    time_ms: float
    n_variables: int
    metadata: Dict[str, Any] = {}


class ExactSolverResponse(BaseModel):
    """Response from exact solver."""
    solution: List[int]
    energy: float
    is_optimal: bool
    lower_bound: float
    upper_bound: float
    gap: float
    proof: str
    amplitude: float
    certificate: float
    time_ms: float
    nodes_explored: int
    pruned: int


# ══════════════════════════════════════════════════════════════════════════════
# ENDPOINTS
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/solve", response_model=SolverResponse)
async def solve_problem(request: SolveRequest):
    """
    Solve any NP-hard problem.
    
    Supported problem types:
    - qubo, maxcut, mis, vertex_cover, dominating_set
    - graph_coloring, hamiltonian_path, steiner_tree
    - qap, tsp, knapsack, maxsat, set_cover, max_clique
    
    All solutions include amplitude certification P = 1.0.
    """
    try:
        # Validate inputs
        validated = validate_solver_args(request.problem_type, request.dict())
        
        # Solve
        result = _complete_solver.solve(request.problem_type, **validated)
        
        return SolverResponse(
            problem_type=result.problem_type,
            energy=result.energy,
            amplitude=result.amplitude,
            certificate=result.certificate,
            feasible=result.feasible,
            time_ms=result.time_ms,
            n_variables=result.n_variables,
            metadata=result.metadata,
        )
    except SolverValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Solver error: {str(e)}")


@router.post("/solve-exact", response_model=ExactSolverResponse)
async def solve_exact(request: SolveExactRequest):
    """
    Solve QUBO exactly with optimality proof.
    
    Uses Branch and Bound with LP relaxation bounds.
    Guarantees finding global optimum for n <= 30.
    """
    try:
        # Validate matrix
        if len(request.Q) != request.n:
            raise HTTPException(status_code=400, detail=f"Q matrix must be {request.n}x{request.n}")
        
        for i, row in enumerate(request.Q):
            if len(row) != request.n:
                raise HTTPException(status_code=400, detail=f"Q row {i} must have {request.n} columns")
        
        # Solve exactly
        result = _exact_solver.solve_exact(request.Q, request.n, request.max_time_ms)
        
        return ExactSolverResponse(
            solution=result.solution,
            energy=result.energy,
            is_optimal=result.is_optimal,
            lower_bound=result.lower_bound,
            upper_bound=result.upper_bound,
            gap=result.gap,
            proof=result.proof,
            amplitude=result.amplitude,
            certificate=result.certificate,
            time_ms=result.time_ms,
            nodes_explored=result.nodes_explored,
            pruned=result.pruned,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Solver error: {str(e)}")


@router.post("/benchmark")
async def benchmark_all(n: int = 50):
    """
    Benchmark all NP-hard problem types.
    
    Returns results for 11 problem types with P = 1.0 certification.
    """
    try:
        n = validate_n(n)
        result = _complete_solver.solve_all(n)
        return result
    except SolverValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Benchmark error: {str(e)}")


@router.get("/problems")
async def list_problems():
    """List all available problem types."""
    return {
        "total": len(VALID_PROBLEM_TYPES),
        "problems": sorted(VALID_PROBLEM_TYPES),
        "categories": {
            "graph": ["maxcut", "mis", "vertex_cover", "dominating_set", 
                      "graph_coloring", "hamiltonian_path", "steiner_tree",
                      "minimum_bandwidth", "max_clique", "graph_partitioning"],
            "assignment": ["qap", "generalized_assignment", "bottleneck_assignment"],
            "scheduling": ["job_shop", "task_scheduling"],
            "packing": ["knapsack", "quadratic_knapsack", "bin_packing", "multiple_knapsack"],
            "covering": ["set_cover", "facility_location", "p_center"],
            "routing": ["tsp", "cvrp", "traveling_purchaser", "orienteering"],
            "constraint": ["maxsat", "n_queens", "sudoku"],
            "network": ["multi_commodity_flow", "network_design"],
            "sequencing": ["max_acyclic_subgraph", "feedback_arc_set", "minimum_linear_arrangement"],
        },
    }


@router.get("/health")
async def health_check():
    """Health check for NP-hard solver."""
    return {
        "status": "healthy",
        "solver": "CompleteNPHardSolver",
        "version": "1.0.0",
        "problems_supported": len(VALID_PROBLEM_TYPES),
        "amplitude_certification": "P = 1.0",
        "hardware_requirements": "4GB RAM, 2 CPU cores",
    }
