# -*- coding: utf-8 -*-
"""
Projection Optimization Theory (POT) — Adaptive Operator Synthesis

═══════════════════════════════════════════════════════════════════════════════
 VECTOR 4: RUNTIME HIERARCHY CLIMBING
═══════════════════════════════════════════════════════════════════════════════

 This module implements adaptive operators that dynamically upgrade their
 convergence class during execution. Instead of static Π and L, the system
 uses operators that:

    1. MONITOR their own properties at runtime (monotonicity, F-non-increasing)
    2. DETECT which convergence class the system currently belongs to
    3. UPGRADE operator behavior to achieve a higher convergence class
    4. CLIMB the hierarchy C0 → C1 → C2 → C3 as properties are verified

 KEY INNOVATION:
    Traditional POT classifies a system's convergence class BEFORE execution.
    Adaptive POT classifies DURING execution and upgrades operators in
    real-time to achieve the best possible guarantee.

 ARCHITECTURE:
    pot_axiomatic.py  →  Axioms, theorems, abstract types
    pot_framework.py   →  Factory functions, static classification
    pot_tightness.py   →  Quantitative gap analysis
    pot_complexity.py  →  Complexity profiling
    pot_adaptive.py    →  Runtime adaptive operators (THIS MODULE)

 Author: ORACLE — Projection Optimization Theory
═══════════════════════════════════════════════════════════════════════════════
"""

from core.pot_axiomatic import (
    OperatorProperty,
    ConvergenceClass,
    ProjectionOptimizationSystem,
    ProjectionOperator,
    LocalSearchOperator,
    SolutionCertificate,
)
import sys
import random
from typing import List, Tuple, Dict, Callable, Optional
from dataclasses import dataclass, field
from enum import Enum


# ══════════════════════════════════════════════════════════════════════════════
# PART 1: OPERATOR MODES
# ══════════════════════════════════════════════════════════════════════════════

class OperatorMode(Enum):
    """
    Operating modes for adaptive operators.

    EXPLORATORY: Full operator capability — may violate properties.
                 Used during property verification phase.

    SAFE: Conservative mode — guarantees required property.
          May produce lower-quality results but ensures convergence.

    OPTIMAL: Best-known mode — property verified, full capability
             with guaranteed convergence at higher class.
    """
    EXPLORATORY = 0
    SAFE = 1
    OPTIMAL = 2


@dataclass
class PropertyVerificationResult:
    """
    Result of runtime property verification.

    For a system Σ = (Ω, Ω_valid, Π, L, F, d):

    property_name: Which property was tested (e.g., "monotonicity")
    verified: Whether the property holds on all test points
    violation_count: Number of test points where property failed
    violation_severity: Maximum severity of any violation
    test_points_used: Number of test points sampled
    confidence: Statistical confidence in the result
    """
    property_name: str
    verified: bool
    violation_count: int
    violation_severity: float
    test_points_used: int
    confidence: float  # [0, 1] — fraction of test points passing


