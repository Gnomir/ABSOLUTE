# -*- coding: utf-8 -*-
"""Classical Sufficiency Screen endpoints.

Exposes core/classical_sufficiency_screen.py over HTTP. A caller supplies a
QUBO matrix and gets back what randomised 1-opt local search actually found on
it: the best energy, how often the restarts reached it, how many distinct local
optima they hit, how many restarts a 99% confidence would take, and the
measured cost of that on the server.

WHY THIS ENDPOINT EXISTS, AND WHAT IT DELIBERATELY DOES NOT DO
    The Entanglement Necessity Oracle already answers a similar-sounding
    question by returning a verdict ("quantum_beneficial"). ISS-087/ISS-088
    measured that index against observed difficulty over 238 instances and
    found no usable relationship (|rho| <= 0.18 pooled, 0.164 within-family,
    sign unstable). ISS-085 separately recorded that the ENO-backed fields in
    /pharma/* and /chemistry/* are computed from a SYNTHESISED archetype with
    n capped at 32 -- they do not depend on the caller's data at all.

    This endpoint is additive and changes no existing contract. It
      * analyses the matrix the caller actually sent, and says so in `basis`;
      * returns measurements and never a verdict -- there is no field here
        that classifies a problem as needing quantum hardware;
      * carries its own limits in the payload (`disclaimer`), not only in docs.

    The ISS-085 defect in the existing pharma/chemistry responses is NOT fixed
    here: that would change three published contracts plus the UI and is
    waiting on the Inventor's decision (P4.5).

Validation of the numbers this returns: experiments/eni_validation/README.md
(substitution check rho = 0.9865 over 103 instances with the exact optimum
known; confidence labels calibrated over 112 planted instances with 47 genuine
failures, all of them warned).
"""
from __future__ import annotations

import math
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from api.routes.pharma_discovery import _gate_free_tier
from core.classical_sufficiency_screen import (
    DEFAULT_RESTARTS,
    DISCLAIMER,
    screen_qubo,
)

router = APIRouter()

# Bounds the server's own work. The screen is O(restarts * flips * n), so a
# 256x256 matrix at 2000 restarts is the ceiling that keeps one request well
# under a second of CPU on the measured hardware (0.71 ms/restart at n=160).
_MAX_VARS = 256
_MAX_RESTARTS = 2_000


class ScreenRequest(BaseModel):
    """A QUBO to screen. Minimises x^T Q x over x in {0,1}^n."""

    matrix: List[List[float]] = Field(
        ...,
        min_length=1,
        max_length=_MAX_VARS,
        description="Square n x n QUBO cost matrix, n <= 256.",
    )
    restarts: int = Field(
        DEFAULT_RESTARTS,
        ge=1,
        le=_MAX_RESTARTS,
        description=(
            "Independent randomised descents. The published calibration used "
            f"{DEFAULT_RESTARTS}; changing it changes the resolution floor of "
            "hit_fraction and therefore the confidence label."
        ),
    )
    seed: int = Field(
        0, ge=0, le=2**32 - 1,
        description="Fixes the restarts so the response is reproducible.",
    )

    @field_validator("matrix")
    @classmethod
    def _validate_matrix(cls, v):
        n = len(v)
        if n == 0:
            raise ValueError("matrix не може бути порожньою")
        if n > _MAX_VARS:
            raise ValueError(f"matrix завелика: n={n} > {_MAX_VARS}")
        for i, row in enumerate(v):
            if len(row) != n:
                raise ValueError(
                    f"matrix мусить бути квадратною: рядок {i} має довжину "
                    f"{len(row)}, а не {n}"
                )
            for j, val in enumerate(row):
                if not math.isfinite(val):
                    raise ValueError(
                        f"matrix[{i}][{j}] не є скінченним числом: {val!r}"
                    )
        return v


class ScreenResponse(BaseModel):
    n_vars: int
    restarts: int
    # Echoed back because the response is only reproducible together with it:
    # a client that renders `basis` from its own state would show the seed
    # currently in its form, not the one this measurement actually ran under.
    seed: int

    best_energy: float
    best_solution: List[int]
    hit_fraction: float
    distinct_local_optima: int
    deceptiveness: float

    expected_restarts: float
    restarts_for_99pct: int
    ms_per_restart: float
    projected_ms_for_99pct: float

    hits: int
    optimum_confidence: str
    confidence_basis: str
    confidence_code: str

    elapsed_ms: float
    summary: str
    notes: List[str]
    note_codes: List[str]

    basis: str
    disclaimer: str
    disclaimer_id: str
    validation: str


_BASIS = (
    "Measured on the matrix supplied in this request: {n} variables, "
    "{r} randomised 1-opt descents, seed {s}. No archetype, no synthesised "
    "stand-in, no cap on n below the request size."
)

