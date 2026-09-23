"""A.B.S.O.L.U.T.E. - Subscription & Billing API

Enterprise-grade subscription management with Stripe integration.
Handles plan upgrades/downgrades, billing cycles, webhooks, and invoices.

Author: Chief Architect
Date: 18 квітня 2026
Status: PRODUCTION READY
"""

import os
import hashlib
import logging
import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Optional, List

import stripe
from fastapi import APIRouter, BackgroundTasks, Request, HTTPException, Header
from pydantic import BaseModel, Field, field_validator

from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
from api.db.async_repo import AsyncComputeRepository
from api.utils.license_v2 import _TIER_DEFAULTS_V2

logger = logging.getLogger(__name__)

router = APIRouter()

# Initialize async PostgreSQL repository
repo = AsyncComputeRepository()

# Stripe configuration
stripe.api_key = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")

# Plan definitions (aligned with license tiers).
#
# K-245 (06.09.2026): qubit_limit/wasm_limit now READ from
# api.utils.license_v2._TIER_DEFAULTS_V2 (the canonical tier-limits
# source) instead of an independent literal here. K-244 found this dict
# showing 50,000/500,000/1,000,000,000 to customers on /billing while the
# license actually issued (_PLAN_MAX_QUBITS below) was capped at
# 20,000/200,000/1,000,000 -- a paying enterprise customer was promised
# 1000x more qubits than they'd ever receive. Both numbers are now the
# same value by construction, not just by coincidence.
PLANS = {
    "starter": {
        "stripe_price_id_monthly": os.getenv(
            "STRIPE_PRICE_STARTER_MONTHLY", ""
        ),
        "stripe_price_id_annual": os.getenv(
            "STRIPE_PRICE_STARTER_ANNUAL", ""
        ),
        "qubit_limit": _TIER_DEFAULTS_V2["starter"]["max_qubits"],
        "rust_native_limit": 1_023,      # always 1023 — hardware max
        "wasm_limit": _TIER_DEFAULTS_V2["starter"]["max_qubits"],
        "session_limit": 1,
        "module_limit": 1,
        # K-243 (06.09.2026, partner directive): re-priced from $500/mo to
        # $29/mo -- goal is to make this affordable for under-funded
        # academic labs, small startups, and clinics that need the
        # technology but cannot afford supercomputers or quantum hardware
        # access, not just enterprise buyers. See audit/findings/K.md.
        "price_monthly": 2900,   # $29.00 in cents
        "price_annual": 29000,   # $290.00 in cents
    },
    "professional": {
        "stripe_price_id_monthly": os.getenv(
            "STRIPE_PRICE_PROFESSIONAL_MONTHLY", ""
        ),
        "stripe_price_id_annual": os.getenv(
            "STRIPE_PRICE_PROFESSIONAL_ANNUAL", ""
        ),
        "qubit_limit": _TIER_DEFAULTS_V2["professional"]["max_qubits"],
        "rust_native_limit": 1_023,
        "wasm_limit": _TIER_DEFAULTS_V2["professional"]["max_qubits"],
        "session_limit": 3,
        "module_limit": 2,
        # K-243 (06.09.2026, partner directive): re-priced from $2,500/mo
        # to $49/mo -- see starter tier comment above for rationale.
        "price_monthly": 4900,   # $49.00 in cents
        "price_annual": 49000,   # $490.00 in cents
    },
    "enterprise": {
        "stripe_price_id_monthly": os.getenv(
            "STRIPE_PRICE_ENTERPRISE_MONTHLY", ""
        ),
        "stripe_price_id_annual": os.getenv(
            "STRIPE_PRICE_ENTERPRISE_ANNUAL", ""
        ),
        "qubit_limit": _TIER_DEFAULTS_V2["enterprise"]["max_qubits"],
        "rust_native_limit": 1_023,
        "wasm_limit": _TIER_DEFAULTS_V2["enterprise"]["max_qubits"],
        "session_limit": 10,
        "module_limit": 999,
        # K-243 (06.09.2026, partner directive): re-priced from $12,500/mo
        # to $79/mo -- see starter tier comment above for rationale.
        "price_monthly": 7900,   # $79.00 in cents
        "price_annual": 79000,   # $790.00 in cents
    },
    # Unlimited is a private contract — NOT exposed via public API
    "unlimited": {
        "stripe_price_id_monthly": os.getenv(
            "STRIPE_PRICE_UNLIMITED_MONTHLY", ""
        ),
        "stripe_price_id_annual": os.getenv(
            "STRIPE_PRICE_UNLIMITED_ANNUAL", ""
        ),
        "qubit_limit": 5_000_000_000,
        "rust_native_limit": 1_023,
        "wasm_limit": 5_000_000_000,
        "session_limit": 999,
        "module_limit": 999,
        "price_monthly": 5000000,  # $50,000.00 in cents (K-229 03.09.2026: halved)
        "price_annual": 50000000,  # $500,000.00 in cents
    },
    # K-245: contract is admin-only (api/routes/admin_contracts.py) --
    # deliberately absent from PUBLIC_PLANS below and from
    # SubscribeRequest/AdminGrantSubscriptionRequest's valid-plan lists,
    # so it can never be selected through Stripe checkout. No price: a
    # contract is invoiced per its signed agreement, not billed through
    # this self-service price table.
}


# ============================================================================
# License Key Generation
# ============================================================================

_PLAN_PREFIX = {
    "starter":      "STR",
    "professional": "PRO",
    "enterprise":   "ENT",
    "unlimited":    "UNL",
}

_PLAN_VALIDITY_DAYS = {
    "starter":      365,
    "professional": 365,
    "enterprise":   365,
    "unlimited":    3650,
}

