# -*- coding: utf-8 -*-
"""
Cardinality Swap Solver — Feasible-Manifold Search for Exact-K Selection QUBOs

Motivation (found via penalty-gap stress testing, session 221):
  Every cardinality-constrained problem in the arsenal (Portfolio selection,
  budgeted Network Design, "select exactly K" Knapsack variants) is encoded
  as a QUBO with a big-M penalty term P·(Σx_i − K)². For any FEASIBLE vector
  (Σx_i = K exactly), this penalty term evaluates to EXACTLY ZERO — it only
  activates to punish infeasible states. That is correct in theory, but the
  9-solver arsenal (core/omega_solver.py, core/qubo_solver.py, ...) explores
  the FULL {0,1}^n space with single-bit flips. A huge P builds a steep
  energy "moat" around the feasible manifold {x : Σx_i = K}: once a solver's
  local search stumbles onto ANY feasible point, every single-bit flip
  looks catastrophic (it must leave the manifold), so the search freezes at
  the first feasible point reached by construction/greedy — not the best
  one. Empirically (experiments/alo_calibration/penalty_stress_arena.py,
  Stress A) this produces a real economic gap: on a Portfolio n=100/K=15
  instance, reported returns across the 9 solvers ranged from 1.339 to
  1.671 (≈20% of achievable alpha) despite every solution being equally
  "feasible" and penalty-legal.

Fix: never leave the feasible manifold in the first place. This solver only
performs 2-swap moves (remove one currently-selected variable, add one
currently-unselected variable) which preserve Σx_i = K by construction.
Because the penalty term is provably zero on both sides of every such
swap (K is unchanged), the swap ΔE computed from the SAME penalized Q
matrix used elsewhere in the codebase is mathematically identical to the
ΔE of the true (unpenalized) business objective — no separate "clean"
objective needs to be supplied.

Guarantees (vs. the penalty-based solvers):
  - is_feasible is ALWAYS True — a structural guarantee, not a post-hoc
    measurement. There is no possibility of returning Σx_i != K.
  - No penalty-magnitude tuning is required or even consulted by the
    search itself (P only matters for the *diagonal offset*, which cancels
    out of every swap delta) — eliminates an entire class of "penalty too
    weak / too strong" tuning failures for this problem family.
  - Simulated-annealing swap acceptance escapes the single-basin trap that
    greedy 1-opt/2-opt local search falls into once it reaches ANY
    feasible point (see EMPIRICAL_SOLVER_STUDY discussion of stagnation).

Scope: applies to any QUBO with an EXACT cardinality constraint Σx_i = K.
Does not apply to inequality (≤ K) or multi-constraint problems (e.g.
Network Design's budget + per-node degree, which is not a pure
cardinality constraint) — those need the more general Augmented-Lagrangian
treatment, out of scope for this module.

Parallelism (added 2026-07-30, session 222): restarts are independent
(each draws its own random feasible start), so they are embarrassingly
parallel across PROCESSES — measured 4.65x wall-clock speedup on 12
logical cores (Portfolio n=300/K=40, 120 restarts x 15000 SA rounds:
33.3s sequential -> 7.2s parallel) with no energy-quality loss. This is
genuinely different from core/omega_ultimate.py's ThreadPoolExecutor
ensemble, which was measured the SAME session to give ZERO speedup
(0.95x, i.e. slightly slower) for its 3 concurrent solver calls: pure
Python CPU-bound code never releases the GIL, so Python *threads* cannot
run pure-Python work in parallel no matter how many cores exist — only
separate *processes* (this module) or code that releases the GIL (numpy,
native extensions) actually parallelizes. Pass n_workers>1 to use
multiprocessing; n_workers=1 (default) preserves the original
single-process behavior exactly, byte-for-byte.

Author: ORACLE — Projection Optimization Theory
Date: 2026-07-30
"""

import random
import time
import multiprocessing as mp
from dataclasses import dataclass
from typing import List, Optional, Tuple

from core.qubo_ops import compute_energy as _compute_energy