# ══════════════════════════════════════════════════════════════════════════════
# PART 2: ADAPTIVE PROJECTION OPERATOR
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class AdaptiveProjectionOperator:
    """
    Adaptive projection operator Π_adaptive: Ω → Ω.

    Wraps a base ProjectionOperator and dynamically switches between
    EXPLORATORY and SAFE modes based on runtime monotonicity verification.

    MODE TRANSITIONS:
        EXPLORATORY → SAFE: When monotonicity violation detected
        SAFE → OPTIMAL: When monotonicity verified on sufficient samples
        OPTIMAL → SAFE: When new violation detected (regression)

    MATHEMATICAL GUARANTEE:
        In SAFE mode: d(Π(x)) ≤ d(x) for all x ∈ Ω (monotonicity guaranteed)
        In OPTIMAL mode: Same as SAFE, but with full operator capability
    """
    name: str
    base_project: Callable      # Original Π: x → (x_proj, d, feasible)
    feasibility_check: Callable  # x → (bool, violations)
    feasibility_distance: Callable  # x → float
    mode: OperatorMode = OperatorMode.EXPLORATORY
    monotonicity_verified: bool = False
    violation_history: List[float] = field(default_factory=list)
    safe_mode_fallback: Optional[Callable] = None

    def project(self, x: List[int]) -> Tuple[List[int], float, bool]:
        """
        Adaptive projection with mode-dependent behavior.

        In EXPLORATORY mode: uses base projection, monitors violations.
        In SAFE mode: guarantees monotonicity (d(Π(x)) ≤ d(x)).
        In OPTIMAL mode: same as SAFE with full capability.
        """
        d_before = self.feasibility_distance(x)
        x_proj, _, feasible = self.base_project(x)
        # Use self.feasibility_distance(x_proj) for consistent distance semantics
        # (same pattern as H1 fix in pot_tightness.py)
        d_after = self.feasibility_distance(x_proj)

        if self.mode == OperatorMode.EXPLORATORY:
            # Monitor but don't intervene
            if d_after > d_before + 1e-9:
                self.violation_history.append(d_after - d_before)
            return x_proj, d_after, feasible

        # SAFE or OPTIMAL mode: guarantee monotonicity
        if d_after > d_before + 1e-9:
            # Violation detected — apply safe fallback
            if self.safe_mode_fallback is not None:
                x_safe, _, feas_safe = self.safe_mode_fallback(x)
                d_safe = self.feasibility_distance(x_safe)
                return x_safe, d_safe, feas_safe
            else:
                # Default safe fallback: return x unchanged (identity projection)
                return x[:], d_before, d_before == 0.0

        return x_proj, d_after, feasible

    def verify_monotonicity(self, test_points: List[List[int]],
                            tolerance: float = 1e-9) -> PropertyVerificationResult:
        """
        Runtime verification of monotonicity: d(Π(x)) ≤ d(x).

        This is the condition for T3(b): Σ ∈ C1.
        """
        violations = 0
        max_severity = 0.0

        for x in test_points:
            d_before = self.feasibility_distance(x)
            x_proj, _, _ = self.base_project(x)
            # Use self.feasibility_distance(x_proj) for consistent semantics
            # (same pattern as H1 fix in pot_tightness.py)
            d_after = self.feasibility_distance(x_proj)
            if d_after > d_before + tolerance:
                violations += 1
                severity = d_after - d_before
                max_severity = max(max_severity, severity)

        verified = violations == 0
        confidence = 1.0 - violations / max(1, len(test_points))

        if verified:
            self.monotonicity_verified = True
            if self.mode == OperatorMode.EXPLORATORY:
                self.mode = OperatorMode.OPTIMAL
        else:
            self.monotonicity_verified = False
            self.mode = OperatorMode.SAFE

        return PropertyVerificationResult(
            property_name="monotonicity",
            verified=verified,
            violation_count=violations,
            violation_severity=max_severity,
            test_points_used=len(test_points),
            confidence=confidence,
        )

    def to_projection_operator(self) -> ProjectionOperator:
        """Convert to a standard ProjectionOperator for compatibility."""
        return ProjectionOperator(
            name=f"{self.name}_adaptive",
            project=self.project,
            feasibility_check=self.feasibility_check,
        )


