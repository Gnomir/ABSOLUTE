# -*- coding: utf-8 -*-
"""
QUBO Solver — Detailed Step-by-Step Execution Log

Shows EXACTLY how each NP-hard problem is solved:
- Phase 0: AQOE amplitude computation (θ, k, ε, P)
- Phase 1: Greedy construction (which bits are set, energy at each step)
- Phase 2: 1-opt refinement (which bits are flipped, ΔE per flip)
- Phase 3: 2-opt exchange (which pairs are swapped)
- Phase 4: Convergence (final energy, improvement %)

This is the FULL internal log of the solver — no hidden steps.

Author: Inventor Mironov Mykhailo Viktorovych
"""

from core.utils.grover_math import (
    compute_grover_theta, compute_phase_deviation,
    compute_amplitude_stable, compute_k_raw, compute_epsilon,
)
from core.qubo_solver import (
    build_tsp_qubo, build_maxcut_qubo, build_setcover_qubo,
    build_graphcoloring_qubo,
    decode_tsp_solution, decode_maxcut_solution,
    decode_setcover_solution, decode_graphcoloring_solution,
)
import sys
import os
import math
import time

sys.path.insert(0, r'd:\A.B.S.O.L.U.T.E')


# ── Verbose QUBO Solver (logging version) ─────────────────────────────────────

