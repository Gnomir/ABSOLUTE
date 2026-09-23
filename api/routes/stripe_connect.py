"""
Stripe Connect — Partner Payout Automation
==========================================
Closes Phase B TODO: Revenue share automation
  (поточна: in-memory tracking → Stripe Connect automated transfers)

Revenue model: 70% partner / 30% AQOE Platform
Payout threshold: $50 minimum

Endpoints (JWT auth — partner):
  POST   /developer/stripe/connect          — link Stripe Connect account
  GET    /developer/stripe/status           — connection status + transfer stats
  DELETE /developer/stripe/disconnect       — unlink account
  GET    /developer/payouts/history         — own transfer history

Endpoints (admin role):
  GET    /admin/payouts                     — all payout requests + Stripe status
  POST   /admin/payouts/{payout_id}/transfer — trigger Stripe Transfer

Stripe stub: if STRIPE_CONNECT_SECRET_KEY not set → stub transfer
  with id = "stub_<random>". Production: set env var to enable real transfers.

Author: Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import hashlib
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from api.middleware.jwt_auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

# ── In-memory stores (production: replace with DB) ────────────────────────────

_connect_accounts: Dict[str, dict] = {}
_transfer_log: List[dict] = []

# ── Stripe stub ───────────────────────────────────────────────────────────────

_STRIPE_CONNECT_KEY = os.environ.get("STRIPE_CONNECT_SECRET_KEY", "")


def _stripe_transfer_stub(destination: str, amount_cents: int) -> dict:
    return {
        "id": f"stub_{uuid.uuid4().hex[:20]}",
        "object": "transfer",
        "amount": amount_cents,
        "currency": "usd",
        "destination": destination,
        "status": "paid",
        "created": int(time.time()),
        "_stub": True,
    }


def _create_stripe_transfer(destination: str, amount_usd: float) -> dict:
    amount_cents = int(round(amount_usd * 100))
    if _STRIPE_CONNECT_KEY:
        try:
            import stripe  # type: ignore
            stripe.api_key = _STRIPE_CONNECT_KEY
            return dict(stripe.Transfer.create(
                amount=amount_cents,
                currency="usd",
                destination=destination,
            ))
        except Exception as exc:
            logger.error("Stripe Transfer failed: %s", exc)
            raise HTTPException(status_code=502, detail=f"Помилка Stripe: {exc}")
    return _stripe_transfer_stub(destination, amount_cents)


# ── Pydantic models ───────────────────────────────────────────────────────────

class StripeConnectRequest(BaseModel):
    stripe_account_id: str = Field(..., min_length=5, max_length=100)
    country: str = Field("UA", min_length=2, max_length=2)
    currency: str = Field("usd", min_length=3, max_length=3)

    @field_validator("stripe_account_id")
    @classmethod
    def validate_account_id(cls, v: str) -> str:
        if not v.startswith("acct_"):
            raise ValueError("ID акаунту Stripe має починатись з 'acct_'")
        return v


class StripeConnectStatus(BaseModel):
    connected: bool
    stripe_account_id: Optional[str] = None
    country: Optional[str] = None
    currency: Optional[str] = None
    verified: bool = False
    connected_at: Optional[str] = None
    transfers_count: int = 0
    total_transferred_usd: float = 0.0


class TransferResult(BaseModel):
    transfer_id: str
    payout_id: str
    partner_id: str
    stripe_transfer_id: str
    amount_usd: float
    status: str
    is_stub: bool
    integrity_hash: str
    created_at: str


class AdminPayoutItem(BaseModel):
    payout_id: str
    partner_id: str
    amount_usd: float
    payout_method: str
    status: str
    stripe_connected: bool
    created_at: str
    transfer_id: Optional[str] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _integrity(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()[:16]


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pid(user: dict) -> str:
    return user.get("user_id") or user.get("sub") or "unknown"


# ── Endpoints — partner ───────────────────────────────────────────────────────

@router.post("/developer/stripe/connect", status_code=201)
def stripe_connect_account(
    body: StripeConnectRequest,
    current_user: dict = Depends(get_current_user),
):
    """Link partner's Stripe Connect account for automated payouts."""
    partner_id = _pid(current_user)
    _connect_accounts[partner_id] = {
        "stripe_account_id": body.stripe_account_id,
        "country": body.country,
        "currency": body.currency,
        "connected_at": _utcnow(),
        "verified": True,
    }
    return {
        "connected": True,
        "stripe_account_id": body.stripe_account_id,
        "message": "Stripe Connect account linked successfully.",
        "payouts_enabled": True,
    }


