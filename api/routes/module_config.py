# -*- coding: utf-8 -*-
"""
Parameter Configuration System (PCS) API — Session 53

Endpoints:
  # Schema discovery (public read)
  GET  /module-config/schema/all                        — all modules + params
  GET  /module-config/schema/{module}                   — params for a module
  GET  /module-config/schema/{module}/{endpoint}        — params for module/endpoint

  # Profile management (JWT required)
  GET  /module-config/profiles                          — all my profiles
  GET  /module-config/profiles/{module}                 — my profiles for module
  POST /module-config/profiles/{module}                 — create profile
  GET  /module-config/profiles/{module}/{profile_id}    — get profile + values
  PUT  /module-config/profiles/{module}/{profile_id}    — update profile metadata
  DELETE /module-config/profiles/{module}/{profile_id}  — delete profile
  POST /module-config/profiles/{module}/{profile_id}/activate  — set as default
  PUT  /module-config/profiles/{module}/{profile_id}/values    — set param values

  # Platform defaults (admin only)
  GET  /module-config/platform-defaults/{module}        — current platform defaults
  PUT  /module-config/platform-defaults/{module}        — update defaults (admin)
  POST /module-config/platform-defaults/{module}/reset  — reset to schema defaults

  # Validation (JWT required)
  POST /module-config/validate/{module}                 — validate a param set

Author: A.B.S.O.L.U.T.E. platform (session 53)
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, text

from api.db.database import AsyncSessionLocal
from api.db.param_schema_registry import (
    ALL_SCHEMAS,
    SCHEMA_BY_KEY,
    get_module_schema,
    get_configurable_for_tier,
)
from api.utils.param_resolver import invalidate_platform_defaults_cache

logger = logging.getLogger(__name__)
router = APIRouter()

_VALID_MODULES = {
    "pharma", "logistics", "finance", "defense",
    "government", "chemistry", "uit",
}
_TIER_ORDER = ["free", "starter", "professional", "enterprise", "unlimited"]


# ─────────────────────────────────────────────────────────────────
# Auth helpers
# ─────────────────────────────────────────────────────────────────

async def _require_jwt(request: Request) -> dict:
    try:
        from api.middleware.jwt_auth import get_current_user_from_request
        return await get_current_user_from_request(request)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=401, detail=str(exc))


async def _require_admin(request: Request) -> dict:
    from api.routes.admin import verify_admin
    return await verify_admin(request)


def _tier_idx(tier: str) -> int:
    return _TIER_ORDER.index(tier) if tier in _TIER_ORDER else 1


# ─────────────────────────────────────────────────────────────────
# Pydantic models
# ─────────────────────────────────────────────────────────────────

class ProfileCreateRequest(BaseModel):
    profile_name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    is_default: bool = False
    is_shared: bool = False
    endpoint_scope: Optional[str] = Field(None, max_length=100)

    @field_validator("profile_name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("profile_name не може бути порожнім")
        return v.strip()


class ProfileUpdateRequest(BaseModel):
    profile_name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    is_shared: Optional[bool] = None


class ProfileValuesRequest(BaseModel):
    values: Dict[str, Any] = Field(..., description="param_key → value pairs to set")


class PlatformDefaultsUpdateRequest(BaseModel):
    values: Dict[str, Any] = Field(..., description="param_key → value pairs")


class ValidationRequest(BaseModel):
    values: Dict[str, Any] = Field(..., description="param_key → value to validate")


# ─────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────

def _schema_to_dict(entry: dict) -> dict:
    return {
        "param_key":      entry["param_key"],
        "param_name":     entry["param_name"],
        "description":    entry.get("description"),
        "scientific_ref": entry.get("scientific_ref"),
        "data_type":      entry["data_type"],
        "default_value":  entry["default_value"],
        "min_value":      entry.get("min_value"),
        "max_value":      entry.get("max_value"),
        "allowed_values": entry.get("allowed_values"),
        "unit":           entry.get("unit"),
        "category":       entry["category"],
        "is_fixed":       entry.get("is_fixed", False),
        "min_tier":       entry.get("min_tier", "starter"),
        "endpoint":       entry.get("endpoint"),
    }


def _validate_single_value(param_key: str, value: Any) -> Optional[str]:
    """Return error string or None if valid."""
    schema = SCHEMA_BY_KEY.get(param_key)
    if not schema:
        return f"Unknown param_key: {param_key!r}"
    if schema.get("is_fixed"):
        return f"{param_key!r} is a fixed constant — cannot be overridden"

    dtype = schema["data_type"]
    if dtype == "float":
        try:
            v = float(value)
        except (TypeError, ValueError):
            return f"{param_key}: expected float, got {type(value).__name__}"
        mn = schema.get("min_value")
        mx = schema.get("max_value")
        if mn is not None and v < mn:
            return f"{param_key}: {v} < min_value {mn}"
        if mx is not None and v > mx:
            return f"{param_key}: {v} > max_value {mx}"
    elif dtype == "int":
        try:
            v = int(value)
        except (TypeError, ValueError):
            return f"{param_key}: expected int, got {type(value).__name__}"
        mn = schema.get("min_value")
        mx = schema.get("max_value")
        if mn is not None and v < mn:
            return f"{param_key}: {v} < min_value {mn}"
        if mx is not None and v > mx:
            return f"{param_key}: {v} > max_value {mx}"
    elif dtype == "bool":
        if not isinstance(value, bool):
            return f"{param_key}: expected bool, got {type(value).__name__}"
    elif dtype == "str":
        allowed = schema.get("allowed_values")
        if allowed and value not in allowed:
            return f"{param_key}: {value!r} not in allowed_values {allowed}"
    return None


# ─────────────────────────────────────────────────────────────────
# Schema discovery (public)
# ─────────────────────────────────────────────────────────────────

@router.get("/schema/all")
async def get_all_schemas():
    """All modules and their configurable parameters."""
    result: Dict[str, List[dict]] = {}
    for entry in ALL_SCHEMAS:
        result.setdefault(entry["module"], []).append(_schema_to_dict(entry))
    return {
        "modules": list(result.keys()),
        "total_params": len(ALL_SCHEMAS),
        "schemas": result,
    }


@router.get("/schema/{module}")
async def get_module_schemas(module: str, request: Request):
    """All configurable parameters for a module, filtered by caller's tier."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")

    tier = getattr(request.state, "license_tier", "starter") or "starter"
    tier_idx_val = _tier_idx(tier)

    entries = get_module_schema(module)
    visible = [
        _schema_to_dict(e) for e in entries
        if _tier_idx(e.get("min_tier", "starter")) <= tier_idx_val
    ]
    return {
        "module": module,
        "tier": tier,
        "param_count": len(visible),
        "params": visible,
    }


