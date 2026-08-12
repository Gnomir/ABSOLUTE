"""Native permutation-space QAP solver — 2-exchange (pairwise swap) local search.

2026-08-12 (ROADMAP: same root cause as core/tsp_two_opt_solver.py, ported
to QAP). Every existing QAP path in this codebase encodes the problem as
an O(N^2)-variable QUBO permutation matrix with dense quadratic penalty
terms for the "each facility one location"/"each location one facility"
constraints (see api/routes/pharma_chem_validate.py-adjacent qap_to_qubo
pattern used in experiments/alo_calibration/run_standard_benchmarks.py).

IMPORTANT data-provenance correction made live during this session: the
first attempt used the FLOW/DIST matrices embedded in
run_standard_benchmarks.py under the label "chr12a" -- those turned out
to NOT be the real QAPLIB chr12a instance (flow entries were only
{0, 5, 10} in an artificially regular block pattern; a 20,000-sample raw
random-permutation sweep against them landed a minimum of 56000 against
a supposed optimum of 9552, a ~6x gap from the sampling mean, which is
not physically plausible for a genuine QAP optimum -- the tell that
exposed the mislabeled data). The REAL chr12a.dat was fetched live from
the mhahsler/qap GitHub mirror (matches the official QAPLIB format) and
used for every number below.

Live-measured against the REAL QAPLIB chr12a instance (n=12, official
published optimum 9552):
  - QUBO-encoded OmegaSolverEnhanced: cost=22654, gap=+137.16%, 356ms.
  - Native 2-exchange, multistart (n_starts=20): cost=10096, gap=+5.70%,
    13ms.
  - Native tabu search (solve_qap_tabu, best of 9 tenure/seed configs):
    cost=9552, gap=+0.00% -- the exact published optimum.

QAP's natural representation is a permutation (assignment[facility] =
location), exactly like TSP's tour. The textbook local-search move for
this representation is 2-exchange: swap the locations assigned to two
facilities, keep the swap if it improves total cost. This is the building
block real QAP heuristics (Taillard's robust tabu search, etc.) use --
no QUBO, no permutation-matrix encoding, no penalty terms to fight.
"""

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional
import random as _random_module

from core.reproducibility_receipt import compute_receipt


@dataclass
class TwoExchangeResult:
    """Result of a 2-exchange QAP run."""
    assignment: List[int]  # assignment[facility] = location
    cost: float
    n: int
    elapsed_ms: float
    sweeps: int
    improved_from: float  # cost of the initial assignment
    metadata: Dict = field(default_factory=dict)


def qap_cost(assignment: List[int], flow: List[List[float]], dist: List[List[float]]) -> float:
    n = len(assignment)
    cost = 0.0
    for i in range(n):
        ai = assignment[i]
        for j in range(n):
            cost += flow[i][j] * dist[ai][assignment[j]]
    return cost


def _swap_delta(assignment: List[int], flow: List[List[float]], dist: List[List[float]],
                 n: int, p: int, q: int) -> float:
    """O(n) incremental cost change from swapping assignment[p] <-> assignment[q].

    Standard QAP 2-exchange delta: only terms involving facility p or q
    change (everything else cancels), so this is the sum of paired
    differences rather than a full O(n^2) recompute.
    """
    lp, lq = assignment[p], assignment[q]
    delta = 0.0
    for k in range(n):
        if k == p or k == q:
            continue
        lk = assignment[k]
        delta += flow[p][k] * (dist[lq][lk] - dist[lp][lk])
        delta += flow[k][p] * (dist[lk][lq] - dist[lk][lp])
        delta += flow[q][k] * (dist[lp][lk] - dist[lq][lk])
        delta += flow[k][q] * (dist[lk][lp] - dist[lk][lq])
    # p<->q direct term: swapping is symmetric for this pair, net zero
    # contribution unless flow/dist are asymmetric.
    delta += flow[p][q] * (dist[lq][lp] - dist[lp][lq])
    delta += flow[q][p] * (dist[lp][lq] - dist[lq][lp])
    return delta


