"""A.B.S.O.L.U.T.E. - Admin Panel API Routes

Comprehensive admin endpoints for system management:
- User management (list, view, suspend)
- License management (create, suspend, delete)
- Compute jobs monitoring (view all, statistics)
- Subscription & billing oversight
- System analytics & health
- Security audit logs

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: 18 квітня 2026
Classification: ULTRA-SECRET
"""

import os
from business.async_db_handler import (
    AsyncDatabaseHandler as BusinessDB
)
from api.db.async_repo import AsyncComputeRepository
from api.db.models import (
    User, License, ComputeJob, Subscription, CharityAllocation, Customer
)
from api.db.database import AsyncSessionLocal
from sqlalchemy import select, func
import logging
import time as _time
from typing import Optional, List
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, Depends, Query
from pydantic import BaseModel, Field, field_validator

# SEC-HIGH-008: module-level start time — never stored on dict arg
_START_TIME = _time.time()

# SEC-HIGH-002: allowed enum values for filter params
_VALID_LICENSE_STATUSES = frozenset(
    {"active", "suspended", "expired", "cancelled"})
_VALID_TIERS = frozenset(
    {"starter", "professional", "enterprise", "unlimited"})
_VALID_USER_STATUSES = frozenset({"active", "suspended"})
_VALID_JOB_STATUSES = frozenset(
    {"pending", "running", "completed", "failed", "cancelled"})
_VALID_SUB_STATUSES = frozenset(
    {"active", "cancelled", "past_due", "trialing"})


logger = logging.getLogger(__name__)

router = APIRouter()

# Module-level state for maintenance mode
# In production, use Redis or database for distributed systems
_maintenance_mode_enabled = False

# Initialize database handlers
# Initialize database handlers lazily to avoid import-time failures
_compute_repo = None
_business_db = None


def _get_compute_repo():
    global _compute_repo
    if _compute_repo is None:
        _compute_repo = AsyncComputeRepository()
    return _compute_repo


def _get_business_db():
    global _business_db
    if _business_db is None:
        _business_db = BusinessDB()
    return _business_db


# ============================================================================
# Admin Authentication
# ============================================================================

async def verify_admin(request: Request) -> dict:
    """
    Verify user has admin privileges via JWT token.

    Checks:
    1. User is authenticated (valid JWT token)
    2. User has admin role (from JWT claims)

    Args:
        request: FastAPI request object

    Returns:
        dict: User information {user_id, role}

    Raises:
        HTTPException: If not authenticated or not admin
    """
    from api.middleware.jwt_auth import get_current_user_from_request

    # Parse JWT token from Authorization header
    try:
        user = await get_current_user_from_request(request)
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Потрібна автентифікація"
        )

    # SEC: handle both JWT claim formats (user_id and sub)
    user_id = user.get("user_id", user.get("sub", ""))
    role = user.get("role", "user")

    if role != 'admin':
        raise HTTPException(
            status_code=403,
            detail="Потрібні права адміністратора"
        )

    return {
        "user_id": user_id,
        "role": role
    }


# ============================================================================
# Pydantic Models
# ============================================================================

class AdminLicenseCreate(BaseModel):
    """Create new license request"""
    user_id: str = Field(..., min_length=3, max_length=255)
    tier: str = Field(...,
                      description="starter|professional|enterprise|unlimited")
    max_qubits: int = Field(..., gt=0, le=5_000_000_000)
    expires_in_days: int = Field(default=365, gt=0, le=3650)
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("tier")
    @classmethod
    def validate_tier(cls, v: str) -> str:
        if v not in _VALID_TIERS:
            raise ValueError(
                f"Недійсний tier. Має бути одним з: {sorted(_VALID_TIERS)}")
        return v


class AdminLicenseResponse(BaseModel):
    """License information"""
    license_key: str
    user_id: str
    tier: str
    status: str
    max_qubits: int
    created_at: str
    expires_at: Optional[str] = None


class AdminUserResponse(BaseModel):
    """User information for admin view"""
    user_id: str
    email: str
    role: str
    status: str
    created_at: str
    last_login: Optional[str] = None


class AdminJobStats(BaseModel):
    """Compute job statistics"""
    total_jobs: int
    completed_jobs: int
    failed_jobs: int
    avg_execution_time_ms: Optional[float]
    avg_ops_per_sec: Optional[float]
    total_execution_time_ms: Optional[float]


class AdminRevenueStats(BaseModel):
    """Revenue statistics"""
    total_invoices: int
    paid_invoices: int
    total_revenue_cents: Optional[int]
    avg_invoice_cents: Optional[float]


class AdminSystemHealth(BaseModel):
    """System health information"""
    status: str
    database: str
    total_users: int
    active_licenses: int
    total_jobs: int
    total_revenue_cents: Optional[int]
    uptime_hours: float
    timestamp: str


# ============================================================================
# License Management Endpoints
# ============================================================================

