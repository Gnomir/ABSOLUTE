"""
Quantum Credits Manager — atomic deduction, balance, history.
1 QC = 1 API call. Uses PostgreSQL SELECT FOR UPDATE for atomicity.
Redis caches balance with TTL=30s; cache is invalidated on deduction.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.db.database import AsyncSessionLocal
from core.redis_cache import get_cache

logger = logging.getLogger(__name__)

_REDIS_TTL = 30          # seconds
_LOW_BALANCE_PCT = 0.10  # warn when < 10% of last purchase


# ─── Balance ─────────────────────────────────────────────────────────────────

async def get_balance(user_id: str) -> int:
    """Return current credit balance. Redis-cached, falls back to DB."""
    cache = get_cache()
    key = f"qc:balance:{user_id}"

    cached = cache.get(key)
    if cached is not None:
        try:
            return int(cached)
        except (ValueError, TypeError):
            pass

    async with AsyncSessionLocal() as session:
        row = await session.execute(
            text("SELECT balance FROM credit_accounts WHERE user_id = :uid"),
            {"uid": user_id},
        )
        result = row.fetchone()
        balance = result[0] if result else 0

    cache.set(key, str(balance), ttl=_REDIS_TTL)
    return balance


async def _invalidate_cache(user_id: str) -> None:
    cache = get_cache()
    cache.delete(f"qc:balance:{user_id}")


# ─── Deduction ───────────────────────────────────────────────────────────────

async def deduct_credit(
    user_id: str,
    endpoint: str = "",
    job_id: Optional[str] = None,
) -> tuple[bool, int]:
    """
    Atomically deduct 1 QC from user_id.
    Returns (success, balance_after).
    success=False means balance was 0 (insufficient).
    """
    async with AsyncSessionLocal() as session:
        async with session.begin():
            # ensure account exists
            await session.execute(text("""
                INSERT INTO credit_accounts (user_id, balance, lifetime_earned, lifetime_spent)
                VALUES (:uid, 0, 0, 0)
                ON CONFLICT (user_id) DO NOTHING
            """), {"uid": user_id})

            # Lock row and check balance. Plain FOR UPDATE (not NOWAIT) --
            # this critical section is 3 fast statements, so a genuinely
            # concurrent caller should just wait the few ms for the lock,
            # not blow up. NOWAIT here (2026-08-15 audit) meant any two
            # truly-simultaneous /ask calls for the same free-tier user_id
            # (e.g. a double-click, or a client retry) would have the
            # second one raise an unhandled lock-not-available error --
            # propagating past this function's total lack of a try/except,
            # past the route handler's, straight into FastAPI's global
            # exception handler as a raw 500. Serializing is the correct
            # behavior for a balance deduction regardless.
            row = await session.execute(text("""
                SELECT balance FROM credit_accounts
                WHERE user_id = :uid
                FOR UPDATE
            """), {"uid": user_id})
            rec = row.fetchone()
            balance = rec[0] if rec else 0

            if balance <= 0:
                return False, 0

            # atomic deduction
            new_balance = balance - 1
            await session.execute(text("""
                UPDATE credit_accounts
                SET balance = :bal,
                    lifetime_spent = lifetime_spent + 1,
                    updated_at = NOW()
                WHERE user_id = :uid
            """), {"bal": new_balance, "uid": user_id})

            # ledger entry
            await session.execute(text("""
                INSERT INTO credit_ledger
                    (id, user_id, amount, balance_after, operation_type, job_id, endpoint)
                VALUES
                    (:id, :uid, -1, :bal_after, 'api_call', :job_id, :endpoint)
            """), {
                "id": str(uuid.uuid4()),
                "uid": user_id,
                "bal_after": new_balance,
                "job_id": job_id,
                "endpoint": endpoint[:255] if endpoint else None,
            })

    await _invalidate_cache(user_id)
    return True, new_balance


# ─── Add credits ─────────────────────────────────────────────────────────────

async def add_credits(
    user_id: str,
    amount: int,
    operation_type: str = "admin_grant",
    package_id: Optional[str] = None,
    stripe_payment_id: Optional[str] = None,
    expires_at: Optional[datetime] = None,
    metadata: Optional[dict] = None,
) -> int:
    """Add `amount` credits to user_id. Returns new balance."""
    if amount <= 0:
        raise ValueError("amount must be positive")

    async with AsyncSessionLocal() as session:
        async with session.begin():
            await session.execute(text("""
                INSERT INTO credit_accounts (user_id, balance, lifetime_earned, lifetime_spent)
                VALUES (:uid, 0, 0, 0)
                ON CONFLICT (user_id) DO NOTHING
            """), {"uid": user_id})

            row = await session.execute(text("""
                UPDATE credit_accounts
                SET balance = balance + :amount,
                    lifetime_earned = lifetime_earned + :amount,
                    updated_at = NOW()
                WHERE user_id = :uid
                RETURNING balance
            """), {"uid": user_id, "amount": amount})
            new_balance = row.fetchone()[0]

            await session.execute(text("""
                INSERT INTO credit_ledger
                    (id, user_id, amount, balance_after, operation_type,
                     package_id, stripe_payment_id, expires_at, metadata_json)
                VALUES
                    (:id, :uid, :amount, :bal, :op_type,
                     :pkg_id, :stripe_id, :expires_at, :meta)
            """), {
                "id": str(uuid.uuid4()),
                "uid": user_id,
                "amount": amount,
                "bal": new_balance,
                "op_type": operation_type,
                "pkg_id": package_id,
                "stripe_id": stripe_payment_id,
                "expires_at": expires_at,
                "meta": json.dumps(metadata or {}),
            })

    await _invalidate_cache(user_id)
    return new_balance


# ─── History ─────────────────────────────────────────────────────────────────

async def get_history(user_id: str, page: int = 0, page_size: int = 20) -> dict:
    """Return paginated credit ledger for user_id."""
    offset = page * page_size
    async with AsyncSessionLocal() as session:
        count_row = await session.execute(
            text("SELECT COUNT(*) FROM credit_ledger WHERE user_id = :uid"),
            {"uid": user_id},
        )
        total = count_row.scalar() or 0

        rows = await session.execute(text("""
            SELECT id, amount, balance_after, operation_type,
                   job_id, package_id, endpoint, created_at
            FROM credit_ledger
            WHERE user_id = :uid
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """), {"uid": user_id, "limit": page_size, "offset": offset})

        transactions = []
        for row in rows:
            transactions.append({
                "id": str(row[0]),
                "amount": row[1],
                "balance_after": row[2],
                "type": row[3],
                "job_id": row[4],
                "package": row[5],
                "endpoint": row[6],
                "timestamp": row[7].isoformat() if row[7] else None,
            })

    return {"transactions": transactions, "total": total, "page": page, "page_size": page_size}


# ─── Packages ────────────────────────────────────────────────────────────────

async def get_packages() -> list[dict]:
    """Return all active credit packages."""
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT id, name, credits_amount, price_cents, validity_days, best_for, stripe_price_id
            FROM credit_packages
            WHERE is_active = TRUE
            ORDER BY credits_amount
        """))
        return [
            {
                "id": r[0],
                "name": r[1],
                "credits": r[2],
                "price_usd": round(r[3] / 100, 2),
                "price_per_call_usd": round(r[3] / 100 / r[2], 4),
                "validity_days": r[4],
                "best_for": r[5],
                "stripe_price_id": r[6],
            }
            for r in rows
        ]