@router.get("/schema/{module}/{endpoint}")
async def get_endpoint_schemas(module: str, endpoint: str, request: Request):
    """Parameters for a specific module/endpoint combination."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")

    tier = getattr(request.state, "license_tier", "starter") or "starter"
    tier_idx_val = _tier_idx(tier)

    entries = [
        e for e in get_module_schema(module)
        if e.get("endpoint") == endpoint or e.get("endpoint") is None
    ]
    visible = [
        _schema_to_dict(e) for e in entries
        if _tier_idx(e.get("min_tier", "starter")) <= tier_idx_val
    ]
    return {
        "module": module,
        "endpoint": endpoint,
        "tier": tier,
        "param_count": len(visible),
        "params": visible,
    }


# ─────────────────────────────────────────────────────────────────
# Profile management (JWT)
# ─────────────────────────────────────────────────────────────────

@router.get("/profiles")
async def list_all_profiles(request: Request):
    """All profiles for the authenticated user, grouped by module."""
    user = await _require_jwt(request)
    user_id = user["user_id"]

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            text("""
                SELECT id, module, profile_name, description,
                       is_default, is_shared, endpoint_scope, license_tier,
                       created_at, updated_at
                FROM module_parameter_profiles
                WHERE user_id = :uid
                ORDER BY module, profile_name
            """),
            {"uid": user_id},
        )
        rows = result.fetchall()

    profiles_by_module: Dict[str, List[dict]] = {}
    for row in rows:
        pid, module, name, desc, is_def, is_shared, scope, tier, ca, ua = row
        profiles_by_module.setdefault(module, []).append({
            "id": pid, "module": module, "profile_name": name,
            "description": desc, "is_default": is_def, "is_shared": is_shared,
            "endpoint_scope": scope, "license_tier": tier,
            "created_at": ca.isoformat() if ca else None,
            "updated_at": ua.isoformat() if ua else None,
        })

    return {"profiles": profiles_by_module, "total": len(rows)}


@router.get("/profiles/{module}")
async def list_module_profiles(module: str, request: Request):
    """Profiles for a specific module."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    user = await _require_jwt(request)
    user_id = user["user_id"]

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            text("""
                SELECT id, profile_name, description,
                       is_default, is_shared, endpoint_scope, license_tier,
                       created_at, updated_at
                FROM module_parameter_profiles
                WHERE user_id = :uid AND module = :module
                ORDER BY is_default DESC, profile_name
            """),
            {"uid": user_id, "module": module},
        )
        rows = result.fetchall()

    return {
        "module": module,
        "profiles": [
            {
                "id": r[0], "profile_name": r[1], "description": r[2],
                "is_default": r[3], "is_shared": r[4], "endpoint_scope": r[5],
                "license_tier": r[6],
                "created_at": r[7].isoformat() if r[7] else None,
                "updated_at": r[8].isoformat() if r[8] else None,
            }
            for r in rows
        ],
    }


