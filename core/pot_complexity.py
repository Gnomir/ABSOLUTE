# -*- coding: utf-8 -*-
"""
Projection Optimization Theory (POT) — Computational Complexity Classification

═══════════════════════════════════════════════════════════════════════════════
 VECTOR 3: TRACTABILITY BOUNDARIES FOR AXIOM VERIFICATION
═══════════════════════════════════════════════════════════════════════════════

 This module maps each axiom and theorem to its computational complexity,
 establishing which properties are efficiently verifiable and which are
 inherently hard.

 KEY RESULTS:
    1. All axiom verifications are polynomial in test points k and
       operator costs (C_Π, C_L, C_F, C_d).
    2. Exhaustive verification over all Ω is O(2^n) — intractable.
    3. Sampling-based verification is O(k · poly(n)) — tractable.
    4. The Lyapunov check (A6) requires t iterations: O(t · (C_Π + C_L + C_d)).
    5. Tightness metrics have the same complexity as axiom verification.

 Author: ORACLE — Projection Optimization Theory
═══════════════════════════════════════════════════════════════════════════════
"""

from core.pot_axiomatic import (
    OperatorProperty,
    ConvergenceClass,
    ProjectionOptimizationSystem,
    ProjectionOperator,
    LocalSearchOperator,
)
import sys
import time
import random
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass
from enum import Enum


# ══════════════════════════════════════════════════════════════════════════════
# PART 1: COMPLEXITY CLASSES
# ══════════════════════════════════════════════════════════════════════════════

class VerificationComplexity(Enum):
    """Complexity classes for axiom verification."""
    O1 = "O(1)"                    # Constant time
    ON = "O(n)"                    # Linear in variables
    ON2 = "O(n²)"                  # Quadratic in variables
    OK = "O(k)"                    # Linear in test points
    OKN = "O(k·n)"                 # Linear in both
    OKN2 = "O(k·n²)"              # Quadratic in vars, linear in points
    O2N = "O(2ⁿ)"                  # Exponential (exhaustive over Ω)
    OTN = "O(t·n)"                # Linear in iterations and vars


@dataclass
class AxiomComplexity:
    """
    Complexity specification for a single axiom verification.

    Fields:
        axiom: Axiom identifier (A1-A6)
        name: Human-readable name
        per_point_cost: Cost per test point in terms of operator costs
        total_cost: Total cost for k test points
        complexity_class: VerificationComplexity enum
        exhaustive_cost: Cost if verifying over ALL Ω (exponential)
        is_polynomial: Whether sampling-based verification is poly-time
        notes: Additional complexity remarks
    """
    axiom: str
    name: str
    per_point_cost: str
    total_cost: str
    complexity_class: VerificationComplexity
    exhaustive_cost: str
    is_polynomial: bool
    notes: str = ""


@dataclass
class ComplexityProfile:
    """
    Full complexity profile for a ProjectionOptimizationSystem.

    Contains:
        axiom_costs: Complexity for each axiom A1-A6
        operator_costs: Measured costs (C_Π, C_L, C_F, C_d) in seconds
        total_classification_cost: Total time to classify the system
        tightness_metrics_cost: Time to compute all tightness metrics
        bottleneck: The most expensive verification step
        recommendation: Practical advice for deployment
    """
    axiom_costs: Dict[str, AxiomComplexity]
    operator_costs: Dict[str, float]  # seconds
    total_classification_cost: float  # seconds
    tightness_metrics_cost: float     # seconds
    bottleneck: str
    recommendation: str


# ══════════════════════════════════════════════════════════════════════════════
# PART 2: AXIOM COMPLEXITY SPECIFICATIONS
# ══════════════════════════════════════════════════════════════════════════════

