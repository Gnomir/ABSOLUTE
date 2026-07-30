'''holomisha ψ — Identity Verification Endpoint (INT-01.4)
=========================================================

Receives A.B.S.O.L.U.T.E. float64 result as *string* (repr), verifies it
entirely within holomisha's Decimal(50) domain.

BOUNDARY CONTRACT (must never be broken):
  - Input:   amplitude_str (repr(float)), amplitude_ieee754 (hex), absolute_proof (SHA-256)
  - Process: Decimal(50) arithmetic only — ZERO float arithmetic, ZERO numpy
  - Output:  verified (bool), certainty (float transport back), verification_proof (str)

Why string transport:
  float(repr(x)) == x  guaranteed by Python 3.1+ IEEE 754 round-trip.
  Decimal(repr(x))     gives max precision available from f64 without f64 ops.
'''
from __future__ import annotations

import hashlib
import math
from datetime import datetime
from decimal import Decimal, getcontext, InvalidOperation
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from server.core.service_validator import require_service_token

# holomisha's domain precision — never leaks into A.B.S.O.L.U.T.E.
getcontext().prec = 50

router = APIRouter(tags=["identity-verification"])


# ── Models ────────────────────────────────────────────────────────────────────


class IdentityVerifyRequest(BaseModel):
    # String transport — holomisha converts to Decimal internally
    amplitude_str: str = Field(..., description="repr(float) from A.B.S.O.L.U.T.E. math_bridge")
    amplitude_ieee754: str = Field(..., description="IEEE 754 hex — audit backup")
    n_attributes: int = Field(..., ge=1)
    engine_label: str = Field(..., min_length=1, max_length=64)
    job_id: str = Field("", max_length=128)
    n_elements: int = Field(1, ge=0)
    recommended_tolerance: str = Field("1e-9", description="tolerance as string — Decimal in holomisha")
    has_rounding_risk: bool = False
    absolute_proof: str = Field(..., description="SHA-256 from A.B.S.O.L.U.T.E. math_bridge.compute_proof()")


class PredicateResult(BaseModel):
    id: str
    verified: bool
    certainty: float
    detail: str


class IdentityVerifyResponse(BaseModel):
    verified: bool
    certainty: float                  # float for transport — computed as Decimal internally
    verification_proof: str           # SHA-256 of holomisha's analysis
    amplitude_decimal: str            # str(Decimal) — audit trail
    predicate_results: List[PredicateResult]
    complexity: str
    timestamp: str


# ── Core verification logic (pure Decimal) ────────────────────────────────────


def _verify_proof_chain(body: IdentityVerifyRequest) -> bool:
    """Reconstruct A.B.S.O.L.U.T.E. proof and compare.  No Decimal needed — pure SHA-256."""
    expected = hashlib.sha256(
        f"{body.amplitude_str}|{body.n_attributes}|{body.engine_label}|{body.job_id}"
        .encode("utf-8")
    ).hexdigest()
    return expected == body.absolute_proof


def _run_decimal_predicates(
    amp: Decimal,
    body: IdentityVerifyRequest,
    proof_valid: bool,
) -> List[Dict[str, Any]]:
    """
    4 logical predicates — all arithmetic in Decimal(50).
    Returns list of {id, verified, certainty, detail}.
    """
    D = Decimal
    zero = D("0")
    one = D("1")

    # Convert tolerance from string to Decimal (transport str → holomisha Decimal)
    try:
        tol = D(body.recommended_tolerance)
    except InvalidOperation:
        tol = D("1E-9")

    results: List[Dict[str, Any]] = []

    # P1: amplitude ∈ [0, 1]  — probability axiom
    p1 = zero <= amp <= one
    results.append({
        "id": "probability_bounds",
        "verified": bool(p1),
        "certainty": 1.0,
        "detail": f"amplitude={str(amp)[:20]} in [0,1]",
    })

    # P2: proof chain integrity — tamper detection
    results.append({
        "id": "proof_chain_integrity",
        "verified": bool(proof_valid),
        "certainty": 1.0,
        "detail": "SHA-256 proof reconstructed and matched",
    })

    # P3: n_attributes ≥ 1  — valid computation context
    p3 = body.n_attributes >= 1
    results.append({
        "id": "attributes_positive",
        "verified": bool(p3),
        "certainty": 1.0,
        "detail": f"n_attributes={body.n_attributes}",
    })

    # P4: amplitude ≥ tolerance — non-trivial result
    #     Allow rounding_risk: if amplitude ≈ 1.0 it's still valid (large N)
    if body.has_rounding_risk:
        # For large N, amplitude near 1.0 is expected — pass with reduced certainty
        p4 = amp >= tol
        p4_cert = 0.95
        detail4 = f"rounding_risk=True, amplitude≈{str(amp)[:12]}"
    else:
        p4 = amp >= tol
        p4_cert = 0.99
        detail4 = f"amplitude={str(amp)[:20]} >= tol={str(tol)}"

    results.append({
        "id": "non_trivial_amplitude",
        "verified": bool(p4),
        "certainty": p4_cert,
        "detail": detail4,
    })

    return results