@router.post("/profiles/{module}", status_code=201)
async def create_profile(module: str, body: ProfileCreateRequest, request: Request):
    """Create a new parameter profile for a module."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    user = await _require_jwt(request)
    user_id = user["user_id"]
    tier = getattr(request.state, "license_tier", "starter") or "starter"

    async with AsyncSessionLocal() as db:
        # Enforce uniqueness
        existing = await db.execute(
            text("""
                SELECT id FROM module_parameter_profiles
                WHERE user_id = :uid AND module = :module AND profile_name = :name
            """),
            {"uid": user_id, "module": module, "name": body.profile_name},
        )
        if existing.fetchone():
            raise HTTPException(
                status_code=409,
                detail=f"Профіль {body.profile_name!r} вже існує для модуля {module!r}",
            )

        # If setting as default, clear existing default
        if body.is_default:
            await db.execute(
                text("""
                    UPDATE module_parameter_profiles
                    SET is_default = FALSE
                    WHERE user_id = :uid AND module = :module
                """),
                {"uid": user_id, "module": module},
            )

        result = await db.execute(
            text("""
                INSERT INTO module_parameter_profiles
                    (user_id, module, profile_name, description,
                     is_default, is_shared, endpoint_scope, license_tier)
                VALUES (:uid, :module, :name, :desc, :is_def, :is_shared, :scope, :tier)
                RETURNING id, created_at
            """),
            {
                "uid": user_id, "module": module,
                "name": body.profile_name, "desc": body.description,
                "is_def": body.is_default, "is_shared": body.is_shared,
                "scope": body.endpoint_scope, "tier": tier,
            },
        )
        row = result.fetchone()
        await db.commit()

    return {
        "id": row[0], "module": module, "profile_name": body.profile_name,
        "is_default": body.is_default, "created_at": row[1].isoformat() if row[1] else None,
    }


@router.get("/profiles/{module}/{profile_id}")
async def get_profile(module: str, profile_id: int, request: Request):
    """Get a profile with all its saved parameter values."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    user = await _require_jwt(request)
    user_id = user["user_id"]

    async with AsyncSessionLocal() as db:
        pr = await db.execute(
            text("""
                SELECT id, profile_name, description, is_default, is_shared,
                       endpoint_scope, license_tier, created_at, updated_at
                FROM module_parameter_profiles
                WHERE id = :pid AND user_id = :uid AND module = :module
            """),
            {"pid": profile_id, "uid": user_id, "module": module},
        )
        row = pr.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Профіль не знайдено")

        vals = await db.execute(
            text("""
                SELECT v.param_key, v.value, v.validation_ok, v.set_at, v.set_by
                FROM module_parameter_values v
                WHERE v.profile_id = :pid
                ORDER BY v.param_key
            """),
            {"pid": profile_id},
        )
        val_rows = vals.fetchall()

    return {
        "id": row[0], "module": module, "profile_name": row[1],
        "description": row[2], "is_default": row[3], "is_shared": row[4],
        "endpoint_scope": row[5], "license_tier": row[6],
        "created_at": row[7].isoformat() if row[7] else None,
        "updated_at": row[8].isoformat() if row[8] else None,
        "values": [
            {
                "param_key": r[0], "value": r[1],
                "validation_ok": r[2],
                "set_at": r[3].isoformat() if r[3] else None,
                "set_by": r[4],
            }
            for r in val_rows
        ],
        "value_count": len(val_rows),
    }


