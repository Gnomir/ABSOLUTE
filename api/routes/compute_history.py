# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. — Compute History API
========================================
Stores and retrieves computation results for all industry modules.

Endpoints:
  GET    /history/{module}          — list results for a module
  POST   /history/{module}          — save a new result
  DELETE /history/item/{item_id}    — delete a record
  PATCH  /history/item/{item_id}/star — toggle starred
  GET    /history/summary           — per-module stats for current user
  GET    /history/summary/by-operation — per-operation stats for current user

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import uuid
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, delete, update, func as sa_func, Integer, cast

from api.db.failover import get_resilient_session
from api.db.models import ModuleResult
from api.utils.org_manager import resolve_account_id

logger = logging.getLogger(__name__)
router = APIRouter()

# ---------------------------------------------------------------------------
# Valid module names (guard against arbitrary table-name injection)
# ---------------------------------------------------------------------------
_VALID_MODULES = frozenset({
    "pharma", "finance", "logistics", "government", "defense", "chemistry",
    "energy", "military", "sovereign", "coalition", "optimize", "synergy",
    "uit", "ai_pipeline", "pharma_discovery", "energy_grid", "compliance",
    # BUG FIX (сесія 238): api/routes/pharma_chem.py has always written
    # ModuleResult rows with module="pharma_chem" — missing here meant
    # GET /history/pharma_chem 422'd unconditionally, so anything saved
    # under that module could never be read back (though it did still show
    # up, un-clickable, in the /history/summary aggregate since that query
    # has no module allowlist).
    "pharma_chem",
    # K-323/K-324 (19.09.2026, audit/findings/K.md): api/routes/
    # genomics_pipeline.py never persisted at all until K-324 wired
    # _persist_genomics_history() into its 4 endpoints -- same bug class
    # as pharma_chem above (module="genomics" rows would otherwise write
    # fine but GET /history/genomics would 422).
    "genomics",
})

# Modules that actually belong to the medicine/pharma portal's own tools.
# GET /summary/by-operation below backs a кабінет dashboard widget that is
# medicine-portal-only (CLAUDE.md: this repo's active scope is medicine/
# pharma — logistics/finance/government/defense are legacy, off-limits to
# touch or blend into medicine UI). "pharma"/"pharma_chem"/"chemistry"
# cover every real medicine write path found live 2026-09-19 (K-312);
# "pharma_discovery" is included defensively even though no current
# write path uses that literal module string (discovery runs persist
# under module="pharma" via _persist_pharma_history).
# K-324 (19.09.2026, audit/findings/K.md K-323): "genomics" added --
# genomics_pipeline.py's 4 tools (codon optimization, RNA folding, CRISPR
# guide design, sequence analysis) are as much a real medicine-portal tool
# as chemistry/pharma; they simply never wrote history at all before this.
_PHARMA_HISTORY_MODULES = frozenset({"pharma", "pharma_chem", "chemistry", "pharma_discovery", "genomics"})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_user_id(request: Request) -> str:
    """Resolve the real account id for this request (personal JWT user, or
    org:{id} when a verified X-Organization-Id context is active).

    2026-08-03 fix: this used to check request.state.jwt_payload, which
    jwt_auth.py never sets — every call silently fell through to
    X-License-Key or the literal string "anonymous", so history was never
    actually scoped per real user (same bug class as
    pharma_library.py::_get_user_id, fixed earlier this session). Personal
    history only makes sense for a real identified caller, so — unlike
    write-side persistence helpers elsewhere, which stay best-effort — this
    now raises 401 via resolve_account_id() when there's no valid JWT.
    """
    return await resolve_account_id(request)


def _result_summary(result: Optional[Dict]) -> Optional[Dict]:
    """Return the first 3 keys of a result dict as a lightweight summary."""
    if not result or not isinstance(result, dict):
        return None
    keys = list(result.keys())[:3]
    return {k: result[k] for k in keys}