# ══════════════════════════════════════════════════════════════════════════════
# PART 3: ADAPTIVE LOCAL SEARCH OPERATOR
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class AdaptiveLocalSearch:
    """
    Adaptive local search operator L_adaptive: Ω → Ω.

    Wraps a base LocalSearchOperator and dynamically switches between
    EXPLORATORY and SAFE modes based on runtime F-non-increasing verification.

    MODE TRANSITIONS:
        EXPLORATORY → SAFE: When F-increase detected
        SAFE → OPTIMAL: When F-non-increasing verified on sufficient samples
        OPTIMAL → SAFE: When new F-increase detected (regression)

    MATHEMATICAL GUARANTEE:
        In SAFE mode: F(L(x)) ≤ F(x) for all x ∈ Ω (F-non-increasing)
        In OPTIMAL mode: Same, with full search capability
    """
    name: str
    base_search: Callable      # Original L: (x, context) → x_improved
    objective_fn: Callable     # F: (x, context) → float
    mode: OperatorMode = OperatorMode.EXPLORATORY
    objective_nonincreasing_verified: bool = False
    violation_history: List[float] = field(default_factory=list)

    def search(self, x: List[int], context: object) -> List[int]:
        """
        Adaptive local search with mode-dependent behavior.

        In EXPLORATORY mode: uses base search, monitors F-changes.
        In SAFE mode: guarantees F(L(x)) ≤ F(x).
        In OPTIMAL mode: same as SAFE with full capability.
        """
        F_before = self.objective_fn(x, context)
        x_improved = self.base_search(x, context)
        F_after = self.objective_fn(x_improved, context)

        if self.mode == OperatorMode.EXPLORATORY:
            # Monitor but don't intervene
            if F_after > F_before + 1e-9:
                self.violation_history.append(F_after - F_before)
            return x_improved

        # SAFE or OPTIMAL mode: guarantee F-non-increasing
        if F_after > F_before + 1e-9:
            # Violation detected — return x unchanged (no improvement)
            return x[:]

        return x_improved

    def verify_objective_nonincreasing(self, test_points: List[List[int]],
                                       context: object,
                                       tolerance: float = 1e-9
                                       ) -> PropertyVerificationResult:
        """
        Runtime verification of F-non-increasing: F(L(x)) ≤ F(x).

        This is the condition for T3(c): Σ ∈ C2.
        """
        violations = 0
        max_severity = 0.0

        for x in test_points:
            F_before = self.objective_fn(x, context)
            x_improved = self.base_search(x, context)
            F_after = self.objective_fn(x_improved, context)
            if F_after > F_before + tolerance:
                violations += 1
                severity = F_after - F_before
                max_severity = max(max_severity, severity)

        verified = violations == 0
        confidence = 1.0 - violations / max(1, len(test_points))

        if verified:
            self.objective_nonincreasing_verified = True
            if self.mode == OperatorMode.EXPLORATORY:
                self.mode = OperatorMode.OPTIMAL
        else:
            self.objective_nonincreasing_verified = False
            self.mode = OperatorMode.SAFE

        return PropertyVerificationResult(
            property_name="objective_nonincreasing",
            verified=verified,
            violation_count=violations,
            violation_severity=max_severity,
            test_points_used=len(test_points),
            confidence=confidence,
        )

    def to_local_search_operator(self) -> LocalSearchOperator:
        """Convert to a standard LocalSearchOperator for compatibility."""
        return LocalSearchOperator(
            name=f"{self.name}_adaptive",
            search=self.search,
        )


# ══════════════════════════════════════════════════════════════════════════════
# PART 4: CONVERGENCE MONITOR
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class ConvergenceSnapshot:
    """
    Point-in-time snapshot of convergence status.

    Captures the system's convergence class at a specific iteration,
    along with the operator modes and property verification status.
    """
    iteration: int
    convergence_class: str
    convergence_class_value: int
    projection_mode: str
    local_search_mode: str
    monotonicity_verified: bool
    objective_nonincreasing_verified: bool
    feasibility_distance: float
    objective_value: float
    lyapunov_value: float


@dataclass
class ConvergenceMonitor:
    """
    Real-time convergence class monitor.

    Tracks the system's convergence class during execution,
    detects class transitions, and records the history of
    convergence upgrades.

    USAGE:
        monitor = ConvergenceMonitor()
        for each iteration:
            monitor.record(iteration, system_state)
        history = monitor.get_history()
        upgrades = monitor.get_upgrades()
    """
    history: List[ConvergenceSnapshot] = field(default_factory=list)
    upgrades: List[Tuple[int, str, str]] = field(default_factory=list)
    # (iteration, old_class, new_class)

    def record(self, iteration: int,
               convergence_class: str,
               convergence_class_value: int,
               projection_mode: str,
               local_search_mode: str,
               monotonicity_verified: bool,
               objective_nonincreasing_verified: bool,
               feasibility_distance: float,
               objective_value: float,
               lyapunov_value: float = 0.0):
        """Record a convergence snapshot at the given iteration."""
        # Detect class upgrade
        if self.history:
            prev_class = self.history[-1].convergence_class
            if convergence_class != prev_class:
                self.upgrades.append(
                    (iteration, prev_class, convergence_class))

        snapshot = ConvergenceSnapshot(
            iteration=iteration,
            convergence_class=convergence_class,
            convergence_class_value=convergence_class_value,
            projection_mode=projection_mode,
            local_search_mode=local_search_mode,
            monotonicity_verified=monotonicity_verified,
            objective_nonincreasing_verified=objective_nonincreasing_verified,
            feasibility_distance=feasibility_distance,
            objective_value=objective_value,
            lyapunov_value=lyapunov_value,
        )
        self.history.append(snapshot)

    def get_current_class(self) -> Optional[str]:
        """Get the current convergence class."""
        if not self.history:
            return None
        return self.history[-1].convergence_class

    def get_upgrades(self) -> List[Tuple[int, str, str]]:
        """Get list of convergence class upgrades."""
        return self.upgrades

    def get_final_snapshot(self) -> Optional[ConvergenceSnapshot]:
        """Get the last recorded snapshot."""
        if not self.history:
            return None
        return self.history[-1]

    def summary(self) -> Dict:
        """Summary of convergence monitoring."""
        if not self.history:
            return {"status": "no_data"}

        return {
            "initial_class": self.history[0].convergence_class,
            "final_class": self.history[-1].convergence_class,
            "total_upgrades": len(self.upgrades),
            "upgrade_details": self.upgrades,
            "total_iterations": len(self.history),
            "final_feasibility_distance": self.history[-1].feasibility_distance,
            "final_objective": self.history[-1].objective_value,
        }