_VALIDATION = (
    "hit_fraction is measured against the best value found, not a known "
    "optimum; that substitution tracks the true hit rate with Spearman "
    "rho = 0.9865 (mean absolute difference 0.0266) over 103 instances whose "
    "optimum was found by exhaustive enumeration. The optimum_confidence "
    "labels were calibrated on 112 planted instances (n up to 160) whose "
    "optimum is proven by construction, containing 47 genuine failures: all "
    "47 were labelled 'weak', none 'strong'. 'moderate' was correct 35/35. "
    "See experiments/eni_validation/README.md."
)


@router.post("/sufficiency/screen", response_model=ScreenResponse)
async def screen(request: Request, body: ScreenRequest) -> ScreenResponse:
    """How much cheap classical search does this QUBO actually need?

    Runs `restarts` independent randomised 1-opt descents on the caller's own
    matrix and reports what they found. Returns measurements only: there is no
    verdict field, and in particular nothing here classifies the problem as
    requiring quantum hardware. `best_energy` is the best value these restarts
    reached, not a proven global optimum -- `optimum_confidence` says how much
    the evidence supports it and nothing stronger.
    """
    await _gate_free_tier(request, "/sufficiency/screen", tool="screening")

    try:
        report = screen_qubo(
            body.matrix,
            restarts=body.restarts,
            seed=body.seed,
        )
    except ValueError as exc:
        # Pydantic already rejects the malformed shapes; this covers anything
        # the core module validates and the schema does not.
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return ScreenResponse(
        n_vars=report.n_vars,
        restarts=report.restarts,
        seed=body.seed,
        best_energy=report.best_energy,
        best_solution=report.best_solution,
        hit_fraction=report.hit_fraction,
        distinct_local_optima=report.distinct_local_optima,
        deceptiveness=report.deceptiveness,
        expected_restarts=report.expected_restarts,
        restarts_for_99pct=report.restarts_for_99pct,
        ms_per_restart=report.ms_per_restart,
        projected_ms_for_99pct=report.projected_ms_for_99pct,
        hits=report.hits,
        optimum_confidence=report.optimum_confidence,
        confidence_basis=report.confidence_basis,
        confidence_code=report.confidence_code,
        elapsed_ms=report.elapsed_ms,
        summary=report.summary(),
        notes=report.notes,
        note_codes=report.note_codes,
        basis=_BASIS.format(n=report.n_vars, r=report.restarts, s=body.seed),
        disclaimer=report.disclaimer,
        disclaimer_id=report.disclaimer_id,
        validation=_VALIDATION,
    )


@router.get("/sufficiency/capabilities")
async def capabilities() -> dict:
    """What the screen measures, what it refuses to claim, and its limits."""
    return {
        "service": "Classical Sufficiency Screen",
        "question_answered": (
            "How many randomised 1-opt restarts does this QUBO instance need "
            "before local search is likely to have found its best basin, and "
            "what does that cost in milliseconds?"
        ),
        "returns": [
            "best_energy", "best_solution", "hit_fraction",
            "distinct_local_optima", "deceptiveness", "expected_restarts",
            "restarts_for_99pct", "ms_per_restart", "projected_ms_for_99pct",
            "optimum_confidence", "confidence_basis", "notes",
            # Machine-readable twins of the two conditional English texts, so
            # a client can render them in its own language without re-encoding
            # the conditions that produced them.
            "confidence_code", "note_codes", "disclaimer_id",
        ],
        "does_not_return": [
            "any verdict or classification of the problem",
            "any statement about quantum hardware or quantum advantage",
            "a proof that best_energy is the global optimum",
            "a hardness estimate for branch-and-bound or commercial exact "
            "solvers (measured to behave differently -- ISS-088)",
        ],
        "confidence_levels": {
            "strong": (
                "many independent restarts converged to the same value across "
                "few distinct local optima. Correct 10/10 on the random n=20 "
                "set; never appeared on an instance whose proven optimum was "
                "missed, so its error rate is unbounded rather than measured."
            ),
            "moderate": "reached by >=5% of restarts. Correct 35/35.",
            "weak": (
                "reached by <5% of restarts. Found the optimum 30/77 times -- "
                "this is the warning label, and all 47 measured failures "
                "carried it."
            ),
        },
        "limits": {
            "max_variables": _MAX_VARS,
            "max_restarts": _MAX_RESTARTS,
            "default_restarts": DEFAULT_RESTARTS,
            "calibration_sizes": "n = 20 (random families), n up to 160 (planted)",
            "not_validated_on": (
                "QPLIB / Biq Mac / G-set standard benchmark libraries"
            ),
        },
        "measured_cost": {
            "n_20": "0.052 ms per restart",
            "n_80": "0.156 ms per restart",
            "n_160": "0.712 ms per restart",
            "conditions": (
                "consumer laptop, Windows 10.0.26340, Python 3.11.6, "
                "numpy 1.26.4; CPU frequency and thermal state not controlled"
            ),
        },
        "disclaimer": DISCLAIMER,
        "validation": _VALIDATION,
    }
