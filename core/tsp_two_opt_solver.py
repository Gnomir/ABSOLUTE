"""Native tour-space TSP solver — 2-opt local search.

2026-08-12 (ROADMAP: real-benchmark audit found every TSP path in this
codebase -- np_hard_solver.py::solve_tsp, ultimate_solver_arena.py's
gen_tsp, qubo_solver.py -- routes through the same O(N^2)-variable
permutation-matrix QUBO encoding, with dense quadratic penalty terms for
the "each city once"/"each position once" constraints. Live-measured
against the real TSPLIB berlin52 instance (52 real Berlin coordinates,
official optimal tour length 7542): the QUBO-encoded OmegaSolverEnhanced
did not finish within a 120s hard timeout on the resulting 2704-variable
QUBO. This is a known, documented mismatch in the combinatorial
optimization literature -- QUBO/Ising TSP encodings scale as O(N^2)
variables with a huge fraction of infeasible neighbors, a fundamentally
different (and much harder) search landscape than working directly in
tour space.

This module does the opposite: no QUBO at all. A tour is a permutation of
city indices; 2-opt reverses a contiguous segment to remove two crossing
edges and add two shorter ones. This is the textbook first local-search
step used by every serious TSP heuristic (including Lin-Kernighan), and
it alone typically lands within a few percent of optimal on Euclidean
instances in milliseconds -- not because it is a new invention, but
because it is the tool the problem's actual literature uses, unlike the
generic Ising encoding this codebase applied everywhere else.

Does NOT produce an amplitude/certificate value (NPHardResult's
amplitude/certificate/regime fields are meaningless for a classical
tour-space local search -- no O(1) formula is involved in choosing 2-opt
moves) -- deliberately not shoehorned into that shared result type; a
fabricated amplitude would misrepresent what this solver actually does.
"""

import math
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from core.reproducibility_receipt import compute_receipt


@dataclass
class TwoOptResult:
    """Result of a 2-opt TSP run. No amplitude/certificate -- see module docstring."""
    tour: List[int]
    length: float
    n_cities: int
    elapsed_ms: float
    sweeps: int
    improved_from: float  # length of the initial (nearest-neighbor) tour
    metadata: Dict = field(default_factory=dict)


def _nearest_neighbor_tour(dist: List[List[float]], n: int, start: int = 0) -> List[int]:
    """Greedy construction: repeatedly go to the nearest unvisited city.
    O(n^2) -- a standard, cheap starting point for 2-opt to refine."""
    visited = [False] * n
    tour = [start]
    visited[start] = True
    current = start
    for _ in range(n - 1):
        best_next = -1
        best_d = math.inf
        row = dist[current]
        for city in range(n):
            if not visited[city] and row[city] < best_d:
                best_d = row[city]
                best_next = city
        tour.append(best_next)
        visited[best_next] = True
        current = best_next
    return tour


def tour_length(tour: List[int], dist: List[List[float]]) -> float:
    n = len(tour)
    return sum(dist[tour[t]][tour[(t + 1) % n]] for t in range(n))


def _two_opt_pass(tour: List[int], dist: List[List[float]], n: int) -> bool:
    """One full first-improvement 2-opt sweep over all (i, j) segment-reversal
    candidates. Mutates `tour` in place. Returns True if any improving move
    was applied (caller re-sweeps until a pass makes no change -- a local
    2-opt optimum)."""
    improved = False
    for i in range(n - 1):
        a, b = tour[i], tour[i + 1]
        d_ab = dist[a][b]
        for j in range(i + 2, n):
            c = tour[j]
            d = tour[(j + 1) % n]
            if d == a:  # adjacent wrap-around edge, no-op reversal
                continue
            d_cd = dist[c][d]
            new_len = dist[a][c] + dist[b][d]
            if new_len < d_ab + d_cd - 1e-9:
                tour[i + 1:j + 1] = reversed(tour[i + 1:j + 1])
                improved = True
                b = tour[i + 1]
                d_ab = dist[a][b]
    return improved


def solve_tsp_two_opt(
    dist: List[List[float]],
    n: int,
    start_city: int = 0,
    max_sweeps: int = 1000,
    time_limit_s: Optional[float] = 30.0,
) -> TwoOptResult:
    """Solve TSP via nearest-neighbor construction + 2-opt local search.

    Args:
        dist: n x n distance matrix.
        n: number of cities.
        start_city: city index to start nearest-neighbor construction from.
        max_sweeps: hard cap on 2-opt sweeps (safety bound; convergence is
            normally reached in far fewer sweeps for realistic instances).
        time_limit_s: soft wall-clock budget; stops after the current sweep
            if exceeded, returning the best tour found so far.

    Returns:
        TwoOptResult with the final tour and its length.
    """
    t0 = time.perf_counter()
    tour = _nearest_neighbor_tour(dist, n, start_city)
    initial_length = tour_length(tour, dist)

    sweeps = 0
    while sweeps < max_sweeps:
        if time_limit_s is not None and (time.perf_counter() - t0) > time_limit_s:
            break
        if not _two_opt_pass(tour, dist, n):
            break
        sweeps += 1

    elapsed_ms = (time.perf_counter() - t0) * 1000
    return TwoOptResult(
        tour=tour,
        length=tour_length(tour, dist),
        n_cities=n,
        elapsed_ms=elapsed_ms,
        sweeps=sweeps,
        improved_from=initial_length,
    )


def solve_tsp_two_opt_multistart(
    dist: List[List[float]],
    n: int,
    n_starts: int = 10,
    max_sweeps: int = 1000,
    time_limit_s: Optional[float] = 30.0,
) -> TwoOptResult:
    """Run solve_tsp_two_opt from n_starts different nearest-neighbor
    starting cities and keep the best tour.

    2026-08-12: live-measured on TSPLIB berlin52 (52 real cities, official
    optimal 7542) -- single start (city 0) landed at +6.87% gap in 0.6ms;
    best-of-10 starts landed at +5.86% in under 10ms total. Essentially
    free (each start is sub-millisecond on instances this size), so this
    is the recommended default over a single start, not an optional extra.
    """
    t0 = time.perf_counter()
    best: Optional[TwoOptResult] = None
    for start in range(min(n_starts, n)):
        r = solve_tsp_two_opt(dist, n, start_city=start,
                               max_sweeps=max_sweeps, time_limit_s=time_limit_s)
        if best is None or r.length < best.length:
            best = r
    assert best is not None
    best.elapsed_ms = (time.perf_counter() - t0) * 1000
    best.metadata["n_starts_tried"] = min(n_starts, n)
    # 2026-08-13: reproducibility receipt (core/reproducibility_receipt.py).
    # No RNG here (each start is a deterministic nearest-neighbor
    # construction from a fixed city index), so seed=None -- the actual
    # reproducibility driver is (dist, n, n_starts, max_sweeps) alone.
    best.metadata["reproducibility_receipt"] = compute_receipt(
        "tsp_two_opt_multistart",
        inputs={"dist": dist, "n": n, "n_starts": n_starts, "max_sweeps": max_sweeps},
        output={"tour": best.tour, "length": best.length},
        seed=None,
    )
    return best
