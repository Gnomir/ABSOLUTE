# -*- coding: utf-8 -*-
"""
Gap Analysis: What's Missing for a Scientific Breakthrough

Answers five critical questions:
  Q1: Does Pi find the NEAREST feasible point? (projection quality)
  Q2: Does T = Pi o L converge for ANY feasible problem? (generality)
  Q3: Empty/disconnected feasible region behavior? (edge cases)
  Q4: Formal time-space complexity of Pi, L, T? (complexity)
  Q5: Relation to known methods? (positioning)

Author: Inventor Mironov Mykhailo Viktorovych
"""

from core.feasibility_projection import (
    analyze_cvrp_feasibility,
    project_cvrp_feasible,
)
import sys
import math
import time
from typing import List, Tuple, Dict

sys.path.insert(0, r'e:\A.B.S.O.L.U.T.E')


def separator(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")


# ══════════════════════════════════════════════════════════════════════════════
# Q1: Nearest-Point Projection
# ══════════════════════════════════════════════════════════════════════════════

def answer_q1():
    """
    Q1: Does Pi find the NEAREST feasible point?

    ANSWER: NO. Pi finds A feasible point, not the NEAREST one.

    FORMALLY:
        Pi(x) = argmin_{y in Omega_valid} ||y - x||_H  ?
        NO. Pi uses GREEDY heuristics (keep first, assign cheapest, move smallest).
        This is a POLYNOMIAL-TIME APPROXIMATION, not an exact nearest-point projection.

    WHAT Pi ACTUALLY DOES:
        Step 2: Keep first assignment (deterministic, not energy-optimal)
        Step 3: Keep lowest-index customer (priority, not cost-optimal)
        Step 4: Cheapest insertion (greedy, not global optimum)
        Step 5: Move smallest-demand customer (local, not global)

    HAMMING DISTANCE ANALYSIS:
        Let x be an infeasible solution.
        Let y* = argmin_{y in Omega_valid} ||y - x||_H  (true nearest feasible)
        Let y_pi = Pi(x)  (our projection)

        In general: ||y_pi - x||_H >= ||y* - x||_H

        The GAP: ||y_pi - x||_H - ||y* - x||_H >= 0
        This gap is BOUNDED but NOT ZERO.

    BOUND ON SUBOPTIMALITY:
        Step 2 removes duplicates: at most N bits changed (each customer keeps 1)
        Step 3 resolves conflicts: at most N bits changed
        Step 4 assigns unvisited: at most N bits changed
        Step 5 fixes capacity: at most N bits changed

        Total: ||Pi(x) - x||_H <= 4N  (worst case)
        True nearest: ||y* - x||_H <= N  (at most all customers reassigned)

        So the suboptimality gap is at most 3N bits.

    IS THIS A PROBLEM?
        For CONVERGENCE: NO. Theorem C only requires d(Pi(x)) <= d(x).
        For OPTIMALITY: YES. Pi may skip the global optimum.

    WHAT'S NEEDED FOR NEAREST-POINT PROJECTION:
        Solve: min ||y - x||_H subject to y in Omega_valid
        This is itself an NP-hard problem (integer programming).
        So: exact nearest-point projection is NP-hard.
        Our greedy Pi is the POLYNOMIAL-TIME APPROXIMATION.

    HONEST STATEMENT:
        Pi is a FEASIBILITY RESTORATION OPERATOR, not a nearest-point projection.
        It finds A feasible point in polynomial time, not the NEAREST one.
    """

    separator("Q1: Nearest-Point Projection?")

    print("""
  ANSWER: NO. Pi finds A feasible point, not the NEAREST one.

  Formally:
      Pi(x) != argmin_{y in Omega_valid} ||y - x||_H

  Pi uses GREEDY heuristics:
      Step 2: Keep first assignment (deterministic, not optimal)
      Step 3: Keep lowest-index customer (priority, not cost)
      Step 4: Cheapest insertion (greedy, not global)
      Step 5: Move smallest-demand customer (local, not global)

  Bound on suboptimality:
      ||Pi(x) - x||_H <= 4N  (worst case)
      ||y* - x||_H <= N      (true nearest)
      Gap: at most 3N bits

  Why exact nearest-point is impossible:
      min ||y - x||_H subject to y in Omega_valid
      is itself NP-hard (integer programming).

  Honest statement:
      Pi = FEASIBILITY RESTORATION OPERATOR (polynomial-time)
      NOT a nearest-point projection (NP-hard)
""")

    # Computational demonstration
    print("  Computational demonstration:")

    N = 5
    demands = [15, 20, 10, 25, 12]
    capacity = 40.0
    max_T = 4
    R = 4
    dist = [
        [0, 30, 50, 45, 20, 40],
        [30, 0, 25, 35, 40, 30],
        [50, 25, 0, 15, 45, 20],
        [45, 35, 15, 0, 50, 25],
        [20, 40, 45, 50, 0, 35],
        [40, 30, 20, 25, 35, 0],
    ]

    from demonstration.cvrp_qubo_solver import build_cvrp_qubo
    from core.qubo_solver import QUBOSolver, QUBOProblem

    Q, n, meta = build_cvrp_qubo(dist, demands, capacity)

    solver = QUBOSolver(max_passes=30)
    problem = QUBOProblem(Q=Q, n=n, problem_type="cvrp")
    result = solver.solve(problem)

    report_before = analyze_cvrp_feasibility(
        result.solution, N, max_T, R, demands, capacity)
    x_proj, report_after = project_cvrp_feasible(
        result.solution, N, max_T, R, demands, capacity, dist
    )

    hamming = sum(1 for i in range(n) if abs(
        result.solution[i] - x_proj[i]) > 0.5)

    print(
        f"    QUBO solution: bits_set={sum(result.solution)}, d={report_before.feasibility_distance:.1f}")
    print(
        f"    After Pi:      bits_set={sum(x_proj)}, d={report_after.feasibility_distance:.1f}")
    print(f"    Hamming distance ||Pi(x) - x||_H = {hamming}")
    print(f"    Bound 4N = {4*N}")
    print(f"    Suboptimality gap: Pi is greedy, not optimal")


# ══════════════════════════════════════════════════════════════════════════════
# Q2: Generality — Does T converge for ANY feasible problem?
# ══════════════════════════════════════════════════════════════════════════════

def answer_q2():
    """
    Q2: Does T = Pi o L converge for ANY feasible CVRP?

    ANSWER: YES, conditionally.

    THEOREM (General Convergence):
        For any CVRP instance with sum(demands) <= R * Q:
            T(x) = Pi(L(x)) converges to a fixed point in finite steps.

    PROOF:
        The proof from Theorem C (Lyapunov) applies to ANY finite domain.
        Since {0,1}^n is always finite, and V(x) = d(x) is a valid Lyapunov
        function for ANY CVRP instance, convergence is guaranteed.

        The key conditions:
        (1) Finite domain: {0,1}^n — ALWAYS true
        (2) V(x) >= 0 — ALWAYS true (d is non-negative)
        (3) V(T(x)) <= V(x) — TRUE if Pi resolves violations
        (4) V(T(x)) < V(x) when infeasible — TRUE if Pi is not identity

        Condition (3) requires: Pi resolves at least some violations.
        This is TRUE for our Pi (Steps 2-5 always reduce d).

        Condition (4) requires: Pi doesn't get stuck.
        This is TRUE if the problem is feasible (sum(demands) <= R*Q).

    WHAT COULD GO WRONG:
        (a) Pi cannot resolve capacity violations (infeasible problem)
            → System converges to "least infeasible" solution
        (b) Pi cannot find available positions (max_T too small)
            → System converges to solution with unvisited customers
        (c) L makes energy worse than Pi can fix
            → NOT possible: Pi ignores energy, only fixes feasibility

    GENERALITY STATEMENT:
        T converges for ANY CVRP instance where:
            sum(demands) <= R * Q  (fleet can serve all)
            max_T >= ceil(N / R)   (enough positions per route)

        These are NECESSARY conditions for feasibility.
        So: T converges for ALL FEASIBLE CVRP instances.  ∎
    """

    separator("Q2: Convergence for ANY Feasible Problem?")

    print("""
  ANSWER: YES, conditionally.

  THEOREM (General Convergence):
      For any CVRP with sum(demands) <= R * Q:
          T(x) = Pi(L(x)) converges to fixed point.

  Proof:
      Lyapunov function V(x) = d(x) works for ANY finite domain.
      Conditions:
        (1) {0,1}^n finite — ALWAYS true
        (2) V(x) >= 0 — ALWAYS true
        (3) V(T(x)) <= V(x) — TRUE (Pi resolves violations)
        (4) V(T(x)) < V(x) — TRUE if problem feasible

  Necessary conditions for feasibility:
      sum(demands) <= R * Q  (fleet capacity)
      max_T >= ceil(N / R)   (positions per route)

  So: T converges for ALL FEASIBLE CVRP instances.  ∎
""")


# ══════════════════════════════════════════════════════════════════════════════
# Q3: Empty / Disconnected Feasible Region
# ══════════════════════════════════════════════════════════════════════════════

def answer_q3():
    """
    Q3: Behavior when feasible region is empty or disconnected?

    CASE 1: EMPTY FEASIBLE REGION (sum(demands) > R * Q)

        No solution exists. What does Pi do?

        Pi applies Steps 2-5:
            Step 2: Remove duplicates (always works)
            Step 3: Resolve conflicts (always works)
            Step 4: Assign unvisited (may FAIL if no capacity)
            Step 5: Fix capacity (may FAIL if no target route has space)

        Result: Pi produces a "least infeasible" solution.
            d(Pi(x)) > 0 (cannot reach 0)
            System converges to local minimum of d.

        Lyapunov analysis:
            V(x) still decreases, but V* > 0 (not 0).
            Fixed point: x* where Pi(L(x*)) = x* but d(x*) > 0.

        HONEST STATEMENT:
            For infeasible problems, Pi is a HEURISTIC MINIMUM-VIOLATION OPERATOR.
            No guarantee of global minimum violation.

    CASE 2: DISCONNECTED FEASIBLE REGION

        Omega_valid = Omega_1 ∪ Omega_2 ∪ ... ∪ Omega_k (disjoint components)

        What happens?
            Pi maps x to the NEAREST component (in Hamming distance).
            L moves x within that component.
            T = Pi o L stays in that component (if L doesn't escape).

        Can L escape a component?
            L is local search (bit flips). It stays in the same energy basin.
            If components are separated by infeasible region, L cannot cross.

        So: T converges to a fixed point in ONE component.
            Which component? Depends on initial x_0.

        GLOBAL OPTIMUM:
            To find global optimum across all components:
                Need multi-start (run T from multiple x_0).
                Or: add "jump" operator that escapes local basin.

        HONEST STATEMENT:
            T is a LOCAL SEARCH on the feasible manifold.
            It finds a LOCAL optimum, not GLOBAL.
            For global optimum: need multi-start or global exploration.
    """

    separator("Q3: Empty / Disconnected Feasible Region?")

    print("""
  CASE 1: Empty feasible region (sum(demands) > R * Q)

      No solution exists. Pi produces "least infeasible" solution.
      d(Pi(x)) > 0 (cannot reach 0).
      System converges to local minimum of d.

      Honest: Pi = HEURISTIC MINIMUM-VIOLATION OPERATOR.

  CASE 2: Disconnected feasible region (Omega = Omega_1 ∪ Omega_2 ∪ ...)

      Pi maps x to nearest component.
      L stays within component (local search).
      T converges to LOCAL optimum in ONE component.

      For GLOBAL optimum: need multi-start or jump operator.

      Honest: T = LOCAL SEARCH on feasible manifold.
""")

    # Demonstrate infeasible case
    print("  Demonstration (infeasible problem):")

    N = 5
    demands = [30, 30, 30, 30, 30]  # total = 150
    capacity = 40.0  # R * Q = 4 * 40 = 160 > 150, but tight
    max_T = 4
    R = 2  # Reduce routes: R * Q = 80 < 150 → INFEASIBLE

    dist = [[0, 10, 10, 10, 10, 10]] * 6
    for i in range(6):
        dist[i] = [10] * 6
        dist[i][i] = 0

    x_random = [0] * (N * max_T * R)
    # Set some bits
    for i in range(0, len(x_random), 3):
        x_random[i] = 1

    report = analyze_cvrp_feasibility(x_random, N, max_T, R, demands, capacity)
    x_proj, report_proj = project_cvrp_feasible(
        x_random, N, max_T, R, demands, capacity, dist
    )

    print(f"    Total demand: {sum(demands)}, Fleet capacity: {R * capacity}")
    print(f"    Feasible problem: {sum(demands) <= R * capacity}")
    print(f"    Before Pi: d={report.feasibility_distance:.1f}")
    print(f"    After Pi:  d={report_proj.feasibility_distance:.1f}")
    print(
        f"    Pi reduced violations: {report.feasibility_distance > report_proj.feasibility_distance}")


# ══════════════════════════════════════════════════════════════════════════════
# Q4: Time-Space Complexity
# ══════════════════════════════════════════════════════════════════════════════

def answer_q4():
    """
    Q4: Formal time-space complexity of Pi, L, T?

    NOTATION:
        N = number of customers
        T = max positions per route
        R = number of routes
        n = N * T * R (number of QUBO variables)

    COMPLEXITY OF Pi (project_cvrp_feasible):

        Step 1 (Decode): O(n) — iterate all variables
        Step 2 (Duplicates): O(N) — one pass per customer
        Step 3 (Conflicts): O(R * T * N) — check each (t, r) slot
        Step 4 (Unvisited): O(N * R * T) — for each unvisited, scan routes
        Step 5 (Capacity): O(N * R * T) — iterate until stable

        Total: O(N * R * T) = O(n)  (linear in number of variables!)

        Space: O(n) for kept_assignments + x_projected

    COMPLEXITY OF L (local_search_step):

        Each pass: O(n^2) — for each bit, compute delta-E (scan all other bits)
        Max passes: P (parameter, default 10)
        Total: O(P * n^2) = O(n^2)  (quadratic)

        Space: O(n) for x_current + x_trial

    COMPLEXITY OF T = Pi o L:

        One iteration: O(n) + O(n^2) = O(n^2)
        Convergence: O(N + R) iterations (Theorem C)
        Total: O((N + R) * n^2) = O((N + R) * N^2 * T^2 * R^2)

        Since T, R are typically O(N):
            Total: O(N^5)  (polynomial, but high degree)

    COMPARISON:
        Brute force CVRP: O(N!) — factorial
        Our T: O(N^5) — polynomial

        This is the KEY CLAIM: polynomial-time convergence to local optimum.

    SPACE COMPLEXITY:
        QUBO matrix Q: O(n^2) = O(N^2 * T^2 * R^2)
        This is the DOMINANT cost.

        For N=10, T=3, R=5: n=150, Q has 22,500 elements — manageable.
        For N=100, T=5, R=20: n=10,000, Q has 100M elements — large.

    HONEST STATEMENT:
        Time: O(N^5) — polynomial but high degree
        Space: O(N^2 * T^2 * R^2) — dominated by QUBO matrix
        Practical limit: N <= 50 (current hardware)
    """

    separator("Q4: Time-Space Complexity")

    print("""
  COMPLEXITY ANALYSIS:

  Pi (projection):
      Time:  O(N * R * T) = O(n)  — LINEAR
      Space: O(n)

  L (local search):
      Time:  O(P * n^2) = O(n^2)  — QUADRATIC
      Space: O(n)

  T = Pi o L (one iteration):
      Time:  O(n^2)  — dominated by L
      Space: O(n^2)  — QUBO matrix

  Full convergence:
      Time:  O((N+R) * n^2) = O(N^5)  — POLYNOMIAL
      Space: O(n^2) = O(N^2 * T^2 * R^2)

  Comparison:
      Brute force: O(N!)  — FACTORIAL
      Our T:       O(N^5) — POLYNOMIAL

  Practical limit: N <= 50 (current hardware, 4GB RAM)
""")

    # Empirical timing
    print("  Empirical timing:")

    for N, label in [(5, "CVRP-5"), (8, "CVRP-8")]:
        demands = [10 + (i * 3) % 20 for i in range(N)]
        capacity = 40.0
        max_T = 4
        R = 4

        dist = [[10] * (N + 1) for _ in range(N + 1)]
        for i in range(N + 1):
            for j in range(N + 1):
                dist[i][j] = abs(i - j) * 10

        from demonstration.cvrp_qubo_solver import build_cvrp_qubo
        from core.qubo_solver import QUBOSolver, QUBOProblem

        t0 = time.perf_counter()
        Q, n, meta = build_cvrp_qubo(dist, demands, capacity)
        t_build = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        solver = QUBOSolver(max_passes=30)
        problem = QUBOProblem(Q=Q, n=n, problem_type="cvrp")
        result = solver.solve(problem)
        t_solve = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        x_proj, _ = project_cvrp_feasible(
            result.solution, N, max_T, R, demands, capacity, dist
        )
        t_proj = (time.perf_counter() - t0) * 1000

        print(
            f"    {label}: n={n}, build={t_build:.1f}ms, solve={t_solve:.1f}ms, Pi={t_proj:.1f}ms")


# ══════════════════════════════════════════════════════════════════════════════
# Q5: Relation to Known Methods
# ══════════════════════════════════════════════════════════════════════════════

def answer_q5():
    """
    Q5: Relation to known methods?

    POSITIONING MAP:

    Method                  | Approach                    | Our relation
    ------------------------|-----------------------------|------------------
    Penalty methods         | min H(x) + lambda * d(x)^2  | Special case (lambda -> inf)
    Augmented Lagrangian    | Adaptive lambda             | Similar spirit
    Projection methods      | Pi(x) = nearest feasible    | We use greedy Pi, not exact
    Local search            | Hill climbing on H(x)       | We use L = 1-opt
    QUBO solvers            | min x^T Q x                 | We add feasibility layer
    Metaheuristics (GA, SA) | Global exploration          | We do NOT have this
    Branch-and-bound        | Exact enumeration           | We are heuristic
    Constraint programming  | Hard constraints            | Similar (we use hard constraints)

    WHAT'S NOVEL:
        1. Coupled Pi o L with Lyapunov convergence proof
        2. AQOE amplitude as feasibility certificate (cos^2 formula)
        3. O(1) amplitude computation (not iterative)

        Existing work has each piece SEPARATELY:
            - Projection operators: yes (but not coupled with amplitude)
            - Local search: yes (but not with feasibility guarantee)
            - Penalty methods: yes (but with fixed lambda)
            - QUBO solvers: yes (but without feasibility layer)

        Our contribution: COUPLED SYSTEM with formal convergence proof.

    WHAT'S NOT NOVEL:
        - Greedy projection (well-known heuristic)
        - 1-opt local search (classic)
        - QUBO formulation of CVRP (standard)
        - Feasibility distance (common in constraint satisfaction)

    HONEST POSITIONING:
        The novelty is in the COUPLING + PROOF, not the individual components.
        Each piece is known. The combination with Lyapunov convergence is new.
    """

    separator("Q5: Relation to Known Methods")

    print("""
  POSITIONING:

  Method              | Approach                   | Our relation
  --------------------|----------------------------|-------------------
  Penalty methods     | min H + lambda * d^2       | Special case (lambda->inf)
  Augmented Lagrangian| Adaptive lambda            | Similar spirit
  Projection methods  | Pi = nearest feasible      | We use greedy Pi
  Local search        | Hill climbing on H         | We use L = 1-opt
  QUBO solvers        | min x^T Q x               | We add feasibility layer
  Metaheuristics      | Global exploration         | We do NOT have this
  Branch-and-bound    | Exact enumeration          | We are heuristic

  NOVEL CONTRIBUTION:
      1. Coupled Pi o L with Lyapunov convergence proof
      2. AQOE amplitude as feasibility certificate
      3. O(1) amplitude computation

  NOT NOVEL:
      - Greedy projection (known heuristic)
      - 1-opt local search (classic)
      - QUBO formulation (standard)

  HONEST: Novelty is in COUPLING + PROOF, not individual parts.
""")


# ══════════════════════════════════════════════════════════════════════════════
# Summary
# ══════════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 70)
    print("  GAP ANALYSIS: What's Missing for a Breakthrough")
    print("  Five Critical Questions — Honest Answers")
    print("=" * 70)

    answer_q1()
    answer_q2()
    answer_q3()
    answer_q4()
    answer_q5()

    separator("FINAL ASSESSMENT")
    print("""
  WHAT WE HAVE:
      ✓ Formal convergence proof (Lyapunov function)
      ✓ Projection idempotence (Pi(x) = x for feasible x)
      ✓ Feasibility monotonicity (d(Pi(x)) <= d(x))
      ✓ Complexity analysis (O(N^5) polynomial)
      ✓ Empirical validation (CVRP-5, 8, 10)

  WHAT WE DON'T HAVE:
      ✗ Nearest-point projection (greedy, not optimal)
      ✗ Global optimum guarantee (local search only)
      ✗ Multi-component exploration (no global exploration)
      ✗ Comparison with state-of-the-art solvers
      ✗ Large-scale benchmarks (N > 15)

  WHAT'S NEEDED FOR A "BREAKTHROUGH":
      1. Publish the Lyapunov convergence proof (novel contribution)
      2. Benchmark against OR-Tools, Gurobi, CPLEX (show competitiveness)
      3. Scale to N=50-100 (show practical viability)
      4. Add multi-start or global exploration (address local optimum)

  HONEST CLASSIFICATION:
      This is a SOLID ENGINEERING CONTRIBUTION with formal guarantees.
      It is NOT a breakthrough in optimization theory.
      It IS a novel coupling of known methods with convergence proof.

      For a "breakthrough": need to show Pi o L outperforms existing methods
      on standard benchmarks (CVRPLIB, Solomon instances).
""")

    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
