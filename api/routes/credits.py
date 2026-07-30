"""
Quantum Credits API — pay-as-you-go billing endpoints.

Endpoints:
  GET  /billing/credits/packages   — public catalog
  GET  /billing/credits/estimate   — budget calculator
  GET  /billing/credits/balance    — current balance (auth)
  GET  /billing/credits/history    — ledger (auth)
  POST /billing/credits/purchase   — buy a package (auth)
  POST /billing/credits/promo      — redeem promo code (auth)
"""
from __future__ import annotations

import logging
import secrets
import string
from datetime import datetime, timezone, timedelta
from typing import Optional

import os

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from pydantic import BaseModel, Field

from api.middleware.jwt_auth import get_current_user
from api.utils.credit_manager import (
    get_balance,
    get_history,
    get_packages,
    add_credits,
    redeem_promo,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ─── Models ──────────────────────────────────────────────────────────────────

class PurchaseRequest(BaseModel):
    package_id: str = Field(..., min_length=1, max_length=64)
    payment_method_id: Optional[str] = Field(None, max_length=255)


class PromoRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)


# ─── Public endpoints ─────────────────────────────────────────────────────────

@router.get("/billing/credits/packages")
async def list_packages():
    """Return all active credit packages. No auth required."""
    packages = await get_packages()
    return {"packages": packages}


@router.get("/billing/credits/estimate")
async def estimate_credits(
    calls_per_day: int = Query(default=100, ge=1, le=10_000_000),
    days: int = Query(default=30, ge=1, le=365),
):
    """Estimate which package fits a usage pattern."""
    total_calls = calls_per_day * days
    packages = await get_packages()

    recommended = None
    alternatives = []
    for pkg in packages:
        credits = pkg["credits"]
        if credits >= total_calls and recommended is None:
            recommended = pkg["id"]
        surplus = credits - total_calls
        if surplus >= 0:
            valid_months = round(pkg["validity_days"] / 30, 1)
            alternatives.append({
                "package": pkg["id"],
                "surplus_calls": surplus,
                "valid_months": valid_months,
            })
        else:
            shortage = total_calls - credits
            multiples = -(-total_calls // credits)  # ceiling division
            alternatives.append({
                "package": pkg["id"],
                "shortage_calls": shortage,
                "suggestion": f"buy {multiples}× {pkg['name']}",
            })

    return {
        "estimated_calls": total_calls,
        "recommended_package": recommended or "scale",
        "estimated_cost_usd": next(
            (p["price_usd"] for p in packages if p["id"] == recommended), None
        ),
        "alternatives": alternatives,
    }


# ─── Authenticated endpoints ──────────────────────────────────────────────────

@router.get("/billing/credits/balance")
async def credits_balance(current_user: dict = Depends(get_current_user)):
    user_id = current_user["user_id"]
    balance = await get_balance(user_id)
    packages = await get_packages()
    last_pkg_credits = packages[0]["credits"] if packages else 10_000
    low_balance = balance < max(100, int(last_pkg_credits * 0.1))
    return {
        "balance": balance,
        "estimated_calls_remaining": balance,
        "low_balance_warning": low_balance,
    }


@router.get("/billing/credits/history")
async def credits_history(
    page: int = Query(default=0, ge=0),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["user_id"]
    return await get_history(user_id, page=page, page_size=page_size)


@router.post("/billing/credits/purchase")
async def purchase_credits(
    body: PurchaseRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Purchase a credit package via Stripe.
    If STRIPE_SECRET_KEY is not configured, adds credits directly (dev mode).
    """
    user_id = current_user["user_id"]

    # Load package
    packages = await get_packages()
    pkg = next((p for p in packages if p["id"] == body.package_id), None)
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")

    # Dev mode — no Stripe
    stripe_secret = os.getenv("STRIPE_SECRET_KEY", "")
    if not stripe_secret or stripe_secret.startswith("sk_test_placeholder"):
        from datetime import datetime, timezone, timedelta
        expires_at = datetime.now(timezone.utc) + timedelta(days=pkg["validity_days"])
        new_balance = await add_credits(
            user_id,
            pkg["credits"],
            operation_type="purchase",
            package_id=pkg["id"],
            expires_at=expires_at,
            metadata={"dev_mode": True, "package": pkg},
        )
        # generate credits license key
        license_key = _generate_credits_key(user_id)
        return {
            "transaction_id": secrets.token_hex(16),
            "credits_added": pkg["credits"],
            "new_balance": new_balance,
            "expires_at": expires_at.isoformat(),
            "license_key": license_key,
            "mode": "dev",
        }

    # Production — create Stripe PaymentIntent
    try:
        stripe.api_key = stripe_secret
        intent = stripe.PaymentIntent.create(
            amount=pkg["price_cents"],
            currency="usd",
            payment_method=body.payment_method_id,
            confirm=True,
            metadata={
                "user_id": user_id,
                "package_id": pkg["id"],
                "credits": pkg["credits"],
            },
            automatic_payment_methods={"enabled": True, "allow_redirects": "never"},
        )
        if intent.status != "succeeded":
            raise HTTPException(status_code=402, detail="Payment not completed")

        expires_at = datetime.now(timezone.utc) + timedelta(days=pkg["validity_days"])
        new_balance = await add_credits(
            user_id,
            pkg["credits"],
            operation_type="purchase",
            package_id=pkg["id"],
            stripe_payment_id=intent.id,
            expires_at=expires_at,
        )
        license_key = _generate_credits_key(user_id)
        return {
            "transaction_id": intent.id,
            "credits_added": pkg["credits"],
            "new_balance": new_balance,
            "expires_at": expires_at.isoformat(),
            "license_key": license_key,
        }
    except stripe.StripeError as e:
        logger.error("Stripe error during credit purchase: %s", e)
        raise HTTPException(status_code=402, detail=str(e))


@router.post("/billing/credits/promo")
async def redeem_promo_code(
    body: PromoRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["user_id"]
    try:
        result = await redeem_promo(user_id, body.code)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _generate_credits_key(user_id: str) -> str:
    """Generate a QC-prefixed license key for a credits user."""
    user_hash = hex(hash(user_id) & 0xFFFFFFFF)[2:].upper().zfill(8)
    rand_chars = "".join(
        secrets.choice(string.ascii_uppercase + string.digits) for _ in range(16)
    )
    return f"QC-{user_hash}-{rand_chars}"