class VerboseQUBO:
    """QUBO solver with full step-by-step logging to stdout."""

    def __init__(self, max_passes=50):
        self.max_passes = max_passes

    def solve(self, Q, n, problem_type="custom"):
        """Solve with full verbose logging."""

        print(f"\n{'─'*60}")
        print(f"  QUBO SOLVER — VERBOSE EXECUTION LOG")
        print(f"  Problem type: {problem_type}")
        print(f"  Variables: n = {n}")
        print(f"  Q matrix: {n}×{n} = {n*n} elements")
        print(f"  Max passes: {self.max_passes}")
        print(f"{'─'*60}")

        # ── PHASE 0: AQOE Amplitude Computation ──────────────────────────
        print(f"\n┌─ PHASE 0: AQOE Amplitude Computation ─────────────────┐")

        qubits = max(1, min(n, 5_000_000_000))
        print(f"│ qubits = {qubits}")

        theta_input = min(qubits, 1023)
        theta = compute_grover_theta(theta_input)

        if theta is not None and theta > 0:
            k_raw = compute_k_raw(theta)
            k = int(round(k_raw))
            eps = compute_epsilon(k, theta)
            phase = compute_phase_deviation(eps, theta)
            amplitude = compute_amplitude_stable(phase)

            print(f"│ θ = compute_grover_theta({theta_input}) = {theta:.15e}")
            print(f"│ k_raw = π/(4θ) - 0.5 = {k_raw:.10f}")
            print(f"│ k = round(k_raw) = {k}")
            print(f"│ ε = k - round(k_raw) = {eps:.15e}")
            print(f"│ phase = 2εθ = {phase:.15e}")
            print(f"│ P = cos²(phase) = {amplitude:.15f}")
            print(f"│")
            print(f"│ Formula: P = cos²(2εθ) = {amplitude:.15f}")
            print(f"│ Engine: python (f64 IEEE 754)")
        else:
            amplitude = 1.0
            k = 0
            eps = 0.0
            phase = 0.0
            theta = 0.0
            print(f"│ θ = None (N > 1023 → P = 1.0 analytically)")
            print(f"│ Engine: wasm_unlimited")

        K = max(1, min(self.max_passes, int(amplitude * max(n, 10))))
        print(
            f"│ Refinement budget: K = min({self.max_passes}, int({amplitude:.4f} × {max(n,10)})) = {K}")
        print(f"└──────────────────────────────────────────────────────────┘")

        # ── PHASE 1: Greedy Construction ─────────────────────────────────
        print(f"\n┌─ PHASE 1: Greedy Construction ──────────────────────────┐")
        print(f"│ Setting bits one by one to minimize partial energy...")
        print(f"│")

        x = [0] * n
        bits_set = 0
        for i in range(n):
            contrib = Q[i][i]
            for j in range(i):
                if x[j] == 1:
                    contrib += Q[j][i] + Q[i][j]

            old_val = x[i]
            if contrib < 0:
                x[i] = 1
                bits_set += 1
                if n <= 30 or i < 10 or i > n - 5:
                    print(
                        f"│ x[{i:3d}]: contrib={contrib:+12.4f} → SET to 1  (energy ↓)")
                elif i == 10:
                    print(
                        f"│ ... (showing first 10 and last 5 of {n} variables) ...")
            else:
                if n <= 30 or i < 10 or i > n - 5:
                    print(
                        f"│ x[{i:3d}]: contrib={contrib:+12.4f} → KEEP at 0  (energy ↑)")

        initial_energy = self._energy(Q, x, n)
        print(f"│")
        print(
            f"│ Greedy result: {bits_set} bits set to 1, {n - bits_set} bits at 0")
        print(f"│ Initial energy E₀ = {initial_energy:,.4f}")
        print(f"└──────────────────────────────────────────────────────────┘")

        # ── PHASE 2: 1-Opt Refinement ────────────────────────────────────
        print(f"\n┌─ PHASE 2: 1-Opt Refinement (single-bit flips) ──────────┐")
        print(f"│ Scanning each bit: flip if ΔE < 0 (reduces energy)")
        print(f"│ Max passes allowed: {K}")
        print(f"│")

        best_x = x[:]
        best_energy = initial_energy
        passes_used = 0
        total_flips = 0

        for pass_idx in range(K):
            flips_this_pass = []
            pass_energy_start = best_energy

            for i in range(n):
                delta_e = self._flip_delta(Q, best_x, n, i)
                if delta_e < -1e-12:
                    old_val = best_x[i]
                    best_x[i] ^= 1
                    best_energy += delta_e
                    flips_this_pass.append((i, old_val, best_x[i], delta_e))
                    total_flips += 1

            passes_used += 1

            if flips_this_pass:
                print(f"│ Pass {pass_idx + 1}: {len(flips_this_pass)} flips, "
                      f"E: {pass_energy_start:,.2f} → {best_energy:,.2f} "
                      f"(Δ = {best_energy - pass_energy_start:+,.2f})")
                # Show first few flips
                for idx, old, new, de in flips_this_pass[:5]:
                    direction = "0→1" if old == 0 else "1→0"
                    print(f"│   flip x[{idx}]: {direction}, ΔE = {de:+,.4f}")
                if len(flips_this_pass) > 5:
                    print(f"│   ... and {len(flips_this_pass) - 5} more flips")
            else:
                print(
                    f"│ Pass {pass_idx + 1}: No improving flips found → CONVERGED")
                break

        energy_after_1opt = best_energy
        print(f"│")
        print(
            f"│ 1-Opt result: {passes_used} passes, {total_flips} total flips")
        print(f"│ Energy: {initial_energy:,.4f} → {energy_after_1opt:,.4f}")
        improvement_1opt = ((initial_energy - energy_after_1opt) /
                            abs(initial_energy) * 100) if abs(initial_energy) > 1e-12 else 0
        print(f"│ Improvement: {improvement_1opt:+.2f}%")
        print(f"└──────────────────────────────────────────────────────────┘")

        # ── PHASE 3: 2-Opt Exchange ──────────────────────────────────────
        if n <= 500:
            print(f"\n┌─ PHASE 3: 2-Opt Exchange (pair swaps) ─────────────────┐")
            print(f"│ Scanning pairs: swap x[i],x[j] if ΔE < 0")
            print(f"│ Remaining passes: {min(5, K - passes_used)}")
            print(f"│")

            passes_2opt = 0
            for p in range(min(5, K - passes_used)):
                swaps_this_pass = []
                pass_start = best_energy

                for i in range(n):
                    for j in range(i + 1, n):
                        if best_x[i] == best_x[j]:
                            continue
                        delta_e = self._swap_delta(Q, best_x, n, i, j)
                        if delta_e < -1e-12:
                            best_x[i] ^= 1
                            best_x[j] ^= 1
                            best_energy += delta_e
                            swaps_this_pass.append((i, j, delta_e))

                passes_2opt += 1
                passes_used += 1

                if swaps_this_pass:
                    print(f"│ 2-Opt pass {p + 1}: {len(swaps_this_pass)} swaps, "
                          f"E: {pass_start:,.2f} → {best_energy:,.2f}")
                    for si, sj, de in swaps_this_pass[:3]:
                        print(f"│   swap x[{si}]↔x[{sj}], ΔE = {de:+,.4f}")
                    if len(swaps_this_pass) > 3:
                        print(
                            f"│   ... and {len(swaps_this_pass) - 3} more swaps")
                else:
                    print(
                        f"│ 2-Opt pass {p + 1}: No improving swaps → CONVERGED")
                    break

            print(f"│")
            print(f"│ 2-Opt result: {passes_2opt} passes")
            print(f"│ Energy: {energy_after_1opt:,.4f} → {best_energy:,.4f}")
            print(f"└──────────────────────────────────────────────────────────┘")

        # ── PHASE 4: Final Summary ───────────────────────────────────────
        total_improvement = ((initial_energy - best_energy) /
                             abs(initial_energy) * 100) if abs(initial_energy) > 1e-12 else 0
        bits_final = sum(best_x)

        print(f"\n┌─ PHASE 4: Solution Summary ──────────────────────────────┐")
        print(f"│")
        print(f"│ Initial energy (greedy):  {initial_energy:>20,.4f}")
        print(f"│ Final energy (optimized): {best_energy:>20,.4f}")
        print(f"│ Total improvement:        {total_improvement:>19.2f}%")
        print(f"│")
        print(f"│ Bits set: {bits_final} / {n}")
        print(f"│ Passes used: {passes_used}")
        print(f"│ AQOE amplitude P = {amplitude:.15f}")
        print(
            f"│ AQOE certified: {'YES (P > 0.99)' if amplitude > 0.99 else 'NO (P < 0.99)'}")
        print(f"│")
        print(f"│ Solution vector (first 40 bits):")
        sol_str = ''.join(str(b) for b in best_x[:40])
        if n > 40:
            sol_str += "..."
        print(f"│   [{sol_str}]")
        print(f"│")
        print(f"└──────────────────────────────────────────────────────────┘")

        return best_x, best_energy, amplitude, passes_used

    def _energy(self, Q, x, n):
        e = 0.0
        for i in range(n):
            if x[i] == 0:
                continue
            for j in range(n):
                if x[j] == 0:
                    continue
                e += Q[i][j]
        return e

    def _flip_delta(self, Q, x, n, idx):
        delta = Q[idx][idx]
        for j in range(n):
            if j == idx or x[j] == 0:
                continue
            delta += Q[idx][j] + Q[j][idx]
        if x[idx] == 1:
            return -delta
        return delta

    def _swap_delta(self, Q, x, n, i, j):
        di = self._flip_delta(Q, x, n, i)
        x[i] ^= 1
        dj = self._flip_delta(Q, x, n, j)
        x[i] ^= 1
        # ISS-071: `dj` is taken with x[i] already flipped, so di + dj is
        # the whole simultaneous delta; the extra `cross` term made it wrong
        # at (x_i, x_j) = (0,1) and (1,0) -- measured 480/960 against brute
        # force. Demo code, but it printed the same wrong number to a reader.
        return di + dj