@dataclass
class CardinalitySwapResult:
    """Result of a cardinality-constrained swap search."""
    solution: List[int]
    energy: float
    amplitude: float          # always 1.0 — feasibility is structural, not probabilistic
    elapsed_ms: float
    iterations: int
    is_feasible: bool         # always True in practice; kept explicit as a contract check
    k_selected: int
    restarts_used: int


class CardinalitySwapSolver:
    """
    Multi-restart simulated-annealing swap search restricted to the
    feasible manifold Σx_i = K.

    Algorithm:
        For each restart:
            1. Draw a uniformly random feasible start (exactly K bits set).
            2. Repeat sa_rounds times: pick a random selected variable i and
               a random unselected variable j, compute the swap ΔE (O(n)),
               accept if ΔE < 0 or with Metropolis probability exp(-ΔE/T).
               Track the best-ever feasible state seen.
            3. Cool the temperature geometrically.
        Return the best feasible state found across all restarts.

    Every intermediate and final state has EXACTLY K bits set — there is no
    feasibility repair step because there is nothing to repair.

    After all restarts, a deterministic greedy best-improvement polish
    (2026-08-19) runs once on the overall best result -- see _greedy_polish
    and docs/solvers/CARDINALITY_SWAP_SOLVER_CONVERGENCE_FIX_2026-08-19.md.
    """

    # Bounds the greedy polish's cost independent of n -- see _greedy_polish.
    _POLISH_OUT_SAMPLE_CAP = 300
    _POLISH_MAX_SWEEPS_MULTIPLIER = 4

    def __init__(self, n_restarts: int = 10, sa_rounds: int = 400,
                 initial_temp: float = 1.0, cooling: float = 0.97, seed: int = 42,
                 n_workers: int = 1):
        self.n_restarts = n_restarts
        self.sa_rounds = sa_rounds
        self.initial_temp = initial_temp
        self.cooling = cooling
        self.seed = seed
        self.n_workers = max(1, n_workers)

    def solve(self, Q: List[List[float]], n: int, k_select: int) -> CardinalitySwapResult:
        if not (0 <= k_select <= n):
            raise ValueError(f"k_select={k_select} out of range for n={n}")
        if self.n_workers <= 1:
            return self._solve_sequential(Q, n, k_select, self.seed, self.n_restarts)
        return self._solve_parallel(Q, n, k_select)

    def _solve_parallel(self, Q: List[List[float]], n: int, k_select: int) -> CardinalitySwapResult:
        """Distribute independent restarts across OS processes (real parallelism —
        see module docstring for why processes, not threads, are required here)."""
        t0 = time.perf_counter()
        n_workers = min(self.n_workers, max(1, self.n_restarts))
        base, rem = divmod(self.n_restarts, n_workers)
        per_worker = [base + (1 if i < rem else 0) for i in range(n_workers)]

        tasks = [
            (Q, n, k_select, self.sa_rounds, self.initial_temp, self.cooling,
             self.seed + i * 104729, per_worker[i])
            for i in range(n_workers) if per_worker[i] > 0
        ]

        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=len(tasks)) as pool:
            results = pool.map(_cardinality_swap_worker, tasks)

        best_energy, best_solution, _ = min(results, key=lambda r: r[0])
        total_iterations = sum(r[2] for r in results)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        k_actual = sum(best_solution)

        return CardinalitySwapResult(
            solution=best_solution,
            energy=round(best_energy, 6),
            amplitude=1.0,
            elapsed_ms=round(elapsed_ms, 3),
            iterations=total_iterations,
            is_feasible=(k_actual == k_select),
            k_selected=k_actual,
            restarts_used=self.n_restarts,
        )

    def _solve_sequential(self, Q: List[List[float]], n: int, k_select: int,
                          seed: int, n_restarts: int) -> CardinalitySwapResult:
        t0 = time.perf_counter()
        rng = random.Random(seed)
        best_x: Optional[List[int]] = None
        best_energy = float("inf")
        total_iterations = 0

        for _restart in range(max(1, n_restarts)):
            chosen = rng.sample(range(n), k_select) if k_select > 0 else []
            x = [0] * n
            for i in chosen:
                x[i] = 1
            in_set = set(chosen)
            out_set = set(range(n)) - in_set

            energy = _compute_energy(Q, x, n)
            local_best_x = x[:]
            local_best_energy = energy
            temp = self.initial_temp

            for _round in range(self.sa_rounds):
                total_iterations += 1
                if not in_set or not out_set:
                    break
                i = rng.choice(tuple(in_set))
                j = rng.choice(tuple(out_set))
                delta = self._swap_delta(Q, x, in_set, i, j)

                accept = delta < 0.0
                if not accept and temp > 1e-9:
                    accept = rng.random() < pow(2.718281828459045, -delta / temp)

                if accept:
                    x[i], x[j] = 0, 1
                    energy += delta
                    in_set.discard(i)
                    in_set.add(j)
                    out_set.discard(j)
                    out_set.add(i)
                    if energy < local_best_energy - 1e-12:
                        local_best_energy = energy
                        local_best_x = x[:]

                temp *= self.cooling

            if local_best_energy < best_energy:
                best_energy = local_best_energy
                best_x = local_best_x

        # 2026-08-19: greedy best-improvement polish, applied ONCE on the
        # overall best result across all restarts (see
        # docs/solvers/CARDINALITY_SWAP_SOLVER_CONVERGENCE_FIX_2026-08-19.md
        # for the full root-cause + fix writeup). Pure uniform random-pair
        # SA has a per-round probability of finding a SPECIFIC remaining
        # improving swap of roughly (1/|in_set|) * (n_improving_targets /
        # |out_set|) -- for a small in_set (typical k_select) and a rare
        # improving target near convergence, this collapses to a fraction
        # of a percent per round, so sa_rounds=400 (the documented default)
        # can leave a genuinely improving swap un-found with high
        # probability (empirically ~85% miss rate in the exact scenario
        # that surfaced this: k_select=5, n=500, 5 uniquely-best targets).
        # Only ever applies delta<0 moves, so it can only improve (never
        # worsen) best_energy, and preserves Sigma(x)=K by construction
        # like every other move in this solver.
        #
        # Applied once on the overall best (not per-restart, as an earlier
        # version of this fix did): live-measured 2026-08-19, per-restart
        # polish at n=10_000/k_select=20 took 152.6s (10x the cost for
        # marginal benefit, since restarts that don't win are discarded
        # anyway). The out-candidate side is also sampled rather than
        # scanned exhaustively when large, bounding per-sweep cost to
        # O(k_select^2 * _POLISH_OUT_SAMPLE_CAP) regardless of n -- the
        # in-candidate side (k_select) is scanned in full since it's
        # already small by construction (a synthesis/testing budget).
        if best_x is not None:
            best_x = self._greedy_polish(Q, best_x, n, best_energy, rng)
            best_energy = _compute_energy(Q, best_x, n)

        elapsed_ms = (time.perf_counter() - t0) * 1000
        final_x = best_x if best_x is not None else [0] * n
        k_actual = sum(final_x)

        return CardinalitySwapResult(
            solution=final_x,
            energy=round(best_energy if best_x is not None else 0.0, 6),
            amplitude=1.0,
            elapsed_ms=round(elapsed_ms, 3),
            iterations=total_iterations,
            is_feasible=(k_actual == k_select),
            k_selected=k_actual,
            restarts_used=n_restarts,
        )

    def _greedy_polish(self, Q: List[List[float]], x: List[int], n: int,
                       start_energy: float, rng: random.Random) -> List[int]:
        """Deterministic best-improvement 2-swap local search: repeatedly
        finds and applies the single best improving swap until none remains.

        Guaranteed to reach a genuine local optimum under the full 2-swap
        neighborhood restricted to the out-candidate SAMPLE considered each
        sweep (see class-level comment in _solve_sequential for why this
        exists and the cost tradeoff). The in-candidate side (`in_set`,
        size k_select) is always scanned exhaustively; the out-candidate
        side is sampled down to `_POLISH_OUT_SAMPLE_CAP` when larger, so
        per-sweep cost is O(k_select^2 * min(|out_set|, cap)) regardless of
        n. Sweep count is capped at `_POLISH_MAX_SWEEPS_MULTIPLIER *
        max(1, k_select)` -- a proper local search converges in far fewer
        (bounded by how many variables were actually suboptimal after SA);
        the cap is a defensive ceiling, not an expected path.

        Only ever applies delta<0 moves, so the returned solution's energy
        is guaranteed <= start_energy. Preserves Sigma(x)=K by construction.
        """
        polish_x = x[:]
        polish_in = {idx for idx, bit in enumerate(polish_x) if bit == 1}
        polish_out = set(range(n)) - polish_in
        max_sweeps = min(n, self._POLISH_MAX_SWEEPS_MULTIPLIER * max(1, len(polish_in)))

        for _ in range(max_sweeps):
            if not polish_in or not polish_out:
                break
            is_exhaustive = len(polish_out) <= self._POLISH_OUT_SAMPLE_CAP
            out_candidates = (
                tuple(polish_out) if is_exhaustive
                else rng.sample(tuple(polish_out), self._POLISH_OUT_SAMPLE_CAP)
            )
            best_pi, best_pj, best_pdelta = None, None, 0.0
            for pi in polish_in:
                for pj in out_candidates:
                    d = self._swap_delta(Q, polish_x, polish_in, pi, pj)
                    if d < best_pdelta:
                        best_pdelta, best_pi, best_pj = d, pi, pj
            if best_pi is None:
                # No improving move found. Only a proof of local optimality
                # when the scan was exhaustive (no sampling) -- with a
                # sampled out_candidates, absence of evidence isn't evidence
                # of absence, so keep sweeping (fresh random sample each
                # time) rather than terminating early. Genuinely converged
                # sampled searches still terminate via max_sweeps.
                if is_exhaustive:
                    break
                continue
            polish_x[best_pi], polish_x[best_pj] = 0, 1
            polish_in.discard(best_pi)
            polish_in.add(best_pj)
            polish_out.discard(best_pj)
            polish_out.add(best_pi)

        return polish_x

    @staticmethod
    def _swap_delta(Q: List[List[float]], x: List[int], in_set, i: int, j: int) -> float:
        """
        ΔE for swapping x[i] (currently 1 -> 0) and x[j] (currently 0 -> 1).

        Derivation: the i-j cross term (Q[i][j]+Q[j][i])*x_i*x_j is zero
        both before (x_i=1,x_j=0) and after (x_i=0,x_j=1) the swap, since
        exactly one of the pair is ever active — it drops out entirely.
        Only the two diagonal terms and cross-terms with OTHER active
        variables k contribute.

        2026-08-19: iterates `in_set` (the currently-selected k_select
        variables) directly instead of scanning `range(n)` with an
        `if x[k]` guard -- O(|in_set|) instead of O(n) per call. Was already
        semantically equivalent (x[k] is nonzero exactly for k in in_set),
        but scanning all n needlessly cost O(n) per delta even though only
        k_select terms ever contribute -- for k_select << n (the common
        case; k_select is a synthesis/testing budget, typically tens of
        compounds out of hundreds-to-thousands of hits) this is a real
        constant-factor win, and specifically what makes the greedy polish
        step below (which evaluates many candidate pairs) affordable.
        """
        delta = Q[j][j] - Q[i][i]
        for k in in_set:
            if k != i:
                delta += (Q[j][k] + Q[k][j]) - (Q[i][k] + Q[k][i])
        return delta