def _serialize_row(row: ModuleResult) -> Dict[str, Any]:
    """Convert a ModuleResult ORM row to a JSON-safe dict."""
    created_iso = None
    if row.created_at is not None:
        if isinstance(row.created_at, datetime):
            # Ensure timezone-aware ISO format
            if row.created_at.tzinfo is None:
                created_iso = row.created_at.replace(tzinfo=timezone.utc).isoformat()
            else:
                created_iso = row.created_at.isoformat()
        else:
            created_iso = str(row.created_at)

    return {
        "id": str(row.id),
        "module": row.module,
        "operation": row.operation,
        "label": row.label,
        "amplitude": row.amplitude,
        "certainty": row.certainty,
        "engine": row.engine,
        "qubits": row.qubits,
        "compute_ms": row.compute_ms,
        "verified": row.verified,
        "cert_id": row.cert_id,
        "starred": row.starred,
        "created_at": created_iso,
        "result_summary": _result_summary(row.result),
    }


# ---------------------------------------------------------------------------
# Pydantic models (Pydantic V2)
# ---------------------------------------------------------------------------

class SaveResultRequest(BaseModel):
    """Request body for POST /history/{module}."""
    operation: str = Field(..., min_length=1, max_length=100)
    label: Optional[str] = Field(None, max_length=255)
    params: Optional[Dict[str, Any]] = None
    result: Optional[Dict[str, Any]] = None
    amplitude: Optional[float] = None
    certainty: Optional[float] = None
    engine: Optional[str] = Field(None, max_length=50)
    qubits: Optional[int] = Field(None, ge=1)
    compute_ms: Optional[float] = None
    verified: bool = False
    cert_id: Optional[str] = Field(None, max_length=255)

    @field_validator("amplitude", "certainty")
    @classmethod
    def clamp_probability(cls, v: Optional[float]) -> Optional[float]:
        if v is None:
            return v
        return max(0.0, min(1.0, v))

    @field_validator("compute_ms")
    @classmethod
    def non_negative_ms(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v < 0:
            return 0.0
        return v


class SaveResultResponse(BaseModel):
    id: str
    module: str
    operation: str
    label: Optional[str]
    created_at: Optional[str]
    message: str = "Result saved"


class HistoryItem(BaseModel):
    id: str
    module: str
    operation: str
    label: Optional[str]
    amplitude: Optional[float]
    certainty: Optional[float]
    engine: Optional[str]
    qubits: Optional[int]
    compute_ms: Optional[float]
    verified: bool
    cert_id: Optional[str]
    starred: bool
    created_at: Optional[str]
    result_summary: Optional[Dict[str, Any]]


class ModuleSummary(BaseModel):
    module: str
    total: int
    verified: int
    starred: int
    last_computed_at: Optional[str]


class OperationSummary(BaseModel):
    module: str
    operation: str
    total: int
    verified: int
    last_computed_at: Optional[str]


def _iso_utc(ts: Any) -> Optional[str]:
    """Normalize a DB timestamp (naive or aware, or already-a-string) to
    an ISO-8601 UTC string, or None. Shared by every /summary* endpoint
    below so a future DB-driver timestamp quirk only needs fixing once."""
    if ts is None:
        return None
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            return ts.replace(tzinfo=timezone.utc).isoformat()
        return ts.isoformat()
    return str(ts)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/summary", response_model=List[ModuleSummary])
async def get_history_summary(request: Request):
    """
    Return per-module computation statistics for the current user.

    Aggregates: total count, verified count, starred count,
    most recent computation timestamp — grouped by module.
    """
    user_id = await _get_user_id(request)

    try:
        async with get_resilient_session() as session:
            stmt = (
                select(
                    ModuleResult.module,
                    sa_func.count(ModuleResult.id).label("total"),
                    sa_func.sum(cast(ModuleResult.verified, Integer)).label("verified"),
                    sa_func.sum(cast(ModuleResult.starred, Integer)).label("starred"),
                    sa_func.max(ModuleResult.created_at).label("last_computed_at"),
                )
                .where(ModuleResult.user_id == user_id)
                .group_by(ModuleResult.module)
                .order_by(sa_func.max(ModuleResult.created_at).desc())
            )
            rows = (await session.execute(stmt)).all()

        return [
            ModuleSummary(
                module=row.module,
                total=row.total or 0,
                verified=int(row.verified or 0),
                starred=int(row.starred or 0),
                last_computed_at=_iso_utc(row.last_computed_at),
            )
            for row in rows
        ]

    except Exception as exc:
        logger.error("history_summary error user=%s: %s", user_id, exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося отримати зведення історії")


@router.get("/summary/by-operation", response_model=List[OperationSummary])
async def get_history_summary_by_operation(request: Request):
    """
    Real per-operation breakdown across all the user's modules.

    Motivation (2026-09-19, кабінет redesign): the dashboard used to show
    a static "what we do" info block (4 generic feature descriptions,
    zero real numbers) instead of actual usage — most of the platform's
    distinct tools (screening, ADMET, protein folding, VQE, discovery,
    cascade screening, chemistry lookup/compare/reaction...) all persist
    under the SAME module="pharma"/"pharma_chem" bucket, distinguished
    only by `operation` — so the existing module-level /summary above
    can't tell them apart. Same aggregation pattern, one extra GROUP BY
    column.

    Scoped to _PHARMA_HISTORY_MODULES only (unlike /summary above, which
    has no module filter at all): this same `module_results` table also
    serves logistics/finance/government/defense, out of this repo's
    active scope — a live check while building this endpoint found the
    test account's history genuinely includes a module="finance" "fraud"
    row, which a medicine-portal dashboard must never surface.
    """
    user_id = await _get_user_id(request)

    try:
        async with get_resilient_session() as session:
            stmt = (
                select(
                    ModuleResult.module,
                    ModuleResult.operation,
                    sa_func.count(ModuleResult.id).label("total"),
                    sa_func.sum(cast(ModuleResult.verified, Integer)).label("verified"),
                    sa_func.max(ModuleResult.created_at).label("last_computed_at"),
                )
                .where(
                    ModuleResult.user_id == user_id,
                    ModuleResult.module.in_(_PHARMA_HISTORY_MODULES),
                )
                .group_by(ModuleResult.module, ModuleResult.operation)
                .order_by(sa_func.count(ModuleResult.id).desc())
            )
            rows = (await session.execute(stmt)).all()

        return [
            OperationSummary(
                module=row.module,
                operation=row.operation,
                total=row.total or 0,
                verified=int(row.verified or 0),
                last_computed_at=_iso_utc(row.last_computed_at),
            )
            for row in rows
        ]

    except Exception as exc:
        logger.error("history_summary_by_operation error user=%s: %s", user_id, exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Не вдалося отримати зведення операції")


@router.get("/{module}", response_model=List[HistoryItem])
async def list_module_history(
    module: str,
    request: Request,
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    starred_only: bool = Query(False),
    operations: Optional[str] = Query(
        None,
        description=(
            "Comma-separated operation values to filter by (K-313: lets "
            "the кабінет's per-tool usage widget deep-link a scientist "
            "straight to the real underlying records for a count, e.g. "
            "?operations=vqe,vqe_compute for a grouped 'VQE' tile)."
        ),
    ),
):
    """
    Return a list of computation results for a specific module.

    Sorted newest-first. Supports pagination, starred filter, and an
    optional operation allowlist.
    """
    if module not in _VALID_MODULES:
        raise HTTPException(
            status_code=422,
            detail=f"Невідомий модуль '{module}'. Допустимі: {sorted(_VALID_MODULES)}",
        )

    user_id = await _get_user_id(request)

    try:
        async with get_resilient_session() as session:
            stmt = (
                select(ModuleResult)
                .where(
                    ModuleResult.user_id == user_id,
                    ModuleResult.module == module,
                )
                .order_by(ModuleResult.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
            if starred_only:
                stmt = stmt.where(ModuleResult.starred == True)  # noqa: E712
            if operations:
                op_list = [op.strip() for op in operations.split(",") if op.strip()]
                if op_list:
                    stmt = stmt.where(ModuleResult.operation.in_(op_list))

            rows = (await session.execute(stmt)).scalars().all()

        return [HistoryItem(**_serialize_row(r)) for r in rows]

    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "list_history error user=%s module=%s: %s", user_id, module, exc, exc_info=True
        )
        raise HTTPException(status_code=500, detail="Не вдалося отримати історію")


@router.post("/{module}", response_model=SaveResultResponse, status_code=201)
async def save_module_result(
    module: str,
    body: SaveResultRequest,
    request: Request,
):
    """
    Save a computation result for the given module.

    Called by industry module endpoints (or the frontend) immediately
    after a successful computation. Returns the generated record ID.
    """
    if module not in _VALID_MODULES:
        raise HTTPException(
            status_code=422,
            detail=f"Невідомий модуль '{module}'. Допустимі: {sorted(_VALID_MODULES)}",
        )

    user_id = await _get_user_id(request)
    record_id = uuid.uuid4()
    now = datetime.now(tz=timezone.utc)

    row = ModuleResult(
        id=record_id,
        user_id=user_id,
        module=module,
        operation=body.operation,
        label=body.label,
        params=body.params,
        result=body.result,
        amplitude=body.amplitude,
        certainty=body.certainty,
        engine=body.engine,
        qubits=body.qubits,
        compute_ms=body.compute_ms,
        verified=body.verified,
        cert_id=body.cert_id,
        starred=False,
        created_at=now,
    )

    try:
        async with get_resilient_session() as session:
            session.add(row)
            await session.commit()

        logger.info(
            "history_saved user=%s module=%s op=%s id=%s",
            user_id, module, body.operation, record_id,
        )

        return SaveResultResponse(
            id=str(record_id),
            module=module,
            operation=body.operation,
            label=body.label,
            created_at=now.isoformat(),
        )

    except Exception as exc:
        logger.error(
            "save_history error user=%s module=%s: %s", user_id, module, exc, exc_info=True
        )
        raise HTTPException(status_code=500, detail="Не вдалося зберегти результат")


@router.delete("/item/{item_id}", status_code=204)
async def delete_history_item(
    item_id: str,
    request: Request,
):
    """
    Delete a specific history record.

    Only the owner of the record can delete it (enforced by user_id filter).
    Returns 404 if the record doesn't exist or belongs to another user.
    """
    user_id = await _get_user_id(request)

    try:
        record_uuid = uuid.UUID(item_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Недійсний формат item_id (має бути UUID)")

    try:
        async with get_resilient_session() as session:
            stmt = (
                delete(ModuleResult)
                .where(
                    ModuleResult.id == record_uuid,
                    ModuleResult.user_id == user_id,
                )
                .returning(ModuleResult.id)
            )
            result = await session.execute(stmt)
            deleted = result.fetchone()
            await session.commit()

        if deleted is None:
            raise HTTPException(status_code=404, detail="Запис не знайдено або доступ заборонено")

        logger.info("history_deleted user=%s id=%s", user_id, item_id)
        # 204 No Content — no body returned

    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "delete_history error user=%s id=%s: %s", user_id, item_id, exc, exc_info=True
        )
        raise HTTPException(status_code=500, detail="Не вдалося видалити запис")


@router.patch("/item/{item_id}/star", response_model=Dict[str, Any])
async def toggle_star(
    item_id: str,
    request: Request,
):
    """
    Toggle the starred flag on a history record.

    Returns the new starred state. Only the record owner can star/unstar.
    """
    user_id = await _get_user_id(request)

    try:
        record_uuid = uuid.UUID(item_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Недійсний формат item_id (має бути UUID)")

    try:
        async with get_resilient_session() as session:
            # Fetch current value
            stmt = select(ModuleResult).where(
                ModuleResult.id == record_uuid,
                ModuleResult.user_id == user_id,
            )
            row = (await session.execute(stmt)).scalars().first()

            if row is None:
                raise HTTPException(status_code=404, detail="Запис не знайдено або доступ заборонено")

            new_starred = not bool(row.starred)
            row.starred = new_starred
            await session.commit()

        logger.info("history_star user=%s id=%s starred=%s", user_id, item_id, new_starred)
        return {"id": item_id, "starred": new_starred}

    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "star_history error user=%s id=%s: %s", user_id, item_id, exc, exc_info=True
        )
        raise HTTPException(status_code=500, detail="Не вдалося перемкнути позначку")