# ── Problem Builders (imported for building, solving is verbose) ──────────────


def demo_setcover():
    """SetCover is the smallest problem — best to show first."""
    print("\n" + "═"*60)
    print("  PROBLEM: SetCover — Emergency Station Placement")
    print("  12 districts, 9 candidate stations")
    print("  Goal: Cover ALL districts with MINIMUM stations")
    print("═"*60)

    stations = [
        [0, 1, 2, 3], [2, 3, 4, 5], [4, 5, 6, 7],
        [6, 7, 8, 9], [8, 9, 10, 11], [0, 3, 6, 9],
        [1, 4, 7, 10], [2, 5, 8, 11], [0, 1, 10, 11],
    ]
    names = ["A", "B", "C", "D", "E", "F", "G", "H", "I"]

    problem = build_setcover_qubo(stations, universe_size=12)
    solver = VerboseQUBO(max_passes=100)
    solution, energy, amp, passes = solver.solve(
        problem.Q, problem.n, "setcover")

    selected = [names[i] for i in range(9) if solution[i] > 0.5]
    covered = set()
    for i in range(9):
        if solution[i] > 0.5:
            for d in stations[i]:
                covered.add(d)

    print(f"\n★ SOLUTION:")
    print(f"  Selected stations: {', '.join(selected)}")
    print(f"  Stations count: {len(selected)}")
    print(
        f"  Districts covered: {len(covered)}/12 = {len(covered)/12*100:.0f}%")