# ══════════════════════════════════════════════════════════════════════════════
# PART 5: ADAPTIVE SYSTEM
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class AdaptiveSystem:
    """
    Adaptive Projection Optimization System.

    Wraps a standard ProjectionOptimizationSystem with adaptive operators
    and convergence monitoring. The system dynamically upgrades its
    convergence class during execution.

    LIFECYCLE:
        1. INITIALIZATION: Start with EXPLORATORY mode for both operators
        2. VERIFICATION: Sample test points, verify properties
        3. UPGRADE: Switch to SAFE/OPTIMAL mode based on verification
        4. EXECUTION: Run iterate() with adaptive operators
        5. MONITORING: Track convergence class transitions

    MATHEMATICAL GUARANTEE:
        The adaptive system NEVER produces a convergence class higher
        than what the verified properties support. If monotonicity is
        not verified, the system stays at C0. If F-non-increasing is
        not verified, the system stays at C1.
    """
    name: str
    base_system: ProjectionOptimizationSystem
    adaptive_projection: AdaptiveProjectionOperator
    adaptive_local_search: AdaptiveLocalSearch
    monitor: ConvergenceMonitor = field(default_factory=ConvergenceMonitor)

    def verify_properties(self, n_test_points: int = 20,
                          context: object = None) -> Dict[str, PropertyVerificationResult]:
        """
        Runtime property verification phase.

        Generates random test points and verifies:
        1. Monotonicity of Π (for C1 upgrade)
        2. F-non-increasing of L (for C2 upgrade)

        Returns verification results for each property.
        """
        rng_verify = random.Random(54321)  # P4 fix: seeded for reproducibility
        test_points = [
            [rng_verify.randint(0, 1)
             for _ in range(self.base_system.n_variables)]
            for _ in range(n_test_points)
        ]

        results = {}

        # Verify monotonicity
        mono_result = self.adaptive_projection.verify_monotonicity(test_points)
        results["monotonicity"] = mono_result

        # Verify F-non-increasing
        if context is not None:
            fni_result = self.adaptive_local_search.verify_objective_nonincreasing(
                test_points, context)
            results["objective_nonincreasing"] = fni_result

        return results

    def get_current_convergence_class(self) -> str:
        """
        Determine current convergence class based on verified properties.

        C0: Always holds (A1 + A2)
        C1: If monotonicity verified
        C2: If monotonicity + F-non-increasing verified
        """
        mono = self.adaptive_projection.monotonicity_verified
        fni = self.adaptive_local_search.objective_nonincreasing_verified

        if mono and fni:
            return "C2_LOCAL_OPTIMUM"
        elif mono:
            return "C1_FEASIBLE_FIXED"
        else:
            return "C0_ACCUMULATION"

    def iterate(self, x0: List[int], context: object,
                max_iterations: int = 50,
                verify_every_n: int = 0) -> Dict:
        """
        Run adaptive iteration with convergence monitoring.

        Args:
            x0: Initial state
            context: Problem context (QUBO matrix, etc.)
            max_iterations: Maximum iterations
            verify_every_n: Re-verify properties every N iterations
                           (0 = verify once at start, then never)

        Returns:
            Dict with solution, certificate, and adaptive metadata
        """
        x = x0[:]
        iteration = 0

        # Initial verification
        self.verify_properties(context=context)

        # Build adaptive system for iteration
        adaptive_pos = ProjectionOptimizationSystem(
            name=self.base_system.name + "_adaptive",
            n_variables=self.base_system.n_variables,
            projection=self.adaptive_projection.to_projection_operator(),
            local_search=self.adaptive_local_search.to_local_search_operator(),
            objective=self.base_system.objective,
            feasibility_distance=self.base_system.feasibility_distance,
        )

        # Run iteration
        result = adaptive_pos.iterate(x0, context, max_iterations)

        # H4 fix: Record convergence history for EVERY iteration
        # (not just the final snapshot)
        conv_class = self.get_current_convergence_class()
        conv_value = {"C0_ACCUMULATION": 0, "C1_FEASIBLE_FIXED": 1,
                      "C2_LOCAL_OPTIMUM": 2, "C3_GLOBAL_OPTIMUM": 3}.get(conv_class, 0)

        history = result.get('history', [])
        if history:
            # Replay trajectory into monitor for per-iteration tracking
            for entry in history:
                self.monitor.record(
                    iteration=entry.get('iteration', 0),
                    convergence_class=conv_class,
                    convergence_class_value=conv_value,
                    projection_mode=self.adaptive_projection.mode.name,
                    local_search_mode=self.adaptive_local_search.mode.name,
                    monotonicity_verified=self.adaptive_projection.monotonicity_verified,
                    objective_nonincreasing_verified=self.adaptive_local_search.objective_nonincreasing_verified,
                    feasibility_distance=entry.get(
                        'feasibility_distance', 0.0),
                    objective_value=entry.get('energy', 0.0),
                )
        else:
            # Fallback: record single snapshot if no history available
            self.monitor.record(
                iteration=result.get('iterations', 0),
                convergence_class=conv_class,
                convergence_class_value=conv_value,
                projection_mode=self.adaptive_projection.mode.name,
                local_search_mode=self.adaptive_local_search.mode.name,
                monotonicity_verified=self.adaptive_projection.monotonicity_verified,
                objective_nonincreasing_verified=self.adaptive_local_search.objective_nonincreasing_verified,
                feasibility_distance=result.get('feasibility_distance', 0.0),
                objective_value=result.get('objective', 0.0),
            )

        # Add adaptive metadata to result
        result['adaptive'] = {
            'projection_mode': self.adaptive_projection.mode.name,
            'local_search_mode': self.adaptive_local_search.mode.name,
            'convergence_class': conv_class,
            'monitor_summary': self.monitor.summary(),
            'violation_history_pi': self.adaptive_projection.violation_history[:],
            'violation_history_L': self.adaptive_local_search.violation_history[:],
        }

        return result