@router.get(
    "/admin/licenses",
    response_model=dict,
    summary="List all licenses (admin only)",
)
async def admin_list_licenses(
    request: Request,
    admin: dict = Depends(verify_admin),
    status_filter: Optional[str] = Query(None, max_length=20),
    tier_filter: Optional[str] = Query(None, max_length=20),
    search: Optional[str] = Query(None, max_length=255),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """
    List all licenses with optional filters, search, and pagination.

    **Filters:**
    - status: active, suspended, expired
    - tier: starter, professional, enterprise, unlimited
    - search: partial match on license_key or user_id (email)

    **Pagination:** limit (default 50), offset (default 0)
    """
    # SEC-HIGH-002: validate enum filters before hitting DB
    if status_filter and status_filter not in _VALID_LICENSE_STATUSES:
        raise HTTPException(
            status_code=400, detail="Недійсне значення status_filter")
    if tier_filter and tier_filter not in _VALID_TIERS:
        raise HTTPException(
            status_code=400, detail="Недійсне значення tier_filter")

    try:
        async with AsyncSessionLocal() as session:
            stmt = select(License).order_by(License.created_at.desc())

            if status_filter:
                stmt = stmt.where(License.status == status_filter)
            if tier_filter:
                stmt = stmt.where(License.plan_type == tier_filter)
            if search:
                pattern = f"%{search}%"
                from sqlalchemy import or_
                stmt = stmt.where(
                    or_(
                        License.license_key.ilike(pattern),
                        License.user_id.ilike(pattern),
                    )
                )

            count_stmt = select(func.count()).select_from(stmt.subquery())
            total = (await session.execute(count_stmt)).scalar() or 0

            stmt = stmt.offset(offset).limit(limit)
            result = await session.execute(stmt)
            licenses = result.scalars().all()

            return {
                "items": [
                    {
                        "id": str(lic.id),
                        "license_key": lic.license_key,
                        "user_id": lic.user_id,
                        "customer_email": lic.user_id,
                        "tier": lic.plan_type.value,
                        "status": lic.status,
                        "max_qubits": lic.max_qubits,
                        "created_at": (
                            lic.created_at.isoformat()
                            if lic.created_at else None
                        ),
                        "expires_at": (
                            lic.expires_at.isoformat()
                            if lic.expires_at else None
                        ),
                    }
                    for lic in licenses
                ],
                "total": total,
                "limit": limit,
                "offset": offset,
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to list licenses: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail="Не вдалося отримати ліцензії")


@router.post(
    "/admin/licenses/create",
    summary="Create new license (admin only)",
)
async def admin_create_license(
    body: AdminLicenseCreate,
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """
    Create a new license key for a user.

    **Parameters:**
    - user_id: Target user
    - tier: License tier (starter/professional/enterprise/unlimited)
    - max_qubits: Maximum qubit count
    - expires_in_days: Validity period (default 365 days)
    """
    import secrets

    try:
        # Calculate expiration
        expires_at = (
            datetime.now(timezone.utc) + timedelta(days=body.expires_in_days)
        )

        async with AsyncSessionLocal() as session:
            try:
                # Generate unique license key with collision check
                import secrets
                max_attempts = 5
                for attempt in range(max_attempts):
                    key_hex = secrets.token_hex(16).upper()
                    license_key = f"ABS-{key_hex}"
                    # Check for uniqueness
                    stmt = select(License).where(
                        License.license_key == license_key
                    )
                    result = await session.execute(stmt)
                    if not result.scalar_one_or_none():
                        break  # Unique key found
                else:
                    msg = "Failed to generate unique license key"
                    raise HTTPException(status_code=500, detail=msg)

                # Create license in PostgreSQL
                from api.db.models import PlanType
                new_license = License(
                    license_key=license_key,
                    user_id=body.user_id or None,
                    plan_type=PlanType(body.tier),
                    status="active",
                    max_qubits=body.max_qubits,
                    max_jobs_per_day=10,
                    expires_at=expires_at
                )
                session.add(new_license)
                await session.commit()

                logger.info(
                    f"License created: {license_key} for user {body.user_id}")

                return {
                    "message": "Ліцензію успішно створено",
                    "license_key": license_key,
                    "user_id": body.user_id,
                    "tier": body.tier,
                    "expires_at": expires_at.isoformat()
                }
            except Exception:
                await session.rollback()
                raise

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create license: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося створити ліцензію")


@router.post(
    "/admin/licenses/{license_key}/suspend",
    summary="Suspend license (admin only)",
)
async def admin_suspend_license(
    license_key: str,
    reason: Optional[str] = None,
    request: Request = None,
    admin: dict = Depends(verify_admin),
):
    """
    Suspend an active license.

    **Parameters:**
    - license_key: License to suspend
    - reason: Optional reason for suspension
    """
    try:
        async with AsyncSessionLocal() as session:
            # Check if license exists
            result = await session.execute(
                select(License).where(License.license_key == license_key)
            )
            license_data = result.scalar_one_or_none()

            if not license_data:
                raise HTTPException(
                    status_code=404,
                    detail="Ліцензію не знайдено"
                )

            if license_data.status == 'suspended':
                raise HTTPException(
                    status_code=400,
                    detail="Ліцензію вже призупинено"
                )

            # Update status
            license_data.status = 'suspended'
            await session.commit()

        # Invalidate both cache layers immediately so the suspension takes
        # effect on the next request — not after 1h (middleware) or 24h (kernel).
        from api.middleware.license_checker import license_validator
        license_validator.invalidate_license(license_key)

        try:
            from kernel.license_orchestrator import LicenseOrchestrator
            _kernel_orch = LicenseOrchestrator()
            _kernel_orch.invalidate(license_key)
        except Exception:
            pass  # Kernel orchestrator may not be initialized in all deploys

        logger.info(
            f"License {license_key} suspended + cache invalidated "
            f"by admin {admin['user_id']}")

        return {
            "message": f"License {license_key} suspended",
            "reason": reason
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to suspend license: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail="Не вдалося призупинити ліцензію")


@router.post(
    "/admin/licenses/{license_key}/reactivate",
    summary="Reactivate suspended license (admin only)",
)
async def admin_reactivate_license(
    license_key: str,
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Reactivate a suspended license."""
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(License).where(License.license_key == license_key)
            )
            license_data = result.scalar_one_or_none()

            if not license_data:
                raise HTTPException(
                    status_code=404,
                    detail="Ліцензію не знайдено"
                )

            if license_data.status != 'suspended':
                raise HTTPException(
                    status_code=400,
                    detail="Ліцензія не призупинена"
                )

            license_data.status = 'active'
            license_data.suspended_at = None
            license_data.suspension_reason = None
            await session.commit()

        logger.info(
            f"License {license_key} reactivated by admin {admin['user_id']}")

        return {
            "message": f"License {license_key} reactivated"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to reactivate license: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail="Не вдалося поновити ліцензію")


@router.delete(
    "/admin/licenses/{license_key}",
    summary="Delete license (admin only)",
)
async def admin_delete_license(
    license_key: str,
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Permanently delete a license."""
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(License).where(License.license_key == license_key)
            )
            license_data = result.scalar_one_or_none()

            if not license_data:
                raise HTTPException(
                    status_code=404,
                    detail="Ліцензію не знайдено"
                )

            await session.delete(license_data)
            await session.commit()

        # Invalidate both cache layers immediately
        from api.middleware.license_checker import license_validator
        license_validator.invalidate_license(license_key)
        try:
            from kernel.license_orchestrator import LicenseOrchestrator
            LicenseOrchestrator().invalidate(license_key)
        except Exception:
            pass

        logger.info(
            f"License {license_key} deleted by admin {admin['user_id']}")

        return {
            "message": f"License {license_key} deleted"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete license: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося видалити ліцензію")


# ============================================================================
# User Management Endpoints
# ============================================================================

@router.get(
    "/admin/users",
    response_model=dict,
    summary="List all users (admin only)",
)
async def admin_list_users(
    request: Request,
    admin: dict = Depends(verify_admin),
    status_filter: Optional[str] = Query(None, max_length=20),
    search: Optional[str] = Query(None, max_length=255),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """List all users with optional status filter, search, and pagination."""
    if status_filter and status_filter not in _VALID_USER_STATUSES:
        raise HTTPException(
            status_code=400, detail="Недійсне значення status_filter")
    try:
        async with AsyncSessionLocal() as session:
            stmt = select(User).order_by(User.created_at.desc())

            if status_filter:
                is_active = status_filter == 'active'
                stmt = stmt.where(User.is_active == is_active)

            if search:
                pattern = f"%{search}%"
                stmt = stmt.where(User.email.ilike(pattern))

            # Total count for pagination - use direct count to avoid column issues
            count_stmt = select(func.count(User.id))
            total = (await session.execute(count_stmt)).scalar() or 0

            stmt = stmt.offset(offset).limit(limit)
            result = await session.execute(stmt)
            users = result.scalars().all()

            return {
                "items": [
                    {
                        "user_id": str(user.id),
                        "email": user.email,
                        "role": user.role,
                        "is_active": user.is_active,
                        "created_at": (
                            user.created_at.isoformat()
                            if user.created_at else None
                        ),
                    }
                    for user in users
                ],
                "total": total,
                "limit": limit,
                "offset": offset,
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to list users: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося отримати користувачів")


@router.get(
    "/admin/users/{user_id}",
    summary="Get user details (admin only)",
)
async def admin_get_user(
    user_id: int,
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Get detailed information about a specific user."""
    try:
        async with AsyncSessionLocal() as session:
            # Get user from PostgreSQL
            result = await session.execute(
                select(User).where(User.id == user_id)
            )
            user = result.scalar_one_or_none()

            if not user:
                raise HTTPException(
                    status_code=404,
                    detail=f"Користувача {user_id} не знайдено"
                )

            # Get user's licenses from PostgreSQL
            licenses_result = await session.execute(
                select(License).where(License.user_id == user_id)
            )
            licenses = licenses_result.scalars().all()

            # Get user's job count (async)
            job_count = await _get_compute_repo().get_job_count(str(user_id))

            # Get user's subscription (async)
            subscription = await _get_compute_repo().get_subscription(str(user_id))

            return {
                "user_id": user.id,
                "email": user.email,
                "role": user.role,
                "is_active": user.is_active,
                "created_at": (
                    user.created_at.isoformat()
                    if user.created_at else None
                ),
                "last_login": (
                    user.last_login_at.isoformat()
                    if user.last_login_at else None
                ),
                "licenses": [
                    {
                        "id": str(lic.id),
                        "license_key": lic.license_key,
                        "tier": lic.plan_type.value,
                        "status": lic.status,
                        "max_qubits": lic.max_qubits,
                        "created_at": (
                            lic.created_at.isoformat()
                            if lic.created_at else None
                        )
                    }
                    for lic in licenses
                ],
                "job_count": job_count,
                "subscription": subscription
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get user details: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося отримати користувача")


@router.post(
    "/admin/users/{user_id}/suspend",
    summary="Suspend user account (admin only)",
)
async def admin_suspend_user(
    user_id: int,
    reason: Optional[str] = None,
    request: Request = None,
    admin: dict = Depends(verify_admin),
):
    """Suspend a user account."""
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(User).where(User.id == user_id)
            )
            user = result.scalar_one_or_none()

            if not user:
                raise HTTPException(
                    status_code=404,
                    detail=f"Користувача {user_id} не знайдено"
                )

            user.is_active = False
            await session.commit()

        logger.info(f"User {user_id} suspended by admin {admin['user_id']}")

        return {
            "message": f"User {user_id} suspended",
            "reason": reason
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to suspend user: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося призупинити користувача")


@router.post(
    "/admin/users/{user_id}/activate",
    summary="Activate suspended user account (admin only)",
)
async def admin_activate_user(
    user_id: int,
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """
    Activate a suspended user account.

    Restores user access by setting is_active = True.
    """
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(User).where(User.id == user_id)
            )
            user = result.scalar_one_or_none()

            if not user:
                raise HTTPException(
                    status_code=404,
                    detail=f"Користувача {user_id} не знайдено"
                )

            if user.is_active:
                raise HTTPException(
                    status_code=400,
                    detail="Користувач вже активний"
                )

            user.is_active = True
            await session.commit()

        logger.info(f"User {user_id} activated by admin {admin['user_id']}")

        return {
            "message": f"Користувача {user_id} успішно активовано",
            "user_id": user_id,
            "status": "active"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to activate user: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося активувати користувача")


# ============================================================================
# Compute Jobs Monitoring
# ============================================================================

@router.get(
    "/admin/jobs",
    summary="List all compute jobs (admin only)",
)
async def admin_list_jobs(
    request: Request,
    admin: dict = Depends(verify_admin),
    status_filter: Optional[str] = Query(None, max_length=20),
    user_id: Optional[str] = Query(None, max_length=255),
    search: Optional[str] = Query(None, max_length=255),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """List all compute jobs with server-side filters, search, and pagination."""
    if status_filter and status_filter not in _VALID_JOB_STATUSES:
        raise HTTPException(
            status_code=400, detail="Недійсне значення status_filter")
    try:
        from api.db.database import get_db_context
        from api.db.models import ComputeJob
        from sqlalchemy import or_, cast, String

        async with get_db_context() as session:
            stmt = select(ComputeJob).order_by(ComputeJob.created_at.desc())

            if status_filter:
                stmt = stmt.where(ComputeJob.status == status_filter)
            if user_id:
                stmt = stmt.where(ComputeJob.user_id == user_id)
            if search:
                pattern = f"%{search}%"
                stmt = stmt.where(
                    or_(
                        cast(ComputeJob.id, String).ilike(pattern),
                        ComputeJob.user_id.ilike(pattern),
                        ComputeJob.problem_type.ilike(pattern),
                    )
                )

            count_stmt = select(func.count()).select_from(stmt.subquery())
            total = (await session.execute(count_stmt)).scalar() or 0

            stmt = stmt.offset(offset).limit(limit)
            result = await session.execute(stmt)
            jobs = result.scalars().all()

        return {
            "items": [
                {
                    "job_id": str(j.id),
                    "user_id": j.user_id,
                    "problem_type": j.problem_type,
                    "status": j.status.value if hasattr(j.status, "value") else j.status,
                    "qubit_count": j.qubit_count,
                    "engine_used": j.engine_used,
                    "execution_time_ms": j.execution_time_ms,
                    "ops_per_sec": j.ops_per_sec,
                    "created_at": j.created_at.isoformat() if j.created_at else None,
                    "completed_at": j.completed_at.isoformat() if j.completed_at else None,
                }
                for j in jobs
            ],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to list jobs: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося отримати завдання")


@router.get(
    "/admin/jobs/stats",
    response_model=AdminJobStats,
    summary="Get compute job statistics (admin only)",
)
async def admin_get_job_stats(
    request: Request,
    admin: dict = Depends(verify_admin),
    days: int = 30
):
    """Get compute job statistics for specified period."""
    try:
        stats = await _get_compute_repo().get_compute_analytics(days=days)

        return AdminJobStats(
            total_jobs=stats.get('total_jobs', 0),
            completed_jobs=stats.get('completed_jobs', 0),
            failed_jobs=stats.get('failed_jobs', 0),
            avg_execution_time_ms=stats.get('avg_execution_time'),
            avg_ops_per_sec=stats.get('avg_ops_per_sec'),
            total_execution_time_ms=stats.get('total_execution_time')
        )

    except Exception as e:
        logger.error(f"Failed to get job stats: {e}")
        raise HTTPException(
            status_code=500,
            detail="Не вдалося отримати статистику"
        )


# ============================================================================
# Subscription & Billing Oversight
# ============================================================================

@router.get(
    "/admin/subscriptions",
    summary="List all subscriptions (admin only)",
)
async def admin_list_subscriptions(
    request: Request,
    admin: dict = Depends(verify_admin),
    status_filter: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
):
    """List all subscriptions with filters."""
    try:
        if status_filter:
            from api.db.database import get_db_context
            from sqlalchemy import text
            async with get_db_context() as session:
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
                subscriptions = result.mappings().all()
        else:
            from api.db.database import get_db_context
            from sqlalchemy import text
            async with get_db_context() as session:
                query = text(
                    "SELECT * FROM subscriptions "
                    "ORDER BY created_at DESC "
                    "LIMIT :limit OFFSET :offset"
                )
                result = await session.execute(
                    query,
                    {"limit": limit, "offset": offset}
                )
                subscriptions = result.mappings().all()

        return [dict(sub) for sub in subscriptions]

    except Exception as e:
        logger.error(f"Failed to list subscriptions: {e}")
        raise HTTPException(
            status_code=500,
            detail="Не вдалося отримати підписки"
        )


@router.get(
    "/admin/billing/revenue",
    response_model=AdminRevenueStats,
    summary="Get revenue statistics (admin only)",
)
async def admin_get_revenue_stats(
    request: Request,
    admin: dict = Depends(verify_admin),
    days: int = 30
):
    """Get revenue statistics for specified period."""
    try:
        stats = await _get_compute_repo().get_revenue_analytics(days=days)

        return AdminRevenueStats(
            total_invoices=stats.get('total_invoices', 0),
            paid_invoices=stats.get('paid_invoices', 0),
            total_revenue_cents=stats.get('total_revenue_cents'),
            avg_invoice_cents=stats.get('avg_invoice_cents')
        )

    except Exception as e:
        logger.error(f"Failed to get revenue stats: {e}")
        raise HTTPException(
            status_code=500,
            detail="Не вдалося отримати статистику доходів"
        )


# ============================================================================
# System Health & Analytics
# ============================================================================

@router.get(
    "/admin/system/health",
    response_model=AdminSystemHealth,
    summary="Get system health overview (admin only)",
)
async def admin_system_health(
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Get comprehensive system health information."""
    try:
        # Database status - async PostgreSQL
        db_status = "connected"
        try:
            async with AsyncSessionLocal() as session:
                from sqlalchemy import text
                await session.execute(text("SELECT 1"))
        except Exception:
            db_status = "error"

        # Total users - async PostgreSQL
        total_users = 0
        try:
            async with AsyncSessionLocal() as session:
                from sqlalchemy import func
                result = await session.execute(
                    select(func.count(User.id))
                )
                total_users = result.scalar() or 0
        except Exception as e:
            logger.warning(f"Could not count users: {e}")

        # Active licenses - async PostgreSQL
        active_licenses = 0
        try:
            async with AsyncSessionLocal() as session:
                from sqlalchemy import func
                result = await session.execute(
                    select(func.count(License.id)).where(
                        License.status == 'active'
                    )
                )
                active_licenses = result.scalar() or 0
        except Exception as e:
            logger.warning(f"Could not count active licenses: {e}")

        # Total jobs and revenue (async - may fail if tables missing)
        total_jobs = 0
        total_revenue = 0
        try:
            from api.db.database import get_db_context
            from sqlalchemy import text
            async with get_db_context() as session:
                try:
                    result = await session.execute(
                        text("SELECT COUNT(*) as count FROM compute_jobs")
                    )
                    total_jobs = result.scalar() or 0
                except Exception as e:
                    logger.warning(f"Could not count compute_jobs: {e}")

                try:
                    rev_result = await session.execute(
                        text(
                            "SELECT SUM(amount) as total FROM invoices "
                            "WHERE status = 'paid'"
                        )
                    )
                    total_revenue = rev_result.scalar() or 0
                except Exception as e:
                    logger.warning(f"Could not compute revenue: {e}")
        except Exception as e:
            logger.warning(f"Could not connect to async database: {e}")

        # HIGH-008 FIX: Calculate uptime from module-level _START_TIME
        # Previously used admin._process_start_time which could be uninitialized
        # Now uses module-level constant set at import time (line 25)
        uptime_seconds = _time.time() - _START_TIME
        uptime_hours = uptime_seconds / 3600

        return AdminSystemHealth(
            status="healthy" if db_status == "connected" else "degraded",
            database=db_status,
            total_users=total_users,
            active_licenses=active_licenses,
            total_jobs=total_jobs,
            total_revenue_cents=total_revenue,
            uptime_hours=uptime_hours,
            timestamp=(
                datetime.now(timezone.utc).isoformat()
            )
        )

    except Exception as e:
        logger.error(f"Failed to get system health: {e}")
        raise HTTPException(
            status_code=500,
            detail="Не вдалося отримати стан системи"
        )


@router.get(
    "/admin/analytics/overview",
    summary="Get comprehensive analytics (admin only)",
)
async def admin_analytics_overview(
    request: Request,
    admin: dict = Depends(verify_admin),
    days: int = 30
):
    """Get comprehensive analytics dashboard data."""
    try:
        # Job analytics (async)
        job_stats = await _get_compute_repo().get_compute_analytics(days=days)

        # Revenue analytics (async)
        revenue_stats = await _get_compute_repo().get_revenue_analytics(days=days)

        # Customer analytics (async PostgreSQL)
        from sqlalchemy import func as sa_func
        async with AsyncSessionLocal() as session:
            # Get customer revenue statistics
            customer_result = await session.execute(
                select(
                    sa_func.sum(Customer.monthly_revenue)
                    .label('total_monthly_revenue'),
                    sa_func.count(Customer.id)
                    .label('active_customers'),
                    sa_func.avg(Customer.monthly_revenue)
                    .label('avg_revenue_per_customer')
                ).where(Customer.status == 'active')
            )
            customer_row = customer_result.fetchone()
            customer_stats = {
                'total_monthly_revenue': (
                    customer_row.total_monthly_revenue or 0
                ),
                'active_customers': customer_row.active_customers or 0,
                'avg_revenue_per_customer': (
                    customer_row.avg_revenue_per_customer or 0
                )
            } if customer_row else {}

            # Charity allocation (async PostgreSQL)
            charity_result = await session.execute(
                select(
                    sa_func.sum(CharityAllocation.total_revenue)
                    .label('total_revenue'),
                    sa_func.sum(CharityAllocation.charity_amount)
                    .label('total_donated'),
                    sa_func.count(CharityAllocation.id)
                    .label('allocation_count')
                )
            )
            charity_row = charity_result.fetchone()
            charity_stats = {
                'total_revenue': charity_row.total_revenue or 0,
                'total_donated': charity_row.total_donated or 0,
                'allocation_count': charity_row.allocation_count or 0
            } if charity_row else {}

        return {
            "period_days": days,
            "compute": job_stats,
            "revenue": revenue_stats,
            "customers": customer_stats,
            "charity": charity_stats,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get analytics: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося отримати аналітику"
        )


# ============================================================================
# Charity Report Endpoints
# ============================================================================

@router.get(
    "/admin/charity/stats",
    summary="Get charity allocation statistics (admin only)",
)
async def admin_charity_stats(
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Get comprehensive charity allocation statistics."""
    try:
        async with AsyncSessionLocal() as session:
            from sqlalchemy import func as sa_func

            # Get charity summary (aggregation from PostgreSQL)
            summary_result = await session.execute(
                select(
                    sa_func.sum(CharityAllocation.total_revenue)
                    .label('total_revenue'),
                    sa_func.sum(CharityAllocation.charity_amount)
                    .label('total_donated'),
                    sa_func.count(CharityAllocation.id)
                    .label('allocation_count')
                )
            )
            summary_row = summary_result.fetchone()

            charity_stats = {
                'total_revenue': summary_row.total_revenue or 0,
                'total_donated': summary_row.total_donated or 0,
                'allocation_count': summary_row.allocation_count or 0
            } if summary_row else {}

            # Get recent allocations (last 10, ordered by date DESC)
            stmt = (
                select(CharityAllocation)
                .order_by(CharityAllocation.allocation_date.desc())
                .limit(10)
            )
            result = await session.execute(stmt)
            allocations = result.scalars().all()

            # Convert to dict list for API response
            recent_allocations = [
                {
                    'id': alloc.id,
                    'total_revenue': alloc.total_revenue,
                    'charity_amount': alloc.charity_amount,
                    'charity_percent': alloc.charity_percent,
                    'charity_fund': alloc.charity_fund,
                    'allocation_date': (
                        alloc.allocation_date.isoformat()
                        if alloc.allocation_date else None
                    )
                }
                for alloc in allocations
            ]

        # Get total revenue from invoices (PostgreSQL)
        total_revenue_cents = 0
        try:
            from api.db.database import get_db_context
            from sqlalchemy import text
            async with get_db_context() as session:
                rev_result = await session.execute(
                    text(
                        "SELECT SUM(amount) as total "
                        "FROM invoices WHERE status = 'paid'"
                    )
                )
                total_revenue_cents = rev_result.scalar() or 0
        except Exception as e:
            logger.warning(f"Could not compute charity revenue: {e}")

        # Calculate 60% allocation
        charity_allocated_cents = int(total_revenue_cents * 0.6)

        return {
            "total_revenue_cents": total_revenue_cents,
            "charity_allocated_cents": charity_allocated_cents,
            "charity_percentage": 60.0,
            "charity_fund": "Come Back Alive Foundation (ZSU)",
            "summary": charity_stats,
            "recent_allocations": recent_allocations,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get charity stats: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося отримати статистику благодійності"
        )


# ============================================================================
# System Settings Endpoints
# ============================================================================

@router.get(
    "/admin/settings",
    summary="Get system settings (admin only)",
)
async def admin_get_settings(
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Get current system configuration settings."""
    try:

        # Get system configuration
        settings = {
            "environment": os.getenv("ABSOLUTE_ENV", "development"),
            "api_rate_limit": os.getenv("API_RATE_LIMIT", "100/minute"),
            "max_batch_size": int(os.getenv("API_MAX_BATCH", "1000000")),
            "default_qubits": int(os.getenv("API_DEFAULT_QUBITS", "1000")),
            "license_validation_enabled": os.getenv(
                "ENABLE_LICENSE_VALIDATION", "true"
            ).lower() == "true",
            "redis_enabled": bool(os.getenv("REDIS_HOST")),
            "maintenance_mode": _maintenance_mode_enabled,
            "debug_mode": os.getenv("DEBUG", "false").lower() == "true",
            "allowed_origins": os.getenv("ALLOWED_ORIGINS", ""),
        }

        # Get database stats - all async PostgreSQL
        from sqlalchemy import func
        async with AsyncSessionLocal() as session:
            users_result = await session.execute(
                select(func.count(User.id))
            )
            licenses_result = await session.execute(
                select(func.count(License.id))
            )
            jobs_result = await session.execute(
                select(func.count(ComputeJob.id))
            )
            subs_result = await session.execute(
                select(func.count(Subscription.id))
            )

        db_stats = {
            "total_users": users_result.scalar() or 0,
            "total_licenses": licenses_result.scalar() or 0,
            "total_jobs": jobs_result.scalar() or 0,
            "total_subscriptions": subs_result.scalar() or 0,
        }

        return {
            "settings": settings,
            "database_stats": db_stats,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get settings: {e}")
        raise HTTPException(
            status_code=500,
            detail="Не вдалося отримати налаштування"
        )


@router.post(
    "/admin/settings/maintenance-mode",
    summary="Toggle maintenance mode (admin only)",
)
async def admin_toggle_maintenance_mode(
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Enable or disable maintenance mode."""
    try:
        # Toggle maintenance mode state
        global _maintenance_mode_enabled
        _maintenance_mode_enabled = not _maintenance_mode_enabled

        status_msg = "enabled" if _maintenance_mode_enabled else "disabled"
        logger.info(
            f"Maintenance mode {status_msg} "
            f"by admin {admin['user_id']}"
        )

        return {
            "message": f"Maintenance mode {status_msg}",
            "maintenance_mode": _maintenance_mode_enabled
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Failed to toggle maintenance mode: {e}",
            exc_info=True
        )
        raise HTTPException(
            status_code=500,
            detail="Не вдалося перемкнути режим обслуговування"
        )


# ============================================================================
# System Config Management (ConfigManager + system_config table)
# ============================================================================

class ConfigUpdateRequest(BaseModel):
    value: float | int | str | bool = Field(..., description="New value for the config key")


@router.get(
    "/admin/config",
    summary="List all system config entries (admin only)",
)
async def admin_list_config(
    request: Request,
    category: Optional[str] = Query(default=None, description="Filter by category"),
    admin: dict = Depends(verify_admin),
):
    """Return all entries from system_config table, optionally filtered by category."""
    try:
        from api.db.config_manager import config_manager
        await config_manager.refresh()
        cache = config_manager._cache

        # Build response from in-memory cache (always fresh after refresh)
        rows = []
        for key, value in sorted(cache.items()):
            # Derive category from key prefix
            cat = key.split(".")[0] if "." in key else "general"
            if category and cat != category:
                continue
            rows.append({
                "key": key,
                "value": value,
                "category": cat,
            })

        # Try to enrich with description from PG
        try:
            async with AsyncSessionLocal() as session:
                from sqlalchemy import text
                result = await session.execute(
                    text("SELECT key, category, description, is_editable, updated_at FROM system_config ORDER BY category, key")
                )
                pg_rows = {r.key: r for r in result.fetchall()}
            for row in rows:
                pg = pg_rows.get(row["key"])
                if pg:
                    row["description"] = pg.description or ""
                    row["is_editable"] = pg.is_editable
                    row["updated_at"] = pg.updated_at.isoformat() if pg.updated_at else None
                else:
                    row["description"] = ""
                    row["is_editable"] = True
                    row["updated_at"] = None
        except Exception:
            for row in rows:
                row.setdefault("description", "")
                row.setdefault("is_editable", True)
                row.setdefault("updated_at", None)

        categories_found = sorted({r["category"] for r in rows})
        return {
            "total": len(rows),
            "categories": categories_found,
            "entries": rows,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to list config: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося отримати список конфігурації")


@router.get(
    "/admin/config/{key:path}",
    summary="Get a single config entry (admin only)",
)
async def admin_get_config(
    key: str,
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Return a single config entry by key."""
    try:
        from api.db.config_manager import config_manager
        value = config_manager.get(key)
        if value is None:
            raise HTTPException(status_code=404, detail=f"Ключ конфігурації '{key}' не знайдено")
        return {"key": key, "value": value, "category": key.split(".")[0] if "." in key else "general"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get config key {key}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося отримати запис конфігурації")


@router.put(
    "/admin/config/{key:path}",
    summary="Update a config entry at runtime (admin only)",
)
async def admin_update_config(
    key: str,
    body: ConfigUpdateRequest,
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Update a system_config value and hot-reload into ConfigManager cache."""
    try:
        from api.db.config_manager import config_manager
        # Validate key exists in defaults or PG
        current = config_manager.get(key)
        if current is None:
            raise HTTPException(status_code=404, detail=f"Ключ конфігурації '{key}' не знайдено")

        await config_manager.set(key, body.value)

        # Hot-reload rate_limiter limits if rate_limits changed
        if key.startswith("rate_limits."):
            try:
                from api.middleware.rate_limiter import rate_limiter
                rate_limiter.reload_limits()
            except Exception:
                pass

        logger.info(f"Config '{key}' updated to {body.value!r} by admin {admin['user_id']}")
        return {
            "key": key,
            "value": body.value,
            "previous": current,
            "updated_by": admin["user_id"],
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update config key {key}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося оновити запис конфігурації")


@router.post(
    "/admin/config/reload",
    summary="Force-reload ConfigManager from PostgreSQL (admin only)",
)
async def admin_reload_config(
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Invalidate in-memory ConfigManager cache and reload all values from PostgreSQL."""
    try:
        from api.db.config_manager import config_manager
        config_manager.invalidate()
        await config_manager.refresh()

        try:
            from api.middleware.rate_limiter import rate_limiter
            rate_limiter.reload_limits()
        except Exception:
            pass

        logger.info(f"ConfigManager reloaded by admin {admin['user_id']}")
        return {"message": "Configuration reloaded", "entries": len(config_manager._cache)}
    except Exception as e:
        logger.error(f"Failed to reload config: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося перезавантажити конфігурацію")


# ============================================================================
# SpecnazGuard Agentic Defense — auto-applied patch audit trail
# ============================================================================

@router.get(
    "/admin/security/auto-patches",
    summary="List patches the Digital Specnaz agents auto-applied live (admin only)",
)
async def admin_list_auto_patches(
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
    admin: dict = Depends(verify_admin),
):
    """
    Real audit trail of every threshold_tuning patch SmithAdapter generated,
    ExorcistAdapter approved, and specnaz_patch_applicator actually applied
    to a live ConfigManager coefficient — the only patch type the Digital
    Specnaz self-healing pipeline is allowed to auto-apply without a human
    in the loop (api/utils/specnaz_patch_applicator.py).

    Each entry's config_key is independently visible/revertible any time
    via GET/PUT /admin/config/{key} — this endpoint answers "what did the
    agent actually change and why", the config endpoints answer
    "what is it right now".
    """
    import json as _json
    from pathlib import Path as _Path

    log_path = _Path("data/specnaz_autopatches_log.json")
    if not log_path.exists():
        return {"total": 0, "entries": []}

    try:
        entries = _json.loads(log_path.read_text(encoding="utf-8"))
        if not isinstance(entries, list):
            entries = []
    except (_json.JSONDecodeError, OSError) as e:
        logger.warning(f"Failed to read auto-patches log: {e}")
        return {"total": 0, "entries": [], "_error": "log file unreadable"}

    recent = list(reversed(entries))[:limit]
    return {"total": len(entries), "entries": recent}


@router.post(
    "/admin/cache/clear",
    summary="Clear application cache (admin only)",
)
async def admin_clear_cache(
    request: Request,
    admin: dict = Depends(verify_admin),
):
    """Clear application cache."""
    try:
        # Clear engine caches
        cleared_caches = []

        # Clear compute engine cache if exists
        try:
            from core import omega_core
            if hasattr(omega_core, 'clear_cache'):
                omega_core.clear_cache()
                cleared_caches.append("omega_core")
        except ImportError:
            pass

        # Clear Redis cache if available
        try:
            from core.redis_cache import get_redis_client
            redis_client = get_redis_client()
            if redis_client:
                await redis_client.flushdb()
                cleared_caches.append("redis")
        except Exception:
            pass

        # Clear in-memory caches
        import gc
        gc.collect()
        cleared_caches.append("gc")

        logger.info(
            f"Cache cleared by admin {admin['user_id']}: "
            f"{', '.join(cleared_caches)}"
        )

        return {
            "message": "Cache cleared successfully",
            "caches_cleared": cleared_caches
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to clear cache: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося очистити кеш"
        )


# ─── Quantum Credits Admin ────────────────────────────────────────────────────

@router.get(
    "/admin/credits/overview",
    summary="Credits system overview",
    tags=["admin"],
)
async def admin_credits_overview(
    current_user: dict = Depends(verify_admin),
):
    """Return aggregate stats: total accounts, total credits sold, top users."""
    from sqlalchemy import text as sa_text
    from api.db.database import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        totals = await session.execute(sa_text("""
            SELECT
                COUNT(*)                  AS total_accounts,
                COALESCE(SUM(balance), 0) AS total_balance,
                COALESCE(SUM(lifetime_earned), 0) AS total_earned,
                COALESCE(SUM(lifetime_spent), 0)  AS total_spent
            FROM credit_accounts
        """))
        row = totals.fetchone()
        total_accounts = row[0] if row else 0
        total_balance  = row[1] if row else 0
        total_earned   = row[2] if row else 0
        total_spent    = row[3] if row else 0

        # revenue estimate: assume starter package avg $0.04/QC earned
        revenue_est_usd = round(total_earned * 0.04, 2)
        charity_est_usd = round(revenue_est_usd * 0.6, 2)

    return {
        "total_accounts": total_accounts,
        "total_balance_qc": total_balance,
        "lifetime_earned_qc": total_earned,
        "lifetime_spent_qc": total_spent,
        "revenue_estimate_usd": revenue_est_usd,
        "charity_estimate_usd": charity_est_usd,
    }


@router.post(
    "/admin/credits/grant",
    summary="Grant credits to a user",
    tags=["admin"],
)
async def admin_grant_credits(
    request: Request,
    current_user: dict = Depends(verify_admin),
):
    """Grant credits to a user manually (bonus, compensation)."""
    from api.utils.credit_manager import add_credits

    body = await request.json()
    user_id = body.get("user_id", "")
    amount  = int(body.get("amount", 0))
    reason  = body.get("reason", "admin_grant")

    if not user_id:
        raise HTTPException(status_code=400, detail="Потрібен user_id")
    if amount <= 0:
        raise HTTPException(status_code=400, detail="amount має бути додатним")

    new_balance = await add_credits(
        user_id, amount, operation_type="admin_grant",
        metadata={"reason": reason, "granted_by": current_user.get("user_id") or current_user.get("sub")},
    )
    return {
        "user_id": user_id,
        "credits_granted": amount,
        "new_balance": new_balance,
        "reason": reason,
    }


@router.get(
    "/admin/credits/ledger",
    summary="Full credits ledger",
    tags=["admin"],
)
async def admin_credits_ledger(
    user_id: str = None,
    limit: int = 100,
    offset: int = 0,
    current_user: dict = Depends(verify_admin),
):
    """Paginated view of the full credits audit ledger."""
    from sqlalchemy import text as sa_text
    from api.db.database import AsyncSessionLocal

    limit = min(limit, 500)
    async with AsyncSessionLocal() as session:
        where = "WHERE user_id = :uid" if user_id else ""
        rows = await session.execute(sa_text(f"""
            SELECT id, user_id, amount, balance_after, operation_type,
                   endpoint, package_id, created_at
            FROM credit_ledger
            {where}
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """), {"uid": user_id, "limit": limit, "offset": offset})

        entries = [
            {
                "id": str(r[0]),
                "user_id": r[1],
                "amount": r[2],
                "balance_after": r[3],
                "type": r[4],
                "endpoint": r[5],
                "package": r[6],
                "timestamp": r[7].isoformat() if r[7] else None,
            }
            for r in rows
        ]

    return {"entries": entries, "limit": limit, "offset": offset}


@router.get(
    "/admin/db-failover-status",
    summary="Postgres <-> SQLite failover mirror status (admin only)",
    tags=["admin"],
)
async def admin_db_failover_status(admin: dict = Depends(verify_admin)):
    """K-328 (19.09.2026, audit/findings/K.md): observability for the
    critical-table (licenses/subscriptions/users/module_results) HA
    failover -- breaker state, pending sync-queue backlog, mirror file
    presence/staleness. Without this, a stuck sync queue or a mirror
    that silently stopped updating could go unnoticed until a real
    outage exposed it."""
    from api.db.database import postgres_circuit_breaker
    from api.db import failover

    breaker_info = (
        postgres_circuit_breaker.get_stats()
        if postgres_circuit_breaker is not None
        else {"state": "disabled", "note": "запобіжник не активний (дев-БД SQLite)"}
    )

    try:
        backlog = await failover.get_sync_queue_backlog()
        backlog_error = None
    except Exception as e:
        backlog = None
        backlog_error = str(e)

    mirror_path = failover._FALLBACK_DB_PATH
    mirror_exists = os.path.exists(mirror_path)
    mirror_age_seconds = None
    if mirror_exists:
        mirror_age_seconds = _time.time() - os.path.getmtime(mirror_path)

    return {
        "circuit_breaker": breaker_info,
        "sync_queue_backlog": backlog,
        "sync_queue_error": backlog_error,
        "mirror_db_path": mirror_path,
        "mirror_db_exists": mirror_exists,
        "mirror_db_age_seconds": mirror_age_seconds,
        "critical_tables": list(failover.CRITICAL_TABLES_BY_NAME.keys()),
    }