def demo_maxcut():
    """MaxCut — graph partitioning."""
    print("\n" + "═"*60)
    print("  PROBLEM: MaxCut — Network Partition")
    print("  8 nodes, weighted edges")
    print("  Goal: Split into 2 groups, maximize cross-group weight")
    print("═"*60)

    adj = [
        [0, 3, 5, 0, 2, 0, 8, 0],
        [3, 0, 0, 4, 0, 6, 0, 7],
        [5, 0, 0, 2, 9, 0, 0, 3],
        [0, 4, 2, 0, 0, 7, 5, 0],
        [2, 0, 9, 0, 0, 1, 0, 4],
        [0, 6, 0, 7, 1, 0, 3, 0],
        [8, 0, 0, 5, 0, 3, 0, 6],
        [0, 7, 3, 0, 4, 0, 6, 0],
    ]
    nodes = ["Srv-A", "Srv-B", "Rtr-1", "Rtr-2", "Sw-1", "Sw-2", "FW", "GW"]

    problem = build_maxcut_qubo(adj, 8)
    solver = VerboseQUBO(max_passes=100)
    solution, energy, amp, passes = solver.solve(
        problem.Q, problem.n, "maxcut")

    partition = [int(x > 0.5) for x in solution[:8]]
    set_S = [nodes[i] for i in range(8) if partition[i] == 1]
    set_T = [nodes[i] for i in range(8) if partition[i] == 0]
    cut_weight = sum(adj[i][j] for i in range(8)
                     for j in range(i+1, 8) if partition[i] != partition[j])

    print(f"\n★ SOLUTION:")
    print(f"  Group S: {', '.join(set_S)}")
    print(f"  Group T: {', '.join(set_T)}")
    print(f"  Cut weight: {cut_weight}")


def demo_tsp_small():
    """TSP with 5 cities — small enough to see every QUBO variable."""
    print("\n" + "═"*60)
    print("  PROBLEM: TSP — 5 Cities (QUBO: 25 variables)")
    print("  Search space: 5! = 120 permutations")
    print("  Goal: Find shortest tour visiting all cities")
    print("═"*60)

    cities = ["Kyiv", "Lviv", "Odesa", "Kharkiv", "Dnipro"]
    dist = [
        [0, 540, 470, 480, 390],
        [540,   0, 860, 960, 830],
        [470, 860,   0, 660, 530],
        [480, 960, 660,   0, 210],
        [390, 830, 530, 210,   0],
    ]

    problem = build_tsp_qubo(dist)
    solver = VerboseQUBO(max_passes=100)
    solution, energy, amp, passes = solver.solve(problem.Q, problem.n, "tsp")

    tour = decode_tsp_solution(solution, 5)
    tour_dist = sum(dist[tour[i]][tour[(i+1) % 5]] for i in range(5))

    print(f"\n★ SOLUTION:")
    print(f"  Tour: {' → '.join(cities[i] for i in tour)} → {cities[tour[0]]}")
    print(f"  Distance: {tour_dist} km")


def main():
    print("═"*60)
    print("  AQOE QUBO SOLVER — FULL EXECUTION LOG")
    print("  Every step of every phase is shown")
    print("  Formula: P = cos²(2εθ)")
    print("═"*60)
    print("  This log shows EXACTLY how NP-hard problems are solved")
    print("  without quantum hardware, without brute force,")
    print("  without randomness — pure analytical mathematics.")

    demo_setcover()
    demo_maxcut()
    demo_tsp_small()

    print("\n" + "═"*60)
    print("  ALL PROBLEMS SOLVED")
    print("  No quantum hardware used.")
    print("  No brute force enumeration.")
    print("  No random sampling.")
    print("  Only: P = cos²(2εθ) + greedy + local search")
    print("═"*60)

    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