@router.put("/profiles/{module}/{profile_id}")
async def update_profile(
    module: str, profile_id: int, body: ProfileUpdateRequest, request: Request
):
    """Update profile metadata (name, description, shared flag)."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    user = await _require_jwt(request)
    user_id = user["user_id"]

    async with AsyncSessionLocal() as db:
        pr = await db.execute(
            text("SELECT id FROM module_parameter_profiles WHERE id = :pid AND user_id = :uid AND module = :module"),
            {"pid": profile_id, "uid": user_id, "module": module},
        )
        if not pr.fetchone():
            raise HTTPException(status_code=404, detail="Профіль не знайдено")

        updates = {}
        if body.profile_name is not None:
            updates["profile_name"] = body.profile_name.strip()
        if body.description is not None:
            updates["description"] = body.description
        if body.is_shared is not None:
            updates["is_shared"] = body.is_shared

        if updates:
            set_clause = ", ".join(f"{k} = :{k}" for k in updates)
            updates["pid"] = profile_id
            await db.execute(
                text(f"UPDATE module_parameter_profiles SET {set_clause}, updated_at = NOW() WHERE id = :pid"),
                updates,
            )
            await db.commit()

    return {"updated": True, "profile_id": profile_id}


@router.delete("/profiles/{module}/{profile_id}", status_code=204)
async def delete_profile(module: str, profile_id: int, request: Request):
    """Delete a profile and all its values (cascade)."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    user = await _require_jwt(request)
    user_id = user["user_id"]

    async with AsyncSessionLocal() as db:
        pr = await db.execute(
            text("SELECT id FROM module_parameter_profiles WHERE id = :pid AND user_id = :uid AND module = :module"),
            {"pid": profile_id, "uid": user_id, "module": module},
        )
        if not pr.fetchone():
            raise HTTPException(status_code=404, detail="Профіль не знайдено")

        await db.execute(
            text("DELETE FROM module_parameter_profiles WHERE id = :pid"),
            {"pid": profile_id},
        )
        await db.commit()


