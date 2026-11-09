"""A.B.S.O.L.U.T.E. License Server - Admin Routes

Comprehensive license management endpoints for administrators.
All endpoints require admin API key authentication.

Security:
- API key validation via X-API-Key header
- Role-based access control (admin, super_admin)
- Input validation on all parameters
- Audit logging for all admin actions
- Rate limiting on write operations

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)

2026-08-04 audit rewrite (MOD-01 + SEC-02 + newly-found schema gaps):
- Every endpoint previously depended on `request.app.state.db`, which
  main.py never sets — every admin endpoint was unreachable
  (AttributeError) regardless of any other bug in this file.
- Every query used SQLiteAdapter's synchronous connection-cursor API +
  `?` placeholders against what the rest of the system declares as
  PostgreSQL (`$N` placeholders) — incompatible with production.
- `search` built a `LIKE '%...%'` pattern from unescaped user input —
  a `%` or `_` in the search term changes the query's matching
  behaviour (SQL wildcard injection); now escaped before parametrizing.
- Queried `api_keys` and `threat_events` tables that did not exist
  anywhere in the production schema (only in the separate SQLite-only
  dev tooling) — both fixed by adding `api_keys` to init_db.py and
  mapping to the real `threat_records` table/columns here.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Query
from typing import Optional
from datetime import datetime
import logging

from license_server.db import Database
from license_server.security.input_validator import InputValidator
from license_server.models import LicenseTier, LicenseStatus, generate_license_key

logger = logging.getLogger(__name__)

router = APIRouter()

# Canonical tier -> max_qubits mapping (matches api/routes/_engine_shared.py's
# DOMAIN_LICENSE_LIMITS / build_license_tiers() elsewhere in this platform).
_TIER_MAX_QUBITS = {
    "starter": 20_000,
    "professional": 200_000,
    "enterprise": 1_000_000,
    "unlimited": 1_000_000_000_000_000_000,
}


def _get_db() -> Database:
    # Import here to avoid circular import at module load time
    return __import__("license_server.main", fromlist=["get_db"]).get_db()


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcards (%, _) so user input can't change the
    query's matching behaviour (SEC-02 fix). Backslash is the escape
    character; the query must pair this with `ESCAPE '\\'`."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


# ── Authentication Dependency ─────────────────────────────────────────────

async def verify_admin_api_key(
    request: Request,
    db: Database = Depends(_get_db),
) -> dict:
    """
    Verify admin API key from X-API-Key header

    Returns:
        API key record with role information

    Raises:
        HTTPException: If API key is invalid or insufficient permissions
    """
    api_key = request.headers.get("X-API-Key")

    if not api_key:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "Missing API key",
                "error_code": "MISSING_API_KEY",
                "message": "Provide API key via X-API-Key header"
            }
        )

    # Query API key from database
    api_key_record = await db.fetchrow(
        "SELECT * FROM api_keys WHERE key = $1 AND is_active = TRUE",
        api_key,
    )

    if not api_key_record:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "Invalid API key",
                "error_code": "INVALID_API_KEY"
            }
        )

    # Check role (admin or super_admin required)
    role = api_key_record.get("role", "")
    if role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Insufficient permissions",
                "error_code": "INSUFFICIENT_ROLE",
                "required_role": "admin",
                "your_role": role
            }
        )

    # Check expiry
    expires_at = api_key_record.get("expires_at")
    if expires_at:
        expiry_dt = (
            expires_at if isinstance(expires_at, datetime)
            else datetime.fromisoformat(str(expires_at))
        )
        if datetime.utcnow() > expiry_dt.replace(tzinfo=None):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "API key has expired",
                    "error_code": "API_KEY_EXPIRED"
                }
            )

    # Update last used timestamp (best-effort — must never block auth)
    try:
        await db.execute(
            """
            UPDATE api_keys
            SET last_used_at = NOW(), usage_count = usage_count + 1
            WHERE key = $1
            """,
            api_key,
        )
    except Exception as e:
        logger.warning(f"Failed to update API key usage: {e}")

    return api_key_record


# ── License List & Search ─────────────────────────────────────────────────

@router.get("/licenses")
async def list_licenses(
    status: Optional[str] = Query(None, description="Filter by status"),
    tier: Optional[str] = Query(None, description="Filter by tier"),
    search: Optional[str] = Query(None, description="Search by email, name, or license key"),
    limit: int = Query(100, ge=1, le=1000, description="Max results (1-1000)"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    db: Database = Depends(_get_db),
    admin: dict = Depends(verify_admin_api_key)
):
    """
    List all licenses with optional filtering and pagination

    Permissions: admin, super_admin

    Query Parameters:
    - status: Filter by status (active, expired, suspended, cancelled, fraud_detected)
    - tier: Filter by tier (starter, professional, enterprise, unlimited)
    - search: Search in email, name, or license_key
    - limit: Max results (default 100, max 1000)
    - offset: Pagination offset (default 0)

    Returns:
        Paginated list of licenses with metadata
    """
    # Validate status filter
    if status:
        valid_statuses = {"active", "expired", "suspended", "cancelled", "fraud_detected"}
        if status not in valid_statuses:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": f"Invalid status filter. Must be one of: {', '.join(valid_statuses)}",
                    "error_code": "INVALID_STATUS_FILTER"
                }
            )

    # Validate tier filter
    if tier:
        tier_validation = InputValidator.validate_tier(tier)
        if not tier_validation["valid"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": tier_validation["error"],
                    "error_code": "INVALID_TIER_FILTER"
                }
            )

    # Build query with $N placeholders (PostgreSQL)
    conditions = []
    params = []

    if status:
        params.append(status)
        conditions.append(f"status = ${len(params)}")

    if tier:
        params.append(tier.lower())
        conditions.append(f"tier = ${len(params)}")

    if search:
        # SEC-02 FIX: escape LIKE wildcards before parametrizing —
        # otherwise a search term containing % or _ silently changes
        # what the query matches (SQL wildcard injection).
        escaped_search = _escape_like(search)
        search_param = f"%{escaped_search}%"
        params.append(search_param)
        idx = len(params)
        conditions.append(
            f"(customer_email LIKE ${idx} ESCAPE '\\' "
            f"OR customer_name LIKE ${idx} ESCAPE '\\' "
            f"OR license_key LIKE ${idx} ESCAPE '\\')"
        )

    where_clause = " AND ".join(conditions) if conditions else "TRUE"

    total_count = await db.fetchval(
        f"SELECT COUNT(*) FROM licenses WHERE {where_clause}", *params
    )

    params_page = list(params) + [limit, offset]
    licenses = await db.fetchall(
        f"""
        SELECT * FROM licenses WHERE {where_clause}
        ORDER BY created_at DESC
        LIMIT ${len(params_page) - 1} OFFSET ${len(params_page)}
        """,
        *params_page,
    )

    return {
        "licenses": licenses,
        "pagination": {
            "total": total_count,
            "limit": limit,
            "offset": offset,
            "has_more": offset + len(licenses) < total_count
        },
        "filters": {
            "status": status,
            "tier": tier,
            "search": search
        }
    }


# ── Get Single License ────────────────────────────────────────────────────

@router.get("/licenses/{license_key}")
async def get_license(
    license_key: str,
    db: Database = Depends(_get_db),
    admin: dict = Depends(verify_admin_api_key)
):
    """
    Get detailed information for a specific license

    Permissions: admin, super_admin

    Path Parameters:
    - license_key: The license key to retrieve

    Returns:
        Full license details including validation history
    """
    # Validate license key format
    key_validation = InputValidator.validate_license_key(license_key)
    if not key_validation["valid"]:
        raise HTTPException(
            status_code=400,
            detail={
                "error": key_validation["error"],
                "error_code": "INVALID_LICENSE_KEY_FORMAT"
            }
        )

    # Query license
    license_data = await db.fetchrow(
        "SELECT * FROM licenses WHERE license_key = $1", license_key
    )

    if not license_data:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "License not found",
                "error_code": "LICENSE_NOT_FOUND",
                "license_key": license_key
            }
        )

    # Get validation history (last 10 validations) — validation_logs is
    # keyed by license_key, not license_id (real schema, init_db.py).
    validation_history = await db.fetchall(
        """
        SELECT * FROM validation_logs
        WHERE license_key = $1
        ORDER BY validated_at DESC
        LIMIT 10
        """,
        license_key,
    )

    # Get threat events — the real table is `threat_records`
    # (threat_events never existed in the production schema).
    threat_events = await db.fetchall(
        """
        SELECT * FROM threat_records
        WHERE license_key = $1
        ORDER BY detected_at DESC
        LIMIT 10
        """,
        license_key,
    )

    return {
        "license": license_data,
        "validation_history": validation_history,
        "threat_events": threat_events,
        "stats": {
            "total_validations": len(validation_history),
            "total_threats": len(threat_events)
        }
    }


# ── Create License ────────────────────────────────────────────────────────

@router.post("/licenses/create")
async def create_license(
    request: Request,
    db: Database = Depends(_get_db),
    admin: dict = Depends(verify_admin_api_key)
):
    """
    Create a new license with auto-generated key

    Permissions: admin, super_admin

    Request Body:
    {
        "tier": "enterprise",                    # Required: starter, professional, enterprise, unlimited
        "customer_email": "user@example.com",    # Required
        "customer_name": "John Doe",             # Required
        "company_name": "Acme Corp",             # Optional
        "hardware_id": "<sha256>",               # Optional: bind to specific hardware
        "modules": ["finance", "logistics"],     # Optional: list of enabled modules
        "max_validations_per_month": 10000,      # Optional: validation limit
        "expires_at": "2027-01-01T00:00:00"      # Optional: custom expiry (ISO format)
    }

    Returns:
        Created license details with generated key
    """
    # Parse request body
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Invalid JSON body",
                "error_code": "INVALID_REQUEST_BODY"
            }
        )

    # Validate required fields
    required_fields = ["tier", "customer_email", "customer_name"]
    for field in required_fields:
        if field not in body:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": f"Missing required field: {field}",
                    "error_code": "MISSING_FIELD",
                    "field": field
                }
            )

    # Generate license key
    tier = body["tier"]
    tier_validation = InputValidator.validate_tier(tier)
    if not tier_validation["valid"]:
        raise HTTPException(
            status_code=400,
            detail={
                "error": tier_validation["error"],
                "error_code": "INVALID_TIER"
            }
        )

    sanitized_tier = tier_validation["sanitized_tier"]
    license_key = generate_license_key(LicenseTier(sanitized_tier))

    # Validate email
    email_validation = InputValidator.validate_email(body["customer_email"])
    if not email_validation["valid"]:
        raise HTTPException(
            status_code=400,
            detail={
                "error": email_validation["error"],
                "error_code": "INVALID_EMAIL"
            }
        )

    # Validate customer name
    name_validation = InputValidator.validate_name(body["customer_name"], "customer_name")
    if not name_validation["valid"]:
        raise HTTPException(
            status_code=400,
            detail={
                "error": name_validation["error"],
                "error_code": "INVALID_CUSTOMER_NAME"
            }
        )

    # Validate company name (if provided)
    company_name = body.get("company_name")
    if company_name:
        company_validation = InputValidator.validate_name(company_name, "company_name")
        if not company_validation["valid"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": company_validation["error"],
                    "error_code": "INVALID_COMPANY_NAME"
                }
            )
        company_name = company_validation["sanitized_name"]

    # Validate hardware ID (if provided)
    hardware_id = body.get("hardware_id")
    if hardware_id:
        hw_validation = InputValidator.validate_hardware_fingerprint(hardware_id)
        if not hw_validation["valid"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": hw_validation["error"],
                    "error_code": "INVALID_HARDWARE_ID"
                }
            )
        hardware_id = hw_validation["sanitized_fingerprint"]

    # Calculate expiry
    from datetime import timedelta
    if "expires_at" in body:
        expires_at_raw = body["expires_at"]
        if not isinstance(expires_at_raw, str):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "expires_at must be ISO format string",
                    "error_code": "INVALID_EXPIRY_FORMAT"
                }
            )
        expires_at = datetime.fromisoformat(expires_at_raw)
    else:
        now = datetime.utcnow()
        default_days = {
            "starter": 365, "professional": 365,
            "enterprise": 730, "unlimited": 3650,
        }
        expires_at = now + timedelta(days=default_days.get(sanitized_tier, 365))

    max_qubits = _TIER_MAX_QUBITS.get(sanitized_tier, 20_000)

    # Create license in database
    try:
        license_id = await db.fetchval(
            """
            INSERT INTO licenses (
                license_key, tier, status, customer_name, customer_email,
                company_name, hardware_id, expires_at, max_qubits,
                modules, max_validations_per_month
            ) VALUES ($1, $2, 'active', $3, $4, $5, $6, $7, $8, $9, $10)
            RETURNING id
            """,
            license_key, sanitized_tier,
            name_validation["sanitized_name"], email_validation["sanitized_email"],
            company_name, hardware_id, expires_at, max_qubits,
            body.get("modules", []), body.get("max_validations_per_month", 1000),
        )
    except Exception as e:
        logger.error(f"Unexpected error creating license: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Internal server error",
                "error_code": "INTERNAL_ERROR"
            }
        )

    logger.info(f"License created by admin {admin['owner_email']}: {license_key}")

    return {
        "success": True,
        "license_id": license_id,
        "license_key": license_key,
        "tier": sanitized_tier,
        "expires_at": expires_at.isoformat(),
        "message": "License created successfully"
    }


# ── Suspend License ───────────────────────────────────────────────────────

@router.post("/licenses/{license_key}/suspend")
async def suspend_license(
    license_key: str,
    request: Request,
    db: Database = Depends(_get_db),
    admin: dict = Depends(verify_admin_api_key)
):
    """
    Suspend a license (temporary disable)

    Permissions: admin, super_admin

    Path Parameters:
    - license_key: The license to suspend

    Request Body (optional):
    {
        "reason": "Payment overdue"  # Optional: reason for suspension
    }

    Returns:
        Suspension confirmation
    """
    key_validation = InputValidator.validate_license_key(license_key)
    if not key_validation["valid"]:
        raise HTTPException(
            status_code=400,
            detail={
                "error": key_validation["error"],
                "error_code": "INVALID_LICENSE_KEY_FORMAT"
            }
        )

    license_data = await db.fetchrow(
        "SELECT * FROM licenses WHERE license_key = $1", license_key
    )
    if not license_data:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "License not found",
                "error_code": "LICENSE_NOT_FOUND"
            }
        )

    if license_data["status"] == "suspended":
        raise HTTPException(
            status_code=400,
            detail={
                "error": "License is already suspended",
                "error_code": "ALREADY_SUSPENDED"
            }
        )

    try:
        body = await request.json()
        reason = body.get("reason", "Admin suspension")
    except Exception:
        reason = "Admin suspension"

    await db.execute(
        """
        UPDATE licenses
        SET status = 'suspended', suspension_reason = $1, updated_at = NOW()
        WHERE license_key = $2
        """,
        reason, license_key,
    )

    logger.warning(
        f"License suspended by admin {admin['owner_email']}: {license_key} - Reason: {reason}"
    )

    return {
        "success": True,
        "license_key": license_key,
        "status": "suspended",
        "reason": reason,
        "message": f"License {license_key} suspended successfully"
    }


# ── Activate License ──────────────────────────────────────────────────────

@router.post("/licenses/{license_key}/activate")
async def activate_license(
    license_key: str,
    db: Database = Depends(_get_db),
    admin: dict = Depends(verify_admin_api_key)
):
    """
    Activate a suspended or cancelled license

    Permissions: admin, super_admin

    Path Parameters:
    - license_key: The license to activate

    Returns:
        Activation confirmation
    """
    key_validation = InputValidator.validate_license_key(license_key)
    if not key_validation["valid"]:
        raise HTTPException(
            status_code=400,
            detail={
                "error": key_validation["error"],
                "error_code": "INVALID_LICENSE_KEY_FORMAT"
            }
        )

    license_data = await db.fetchrow(
        "SELECT * FROM licenses WHERE license_key = $1", license_key
    )
    if not license_data:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "License not found",
                "error_code": "LICENSE_NOT_FOUND"
            }
        )

    if license_data["status"] == "active":
        raise HTTPException(
            status_code=400,
            detail={
                "error": "License is already active",
                "error_code": "ALREADY_ACTIVE"
            }
        )

    await db.execute(
        """
        UPDATE licenses
        SET status = 'active', suspension_reason = NULL, updated_at = NOW()
        WHERE license_key = $1
        """,
        license_key,
    )

    logger.info(f"License activated by admin {admin['owner_email']}: {license_key}")

    return {
        "success": True,
        "license_key": license_key,
        "status": "active",
        "message": f"License {license_key} activated successfully"
    }


# ── Revoke License ────────────────────────────────────────────────────────

@router.post("/licenses/{license_key}/revoke")
async def revoke_license(
    license_key: str,
    request: Request,
    db: Database = Depends(_get_db),
    admin: dict = Depends(verify_admin_api_key)
):
    """
    Revoke a license (permanent cancellation)

    Permissions: super_admin only

    Path Parameters:
    - license_key: The license to revoke

    Request Body:
    {
        "reason": "Terms of service violation"  # Required: reason for revocation
    }

    Returns:
        Revocation confirmation
    """
    if admin.get("role") != "super_admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Only super_admin can revoke licenses",
                "error_code": "INSUFFICIENT_PERMISSIONS",
                "required_role": "super_admin"
            }
        )

    key_validation = InputValidator.validate_license_key(license_key)
    if not key_validation["valid"]:
        raise HTTPException(
            status_code=400,
            detail={
                "error": key_validation["error"],
                "error_code": "INVALID_LICENSE_KEY_FORMAT"
            }
        )

    license_data = await db.fetchrow(
        "SELECT * FROM licenses WHERE license_key = $1", license_key
    )
    if not license_data:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "License not found",
                "error_code": "LICENSE_NOT_FOUND"
            }
        )

    try:
        body = await request.json()
        reason = body.get("reason")
        if not reason:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Revocation reason is required",
                    "error_code": "MISSING_REASON"
                }
            )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Invalid request body",
                "error_code": "INVALID_REQUEST_BODY"
            }
        )

    await db.execute(
        """
        UPDATE licenses
        SET status = 'cancelled', suspension_reason = $1, updated_at = NOW()
        WHERE license_key = $2
        """,
        f"REVOKED: {reason}", license_key,
    )

    logger.critical(
        f"License REVOKED by super_admin {admin['owner_email']}: {license_key} - Reason: {reason}"
    )

    return {
        "success": True,
        "license_key": license_key,
        "status": "cancelled",
        "reason": reason,
        "message": f"License {license_key} has been permanently revoked"
    }


# ── License Statistics ────────────────────────────────────────────────────

@router.get("/statistics")
async def get_statistics(
    db: Database = Depends(_get_db),
    admin: dict = Depends(verify_admin_api_key)
):
    """
    Get license system statistics

    Permissions: admin, super_admin

    Returns:
        Comprehensive statistics about licenses, validations, threats
    """
    status_rows = await db.fetchall(
        "SELECT status, COUNT(*) as count FROM licenses GROUP BY status"
    )
    status_breakdown = {row["status"]: row["count"] for row in status_rows}

    tier_rows = await db.fetchall(
        "SELECT tier, COUNT(*) as count FROM licenses GROUP BY tier"
    )
    tier_breakdown = {row["tier"]: row["count"] for row in tier_rows}

    total_licenses = sum(status_breakdown.values())
    active_licenses = status_breakdown.get("active", 0)

    total_validations = await db.fetchval("SELECT COUNT(*) FROM validation_logs")

    # Real table is threat_records, not threat_events (never existed).
    total_threats = await db.fetchval("SELECT COUNT(*) FROM threat_records")

    recent_validations = await db.fetchval(
        """
        SELECT COUNT(*) FROM validation_logs
        WHERE validated_at >= NOW() - INTERVAL '24 hours'
        """
    )

    return {
        "licenses": {
            "total": total_licenses,
            "active": active_licenses,
            "by_status": status_breakdown,
            "by_tier": tier_breakdown
        },
        "validations": {
            "total_all_time": total_validations,
            "last_24_hours": recent_validations
        },
        "security": {
            "total_threats": total_threats
        },
        "timestamp": datetime.utcnow().isoformat()
    }
