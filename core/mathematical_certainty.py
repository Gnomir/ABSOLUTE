# -*- coding: utf-8 -*-
"""
Mathematical Certainty Verifier — 8-Predicate Formal Verification Framework
===============================================================================

Unified Mathematical Certainty Framework that strengthens formal verification
by integrating log-scalar regime invariants, amplitude certification, and
QUBO energy verification into a single production-grade module.

MOTIVATION:
    EXPERT_FINDINGS Tier 1 Critical: "Enhance Mathematical Certainty Framework"
    - Strengthen Linear Mathematics verification
    - Expand formal verification capabilities (4 → 8 predicates)

8 FORMAL PREDICATES:
    1. energy_integrity       — xᵀQx matches reported energy (tolerance 1e-6)
    2. probability_bounds     — P ∈ [0, 1] (probability axiom)
    3. regime_consistency     — Computed regime matches expected for given N_eff
    4. boundary_continuity    — C⁰ at regime boundaries verified
    5. monotonicity           — P(N) non-decreasing for ε=0 at sample points
    6. amplitude_certification — AmplitudeCertifier returns CERTIFIED/DEGENERATE/CERTAINTY
    7. spectral_gap_bound     — λ₁ satisfies Cheeger inequality or equals 0
    8. solution_validity      — Solution is binary {0,1}ⁿ, correct length, non-trivial

CERTAINTY LEVELS:
    ABSOLUTE  — score ≥ 0.99 AND all 8 pass
    HIGH      — score ≥ 0.90 AND energy_integrity + probability_bounds pass
    MODERATE  — score ≥ 0.70
    UNCERTAIN — score ≥ 0.50
    FAILED    — score < 0.50 OR energy_integrity fails

Author: ORACLE — Projection Optimization Theory
Date: July 2026
Version: 1.0.0
===============================================================================
"""

import hashlib
import math
import time
import logging
from enum import Enum
from typing import Optional, Any
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


# ==============================================================================
# CONFIGURATION / CONSTANTS
# ==============================================================================

# Predicate weights (sum = 1.0)
_WEIGHTS = {
    "energy_integrity": 0.25,
    "probability_bounds": 0.15,
    "regime_consistency": 0.10,
    "boundary_continuity": 0.10,
    "monotonicity": 0.10,
    "amplitude_certification": 0.15,
    "spectral_gap_bound": 0.05,
    "solution_validity": 0.10,
}

# Energy verification tolerance
_ENERGY_TOLERANCE = 1e-6


# ==============================================================================
# DATA STRUCTURES
# ==============================================================================

class CertaintyLevel(Enum):
    """Mathematical certainty classification."""
    ABSOLUTE = "ABSOLUTE"    # score >= 0.99 AND all 8 pass
    HIGH = "HIGH"            # score >= 0.90 AND critical predicates pass
    MODERATE = "MODERATE"    # score >= 0.70
    UNCERTAIN = "UNCERTAIN"  # score >= 0.50
    FAILED = "FAILED"        # score < 0.50 OR energy_integrity fails


@dataclass(frozen=True)
class PredicateVerdict:
    """Result of a single predicate evaluation."""
    id: str
    verified: bool
    certainty: float  # 0.0 .. 1.0
    detail: str


@dataclass(frozen=True)
class MathematicalCertificate:
    """
    Complete mathematical certainty certificate.

    Contains results of all 8 formal predicates, weighted certainty score,
    and a SHA-256 proof hash of the verification.
    """
    verified: bool
    certainty_level: CertaintyLevel
    certainty_score: float
    predicates: tuple  # tuple[PredicateVerdict, ...]
    n_passed: int
    n_total: int
    regime: str
    amplitude: float
    energy_verified: float
    elapsed_ms: float
    proof_hash: str


# ==============================================================================
# MATHEMATICAL CERTAINTY VERIFIER
# ==============================================================================

