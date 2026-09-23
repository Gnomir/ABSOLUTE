"""A.B.S.O.L.U.T.E. — Client-side error reporting (K-227, 02.09.2026)

Partner's request: a global JS error catcher in medicine-portal shows a
"натисни тут" popup the moment a script errors out, letting the user
report it immediately with real diagnostic context (browser, page,
stack trace) -- this catches exactly the non-obvious bugs a generic bug
tracker misses (wrong browser, a missing extension, an environment
quirk the user can describe but a server-side log can't see).

Deliberately honest scope: this is a real, durable report queue an
admin reviews (GET /support/error-reports, surfaced in
/admin/monitoring), NOT a live "AI fixes it in the same minute"
pipeline -- no such auto-patch mechanism exists anywhere in this
codebase, and building one that mutates production code from an
anonymous browser report would be unsafe. The modal's OTHER button
reuses K-226's /assistant?q= deep-link so the user can immediately ask
the AI Lab Assistant about the error in the same session -- a real,
already-working capability, not a new promise.

Endpoints:
  POST /support/error-report   — submit a report (JWT required — this
    widget only mounts inside the auth-gated (dashboard) layout).
  GET  /support/error-reports  — list recent reports (JWT + admin role).
"""
from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.db.database import get_db
from api.db.models import ClientErrorReport
from api.middleware.jwt_auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()


class ErrorReportRequest(BaseModel):
    page_url: str = Field(..., max_length=500)
    error_message: str = Field(..., max_length=2000)
    error_stack: Optional[str] = Field(None, max_length=8000)
    user_agent: Optional[str] = Field(None, max_length=500)
    viewport: Optional[str] = Field(None, max_length=32)
    user_note: Optional[str] = Field(None, max_length=2000)


class ErrorReportResponse(BaseModel):
    received: bool
    report_id: int


class ErrorReportListItem(BaseModel):
    id: int
    user_id: str
    page_url: Optional[str]
    error_message: str
    error_stack: Optional[str]
    user_agent: Optional[str]
    viewport: Optional[str]
    user_note: Optional[str]
    status: str
    created_at: str


@router.post(
    "/support/error-report",
    response_model=ErrorReportResponse,
    summary="Submit a browser-side JS error report",
)
async def submit_error_report(
    body: ErrorReportRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ErrorReportResponse:
    """Called by the global error-catcher widget (medicine-portal
    (dashboard) layout) when window.onerror / unhandledrejection fires
    and the user opts to report it. Truncated to Pydantic field limits
    above -- a runaway stack trace can't blow out storage.

    K-227 live-testing this very endpoint found current_user["user_id"]
    is a systemic KeyError trap: the JWT payload (jwt_auth.py's
    generate_access_token) only ever carries "sub" for a real browser
    login -- "user_id" is never set unless a caller explicitly passes
    extra_claims={"user_id": ...}, which nothing in this codebase does.
    developer.py already has the correct fallback; aqoe_certified.py /
    aqoe_marketplace.py had the same hard KeyError bug fixed alongside
    this file (same session, same root cause)."""
    user_id = current_user.get("user_id") or current_user["sub"]

    report = ClientErrorReport(
        user_id=user_id,
        page_url=body.page_url,
        error_message=body.error_message,
        error_stack=body.error_stack,
        user_agent=body.user_agent,
        viewport=body.viewport,
        user_note=body.user_note,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)

    logger.warning(
        "Client error report #%s from user=%s page=%s: %s",
        report.id, user_id, body.page_url, body.error_message[:200],
    )

    return ErrorReportResponse(received=True, report_id=report.id)


@router.get(
    "/support/error-reports",
    response_model=List[ErrorReportListItem],
    summary="List recent client error reports (admin only)",
)
async def list_error_reports(
    limit: int = Query(default=50, ge=1, le=500),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ErrorReportListItem]:
    """Admin-only — same role check pattern as every other admin-gated
    route in this codebase (current_user.get("role") != "admin" -> 403)."""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Потрібен доступ адміністратора")

    stmt = select(ClientErrorReport).order_by(ClientErrorReport.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(ClientErrorReport.status == status_filter)

    result = await db.execute(stmt)
    rows = result.scalars().all()

    return [
        ErrorReportListItem(
            id=r.id,
            user_id=r.user_id,
            page_url=r.page_url,
            error_message=r.error_message,
            error_stack=r.error_stack,
            user_agent=r.user_agent,
            viewport=r.viewport,
            user_note=r.user_note,
            status=r.status,
            created_at=r.created_at.isoformat() if r.created_at else "",
        )
        for r in rows
    ]


class ErrorReportStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(new|reviewed|resolved)$")


@router.patch(
    "/support/error-reports/{report_id}",
    response_model=ErrorReportListItem,
    summary="Update a report's status (admin only)",
)
async def update_error_report_status(
    report_id: int,
    body: ErrorReportStatusUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ErrorReportListItem:
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Потрібен доступ адміністратора")

    result = await db.execute(select(ClientErrorReport).where(ClientErrorReport.id == report_id))
    report = result.scalar_one_or_none()
    if report is None:
        raise HTTPException(status_code=404, detail="Звіт не знайдено")

    report.status = body.status
    await db.commit()
    await db.refresh(report)

    return ErrorReportListItem(
        id=report.id,
        user_id=report.user_id,
        page_url=report.page_url,
        error_message=report.error_message,
        error_stack=report.error_stack,
        user_agent=report.user_agent,
        viewport=report.viewport,
        user_note=report.user_note,
        status=report.status,
        created_at=report.created_at.isoformat() if report.created_at else "",
    )