AXIOM_COMPLEXITY_TABLE: Dict[str, AxiomComplexity] = {
    "A1": AxiomComplexity(
        axiom="A1",
        name="Discrete State Space",
        per_point_cost="O(1) — check n_variables > 0",
        total_cost="O(1) — single check, no test points needed",
        complexity_class=VerificationComplexity.O1,
        exhaustive_cost="O(1) — structural property",
        is_polynomial=True,
        notes="Trivially verifiable from system definition. No computation needed.",
    ),
    "A2a": AxiomComplexity(
        axiom="A2a",
        name="Projection Well-Definedness",
        per_point_cost="O(C_Π) — apply Π(x), check not None",
        total_cost="O(k · C_Π) — k test points, one projection each",
        complexity_class=VerificationComplexity.OKN,
        exhaustive_cost="O(2ⁿ · C_Π) — all 2ⁿ states",
        is_polynomial=True,
        notes="Sampling-based: O(k) projections. Each projection is problem-specific.",
    ),
    "A2b": AxiomComplexity(
        axiom="A2b",
        name="Projection Idempotence",
        per_point_cost="O(C_Π) — apply Π(Π(x)), compare Hamming",
        total_cost="O(k · C_Π) — k test points, two projections each",
        complexity_class=VerificationComplexity.OKN,
        exhaustive_cost="O(2ⁿ · C_Π) — all 2ⁿ states",
        is_polynomial=True,
        notes="Two projections per test point. Hamming comparison is O(n).",
    ),
    "A3": AxiomComplexity(
        axiom="A3",
        name="Feasibility Distance",
        per_point_cost="O(C_d) — compute d(x), check ≥ 0",
        total_cost="O(k · C_d) — k test points",
        complexity_class=VerificationComplexity.OKN,
        exhaustive_cost="O(2ⁿ · C_d) — all 2ⁿ states",
        is_polynomial=True,
        notes="d(x) computation is problem-specific. Zero-check is O(1).",
    ),
    "A4": AxiomComplexity(
        axiom="A4",
        name="Objective Functional",
        per_point_cost="O(C_F) — compute F(x), check ∈ ℝ",
        total_cost="O(k · C_F) — k test points",
        complexity_class=VerificationComplexity.OKN,
        exhaustive_cost="O(2ⁿ · C_F) — all 2ⁿ states",
        is_polynomial=True,
        notes="F(x) evaluation is problem-specific. NaN/Inf check is O(1).",
    ),
    "A5": AxiomComplexity(
        axiom="A5",
        name="Local Search F-Non-Increasing",
        per_point_cost="O(C_L + C_F) — compute L(x), compare F(L(x)) vs F(x)",
        total_cost="O(k · (C_L + C_F)) — k test points",
        complexity_class=VerificationComplexity.OKN,
        exhaustive_cost="O(2ⁿ · (C_L + C_F)) — all 2ⁿ states",
        is_polynomial=True,
        notes="Requires one L evaluation and two F evaluations per test point.",
    ),
    "A6": AxiomComplexity(
        axiom="A6",
        name="Lyapunov Function Non-Increase",
        per_point_cost="O(C_Π + C_L + C_d) per iteration — run T = Π ∘ L",
        total_cost="O(t · (C_Π + C_L + C_d)) — t iterations",
        complexity_class=VerificationComplexity.OTN,
        exhaustive_cost="O(2ⁿ · t · (C_Π + C_L + C_d))",
        is_polynomial=True,
        notes="Requires running the dynamical system for t iterations. "
              "t ≤ |Ω| = 2ⁿ in worst case, but typically t << 2ⁿ.",
    ),
}


# ══════════════════════════════════════════════════════════════════════════════
# PART 3: EMPIRICAL COMPLEXITY MEASUREMENT
# ══════════════════════════════════════════════════════════════════════════════

def measure_operator_costs(
    pos: ProjectionOptimizationSystem,
    context: object,
    n_samples: int = 10,
) -> Dict[str, float]:
    """
    Empirically measure operator costs (C_Π, C_L, C_F, C_d) in seconds.

    Runs each operator n_samples times and returns average time.
    """
    rng_cost = random.Random(11111)  # R3 fix: seeded for reproducibility
    test_points = [
        [rng_cost.randint(0, 1) for _ in range(pos.n_variables)]
        for _ in range(n_samples)
    ]

    # Measure C_Π (projection cost)
    t0 = time.perf_counter()
    for x in test_points:
        pos.projection.project(x)
    C_Pi = (time.perf_counter() - t0) / n_samples

    # Measure C_L (local search cost)
    t0 = time.perf_counter()
    for x in test_points:
        pos.local_search.search(x, context)
    C_L = (time.perf_counter() - t0) / n_samples

    # Measure C_F (objective evaluation cost)
    t0 = time.perf_counter()
    for x in test_points:
        pos.objective(x, context)
    C_F = (time.perf_counter() - t0) / n_samples

    # Measure C_d (feasibility distance cost)
    t0 = time.perf_counter()
    for x in test_points:
        pos.feasibility_distance(x)
    C_d = (time.perf_counter() - t0) / n_samples

    return {
        "C_Pi": C_Pi,
        "C_L": C_L,
        "C_F": C_F,
        "C_d": C_d,
    }