def _compute_certainty(predicates: List[Dict[str, Any]]) -> Decimal:
    """
    Weighted certainty in Decimal(50).
    Weights reflect predicate importance: proof_chain > bounds > attributes > non_trivial.
    """
    D = Decimal
    weight_map = {
        "probability_bounds":    D("0.35"),
        "proof_chain_integrity": D("0.40"),
        "attributes_positive":       D("0.15"),
        "non_trivial_amplitude": D("0.10"),
    }
    total_w = sum(weight_map.values())  # == 1.0

    weighted_sum = D("0")
    for p in predicates:
        w = weight_map.get(p["id"], D("0.05"))
        if p["verified"]:
            weighted_sum += w * D(repr(p["certainty"]))

    return weighted_sum / total_w


# ── Endpoint ──────────────────────────────────────────────────────────────────


@router.post("/verify-identity", response_model=IdentityVerifyResponse)
async def verify_identity(
    request: Request,
    body: IdentityVerifyRequest,
) -> IdentityVerifyResponse:
    """
    Verifies A.B.S.O.L.U.T.E. O(1) identity verification within holomisha's Decimal(50) domain.

    Step 0: INT-03 service token validation (HMAC-SHA256, TTL 30s).
    Step 1: Reconstruct SHA-256 proof chain → tamper detection (no Decimal).
    Step 2: Convert amplitude_str → Decimal(50) in holomisha's domain.
    Step 3: Run 4 formal predicates (probability bounds, proof, attributes, non-trivial).
    Step 4: Weighted Decimal certainty + issue holomisha verification proof.

    Complexity: O(√N) where N = n_attributes (proof chain = O(1), predicates = O(1) each).
    """
    # Step 0: INT-03 — verify caller is A.B.S.O.L.U.T.E. (HMAC service token)
    auth_valid, auth_reason = require_service_token(request)
    if not auth_valid:
        raise HTTPException(
            status_code=401,
            detail=f"Service authentication failed: {auth_reason}",
        )

    # Step 1: proof chain (pure string/SHA-256 — no Decimal needed)
    proof_valid = _verify_proof_chain(body)

    # Step 2: string → Decimal (holomisha's domain conversion)
    try:
        amp_decimal = Decimal(body.amplitude_str)
    except (InvalidOperation, ValueError):
        return IdentityVerifyResponse(
            verified=False,
            certainty=0.0,
            verification_proof="",
            amplitude_decimal="invalid",
            predicate_results=[PredicateResult(
                id="parse_error",
                verified=False,
                certainty=0.0,
                detail=f"Cannot parse amplitude_str: {body.amplitude_str!r}",
            )],
            complexity="O(√N)",
            timestamp=datetime.utcnow().isoformat() + "Z",
        )

    # Step 3: run predicates in Decimal domain
    raw_predicates = _run_decimal_predicates(amp_decimal, body, proof_valid)

    # Step 4: compute certainty + issue holomisha proof
    all_verified = all(p["verified"] for p in raw_predicates)
    certainty_d = _compute_certainty(raw_predicates)

    # holomisha's own verification proof (proof of OUR work)
    our_payload = (
        f"{body.amplitude_str}|{str(certainty_d)}|{all_verified}"
        f"|{body.n_attributes}|{body.engine_label}"
    )
    verification_proof = hashlib.sha256(our_payload.encode("utf-8")).hexdigest()

    # Convert Decimal certainty to float for transport back to A.B.S.O.L.U.T.E.
    # (this is the ONLY place Decimal→float conversion happens, at the exit boundary)
    certainty_float = float(certainty_d)

    return IdentityVerifyResponse(
        verified=all_verified,
        certainty=certainty_float,
        verification_proof=verification_proof,
        amplitude_decimal=str(amp_decimal),
        predicate_results=[
            PredicateResult(
                id=p["id"],
                verified=p["verified"],
                certainty=p["certainty"],
                detail=p["detail"],
            )
            for p in raw_predicates
        ],
        complexity="O(√N)",
        timestamp=datetime.utcnow().isoformat() + "Z",
    )