# ─── Promo codes ─────────────────────────────────────────────────────────────

async def redeem_promo(user_id: str, code: str) -> dict:
    """Redeem a promo code. Returns credits added or raises ValueError."""
    async with AsyncSessionLocal() as session:
        async with session.begin():
            # Same NOWAIT-vs-plain-FOR-UPDATE issue as deduct_credit() above,
            # found in the same 2026-08-15 audit -- and this one's caller
            # (api/routes/credits.py::redeem_promo_code) only catches
            # ValueError, so a lock-contention error here reached the
            # global exception handler as a raw 500 too. A popular promo
            # code redeemed by many users concurrently is exactly the
            # realistic trigger case.
            row = await session.execute(text("""
                SELECT credits_amount, max_uses, used_count, valid_until
                FROM promo_codes
                WHERE code = :code
                FOR UPDATE
            """), {"code": code})
            rec = row.fetchone()
            if not rec:
                raise ValueError("Invalid promo code")

            credits_amount, max_uses, used_count, valid_until = rec
            if used_count >= max_uses:
                raise ValueError("Promo code already used")
            if valid_until and valid_until < datetime.now(timezone.utc):
                raise ValueError("Promo code expired")

            # consume one use
            await session.execute(text("""
                UPDATE promo_codes SET used_count = used_count + 1 WHERE code = :code
            """), {"code": code})

    new_balance = await add_credits(
        user_id, credits_amount, operation_type="promo",
        metadata={"promo_code": code},
    )
    return {"credits_added": credits_amount, "new_balance": new_balance}


# ─── Helpers for middleware ───────────────────────────────────────────────────

def build_low_balance_warning(balance: int, last_package_credits: int = 10_000) -> bool:
    """Return True if balance is below LOW_BALANCE_PCT of last package size."""
    threshold = max(100, int(last_package_credits * _LOW_BALANCE_PCT))
    return balance < threshold