# K-245: starter/professional/enterprise now read max_qubits from the same
# canonical _TIER_DEFAULTS_V2 as PLANS above -- this was the ONE place that
# already had the right numbers (K-244 found PLANS disagreeing with this
# dict); now there's only one number per tier, not two that happen to match.
# "free" and "unlimited" stay as their own historical values here: "free"
# has no _TIER_DEFAULTS_V2 entry (it's the JWT-session credit-gated tier,
# never a License row), and license_server.db's "unlimited" ceiling
# (5B) predates and is independent of license_v2's newer 1e18 sentinel.
_PLAN_MAX_QUBITS = {
    "free":         100,
    "starter":      _TIER_DEFAULTS_V2["starter"]["max_qubits"],
    "professional": _TIER_DEFAULTS_V2["professional"]["max_qubits"],
    "enterprise":   _TIER_DEFAULTS_V2["enterprise"]["max_qubits"],
    "unlimited":    5_000_000_000,
}


def _license_db_path() -> str:
    return str(Path(os.getenv("DATA_DIR", "data")) / "license_server.db")


def _generate_license_key(plan: str) -> str:
    """Generate a unique license key: PRO-XXXX-XXXX-XXXX-XXXX."""
    prefix = _PLAN_PREFIX.get(plan, "LIC")
    token = secrets.token_hex(8).upper()  # 16 hex chars
    parts = [token[i:i+4] for i in range(0, 16, 4)]
    return f"{prefix}-{'-'.join(parts)}"


