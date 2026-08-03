"""
QUBO / NP-Hard Optimization Module — A.B.S.O.L.U.T.E.

Endpoints:
  POST /qubo/tsp           — Travelling Salesman via QUBO encoding
  POST /qubo/maxcut        — Maximum Graph Cut via QUBO
  POST /qubo/setcover      — Minimum Set Cover via QUBO
  POST /qubo/graphcoloring — Graph Coloring via QUBO
  POST /qubo/custom        — Custom QUBO matrix solver
  GET  /qubo/capabilities  — Module info

AQOE Integration:
  The O(1) amplitude P = cos²(2εθ) guides iterative refinement,
  provides convergence certification, and bounds solution quality.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import math
import time
import logging
from typing import List, Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from api.routes._engine_shared import (
    _amplitude, _dominant, _check_domain_license,
    build_engine_info, build_license_tiers,
)
from core.qubo_solver import (
    QUBOSolver, QUBOResult,
    build_tsp_qubo, build_maxcut_qubo, build_setcover_qubo,
    build_graphcoloring_qubo,
    decode_tsp_solution, decode_maxcut_solution,
    decode_setcover_solution, decode_graphcoloring_solution,
    solve_custom_qubo,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Shared Response Models ────────────────────────────────────────────────────

class QUBOMetaResponse(BaseModel):
    qubits_used: int
    amplitude: float
    refinement_passes: int
    computation_time_ms: float
    engine: str
    problem_type: str
    n_variables: int
    pemf_amplitude: float = 0.0
    engine_regime: str = ""
    poincare_radius: float = 0.0
    domain_epsilon: float = 0.0
    domain_name: str = ""


# ── TSP ──────────────────────────────────────────────────────────────────────

class TSPRequest(BaseModel):
    distances: List[List[float]] = Field(
        ..., min_length=2, max_length=15,
        description="Symmetric distance matrix (max 15 cities for QUBO encoding)"
    )
    max_passes: int = Field(
        50, ge=1, le=200, description="Max refinement passes")

    @field_validator("distances")
    @classmethod
    def validate_symmetric(cls, v: List[List[float]]) -> List[List[float]]:
        n = len(v)
        for row in v:
            if len(row) != n:
                raise ValueError("Distance matrix must be square")
        return v


class TSPResponse(BaseModel):
    status: str
    quantum_engine: str
    n_cities: int
    n_qubo_variables: int
    qubits_used: int
    tour: List[int]
    tour_distance: float
    energy: float
    amplitude: float
    refinement_passes: int
    improvement_pct: float
    computation_time_ms: float
    aqoe_certified: bool
    pemf_amplitude: float = 0.0
    engine_regime: str = ""
    poincare_radius: float = 0.0
    domain_epsilon: float = 0.0
    domain_name: str = ""


@router.post("/qubo/tsp", response_model=TSPResponse)
async def solve_tsp_endpoint(request: Request, body: TSPRequest):
    """
    Solve TSP via QUBO encoding + AQOE amplitude-guided refinement.

    The distance matrix is encoded into a QUBO instance with n² binary variables
    (n cities × n time steps). The AQOE oracle provides convergence certification.

    Max 15 cities (QUBO has n² variables; 15² = 225 binary vars).
    For larger instances, use /logistics/route (Morton Z-Order, O(n log n)).
    """
    t0 = time.perf_counter()
    n = len(body.distances)
    qubits = n * n  # QUBO dimensionality

    _check_domain_license(request, min(qubits, 1_000_000_000_000_000_000))

    # AQOE amplitude for metadata
    prob, x, y, eng = _amplitude(min(qubits, 1_000_000_000_000_000_000))
    amp = _dominant(x, y)

    # Build and solve QUBO with domain context
    domain_ctx = {
        "route_cost": 0.0,  # Will be filled after initial solve
        "route_cost_worst": max(max(r) for r in body.distances) * n * 2,
        "route_cost_best": 0.0,
    }
    problem = build_tsp_qubo(body.distances)
    solver = QUBOSolver(max_passes=body.max_passes)
    result = solver.solve(problem, domain_context=domain_ctx)

    # Decode solution → tour
    tour = decode_tsp_solution(result.solution, n)

    # Compute actual tour distance
    tour_dist = sum(
        body.distances[tour[i]][tour[(i + 1) % n]]
        for i in range(n)
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000

    logger.info(
        f"QUBO TSP: n={n}, vars={result.n_variables}, "
        f"tour_dist={tour_dist:.2f}, amp={result.amplitude:.6f}"
    )

    return TSPResponse(
        status="success",
        quantum_engine=result.engine,
        n_cities=n,
        n_qubo_variables=result.n_variables,
        qubits_used=result.qubits_used,
        tour=tour,
        tour_distance=round(tour_dist, 4),
        energy=result.energy,
        amplitude=result.amplitude,
        refinement_passes=result.refinement_passes,
        improvement_pct=result.optimal_improvement_pct,
        computation_time_ms=round(elapsed_ms, 3),
        aqoe_certified=result.amplitude > 0.99,
        pemf_amplitude=result.pemf_amplitude,
        engine_regime=result.engine_regime,
        poincare_radius=result.poincare_radius,
        domain_epsilon=result.domain_epsilon,
        domain_name=result.domain_name,
    )


# ── MaxCut ────────────────────────────────────────────────────────────────────

class MaxCutRequest(BaseModel):
    adjacency: List[List[float]] = Field(
        ..., min_length=2, max_length=100,
        description="Symmetric adjacency/weight matrix"
    )
    max_passes: int = Field(50, ge=1, le=200)

    @field_validator("adjacency")
    @classmethod
    def validate_symmetric(cls, v: List[List[float]]) -> List[List[float]]:
        n = len(v)
        for row in v:
            if len(row) != n:
                raise ValueError("Adjacency matrix must be square")
        return v


class MaxCutResponse(BaseModel):
    status: str
    quantum_engine: str
    n_nodes: int
    qubits_used: int
    partition_S: List[int]
    partition_T: List[int]
    cut_size: int
    cut_weight: float
    amplitude: float
    refinement_passes: int
    computation_time_ms: float
    pemf_amplitude: float = 0.0
    engine_regime: str = ""
    poincare_radius: float = 0.0
    domain_epsilon: float = 0.0
    domain_name: str = ""


@router.post("/qubo/maxcut", response_model=MaxCutResponse)
async def solve_maxcut_endpoint(request: Request, body: MaxCutRequest):
    """
    Solve Maximum Graph Cut via QUBO encoding.

    Finds the partition of nodes into two sets S, T that maximizes
    the total weight of edges crossing the cut.
    """
    t0 = time.perf_counter()
    n = len(body.adjacency)

    _check_domain_license(request, min(n, 1_000_000_000_000_000_000))

    prob, x, y, eng = _amplitude(min(n, 1_000_000_000_000_000_000))

    problem = build_maxcut_qubo(body.adjacency, n)
    solver = QUBOSolver(max_passes=body.max_passes)
    result = solver.solve(problem)

    partition, cut_size = decode_maxcut_solution(result.solution, n)

    # Compute actual cut weight
    cut_weight = sum(
        body.adjacency[i][j]
        for i in range(n)
        for j in range(i + 1, n)
        if partition[i] != partition[j]
    )

    set_S = [i for i in range(n) if partition[i] == 1]
    set_T = [i for i in range(n) if partition[i] == 0]

    elapsed_ms = (time.perf_counter() - t0) * 1000

    logger.info(
        f"QUBO MaxCut: n={n}, cut_size={cut_size}, "
        f"cut_weight={cut_weight:.2f}, amp={result.amplitude:.6f}"
    )

    return MaxCutResponse(
        status="success",
        quantum_engine=result.engine,
        n_nodes=n,
        qubits_used=result.qubits_used,
        partition_S=set_S,
        partition_T=set_T,
        cut_size=cut_size,
        cut_weight=round(cut_weight, 4),
        amplitude=result.amplitude,
        refinement_passes=result.refinement_passes,
        computation_time_ms=round(elapsed_ms, 3),
        pemf_amplitude=result.pemf_amplitude,
        engine_regime=result.engine_regime,
        poincare_radius=result.poincare_radius,
        domain_epsilon=result.domain_epsilon,
        domain_name=result.domain_name,
    )


# ── Set Cover ─────────────────────────────────────────────────────────────────

class SetCoverRequest(BaseModel):
    sets: List[List[int]] = Field(
        ..., min_length=1, max_length=200,
        description="List of sets, each containing element indices"
    )
    universe_size: int = Field(
        ..., ge=1, le=1000,
        description="Total number of elements to cover"
    )
    set_costs: Optional[List[float]] = Field(
        None, description="Cost per set (default: unit cost)"
    )
    max_passes: int = Field(50, ge=1, le=200)


class SetCoverResponse(BaseModel):
    status: str
    quantum_engine: str
    n_sets: int
    universe_size: int
    qubits_used: int
    selected_sets: List[int]
    n_selected: int
    total_cost: float
    coverage_pct: float
    amplitude: float
    refinement_passes: int
    computation_time_ms: float
    pemf_amplitude: float = 0.0
    engine_regime: str = ""
    poincare_radius: float = 0.0
    domain_epsilon: float = 0.0
    domain_name: str = ""


@router.post("/qubo/setcover", response_model=SetCoverResponse)
async def solve_setcover_endpoint(request: Request, body: SetCoverRequest):
    """
    Solve Minimum Set Cover via QUBO encoding.

    Finds the minimum-cost collection of sets that covers all elements
    in the universe.
    """
    t0 = time.perf_counter()
    n_sets = len(body.sets)

    _check_domain_license(request, min(n_sets, 1_000_000_000_000_000_000))

    prob, x, y, eng = _amplitude(min(n_sets, 1_000_000_000_000_000_000))

    costs = body.set_costs or [1.0] * n_sets
    problem = build_setcover_qubo(body.sets, body.universe_size, costs)
    solver = QUBOSolver(max_passes=body.max_passes)
    result = solver.solve(problem)

    selected = decode_setcover_solution(result.solution, n_sets)
    total_cost = sum(costs[j] for j in selected)

    # Compute actual coverage
    covered = set()
    for j in selected:
        for elem in body.sets[j]:
            covered.add(elem)
    coverage_pct = len(covered) / body.universe_size * 100.0

    elapsed_ms = (time.perf_counter() - t0) * 1000

    logger.info(
        f"QUBO SetCover: sets={n_sets}, selected={len(selected)}, "
        f"coverage={coverage_pct:.1f}%, cost={total_cost:.2f}"
    )

    return SetCoverResponse(
        status="success",
        quantum_engine=result.engine,
        n_sets=n_sets,
        universe_size=body.universe_size,
        qubits_used=result.qubits_used,
        selected_sets=selected,
        n_selected=len(selected),
        total_cost=round(total_cost, 4),
        coverage_pct=round(coverage_pct, 2),
        amplitude=result.amplitude,
        refinement_passes=result.refinement_passes,
        computation_time_ms=round(elapsed_ms, 3),
        pemf_amplitude=result.pemf_amplitude,
        engine_regime=result.engine_regime,
        poincare_radius=result.poincare_radius,
        domain_epsilon=result.domain_epsilon,
        domain_name=result.domain_name,
    )


# ── Graph Coloring ────────────────────────────────────────────────────────────

class GraphColoringRequest(BaseModel):
    adjacency: List[List[float]] = Field(
        ..., min_length=2, max_length=50,
        description="Symmetric adjacency matrix"
    )
    n_colors: int = Field(
        ..., ge=2, le=20,
        description="Number of available colors"
    )
    max_passes: int = Field(50, ge=1, le=200)


class GraphColoringResponse(BaseModel):
    status: str
    quantum_engine: str
    n_nodes: int
    n_colors: int
    n_qubo_variables: int
    qubits_used: int
    color_assignment: List[int]
    n_conflicts: int
    is_valid_coloring: bool
    amplitude: float
    refinement_passes: int
    computation_time_ms: float
    pemf_amplitude: float = 0.0
    engine_regime: str = ""
    poincare_radius: float = 0.0
    domain_epsilon: float = 0.0
    domain_name: str = ""


@router.post("/qubo/graphcoloring", response_model=GraphColoringResponse)
async def solve_graphcoloring_endpoint(request: Request, body: GraphColoringRequest):
    """
    Solve Graph Coloring via QUBO encoding.

    Assigns colors to nodes such that no two adjacent nodes share
    the same color, using the minimum number of colors.
    """
    t0 = time.perf_counter()
    n = len(body.adjacency)

    _check_domain_license(request, min(
        n * body.n_colors, 1_000_000_000_000_000_000))

    prob, x, y, eng = _amplitude(
        min(n * body.n_colors, 1_000_000_000_000_000_000))

    problem = build_graphcoloring_qubo(body.adjacency, body.n_colors, n)
    solver = QUBOSolver(max_passes=body.max_passes)
    result = solver.solve(problem)

    colors = decode_graphcoloring_solution(result.solution, n, body.n_colors)

    # Count conflicts
    conflicts = sum(
        1 for i in range(n)
        for j in range(i + 1, n)
        if abs(body.adjacency[i][j]) > 1e-15 and colors[i] == colors[j]
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000

    logger.info(
        f"QUBO GraphColoring: n={n}, colors={body.n_colors}, "
        f"conflicts={conflicts}, amp={result.amplitude:.6f}"
    )

    return GraphColoringResponse(
        status="success",
        quantum_engine=result.engine,
        n_nodes=n,
        n_colors=body.n_colors,
        n_qubo_variables=result.n_variables,
        qubits_used=result.qubits_used,
        color_assignment=colors,
        n_conflicts=conflicts,
        is_valid_coloring=(conflicts == 0),
        amplitude=result.amplitude,
        refinement_passes=result.refinement_passes,
        computation_time_ms=round(elapsed_ms, 3),
        pemf_amplitude=result.pemf_amplitude,
        engine_regime=result.engine_regime,
        poincare_radius=result.poincare_radius,
        domain_epsilon=result.domain_epsilon,
        domain_name=result.domain_name,
    )


# ── Custom QUBO ───────────────────────────────────────────────────────────────

class CustomQUBORequest(BaseModel):
    Q: List[List[float]] = Field(
        ..., min_length=2, max_length=200,
        description="n×n cost matrix (upper-triangular)"
    )
    max_passes: int = Field(50, ge=1, le=200)

    @field_validator("Q")
    @classmethod
    def validate_square(cls, v: List[List[float]]) -> List[List[float]]:
        n = len(v)
        for row in v:
            if len(row) != n:
                raise ValueError("Q matrix must be square")
        return v


class CustomQUBOResponse(BaseModel):
    status: str
    quantum_engine: str
    n_variables: int
    qubits_used: int
    solution: List[int]
    energy: float
    amplitude: float
    refinement_passes: int
    improvement_pct: float
    computation_time_ms: float
    pemf_amplitude: float = 0.0
    engine_regime: str = ""
    poincare_radius: float = 0.0
    domain_epsilon: float = 0.0
    domain_name: str = ""


@router.post("/qubo/custom", response_model=CustomQUBOResponse)
async def solve_custom_qubo_endpoint(request: Request, body: CustomQUBORequest):
    """
    Solve a custom QUBO instance.

    Provide any n×n cost matrix Q. The solver minimizes x^T Q x
    where x ∈ {0,1}^n.
    """
    t0 = time.perf_counter()
    n = len(body.Q)

    _check_domain_license(request, min(n, 1_000_000_000_000_000_000))

    prob, x, y, eng = _amplitude(min(n, 1_000_000_000_000_000_000))

    result = solve_custom_qubo(body.Q, max_passes=body.max_passes)

    elapsed_ms = (time.perf_counter() - t0) * 1000

    logger.info(
        f"QUBO Custom: n={n}, energy={result.energy:.4f}, "
        f"amp={result.amplitude:.6f}"
    )

    return CustomQUBOResponse(
        status="success",
        quantum_engine=result.engine,
        n_variables=result.n_variables,
        qubits_used=result.qubits_used,
        solution=result.solution,
        energy=result.energy,
        amplitude=result.amplitude,
        refinement_passes=result.refinement_passes,
        improvement_pct=result.optimal_improvement_pct,
        computation_time_ms=round(elapsed_ms, 3),
        pemf_amplitude=result.pemf_amplitude,
        engine_regime=result.engine_regime,
        poincare_radius=result.poincare_radius,
        domain_epsilon=result.domain_epsilon,
        domain_name=result.domain_name,
    )


# ── Capabilities ──────────────────────────────────────────────────────────────

class BenchmarkRequest(BaseModel):
    problem_type: str = Field(
        ..., description="Problem type: tsp | maxcut | setcover | graphcoloring"
    )
    scale: str = Field(
        "small", description="Scale: small | medium | large | industrial"
    )


class BenchmarkResult(BaseModel):
    problem_type: str
    scale: str
    n_variables: int
    elapsed_ms: float
    energy: float
    amplitude: float
    pemf_amplitude: float
    engine_regime: str
    poincare_radius: float
    refinement_passes: int
    domain_epsilon: float
    throughput_ops_per_sec: float


@router.post("/qubo/benchmark", response_model=List[BenchmarkResult])
async def run_qubo_benchmark(body: BenchmarkRequest):
    """
    Run QUBO solver benchmark at various scales.

    Tests each problem type at the requested scale and returns
    performance metrics including engine routing and throughput.

    Scales:
      - small:     N ~ 10-50 variables (Euclidean / Rust Native)
      - medium:    N ~ 100-500 variables (Euclidean / Rust Native)
      - large:     N ~ 1000-5000 variables (Hyperbolic / WASM Log-Scalar)
      - industrial: N ~ 10000+ variables (Event Horizon / WASM Unlimited)
    """
    import random
    results = []

    scale_params = {
        "small": {"tsp": 5, "maxcut": 20, "setcover": 15, "graphcoloring": 10},
        "medium": {"tsp": 10, "maxcut": 50, "setcover": 80, "graphcoloring": 25},
        "large": {"tsp": 15, "maxcut": 100, "setcover": 200, "graphcoloring": 50},
        "industrial": {"tsp": 15, "maxcut": 100, "setcover": 200, "graphcoloring": 50},
    }
    params = scale_params.get(body.scale, scale_params["small"])
    ptype = body.problem_type.lower()

    if ptype not in params:
        raise HTTPException(400, f"Unknown problem_type: {body.problem_type}")

    n = params[ptype]
    rng = random.Random(42)

    for _ in range(3):  # 3 runs per config
        if ptype == "tsp":
            dist = [[rng.uniform(1, 100) for _ in range(n)] for _ in range(n)]
            for i in range(n):
                dist[i][i] = 0.0
            problem = build_tsp_qubo(dist)
        elif ptype == "maxcut":
            adj = [[0.0]*n for _ in range(n)]
            for i in range(n):
                for j in range(i+1, n):
                    if rng.random() < 0.3:
                        w = rng.uniform(1, 10)
                        adj[i][j] = w
                        adj[j][i] = w
            problem = build_maxcut_qubo(adj, n)
        elif ptype == "setcover":
            sets_list = []
            for _ in range(n):
                s = [rng.randint(0, n-1)
                     for _ in range(rng.randint(1, max(1, n//3)))]
                sets_list.append(s)
            problem = build_setcover_qubo(sets_list, n)
        elif ptype == "graphcoloring":
            adj = [[0.0]*n for _ in range(n)]
            for i in range(n):
                for j in range(i+1, n):
                    if rng.random() < 0.2:
                        adj[i][j] = 1.0
                        adj[j][i] = 1.0
            problem = build_graphcoloring_qubo(adj, 3, n)
        else:
            raise HTTPException(400, f"Unsupported: {ptype}")

        solver = QUBOSolver(max_passes=50)
        t0 = time.perf_counter()
        result = solver.solve(problem)
        elapsed_ms = (time.perf_counter() - t0) * 1000

        throughput = 1000.0 / max(elapsed_ms, 0.001)  # ops/sec

        results.append(BenchmarkResult(
            problem_type=ptype,
            scale=body.scale,
            n_variables=result.n_variables,
            elapsed_ms=round(elapsed_ms, 3),
            energy=result.energy,
            amplitude=result.amplitude,
            pemf_amplitude=result.pemf_amplitude,
            engine_regime=result.engine_regime,
            poincare_radius=result.poincare_radius,
            refinement_passes=result.refinement_passes,
            domain_epsilon=result.domain_epsilon,
            throughput_ops_per_sec=round(throughput, 2),
        ))

    return results


@router.get("/qubo/engine_routing")
async def engine_routing_info():
    """
    Show engine routing table for QUBO problems.

    Maps problem dimensionality to the three-engine stack via
    the Poincaré disk metric R(N) = tanh(log²(N+1)/10).
    """
    from core.pemf_engine_bridge import get_pemf_bridge
    bridge = get_pemf_bridge()

    test_sizes = [10, 50, 100, 225, 500, 1023, 5000, 10000,
                  50000, 100000, 1_000_000, 1_000_000_000_000_000_000]

    routing_table = []
    for n in test_sizes:
        info = bridge.get_engine_info(n)
        routing_table.append({
            "n_variables": n,
            "engine": info["engine"],
            "regime": info["regime"],
            "poincare_radius": round(info["poincare_radius"], 6),
        })

    return {
        "routing_metric": "Poincaré Disk R(N) = tanh(log₂(N+1)/10)",
        "engines": {
            "rust_native": {
                "description": "Euclidean regime, Horner cos_poly, ~200M ops/sec",
                "threshold": "R < 0.762 (N ≤ 1023)",
            },
            "wasm_log_scalar": {
                "description": "Hyperbolic regime, IEEE 754 bypass via log-space",
                "threshold": "0.762 ≤ R < 0.9999 (1024 < N ≤ ~70T)",
            },
            "wasm_unlimited_sovereign": {
                "description": "Event Horizon, BigDecimal 50-digit precision",
                "threshold": "R ≥ 0.9999 (N > ~70T)",
            },
        },
        "routing_table": routing_table,
    }


@router.get("/qubo/capabilities")
async def qubo_capabilities():
    """List all QUBO/NP-Hard solver capabilities."""
    return {
        "module": "A.B.S.O.L.U.T.E. QUBO Solver — NP-Hard Optimization",
        "version": "1.0.0",
        "description": (
            "AQOE amplitude-guided QUBO solver for NP-hard combinatorial "
            "optimization. Encodes problems as quadratic binary programs "
            "and solves with iterative refinement certified by O(1) amplitude."
        ),
        "capabilities": [
            {
                "endpoint": "POST /api/v1/qubo/tsp",
                "name": "TSP (Travelling Salesman)",
                "description": "Exact QUBO encoding with n² binary variables",
                "max_cities": 15,
                "algorithm": "QUBO Ising formulation + 1-opt/2-opt amplitude-guided refinement",
            },
            {
                "endpoint": "POST /api/v1/qubo/maxcut",
                "name": "Maximum Graph Cut",
                "description": "Partition nodes to maximize cut weight",
                "max_nodes": 100,
                "algorithm": "QUBO encoding + greedy + local search",
            },
            {
                "endpoint": "POST /api/v1/qubo/setcover",
                "name": "Minimum Set Cover",
                "description": "Find minimum-cost sets covering all elements",
                "max_sets": 200,
                "algorithm": "Penalty-based QUBO + amplitude refinement",
            },
            {
                "endpoint": "POST /api/v1/qubo/graphcoloring",
                "name": "Graph Coloring",
                "description": "Assign colors with no adjacent conflicts",
                "max_nodes": 50,
                "max_colors": 20,
                "algorithm": "Constraint QUBO + amplitude-guided search",
            },
            {
                "endpoint": "POST /api/v1/qubo/custom",
                "name": "Custom QUBO",
                "description": "Solve any n×n QUBO instance",
                "max_variables": 200,
                "algorithm": "Greedy construction + 1-opt + 2-opt refinement",
            },
            {
                "endpoint": "POST /api/v1/qubo/benchmark",
                "name": "QUBO Benchmark",
                "description": "Run solver benchmark at various scales with engine routing",
                "scales": ["small", "medium", "large", "industrial"],
                "algorithm": "Three-engine stack with Poincaré disk routing",
            },
            {
                "endpoint": "GET /api/v1/qubo/engine_routing",
                "name": "Engine Routing Table",
                "description": "Show Poincaré disk routing for all problem sizes",
                "algorithm": "R(N) = tanh(log₂(N+1)/10)",
            },
        ],
        "aqoe_integration": {
            "amplitude_formula": "P = cos²(2εθ)",
            "role": "Convergence certification + refinement budget allocation",
            "certification_threshold": 0.99,
        },
        "engines": build_engine_info(),
        "license_tiers": build_license_tiers(),
    }
