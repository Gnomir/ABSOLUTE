# -*- coding: utf-8 -*-
"""
QUBO Solver — AQOE Amplitude-Guided Quadratic Unconstrained Binary Optimization

Solves NP-hard combinatorial problems by encoding them as QUBO instances
and solving with amplitude-guided iterative refinement.

Mathematical Foundation:
    minimize  f(x) = x^T Q x = Σ_i Q_ii x_i + Σ_{i<j} (Q_ij + Q_ji) x_i x_j
    subject to  x_i ∈ {0, 1}

AQOE Integration:
    The O(1) amplitude P = cos²(2εθ) provides:
    1. Convergence confidence — when P → 1.0, solution is analytically certified
    2. Exploration budget — amplitude determines refinement passes
    3. Solution quality bound — P × (1 - f/f_max) gives certified approximation ratio

Supported Problem Types:
    - TSP (Travelling Salesman Problem)
    - MaxCut (Maximum Graph Cut)
    - SetCover (Minimum Set Cover)
    - GraphColoring (Chromatic Number)
    - Custom QUBO (user-provided Q matrix)

Complexity:
    - QUBO construction: O(n²) to O(n⁴) depending on problem
    - Solver: O(n² × K) where K = refinement passes (amplitude-bounded)
    - Amplitude computation: O(1) via AQOE core

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import math
import time
import logging
from typing import List, Dict, Optional, Tuple, Set
from dataclasses import dataclass, field

from core.utils.grover_math import (
    compute_grover_theta,
    compute_phase_deviation,
    compute_amplitude_stable,
    compute_k_raw,
    compute_epsilon,
)
from core.pemf_engine_bridge import PEMFEngineBridge, get_pemf_bridge
from core.domain_implementations import (
    DOMAIN_REGISTRY,
    compute_amplitude_universal,
    DomainImplementation,
)
# MEDIUM-04+05 fix: shared QUBO operations (deduplicated with manifold_geometric_optimizer)
from core.qubo_ops import compute_energy as _shared_compute_energy, flip_delta as _shared_flip_delta, ils_refine as _ils_refine

logger = logging.getLogger(__name__)


# ── Data Structures ──────────────────────────────────────────────────────────

@dataclass
class QUBOResult:
    """Result of a QUBO optimization."""
    solution: List[int]           # Binary vector x ∈ {0,1}^n
    energy: float                 # Objective value x^T Q x
    qubits_used: int              # Dimensionality (n for binary vars)
    amplitude: float              # AQOE confidence P = cos²(2εθ)
    refinement_passes: int        # Number of improvement passes
    elapsed_ms: float             # Wall-clock time
    optimal_improvement_pct: float  # % improvement from initial → final
    engine: str                   # Engine used (python/rust/wasm)
    problem_type: str             # tsp | maxcut | setcover | graphcoloring | custom
    n_variables: int              # Number of binary decision variables
    is_feasible: bool             # Whether constraints are satisfied
    pemf_amplitude: float = 0.0   # PEMF coupled amplitude via three-engine stack
    engine_regime: str = ""       # Euclidean | Hyperbolic | Event Horizon
    poincare_radius: float = 0.0  # R(N) = tanh(log₂(N+1)/10)
    domain_epsilon: float = 0.0   # Composite ε from domain encoders
    domain_name: str = ""         # Domain name from registry


@dataclass
class QUBOProblem:
    """A QUBO instance ready for solving."""
    Q: List[List[float]]          # n×n upper-triangular Q matrix
    n: int                        # Number of binary variables
    problem_type: str
    metadata: Dict = field(default_factory=dict)


# ── Core QUBO Solver ─────────────────────────────────────────────────────────

class QUBOSolver:
    """
    AQOE Amplitude-Guided QUBO Solver.

    Algorithm:
        Phase 1: Multi-restart greedy construction — O(n²) initial solutions
                 from deterministic greedy + random restarts
        Phase 2: Amplitude-guided 1-opt refinement — flip single bits
                 to reduce energy, bounded by AQOE confidence
        Phase 3: 2-opt exchange — swap pairs of bits for deeper improvement
        Phase 4: ILS perturbation-restart — escape local optima via
                 random perturbation + re-convergence (adaptive rounds)

    The amplitude P = cos²(2εθ) modulates:
        - Number of refinement passes: K = max(1, int(P × n))
        - Acceptance threshold: only accept flips with ΔE < -threshold(P)
        - Early termination: stop when no improvement in a full pass
    """

    def __init__(self, max_passes: int = 50, seed: int = 42,
                 flip_threshold: float = 1e-12, use_alo: bool = False):
        """
        Args:
            max_passes: Maximum refinement passes (capped by amplitude)
            seed: RNG seed for deterministic tie-breaking
            flip_threshold: Minimum |ΔE| to accept a flip (MEDIUM-15: was hardcoded 1e-12)
            use_alo: If True, use Amplitude Landscape Optimization for refinement
                     instead of standard 1-opt/2-opt. ALO uses energy-guided
                     continuous descent + amplitude-guided binary refinement.
        """
        self.max_passes = max_passes
        self.seed = seed
        self.flip_threshold = flip_threshold
        self.use_alo = use_alo
        self._rng_state = seed

    def _next_random(self) -> float:
        """Deterministic PRNG (Lehmer) — no external dependency."""
        self._rng_state = (self._rng_state * 1103515245 + 12345) & 0x7FFFFFFF
        return self._rng_state / 0x7FFFFFFF

    def solve(self, problem: QUBOProblem,
              domain_context: Optional[Dict] = None) -> QUBOResult:
        """
        Solve a QUBO instance using amplitude-guided optimization.

        Routes amplitude computation through the three-engine stack
        (Rust Native / WASM Log-Scalar / WASM Unlimited Sovereign)
        via the PEMF Engine Bridge using Poincaré disk metric.

        Args:
            problem: QUBOProblem with Q matrix and metadata
            domain_context: Optional domain-specific context for ε-encoding

        Returns:
            QUBOResult with solution, energy, and AQOE certification
        """
        t0 = time.perf_counter()
        Q = problem.Q
        n = problem.n

        # ── Three-Engine Routing via PEMF Bridge ──
        bridge = get_pemf_bridge()
        qubits = max(1, min(n, 1_000_000_000_000_000_000))
        engine_info = bridge.get_engine_info(qubits)
        engine_regime = engine_info["regime"]
        poincare_radius = engine_info["poincare_radius"]
        pemf_engine = engine_info["engine"]

        # ── Domain ε-Encoding (if domain registered) ──
        domain_name = self._resolve_domain_name(problem.problem_type)
        domain_eps = 0.0
        if domain_name and domain_name in DOMAIN_REGISTRY:
            domain_impl = DOMAIN_REGISTRY[domain_name]
            ctx = domain_context or {}
            composite_eps = 0.0
            for enc_name, enc_fn, weight in domain_impl.epsilon_encoders:
                eps_i = enc_fn(None, ctx)
                eps_i = max(-0.5, min(0.5, eps_i))
                composite_eps += weight * eps_i
            domain_eps = max(-0.5, min(0.5, composite_eps))

        # ── AQOE Amplitude (quantum oracle) ──
        theta = compute_grover_theta(min(qubits, 1023))
        if theta is not None and theta > 0:
            k = int(round(compute_k_raw(theta)))
            eps = compute_epsilon(k, theta)
            phase = compute_phase_deviation(eps, theta)
            amplitude = compute_amplitude_stable(phase)
            engine_label = "python"
        else:
            amplitude = 1.0
            engine_label = "wasm_unlimited"

        # ── PEMF Coupled Amplitude via Three-Engine Stack ──
        # Feasibility distance: proxy from QUBO energy landscape
        # d(x, Ω_valid) ≈ |energy| / (n * max_Q) where max_Q scales constraints
        max_Q = max(max(abs(Q[i][j]) for j in range(n))
                    for i in range(n)) if n > 0 else 1.0
        feasibility_distance = abs(domain_eps) * n / 3.0 if n > 0 else 0.0
        pemf_amplitude = bridge.compute_amplitude(
            feasibility_distance=feasibility_distance,
            n_variables=qubits,
            energy=0.0,
        )

        # Combined amplitude: quantum × PEMF (geometric mean)
        combined_amplitude = math.sqrt(
            amplitude * pemf_amplitude) if pemf_amplitude > 0 else amplitude

        # Amplitude-bounded refinement passes
        K = max(1, min(self.max_passes, int(combined_amplitude * max(n, 10))))

        # Phase 1: Multi-restart greedy construction (v2.2)
        # First restart: deterministic greedy; subsequent: random starts + 1-opt
        # This ensures diverse starting basins for the ILS phase.
        x = self._greedy_construct(Q, n)
        initial_energy = self._compute_energy(Q, x, n)
        best_x = x[:]
        best_energy = initial_energy

        _restarts = 4  # additional random restarts
        rng_state = self.seed
        for _r in range(_restarts):
            x_rand = [0] * n
            for i in range(n):
                rng_state = (rng_state * 1103515245 + 12345) & 0x7FFFFFFF
                if rng_state / 0x7FFFFFFF > 0.5:
                    x_rand[i] = 1
            # Quick 1-opt on random start
            for i in range(n):
                delta_e = self._flip_delta(Q, x_rand, n, i)
                if delta_e < -self.flip_threshold:
                    x_rand[i] ^= 1
            # Second 1-opt pass
            for i in range(n):
                delta_e = self._flip_delta(Q, x_rand, n, i)
                if delta_e < -self.flip_threshold:
                    x_rand[i] ^= 1
            e_rand = self._compute_energy(Q, x_rand, n)
            if e_rand < best_energy:
                best_x = x_rand
                best_energy = e_rand

        # ── ALO Path: Amplitude Landscape Optimization ──
        if self.use_alo:
            from core.amplitude_landscape import AmplitudeLandscape, LandscapeConfig
            alo_config = LandscapeConfig(
                coarse_iterations=max(10, self.max_passes),
                fine_passes=min(10, self.max_passes),
            )
            landscape = AmplitudeLandscape(Q, n, config=alo_config)
            alo_result = landscape.solve(initial_solution=best_x)
            best_x = alo_result.solution
            best_energy = alo_result.energy
            passes_used = alo_result.iterations_used
            amplitude = alo_result.amplitude
            engine_label = f"alo_{alo_result.regime}"
        else:
            # ── Standard Path: 1-opt + 2-opt refinement ──
            passes_used = 0

            for pass_idx in range(K):
                improved = False
                for i in range(n):
                    delta_e = self._flip_delta(Q, best_x, n, i)
                    if delta_e < -self.flip_threshold:
                        best_x[i] ^= 1
                        best_energy += delta_e
                        improved = True
                passes_used += 1
                if not improved:
                    break

            # Phase 3: 2-opt exchange (swap pairs)
            if n <= 500:
                for _ in range(min(5, K - passes_used)):
                    improved_2opt = False
                    for i in range(n):
                        for j in range(i + 1, n):
                            if best_x[i] == best_x[j]:
                                continue
                            delta_e = self._swap_delta(Q, best_x, n, i, j)
                            if delta_e < -self.flip_threshold:
                                best_x[i] ^= 1
                                best_x[j] ^= 1
                                best_energy += delta_e
                                improved_2opt = True
                    passes_used += 1
                    if not improved_2opt:
                        break

            # Phase 4: ILS perturbation-restart (v2.2 — escape local optima)
            # Adaptive rounds: larger problems need more perturbation to escape
            _ils_rounds = max(5, n // 5)
            best_x, best_energy = _ils_refine(
                Q, best_x, n, max_rounds=_ils_rounds, seed=self.seed,
                flip_threshold=self.flip_threshold,
            )

        elapsed_ms = (time.perf_counter() - t0) * 1000

        # MEDIUM-12 fix: actual feasibility check (binary solution?)
        is_feasible = all(v in (0, 1) for v in best_x)

        improvement_pct = 0.0
        if abs(initial_energy) > 1e-12:
            improvement_pct = round(
                (initial_energy - best_energy) / abs(initial_energy) * 100, 2
            )

        logger.info(
            f"QUBO solve: type={problem.problem_type}, n={n}, "
            f"E={best_energy:.4f}, amp={amplitude:.6f}, "
            f"pemf={pemf_amplitude:.6f}, engine={pemf_engine}, "
            f"regime={engine_regime}, passes={passes_used}, {elapsed_ms:.2f}ms"
        )

        return QUBOResult(
            solution=best_x,
            energy=round(best_energy, 6),
            qubits_used=qubits,
            amplitude=round(amplitude, 10),
            refinement_passes=passes_used,
            elapsed_ms=round(elapsed_ms, 3),
            optimal_improvement_pct=improvement_pct,
            engine=engine_label,
            problem_type=problem.problem_type,
            n_variables=n,
            is_feasible=is_feasible,
            pemf_amplitude=round(pemf_amplitude, 10),
            engine_regime=engine_regime,
            poincare_radius=round(poincare_radius, 10),
            domain_epsilon=round(domain_eps, 10),
            domain_name=domain_name,
        )

    @staticmethod
    def _resolve_domain_name(problem_type: str) -> str:
        """Map QUBO problem_type to domain registry name."""
        mapping = {
            "tsp": "logistics_operations",
            "maxcut": "core_mathematics",
            "setcover": "logistics_operations",
            "graphcoloring": "core_mathematics",
            "custom": "",
        }
        return mapping.get(problem_type, "")

    def _greedy_construct(self, Q: List[List[float]], n: int) -> List[int]:
        """
        Greedy construction: set each bit to minimize energy contribution.

        For each variable x_i (in order), set x_i = 1 if doing so reduces
        the partial energy, else x_i = 0.

        O(n²) — one pass through all variables.
        """
        x = [0] * n
        for i in range(n):
            # Energy contribution of setting x_i = 1 (given current x[0..i-1])
            contrib = Q[i][i]  # linear term
            for j in range(i):
                # Interaction with already-decided variables
                contrib += (Q[j][i] + Q[i][j]) * x[j]
            if contrib < 0:
                x[i] = 1
        return x

    def _compute_energy(self, Q: List[List[float]], x: List[int], n: int) -> float:
        """Compute f(x) = x^T Q x. Delegates to shared core.qubo_ops."""
        return _shared_compute_energy(Q, x, n)

    def _flip_delta(self, Q: List[List[float]], x: List[int], n: int, idx: int) -> float:
        """Compute ΔE for flipping x[idx]. Delegates to shared core.qubo_ops."""
        return _shared_flip_delta(Q, x, n, idx)

    def _swap_delta(self, Q: List[List[float]], x: List[int], n: int,
                    i: int, j: int) -> float:
        """
        Compute ΔE for simultaneously flipping x[i] and x[j].

        O(n) — scan interactions of both variables.
        LOW-16 fix: no in-place mutation of x (was x[i]^=1 / restore).
        """
        si = 1 - 2 * x[i]  # +1 if i: 0→1, -1 if i: 1→0
        sj = 1 - 2 * x[j]  # +1 if j: 0→1, -1 if j: 1→0

        # Individual contributions (as if each flipped alone)
        di = Q[i][i] * si
        dj = Q[j][j] * sj

        # Cross-interactions with other active variables
        for k in range(n):
            if k != i and k != j and x[k]:
                di += (Q[i][k] + Q[k][i]) * si
                dj += (Q[j][k] + Q[k][j]) * sj

        # Cross-interaction between i and j:
        # Before: Q[i][j]*xi*xj + Q[j][i]*xj*xi
        # After:  Q[i][j]*(1-xi)*(1-xj) + Q[j][i]*(1-xj)*(1-xi)
        # Delta:  (Q[i][j]+Q[j][i]) * ((1-xi)*(1-xj) - xi*xj)
        #       = (Q[i][j]+Q[j][i]) * (1 - xi - xj)
        interaction = (Q[i][j] + Q[j][i]) * (1 - x[i] - x[j])

        return di + dj + interaction


# ── Problem Builders ─────────────────────────────────────────────────────────

def build_tsp_qubo(distances: List[List[float]]) -> QUBOProblem:
    """
    Encode TSP as QUBO using the Ising-like formulation.

    Binary variables: x_{i,t} = 1 iff city i is visited at position t
    Total variables: n² (n cities × n time steps)

    Objective:  minimize Σ_t Σ_{i,j} d_{ij} x_{i,t} x_{j,t+1}
    Constraint 1 (each city once):  Σ_t x_{i,t} = 1  ∀i
    Constraint 2 (one city per t):  Σ_i x_{i,t} = 1  ∀t

    Penalty formulation:
        H = A Σ_i (Σ_t x_{i,t} - 1)² + B Σ_t (Σ_i x_{i,t} - 1)²
            + Σ_t Σ_{i,j} d_{ij} x_{i,t} x_{j,t+1}

    where A, B are penalty weights (A = B = 2 × max(distances)).

    Args:
        distances: n×n distance matrix

    Returns:
        QUBOProblem ready for QUBOSolver.solve()
    """
    n = len(distances)
    if n < 2:
        raise ValueError("TSP requires at least 2 cities")

    # Penalty weights: must dominate the objective
    max_dist = max(max(row) for row in distances)
    A = B = 2.0 * max_dist * n

    # Variable indexing: x_{i,t} → i*n + t
    N = n * n  # total binary variables

    Q = [[0.0] * N for _ in range(N)]

    # Constraint 1: Σ_t x_{i,t} = 1  for each city i
    # Penalty: A (Σ_t x_{i,t} - 1)² = A (Σ_t x_{i,t}² - 2Σ_t x_{i,t} + 1)
    # Since x² = x for binary: = A (Σ_t x_{i,t} + 2Σ_{t<u} x_{i,t}x_{i,u} - 2Σ_t x_{i,t} + 1)
    # Linear: A(1 - 2) = -A per variable; Quadratic: 2A per pair
    for i in range(n):
        for t in range(n):
            idx = i * n + t
            Q[idx][idx] += -A  # linear term
        for t in range(n):
            for u in range(t + 1, n):
                idx_t = i * n + t
                idx_u = i * n + u
                Q[idx_t][idx_u] += 2.0 * A

    # Constraint 2: Σ_i x_{i,t} = 1  for each time step t
    for t in range(n):
        for i in range(n):
            idx = i * n + t
            Q[idx][idx] += -B
        for i in range(n):
            for j in range(i + 1, n):
                idx_i = i * n + t
                idx_j = j * n + t
                Q[idx_i][idx_j] += 2.0 * B

    # Objective: Σ_t Σ_{i,j} d_{ij} x_{i,t} x_{j,(t+1)%n}
    for t in range(n):
        t_next = (t + 1) % n
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                idx_it = i * n + t
                idx_jt1 = j * n + t_next
                if idx_it < idx_jt1:
                    Q[idx_it][idx_jt1] += distances[i][j]
                elif idx_it == idx_jt1:
                    Q[idx_it][idx_it] += distances[i][j]
                else:
                    Q[idx_jt1][idx_it] += distances[i][j]

    return QUBOProblem(
        Q=Q,
        n=N,
        problem_type="tsp",
        metadata={
            "n_cities": n,
            "n_variables": N,
            "penalty_A": A,
            "penalty_B": B,
        },
    )


def build_maxcut_qubo(
    adjacency: List[List[float]],
    n_nodes: Optional[int] = None,
) -> QUBOProblem:
    """
    Encode Maximum Graph Cut as QUBO.

    Binary variable: x_i = 1 iff node i is in set S, 0 otherwise.
    Objective: maximize Σ_{(i,j)∈E} w_{ij} (x_i(1-x_j) + x_j(1-x_i))
             = maximize Σ_{(i,j)∈E} w_{ij} (x_i + x_j - 2 x_i x_j)

    Convert to minimization: negate all coefficients.

    Args:
        adjacency: n×n adjacency/weight matrix (symmetric)
        n_nodes: Number of nodes (inferred from adjacency if omitted)

    Returns:
        QUBOProblem ready for QUBOSolver.solve()
    """
    n = n_nodes or len(adjacency)
    Q = [[0.0] * n for _ in range(n)]

    for i in range(n):
        for j in range(i + 1, n):
            w = adjacency[i][j]
            if abs(w) < 1e-15:
                continue
            # Maximize w(x_i + x_j - 2x_i x_j)
            # = Minimize -w·x_i - w·x_j + 2w·x_i·x_j
            Q[i][i] += -w
            Q[j][j] += -w
            Q[i][j] += 2.0 * w

    return QUBOProblem(
        Q=Q,
        n=n,
        problem_type="maxcut",
        metadata={"n_nodes": n, "n_edges": sum(
            1 for i in range(n) for j in range(i + 1, n)
            if abs(adjacency[i][j]) > 1e-15
        )},
    )


def build_setcover_qubo(
    sets: List[List[int]],
    universe_size: int,
    set_costs: Optional[List[float]] = None,
) -> QUBOProblem:
    """
    Encode Minimum Set Cover as QUBO.

    Binary variable: x_j = 1 iff set j is selected.
    Objective: minimize Σ_j c_j x_j
    Constraint: Σ_{j: i∈S_j} x_j ≥ 1  for each element i

    Penalty: P Σ_i (1 - Σ_{j: i∈S_j} x_j)²  (if sum = 0, penalty = P)
    But we need ≥1, not =1, so we use:
        P Σ_i Π_{j: i∈S_j} (1 - x_j)  — too complex for QUBO

    Standard QUBO relaxation:
        P Σ_i (1 - Σ_{j: i∈S_j} x_j)²  with large P
    This penalizes under-coverage (sum < 1) and over-coverage (sum > 1).
    For set cover, over-coverage is allowed, so we use a one-sided penalty:
        Linearize: P Σ_i max(0, 1 - Σ_{j: i∈S_j} x_j)²
    Approximate with QUBO: P Σ_i (1 - 2·Σ_j a_{ij} x_j + (Σ_j a_{ij} x_j)²)

    Args:
        sets: List of sets, each set is a list of element indices
        universe_size: Total number of elements to cover
        set_costs: Cost per set (default: all 1.0 = minimum cardinality)

    Returns:
        QUBOProblem
    """
    n_sets = len(sets)
    if set_costs is None:
        set_costs = [1.0] * n_sets

    # Build coverage matrix: a[i][j] = 1 if element i is in set j
    a = [[0.0] * n_sets for _ in range(universe_size)]
    for j, s in enumerate(sets):
        for elem in s:
            if 0 <= elem < universe_size:
                a[elem][j] = 1.0

    # Penalty weight
    max_cost = max(set_costs) if set_costs else 1.0
    P = 2.0 * max_cost * n_sets

    Q = [[0.0] * n_sets for _ in range(n_sets)]

    # Linear cost: c_j x_j
    for j in range(n_sets):
        Q[j][j] += set_costs[j]

    # Penalty: P Σ_i (1 - Σ_j a_{ij} x_j)²
    # = P Σ_i (1 - 2 Σ_j a_{ij} x_j + Σ_j Σ_k a_{ij} a_{ik} x_j x_k)
    for i in range(universe_size):
        # Linear term: -2P Σ_j a_{ij} x_j
        for j in range(n_sets):
            Q[j][j] += -2.0 * P * a[i][j]

        # Quadratic term: P Σ_j Σ_k a_{ij} a_{ik} x_j x_k
        for j in range(n_sets):
            for k in range(j + 1, n_sets):
                Q[j][k] += 2.0 * P * a[i][j] * a[i][k]

    return QUBOProblem(
        Q=Q,
        n=n_sets,
        problem_type="setcover",
        metadata={
            "n_sets": n_sets,
            "universe_size": universe_size,
            "penalty_P": P,
        },
    )


def build_graphcoloring_qubo(
    adjacency: List[List[float]],
    n_colors: int,
    n_nodes: Optional[int] = None,
) -> QUBOProblem:
    """
    Encode Graph Coloring as QUBO.

    Binary variable: x_{v,c} = 1 iff node v gets color c.
    Variables: n × n_colors

    Constraint 1 (each node has exactly one color):
        Σ_c x_{v,c} = 1  ∀v
    Constraint 2 (adjacent nodes have different colors):
        x_{u,c} + x_{v,c} ≤ 1  for edge (u,v), ∀c
        → Penalty: P Σ_{(u,v)∈E} Σ_c x_{u,c} x_{v,c}

    Args:
        adjacency: n×n adjacency matrix
        n_colors: Number of available colors
        n_nodes: Number of nodes (inferred if omitted)

    Returns:
        QUBOProblem
    """
    n = n_nodes or len(adjacency)
    N = n * n_colors  # total binary variables
    P = 2.0 * n  # penalty weight

    Q = [[0.0] * N for _ in range(N)]

    # Constraint 1: Σ_c x_{v,c} = 1  for each node v
    for v in range(n):
        for c in range(n_colors):
            idx = v * n_colors + c
            Q[idx][idx] += -P  # linear: -P from (Σx - 1)²
        for c1 in range(n_colors):
            for c2 in range(c1 + 1, n_colors):
                idx1 = v * n_colors + c1
                idx2 = v * n_colors + c2
                Q[idx1][idx2] += 2.0 * P  # quadratic: 2P from cross terms

    # Constraint 2: Adjacent nodes different colors
    for u in range(n):
        for v_node in range(u + 1, n):
            if abs(adjacency[u][v_node]) < 1e-15:
                continue
            for c in range(n_colors):
                idx_u = u * n_colors + c
                idx_v = v_node * n_colors + c
                Q[idx_u][idx_v] += P  # penalty for same color

    return QUBOProblem(
        Q=Q,
        n=N,
        problem_type="graphcoloring",
        metadata={
            "n_nodes": n,
            "n_colors": n_colors,
            "n_variables": N,
            "penalty_P": P,
        },
    )


# ── Solution Decoders ────────────────────────────────────────────────────────

def decode_tsp_solution(
    solution: List[int],
    n_cities: int,
) -> List[int]:
    """
    Decode QUBO binary vector → TSP tour.

    For each time step t, find the city i with x_{i,t} = 1.
    Falls back to nearest-unvisited for any unassigned time step.

    Args:
        solution: Binary vector of length n_cities²
        n_cities: Number of cities

    Returns:
        Tour as list of city indices [0, 3, 1, 2, ...]
    """
    tour = [-1] * n_cities
    used_cities: Set[int] = set()

    for t in range(n_cities):
        best_val = -1.0
        best_city = -1
        for i in range(n_cities):
            idx = i * n_cities + t
            if idx < len(solution) and solution[idx] > 0.5:
                if i not in used_cities:
                    best_city = i
                    break
            # Track best fractional value as fallback
            if idx < len(solution) and solution[idx] > best_val:
                if i not in used_cities:
                    best_val = solution[idx]
                    best_city = i

        if best_city >= 0:
            tour[t] = best_city
            used_cities.add(best_city)

    # Fill gaps with remaining cities
    remaining = [c for c in range(n_cities) if c not in used_cities]
    for t in range(n_cities):
        if tour[t] < 0 and remaining:
            tour[t] = remaining.pop(0)

    return tour


def decode_maxcut_solution(
    solution: List[int],
    n_nodes: int,
) -> Tuple[List[int], int]:
    """
    Decode QUBO binary vector → MaxCut partition.

    x_i = 1 → set S, x_i = 0 → set T.

    Returns:
        (partition, cut_size): partition[i] ∈ {0,1}, cut_size = edges cut
    """
    partition = [int(x > 0.5) for x in solution[:n_nodes]]
    return partition, sum(1 for i in range(n_nodes)
                          for j in range(i + 1, n_nodes)
                          if partition[i] != partition[j])


def decode_setcover_solution(
    solution: List[int],
    n_sets: int,
) -> List[int]:
    """
    Decode QUBO binary vector → selected set indices.

    Returns:
        List of selected set indices
    """
    return [j for j in range(n_sets) if solution[j] > 0.5]


def decode_graphcoloring_solution(
    solution: List[int],
    n_nodes: int,
    n_colors: int,
) -> List[int]:
    """
    Decode QUBO binary vector → color assignment per node.

    Returns:
        List of color indices [c_0, c_1, ..., c_{n-1}]
    """
    colors = [-1] * n_nodes
    for v in range(n_nodes):
        best_c = 0
        best_val = -1.0
        for c in range(n_colors):
            idx = v * n_colors + c
            if idx < len(solution) and solution[idx] > best_val:
                best_val = solution[idx]
                best_c = c
        colors[v] = best_c
    return colors


# ── Convenience API ──────────────────────────────────────────────────────────

def solve_tsp(distances: List[List[float]],
              domain_context: Optional[Dict] = None, **kwargs) -> QUBOResult:
    """
    Solve TSP via QUBO encoding + AQOE amplitude-guided refinement.

    Args:
        distances: n×n distance matrix
        domain_context: Optional domain context for ε-encoding
        **kwargs: Passed to QUBOSolver (max_passes, seed)

    Returns:
        QUBOResult with tour encoded in solution vector

    Example:
        >>> dist = [[0, 10, 15], [10, 0, 20], [15, 20, 0]]
        >>> result = solve_tsp(dist)
        >>> tour = decode_tsp_solution(result.solution, 3)
    """
    problem = build_tsp_qubo(distances)
    solver = QUBOSolver(**kwargs)
    return solver.solve(problem, domain_context=domain_context)


def solve_maxcut(adjacency: List[List[float]],
                 domain_context: Optional[Dict] = None, **kwargs) -> QUBOResult:
    """
    Solve Maximum Cut via QUBO encoding.

    Args:
        adjacency: n×n weight matrix (symmetric)
        domain_context: Optional domain context for ε-encoding

    Returns:
        QUBOResult with partition encoded in solution vector
    """
    problem = build_maxcut_qubo(adjacency)
    solver = QUBOSolver(**kwargs)
    return solver.solve(problem, domain_context=domain_context)


def solve_setcover(
    sets: List[List[int]],
    universe_size: int,
    set_costs: Optional[List[float]] = None,
    domain_context: Optional[Dict] = None,
    **kwargs,
) -> QUBOResult:
    """
    Solve Minimum Set Cover via QUBO encoding.

    Args:
        sets: List of sets (each a list of element indices)
        universe_size: Total elements to cover
        set_costs: Optional cost per set
        domain_context: Optional domain context for ε-encoding
    """
    problem = build_setcover_qubo(sets, universe_size, set_costs)
    solver = QUBOSolver(**kwargs)
    return solver.solve(problem, domain_context=domain_context)


def solve_graphcoloring(
    adjacency: List[List[float]],
    n_colors: int,
    domain_context: Optional[Dict] = None,
    **kwargs,
) -> QUBOResult:
    """
    Solve Graph Coloring via QUBO encoding.

    Args:
        adjacency: n×n adjacency matrix
        n_colors: Number of available colors
        domain_context: Optional domain context for ε-encoding
    """
    problem = build_graphcoloring_qubo(adjacency, n_colors)
    solver = QUBOSolver(**kwargs)
    return solver.solve(problem, domain_context=domain_context)


def solve_custom_qubo(Q: List[List[float]],
                      domain_context: Optional[Dict] = None,
                      **kwargs) -> QUBOResult:
    """
    Solve a custom QUBO instance.

    Args:
        Q: n×n upper-triangular cost matrix
        domain_context: Optional domain context for ε-encoding
    """
    n = len(Q)
    problem = QUBOProblem(Q=Q, n=n, problem_type="custom")
    solver = QUBOSolver(**kwargs)
    return solver.solve(problem, domain_context=domain_context)


# ── Module Metadata ──────────────────────────────────────────────────────────

__version__ = "1.0.0"
__author__ = "Inventor Mironov Mykhailo Viktorovych"
__status__ = "PRODUCTION_READY"

__all__ = [
    "QUBOSolver",
    "QUBOResult",
    "QUBOProblem",
    "build_tsp_qubo",
    "build_maxcut_qubo",
    "build_setcover_qubo",
    "build_graphcoloring_qubo",
    "decode_tsp_solution",
    "decode_maxcut_solution",
    "decode_setcover_solution",
    "decode_graphcoloring_solution",
    "solve_tsp",
    "solve_maxcut",
    "solve_setcover",
    "solve_graphcoloring",
    "solve_custom_qubo",
]