@router.post("/profiles/{module}/{profile_id}/activate")
async def activate_profile(module: str, profile_id: int, request: Request):
    """Set a profile as the default for this module."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    user = await _require_jwt(request)
    user_id = user["user_id"]

    async with AsyncSessionLocal() as db:
        pr = await db.execute(
            text("SELECT id FROM module_parameter_profiles WHERE id = :pid AND user_id = :uid AND module = :module"),
            {"pid": profile_id, "uid": user_id, "module": module},
        )
        if not pr.fetchone():
            raise HTTPException(status_code=404, detail="Профіль не знайдено")

        await db.execute(
            text("UPDATE module_parameter_profiles SET is_default = FALSE WHERE user_id = :uid AND module = :module"),
            {"uid": user_id, "module": module},
        )
        await db.execute(
            text("UPDATE module_parameter_profiles SET is_default = TRUE, updated_at = NOW() WHERE id = :pid"),
            {"pid": profile_id},
        )
        await db.commit()

    return {"activated": True, "profile_id": profile_id, "module": module}


@router.put("/profiles/{module}/{profile_id}/values")
async def set_profile_values(
    module: str, profile_id: int, body: ProfileValuesRequest, request: Request
):
    """
    Set (upsert) parameter values in a profile.

    Values are validated against the schema (type, bounds, allowed_values).
    Fixed constants are rejected. Tier access is enforced.
    """
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    user = await _require_jwt(request)
    user_id = user["user_id"]
    tier = getattr(request.state, "license_tier", "starter") or "starter"
    tier_idx_val = _tier_idx(tier)

    errors: List[str] = []
    valid_entries = []

    for param_key, value in body.values.items():
        schema = SCHEMA_BY_KEY.get(param_key)
        if not schema:
            errors.append(f"Unknown param_key: {param_key!r}")
            continue
        if schema["module"] != module:
            errors.append(f"{param_key!r} belongs to module {schema['module']!r}, not {module!r}")
            continue
        if _tier_idx(schema.get("min_tier", "starter")) > tier_idx_val:
            errors.append(f"{param_key!r} requires tier {schema['min_tier']!r} (current: {tier!r})")
            continue
        err = _validate_single_value(param_key, value)
        if err:
            errors.append(err)
            continue
        valid_entries.append((param_key, value, schema))

    if errors:
        raise HTTPException(status_code=422, detail={"validation_errors": errors})

    async with AsyncSessionLocal() as db:
        pr = await db.execute(
            text("SELECT id FROM module_parameter_profiles WHERE id = :pid AND user_id = :uid AND module = :module"),
            {"pid": profile_id, "uid": user_id, "module": module},
        )
        if not pr.fetchone():
            raise HTTPException(status_code=404, detail="Профіль не знайдено")

        for param_key, value, schema in valid_entries:
            schema_row = await db.execute(
                text("SELECT id FROM module_parameter_schemas WHERE param_key = :k"),
                {"k": param_key},
            )
            schema_id_row = schema_row.fetchone()
            if not schema_id_row:
                continue
            schema_db_id = schema_id_row[0]

            await db.execute(
                text("""
                    INSERT INTO module_parameter_values
                        (profile_id, schema_id, param_key, value, validation_ok, set_by)
                    VALUES
                        (:pid, :sid, :key, CAST(:val AS jsonb), TRUE, :by)
                    ON CONFLICT (profile_id, param_key)
                    DO UPDATE SET
                        value = CAST(EXCLUDED.value AS jsonb),
                        validation_ok = TRUE,
                        set_at = NOW(),
                        set_by = EXCLUDED.set_by
                """),
                {
                    "pid": profile_id,
                    "sid": schema_db_id,
                    "key": param_key,
                    "val": __import__("json").dumps(value),
                    "by": user.get("email") or user.get("username"),
                },
            )

        await db.execute(
            text("UPDATE module_parameter_profiles SET updated_at = NOW() WHERE id = :pid"),
            {"pid": profile_id},
        )
        await db.commit()

    return {
        "profile_id": profile_id,
        "saved": len(valid_entries),
        "param_keys": [e[0] for e in valid_entries],
    }


# ─────────────────────────────────────────────────────────────────
# Platform defaults (admin)
# ─────────────────────────────────────────────────────────────────

@router.get("/platform-defaults/{module}")
async def get_platform_defaults(module: str, request: Request):
    """Current platform-level defaults for a module (admin view includes all)."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            text("""
                SELECT d.param_key, d.value, d.changed_by, d.changed_at
                FROM module_parameter_defaults d
                JOIN module_parameter_schemas s ON s.id = d.schema_id
                WHERE s.module = :module
                ORDER BY d.param_key
            """),
            {"module": module},
        )
        rows = result.fetchall()

    schema_defaults = {e["param_key"]: e["default_value"] for e in get_module_schema(module)}

    return {
        "module": module,
        "platform_overrides": [
            {
                "param_key": r[0], "value": r[1],
                "schema_default": schema_defaults.get(r[0]),
                "changed_by": r[2],
                "changed_at": r[3].isoformat() if r[3] else None,
            }
            for r in rows
        ],
        "override_count": len(rows),
    }


@router.put("/platform-defaults/{module}")
async def update_platform_defaults(
    module: str, body: PlatformDefaultsUpdateRequest, request: Request
):
    """Update platform defaults for a module (admin only)."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    admin = await _require_admin(request)
    admin_email = admin.get("email") or admin.get("username") or "admin"

    errors: List[str] = []
    valid_entries = []

    for param_key, value in body.values.items():
        schema = SCHEMA_BY_KEY.get(param_key)
        if not schema:
            errors.append(f"Unknown param_key: {param_key!r}")
            continue
        if schema["module"] != module:
            errors.append(f"{param_key!r} belongs to module {schema['module']!r}")
            continue
        if schema.get("is_fixed"):
            errors.append(f"{param_key!r} is a fixed constant — admin cannot override")
            continue
        err = _validate_single_value(param_key, value)
        if err:
            errors.append(err)
            continue
        valid_entries.append((param_key, value, schema))

    if errors:
        raise HTTPException(status_code=422, detail={"validation_errors": errors})

    import json as _json

    async with AsyncSessionLocal() as db:
        for param_key, value, schema in valid_entries:
            schema_row = await db.execute(
                text("SELECT id FROM module_parameter_schemas WHERE param_key = :k"),
                {"k": param_key},
            )
            schema_id_row = schema_row.fetchone()
            if not schema_id_row:
                continue
            schema_db_id = schema_id_row[0]

            await db.execute(
                text("""
                    INSERT INTO module_parameter_defaults
                        (schema_id, param_key, value, changed_by)
                    VALUES
                        (:sid, :key, CAST(:val AS jsonb), :by)
                    ON CONFLICT (param_key)
                    DO UPDATE SET
                        value = CAST(EXCLUDED.value AS jsonb),
                        changed_by = EXCLUDED.changed_by,
                        changed_at = NOW()
                """),
                {
                    "sid": schema_db_id,
                    "key": param_key,
                    "val": _json.dumps(value),
                    "by": admin_email,
                },
            )
        await db.commit()

    invalidate_platform_defaults_cache(module)

    return {
        "module": module,
        "updated": len(valid_entries),
        "param_keys": [e[0] for e in valid_entries],
    }