def _cardinality_swap_worker(
    args: Tuple[List[List[float]], int, int, int, float, float, int, int]
) -> Tuple[float, List[int], int]:
    """Module-level (picklable) worker: run n_restarts sequential restarts in
    one process, return (best_energy, best_solution, iterations_used)."""
    Q, n, k_select, sa_rounds, initial_temp, cooling, seed, n_restarts = args
    solver = CardinalitySwapSolver(sa_rounds=sa_rounds, initial_temp=initial_temp,
                                   cooling=cooling, seed=seed)
    result = solver._solve_sequential(Q, n, k_select, seed, n_restarts)
    return result.energy, result.solution, result.iterations


def solve_cardinality_qubo(Q: List[List[float]], n: int, k_select: int,
                           **kwargs) -> CardinalitySwapResult:
    """Convenience entry point mirroring core/qubo_solver.py's solve_custom_qubo style."""
    solver = CardinalitySwapSolver(**kwargs)
    return solver.solve(Q, n, k_select)


def certify_cardinality_selection(
    Q: List[List[float]], n: int, k_select: int, solution: List[int],
    max_iterations: int = 10,
) -> dict:
    """
    Formally certify a CardinalitySwapSolver result via the POT axiomatic
    framework (core/pot_axiomatic.py, core/pot_framework.py::
    build_cardinality_selection_pos) -- 2026-08-19, per-partner request.

    Unlike CardinalitySwapSolver's own SA + sampled-polish (which is
    empirically strong but not provably optimal for large n, since
    _greedy_polish samples the out-candidate side beyond
    _POLISH_OUT_SAMPLE_CAP=300), this runs an EXHAUSTIVE deterministic
    best-improvement 2-swap search to a genuine fixed point and returns a
    SolutionCertificate with a formal convergence_class -- C2_LOCAL_OPTIMUM
    means the returned solution is PROVEN (not just empirically observed)
    to have no improving 2-swap move in its full neighborhood.

    If `solution` was already at a local optimum, this confirms it in a
    handful of iterations (Π is then a no-op and L finds no improving
    swap). If not (e.g. the production sampled polish missed one), this
    exhaustively finishes the polish -- the returned solution can only be
    the same energy or better, never worse.

    Cost: O(k_select * (n - k_select)) per iteration -- fine as a one-shot
    certification pass on an already-good solution, not meant to replace
    the SA search itself (which explores far more broadly before this
    ever runs).

    Returns a dict with: certified (bool, True iff convergence_class is
    C2_LOCAL_OPTIMUM or better), convergence_class, operator_property,
    energy_before, energy_after, improved (bool), iterations,
    certificate_hash, reproducibility_id.
    """
    from core.pot_framework import build_cardinality_selection_pos

    energy_before = _compute_energy(Q, solution, n)
    pos = build_cardinality_selection_pos(Q, n, k_select)
    result = pos.iterate(solution, context=None, max_iterations=max_iterations)
    cert = result["certificate"]

    # pot_axiomatic.py's generic C3 (global optimum) upgrade checks "no
    # SAMPLED neighbor improves F" against ~20 test points that are mostly
    # single-bit-flip perturbations -- for a cardinality-constrained
    # problem those are almost all INFEASIBLE (a single bit flip breaks
    # Sigma(x)=K), so the check has few or no real feasible alternatives
    # to compare against. Its own docstring labels this "evidence_grade: B
    # (experimental)", explicitly NOT a proof for NP-hard problems. Capping
    # at C2_LOCAL_OPTIMUM here rather than passing through an unreliable
    # C3 label -- the honest, provable claim for this domain is "no
    # improving 2-swap exists" (C2), not "globally optimal" (C3).
    convergence_class = cert.convergence_class
    if convergence_class == "C3_GLOBAL_OPTIMUM":
        convergence_class = "C2_LOCAL_OPTIMUM"

    return {
        "certified": convergence_class in ("C2_LOCAL_OPTIMUM", "C3_GLOBAL_OPTIMUM"),
        "convergence_class": convergence_class,
        "operator_property": cert.operator_property,
        "energy_before": round(energy_before, 6),
        "energy_after": round(cert.objective_value, 6),
        "improved": cert.objective_value < energy_before - 1e-9,
        "solution": cert.solution,
        "iterations": cert.iterations,
        "converged": result["converged"],
        "applicability_conditions": cert.applicability_conditions,
        "certificate_hash": cert.certificate_hash,
        "reproducibility_id": cert.reproducibility_id,
    }


__version__ = "1.0.0"
__author__ = "ORACLE — Projection Optimization Theory"
__status__ = "PRODUCTION_READY"

__all__ = ["CardinalitySwapSolver", "CardinalitySwapResult", "solve_cardinality_qubo"]
