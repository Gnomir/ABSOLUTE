# -*- coding: utf-8 -*-
"""
oversight.py — Meaningful Human Oversight (EU AI Act Art.14) analytics.

WHAT PROBLEM THIS SOLVES (the blind spot the skeptics expose)
-------------------------------------------------------------
The engine returns a single scalar score ``P`` and ``explain.py`` decomposes it
per feature. A recurring critique of that design is that the reviewer becomes a
"rubber stamp": the math is flawless, the percentages sum to 100, and the human
has no actionable lever to challenge or sanity-check the decision. This module
hands the reviewer three concrete, *exact* diagnostics — without ever touching
the frozen amplitude kernel:

1. Weight concentration  — is the score really one knob? (Herfindahl index of
   the normalised weight simplex + effective number of independent features).
   A single declared weight can silently dominate the outcome.

2. Activity headroom     — how much of each feature's declared domain is even
   usable. A feature whose value sits at/over a bound is CLAMPED (activity stuck
   at 0 or 1) and contributes no discrimination: it is "dirty water" that the
   crystal-clear pipe will faithfully propagate.

3. Tier margins          — the exact change in a feature's VALUE that would move
   ``engine_qubits`` to the ADJACENT integer tier, and the ACTUAL ``P`` at that
   neighbouring tier.

WHY "TIER", NOT A MONOTONE MARGIN (measured, not assumed)
---------------------------------------------------------
``P`` is NOT monotone in the dimensionality ``n``. Direct measurement of the
SSOT kernel over the Golden Zone (target M=1) gives
``P(1)=0.5, P(2)=1.0, P(3)=0.945, P(4)=0.961, P(5)=0.999, P(6)=0.996, ... P(>=~30)=1.0``.
So a naive "more of this feature => higher score" bisection is WRONG and would
mislead the reviewer. We therefore model the only genuine discontinuity the
reviewer acts on: ``engine_qubits = round(n_eff)``. ``value -> activity -> mass
-> n_eff`` is strictly monotone and analytically invertible (tanh / affine), so
we invert *exactly* to the nearest tier boundary and report the real ``P`` on
both sides. No monotonicity of ``P`` is assumed anywhere; ``P`` is always read
from the kernel (single source of truth).

This is a pure OBSERVER: it imports the amplitude, the normalisation and the
soft-clip from their SSOT modules, changes no weight, no amplitude, no pin, no
seal. Every number is reproducible and independently checkable.

Author: LogScalar co-author (architecture pass)
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .adaptation import (
    DEFAULT_DIMENSIONALITY_BUDGET,
    DEFAULT_MAPPING,
    MAPPING_LINEAR,
    MAPPING_SOFT_CLIP,
    VariableDescriptor,
    effective_dimensionality,
    normalize_weights,
)
from .golden import GOLDEN_MAX_N
from .router import compute_amplitude

# Screening thresholds (OBSERVER concepts, not amplitude-regime dispatch — the
# regime SSOT in regime.py governs the kernel, not this diagnostics layer).
# ``SATURATION_EPS``: a score this close to 1.0 carries almost no ranking signal,
# so the scalar should not be trusted alone (see is_saturated()).
SATURATION_EPS: float = 1e-9
# ``CEILING_QUBITS``: engine_qubits is round(n_eff) with n_eff <= GOLDEN_MAX_N.
CEILING_QUBITS: int = int(GOLDEN_MAX_N)
# ``EPS_TIER``: n_eff is pushed this far past a half-integer tier boundary so the
# ``round()`` lands deterministically in the adjacent tier (Python uses banker's
# rounding, so an exact q+0.5 could round either way). Negligible in value units.
EPS_TIER: float = 1e-6


# ── 1. Weight concentration ──────────────────────────────────────────────────
@dataclass(frozen=True)
class WeightConcentration:
    """Herfindahl screen of the normalised weight simplex."""

    herfindahl: float          # H = sum(w_j^2) in [1/m, 1]; higher == more concentrated
    effective_features: float  # 1/H == "how many equal features" this really is
    top_variable: str
    top_weight: float          # largest normalised weight
    by_weight: List[str] = field(default_factory=list)  # variable names, desc weight


def weight_concentration(
    descriptors: Sequence[VariableDescriptor],
) -> WeightConcentration:
    """Quantify how much of the score is controlled by a single feature.

    ``effective_features`` is the inverse participation ratio (1/sum w^2): a
    spectrum of ``m`` equal weights yields exactly ``m``; one dominant weight
    yields ~1. It answers the reviewer's "am I signing off one knob?".
    """
    w = normalize_weights(descriptors)  # SSOT simplex (validates count/weights)
    order = sorted(range(len(descriptors)), key=lambda i: w[i], reverse=True)
    top = order[0]
    h = sum(wi * wi for wi in w)
    return WeightConcentration(
        herfindahl=h,
        effective_features=(1.0 / h) if h > 0 else float(len(w)),
        top_variable=descriptors[top].name,
        top_weight=w[top],
        by_weight=[descriptors[i].name for i in order],
    )


# ── 3. Tier inversion helpers (exact, no P-monotonicity assumed) ──────────────
def _mass_for_neff(n_eff: float, *, mapping: str, budget: float) -> float:
    """Invert the strictly-monotone ``mass -> n_eff`` map for a target ``n_eff``.

    ``soft_clip``: n_eff = C*tanh(budget*mass/C)  =>  mass = (C/budget)*atanh(n_eff/C)
    ``linear``   : n_eff = 1 + (C-1)*mass          =>  mass  = (n_eff-1)/(C-1)
    Returns a mass in [0, 1]; raises ValueError when the requested ``n_eff`` is
    outside the achievable range for that mapping (e.g. a tier above the ceiling).
    """
    c = float(GOLDEN_MAX_N)
    if mapping == MAPPING_LINEAR:
        if n_eff < 1.0:
            return 0.0
        return max(0.0, min(1.0, (n_eff - 1.0) / (c - 1.0)))
    # soft_clip
    if n_eff >= c:
        raise ValueError(f"n_eff {n_eff} at/over the soft-clip ceiling {c}")
    if n_eff <= 0.0:
        return 0.0
    return (c / budget) * math.atanh(n_eff / c)


@dataclass(frozen=True)
class TierMargin:
    """Actionable 'what would it take' for ONE feature to move the tier.

    ``delta_value_up`` is the signed change to this feature's VALUE that lifts
    ``engine_qubits`` by +1 (holding every other feature fixed); ``p_at_tier_up``
    is the REAL score there (may be higher OR lower — P is non-monotone). None /
    reachable=False when the feature has no headroom or the tier is off-limit.
    """

    variable: str
    value: float
    activity: float
    weight: float
    clamped: bool                 # activity pinned at 0 or 1 by the bounds
    tier_up_reachable: bool
    tier_down_reachable: bool
    delta_value_up: Optional[float]
    delta_value_down: Optional[float]
    p_at_tier_up: Optional[float]
    p_at_tier_down: Optional[float]


@dataclass(frozen=True)
class OversightReport:
    """Consolidated Art.14 oversight artifact for one scored decision."""

    engine_qubits: int
    probability: float
    activity_mass: float
    n_eff: float
    is_saturated: bool
    concentration: WeightConcentration
    margins: List[TierMargin]
    notes: List[str]
    friction_status: Optional[Dict] = None  # populated by API layer if store available

    def as_dict(self) -> Dict:
        d = {
            "engine_qubits": self.engine_qubits,
            "probability": self.probability,
            "is_saturated": self.is_saturated,
            "activity_mass": round(self.activity_mass, 6),
            "n_eff": round(self.n_eff, 6),
            "concentration": {
                "herfindahl": round(self.concentration.herfindahl, 6),
                "effective_features": round(self.concentration.effective_features, 4),
                "top_variable": self.concentration.top_variable,
                "top_weight": round(self.concentration.top_weight, 6),
            },
            "margins": [
                {
                    "variable": m.variable,
                    "activity": round(m.activity, 6),
                    "weight": round(m.weight, 6),
                    "clamped": m.clamped,
                    "tier_up_reachable": m.tier_up_reachable,
                    "tier_down_reachable": m.tier_down_reachable,
                    "delta_value_up": _round_or_none(m.delta_value_up),
                    "delta_value_down": _round_or_none(m.delta_value_down),
                    "p_at_tier_up": _round_or_none(m.p_at_tier_up, 9),
                    "p_at_tier_down": _round_or_none(m.p_at_tier_down, 9),
                }
                for m in self.margins
            ],
            "notes": list(self.notes),
            "oversight_type": "deterministic_by_construction",
        }
        if self.friction_status is not None:
            d["friction_status"] = self.friction_status
        return d


def _round_or_none(v: Optional[float], nd: int = 6) -> Optional[float]:
    return None if v is None else round(v, nd)


def _delta_value_for_mass(
    desc: VariableDescriptor, weight: float, activity: float,
    delta_mass: float, *, upper: bool,
) -> Optional[float]:
    """Exact value change that alters only ``desc`` to shift mass by ``delta_mass``.

    mass = sum(w*a); varying one activity by da changes mass by w*da, and
    activity is a linear clamp of value: da = dvalue/(hi-lo). Returns dvalue, or
    None when the required activity leaves [0, 1] (no headroom in that direction).
    """
    if weight <= 0.0:
        return None
    target_a = activity + delta_mass / weight
    tol = 1e-12
    if upper and target_a > 1.0 + tol:
        return None
    if (not upper) and target_a < 0.0 - tol:
        return None
    target_a = min(1.0, max(0.0, target_a))
    lo, hi = desc.bounds
    return (target_a - activity) * (hi - lo)


def screen(
    descriptors: Sequence[VariableDescriptor],
    values: Optional[Sequence[float]] = None,
    *,
    target: float = 1.0,
    mapping: str = DEFAULT_MAPPING,
    budget: float = DEFAULT_DIMENSIONALITY_BUDGET,
) -> OversightReport:
    """Produce the consolidated oversight report for a scored decision.

    Args mirror :func:`aqoe_engine.orchestrator.run_variables` (descriptors +
    per-variable values + the same ``target``/``mapping``/``budget``). The score
    is read from the SAME kernel; nothing here recomputes or mutates it.
    """
    adaptation = effective_dimensionality(
        descriptors, values, budget=budget, mapping=mapping
    )
    weights = adaptation.weights
    activities = adaptation.activities
    # activity_mass = sum(w*a); computed directly (not n_raw/budget) to avoid a
    # float round-trip through the soft-clip argument.
    mass0 = sum(w * a for w, a in zip(weights, activities))
    q0 = adaptation.engine_qubits
    prob0 = compute_amplitude(q0, target).probability
    notes: List[str] = []

    # Adjacent-tier masses (upper may be off-limits at the ceiling). Each is
    # nudged EPS_TIER strictly past the half-integer boundary so round() lands
    # deterministically in q0+1 / q0-1 (see EPS_TIER).
    mass_up: Optional[float] = None
    if q0 + 1 <= CEILING_QUBITS:
        try:
            mass_up = _mass_for_neff(q0 + 0.5 + EPS_TIER, mapping=mapping, budget=budget)
        except ValueError:
            mass_up = None
    mass_down: Optional[float] = None
    if q0 - 1 >= 1:
        mass_down = _mass_for_neff(q0 - 0.5 - EPS_TIER, mapping=mapping, budget=budget)

    p_up = compute_amplitude(q0 + 1, target).probability if (mass_up is not None) else None
    p_down = compute_amplitude(q0 - 1, target).probability if (mass_down is not None) else None

    resolved_values = values if values is not None else [1.0] * len(descriptors)

    margins: List[TierMargin] = []
    for desc, w, a, v in zip(descriptors, weights, activities, resolved_values):
        dv_up = dv_down = None
        up_reach = dn_reach = False
        if mass_up is not None and w > 0:
            cand = _delta_value_for_mass(desc, w, a, mass_up - mass0, upper=True)
            if cand is not None and cand > 0:
                dv_up, up_reach = cand, True
        if mass_down is not None and w > 0:
            cand = _delta_value_for_mass(desc, w, a, mass_down - mass0, upper=False)
            if cand is not None and cand < 0:
                dv_down, dn_reach = cand, True
        margins.append(TierMargin(
            variable=desc.name,
            value=v,
            activity=a,
            weight=w,
            clamped=(a <= 0.0 or a >= 1.0),
            tier_up_reachable=up_reach,
            tier_down_reachable=dn_reach,
            delta_value_up=dv_up,
            delta_value_down=dv_down,
            p_at_tier_up=p_up,
            p_at_tier_down=p_down,
        ))

    saturated = prob0 >= 1.0 - SATURATION_EPS
    if saturated:
        notes.append(
            "score is saturated (P within 1e-9 of 1.0): the scalar carries almost "
            "no ranking signal — rely on the per-feature contribution decomposition, "
            "not P alone, for the human decision."
        )
    clamped_count = sum(1 for m in margins if m.clamped)
    if clamped_count:
        notes.append(
            f"{clamped_count} feature(s) have activity clamped at a domain bound "
            "(no discrimination headroom in that direction)."
        )

    return OversightReport(
        engine_qubits=q0,
        probability=prob0,
        activity_mass=mass0,
        n_eff=adaptation.n_eff,
        is_saturated=saturated,
        concentration=weight_concentration(descriptors),
        margins=margins,
        notes=notes,
    )


__all__ = [
    "SATURATION_EPS",
    "CEILING_QUBITS",
    "WeightConcentration",
    "TierMargin",
    "OversightReport",
    "weight_concentration",
    "screen",
]