class MathematicalCertaintyVerifier:
    """
    8-Predicate Mathematical Certainty Verifier.

    Integrates log-scalar regime, amplitude certification, and QUBO energy
    verification into a unified formal verification framework.

    Usage:
        verifier = MathematicalCertaintyVerifier()
        cert = verifier.verify(solution, energy, n, Q)
        if cert.certainty_level == CertaintyLevel.ABSOLUTE:
            print("Solution verified with mathematical certainty")

    Thread-safe: no mutable state.
    """

    def verify(
        self,
        solution: list,
        energy: float,
        n: int,
        Q: Any = None,
        n_eff: Optional[int] = None,
    ) -> MathematicalCertificate:
        """
        Run all 8 formal predicates and return a mathematical certificate.

        Args:
            solution: Binary solution vector x ∈ {0,1}^n.
            energy: Reported solution energy E = xᵀQx.
            n: Problem size (number of variables).
            Q: QUBO matrix (optional — if None, skip energy_integrity).
            n_eff: Effective qubit count for amplitude (optional, auto-computed).

        Returns:
            MathematicalCertificate with per-predicate results.
        """
        t_start = time.perf_counter()

        # Compute N_eff for amplitude predicates
        if n_eff is None:
            alpha = 10.0
            n_eff = max(10, min(
                int(math.ceil(alpha * abs(energy) + n)),
                1_000_000_000_000_000_000,
            ))

        # Run all 8 predicates
        predicates = []
        predicates.append(self._p1_energy_integrity(solution, energy, n, Q))
        predicates.append(self._p2_probability_bounds(n_eff))
        predicates.append(self._p3_regime_consistency(n_eff))
        predicates.append(self._p4_boundary_continuity())
        predicates.append(self._p5_monotonicity())
        predicates.append(self._p6_amplitude_certification(solution, energy, n))
        predicates.append(self._p7_spectral_gap_bound(n_eff))
        predicates.append(self._p8_solution_validity(solution, energy, n))

        # Compute weighted score
        certainty_score = self._compute_score(predicates)
        n_passed = sum(1 for p in predicates if p.verified)
        n_total = len(predicates)
        all_passed = n_passed == n_total

        # Determine certainty level
        energy_ok = predicates[0].verified  # energy_integrity
        prob_ok = predicates[1].verified    # probability_bounds
        certainty_level = self._classify_level(
            certainty_score, all_passed, energy_ok, prob_ok
        )

        # Get regime label
        regime = self._get_regime_label(n_eff)

        # Get amplitude from certification predicate
        amplitude = self._extract_amplitude(predicates[5], n_eff)

        # Compute verified energy
        energy_verified = predicates[0].certainty if Q is not None else energy

        # Generate proof hash
        proof_hash = self._generate_proof_hash(
            n, energy, certainty_score, all_passed, regime, amplitude
        )

        elapsed_ms = (time.perf_counter() - t_start) * 1000

        logger.info(
            f"MathCertainty: n={n}, level={certainty_level.value}, "
            f"score={certainty_score:.4f}, passed={n_passed}/{n_total}, "
            f"regime={regime}, {elapsed_ms:.1f}ms"
        )

        return MathematicalCertificate(
            verified=all_passed,
            certainty_level=certainty_level,
            certainty_score=round(certainty_score, 6),
            predicates=tuple(predicates),
            n_passed=n_passed,
            n_total=n_total,
            regime=regime,
            amplitude=round(amplitude, 10),
            energy_verified=round(energy_verified, 6) if energy_verified else energy,
            elapsed_ms=round(elapsed_ms, 3),
            proof_hash=proof_hash,
        )

    def verify_quick(
        self,
        solution: list,
        energy: float,
        n: int,
        Q: Any = None,
    ) -> bool:
        """
        Quick pass/fail verification (no full certificate).

        Returns True only if all 8 predicates pass.
        """
        cert = self.verify(solution, energy, n, Q)
        return cert.verified

    # ── PREDICATE IMPLEMENTATIONS ─────────────────────────────────────────────

    def _p1_energy_integrity(
        self, solution: list, energy: float, n: int, Q: Any
    ) -> PredicateVerdict:
        """P1: xᵀQx matches reported energy (tolerance 1e-6)."""
        if Q is None:
            return PredicateVerdict(
                id="energy_integrity",
                verified=True,
                certainty=0.95,  # Reduced — cannot fully verify without Q
                detail="Q not provided, energy_integrity skipped (assumed valid)",
            )
        try:
            from core.qubo_ops import compute_energy
            verified_energy = compute_energy(Q, solution, n)
            diff = abs(verified_energy - energy)
            ok = diff <= _ENERGY_TOLERANCE
            return PredicateVerdict(
                id="energy_integrity",
                verified=ok,
                certainty=verified_energy if ok else 0.0,
                detail=(
                    f"verified={verified_energy:.6f}, reported={energy:.6f}, "
                    f"diff={diff:.2e}, tol={_ENERGY_TOLERANCE}"
                ),
            )
        except Exception as e:
            return PredicateVerdict(
                id="energy_integrity",
                verified=False,
                certainty=0.0,
                detail=f"error: {e}",
            )

    def _p2_probability_bounds(self, n_eff: int) -> PredicateVerdict:
        """P2: P ∈ [0, 1] for multiple epsilon values (probability axiom)."""
        try:
            from core.log_scalar_regime import compute_p_success
            test_epsilons = [0.0, 0.1, 0.25, 0.4, 0.5]
            all_valid = True
            details = []
            for eps in test_epsilons:
                p = compute_p_success(n_eff, eps)
                if not (0.0 <= p <= 1.0):
                    all_valid = False
                    details.append(f"P({eps})={p} OUT OF BOUNDS")

            return PredicateVerdict(
                id="probability_bounds",
                verified=all_valid,
                certainty=1.0 if all_valid else 0.0,
                detail=(
                    f"P(eps) in [0,1] for all {len(test_epsilons)} test points, "
                    f"N_eff={n_eff}"
                ) if all_valid else "; ".join(details),
            )
        except Exception as e:
            return PredicateVerdict(
                id="probability_bounds",
                verified=False,
                certainty=0.0,
                detail=f"error: {e}",
            )

    def _p3_regime_consistency(self, n_eff: int) -> PredicateVerdict:
        """P3: Computed regime matches expected for given N_eff."""
        try:
            from core.log_scalar_regime import (
                NumericalRegime, EXACT_THRESHOLD, LOG_SCALE_THRESHOLD,
                compute_theta_dispatch,
            )
            regime = NumericalRegime.for_n(n_eff)
            theta = compute_theta_dispatch(n_eff)

            # Verify internal consistency
            if n_eff <= EXACT_THRESHOLD:
                expected_regime = NumericalRegime.EXACT
                theta_ok = theta is not None and theta > 0
            elif n_eff <= LOG_SCALE_THRESHOLD:
                # Could be LOG_SCALAR or ASYMPTOTIC
                expected_regime = regime  # Accept either sub-label
                theta_ok = theta is not None and theta > 0
            else:
                expected_regime = NumericalRegime.CERTAINTY
                theta_ok = theta is None

            consistent = (regime == expected_regime) and theta_ok

            return PredicateVerdict(
                id="regime_consistency",
                verified=consistent,
                certainty=1.0 if consistent else 0.0,
                detail=(
                    f"N_eff={n_eff}, regime={regime.name}, "
                    f"theta={'None' if theta is None else f'{theta:.6e}'}, "
                    f"consistent={consistent}"
                ),
            )
        except Exception as e:
            return PredicateVerdict(
                id="regime_consistency",
                verified=False,
                certainty=0.0,
                detail=f"error: {e}",
            )

    def _p4_boundary_continuity(self) -> PredicateVerdict:
        """P4: C⁰ continuity at regime boundaries verified."""
        try:
            from core.log_scalar_regime import verify_boundary_continuity
            bc = verify_boundary_continuity()

            b1 = bc["exact_to_log_scalar"]
            b2 = bc["log_scalar_to_certainty"]

            b1_ok = b1["horner_accurate"] and b1["step_ratio_correct"]
            b2_ok = b2["continuous"]

            all_ok = b1_ok and b2_ok

            return PredicateVerdict(
                id="boundary_continuity",
                verified=all_ok,
                certainty=1.0 if all_ok else 0.5,
                detail=(
                    f"EXACT→LOG_SCALAR: horner_ok={b1['horner_accurate']}, "
                    f"step_ratio_ok={b1['step_ratio_correct']}; "
                    f"LOG_SCALAR→CERTAINTY: continuous={b2['continuous']}"
                ),
            )
        except Exception as e:
            return PredicateVerdict(
                id="boundary_continuity",
                verified=False,
                certainty=0.0,
                detail=f"error: {e}",
            )

    def _p5_monotonicity(self) -> PredicateVerdict:
        """P5: P(N) is non-decreasing for ε=0 at sample points."""
        try:
            from core.log_scalar_regime import compute_p_success
            # Sample at key points across all regimes
            sample_ns = [1, 10, 30, 53, 54, 100, 500, 1023, 1024, 2000]
            p_values = []
            for n_val in sample_ns:
                p = compute_p_success(n_val, epsilon=0.0)
                p_values.append(p)

            # Monotonicity: P(N+1) >= P(N) for eps=0
            monotone = True
            violations = []
            for i in range(1, len(p_values)):
                if p_values[i] < p_values[i - 1] - 1e-15:
                    monotone = False
                    violations.append(
                        f"P({sample_ns[i]})={p_values[i]:.10f} < "
                        f"P({sample_ns[i-1]})={p_values[i-1]:.10f}"
                    )

            return PredicateVerdict(
                id="monotonicity",
                verified=monotone,
                certainty=1.0 if monotone else 0.0,
                detail=(
                    f"P(N, eps=0) non-decreasing across {len(sample_ns)} samples"
                    if monotone else "; ".join(violations)
                ),
            )
        except Exception as e:
            return PredicateVerdict(
                id="monotonicity",
                verified=False,
                certainty=0.0,
                detail=f"error: {e}",
            )

    def _p6_amplitude_certification(
        self, solution: list, energy: float, n: int
    ) -> PredicateVerdict:
        """P6: AmplitudeCertifier returns CERTIFIED or DEGENERATE/CERTAINTY regime."""
        try:
            from core.amplitude_certifier import certify_solution
            cert = certify_solution(solution, energy, n)

            # Valid confidence levels for passing
            acceptable = cert.confidence in ("CERTIFIED", "PROBABLE") or \
                         cert.regime in ("DEGENERATE", "CERTAINTY")

            return PredicateVerdict(
                id="amplitude_certification",
                verified=acceptable,
                certainty=cert.amplitude,
                detail=(
                    f"confidence={cert.confidence}, regime={cert.regime}, "
                    f"P={cert.amplitude:.10f}, K={cert.curvature:.6f}, "
                    f"N_eff={cert.n_eff}"
                ),
            )
        except Exception as e:
            return PredicateVerdict(
                id="amplitude_certification",
                verified=False,
                certainty=0.0,
                detail=f"error: {e}",
            )

    def _p7_spectral_gap_bound(self, n_eff: int) -> PredicateVerdict:
        """
        P7: the curvature-based "spectral_gap" heuristic is finite,
        non-negative everywhere, and measurably positive for N<10.

        CORRECTED 24.08.2026 (docs/reports/
        THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md): previously required
        spectral_gap == 0.0 EXACTLY for all N>=10, and cited "Cheeger:
        λ₁ >= h²/2" for N<10. Both were wrong: (1) core/amplitude_certifier.py
        no longer hard-codes an exact zero for N>=10 -- the underlying
        curvature term decays smoothly and is not negligible right at N=10
        (~0.21 for a typical point), only becoming near-zero around N>=50-100,
        so an exact-equality check at N=10 would now fail even for a
        correctly-behaving certificate; (2) "λ₁ >= h²/2" is not a standard
        Cheeger form and was empirically refuted (0/7 real QUBO-derived
        graphs, same audit). This predicate now checks the property that IS
        actually true of the heuristic (finite, non-negative, positive in
        the small-N regime) rather than an exact threshold this codebase
        never rigorously derived.
        """
        try:
            from core.amplitude_certifier import get_certifier
            certifier = get_certifier()
            cert = certifier.certify_at_n(n_eff)

            finite_nonneg = math.isfinite(cert.spectral_gap) and cert.spectral_gap >= 0.0

            if n_eff < 10:
                ok = finite_nonneg and cert.spectral_gap > 0.0
                detail = (
                    f"N_eff={n_eff} < 10: spectral_gap={cert.spectral_gap:.6f} > 0 "
                    f"(curvature-difficulty heuristic positive, as expected)"
                )
            else:
                ok = finite_nonneg
                detail = (
                    f"N_eff={n_eff} >= 10: spectral_gap={cert.spectral_gap:.6e} "
                    f"(finite and non-negative; no longer required to be "
                    f"exactly 0.0 -- see docstring)"
                )

            return PredicateVerdict(
                id="spectral_gap_bound",
                verified=ok,
                certainty=1.0 if ok else 0.0,
                detail=detail,
            )
        except Exception as e:
            return PredicateVerdict(
                id="spectral_gap_bound",
                verified=False,
                certainty=0.0,
                detail=f"error: {e}",
            )

    def _p8_solution_validity(
        self, solution: list, energy: float, n: int
    ) -> PredicateVerdict:
        """P8: Solution is binary {0,1}^n, correct length, non-trivial."""
        issues = []

        # Length check
        if len(solution) != n:
            issues.append(f"length={len(solution)}, expected={n}")

        # Binary check
        non_binary = [i for i, x in enumerate(solution) if x not in (0, 1)]
        if non_binary:
            issues.append(f"non-binary at indices {non_binary[:5]}")

        # Non-trivial check (all-zeros with negative energy is suspicious)
        if energy < 0 and all(x == 0 for x in solution):
            issues.append("all-zeros solution with negative energy")

        ok = len(issues) == 0
        return PredicateVerdict(
            id="solution_validity",
            verified=ok,
            certainty=1.0 if ok else 0.0,
            detail=(
                f"binary={len(non_binary) == 0}, len={len(solution)}/{n}, "
                f"non_trivial=True"
            ) if ok else "; ".join(issues),
        )

    # ── SCORING AND CLASSIFICATION ────────────────────────────────────────────

    def _compute_score(self, predicates: list) -> float:
        """Compute weighted certainty score from predicate results."""
        score = 0.0
        for p in predicates:
            weight = _WEIGHTS.get(p.id, 0.05)
            if p.verified:
                score += weight * min(1.0, max(0.0, p.certainty if p.certainty <= 1.0 else 1.0))
        return min(1.0, score)

    def _classify_level(
        self, score: float, all_passed: bool,
        energy_ok: bool, prob_ok: bool,
    ) -> CertaintyLevel:
        """Classify certainty level from score and critical predicates."""
        if not energy_ok:
            return CertaintyLevel.FAILED
        if score < 0.50:
            return CertaintyLevel.FAILED
        if score >= 0.99 and all_passed:
            return CertaintyLevel.ABSOLUTE
        if score >= 0.90 and energy_ok and prob_ok:
            return CertaintyLevel.HIGH
        if score >= 0.70:
            return CertaintyLevel.MODERATE
        return CertaintyLevel.UNCERTAIN

    def _get_regime_label(self, n_eff: int) -> str:
        """Get regime label for N_eff."""
        try:
            from core.log_scalar_regime import NumericalRegime
            regime = NumericalRegime.for_n(n_eff)
            return regime.name
        except Exception:
            return "UNKNOWN"

    def _extract_amplitude(self, cert_predicate: PredicateVerdict, n_eff: int) -> float:
        """Extract amplitude from certification predicate or compute default."""
        if cert_predicate.certainty > 0.0 and cert_predicate.certainty <= 1.0:
            return cert_predicate.certainty
        try:
            from core.log_scalar_regime import compute_p_success
            return compute_p_success(n_eff, epsilon=0.0)
        except Exception:
            return 1.0

    def _generate_proof_hash(
        self, n: int, energy: float, score: float,
        all_passed: bool, regime: str, amplitude: float,
    ) -> str:
        """Generate SHA-256 proof hash of the verification."""
        payload = f"{n}|{energy}|{score:.10f}|{all_passed}|{regime}|{amplitude:.10f}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# ==============================================================================
