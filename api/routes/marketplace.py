# -*- coding: utf-8 -*-
"""
AI Training Marketplace — Phase 3
RealityForge Ω-7 MAXIMA | Author: Mironov Mykhailo Viktorovych

Credit types:
  Search Credits  — O(1) NAS searches via A.B.S.O.L.U.T.E.
  Verify Credits  — O(√N) holomisha verifications
  Certificate     — EU AI Act Article 9 compliance certificates

Endpoints:
  GET  /marketplace/packages          — available credit packages
  GET  /marketplace/balance           — current balance for license
  POST /marketplace/consume-search    — consume 1 search credit
  POST /marketplace/consume-verify    — consume 1 verify credit
  POST /marketplace/consume-cert      — consume 1 cert credit
  GET  /marketplace/tiers             — tier comparison table
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from api.utils.license_v2 import (
    LicenseV2,
    check_and_consume_search_credit,
    check_and_consume_verify_credit,
    check_and_consume_cert_credit,
    get_marketplace_balance,
)

router = APIRouter()

# ── Credit package catalogue ──────────────────────────────────────────────────

_PACKAGES: List[Dict[str, Any]] = [
    {
        "id": "search_100",
        "type": "search",
        "quantity": 100,
        "price_usd": 9.00,
        "description": "100 O(1) NAS searches — A.B.S.O.L.U.T.E. engine",
        "per_unit_usd": 0.09,
    },
    {
        "id": "search_1000",
        "type": "search",
        "quantity": 1_000,
        "price_usd": 49.00,
        "description": "1,000 O(1) NAS searches — bulk discount",
        "per_unit_usd": 0.049,
    },
    {
        "id": "verify_100",
        "type": "verify",
        "quantity": 100,
        "price_usd": 14.00,
        "description": "100 O(√N) holomisha Ψ verifications — Decimal 1e-12",
        "per_unit_usd": 0.14,
    },
    {
        "id": "verify_1000",
        "type": "verify",
        "quantity": 1_000,
        "price_usd": 99.00,
        "description": "1,000 O(√N) holomisha Ψ verifications — bulk discount",
        "per_unit_usd": 0.099,
    },
    {
        "id": "cert_1",
        "type": "cert",
        "quantity": 1,
        "price_usd": 49.00,
        "description": "1 EU AI Act Article 9 compliance certificate — SHA-256 immutable",
        "per_unit_usd": 49.00,
    },
    {
        "id": "cert_10",
        "type": "cert",
        "quantity": 10,
        "price_usd": 399.00,
        "description": "10 EU AI Act certificates — enterprise compliance pack",
        "per_unit_usd": 39.90,
    },
    {
        "id": "bundle_pro",
        "type": "bundle",
        "quantity": None,
        "price_usd": 199.00,
        "description": "Professional Bundle: 500 search + 500 verify + 5 cert",
        "includes": {"search": 500, "verify": 500, "cert": 5},
        "per_unit_usd": None,
    },
    {
        "id": "bundle_enterprise",
        "type": "bundle",
        "quantity": None,
        "price_usd": 999.00,
        "description": "Enterprise Bundle: 5000 search + 5000 verify + 50 cert + 10 chip slots",
        "includes": {"search": 5_000, "verify": 5_000, "cert": 50, "chip_slots": 10},
        "per_unit_usd": None,
    },
]

# ── Tier comparison ───────────────────────────────────────────────────────────

_TIER_TABLE = [
    {
        "tier": "starter",
        "price_usd_month": 29,
        "search_credits": 50,
        "verify_credits": 100,
        "cert_credits": 1,
        "chip_slots": 0,
        "max_qubits": "1,023",
        "coalition_tier": "none",
    },
    {
        "tier": "professional",
        "price_usd_month": 149,
        "search_credits": 1_000,
        "verify_credits": 1_000,
        "cert_credits": 10,
        "chip_slots": 5,
        "max_qubits": "5,000,000,000",
        "coalition_tier": "basic",
    },
    {
        "tier": "enterprise",
        "price_usd_month": 799,
        "search_credits": 10_000,
        "verify_credits": 10_000,
        "cert_credits": 100,
        "chip_slots": 50,
        "max_qubits": "5,000,000,000",
        "coalition_tier": "specnaz",
    },
    {
        "tier": "unlimited",
        "price_usd_month": "custom",
        "search_credits": "unlimited",
        "verify_credits": "unlimited",
        "cert_credits": "unlimited",
        "chip_slots": "unlimited",
        "max_qubits": "∞ (u64::MAX)",
        "coalition_tier": "specnaz",
    },
]


# ── Request / Response models ─────────────────────────────────────────────────

class ConsumeRequest(BaseModel):
    license_key: str = Field(..., min_length=8, max_length=128)
    task_label: Optional[str] = Field(None, max_length=128,
                                      description="Optional label for audit trail")


class ConsumeResponse(BaseModel):
    allowed: bool
    credit_type: str
    remaining: int
    unlimited: bool
    task_label: Optional[str]
    consumed_at_ms: float


class BalanceResponse(BaseModel):
    tier: str
    search: Dict[str, Any]
    verify: Dict[str, Any]
    cert: Dict[str, Any]
    chips: Dict[str, Any]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_license(request: Request) -> tuple[Optional[LicenseV2], Optional[str]]:
    """Extract license from request state. Returns (license, error_msg)."""
    state = getattr(request.state, "license", None)
    if not state or not state.get("valid"):
        return None, "Valid license required. Include X-License-Key header."
    return LicenseV2.from_state(state), None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/marketplace/packages", tags=["marketplace"])
async def list_packages() -> Dict[str, Any]:
    """
    List all available credit packages with pricing.
    Public endpoint — no license required.
    """
    return {
        "packages": _PACKAGES,
        "currency": "USD",
        "charity_note": "60% of revenue → Come Back Alive Foundation (Ukrainian Armed Forces)",
        "credit_types": {
            "search": "O(1) analytical amplitude — A.B.S.O.L.U.T.E. engine",
            "verify": "O(√N) deterministic — holomisha Ψ, Decimal 1e-12 precision",
            "cert":   "EU AI Act Article 9 certificate — SHA-256 immutable, 1 year validity",
        },
    }


@router.get("/marketplace/tiers", tags=["marketplace"])
async def list_tiers() -> Dict[str, Any]:
    """Tier comparison table with credit allocations."""
    return {
        "tiers": _TIER_TABLE,
        "note": "Additional credits purchasable via /marketplace/packages",
    }


@router.get("/marketplace/balance", tags=["marketplace"])
async def get_balance(request: Request) -> BalanceResponse:
    """
    Get current credit balance for the authenticated license.
    Reads from Redis (fast) with license object fallback.
    """
    license, err = _build_license(request)
    if err:
        raise HTTPException(status_code=401, detail=err)

    license_key = request.headers.get("X-License-Key", "")
    balance = await get_marketplace_balance(license_key, license)
    return BalanceResponse(**balance)


@router.post("/marketplace/consume-search", response_model=ConsumeResponse,
             tags=["marketplace"])
async def consume_search_credit(body: ConsumeRequest, request: Request):
    """
    Consume 1 Search Credit for an O(1) NAS operation.

    Called automatically by `/synergy/certified-nas` and `/ai/training/nas`.
    Can also be called directly by SDK clients.

    Returns HTTP 429 when search credits are exhausted.
    """
    license_key = body.license_key or request.headers.get("X-License-Key", "")
    state = getattr(request.state, "license", None)
    if not state:
        state = {"tier": "starter", "valid": True, "source": "direct"}
    license = LicenseV2.from_state(state)

    allowed, remaining = await check_and_consume_search_credit(license_key, license)

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "search_credits_exhausted",
                "message": "Кредити пошуку вичерпано. Придбайте більше на /marketplace/packages.",
                "upgrade_url": "/marketplace/tiers",
            },
        )

    return ConsumeResponse(
        allowed=True,
        credit_type="search",
        remaining=remaining,
        unlimited=(remaining == -1),
        task_label=body.task_label,
        consumed_at_ms=time.perf_counter() * 1000,
    )


@router.post("/marketplace/consume-verify", response_model=ConsumeResponse,
             tags=["marketplace"])
async def consume_verify_credit(body: ConsumeRequest, request: Request):
    """
    Consume 1 Verify Credit for an O(√N) holomisha Ψ verification.
    Returns HTTP 429 when verify credits are exhausted.
    """
    license_key = body.license_key or request.headers.get("X-License-Key", "")
    state = getattr(request.state, "license", None) or {"tier": "starter", "valid": True}
    license = LicenseV2.from_state(state)

    allowed, remaining = await check_and_consume_verify_credit(license_key, license)

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "verify_credits_exhausted",
                "message": "Кредити перевірки вичерпано. Придбайте більше на /marketplace/packages.",
            },
        )

    return ConsumeResponse(
        allowed=True,
        credit_type="verify",
        remaining=remaining,
        unlimited=(remaining == -1),
        task_label=body.task_label,
        consumed_at_ms=time.perf_counter() * 1000,
    )


@router.post("/marketplace/consume-cert", response_model=ConsumeResponse,
             tags=["marketplace"])
async def consume_cert_credit(body: ConsumeRequest, request: Request):
    """
    Consume 1 Certificate Credit for an EU AI Act Article 9 certificate.
    Returns HTTP 429 when cert credits are exhausted.
    """
    license_key = body.license_key or request.headers.get("X-License-Key", "")
    state = getattr(request.state, "license", None) or {"tier": "starter", "valid": True}
    license = LicenseV2.from_state(state)

    allowed, remaining = await check_and_consume_cert_credit(license_key, license)

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "cert_credits_exhausted",
                "message": "Кредити сертифікатів вичерпано. Придбайте на /marketplace/packages.",
                "cert_price_usd": 49.00,
            },
        )

    return ConsumeResponse(
        allowed=True,
        credit_type="cert",
        remaining=remaining,
        unlimited=(remaining == -1),
        task_label=body.task_label,
        consumed_at_ms=time.perf_counter() * 1000,
    )