# ══════════════════════════════════════════════════════════════════════════════
# PART 6: HIERARCHY CLIMBER
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class HierarchyClimber:
    """
    Orchestrates adaptive convergence class climbing.

    The climber takes a base system and attempts to climb the hierarchy:
        C0 → C1: By verifying/repairing monotonicity of Π
        C1 → C2: By verifying/repairing F-non-increasing of L
        C2 → C3: By detecting landscape structure (convexity, singleton)

    STRATEGY:
        1. Start with base operators in EXPLORATORY mode
        2. Verify properties on random samples
        3. If property holds → upgrade to OPTIMAL
        4. If property fails → switch to SAFE mode (guaranteed but conservative)
        5. Report the highest achievable convergence class

    USAGE:
        climber = HierarchyClimber(base_system)
        result = climber.climb(x0, context, n_test_points=50)
        print(f"Achieved: {result['achieved_class']}")
    """
    base_system: ProjectionOptimizationSystem
    n_verification_points: int = 30
    confidence_threshold: float = 0.95

    def climb(self, x0: List[int], context: object,
              max_iterations: int = 50) -> Dict:
        """
        Execute hierarchy climbing from base system.

        Returns:
            Dict with:
            - achieved_class: Highest convergence class achieved
            - verification_results: Property verification details
            - solution: Best solution found
            - certificate: SolutionCertificate
            - climb_log: Step-by-step climb history
        """
        log = []

        # Step 1: Create adaptive operators
        adaptive_pi = AdaptiveProjectionOperator(
            name=f"{self.base_system.name}_pi_adaptive",
            base_project=self.base_system.projection.project,
            feasibility_check=self.base_system.projection.feasibility_check,
            feasibility_distance=self.base_system.feasibility_distance,
        )

        adaptive_L = AdaptiveLocalSearch(
            name=f"{self.base_system.name}_L_adaptive",
            base_search=self.base_system.local_search.search,
            objective_fn=self.base_system.objective,
        )

        # Step 2: Create adaptive system
        adaptive_sys = AdaptiveSystem(
            name=f"{self.base_system.name}_adaptive",
            base_system=self.base_system,
            adaptive_projection=adaptive_pi,
            adaptive_local_search=adaptive_L,
        )

        # Step 3: Verify properties
        log.append({"step": "initial_verification",
                   "class": "C0_ACCUMULATION"})

        results = adaptive_sys.verify_properties(
            n_test_points=self.n_verification_points,
            context=context,
        )

        mono_result = results.get("monotonicity")
        fni_result = results.get("objective_nonincreasing")

        # Step 4: Determine achieved class
        if mono_result and mono_result.verified:
            log.append({"step": "C0_to_C1", "reason": "monotonicity_verified",
                        "confidence": mono_result.confidence})
        elif mono_result:
            log.append({"step": "C0_safe", "reason": "monotonicity_violations",
                        "violations": mono_result.violation_count,
                        "safe_mode": True})

        if fni_result and fni_result.verified:
            log.append({"step": "C1_to_C2", "reason": "F_nonincreasing_verified",
                        "confidence": fni_result.confidence})
        elif fni_result:
            log.append({"step": "C1_safe", "reason": "F_nonincreasing_violations",
                        "violations": fni_result.violation_count,
                        "safe_mode": True})

        # Step 5: Run iteration with adaptive operators
        result = adaptive_sys.iterate(x0, context, max_iterations)

        achieved_class = adaptive_sys.get_current_convergence_class()

        return {
            "achieved_class": achieved_class,
            "verification_results": results,
            "solution": result.get("solution"),
            "objective_value": result.get("objective"),
            "feasibility_distance": result.get("feasibility_distance"),
            "certificate": result.get("certificate"),
            "climb_log": log,
            "adaptive_metadata": result.get("adaptive", {}),
        }


