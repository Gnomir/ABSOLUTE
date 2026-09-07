"""A.B.S.O.L.U.T.E. — Admin: Contract-Tier License Management (K-245)

Партнер, 06.09.2026 (audit/findings/K.md K-245): "Контрактні пакети не
відображаються на сайті та не доступні для самостійного оформлення
користувачами. Вони створюються і налаштовуються виключно
адміністратором через адмінпанель на підставі офіційного договору."

A "contract" is a fourth license group — beyond Гість (unauthenticated),
Клієнт (self-service starter/professional/enterprise via Stripe,
api/routes/subscriptions.py) — for organizations with a signed custom
agreement (pharma companies, clinics, universities, government bodies,
etc.) whose limits an admin sets by hand. The parameter structure
mirrors the standard tiers exactly (api.utils.license_v2._TIER_DEFAULTS_V2)
but every field starts unset (None) on a fresh contract row -- the same
structure, deliberately empty until an admin fills it in from the real
agreement. A license with any required field still None is fully
blocked (see LicenseV2.is_configured, enforced in
api/routes/_engine_shared.py::_check_domain_license_or_credit) --
nothing falls back to a default tier.

Never reachable through Stripe/self-service: "contract" is absent from
PLANS in api/routes/subscriptions.py and from SubscribeRequest/
AdminGrantSubscriptionRequest's valid-plan lists. This router is the
only place a "contract" License row can be created.

Author: Claude Sonnet 5 (for Inventor Mironov Mykhailo Viktorovych)
"""

import logging
import secrets
import uuid as _uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, update

from api.db.database import AsyncSessionLocal
from api.db.models import License, PlanType
from api.routes.admin import verify_admin
from api.utils.license_v2 import ALL_TOOLS, _REQUIRED_CONFIGURED_FIELDS

logger = logging.getLogger(__name__)
router = APIRouter()

# Same 4 fields LicenseV2.is_configured checks -- kept here too so
# GET /admin/contracts/{user_id} can report which are still missing
# without importing a private LicenseV2 instance just to ask it.
_REQUIRED_FIELDS: tuple = _REQUIRED_CONFIGURED_FIELDS


def _generate_contract_license_key() -> str:
    token = secrets.token_hex(8).upper()
    parts = [token[i:i + 4] for i in range(0, 16, 4)]
    return f"CTR-{'-'.join(parts)}"


class AdminContractCreate(BaseModel):
    user_id: str = Field(..., min_length=3, max_length=255,
                          description="Email/account identifier of the "
                                      "organization's admin contact")
    notes: Optional[str] = Field(default=None, max_length=2000,
                                  description="Free-text reference to the "
                                              "signed agreement (contract "
                                              "number, dates, scope)")
    expires_in_days: int = Field(default=365, gt=0, le=3650)


class AdminContractUpdate(BaseModel):
    """All fields optional and independently settable -- an admin fills
    a contract in over one or more calls as the agreement's terms are
    finalized. Only fields explicitly present in the request body are
    written (exclude_unset), so omitting a field never resets it."""
    max_qubits: Optional[int] = Field(default=None, ge=1, le=5_000_000_000)
    calls_per_day: Optional[int] = Field(default=None, ge=-1)
    requests_per_minute: Optional[int] = Field(default=None, ge=1, le=100_000)
    search_credits: Optional[int] = Field(default=None, ge=-1)
    verify_credits: Optional[int] = Field(default=None, ge=-1)
    cert_credits: Optional[int] = Field(default=None, ge=-1)
    chip_slots: Optional[int] = Field(default=None, ge=-1)
    allowed_tools: Optional[List[str]] = Field(default=None)
    coalition_tier: Optional[str] = Field(default=None, max_length=50)
    sovereign_mode: Optional[bool] = Field(default=None)

    @field_validator("allowed_tools")
    @classmethod
    def validate_tools(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return v
        unknown = set(v) - set(ALL_TOOLS)
        if unknown:
            raise ValueError(
                f"Unknown tool(s) {sorted(unknown)}. Valid: {ALL_TOOLS}"
            )
        return v


async def _get_contract_license(user_id: str) -> License:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(License).where(
                License.user_id == user_id,
                License.plan_type == PlanType.CONTRACT,
            )
        )
        lic = result.scalar_one_or_none()
        if lic is None:
            raise HTTPException(
                status_code=404,
                detail=f"No contract license found for user_id={user_id!r}. "
                       "Create one first via POST /admin/contracts.",
            )
        return lic


def _serialize(lic: License) -> Dict[str, Any]:
    values = {f: getattr(lic, f) for f in _REQUIRED_FIELDS}
    missing = [f for f, v in values.items() if v is None]
    return {
        "license_key": lic.license_key,
        "user_id": lic.user_id,
        "tier": "contract",
        "status": lic.status,
        "expires_at": lic.expires_at.isoformat() if lic.expires_at else None,
        "max_qubits": lic.max_qubits,
        "calls_per_day": lic.calls_per_day,
        "requests_per_minute": lic.requests_per_minute,
        "search_credits": lic.search_credits,
        "verify_credits": lic.verify_credits,
        "cert_credits": lic.cert_credits,
        "chip_slots": lic.chip_slots,
        "allowed_tools": lic.allowed_tools,
        "coalition_tier": lic.coalition_tier,
        "sovereign_mode": lic.sovereign_mode,
        "is_configured": len(missing) == 0,
        "missing_fields": missing,
    }