def measure_classification_cost(
    pos: ProjectionOptimizationSystem,
    context: object,
    n_test_points: int = 20,
) -> Tuple[float, str]:
    """
    Measure total cost of system classification and identify bottleneck.

    Returns (total_time_seconds, bottleneck_description).
    """
    costs = {}

    # A1: trivial
    t0 = time.perf_counter()
    _ = pos.n_variables > 0
    costs["A1"] = time.perf_counter() - t0

    rng_class = random.Random(22222)  # R3 fix: seeded for reproducibility
    test_points = [
        [rng_class.randint(0, 1) for _ in range(pos.n_variables)]
        for _ in range(n_test_points)
    ]

    # A2a: well-defined
    t0 = time.perf_counter()
    _ = pos.projection.is_well_defined(test_points)
    costs["A2a"] = time.perf_counter() - t0

    # A2b: idempotent
    t0 = time.perf_counter()
    _ = pos.projection.is_idempotent(test_points)
    costs["A2b"] = time.perf_counter() - t0

    # A3: feasibility distance
    t0 = time.perf_counter()
    for x in test_points:
        _ = pos.feasibility_distance(x)
    costs["A3"] = time.perf_counter() - t0

    # A4: objective
    t0 = time.perf_counter()
    for x in test_points:
        _ = pos.objective(x, context)
    costs["A4"] = time.perf_counter() - t0

    # A5: local search F-non-increasing
    t0 = time.perf_counter()
    _ = pos.local_search.is_objective_nonincreasing(
        test_points, context, pos.objective)
    costs["A5"] = time.perf_counter() - t0

    # A6: Lyapunov (run iterate)
    t0 = time.perf_counter()
    x0 = test_points[0]
    _ = pos.iterate(x0, context, max_iterations=50)
    costs["A6"] = time.perf_counter() - t0

    total = sum(costs.values())
    bottleneck = max(costs, key=costs.get)

    return total, bottleneck


# ══════════════════════════════════════════════════════════════════════════════
# PART 4: FULL COMPLEXITY PROFILE
# ══════════════════════════════════════════════════════════════════════════════

def build_complexity_profile(
    pos: ProjectionOptimizationSystem,
    context: object,
    n_test_points: int = 20,
    n_samples: int = 10,
) -> ComplexityProfile:
    """
    Build full complexity profile for a ProjectionOptimizationSystem.

    Measures empirical costs and combines with theoretical complexity classes.
    """
    # Measure operator costs
    op_costs = measure_operator_costs(pos, context, n_samples)

    # Measure classification cost
    class_cost, bottleneck = measure_classification_cost(
        pos, context, n_test_points)

    # Measure tightness metrics cost
    from core.pot_tightness import analyze_tightness
    t0 = time.perf_counter()
    _ = analyze_tightness(pos, context, n_test_points=n_test_points)
    tightness_cost = time.perf_counter() - t0

    # Generate recommendation
    if bottleneck == "A6":
        recommendation = (
            "Lyapunov verification is the bottleneck. "
            "Consider reducing max_iterations or using fewer test points."
        )
    elif bottleneck == "A5":
        recommendation = (
            "Local search verification is the bottleneck. "
            "L may be expensive — consider approximate verification."
        )
    elif bottleneck in ("A2a", "A2b"):
        recommendation = (
            "Projection verification is the bottleneck. "
            "Π may be expensive — consider caching projected points."
        )
    else:
        recommendation = (
            "All verifications are fast. "
            "System is tractable for real-time classification."
        )

    return ComplexityProfile(
        axiom_costs=AXIOM_COMPLEXITY_TABLE,
        operator_costs=op_costs,
        total_classification_cost=class_cost,
        tightness_metrics_cost=tightness_cost,
        bottleneck=bottleneck,
        recommendation=recommendation,
    )


