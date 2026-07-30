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
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Query
from typing import Optional, List
from datetime import datetime
import logging

from license_server.db_adapters.sqlite_adapter import SQLiteAdapter
from license_server.security.input_validator import InputValidator
from license_server.models import LicenseTier, LicenseStatus, generate_license_key

logger = logging.getLogger(__name__)

router = APIRouter()


# ── Authentication Dependency ─────────────────────────────────────────────

async def verify_admin_api_key(
    request: Request,
    db_pool: SQLiteAdapter = Depends(lambda: request.app.state.db)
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
    api_key_record = db_pool.get_api_key(api_key)
    
    if not api_key_record:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "Invalid API key",
                "error_code": "INVALID_API_KEY"
            }
        )
    
    # Check if key is active
    if not api_key_record.get("is_active", False):
        raise HTTPException(
            status_code=403,
            detail={
                "error": "API key has been deactivated",
                "error_code": "API_KEY_DEACTIVATED"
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
        expiry_dt = datetime.fromisoformat(expires_at)
        if datetime.utcnow() > expiry_dt:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "API key has expired",
                    "error_code": "API_KEY_EXPIRED"
                }
            )
    
    # Update last used timestamp
    try:
        db_pool.get_connection().execute(
            """
            UPDATE api_keys 
            SET last_used_at = ?, usage_count = usage_count + 1
            WHERE key = ?
            """,
            (datetime.utcnow().isoformat(), api_key)
        )
        db_pool.get_connection().commit()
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
    db_pool: SQLiteAdapter = Depends(lambda request: request.app.state.db),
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
    
    # Build query
    query = "SELECT * FROM licenses WHERE 1=1"
    params = []
    
    if status:
        query += " AND status = ?"
        params.append(status)
    
    if tier:
        query += " AND tier = ?"
        params.append(tier.lower())
    
    if search:
        query += " AND (customer_email LIKE ? OR customer_name LIKE ? OR license_key LIKE ?)"
        search_param = f"%{search}%"
        params.extend([search_param, search_param, search_param])
    
    # Get total count
    count_query = f"SELECT COUNT(*) FROM ({query})"
    total_count = db_pool.get_connection().execute(count_query, params).fetchone()[0]
    
    # Get paginated results
    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    
    cursor = db_pool.get_connection().execute(query, params)
    licenses = [dict(row) for row in cursor.fetchall()]
    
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
    db_pool: SQLiteAdapter = Depends(lambda request: request.app.state.db),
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
    license_data = db_pool.get_license(license_key)
    
    if not license_data:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "License not found",
                "error_code": "LICENSE_NOT_FOUND",
                "license_key": license_key
            }
        )
    
    # Get validation history (last 10 validations)
    cursor = db_pool.get_connection().execute(
        """
        SELECT * FROM validation_logs 
        WHERE license_id = ?
        ORDER BY validation_timestamp DESC
        LIMIT 10
        """,
        (license_data["id"],)
    )
    validation_history = [dict(row) for row in cursor.fetchall()]
    
    # Get threat events
    cursor = db_pool.get_connection().execute(
        """
        SELECT * FROM threat_events
        WHERE license_id = ?
        ORDER BY detected_at DESC
        LIMIT 10
        """,
        (license_data["id"],)
    )
    threat_events = [dict(row) for row in cursor.fetchall()]
    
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
    db_pool: SQLiteAdapter = Depends(lambda r: r.app.state.db),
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
    except Exception as e:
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
    
    license_key = generate_license_key(LicenseTier(tier_validation["sanitized_tier"]))
    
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
    if "expires_at" in body:
        expires_at = body["expires_at"]
        if not isinstance(expires_at, str):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "expires_at must be ISO format string",
                    "error_code": "INVALID_EXPIRY_FORMAT"
                }
            )
    else:
        # Default expiry based on tier
        from datetime import timedelta
        now = datetime.utcnow()
        if tier == "starter":
            expires_at = (now + timedelta(days=365)).isoformat()
        elif tier == "professional":
            expires_at = (now + timedelta(days=365)).isoformat()
        elif tier == "enterprise":
            expires_at = (now + timedelta(days=730)).isoformat()
        elif tier == "unlimited":
            expires_at = (now + timedelta(days=3650)).isoformat()
    
    # Prepare license data
    license_data = {
        "license_key": license_key,
        "tier": tier_validation["sanitized_tier"],
        "status": "active",
        "customer_email": email_validation["sanitized_email"],
        "customer_name": name_validation["sanitized_name"],
        "company_name": company_name,
        "hardware_id": hardware_id,
        "expires_at": expires_at,
        "max_validations_per_month": body.get("max_validations_per_month", 1000),
        "modules": body.get("modules", []),
        "fraud_score": 0.0
    }
    
    # Create license in database
    try:
        license_id = db_pool.create_license(license_data)
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail={
                "error": str(e),
                "error_code": "LICENSE_CREATION_FAILED"
            }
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
        "tier": tier_validation["sanitized_tier"],
        "expires_at": expires_at,
        "message": "License created successfully"
    }


# ── Suspend License ───────────────────────────────────────────────────────