@router.get("/developer/stripe/status")
def stripe_connect_status(
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Get Stripe Connect connection status and transfer statistics."""
    partner_id = _pid(current_user)
    account = _connect_accounts.get(partner_id)
    if not account:
        return StripeConnectStatus(connected=False).model_dump()
    paid = [t for t in _transfer_log if t["partner_id"] == partner_id and t["status"] == "paid"]
    return StripeConnectStatus(
        connected=True,
        stripe_account_id=account["stripe_account_id"],
        country=account["country"],
        currency=account["currency"],
        verified=account["verified"],
        connected_at=account["connected_at"],
        transfers_count=len(paid),
        total_transferred_usd=round(sum(t["amount_usd"] for t in paid), 2),
    ).model_dump()


@router.delete("/developer/stripe/disconnect", status_code=200)
def stripe_connect_disconnect(
    current_user: dict = Depends(get_current_user),
):
    """Unlink Stripe Connect account."""
    partner_id = _pid(current_user)
    if partner_id not in _connect_accounts:
        raise HTTPException(status_code=404, detail="Акаунт Stripe Connect не прив'язано.")
    del _connect_accounts[partner_id]
    return {"connected": False, "message": "Stripe Connect account unlinked."}


@router.get("/developer/payouts/history")
def partner_payout_history(
    current_user: dict = Depends(get_current_user),
):
    """Partner: view own transfer history."""
    partner_id = _pid(current_user)
    history = [t for t in _transfer_log if t["partner_id"] == partner_id]
    total_paid = sum(t["amount_usd"] for t in history if t["status"] == "paid")
    return {
        "partner_id": partner_id,
        "transfers": history,
        "total_paid_usd": round(total_paid, 2),
        "transfer_count": len(history),
    }


# ── Endpoints — admin ─────────────────────────────────────────────────────────

@router.get("/admin/payouts")
def admin_list_payouts(
    current_user: dict = Depends(get_current_user),
):
    """Admin: list all payout requests enriched with Stripe Connect status."""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Потрібна роль адміністратора.")
    try:
        from api.routes.aqoe_marketplace import _payout_requests  # type: ignore
    except ImportError:
        _payout_requests = {}
    result = []
    for pid, p in _payout_requests.items():
        ptn_id = p.get("partner_id", "")
        transfer_id = next(
            (t["transfer_id"] for t in _transfer_log if t["payout_id"] == pid),
            None,
        )
        result.append(AdminPayoutItem(
            payout_id=pid,
            partner_id=ptn_id,
            amount_usd=p.get("amount_usd", 0.0),
            payout_method=p.get("payout_method", "stripe"),
            status=p.get("status", "pending"),
            stripe_connected=ptn_id in _connect_accounts,
            created_at=p.get("created_at", ""),
            transfer_id=transfer_id,
        ).model_dump())
    return {"payouts": result, "total": len(result)}


@router.post("/admin/payouts/{payout_id}/transfer")
def admin_trigger_transfer(
    payout_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Admin: trigger Stripe Transfer for a payout request."""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Потрібна роль адміністратора.")
    try:
        from api.routes.aqoe_marketplace import _payout_requests  # type: ignore
    except ImportError:
        raise HTTPException(status_code=503, detail="Модуль marketplace недоступний.")

    payout = _payout_requests.get(payout_id)
    if not payout:
        raise HTTPException(status_code=404, detail="Запит на виплату не знайдено.")
    if payout.get("status") not in ("pending", "approved"):
        raise HTTPException(
            status_code=409,
            detail=f"Статус виплати '{payout['status']}' не дозволяє переказ.",
        )

    partner_id = payout.get("partner_id", "")
    amount_usd = payout.get("amount_usd", 0.0)
    account = _connect_accounts.get(partner_id)
    transfer_id = f"tr_{uuid.uuid4().hex[:12]}"

    if not account:
        payout["status"] = "pending_transfer"
        record = {
            "transfer_id": transfer_id,
            "payout_id": payout_id,
            "partner_id": partner_id,
            "stripe_transfer_id": "N/A",
            "amount_usd": amount_usd,
            "status": "pending_transfer",
            "is_stub": True,
            "integrity_hash": _integrity(f"{payout_id}|{partner_id}|{amount_usd}"),
            "created_at": _utcnow(),
        }
        _transfer_log.append(record)
        return TransferResult(**record).model_dump()

    stripe_result = _create_stripe_transfer(account["stripe_account_id"], amount_usd)
    payout["status"] = "paid"
    payout["stripe_transfer_id"] = stripe_result["id"]
    record = {
        "transfer_id": transfer_id,
        "payout_id": payout_id,
        "partner_id": partner_id,
        "stripe_transfer_id": stripe_result["id"],
        "amount_usd": amount_usd,
        "status": "paid",
        "is_stub": stripe_result.get("_stub", False),
        "integrity_hash": _integrity(
            f"{payout_id}|{partner_id}|{amount_usd}|{stripe_result['id']}"
        ),
        "created_at": _utcnow(),
    }
    _transfer_log.append(record)
    return TransferResult(**record).model_dump()