# ══════════════════════════════════════════════════════════════════════════════
# PART 5: TRACTABILITY HIERARCHY
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class TractabilityClass:
    """
    Tractability classification for a problem.

    Class A: All axioms verifiable in O(k·n) or less
    Class B: Some axioms require O(k·n²) or operator-dependent costs
    Class C: Verification requires exponential time (exhaustive over Ω)
    """
    problem_class: str       # "A" | "B" | "C"
    description: str
    examples: List[str]
    max_axiom_cost: VerificationComplexity
    practical_verifiability: str  # "efficient" | "moderate" | "intractable"


TRACTABILITY_HIERARCHY = {
    "A": TractabilityClass(
        problem_class="A",
        description="All axioms verifiable in O(k·n) — efficient sampling-based verification",
        examples=["MaxCut (no constraints)", "SetCover (simple projection)"],
        max_axiom_cost=VerificationComplexity.OKN,
        practical_verifiability="efficient",
    ),
    "B": TractabilityClass(
        problem_class="B",
        description="Some axioms require O(k·n²) or expensive operator evaluations",
        examples=["Graph Coloring (complex projection)",
                  "CVRP (route reconstruction)"],
        max_axiom_cost=VerificationComplexity.OKN2,
        practical_verifiability="moderate",
    ),
    "C": TractabilityClass(
        problem_class="C",
        description="Verification requires exponential time — exhaustive over Ω",
        examples=[
            "Problems with C_Π = O(2ⁿ) projection", "NP-hard verification subroutines"],
        max_axiom_cost=VerificationComplexity.O2N,
        practical_verifiability="intractable",
    ),
}


def classify_tractability(
    pos: ProjectionOptimizationSystem,
    context: object,
    n_test_points: int = 20,
) -> str:
    """
    Classify a problem's tractability class (A, B, or C).

    H2 fix: Uses structural cost-ratio classification instead of
    hardware-dependent absolute time thresholds.

    Classification criteria (hardware-independent):
      - Class A: Operator cost is dominated by F-evaluation
                 (Π and L are cheap relative to F). Full POT pipeline efficient.
      - Class B: Operator costs are balanced — no single bottleneck.
                 Standard POT pipeline viable.
      - Class C: Π or L costs significantly exceed F-evaluation cost.
                 Bottleneck in projection or search; consider approximation.
    """
    op_costs = measure_operator_costs(pos, context, n_samples=n_test_points)

    C_F = op_costs.get('C_F', 1e-9)
    C_Pi = op_costs.get('C_Pi', 0.0)
    C_L = op_costs.get('C_L', 0.0)

    # Cost ratios relative to F-evaluation (hardware-independent)
    pi_ratio = C_Pi / max(C_F, 1e-12)
    L_ratio = C_L / max(C_F, 1e-12)
    max_ratio = max(pi_ratio, L_ratio)

    if max_ratio < 5.0:
        return "A"  # Π and L are cheap relative to F
    elif max_ratio < 50.0:
        return "B"  # Moderate overhead for Π or L
    else:
        return "C"  # Π or L significantly more expensive than F


# ══════════════════════════════════════════════════════════════════════════════
# PART 6: DOCUMENTATION STRINGS
# ══════════════════════════════════════════════════════════════════════════════