@router.post("/licenses/{license_key}/suspend")
async def suspend_license(
    license_key: str,
    request: Request,
    db_pool: SQLiteAdapter = Depends(lambda r: r.app.state.db),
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
    
    # Check if license exists
    license_data = db_pool.get_license(license_key)
    if not license_data:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "License not found",
                "error_code": "LICENSE_NOT_FOUND"
            }
        )
    
    # Check current status
    if license_data["status"] == "suspended":
        raise HTTPException(
            status_code=400,
            detail={
                "error": "License is already suspended",
                "error_code": "ALREADY_SUSPENDED"
            }
        )
    
    # Parse optional reason
    try:
        body = await request.json()
        reason = body.get("reason", "Admin suspension")
    except:
        reason = "Admin suspension"
    
    # Update license status
    try:
        db_pool.update_license_status(license_key, "suspended")
        
        # Update suspension reason
        db_pool.get_connection().execute(
            "UPDATE licenses SET suspension_reason = ? WHERE license_key = ?",
            (reason, license_key)
        )
        db_pool.get_connection().commit()
        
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
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail={
                "error": str(e),
                "error_code": "SUSPENSION_FAILED"
            }
        )


# ── Activate License ──────────────────────────────────────────────────────

@router.post("/licenses/{license_key}/activate")
async def activate_license(
    license_key: str,
    db_pool: SQLiteAdapter = Depends(lambda request: request.app.state.db),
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
    
    # Check if license exists
    license_data = db_pool.get_license(license_key)
    if not license_data:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "License not found",
                "error_code": "LICENSE_NOT_FOUND"
            }
        )
    
    # Check current status
    if license_data["status"] == "active":
        raise HTTPException(
            status_code=400,
            detail={
                "error": "License is already active",
                "error_code": "ALREADY_ACTIVE"
            }
        )
    
    # Update license status
    try:
        db_pool.update_license_status(license_key, "active")
        
        # Clear suspension reason
        db_pool.get_connection().execute(
            "UPDATE licenses SET suspension_reason = NULL WHERE license_key = ?",
            (license_key,)
        )
        db_pool.get_connection().commit()
        
        logger.info(f"License activated by admin {admin['owner_email']}: {license_key}")
        
        return {
            "success": True,
            "license_key": license_key,
            "status": "active",
            "message": f"License {license_key} activated successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail={
                "error": str(e),
                "error_code": "ACTIVATION_FAILED"
            }
        )


# ── Revoke License ────────────────────────────────────────────────────────

@router.post("/licenses/{license_key}/revoke")
async def revoke_license(
    license_key: str,
    request: Request,
    db_pool: SQLiteAdapter = Depends(lambda r: r.app.state.db),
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
    # Check super_admin permission
    if admin.get("role") != "super_admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Only super_admin can revoke licenses",
                "error_code": "INSUFFICIENT_PERMISSIONS",
                "required_role": "super_admin"
            }
        )
    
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
    
    # Check if license exists
    license_data = db_pool.get_license(license_key)
    if not license_data:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "License not found",
                "error_code": "LICENSE_NOT_FOUND"
            }
        )
    
    # Parse reason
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
    except:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Invalid request body",
                "error_code": "INVALID_REQUEST_BODY"
            }
        )
    
    # Update license status
    try:
        db_pool.update_license_status(license_key, "cancelled")
        
        # Update suspension reason (reuse field for revocation reason)
        db_pool.get_connection().execute(
            "UPDATE licenses SET suspension_reason = ? WHERE license_key = ?",
            (f"REVOKED: {reason}", license_key)
        )
        db_pool.get_connection().commit()
        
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
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail={
                "error": str(e),
                "error_code": "REVOCATION_FAILED"
            }
        )


# ── License Statistics ────────────────────────────────────────────────────

@router.get("/statistics")
async def get_statistics(
    db_pool: SQLiteAdapter = Depends(lambda request: request.app.state.db),
    admin: dict = Depends(verify_admin_api_key)
):
    """
    Get license system statistics
    
    Permissions: admin, super_admin
    
    Returns:
        Comprehensive statistics about licenses, validations, threats
    """
    conn = db_pool.get_connection()
    
    # License counts by status
    cursor = conn.execute(
        "SELECT status, COUNT(*) as count FROM licenses GROUP BY status"
    )
    status_breakdown = {row["status"]: row["count"] for row in cursor.fetchall()}
    
    # License counts by tier
    cursor = conn.execute(
        "SELECT tier, COUNT(*) as count FROM licenses GROUP BY tier"
    )
    tier_breakdown = {row["tier"]: row["count"] for row in cursor.fetchall()}
    
    # Total licenses
    total_licenses = sum(status_breakdown.values())
    
    # Active licenses
    active_licenses = status_breakdown.get("active", 0)
    
    # Total validations (all time)
    total_validations = conn.execute(
        "SELECT COUNT(*) FROM validation_logs"
    ).fetchone()[0]
    
    # Total threats
    total_threats = conn.execute(
        "SELECT COUNT(*) FROM threat_events"
    ).fetchone()[0]
    
    # Recent validations (last 24 hours)
    recent_validations = conn.execute(
        """
        SELECT COUNT(*) FROM validation_logs
        WHERE validation_timestamp >= datetime('now', '-24 hours')
        """
    ).fetchone()[0]
    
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