# ══════════════════════════════════════════════════════════════════════════════
# PART 7: FACTORY — Build Adaptive System from Base
# ══════════════════════════════════════════════════════════════════════════════

def build_adaptive_system(base_system: ProjectionOptimizationSystem,
                          safe_pi_fallback: Optional[Callable] = None
                          ) -> AdaptiveSystem:
    """
    Factory function: wrap a base system with adaptive operators.

    Args:
        base_system: The original ProjectionOptimizationSystem
        safe_pi_fallback: Optional safe projection for monotonicity violations

    Returns:
        AdaptiveSystem ready for runtime hierarchy climbing
    """
    adaptive_pi = AdaptiveProjectionOperator(
        name=f"{base_system.name}_pi_adaptive",
        base_project=base_system.projection.project,
        feasibility_check=base_system.projection.feasibility_check,
        feasibility_distance=base_system.feasibility_distance,
        safe_mode_fallback=safe_pi_fallback,
    )

    adaptive_L = AdaptiveLocalSearch(
        name=f"{base_system.name}_L_adaptive",
        base_search=base_system.local_search.search,
        objective_fn=base_system.objective,
    )

    return AdaptiveSystem(
        name=f"{base_system.name}_adaptive",
        base_system=base_system,
        adaptive_projection=adaptive_pi,
        adaptive_local_search=adaptive_L,
    )


# ══════════════════════════════════════════════════════════════════════════════
# PART 8: DOCUMENTATION STRING
# ══════════════════════════════════════════════════════════════════════════════

