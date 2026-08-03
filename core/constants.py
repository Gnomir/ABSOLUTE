"""
Shared Mathematical Constants for A.B.S.O.L.U.T.E.
====================================================

Single source of truth for mathematical constants used across multiple modules.
Eliminates duplication identified in GLOBAL_AUDIT_REPORT.md (MEDIUM-01, MEDIUM-02).

Constants:
    _PHI            — Golden ratio φ = (1+√5)/2 ≈ 1.618
    _GOLDEN_ANGLE   — Golden angle = 2π/φ² ≈ 137.508° (in radians)
    _GRAD_C         — QALF gradient coefficient = 2/ln(2) ≈ 2.885
    _GRAD_DELTA     — QALF gradient regularization δ = 1e-8
    _GRAD_TAYLOR_THRESHOLD — Taylor-regime boundary |ε| < 1e-3
    _GRAD_TAYLOR_THRESHOLD_SQ — threshold² = 1e-6 (C⁰ continuity floor)
    _LOG2_M_DEFAULT — Default log₂(M) = 0.0 (log₂(1.0))
    _RMS_DELTA      — RMS normalization stability constant

Author: GLOBAL_AUDIT remediation
Date: July 2026
"""

import math

# ── Golden Ratio Constants (MEDIUM-01) ────────────────────────────────────────
# Used in: aqinn_transformer.py, n_annealing.py, hyperbolic_encoding.py

_PHI = (1.0 + math.sqrt(5.0)) / 2.0                       # 1.6180339887...
_GOLDEN_ANGLE = 2.0 * math.pi / (_PHI * _PHI)             # ~2.3999632297... (≈137.508°)

# ── QALF Gradient Constants (MEDIUM-02) ──────────────────────────────────────
# Used in: qalf_loss.py, absolute_optimizer.py

_GRAD_C = 2.0 / math.log(2.0)           # 2.8853900817779268
_GRAD_DELTA = 1e-8                       # Regularization constant (δ << threshold²)
_GRAD_TAYLOR_THRESHOLD = 1e-3            # Taylor-regime boundary |ε| < this
_GRAD_TAYLOR_THRESHOLD_SQ = 1e-6        # threshold² (C⁰ continuity floor)
_LOG2_M_DEFAULT = 0.0                    # log2(1.0) = 0.0

# ── RMS Normalization (MEDIUM-03) ────────────────────────────────────────────
# Used in: grover_attention.py, aqinn_transformer.py

_RMS_DELTA = 1e-8                        # RMS stability constant