def _provision_license(
    user_id: str,
    user_email: str,
    plan: str,
    stripe_subscription_id: Optional[str] = None,
) -> str:
    """
    Create a license record in license_server.db for a paying customer.
    Returns the generated license key.

    Called from the Stripe webhook when checkout.session.completed fires.
    """
    db_path = _license_db_path()
    validity_days = _PLAN_VALIDITY_DAYS.get(plan, 365)
    max_qubits = _PLAN_MAX_QUBITS.get(plan, 1_023) or 0
    expires_at = (
        datetime.now(timezone.utc) + timedelta(days=validity_days)
    ).isoformat()

    license_key = _generate_license_key(plan)

    try:
        conn = sqlite3.connect(db_path)
        # Ensure licenses table exists (schema may not have been run yet)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS licenses (
                id TEXT PRIMARY KEY,
                license_key TEXT UNIQUE NOT NULL,
                customer_email TEXT,
                user_id TEXT,
                tier TEXT NOT NULL DEFAULT 'starter',
                status TEXT NOT NULL DEFAULT 'active',
                expires_at TEXT,
                validation_count INTEGER DEFAULT 0,
                max_validations_per_month INTEGER,
                hardware_id TEXT,
                modules TEXT DEFAULT '[]',
                fraud_score REAL DEFAULT 0.0,
                hardware_tolerance_score INTEGER DEFAULT 100,
                stripe_subscription_id TEXT
            )
        """)
        import uuid as _uuid
        conn.execute(
            """
            INSERT INTO licenses
                (id, license_key, customer_email, user_id, tier, status,
                 expires_at, max_validations_per_month, stripe_subscription_id)
            VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?)
            """,
            (
                str(_uuid.uuid4()),
                license_key,
                user_email,
                str(user_id),
                plan,
                expires_at,
                PLANS.get(plan, {}).get("session_limit", 1) * 10_000,
                stripe_subscription_id,
            ),
        )
        conn.commit()
        conn.close()
        logger.info(
            f"License provisioned: key={license_key[:8]}… "
            f"plan={plan} user={user_id} expires={expires_at[:10]}"
        )
    except Exception as e:
        logger.error(f"License provisioning failed for user {user_id}: {e}")
        raise

    return license_key


# ============================================================================
# Pydantic Models
# ============================================================================


class SubscribeRequest(BaseModel):
    plan: str = Field(..., min_length=3, max_length=20)
    billing_cycle: str = Field(default="monthly")
    success_url: str = Field(..., min_length=10)
    cancel_url: str = Field(..., min_length=10)

    @field_validator("plan")
    @classmethod
    def validate_plan(cls, v):
        # K-245 (06.09.2026): "unlimited" removed from this self-service
        # Stripe checkout path -- PLANS["unlimited"]'s own comment already
        # said "private contract — NOT exposed via public API", but this
        # validator contradicted that by accepting it here anyway (found
        # during the same audit that added "contract", which is likewise
        # deliberately excluded). Both are grantable only by an admin:
        # unlimited via POST /billing/admin/grant, contract via the
        # dedicated api/routes/admin_contracts.py.
        valid_plans = ["starter", "professional", "enterprise"]
        if v not in valid_plans:
            raise ValueError(
                f"Недійсний тариф: {v}. Має бути одним з {valid_plans}"
            )
        return v

    @field_validator("billing_cycle")
    @classmethod
    def validate_billing_cycle(cls, v):
        if v not in ["monthly", "annual"]:
            raise ValueError(
                f"Недійсний цикл оплати: {v}. Має бути 'monthly' або 'annual'"
            )
        return v


class UpgradeRequest(BaseModel):
    new_plan: str = Field(..., min_length=3, max_length=20)
    billing_cycle: Optional[str] = Field(default=None)

    @field_validator("new_plan")
    @classmethod
    def validate_new_plan(cls, v):
        # K-327 (19.09.2026, audit/findings/K.md K-323): "unlimited" was
        # still allowed here even though K-245 (06.09.2026) already
        # removed it from SubscribeRequest.validate_plan for the exact
        # same reason -- a self-service Stripe UPGRADE could switch an
        # existing subscriber straight to "unlimited" (admin-only, private
        # contract per PLANS["unlimited"]'s own comment), completely
        # bypassing the rule new subscriptions already enforced.
        valid_plans = ["starter", "professional", "enterprise"]
        if v not in valid_plans:
            raise ValueError(
                f"Недійсний тариф: {v}. Має бути одним з {valid_plans}"
            )
        return v


class CancelSubscriptionResponse(BaseModel):
    message: str
    subscription_id: str
    cancel_at: str
    access_until: str


class SubscriptionStatus(BaseModel):
    subscription_id: str
    plan: str
    status: str
    billing_cycle: str
    current_period_start: str
    current_period_end: str
    cancel_at_period_end: bool
    qubit_limit: int
    session_limit: int
    amount: int
    currency: str


class CheckoutSession(BaseModel):
    checkout_url: str
    session_id: str
    plan: str
    amount: int


class InvoiceItem(BaseModel):
    invoice_id: str
    amount: int
    currency: str
    status: str
    created_at: str
    pdf_url: Optional[str] = None


# ============================================================================
# Helper Functions
# ============================================================================


def _get_plan_details(plan: str, billing_cycle: str) -> dict:
    """Get plan details including Stripe price ID."""
    plan_data = PLANS.get(plan)
    if not plan_data:
        raise ValueError(f"Недійсний тариф: {plan}")

    price_id = (
        plan_data[f"stripe_price_id_{billing_cycle}"]
        if billing_cycle == "monthly"
        else plan_data[f"stripe_price_id_{billing_cycle}"]
    )

    return {
        "plan": plan,
        "price_id": price_id,
        "billing_cycle": billing_cycle,
        "amount": (
            plan_data["price_monthly"]
            if billing_cycle == "monthly"
            else plan_data["price_annual"]
        ),
        "qubit_limit": plan_data["qubit_limit"],
        "session_limit": plan_data["session_limit"],
    }


# K-344 (21.09.2026, партнерське прохання): підписка (starter/professional/
# enterprise) не нараховувала жодних Quantum Credits -- клієнт платив за
# план, але не отримував ані єдиного кредиту, тоді як разові пакети
# (/billing/credits) продають той самий кредит за курсом 5 QC/$1
# (api/utils/credit_manager.py + credit_packages: ADMET-пакет $1 = 5
# credits, той самий курс на кожному з 4 пакетів). Партнерська вказівка,
# дослівно: "За 1 долар клієнт отримує 5 кредитів" + 3 приклади (starter
# $29->150, professional $49->250, enterprise $79->400). Формула нижче --
# 5 QC/$, округлено до найближчих 50 -- відтворює УСІ 3 приклади точно
# (29*5=145->150, 49*5=245->250, 79*5=395->400) і водночас узгоджена з
# річними цінами того самого плану без потреби в окремій таблиці для них
# (290*5=1450, 490*5=2450, 790*5=3950 -- усі вже кратні 50, округлення
# не змінює значення).
def _subscription_credits(amount_cents: int) -> int:
    """Credits granted for a subscription charge of `amount_cents`, at the
    same 5 QC/$1 rate as the standalone credit packages, rounded to the
    nearest 50 QC for a round number on the invoice/ledger."""
    raw = amount_cents * 5 // 100
    return int(round(raw / 50)) * 50


async def _grant_subscription_credits(
    user_id: str, credits: int, plan: str, billing_cycle: str,
    stripe_payment_id: Optional[str] = None,
) -> None:
    """Best-effort credit grant -- a failure here must never block the
    subscription itself from activating (same defensive pattern as
    _provision_license's own try/except in the webhook handler below).
    `credits` is the already-computed QC amount (see _subscription_credits
    for a fresh subscribe/renewal, or the delta for an upgrade)."""
    if credits <= 0:
        return
    try:
        from api.utils.credit_manager import add_credits
        new_balance = await add_credits(
            user_id=user_id,
            amount=credits,
            operation_type="subscription_grant",
            package_id=f"subscription:{plan}:{billing_cycle}",
            stripe_payment_id=stripe_payment_id,
            metadata={"plan": plan, "billing_cycle": billing_cycle},
        )
        logger.info(
            f"Subscription credits granted: user={user_id} plan={plan} "
            f"+{credits}QC -> balance={new_balance}"
        )
    except Exception as e:
        logger.error(f"Subscription credit grant failed for user {user_id}: {e}")


async def _get_user_subscription(user_id: str) -> Optional[dict]:
    """Get user's subscription from database."""
    return await repo.get_subscription(user_id)


async def _update_user_subscription(
    user_id: str, subscription_data: dict
):
    """Update user's subscription in database (async).

    K-327 (19.09.2026, audit/findings/K.md K-323): the old version filtered
    subscription_data.items() to a key allowlist and splatted it straight
    into repo.update_subscription(**kwargs) -- 'plan' wasn't in that
    allowlist at all, and the caller below passes "amount" while the repo
    method's real parameter is `amount_cents`, so even adding the key name
    verbatim would still have silently no-op'd. upgrade_subscription()
    (below) has always called this with a real 'plan' after a successful
    Stripe change, but the LOCAL subscription record's plan never actually
    updated -- Stripe's truth and this table's truth silently diverged.
    Explicit mapping now, so a field-name mismatch like this can't hide
    behind a generic dict filter again.
    """
    existing = await repo.get_subscription(user_id)

    if existing:
        await repo.update_subscription(
            subscription_id=existing["id"],
            status=subscription_data.get("status"),
            stripe_subscription_id=subscription_data.get("stripe_subscription_id"),
            current_period_start=subscription_data.get("current_period_start"),
            current_period_end=subscription_data.get("current_period_end"),
            plan=subscription_data.get("plan"),
            billing_cycle=subscription_data.get("billing_cycle"),
            amount_cents=subscription_data.get("amount"),
        )
    else:
        await repo.create_subscription(
            user_id=user_id,
            plan=subscription_data.get("plan", "starter"),
            stripe_subscription_id=subscription_data.get(
                "stripe_subscription_id"
            ),
            billing_cycle=subscription_data.get("billing_cycle", "monthly"),
            # K-327: was "amount_cents" here, but every real caller
            # (subscribe()/upgrade_subscription() below, via
            # _get_plan_details()) only ever provides "amount" -- same
            # field-name mismatch class as the update branch above.
            amount_cents=subscription_data.get("amount", 0)
        )


# ============================================================================
# API Endpoints
# ============================================================================


@router.post(
    "/billing/subscribe",
    response_model=CheckoutSession,
    summary="Create Stripe Checkout session for new subscription",
)
async def subscribe(
    body: SubscribeRequest,
    request: Request,
):
    """
    Create a new Stripe Checkout session for subscription.

    Redirects user to hosted Stripe payment page. K-327 (19.09.2026,
    audit/findings/K.md K-323, партнер: "Додати dev-режим без Stripe"):
    without a real STRIPE_SECRET_KEY, this used to hard-503 unconditionally
    -- "Stripe not configured. Contact support." -- with no path forward at
    all for local/dev deployments, exactly the symptom the partner reported
    ("не можу відказатись [від стартового плану] і обрати інший"). Same
    dev-mode-without-Stripe pattern as api/routes/credits.py::
    purchase_credits() -- persists the subscription directly, no real
    payment.
    """
    stripe_secret = os.getenv("STRIPE_SECRET_KEY", "")
    _dev_mode = not stripe_secret or stripe_secret.startswith("sk_test_placeholder")

    try:
        # Get current user
        current_user = await get_current_user(request)
        user_id = current_user.get("user_id") or current_user.get("sub")
        user_email = current_user.get("email")

        # Check if user already has active subscription
        existing_sub = await repo.get_subscription(user_id)
        if existing_sub and existing_sub.get("status") == "active":
            raise HTTPException(
                status_code=400,
                detail=(
                    "У вас уже є активна підписка. "
                    "Використайте /billing/upgrade, щоб змінити тариф."
                ),
            )

        # Get plan details
        plan_details = _get_plan_details(body.plan, body.billing_cycle)

        if _dev_mode:
            await _update_user_subscription(user_id, {
                "plan": body.plan,
                "billing_cycle": body.billing_cycle,
                "amount": plan_details["amount"],
            })
            # K-344: real-Stripe path grants via invoice.payment_succeeded
            # (below) -- dev mode has no webhook, so grant it here instead.
            await _grant_subscription_credits(
                user_id, _subscription_credits(plan_details["amount"]),
                body.plan, body.billing_cycle,
            )
            logger.info(f"[dev mode] Subscription created: {user_id} -> {body.plan}")
            # success_url is the frontend's own onboarding/confirmation
            # page (medicine-portal/app/(dashboard)/billing/page.tsx
            # already passes one) -- reusing it as checkout_url means the
            # existing `window.location.href = session.checkout_url`
            # redirect just works, unchanged, in dev mode too.
            return CheckoutSession(
                checkout_url=body.success_url,
                session_id=f"dev_{secrets.token_hex(12)}",
                plan=body.plan,
                amount=plan_details["amount"],
            )

        if not plan_details["price_id"]:
            raise HTTPException(
                status_code=500,
                detail=(
                    f"Price ID не налаштовано для "
                    f"{body.plan}/{body.billing_cycle}"
                ),
            )

        # Create or retrieve Stripe customer
        customer_id = existing_sub.get(
            "stripe_customer_id") if existing_sub else None

        if not customer_id:
            customer = stripe.Customer.create(
                email=user_email,
                metadata={"user_id": user_id},
            )
            customer_id = customer.id

        # Create Checkout Session
        session = stripe.checkout.Session.create(
            customer=customer_id,
            payment_method_types=["card"],
            line_items=[
                {
                    "price": plan_details["price_id"],
                    "quantity": 1,
                }
            ],
            mode="subscription",
            success_url=body.success_url,
            cancel_url=body.cancel_url,
            metadata={
                "user_id": user_id,
                "plan": body.plan,
                "billing_cycle": body.billing_cycle,
            },
            subscription_data={
                "metadata": {
                    "user_id": user_id,
                    "plan": body.plan,
                }
            },
        )

        logger.info(
            f"Checkout session created: {session.id} "
            f"for user {user_id}, plan {body.plan}"
        )

        return CheckoutSession(
            checkout_url=session.url,
            session_id=session.id,
            plan=body.plan,
            amount=plan_details["amount"],
        )

    except HTTPException:
        raise
    except stripe.StripeError as e:
        logger.error(f"Stripe error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Помилка обробки платежу",
        )
    except Exception as e:
        logger.error(f"Unexpected error in subscribe: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Внутрішня помилка сервера",
        )


@router.post(
    "/billing/upgrade",
    response_model=CheckoutSession,
    summary="Upgrade or downgrade subscription plan",
)
async def upgrade_subscription(
    body: UpgradeRequest,
    request: Request,
):
    """
    Upgrade or downgrade subscription plan.

    Stripe handles proration automatically. K-327 (19.09.2026,
    audit/findings/K.md K-323): same dev-mode-without-Stripe fallback as
    subscribe() above -- see its docstring for the full root-cause writeup.
    """
    stripe_secret = os.getenv("STRIPE_SECRET_KEY", "")
    _dev_mode = not stripe_secret or stripe_secret.startswith("sk_test_placeholder")

    try:
        # Get current user
        current_user = await get_current_user(request)
        user_id = current_user.get("user_id") or current_user.get("sub")

        # K-327 (19.09.2026, audit/findings/K.md K-323): was missing
        # `await` on this async function -- returned a coroutine object,
        # never the real subscription dict. Masked until now because the
        # Stripe-key check above always 503'd first in every deployment
        # that reached this code without a real key configured; a real
        # deployment WITH a key would have hit `AttributeError:
        # 'coroutine' object has no attribute 'get'` on the very next line.
        current_sub = await _get_user_subscription(user_id)
        if not current_sub or current_sub.get("status") != "active":
            raise HTTPException(
                status_code=400,
                detail="Активної підписки не знайдено. Спочатку скористайтесь /billing/subscribe.",
            )

        current_plan = current_sub.get("plan")
        if body.new_plan == current_plan:
            raise HTTPException(
                status_code=400,
                detail="Новий тариф збігається з поточним.",
            )

        # Get new plan details
        billing_cycle = body.billing_cycle or current_sub.get(
            "billing_cycle", "monthly"
        )
        plan_details = _get_plan_details(body.new_plan, billing_cycle)

        if _dev_mode:
            await _update_user_subscription(user_id, {
                "plan": body.new_plan,
                "billing_cycle": billing_cycle,
                "amount": plan_details["amount"],
            })
            # K-344: grant only the DELTA in credits between old and new
            # plan -- the user already received the old plan's credits at
            # subscribe()/last renewal, so granting the new plan's FULL
            # amount again here would double-count. A downgrade (negative
            # delta) grants nothing -- credits already spent are never
            # clawed back, matching add_credits()'s amount>0 contract.
            old_plan_details = _get_plan_details(current_plan, billing_cycle)
            credits_delta = (
                _subscription_credits(plan_details["amount"])
                - _subscription_credits(old_plan_details["amount"])
            )
            if credits_delta > 0:
                await _grant_subscription_credits(
                    user_id, credits_delta, body.new_plan, billing_cycle,
                )
            logger.info(f"[dev mode] Subscription upgraded: {user_id} {current_plan} -> {body.new_plan}")
            return CheckoutSession(
                checkout_url="",  # No redirect needed -- matches the real-Stripe path below
                session_id="",
                plan=body.new_plan,
                amount=plan_details["amount"],
            )

        # Update subscription in Stripe
        stripe_subscription_id = current_sub.get("stripe_subscription_id")
        if not stripe_subscription_id:
            raise HTTPException(
                status_code=500,
                detail="Stripe subscription ID не знайдено.",
            )

        # Update subscription with new price (Stripe handles proration)
        stripe.Subscription.modify(
            stripe_subscription_id,
            items=[
                {
                    "id": current_sub.get("stripe_item_id"),
                    "price": plan_details["price_id"],
                }
            ],
            proration_behavior="create_prorations",
            metadata={
                "plan": body.new_plan,
                "upgraded_from": current_plan,
            },
        )

        # Update local subscription record (async)
        await _update_user_subscription(
            user_id,
            {
                "plan": body.new_plan,
                "billing_cycle": billing_cycle,
                "qubit_limit": plan_details["qubit_limit"],
                "session_limit": plan_details["session_limit"],
                "amount": plan_details["amount"],
            },
        )

        logger.info(
            f"Subscription upgraded: {user_id} "
            f"{current_plan} -> {body.new_plan}"
        )

        return CheckoutSession(
            checkout_url="",  # No redirect needed for upgrade
            session_id="",
            plan=body.new_plan,
            amount=plan_details["amount"],
        )

    except HTTPException:
        raise
    except stripe.StripeError as e:
        logger.error(f"Stripe error during upgrade: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Не вдалося змінити тариф",
        )
    except Exception as e:
        logger.error(f"Unexpected error in upgrade: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Внутрішня помилка сервера",
        )


@router.post(
    "/billing/cancel",
    response_model=CancelSubscriptionResponse,
    summary="Cancel subscription (end of billing period)",
)
async def cancel_subscription(request: Request):
    """
    Cancel subscription at end of current billing period.

    User retains access until period ends. K-327 (19.09.2026,
    audit/findings/K.md K-323): same dev-mode-without-Stripe fallback as
    subscribe()/upgrade_subscription() above.
    """
    stripe_secret = os.getenv("STRIPE_SECRET_KEY", "")
    _dev_mode = not stripe_secret or stripe_secret.startswith("sk_test_placeholder")

    try:
        # Get current user
        current_user = await get_current_user(request)
        user_id = current_user.get("user_id") or current_user.get("sub")

        # K-327 (19.09.2026, audit/findings/K.md K-323): same missing-
        # `await` bug as upgrade_subscription() above -- see its comment.
        current_sub = await _get_user_subscription(user_id)
        if not current_sub or current_sub.get("status") != "active":
            raise HTTPException(
                status_code=400,
                detail="Активної підписки не знайдено.",
            )

        if _dev_mode:
            # K-327: was {"cancel_at_period_end": True} -- not a field
            # repo.update_subscription() (or _update_user_subscription's
            # explicit mapping) has ever recognized; the real Stripe path
            # below has this exact same bug (cancels fine in Stripe, never
            # actually updates the local record). status="cancelled" is
            # what repo.update_subscription() actually knows how to apply
            # (it sets cancel_at_period_end=True itself when it sees that).
            await _update_user_subscription(user_id, {"status": "cancelled"})
            period_end = current_sub.get("current_period_end", "unknown")
            logger.info(f"[dev mode] Subscription cancelled: {user_id}, access until {period_end}")
            return CancelSubscriptionResponse(
                message="Підписку буде скасовано наприкінці розрахункового періоду",
                subscription_id=current_sub.get("stripe_subscription_id") or "dev_no_stripe_id",
                cancel_at=period_end,
                access_until=period_end,
            )

        stripe_subscription_id = current_sub.get("stripe_subscription_id")
        if not stripe_subscription_id:
            raise HTTPException(
                status_code=500,
                detail="Stripe subscription ID не знайдено.",
            )

        # Cancel at period end
        stripe.Subscription.modify(
            stripe_subscription_id,
            cancel_at_period_end=True,
        )

        # Update local record (async) -- see the K-327 comment in the
        # dev-mode branch above: "status" is the field repo.
        # update_subscription() actually applies (it derives
        # cancel_at_period_end from it), not "cancel_at_period_end" itself.
        await _update_user_subscription(
            user_id,
            {"status": "cancelled"},
        )

        period_end = current_sub.get("current_period_end", "unknown")

        logger.info(
            f"Subscription cancelled: {user_id}, "
            f"access until {period_end}"
        )

        return CancelSubscriptionResponse(
            message="Підписку буде скасовано наприкінці розрахункового періоду",
            subscription_id=stripe_subscription_id,
            cancel_at=period_end,
            access_until=period_end,
        )

    except HTTPException:
        raise
    except stripe.StripeError as e:
        logger.error(f"Stripe error during cancellation: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Не вдалося скасувати підписку",
        )
    except Exception as e:
        logger.error(f"Unexpected error in cancel: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Внутрішня помилка сервера",
        )


@router.get(
    "/billing/subscription",
    response_model=SubscriptionStatus,
    summary="Get current subscription details",
)
async def get_subscription(request: Request):
    """
    Get current user's subscription status and limits.

    Falls back to license-based tier info if no Stripe subscription exists.
    """
    try:
        current_user = await get_current_user(request)
        user_id = current_user.get("user_id", current_user.get("sub", ""))

        subscription = await _get_user_subscription(user_id)
        if subscription:
            plan_info = PLANS.get(subscription.get("plan", "starter"), {})
            return SubscriptionStatus(
                subscription_id=subscription.get(
                    "stripe_subscription_id") or f"db-{subscription.get('id', '')}",
                plan=subscription.get("plan", "starter"),
                status=subscription.get("status", "active"),
                billing_cycle=subscription.get("billing_cycle", "monthly"),
                current_period_start=subscription.get(
                    "current_period_start") or datetime.now(timezone.utc).isoformat(),
                current_period_end=subscription.get(
                    "current_period_end") or "",
                cancel_at_period_end=False,
                qubit_limit=plan_info.get("qubit_limit", 1023),
                session_limit=plan_info.get("session_limit", 1),
                amount=subscription.get("amount_cents", 0),
                currency="usd",
            )

        # No subscription in DB — check X-License-Key for fallback tier info
        license_key = request.headers.get("X-License-Key", "")
        if license_key:
            from api.routes.license import _get_license
            lic = _get_license(license_key)
            if lic:
                tier = dict(lic).get("tier", "starter")
                plan_info = PLANS.get(tier, PLANS["starter"])
                return SubscriptionStatus(
                    subscription_id=f"license-{license_key[:8]}",
                    plan=tier,
                    status="active",
                    billing_cycle="monthly",
                    current_period_start=datetime.now(
                        timezone.utc).isoformat(),
                    current_period_end=dict(lic).get("expires_at", ""),
                    cancel_at_period_end=False,
                    qubit_limit=plan_info.get("qubit_limit", 1023),
                    session_limit=plan_info.get("session_limit", 1),
                    amount=0,
                    currency="usd",
                )

        # No subscription and no license — return default starter plan status
        # This allows the API to work in development without Stripe
        plan_info = PLANS.get("starter", {})
        return SubscriptionStatus(
            subscription_id="none",
            plan="starter",
            status="none",
            billing_cycle="none",
            current_period_start="",
            current_period_end="",
            cancel_at_period_end=False,
            qubit_limit=plan_info.get("qubit_limit", 1023),
            session_limit=plan_info.get("session_limit", 1),
            amount=0,
            currency="usd",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting subscription: {str(e)}")
        raise HTTPException(status_code=500, detail="Внутрішня помилка сервера")


@router.get(
    "/billing/invoices",
    response_model=List[InvoiceItem],
    summary="Get user's invoice history",
)
async def get_invoices(request: Request):
    """Get list of all invoices for current user."""
    if not stripe.api_key:
        raise HTTPException(
            status_code=503,
            detail="Stripe не налаштовано. Зверніться до підтримки.",
        )

    try:
        # Get current user
        current_user = await get_current_user(request)
        user_id = current_user.get("user_id") or current_user.get("sub")

        # Get subscription to find customer ID (async)
        subscription = await repo.get_subscription(user_id)
        if not subscription:
            raise HTTPException(
                status_code=404,
                detail="Підписку не знайдено.",
            )

        customer_id = subscription.get("stripe_customer_id")
        if not customer_id:
            raise HTTPException(
                status_code=404,
                detail="Stripe customer ID не знайдено.",
            )

        # Retrieve invoices from Stripe
        invoices = stripe.Invoice.list(
            customer=customer_id,
            limit=50,
        )

        invoice_list = []
        for inv in invoices.data:
            invoice_list.append(
                InvoiceItem(
                    invoice_id=inv.id,
                    amount=inv.amount_due,
                    currency=inv.currency,
                    status=inv.status,
                    created_at=datetime.fromtimestamp(
                        inv.created, tz=timezone.utc
                    ).isoformat(),
                    pdf_url=inv.invoice_pdf,
                )
            )

        return invoice_list

    except HTTPException:
        raise
    except stripe.StripeError as e:
        logger.error(f"Stripe error getting invoices: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Не вдалося отримати рахунки",
        )
    except Exception as e:
        logger.error(f"Error getting invoices: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Внутрішня помилка сервера",
        )


@router.post(
    "/billing/webhook",
    summary="Handle Stripe webhook events",
)
async def stripe_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    stripe_signature: str = Header(None, alias="stripe-signature"),
):
    """
    Handle Stripe webhook events.

    Updates local subscription database based on Stripe events.
    """
    if not stripe.api_key:
        raise HTTPException(
            status_code=503,
            detail="Stripe не налаштовано.",
        )

    if not STRIPE_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=500,
            detail="Webhook secret не налаштовано.",
        )

    try:
        # Get raw body
        body = await request.body()

        # Verify webhook signature
        try:
            event = stripe.Webhook.construct_event(
                body, stripe_signature, STRIPE_WEBHOOK_SECRET
            )
        except ValueError as e:
            logger.error(f"Invalid webhook payload: {str(e)}")
            raise HTTPException(status_code=400, detail="Некоректний payload")
        except stripe.error.SignatureVerificationError as e:
            logger.error(f"Webhook signature verification failed: {str(e)}")
            raise HTTPException(status_code=401, detail="Некоректний підпис")

        # Handle specific event types
        event_type = event.type

        if event_type == "checkout.session.completed":
            session = event.data.object
            user_id = session.metadata.get("user_id")
            plan = session.metadata.get("plan")
            billing_cycle = session.metadata.get("billing_cycle", "monthly")
            subscription_id = session.get("subscription")

            if user_id:
                await _update_user_subscription(
                    user_id,
                    {
                        "status": "active",
                        "plan": plan,
                        "billing_cycle": billing_cycle,
                        "stripe_subscription_id": subscription_id,
                        "stripe_customer_id": session.customer,
                    },
                )

                # Provision license key for the new subscriber
                try:
                    # Retrieve customer email from Stripe
                    customer_email = ""
                    if session.customer:
                        try:
                            cust = stripe.Customer.retrieve(session.customer)
                            customer_email = cust.get("email", "")
                        except Exception:
                            pass
                    _provision_license(
                        user_id=user_id,
                        user_email=customer_email,
                        plan=plan or "starter",
                        stripe_subscription_id=subscription_id,
                    )
                except Exception as e:
                    logger.error(
                        f"License provisioning failed after checkout "
                        f"for user {user_id}: {e}"
                    )

                logger.info(
                    f"Subscription activated + license provisioned: "
                    f"user={user_id} plan={plan}"
                )

        elif event_type == "invoice.payment_succeeded":
            invoice = event.data.object
            subscription_id = invoice.subscription

            sub = await repo.get_subscription_by_stripe_id(subscription_id)
            if sub:
                await repo.create_invoice(
                    subscription_id=sub["id"],
                    user_id=sub["user_id"],
                    stripe_invoice_id=invoice.id,
                    stripe_payment_intent_id=invoice.get("payment_intent") or "",
                    amount=invoice.get("amount_paid", 0),
                    currency=invoice.get("currency", "usd"),
                    status="paid",
                    paid_at=datetime.now(timezone.utc).isoformat(),
                    invoice_url=invoice.get("hosted_invoice_url") or "",
                )
                # K-344 (21.09.2026): real-Stripe credit grant -- this single
                # webhook covers the FIRST payment (Checkout's initial
                # invoice), every monthly/annual RENEWAL, and a prorated
                # UPGRADE mid-cycle alike, since Stripe always issues a new
                # invoice.payment_succeeded for each. Uses the invoice's own
                # amount_paid (not the plan's list price) so a prorated
                # charge grants a proportionally smaller credit amount --
                # self-consistent with the 5 QC/$1 rate, no separate
                # proration math needed.
                await _grant_subscription_credits(
                    sub["user_id"],
                    _subscription_credits(invoice.get("amount_paid", 0)),
                    sub.get("plan", ""),
                    sub.get("billing_cycle", "monthly"),
                    stripe_payment_id=invoice.get("payment_intent") or invoice.id,
                )
                # 2026-08-09: was asyncio.create_task(...) with no held
                # reference — the event loop only weakly tracks such tasks,
                # and they can be garbage-collected before ever running
                # (confirmed live for the same pattern in api/routes/auth.py).
                # BackgroundTasks holds a real reference and runs after the
                # response is sent.
                from utils.email_service import email_service
                background_tasks.add_task(
                    email_service.send_invoice,
                    to_email=sub["user_id"],
                    invoice_id=invoice.id,
                    amount_cents=invoice.get("amount_paid", 0),
                    pdf_url=invoice.get("invoice_pdf"),
                    currency=invoice.get("currency", "usd"),
                )
            logger.info(f"Payment succeeded for invoice {invoice.id}")

        elif event_type == "invoice.payment_failed":
            invoice = event.data.object
            subscription_id = invoice.subscription

            sub = await repo.get_subscription_by_stripe_id(subscription_id)
            if sub:
                await repo.update_subscription(
                    subscription_id=sub["id"],
                    status="past_due",
                )
                # See send_invoice above — same BackgroundTasks fix.
                from utils.email_service import email_service
                background_tasks.add_task(
                    email_service.send_payment_failed,
                    to_email=sub["user_id"],
                    invoice_id=invoice.id,
                    amount_cents=invoice.get("amount_due", 0),
                    currency=invoice.get("currency", "usd"),
                )
            logger.warning(
                f"Payment failed for invoice {invoice.id}, "
                f"subscription {subscription_id}"
            )

        elif event_type == "customer.subscription.updated":
            subscription = event.data.object
            user_id = subscription.metadata.get("user_id")

            if user_id:
                await _update_user_subscription(
                    user_id,
                    {
                        "plan": subscription.metadata.get("plan"),
                        "status": subscription.status,
                        "current_period_start": datetime.fromtimestamp(
                            subscription.current_period_start,
                            tz=timezone.utc,
                        ).isoformat(),
                        "current_period_end": datetime.fromtimestamp(
                            subscription.current_period_end,
                            tz=timezone.utc,
                        ).isoformat(),
                    },
                )
                logger.info(
                    f"Subscription updated for user {user_id}: "
                    f"{subscription.status}"
                )

        elif event_type == "customer.subscription.deleted":
            subscription = event.data.object
            user_id = subscription.metadata.get("user_id")

            if user_id:
                await _update_user_subscription(
                    user_id,
                    {"status": "cancelled"},
                )
                logger.info(f"Subscription cancelled for user {user_id}")

        else:
            logger.info(f"Unhandled webhook event: {event_type}")

        return {"received": True}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Webhook processing error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Помилка обробки webhook",
        )


