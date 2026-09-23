"""
User Preferences API — theme, language, notification settings.

Auth: Bearer JWT (identifies the user via email).

Endpoints:
  GET /preferences — current preferences (defaults if never saved)
  PUT /preferences — partial update (only provided fields are changed)
"""

import logging
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)
router = APIRouter()

_VALID_THEMES = frozenset({"light", "dark", "system"})

_DEFAULTS = {
    "theme": "system",
    "language": "en",
    "email_notifications": True,
    "job_completion_alerts": True,
    "security_alerts": True,
    "billing_notifications": True,
    "ui_settings": None,
}


# ── Pydantic models ───────────────────────────────────────────────────────────

class PreferencesUpdate(BaseModel):
    theme: Optional[str] = None
    language: Optional[str] = Field(None, max_length=10)
    email_notifications: Optional[bool] = None
    job_completion_alerts: Optional[bool] = None
    security_alerts: Optional[bool] = None
    billing_notifications: Optional[bool] = None
    ui_settings: Optional[dict[str, Any]] = None

    @field_validator("theme")
    @classmethod
    def validate_theme(cls, v):
        if v is not None and v not in _VALID_THEMES:
            raise ValueError(f"theme має бути одним з {sorted(_VALID_THEMES)}")
        return v


# ── Helpers ────────────────────────────────────────────────────────────────────

async def _require_jwt(request: Request):
    """Raise 401 if no valid JWT."""
    try:
        from api.middleware.jwt_auth import get_current_user_from_request
        return await get_current_user_from_request(request)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))


async def _resolve_user_pk(session, email: str) -> int:
    """Resolve the integer users.id for a JWT-verified email."""
    from sqlalchemy import text
    row = (await session.execute(
        text("SELECT id FROM users WHERE email = :email"),
        {"email": email},
    )).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Користувача не знайдено")
    return row.id


def _to_dict(row) -> dict:
    if row is None:
        return dict(_DEFAULTS)
    return {
        "theme": row.theme,
        "language": row.language,
        "email_notifications": row.email_notifications,
        "job_completion_alerts": row.job_completion_alerts,
        "security_alerts": row.security_alerts,
        "billing_notifications": row.billing_notifications,
        "ui_settings": row.ui_settings,
    }


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/preferences", summary="Get current user preferences")
async def get_preferences(request: Request):
    from api.db.database import AsyncSessionLocal
    from api.db.models import UserPreferences
    from sqlalchemy import select

    user = await _require_jwt(request)
    email = user.get("user_id", user.get("sub", ""))

    async with AsyncSessionLocal() as session:
        user_pk = await _resolve_user_pk(session, email)
        result = await session.execute(
            select(UserPreferences).where(UserPreferences.user_id == user_pk)
        )
        row = result.scalar_one_or_none()
        return _to_dict(row)


@router.put("/preferences", summary="Update current user preferences")
async def update_preferences(body: PreferencesUpdate, request: Request):
    from api.db.database import AsyncSessionLocal
    from api.db.models import UserPreferences
    from sqlalchemy import select

    user = await _require_jwt(request)
    email = user.get("user_id", user.get("sub", ""))
    updates = body.model_dump(exclude_unset=True)

    async with AsyncSessionLocal() as session:
        user_pk = await _resolve_user_pk(session, email)
        result = await session.execute(
            select(UserPreferences).where(UserPreferences.user_id == user_pk)
        )
        row = result.scalar_one_or_none()

        if row is None:
            row = UserPreferences(user_id=user_pk, **{
                k: v for k, v in {**_DEFAULTS, **updates}.items()
            })
            session.add(row)
        else:
            for k, v in updates.items():
                setattr(row, k, v)

        try:
            await session.commit()
        except Exception as e:
            logger.error("preferences update failed: %s", e)
            raise HTTPException(status_code=500, detail="Не вдалося оновити налаштування")

        await session.refresh(row)
        return _to_dict(row)