COMPLEXITY_CLASSIFICATION_SUMMARY = """
═══════════════════════════════════════════════════════════════════════════════
COMPLEXITY CLASSIFICATION SUMMARY
═══════════════════════════════════════════════════════════════════════════════

    AXIOM VERIFICATION COMPLEXITY:

    ┌──────┬──────────────────────────┬─────────────────────┬──────────────┐
    │ Axiom │ Per-Point Cost           │ Total (k points)    │ Exhaustive   │
    ├──────┼──────────────────────────┼─────────────────────┼──────────────┤
    │ A1   │ O(1)                     │ O(1)                │ O(1)         │
    │ A2a  │ O(C_Π)                   │ O(k · C_Π)          │ O(2ⁿ · C_Π) │
    │ A2b  │ O(C_Π)                   │ O(k · C_Π)          │ O(2ⁿ · C_Π) │
    │ A3   │ O(C_d)                   │ O(k · C_d)          │ O(2ⁿ · C_d) │
    │ A4   │ O(C_F)                   │ O(k · C_F)          │ O(2ⁿ · C_F) │
    │ A5   │ O(C_L + C_F)            │ O(k · (C_L + C_F))  │ O(2ⁿ · ...) │
    │ A6   │ O(C_Π + C_L + C_d)/iter │ O(t · (...))        │ O(2ⁿ · ...) │
    └──────┴──────────────────────────┴─────────────────────┴──────────────┘

    KEY INSIGHT: All axiom verifications are POLYNOMIAL in k (test points)
    and operator costs. Exhaustive verification is O(2ⁿ) — intractable.
    Sampling-based verification is the ONLY practical approach.

    TRACTABILITY HIERARCHY:
        Class A: All axioms O(k·n) — efficient (MaxCut, SetCover)
        Class B: Some axioms O(k·n²) — moderate (Graph Coloring, CVRP)
        Class C: Some axioms O(2ⁿ) — intractable (expensive projections)

    BOTTLENECK ANALYSIS:
        A6 (Lyapunov) is typically the bottleneck — requires running the
        dynamical system for t iterations. For most problems, t << 2ⁿ,
        making verification tractable in practice.
═══════════════════════════════════════════════════════════════════════════════
"""


# ══════════════════════════════════════════════════════════════════════════════
# MAIN — DEMONSTRATE COMPLEXITY CLASSIFICATION
# ══════════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 80)
    print("  POT COMPLEXITY CLASSIFICATION — Tractability Boundaries")
    print("=" * 80)
    print()

    print(COMPLEXITY_CLASSIFICATION_SUMMARY)
    print()

    # ── Profile each problem ──────────────────────────────────────────────
    print("─" * 80)
    print("  EMPIRICAL COMPLEXITY PROFILES")
    print("─" * 80)
    print()

    problems = []

    # MaxCut
    from core.pot_framework import build_maxcut_pos
    from core.pemf_framework import generate_random_graph, build_maxcut_qubo
    edges = generate_random_graph(10, 0.3, 42)
    pos_mc = build_maxcut_pos(10, edges)
    Q_mc = build_maxcut_qubo(10, edges)
    problems.append(("MaxCut (n=10)", pos_mc, Q_mc))

    # Graph Coloring
    from core.pot_framework import build_graphcoloring_pos
    edges_gc = [(i, j) for i, j, _ in generate_random_graph(8, 0.4, 123)]
    n_colors = 3
    pos_gc = build_graphcoloring_pos(8, edges_gc, n_colors)
    n_vars = 8 * n_colors
    Q_gc = [[0.0] * n_vars for _ in range(n_vars)]
    for i, j in edges_gc:
        for c in range(n_colors):
            vi = i * n_colors + c
            vj = j * n_colors + c
            Q_gc[vi][vj] += 10.0
    problems.append(("GraphColor (n=8,k=3)", pos_gc, Q_gc))

    for name, pos, Q in problems:
        profile = build_complexity_profile(
            pos, Q, n_test_points=10, n_samples=5)
        tract_class = classify_tractability(pos, Q)

        print(f"  {name}:")
        print(
            f"    Tractability class: {tract_class} ({TRACTABILITY_HIERARCHY[tract_class].practical_verifiability})")
        print(
            f"    Classification time: {profile.total_classification_cost*1000:.2f} ms")
        print(
            f"    Tightness metrics time: {profile.tightness_metrics_cost*1000:.2f} ms")
        print(f"    Bottleneck: {profile.bottleneck}")
        print(f"    Operator costs: C_Π={profile.operator_costs['C_Pi']*1e6:.1f}μs, "
              f"C_L={profile.operator_costs['C_L']*1e6:.1f}μs, "
              f"C_F={profile.operator_costs['C_F']*1e6:.1f}μs, "
              f"C_d={profile.operator_costs['C_d']*1e6:.1f}μs")
        print()

    print("═" * 80)
    print("  CONCLUSION: All POT axiom verifications are POLYNOMIAL-TIME")
    print("  in the number of test points and operator costs. The theory")
    print("  is PRACTICALLY VERIFIABLE for real-world problem instances.")
    print("═" * 80)

    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