@router.get(
    "/billing/my-license",
    summary="Get license key for the authenticated user",
)
async def get_my_license(request: Request):
    """
    Returns the license key associated with the authenticated user's account.
    Called from the onboarding page immediately after Stripe checkout redirect.

    Polls with retry until the webhook has provisioned the license.
    """
    current_user = await get_current_user(request)
    user_id = str(current_user.get("user_id", current_user.get("sub", "")))
    if not user_id:
        raise HTTPException(status_code=401, detail="Потрібна автентифікація")

    db_path = _license_db_path()
    if not Path(db_path).exists():
        return {"license_key": None, "status": "pending"}

    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT license_key, tier, status, expires_at
            FROM licenses
            WHERE user_id = ? AND status = 'active'
            ORDER BY rowid DESC LIMIT 1
            """,
            (user_id,),
        ).fetchone()
        conn.close()
    except Exception as e:
        logger.warning(f"my-license lookup failed: {e}")
        return {"license_key": None, "status": "pending"}

    if not row:
        return {"license_key": None, "status": "pending"}

    return {
        "license_key": row["license_key"],
        "tier": row["tier"],
        "status": row["status"],
        "expires_at": row["expires_at"],
    }


@router.get(
    "/billing/plans",
    summary="Get available subscription plans",
)
async def get_plans():
    """Get publicly available subscription plans with pricing.

    Unlimited tier is a private contract — excluded from this response.
    """
    PUBLIC_PLANS = ("starter", "professional", "enterprise")
    TRIAL_DAYS = 14
    plans_list = []
    for plan_name, plan_data in PLANS.items():
        if plan_name not in PUBLIC_PLANS:
            continue
        plans_list.append(
            {
                "plan": plan_name,
                "price_monthly": plan_data["price_monthly"] / 100,
                "price_annual": plan_data["price_annual"] / 100,
                # Dual-engine limits
                "rust_native_limit": plan_data.get("rust_native_limit", 1_023),
                "wasm_limit": plan_data.get("wasm_limit", plan_data["qubit_limit"]),
                "qubit_limit": plan_data["qubit_limit"],
                "session_limit": plan_data["session_limit"],
                "module_limit": plan_data["module_limit"],
                "billing_cycles": ["monthly", "annual"],
                "trial_days": 14,
            }
        )

    return {"plans": plans_list, "trial_days": 14}


# ============================================================================
# Admin: Manual Subscription Management (no Stripe required)
# ============================================================================

class AdminGrantSubscriptionRequest(BaseModel):
    user_id: str = Field(..., min_length=3, max_length=255)
    plan: str = Field(...,
                      description="starter | professional | enterprise | unlimited")
    billing_cycle: str = Field(default="monthly")
    duration_days: int = Field(default=365, gt=0, le=3650)

    @field_validator("plan")
    @classmethod
    def validate_plan(cls, v: str) -> str:
        if v not in PLANS:
            raise ValueError(
                f"Некоректний тариф. Оберіть з: {list(PLANS.keys())}")
        return v


@router.post(
    "/billing/admin/grant",
    summary="Admin: manually grant a subscription (no Stripe required)",
)
async def admin_grant_subscription(
    body: AdminGrantSubscriptionRequest,
    request: Request,
    background_tasks: BackgroundTasks,
):
    """
    Grant a subscription directly from the admin panel without Stripe.
    Useful for enterprise clients who pay via invoice/wire transfer,
    government contracts, and pilot programs.

    Requires: JWT with role=admin.
    """
    from api.middleware.jwt_auth import get_current_user_from_request
    from datetime import timedelta

    try:
        admin_user = await get_current_user_from_request(request)
    except Exception:
        raise HTTPException(status_code=401, detail="Потрібна автентифікація")

    if admin_user.get("role") != "admin":
        raise HTTPException(
            status_code=403, detail="Потрібні права адміністратора")

    plan_info = PLANS[body.plan]
    now = datetime.now(timezone.utc)
    period_end = now + timedelta(days=body.duration_days)

    existing = await repo.get_subscription(body.user_id)
    if existing:
        await repo.update_subscription(
            subscription_id=existing["id"],
            status="active",
            current_period_start=now.isoformat(),
            current_period_end=period_end.isoformat(),
        )
        sub_id = existing["id"]
    else:
        amount_key = "price_monthly" if body.billing_cycle == "monthly" else "price_annual"
        sub_id = await repo.create_subscription(
            user_id=body.user_id,
            plan=body.plan,
            billing_cycle=body.billing_cycle,
            amount_cents=plan_info.get(amount_key, 0),
            current_period_start=now.isoformat(),
            current_period_end=period_end.isoformat(),
        )

    logger.info(
        f"Admin {admin_user.get('user_id')} granted {body.plan} subscription "
        f"to {body.user_id} for {body.duration_days} days"
    )

    # Send confirmation email (non-blocking). See send_invoice above — same
    # BackgroundTasks fix (bare asyncio.create_task's task was silently
    # garbage-collected before running; confirmed live).
    from utils.email_service import email_service
    background_tasks.add_task(
        email_service.send_subscription_confirmed,
        to_email=body.user_id,
        plan=body.plan,
        amount_cents=0,
        valid_until=period_end.strftime("%Y-%m-%d"),
    )

    return {
        "message": "Підписку успішно надано",
        "user_id": body.user_id,
        "plan": body.plan,
        "billing_cycle": body.billing_cycle,
        "valid_until": period_end.isoformat(),
        "subscription_id": sub_id,
        "qubit_limit": plan_info.get("qubit_limit"),
    }


@router.get(
    "/billing/admin/subscriptions",
    summary="Admin: list all subscriptions",
)
async def admin_list_all_subscriptions(
    request: Request,
    limit: int = 100,
    offset: int = 0,
    status_filter: Optional[str] = None,
):
    """List all subscriptions (admin only)."""
    from api.middleware.jwt_auth import get_current_user_from_request

    try:
        admin_user = await get_current_user_from_request(request)
    except Exception:
        raise HTTPException(status_code=401, detail="Потрібна автентифікація")

    if admin_user.get("role") != "admin":
        raise HTTPException(
            status_code=403, detail="Потрібні права адміністратора")

    try:
        from api.db.database import get_db_context
        from sqlalchemy import text
        async with get_db_context() as session:
            if status_filter:
                query = text(
                    "SELECT * FROM subscriptions "
                    "WHERE status = :status "
                    "ORDER BY created_at DESC "
                    "LIMIT :limit OFFSET :offset"
                )
                result = await session.execute(
                    query,
                    {"status": status_filter,
                     "limit": limit, "offset": offset}
                )
            else:
                query = text(
                    "SELECT * FROM subscriptions "
                    "ORDER BY created_at DESC "
                    "LIMIT :limit OFFSET :offset"
                )
                result = await session.execute(
                    query,
                    {"limit": limit, "offset": offset}
                )
            rows = result.mappings().all()
        return [dict(r) for r in rows]
    except Exception as e:
        logger.error(f"Failed to list subscriptions: {e}")
        raise HTTPException(
            status_code=500, detail="Не вдалося отримати список підписок")
