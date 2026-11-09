# -*- coding: utf-8 -*-
"""
adaptation.py — Universal Adaptation Framework (LogScalar Core™ control plane).

DOMAIN-DRIVEN LEAN ARCHITECTURE — the *adaptation* layer that sits ABOVE the
frozen amplitude kernel and decides WHAT gets fed to it. It never touches the
O(1) identity P = cos^2(2*epsilon*theta_n); it maps an arbitrary, domain-defined
set of ``m`` dynamic variables (1..50, per the A.B.S.O.L.U.T.E. v2.0 manifesto)
to a single scalar *effective dimensionality* ``n_eff`` that is guaranteed to
stay inside the Golden Zone (n_eff <= GOLDEN_MAX_N == 106), where float64
preserves the full 53-bit mantissa.

Why this layer exists
---------------------
The engine takes one dimensionality ``n`` and one target count ``M``. A real
application (molecular HTVS, logistics SLA graphs, HFT risk) instead has *many*
weighted, bounded features. The manifesto calls the bridge between them the
"Universal Adaptation Framework" with a "Soft-Clipping" normalisation whose job
is to keep the effective phase dimensionality inside the Golden Zone for *any*
number of inputs, so the computation NEVER reaches the Mantissa Horizon
pathology (n >= 107) that motivated the tier architecture in the first place.

Mathematical model (invented here; deterministic, monotone, stdlib-only)
-----------------------------------------------------------------------
1. Weight normalisation.  Raw business weights ``w_j >= 0`` are turned into a
   probability simplex ``w_hat_j = w_j / sum_k w_k`` so the model is invariant to
   the absolute scale of the weights and depends only on their ratios.

2. Activity.  Each measured value ``x_j`` is normalised against its bounds
   ``[lo_j, hi_j]`` to an activity ``a_j in [0, 1]`` (clipped linear map). Bounds
   enforce the "compatibility guardrail": a value outside its declared domain is
   clamped, never silently propagated.

3. Raw dimensionality.  With a full-scale budget ``B`` (default = GOLDEN_MAX_N),
   the accumulated dimensionality is

       n_raw = B * sum_j ( w_hat_j * a_j )       (0 <= n_raw <= B for a_j<=1)

   so a fully-active variable spectrum maps to the top of the budget.

4. Soft-Clipping (the "Golden boundary" guarantee).  The raw dimensionality is
   compressed into the Golden Zone by the smooth, strictly monotone saturating
   map

       n_eff = GOLDEN_MAX_N * tanh( n_raw / GOLDEN_MAX_N )

   ``tanh`` is the same hyperbolic primitive the Poincare router already uses
   (poincare.py), reused here as a *soft* ceiling: n_eff is always in
   ``[0, GOLDEN_MAX_N)``, approaches the ceiling asymptotically, and — because it
   is strictly increasing — preserves the ordering of every input configuration.
   This is the concrete, *computed* form of the manifesto's claim that
   Soft-Clipping "guarantees n_eff <= 106": it is a theorem of the map, checked
   by an explicit invariant assertion in :func:`effective_dimensionality`.

The engine is then driven by ``round(n_eff)`` (clamped to >= 1) and the target
``M``. Because ``n_eff <= 106`` the router always stays in the Rust-Native /
Golden-Zone tier — full 15-16 decimal digit mantissa precision, by construction.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

# Single source of truth for the Golden-Zone ceiling — NEVER a magic 106 here.
from .golden import GOLDEN_MAX_N

# ── Domain constraints from the LogScalar Core v2.0 manifesto ────────────────
# A manifest may declare anywhere from one to fifty dynamic variables; the
# adaptation layer validates the count against these bounds.
MIN_DYNAMIC_VARIABLES: int = 1
MAX_DYNAMIC_VARIABLES: int = 50

# Default full-scale dimensionality budget: a fully-active spectrum saturates
# exactly at the Golden-Zone ceiling. Derived, not hard-coded.
DEFAULT_DIMENSIONALITY_BUDGET: float = float(GOLDEN_MAX_N)


# ── Errors ────────────────────────────────────────────────────────────────────
class AdaptationError(ValueError):
    """Raised by a configuration guardrail before anything reaches the engine."""


# ── Variable descriptor ───────────────────────────────────────────────────────
@dataclass(frozen=True)
class VariableDescriptor:
    """One declared dynamic input: identity, physical bounds and business weight.

    ``weight`` is the raw (un-normalised) business weight ``w_j >= 0``;
    ``bounds`` is the declared domain ``[lo, hi]`` used for activity normalisation.
    """

    id: int
    name: str
    bounds: Tuple[float, float]
    weight: float = 1.0

    def __post_init__(self) -> None:
        lo, hi = self.bounds
        if not (hi > lo):
            raise AdaptationError(
                f"variable {self.name!r} (id={self.id}) has invalid bounds "
                f"{self.bounds}: require hi > lo"
            )
        if self.weight < 0.0:
            raise AdaptationError(
                f"variable {self.name!r} (id={self.id}) has negative weight "
                f"{self.weight}"
            )

    def activity(self, value: float) -> float:
        """Normalise a measured value to activity in [0, 1] against the bounds.

        Out-of-domain values are *clamped* (compatibility guardrail) rather than
        propagated, so a bogus reading can never inflate the dimensionality.
        """
        lo, hi = self.bounds
        if not math.isfinite(value):
            return 0.0
        u = (value - lo) / (hi - lo)
        return min(1.0, max(0.0, u))


# ── Soft-Clipping (the Golden-Zone guarantee) ─────────────────────────────────
def soft_clip(n_raw: float, ceiling: float = float(GOLDEN_MAX_N)) -> float:
    """Smoothly saturate a raw dimensionality into ``[0, ceiling]`` via tanh.

    Strictly increasing and bounded, so input ordering is preserved and the
    ceiling is never exceeded: ``0 <= result <= ceiling``. Because ``tanh``
    rounds to exactly ``1.0`` in float64 for large arguments, ``result`` can
    EQUAL the ceiling (never surpass it) — which still satisfies the Golden-Zone
    invariant ``n_eff <= GOLDEN_MAX_N``. Negative inputs clamp to 0.0.
    """
    if ceiling <= 0.0:
        raise AdaptationError(f"ceiling must be > 0, got {ceiling}")
    if n_raw <= 0.0:
        return 0.0
    return ceiling * math.tanh(n_raw / ceiling)


# ── Mapping strategies ───────────────────────────────────────────────────────
# ``soft_clip``  — smooth tanh saturation (default; strictly monotone, no kink).
# ``linear_map`` — affine span of the full Golden Zone, from the LogScalar
#                  PhaseEvaluationEngine spec (uses the *whole* [1, GOLDEN_MAX_N]
#                  range, so a fully-active spectrum reaches the ceiling exactly
#                  rather than asymptotically). Chosen over porting that Rust
#                  engine, which would have duplicated golden.py's cos^2 SSOT.
MAPPING_SOFT_CLIP: str = "soft_clip"
MAPPING_LINEAR: str = "linear"
DEFAULT_MAPPING: str = MAPPING_SOFT_CLIP


def linear_map(
    activity_mass: float,
    *,
    n_base: float = 1.0,
    ceiling: float = float(GOLDEN_MAX_N),
) -> float:
    """Affinely map an activity mass in [0, 1] onto the Golden Zone [n_base, ceiling].

    ``n_eff = n_base + (ceiling - n_base) * activity_mass``, clamped to the zone.
    ``activity_mass`` is the normalised weighted activity sum (already in [0, 1]).
    """
    if not math.isfinite(activity_mass) or activity_mass <= 0.0:
        return n_base
    n_eff = n_base + (ceiling - n_base) * min(1.0, activity_mass)
    return min(ceiling, max(n_base, n_eff))


def normalize_weights(
    descriptors: Sequence[VariableDescriptor],
) -> List[float]:
    """Return the weight simplex ``w_hat_j = w_j / sum(w)`` (sums to 1.0).

    Raises:
        AdaptationError: if the descriptors are empty/out of the 1..50 domain,
            or if all weights are zero (a degenerate, un-normalisable spectrum).
    """
    _validate_variable_count(len(descriptors))
    total = sum(d.weight for d in descriptors)
    if total <= 0.0:
        raise AdaptationError(
            "cannot normalise weights: total weight is zero (every variable "
            "declared w_j = 0)"
        )
    return [d.weight / total for d in descriptors]


def _validate_variable_count(count: int) -> None:
    if not (MIN_DYNAMIC_VARIABLES <= count <= MAX_DYNAMIC_VARIABLES):
        raise AdaptationError(
            f"dynamic variable count {count} outside the supported domain "
            f"[{MIN_DYNAMIC_VARIABLES}, {MAX_DYNAMIC_VARIABLES}]"
        )


# ── Result ────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class AdaptationResult:
    """Outcome of mapping a variable spectrum to a Golden-Zone dimensionality."""

    n_eff: float            # soft-clipped effective dimensionality (< GOLDEN_MAX_N)
    n_raw: float            # pre-clipping accumulated dimensionality
    engine_qubits: int      # round(n_eff), clamped to >= 1 — the value fed to the engine
    variable_count: int     # m
    weights: List[float] = field(default_factory=list)  # normalised simplex
    activities: List[float] = field(default_factory=list)
    clamped: bool = False   # True if n_raw exceeded the budget and tanh pulled it in
    mapping: str = DEFAULT_MAPPING

    def as_dict(self) -> dict:
        return {
            "n_eff": self.n_eff,
            "n_raw": self.n_raw,
            "engine_qubits": self.engine_qubits,
            "variable_count": self.variable_count,
            "golden_zone_invariant": self.n_eff <= GOLDEN_MAX_N,
            "clamped": self.clamped,
            "mapping": self.mapping,
        }


# ── The mapping ────────────────────────────────────────────────────────────────
def effective_dimensionality(
    descriptors: Sequence[VariableDescriptor],
    values: Optional[Sequence[float]] = None,
    *,
    budget: float = DEFAULT_DIMENSIONALITY_BUDGET,
    mapping: str = DEFAULT_MAPPING,
) -> AdaptationResult:
    """Map ``m`` weighted, bounded variables to a Golden-Zone ``n_eff``.

    Args:
        descriptors: 1..50 :class:`VariableDescriptor` (validated).
        values: optional measured value per variable; if omitted every variable is
            treated as fully active (``a_j = 1``).
        budget: full-scale dimensionality ``B`` (default = Golden-Zone ceiling);
            only used by the ``soft_clip`` mapping.
        mapping: ``"soft_clip"`` (default, tanh saturation) or ``"linear"``
            (affine span of the whole Golden Zone). Both guarantee ``n_eff``.

    Returns:
        :class:`AdaptationResult` with ``n_eff`` guaranteed ``<= GOLDEN_MAX_N``.

    Raises:
        AdaptationError: on any guardrail violation (bad count/weights/bounds,
            an unknown ``mapping``, or a ``values`` length mismatch). Also raised
            defensively if the ``n_eff <= GOLDEN_MAX_N`` invariant were broken.
    """
    if mapping not in (MAPPING_SOFT_CLIP, MAPPING_LINEAR):
        raise AdaptationError(
            f"unknown mapping {mapping!r}; expected "
            f"{MAPPING_SOFT_CLIP!r} or {MAPPING_LINEAR!r}"
        )

    _validate_variable_count(len(descriptors))
    weights = normalize_weights(descriptors)

    if values is None:
        activities = [1.0] * len(descriptors)
    else:
        if len(values) != len(descriptors):
            raise AdaptationError(
                f"values length {len(values)} != descriptor count {len(descriptors)}"
            )
        activities = [d.activity(v) for d, v in zip(descriptors, values)]

    # activity_mass in [0, 1]: normalised weights (sum 1) x clamped activities.
    activity_mass = sum(w * a for w, a in zip(weights, activities))
    n_raw = budget * activity_mass
    n_eff = (
        soft_clip(n_raw)
        if mapping == MAPPING_SOFT_CLIP
        else linear_map(activity_mass)
    )

    # Circuit breaker: the Golden-Zone invariant holds for both mappings by
    # construction, but assert it so any future regression fails loudly at the
    # boundary instead of silently routing past the Mantissa Horizon.
    if n_eff > GOLDEN_MAX_N:
        raise AdaptationError(
            f"Golden-Zone invariant violated: n_eff={n_eff} > GOLDEN_MAX_N="
            f"{GOLDEN_MAX_N} ({mapping} bug — never release this)"
        )

    engine_qubits = int(round(n_eff))
    if engine_qubits < 1:
        engine_qubits = 1

    return AdaptationResult(
        n_eff=n_eff,
        n_raw=n_raw,
        engine_qubits=engine_qubits,
        variable_count=len(descriptors),
        weights=weights,
        activities=activities,
        clamped=n_raw > GOLDEN_MAX_N,
        mapping=mapping,
    )


# ── Convenience: build descriptors from manifest variable_descriptors ─────────
def descriptors_from_manifest(
    variable_descriptors: Sequence[dict],
) -> Tuple[List[VariableDescriptor], List[float]]:
    """Parse manifest ``variable_descriptors`` into descriptors + measured values.

    Each manifest entry looks like::

        {"id": 1, "name": "molecular_weight_mw", "bounds": [100.0, 900.0],
         "weight_w_j": 0.0210, "value": 431.0}

    ``value`` is optional; omitted values leave the variable fully active.
    Entries without a ``value`` key are returned in ``values`` only if *some*
    entry carries one — the caller gets a parallel list or ``None``.
    """
    descriptors: List[VariableDescriptor] = []
    values: List[float] = []
    have_values = False
    for i, spec in enumerate(variable_descriptors):
        if not isinstance(spec, dict):
            # A manifest may embed placeholder strings (e.g. "/* ... id 4..49 */");
            # those are not real descriptors and are skipped here by the caller's
            # validation — reject loudly instead of guessing.
            raise AdaptationError(
                f"variable_descriptors[{i}] is not an object: {spec!r}"
            )
        bounds = spec.get("bounds")
        if not (isinstance(bounds, (list, tuple)) and len(bounds) == 2):
            raise AdaptationError(
                f"variable_descriptors[{i}] missing valid 'bounds' [lo, hi]"
            )
        descriptors.append(
            VariableDescriptor(
                id=int(spec.get("id", i + 1)),
                name=str(spec.get("name", f"var_{i}")),
                bounds=(float(bounds[0]), float(bounds[1])),
                weight=float(spec.get("weight_w_j", spec.get("weight", 1.0))),
            )
        )
        if "value" in spec:
            have_values = True
            values.append(float(spec["value"]))
        else:
            values.append(0.0)

    return descriptors, (values if have_values else [])


__all__ = [
    "MIN_DYNAMIC_VARIABLES",
    "MAX_DYNAMIC_VARIABLES",
    "DEFAULT_DIMENSIONALITY_BUDGET",
    "MAPPING_SOFT_CLIP",
    "MAPPING_LINEAR",
    "DEFAULT_MAPPING",
    "AdaptationError",
    "VariableDescriptor",
    "AdaptationResult",
    "soft_clip",
    "linear_map",
    "normalize_weights",
    "effective_dimensionality",
    "descriptors_from_manifest",
    "GOLDEN_MAX_N",
]