@router.post("/admin/contracts", summary="Create a new contract-tier license (admin only)")
async def create_contract(
    body: AdminContractCreate,
    admin: dict = Depends(verify_admin),
):
    """Create a fresh, fully-unconfigured contract license for user_id.

    Every limit field starts NULL -- the account is fully blocked from
    every pharma tool (LicenseV2.is_configured is False) until an admin
    fills it in via PATCH /admin/contracts/{user_id}, based on the
    signed agreement's actual terms."""
    async with AsyncSessionLocal() as session:
        existing = await session.execute(
            select(License).where(
                License.user_id == body.user_id,
                License.plan_type == PlanType.CONTRACT,
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=409,
                detail=f"user_id={body.user_id!r} already has a contract "
                       "license. Use PATCH /admin/contracts/{user_id} to "
                       "update it.",
            )

        license_key = _generate_contract_license_key()
        expires_at = datetime.now(timezone.utc) + timedelta(days=body.expires_in_days)
        new_license = License(
            id=_uuid.uuid4(),
            license_key=license_key,
            user_id=body.user_id,
            plan_type=PlanType.CONTRACT,
            status="active",
            max_qubits=None,
            max_jobs_per_day=0,
            expires_at=expires_at,
            verify_credits=None,
            max_n_elements=None,
            coalition_tier=None,
            chip_slots=None,
            tier_allowed=[],
            sovereign_mode=False,
            calls_per_day=None,
            requests_per_minute=None,
            search_credits=None,
            cert_credits=None,
            allowed_tools=None,
        )
        session.add(new_license)
        await session.commit()

    logger.info(
        "Contract license created: key=%s… user=%s by admin=%s (notes=%r)",
        license_key[:8], body.user_id, admin.get("user_id"), body.notes,
    )
    return {
        "message": "Contract license created — not yet configured. "
                   "Fill in limits via PATCH /admin/contracts/{user_id}.",
        "license_key": license_key,
        "user_id": body.user_id,
        "tier": "contract",
        "is_configured": False,
        "expires_at": expires_at.isoformat(),
    }


@router.get("/admin/contracts/{user_id}", summary="View a contract license's configuration state (admin only)")
async def get_contract(user_id: str, admin: dict = Depends(verify_admin)):
    lic = await _get_contract_license(user_id)
    return _serialize(lic)


@router.patch("/admin/contracts/{user_id}", summary="Fill in / update a contract license's limits (admin only)")
async def update_contract(
    user_id: str,
    body: AdminContractUpdate,
    admin: dict = Depends(verify_admin),
):
    """Partial update -- only fields explicitly present in the request
    body are written. Call GET /admin/contracts/{user_id} afterward (or
    read this response's is_configured) to see whether all required
    fields are now filled in."""
    lic = await _get_contract_license(user_id)  # 404s if missing

    updates = body.model_dump(exclude_unset=True)
    if not updates:
        return _serialize(lic)

    async with AsyncSessionLocal() as session:
        await session.execute(
            update(License)
            .where(License.license_key == lic.license_key)
            .values(**updates)
        )
        await session.commit()

    # A previously-denied (unconfigured) contract must start working on its
    # very next request, not up to 1h later -- license_checker.py caches
    # validated licenses in-process (BoundedDict, 1h TTL) and the kernel
    # orchestrator caches separately (24h). Found live (K-245 verification):
    # a PATCH that fully configured a contract still 403'd on the immediate
    # follow-up call because neither cache was told the row changed. Same
    # two-layer invalidation api/routes/admin.py's suspend endpoint uses.
    from api.middleware.license_checker import license_validator
    license_validator.invalidate_license(lic.license_key)
    try:
        from kernel.license_orchestrator import LicenseOrchestrator
        LicenseOrchestrator().invalidate(lic.license_key)
    except Exception:
        pass  # Kernel orchestrator may not be initialized in all deploys

    logger.info(
        "Contract license updated: key=%s… user=%s fields=%s by admin=%s",
        lic.license_key[:8], user_id, sorted(updates.keys()), admin.get("user_id"),
    )
    refreshed = await _get_contract_license(user_id)
    return _serialize(refreshed)


@router.post("/admin/users/{user_id}/move-to-contract",
             summary="Manually move an existing user to the Контракт group (admin only)")
async def move_to_contract(
    user_id: str,
    body: AdminContractCreate,
    admin: dict = Depends(verify_admin),
):
    """Thin, explicitly-named wrapper over POST /admin/contracts for the
    "переведення користувача до групи «Контракт»" action from the admin
    UI's user list -- same effect, clearer intent when the caller
    already has an existing (Гість/Клієнт) account in view."""
    body.user_id = user_id
    return await create_contract(body, admin)