@router.post("/platform-defaults/{module}/reset")
async def reset_platform_defaults(module: str, request: Request):
    """Remove all platform overrides for a module — revert to schema defaults."""
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    await _require_admin(request)

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            text("""
                DELETE FROM module_parameter_defaults
                WHERE param_key IN (
                    SELECT param_key FROM module_parameter_schemas WHERE module = :module
                )
            """),
            {"module": module},
        )
        await db.commit()
        deleted = result.rowcount

    invalidate_platform_defaults_cache(module)

    return {"module": module, "reset": True, "removed_overrides": deleted}


# ─────────────────────────────────────────────────────────────────
# Validation (JWT)
# ─────────────────────────────────────────────────────────────────

@router.post("/validate/{module}")
async def validate_params(module: str, body: ValidationRequest, request: Request):
    """
    Validate a set of parameter key/value pairs against the schema.
    Returns per-key validation results.
    """
    if module not in _VALID_MODULES:
        raise HTTPException(status_code=404, detail=f"Модуль {module!r} не знайдено")
    await _require_jwt(request)
    tier = getattr(request.state, "license_tier", "starter") or "starter"
    tier_idx_val = _tier_idx(tier)

    results = {}
    all_valid = True

    for param_key, value in body.values.items():
        schema = SCHEMA_BY_KEY.get(param_key)
        if not schema:
            results[param_key] = {"valid": False, "error": f"Unknown param_key: {param_key!r}"}
            all_valid = False
            continue
        if schema["module"] != module:
            results[param_key] = {
                "valid": False,
                "error": f"param_key belongs to module {schema['module']!r}",
            }
            all_valid = False
            continue
        if _tier_idx(schema.get("min_tier", "starter")) > tier_idx_val:
            results[param_key] = {
                "valid": False,
                "error": f"Requires tier {schema['min_tier']!r} (current: {tier!r})",
            }
            all_valid = False
            continue
        err = _validate_single_value(param_key, value)
        if err:
            results[param_key] = {"valid": False, "error": err}
            all_valid = False
        else:
            results[param_key] = {
                "valid": True,
                "value": value,
                "schema_default": schema["default_value"],
                "unit": schema.get("unit"),
            }

    return {
        "module": module,
        "all_valid": all_valid,
        "results": results,
        "validated_count": len(results),
        "error_count": sum(1 for r in results.values() if not r["valid"]),
    }
