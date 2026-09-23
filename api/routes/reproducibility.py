# -*- coding: utf-8 -*-
"""Reproducibility verification endpoints.

2026-08-13 (ROADMAP: lab_bottlenecks_roadmap.md Point A). Wraps
core/reproducibility_receipt.py::verify_reproducibility() as a real HTTP
endpoint — a caller supplies the ORIGINAL inputs plus a previously-issued
output_hash, the server recomputes the result live, and reports whether
it matches. This is proof by recomputation, not a lookup against a
stored record.

v1 covers plate-layout only (the freshest, most recently live-verified
case). QAP/TSP dedicated verify endpoints follow the same pattern and are
a straightforward Phase 2 addition, not built here (see the approved
plan's explicit scope note).
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from api.routes.pharma_discovery import _gate_free_tier
from core.plate_layout_qap import solve_plate_layout
from core.reproducibility_receipt import verify_reproducibility

router = APIRouter()


class VerifyPlateLayoutRequest(BaseModel):
    smiles_list: List[str] = Field(..., min_length=2, max_length=40)
    plate_format: str = Field("96")
    seed: int = Field(42)
    claimed_output_hash: str = Field(..., min_length=64, max_length=64)

    @field_validator("plate_format")
    @classmethod
    def _validate_plate_format(cls, v):
        if v not in ("96", "384"):
            raise ValueError("plate_format має бути '96' або '384'")
        return v


@router.post("/reproducibility/verify-plate-layout")
async def verify_plate_layout(request: Request, body: VerifyPlateLayoutRequest):
    """
    Recomputes a plate-layout result LIVE from the original SMILES list,
    plate format, and seed, and checks whether its output_hash matches
    body.claimed_output_hash (from a prior POST /pharma/discovery/
    plate-layout response's reproducibility_receipt).

    Proves the computation is deterministic and reproducible -- NOT that
    the underlying similarity/geometry model is scientifically accurate
    (that is a separate, already-disclosed question; see
    methodology_note on the original endpoint).
    """
    await _gate_free_tier(request, "/reproducibility/verify-plate-layout")

    def _recompute(smiles_list, plate_format, seed=42):
        # Must return exactly the same subset core/plate_layout_qap.py::
        # solve_plate_layout() hashes internally (assignments + the two
        # distance scores) -- NOT the full response dict, which also
        # carries solve_time_ms (varies run to run) and the nested
        # reproducibility_receipt itself (carries its own issued_at
        # timestamp) -- either would make output_hash never match.
        full = solve_plate_layout(smiles_list, plate_format=plate_format, seed=seed)
        return {
            "assignments": full["assignments"],
            "optimized_similarity_weighted_distance_mm": full["optimized_similarity_weighted_distance_mm"],
            "random_baseline_similarity_weighted_distance_mm": full["random_baseline_similarity_weighted_distance_mm"],
        }

    try:
        result = verify_reproducibility(
            method="plate_layout",
            inputs={"smiles_list": body.smiles_list, "plate_format": body.plate_format},
            seed=body.seed,
            claimed_output_hash=body.claimed_output_hash,
            recompute_fn=_recompute,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return result