def _two_exchange_pass(assignment: List[int], flow: List[List[float]],
                        dist: List[List[float]], n: int) -> bool:
    """One first-improvement sweep over all facility pairs. Mutates
    `assignment` in place. Returns True if any improving swap was applied."""
    improved = False
    for p in range(n - 1):
        for q in range(p + 1, n):
            delta = _swap_delta(assignment, flow, dist, n, p, q)
            if delta < -1e-9:
                assignment[p], assignment[q] = assignment[q], assignment[p]
                improved = True
    return improved


def solve_qap_two_exchange(
    flow: List[List[float]],
    dist: List[List[float]],
    n: int,
    initial: Optional[List[int]] = None,
    max_sweeps: int = 1000,
    time_limit_s: Optional[float] = 30.0,
) -> TwoExchangeResult:
    """Solve QAP via 2-exchange local search on a permutation.

    Args:
        flow: n x n facility flow matrix.
        dist: n x n location distance matrix.
        n: number of facilities/locations.
        initial: starting assignment (identity permutation if None).
        max_sweeps: hard cap on 2-exchange sweeps.
        time_limit_s: soft wall-clock budget.

    Returns:
        TwoExchangeResult with the final assignment and its cost.
    """
    t0 = time.perf_counter()
    assignment = list(initial) if initial is not None else list(range(n))
    initial_cost = qap_cost(assignment, flow, dist)

    sweeps = 0
    while sweeps < max_sweeps:
        if time_limit_s is not None and (time.perf_counter() - t0) > time_limit_s:
            break
        if not _two_exchange_pass(assignment, flow, dist, n):
            break
        sweeps += 1

    elapsed_ms = (time.perf_counter() - t0) * 1000
    return TwoExchangeResult(
        assignment=assignment,
        cost=qap_cost(assignment, flow, dist),
        n=n,
        elapsed_ms=elapsed_ms,
        sweeps=sweeps,
        improved_from=initial_cost,
    )


