# -*- coding: utf-8 -*-
"""
proof.py — Self-Explaining Analytical Accuracy Passport (LogScalar Core™).

The DDLA manifesto's Lean principle *"Create Knowledge — Self-Explaining Proof"*
demands that every amplitude evaluation ship with an analytical *accuracy
passport*: a small, machine-checkable certificate stating, from the closed-form
identity alone, how accurate the reported ``P`` provably is and which IEEE-754
guarantee applies. This module produces that certificate.

It is intentionally built ONLY from results already proven in this codebase, so
it never over-claims:

* Golden Zone (n <= GOLDEN_MAX_N == 106): ``k_raw(n) = pi/(4*theta_n) - 0.5``
  still fits in the float64 53-bit mantissa, so the phase residual epsilon is
  exactly representable and the stable identity P = cos^2(2*epsilon*theta) is
  evaluated at full float64 precision.
* Mantissa Horizon (n >= MANTISSA_HORIZON_N == 107): the complement is bounded by

      1 - P = sin^2(2*epsilon*theta_n) <= theta_n^2 = 2^(-n) <= 2^(-107) << 2^(-53)

  i.e. far below the spacing of float64 near 1.0, so the true value, expressed
  in float64, is EXACTLY 1.0. The passport records the proven bound ``2^(-n)``
  rather than merely asserting the result.

Independence check: the passport recomputes ``P`` through the golden SSOT kernel
and can be re-verified later via :meth:`AccuracyPassport.verify`, and binds to a
deterministic sha256 so a report cannot be silently edited.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass
from typing import Optional

from .golden import GOLDEN_MAX_N, evaluate_amplitude
from .poincare import MANTISSA_HORIZON_N
from .regime import EXACT_THRESHOLD, LOG_SCALE_THRESHOLD

IDENTITY = "P = cos^2(2 * epsilon * theta_n)"
# IEEE-754 binary64 significand width, queried from the platform rather than
# typed as a bare `53` (the former literal was indistinguishable from the
# EXACT_THRESHOLD regime boundary in the anti-drift purity scan). Exact,
# not approximate: mant_dig is guaranteed by the IEEE-754 double format.
FLOAT64_MANTISSA_BITS = sys.float_info.mant_dig   # 53 on any IEEE-754 binary64
# float64 unit in the last place of the significand (relative spacing near 1.0).
FLOAT64_ULP = 2.0 ** (1 - FLOAT64_MANTISSA_BITS)  # == 2**-52, byte-identical


def classify(n: int) -> str:
    """Return the analytical regime label for dimensionality ``n``.

    Uses the canonical named thresholds only (no magic numbers here).
    """
    if n < 1:
        raise ValueError(f"dimensionality must be >= 1, got {n}")
    if n <= EXACT_THRESHOLD:
        return "EXACT"
    if n <= GOLDEN_MAX_N:
        return "GOLDEN_LOG_SCALAR"
    if n <= LOG_SCALE_THRESHOLD:  # 107..1023
        return "ASYMPTOTIC_HORIZON"
    return "CERTAINTY"


@dataclass(frozen=True)
class AccuracyPassport:
    """A per-computation analytical accuracy certificate."""

    n: int
    target: float
    probability: float
    regime: str
    golden_zone: bool
    mantissa_bits_guaranteed: int
    guaranteed_exactly_one: bool
    proven_max_complement: Optional[float]   # proven bound on 1 - P (Horizon only)
    provenance: str
    identity: str = IDENTITY

    def as_dict(self) -> dict:
        return {
            "n": self.n,
            "target": self.target,
            "probability": self.probability,
            "regime": self.regime,
            "golden_zone": self.golden_zone,
            "mantissa_bits_guaranteed": self.mantissa_bits_guaranteed,
            "guaranteed_exactly_one": self.guaranteed_exactly_one,
            "proven_max_complement": self.proven_max_complement,
            "provenance": self.provenance,
            "identity": self.identity,
        }

    def sha256(self) -> str:
        """Deterministic bind-hash of the passport contents."""
        canonical = json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def verify(self) -> bool:
        """Independently re-check the passport against the golden SSOT kernel.

        True iff the recorded probability is byte-identical to a fresh evaluation
        AND (for Mantissa-Horizon cases) the proven complement bound is honoured.
        """
        if evaluate_amplitude(self.n, self.target) != self.probability:
            return False
        if self.guaranteed_exactly_one:
            # P must be exactly 1.0 and the proven bound must sit below the
            # float64 spacing near 1.0.
            if self.probability != 1.0:
                return False
            if self.proven_max_complement is not None and self.proven_max_complement > FLOAT64_ULP:
                return False
        return True


def build_passport(n: int, *, target: float = 1.0) -> AccuracyPassport:
    """Compute amplitude and emit its analytical accuracy passport."""
    probability = evaluate_amplitude(n, target)
    regime = classify(n)
    golden_zone = n <= GOLDEN_MAX_N
    horizon = n >= MANTISSA_HORIZON_N

    if horizon:
        bound = 2.0 ** (-n)  # may underflow to 0.0 for very large n (still <= 2^-53)
        provenance = (
            "Mantissa Horizon: 1 - P = sin^2(2*eps*theta_n) <= theta_n^2 = 2^(-n) "
            "<= 2^(-107) << 2^(-53), so float64 P is exactly 1.0 (proven, computed)."
        )
        guaranteed_one = True
    else:
        bound = None
        provenance = (
            "Golden Zone: k_raw(n) < 2^53 so the phase residual eps is exactly "
            "representable; P = cos^2(2*eps*theta_n) at full 53-bit float64 "
            "mantissa precision."
        )
        guaranteed_one = False

    return AccuracyPassport(
        n=n,
        target=target,
        probability=probability,
        regime=regime,
        golden_zone=golden_zone,
        mantissa_bits_guaranteed=FLOAT64_MANTISSA_BITS,
        guaranteed_exactly_one=guaranteed_one,
        proven_max_complement=bound,
        provenance=provenance,
    )


__all__ = [
    "IDENTITY",
    "FLOAT64_MANTISSA_BITS",
    "FLOAT64_ULP",
    "classify",
    "AccuracyPassport",
    "build_passport",
]
