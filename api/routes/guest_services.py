"""
Guest Service Purchase — zero-registration, pay-per-outcome access.

K-308 (19.09.2026, audit/findings/K.md): partner directive, verbatim --
"користувач одним рухом, робить оплату послуги, та отримує акаунт з
історією" (the user, in one motion, pays for a service and gets an
account with history). A visitor never sees the self-service
subscription plans (/billing) -- they pick one real service bundle
(the same catalog reused from api/routes/credits.py's credit_packages
table, re-priced in K-308's migration to real one-time bundles instead
of the old, ~100-250x-overpriced generic "credits"), pays, and:
  - a brand-new account is auto-registered under the email they paid
    with (random generated password, meeting the same policy as
    /auth/register -- see auth.py::RegisterRequest.validate_password),
  - the purchased credits are granted via the SAME ledger
    (api/utils/credit_manager.py) every registered user already uses,
  - a login email is sent (real EmailService, log-only in dev without
    SENDGRID_API_KEY -- same graceful degradation as every other
    transactional email in this codebase).
If the email already belongs to an existing account, no password is
generated or touched -- the purchase just tops up that account's real
credit balance (a returning customer buying one more bundle without
committing to a subscription).

Endpoints:
  GET  /services/catalog          — public, real service bundles (no auth)
  POST /services/guest-purchase   — public, pay + auto-provision (no auth)

Payment: mirrors credits.py's own purchase_credits() exactly (same
dev-mode-without-Stripe-key fallback, same production PaymentIntent
flow) -- deliberately not a new payment code path.
"""
from __future__ import annotations

import logging
import os
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Optional

import stripe
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field, field_validator

from api.utils.credit_manager import add_credits, get_packages

logger = logging.getLogger(__name__)
router = APIRouter()


class GuestPurchaseRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    package_id: str = Field(..., min_length=1, max_length=64)
    payment_method_id: Optional[str] = Field(None, max_length=255)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        import re
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', v):
            raise ValueError("Invalid email format")
        return v.lower()


def _generate_secure_password() -> str:
    """Meets auth.py::RegisterRequest.validate_password exactly (12+ chars,
    uppercase, digit, special char) -- guaranteed by construction, not
    checked after the fact against a policy that could silently drift."""
    specials = "!@#$%^&*()_+-=[]{}|;:,.<>?"
    parts = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.digits),
        secrets.choice(specials),
        secrets.choice(string.ascii_lowercase),
    ]
    remaining_pool = string.ascii_letters + string.digits + specials
    parts += [secrets.choice(remaining_pool) for _ in range(12)]
    secrets.SystemRandom().shuffle(parts)
    return "".join(parts)


@router.get("/services/catalog", summary="Real, single-purchase service bundles (public)")
async def services_catalog():
    """No auth. The same real bundles a returning customer would see on
    /billing/credits -- a guest sees a subset of the same real catalog,
    never the self-service subscription plans (/billing)."""
    packages = await get_packages()
    return {"packages": packages}


@router.post("/services/guest-purchase", summary="Pay for one service bundle, no account required (public)")
async def guest_purchase(body: GuestPurchaseRequest, background_tasks: BackgroundTasks):
    packages = await get_packages()
    pkg = next((p for p in packages if p["id"] == body.package_id), None)
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")

    stripe_secret = os.getenv("STRIPE_SECRET_KEY", "")
    dev_mode = not stripe_secret or stripe_secret.startswith("sk_test_placeholder")

    if not dev_mode:
        try:
            stripe.api_key = stripe_secret
            intent = stripe.PaymentIntent.create(
                amount=pkg["price_cents"],
                currency="usd",
                payment_method=body.payment_method_id,
                confirm=True,
                receipt_email=body.email,
                metadata={
                    "purchase_type": "guest_service",
                    "email": body.email,
                    "package_id": pkg["id"],
                    "credits": pkg["credits"],
                },
                automatic_payment_methods={"enabled": True, "allow_redirects": "never"},
            )
            if intent.status != "succeeded":
                raise HTTPException(status_code=402, detail="Payment not completed")
            payment_id = intent.id
        except stripe.StripeError as e:
            logger.error("Stripe error during guest purchase: %s", e)
            raise HTTPException(status_code=402, detail=str(e))
    else:
        payment_id = f"dev_{secrets.token_hex(8)}"

    from api.middleware.jwt_auth import get_auth_manager
    auth = get_auth_manager()
    is_new_account = auth._get_user_hash(body.email) is None

    generated_password: Optional[str] = None
    if is_new_account:
        generated_password = _generate_secure_password()
        auth.register_user(body.email, generated_password, role="user")
        logger.info("Guest purchase auto-registered a new account: %s", body.email)

    expires_at = datetime.now(timezone.utc) + timedelta(days=pkg["validity_days"])
    new_balance = await add_credits(
        body.email,
        pkg["credits"],
        operation_type="guest_purchase",
        package_id=pkg["id"],
        stripe_payment_id=payment_id,
        expires_at=expires_at,
        metadata={"dev_mode": dev_mode, "new_account": is_new_account},
    )

    from utils.email_service import email_service
    if is_new_account:
        background_tasks.add_task(
            email_service.send_guest_account_created,
            to_email=body.email,
            password=generated_password,
            package_name=pkg["name"],
            credits_added=pkg["credits"],
        )

    return {
        "transaction_id": payment_id,
        "email": body.email,
        "new_account": is_new_account,
        "credits_added": pkg["credits"],
        "new_balance": new_balance,
        "expires_at": expires_at.isoformat(),
        "mode": "dev" if dev_mode else "live",
    }