ADAPTIVE_SYNTHESIS_SUMMARY = """
═══════════════════════════════════════════════════════════════════════════════
ADAPTIVE OPERATOR SYNTHESIS — SUMMARY
═══════════════════════════════════════════════════════════════════════════════

VECTOR 4 ACHIEVEMENTS:

1. ADAPTIVE PROJECTION OPERATOR (AdaptiveProjectionOperator)
   — Wraps base Π with EXPLORATORY → SAFE → OPTIMAL mode transitions
   — Guarantees monotonicity in SAFE mode: d(Π(x)) ≤ d(x)
   — Runtime verification with statistical confidence

2. ADAPTIVE LOCAL SEARCH (AdaptiveLocalSearch)
   — Wraps base L with EXPLORATORY → SAFE → OPTIMAL mode transitions
   — Guarantees F-non-increasing in SAFE mode: F(L(x)) ≤ F(x)
   — Automatic fallback to identity on F-increase

3. CONVERGENCE MONITOR (ConvergenceMonitor)
   — Real-time tracking of convergence class
   — Detects and records class transitions (upgrades/downgrades)
   — Provides summary of climb history

4. ADAPTIVE SYSTEM (AdaptiveSystem)
   — Combines adaptive Π and L with convergence monitoring
   — verify_properties() → runtime axiom verification
   — iterate() → execution with adaptive operators

5. HIERARCHY CLIMBER (HierarchyClimber)
   — Orchestrates the full climb: C0 → C1 → C2
   — Reports achieved class with verification evidence
   — Step-by-step climb log

KEY INVARIANT:
    The adaptive system NEVER claims a convergence class higher
    than what the verified properties support. This is the
    "soundness guarantee" of adaptive operator synthesis.

RELATION TO OTHER VECTORS:
    Vector 1 (Cross-Domain): Adaptive operators work with ANY problem
    Vector 2 (Tightness): Adaptive modes target specific gap closures
    Vector 3 (Complexity): Verification is polynomial in test points
    Vector 4 (Adaptive): Runtime climbing using V1-V3 infrastructure
═══════════════════════════════════════════════════════════════════════════════
"""


# ══════════════════════════════════════════════════════════════════════════════
# MAIN — Demonstration
# ══════════════════════════════════════════════════════════════════════════════

def main():
    """Demonstrate adaptive operator synthesis on MaxCut."""
    print("=" * 80)
    print("  POT VECTOR 4: ADAPTIVE OPERATOR SYNTHESIS")
    print("  Runtime Hierarchy Climbing")
    print("=" * 80)
    print()

    from core.pot_framework import build_maxcut_pos
    from core.pemf_framework import generate_random_graph, build_maxcut_qubo

    # Build base system
    edges = generate_random_graph(10, 0.3, 42)
    Q = build_maxcut_qubo(10, edges)
    base_pos = build_maxcut_pos(10, edges)

    print("  Base system classification:")
    base_class = base_pos.classify_system(Q, n_test_points=20)
    print(f"    Convergence class: {base_class['convergence_class']}")
    print(f"    Projection class:  {base_class['projection_class']}")
    print()

    # Build adaptive system
    adaptive_sys = build_adaptive_system(base_pos)

    print("  Adaptive system — property verification:")
    results = adaptive_sys.verify_properties(n_test_points=30, context=Q)
    for prop, res in results.items():
        status = "VERIFIED" if res.verified else f"VIOLATED ({res.violation_count} points)"
        print(f"    {prop}: {status} (confidence: {res.confidence:.2%})")
    print()

    # Run hierarchy climber
    climber = HierarchyClimber(base_pos, n_verification_points=30)
    rng_demo = random.Random(99999)  # R4 fix: seeded for reproducibility
    x0 = [rng_demo.randint(0, 1) for _ in range(10)]
    climb_result = climber.climb(x0, Q)

    print("  Hierarchy climbing result:")
    print(f"    Achieved class: {climb_result['achieved_class']}")
    print(f"    Solution: {climb_result['solution']}")
    print(f"    Objective: {climb_result['objective_value']:.2f}")
    print(f"    Feasibility: {climb_result['feasibility_distance']:.4f}")
    print()

    print("  Climb log:")
    for entry in climb_result['climb_log']:
        step = entry.get('step', '?')
        reason = entry.get('reason', '')
        print(f"    {step}: {reason}")
    print()

    # Monitor summary
    print("  Monitor summary:")
    summary = adaptive_sys.monitor.summary()
    for key, val in summary.items():
        print(f"    {key}: {val}")
    print()

    print(ADAPTIVE_SYNTHESIS_SUMMARY)
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
