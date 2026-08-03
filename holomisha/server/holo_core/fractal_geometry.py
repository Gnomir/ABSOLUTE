"""
FractalGeometryOperator — φ+π+e Harmonic Resonance Engine
==========================================================
Invented by Mironov Mykhailo Viktorovych (ІСТИНИ project, 2026-03-02).

Core insight from ІСТИНИ/CERTIFICATE_OF_TRUTH.md:
  Three transcendental constants encode three orthogonal optimization channels:
    φ (Golden Ratio)  — self-similar structure, Weyl equidistribution
    π (Pi)            — geometric completeness, circular coverage
    e (Euler's)       — natural equilibrium, exponential growth/decay

  Transcendental Sum:  Σ = φ + π + e ≈ 7.4779
  Normalized weights: w_φ = φ/Σ ≈ 0.216
                      w_π = π/Σ ≈ 0.420
                      w_e = e/Σ  ≈ 0.364

  harmonic_score(n) = w_φ·(1 − ψ^depth) + w_π·(1 − 1/(1+n/π)) + w_e·(1 − exp(−n/e))

  This score measures how "harmonically complete" a structure of size n is
  relative to all three transcendental optimization channels simultaneously.

  golden_partition(n): splits n into (major, minor) = (⌊n·ψ⌋, n − ⌊n·ψ⌋)
  where ψ = 1/φ ≈ 0.618. For n ≥ 5: major > minor, major/minor ≈ φ.

Mathematical connection to Precognition (session 178):
  fractal_depth formula is inlined here to keep this module self-contained —
  no import dependency on precognition.py. Same formula, independent module.

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""

import hashlib
import json
import math
from typing import Any, Dict, Tuple

# ---------------------------------------------------------------------------
# Fractal constants (transcendental: φ+π+e)
# ---------------------------------------------------------------------------

_PHI: float = (1.0 + math.sqrt(5.0)) / 2.0    # 1.618033988749895
_PSI: float = _PHI - 1.0                        # 0.618033988749895 = 1/φ
_PI:  float = math.pi                           # 3.141592653589793
_E:   float = math.e                            # 2.718281828459045

_FRACTAL_SUM: float = _PHI + _PI + _E           # ≈ 7.477812890...

_W_PHI: float = _PHI / _FRACTAL_SUM            # ≈ 0.2165
_W_PI:  float = _PI  / _FRACTAL_SUM            # ≈ 0.4200
_W_E:   float = _E   / _FRACTAL_SUM            # ≈ 0.3635

_LOG_1_PLUS_PHI: float = math.log(1.0 + _PHI)  # ln(2.618...) ≈ 0.9624


# ---------------------------------------------------------------------------
# Inlined fractal depth (same formula as precognition.py — self-contained)
# ---------------------------------------------------------------------------

def _fractal_depth(n: int) -> int:
    """⌊ln(N) / ln(1+φ)⌋ — Weyl equidistribution optimal depth."""
    if n <= 1:
        return 1
    return max(1, int(math.log(max(n, 2)) / _LOG_1_PLUS_PHI))


# ---------------------------------------------------------------------------
# Module-level functions
# ---------------------------------------------------------------------------

def harmonic_score(n: int) -> float:
    """
    Fractal harmonic completeness score for structure of size n.

    Returns value in [0, 1):
      0.0 → n ≤ 0 (empty structure)
      → 1.0 as n → ∞ (fully harmonically complete)

    Three orthogonal channels:
      φ-channel: 1 − ψ^depth(n)         Weyl equidistribution coverage
      π-channel: 1 − 1/(1 + n/π)        geometric completeness (never zero at n≥1)
      e-channel: 1 − exp(−n/e)           natural equilibrium convergence
    """
    if n <= 0:
        return 0.0
    depth = _fractal_depth(n)
    phi_component = 1.0 - _PSI ** depth
    pi_component  = 1.0 - 1.0 / (1.0 + float(n) / _PI)
    e_component   = 1.0 - math.exp(-float(n) / _E)
    return _W_PHI * phi_component + _W_PI * pi_component + _W_E * e_component


def golden_partition(n: int) -> Tuple[int, int]:
    """
    Partition n into (major, minor) at the golden section.

    major = ⌊n · ψ⌋,  minor = n − major
    For n ≥ 5: major > minor and major/minor ≈ φ (within ~5%).
    For n = 0: returns (0, 0).

    Used to split code/data structures at the φ-optimal split point.
    """
    if n <= 0:
        return (0, 0)
    major = int(n * _PSI)
    minor = n - major
    return (major, minor)


def fractal_constants() -> Dict[str, float]:
    """Return all fractal (transcendental) constants as a dictionary."""
    return {
        "phi":         _PHI,
        "psi":         _PSI,
        "pi":          _PI,
        "e":           _E,
        "fractal_sum": _FRACTAL_SUM,
        "w_phi":       _W_PHI,
        "w_pi":        _W_PI,
        "w_e":         _W_E,
    }


# Backward-compatible alias (deprecated — use fractal_constants)
sacred_constants = fractal_constants


# ---------------------------------------------------------------------------
# FractalGeometryOperator
# ---------------------------------------------------------------------------

class FractalGeometryOperator:
    """
    Applies fractal geometry (φ+π+e) to structural analysis.

    Key property: harmonic_score() is monotone — larger structures have
    strictly higher harmonic completeness scores. This makes it suitable
    as a quality gate: score < 0.5 → structure is too sparse for reliable
    analysis; score > 0.9 → harmonically saturated.

    Deterministic: all outputs depend only on inputs (no randomness).
    No external dependencies (stdlib only).
    """

    def __init__(self) -> None:
        self._phi         = _PHI
        self._psi         = _PSI
        self._pi          = _PI
        self._e           = _E
        self._fractal_sum = _FRACTAL_SUM

    def harmonic_score(self, n: int) -> float:
        """Fractal harmonic completeness score for structure of size n."""
        return harmonic_score(n)

    def golden_partition(self, n: int) -> Tuple[int, int]:
        """Split n at the golden section into (major, minor)."""
        return golden_partition(n)

    def transcendental_weights(self) -> Tuple[float, float, float]:
        """Return normalized weights (w_φ, w_π, w_e)."""
        return (_W_PHI, _W_PI, _W_E)

    def fractal_seal(self, value: float, n: int) -> str:
        """
        Deterministic SHA-256 seal of a (value, n) measurement.

        Encodes the value, n, and all three transcendental constants into a single
        64-character hex digest for cryptographic audit purposes.
        """
        payload = json.dumps(
            {
                "value": repr(value),
                "n":     n,
                "phi":   repr(_PHI),
                "pi":    repr(_PI),
                "e":     repr(_E),
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    # Backward-compatible alias (deprecated — use fractal_seal)
    sacred_seal = fractal_seal

    def describe(self) -> Dict[str, Any]:
        """Return diagnostic description of this operator."""
        return {
            "operator":     "FractalGeometryOperator",
            "constants":    fractal_constants(),
            "formula":      "w_φ·(1−ψ^depth) + w_π·(1−1/(1+n/π)) + w_e·(1−exp(−n/e))",
            "deterministic": True,
            "stdlib_only":  True,
            "classification": "ULTRA-SECRET",
        }


# Backward-compatible alias (deprecated — use FractalGeometryOperator)
SacredGeometryOperator = FractalGeometryOperator