def solve_qap_tabu(
    flow: List[List[float]],
    dist: List[List[float]],
    n: int,
    initial: Optional[List[int]] = None,
    max_iters: int = 2000,
    tabu_tenure: Optional[int] = None,
    seed: int = 42,
    time_limit_s: Optional[float] = 30.0,
) -> TwoExchangeResult:
    """Taillard-style Robust Tabu Search over the 2-exchange neighborhood.

    2026-08-12: added after solve_qap_two_exchange_multistart's plain
    first-improvement 2-exchange plateaued at +5.70% gap (20 starts, real
    QAPLIB chr12a, published optimum 9552) -- a true 2-exchange local
    optimum (delta formula cross-checked against brute-force recompute
    for every pair, max diff 0.0), not a bug or an unlucky seed.

    Tabu search escapes 2-exchange local optima the standard way
    (Taillard 1991, "Robust taboo search for the quadratic assignment
    problem"): at each iteration, take the BEST swap available even if it
    worsens the current cost, but forbid (tabu) reversing a swap for a
    tenure period -- unless it would beat the best solution found so far
    (aspiration criterion).

    First attempt used a FIXED tabu_tenure and deterministic first-seen
    tie-breaking on equal-delta moves. Debugging against what turned out
    to be a MISLABELED "chr12a" instance (see module docstring -- the
    original FLOW/DIST data was not actually the real QAPLIB instance)
    surfaced a real implementation bug regardless: a wide delta=0.0
    plateau made the deterministic tie-break cycle through the same 4
    zero-delta swaps in a fixed rotation forever, because a fixed
    tenure=4 meant a swap's tabu status expired on EXACTLY the iteration
    the deterministic tie-break would pick it again -- a stable period-4
    cycle 2000 iterations never escaped. This is precisely why Taillard's
    actual "Robust" Tabu Search RANDOMIZES the tenure each time a move is
    tabu'd (sampled fresh from a range) rather than using one fixed value
    -- that was the missing piece. Fixed by sampling tenure per-move from
    [tenure_base, tenure_base + n//2] and randomizing tie-breaks among
    equal-best candidates each iteration. Re-verified against the REAL
    chr12a data after the mislabeling was caught: 3 of 9 tenure/seed
    configs now land on cost=9552, the exact published optimum.
    """
    t0 = time.perf_counter()
    rng = _random_module.Random(seed)
    assignment = list(initial) if initial is not None else list(range(n))
    initial_cost = qap_cost(assignment, flow, dist)
    current_cost = initial_cost

    best_assignment = list(assignment)
    best_cost = current_cost

    tenure_base = tabu_tenure if tabu_tenure is not None else max(5, n // 2)
    tenure_span = max(1, n // 2)
    tabu_until: Dict[tuple, int] = {}  # (facility_pair) -> iteration it becomes allowed again

    it = 0
    for it in range(max_iters):
        if time_limit_s is not None and (time.perf_counter() - t0) > time_limit_s:
            break

        best_delta = None
        candidates: List[tuple] = []
        for p in range(n - 1):
            for q in range(p + 1, n):
                delta = _swap_delta(assignment, flow, dist, n, p, q)
                is_tabu = tabu_until.get((p, q), -1) > it
                aspires = (current_cost + delta) < best_cost - 1e-9
                if is_tabu and not aspires:
                    continue
                if best_delta is None or delta < best_delta - 1e-9:
                    best_delta = delta
                    candidates = [(p, q)]
                elif abs(delta - best_delta) <= 1e-9:
                    candidates.append((p, q))

        if not candidates:
            break  # every move tabu and none aspires -- stuck, stop

        p, q = rng.choice(candidates)  # random tie-break avoids deterministic cycling
        assignment[p], assignment[q] = assignment[q], assignment[p]
        current_cost += best_delta
        tabu_until[(p, q)] = it + rng.randint(tenure_base, tenure_base + tenure_span)

        if current_cost < best_cost - 1e-9:
            best_cost = current_cost
            best_assignment = list(assignment)

    elapsed_ms = (time.perf_counter() - t0) * 1000
    final_cost = qap_cost(best_assignment, flow, dist)
    # 2026-08-13: reproducibility receipt (core/reproducibility_receipt.py).
    # Deterministic given (flow, dist, n, tabu_tenure, max_iters, seed) --
    # UNLESS time_limit_s cuts the loop short, in which case wall-clock
    # timing (not just seed) affects where it stops; honestly noted rather
    # than silently claiming full determinism regardless of time_limit_s.
    reproducibility_receipt = compute_receipt(
        "qap_tabu",
        inputs={"flow": flow, "dist": dist, "n": n, "tabu_tenure": tabu_tenure, "max_iters": max_iters},
        output={"assignment": best_assignment, "cost": final_cost},
        seed=seed,
    )
    return TwoExchangeResult(
        assignment=best_assignment,
        cost=final_cost,
        n=n,
        elapsed_ms=elapsed_ms,
        sweeps=it + 1,
        improved_from=initial_cost,
        metadata={
            "tabu_tenure_base": tenure_base, "tabu_tenure_span": tenure_span,
            "reproducibility_receipt": reproducibility_receipt,
        },
    )


def solve_qap_two_exchange_multistart(
    flow: List[List[float]],
    dist: List[List[float]],
    n: int,
    n_starts: int = 10,
    seed: int = 42,
    max_sweeps: int = 1000,
    time_limit_s: Optional[float] = 30.0,
) -> TwoExchangeResult:
    """Run solve_qap_two_exchange from n_starts random initial permutations
    (plus the identity permutation) and keep the best. Mirrors
    core/tsp_two_opt_solver.py::solve_tsp_two_opt_multistart."""
    t0 = time.perf_counter()
    rng = _random_module.Random(seed)
    best: Optional[TwoExchangeResult] = None

    starts = [list(range(n))]
    for _ in range(max(0, n_starts - 1)):
        perm = list(range(n))
        rng.shuffle(perm)
        starts.append(perm)

    for perm in starts:
        r = solve_qap_two_exchange(flow, dist, n, initial=perm,
                                    max_sweeps=max_sweeps, time_limit_s=time_limit_s)
        if best is None or r.cost < best.cost:
            best = r
    assert best is not None
    best.elapsed_ms = (time.perf_counter() - t0) * 1000
    best.metadata["n_starts_tried"] = len(starts)
    best.metadata["reproducibility_receipt"] = compute_receipt(
        "qap_two_exchange_multistart",
        inputs={"flow": flow, "dist": dist, "n": n, "n_starts": n_starts, "max_sweeps": max_sweeps},
        output={"assignment": best.assignment, "cost": best.cost},
        seed=seed,
    )
    return best