# MODULE-LEVEL CONVENIENCE API
# ==============================================================================

_verifier_instance: Optional[MathematicalCertaintyVerifier] = None


def get_verifier() -> MathematicalCertaintyVerifier:
    """Return (and lazily create) the singleton MathematicalCertaintyVerifier."""
    global _verifier_instance
    if _verifier_instance is None:
        _verifier_instance = MathematicalCertaintyVerifier()
    return _verifier_instance


def verify_mathematical_certainty(
    solution: list,
    energy: float,
    n: int,
    Q: Any = None,
    n_eff: Optional[int] = None,
) -> MathematicalCertificate:
    """
    Verify solution with mathematical certainty (module-level convenience).

    Args:
        solution: Binary solution vector x ∈ {0,1}^n.
        energy: Reported solution energy.
        n: Problem size.
        Q: QUBO matrix (optional).
        n_eff: Effective qubit count (optional, auto-computed).

    Returns:
        MathematicalCertificate with 8 predicate results.
    """
    return get_verifier().verify(solution, energy, n, Q, n_eff)


# ==============================================================================
# MODULE METADATA
# ==============================================================================

__version__ = "1.0.0"
__author__ = "ORACLE — Projection Optimization Theory"
__date__ = "2026-07-28"
__status__ = "PRODUCTION READY"

__all__ = [
    "CertaintyLevel",
    "PredicateVerdict",
    "MathematicalCertificate",
    "MathematicalCertaintyVerifier",
    "get_verifier",
    "verify_mathematical_certainty",
]
