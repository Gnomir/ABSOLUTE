"""
A.B.S.O.L.U.T.E. SDK Telemetry API

Endpoints called by the client-side SDK installed on customer servers.
This is machine-to-machine communication — no JWT required, only X-License-Key.

  POST /api/v1/sdk/heartbeat  — License validation + version check
  POST /api/v1/sdk/report     — Batch computation event reporting
  POST /api/v1/sdk/error      — Error reporting from client server

Design:
  Clients install A.B.S.O.L.U.T.E. on their own infrastructure.
  Their SDK periodically calls these endpoints to:
    1. Confirm the license is still valid (heartbeat)
    2. Send computation stats visible in the client dashboard
    3. Report errors for support diagnostics

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import asyncio
import logging
import os
import sqlite3
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()

LATEST_SDK_VERSION = os.getenv("LATEST_SDK_VERSION", "1.0.0")


# ── DB helpers ────────────────────────────────────────────────────────────────

def _license_db_path() -> str:
    return os.path.join(os.environ.get("DATA_DIR", "data"), "license_server.db")


def _get_license_row(license_key: str) -> Optional[sqlite3.Row]:
    db_path = _license_db_path()
    if not os.path.exists(db_path):
        return None
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM licenses WHERE license_key = ? AND status = 'active'",
            (license_key,)
        ).fetchone()
        conn.close()
        return row
    except Exception as e:
        logger.warning(f"License DB read error: {e}")
        return None


def _log_sdk_event(
    license_key: str,
    event_type: str,
    detail: str,
    ip_address: str,
    response_time_ms: float = 0.0,
) -> None:
    """Write event to validation_logs for dashboard visibility."""
    db_path = _license_db_path()
    if not os.path.exists(db_path):
        return
    try:
        conn = sqlite3.connect(db_path)
        row = conn.execute(
            "SELECT id FROM licenses WHERE license_key = ?",
            (license_key,)
        ).fetchone()
        if row:
            conn.execute(
                """
                INSERT INTO validation_logs
                    (license_id, validation_timestamp, ip_address,
                     validation_result, response_time_ms)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    row["id"] if hasattr(row, "__getitem__") else row[0],
                    datetime.now(timezone.utc).isoformat(),
                    ip_address,
                    f"{event_type}:{detail[:80]}",
                    response_time_ms,
                )
            )
            conn.commit()
        conn.close()
    except Exception as e:
        logger.debug(f"Could not write SDK event to log: {e}")


def _write_sdk_usage(
    license_key: str,
    engine: str,
    qubits: int,
    duration_ms: float,
) -> None:
    """Write computation event to usage_logs via async repo (best-effort)."""
    try:
        from api.db.async_repo import AsyncRepository


        async def _write():
            repo = AsyncRepository()
            # Map license_key to customer_id via licenses table
            await repo.log_usage(
                customer_id=license_key,
                endpoint=f"sdk/{engine}",
                qubit_count=qubits,
                computation_time=duration_ms / 1000.0,
            )

        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.ensure_future(_write())
        else:
            loop.run_until_complete(_write())
    except Exception:
        pass  # Usage log is best-effort, never block the SDK


# ── Request / Response models ─────────────────────────────────────────────────

class HeartbeatRequest(BaseModel):
    sdk_version: str = Field(..., description="Installed SDK version, e.g. '1.0.0'")
    server_fingerprint: Optional[str] = Field(
        None, description="SHA-256 of CPU+RAM+OS — used for server binding"
    )
    uptime_seconds: Optional[int] = Field(None, ge=0)


class HeartbeatResponse(BaseModel):
    valid: bool
    tier: Optional[str]
    expires_at: Optional[str]
    latest_sdk_version: str
    update_available: bool
    server_bound: bool
    message: str


class ComputationEvent(BaseModel):
    engine: str = Field(..., description="rust_native | wasm_log_tensor | wasm_unlimited | python")
    qubits: int = Field(..., ge=1)
    batch_size: int = Field(1, ge=1)
    duration_ms: float = Field(..., ge=0)
    ops_per_sec: Optional[float] = Field(None, ge=0)
    module: Optional[str] = Field(None, description="logistics | finance | defense | pharma | government")
    success: bool = True
    error_message: Optional[str] = None


class ReportRequest(BaseModel):
    events: List[ComputationEvent] = Field(..., min_length=1, max_length=1000)


class ErrorReport(BaseModel):
    error_type: str = Field(..., max_length=100)
    message: str = Field(..., max_length=2000)
    engine: Optional[str] = None
    qubits: Optional[int] = Field(None, ge=1)
    sdk_version: str = Field(..., max_length=20)
    stack_trace: Optional[str] = Field(None, max_length=10000)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _require_license_key(request: Request) -> str:
    key = request.headers.get("X-License-Key", "").strip()
    if not key:
        raise HTTPException(
            status_code=401,
            detail="Потрібен заголовок X-License-Key",
        )
    return key


def _versions_differ(current: str, latest: str) -> bool:
    """True if current < latest (simple semver comparison)."""
    try:
        c = tuple(int(x) for x in current.split(".")[:3])
        l = tuple(int(x) for x in latest.split(".")[:3])
        return c < l
    except Exception:
        return current != latest


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/sdk/heartbeat",
    response_model=HeartbeatResponse,
    summary="SDK license heartbeat + version check",
    tags=["SDK Telemetry"],
)
async def sdk_heartbeat(body: HeartbeatRequest, request: Request):
    """
    Called periodically by the client SDK to verify the license is still valid
    and check if a newer SDK version is available.

    No JWT required — authentication via X-License-Key header only.
    """
    t0 = time.perf_counter()
    license_key = _require_license_key(request)
    client_ip = _extract_ip(request)

    row = _get_license_row(license_key)
    if not row:
        return HeartbeatResponse(
            valid=False,
            tier=None,
            expires_at=None,
            latest_sdk_version=LATEST_SDK_VERSION,
            update_available=False,
            server_bound=False,
            message="License not found or inactive",
        )

    # Check expiry
    expires_raw = row["expires_at"] if "expires_at" in row.keys() else None
    if expires_raw:
        try:
            raw = str(expires_raw).replace("Z", "+00:00")
            expires = datetime.fromisoformat(raw)
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires < datetime.now(timezone.utc):
                return HeartbeatResponse(
                    valid=False,
                    tier=row["tier"],
                    expires_at=str(expires_raw),
                    latest_sdk_version=LATEST_SDK_VERSION,
                    update_available=False,
                    server_bound=False,
                    message="License has expired",
                )
        except (ValueError, AttributeError):
            pass

    update_available = _versions_differ(body.sdk_version, LATEST_SDK_VERSION)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    _log_sdk_event(
        license_key, "heartbeat",
        f"v{body.sdk_version} ip={client_ip}",
        client_ip, elapsed_ms,
    )

    logger.info(
        f"SDK heartbeat: key={license_key[:8]}… tier={row['tier']} "
        f"sdk={body.sdk_version} ip={client_ip}"
    )

    return HeartbeatResponse(
        valid=True,
        tier=row["tier"],
        expires_at=str(expires_raw) if expires_raw else None,
        latest_sdk_version=LATEST_SDK_VERSION,
        update_available=update_available,
        server_bound=bool(
            row["hardware_id"] if "hardware_id" in row.keys() else False
        ),
        message="OK" if not update_available else f"Update available: {LATEST_SDK_VERSION}",
    )


@router.post(
    "/sdk/report",
    summary="Report computation events from client server",
    tags=["SDK Telemetry"],
)
async def sdk_report(body: ReportRequest, request: Request):
    """
    Called by the client SDK after computations to send usage statistics
    back to our server. This data populates the client's dashboard:
    operation history, metrics, engine usage, qubit distribution.

    Accepts up to 1,000 events per request (batch reporting).
    No JWT required — authentication via X-License-Key header only.
    """
    license_key = _require_license_key(request)
    client_ip = _extract_ip(request)

    row = _get_license_row(license_key)
    if not row:
        raise HTTPException(status_code=403, detail="Недійсна або неактивна ліцензія")

    accepted = 0
    failed = 0

    for event in body.events:
        try:
            _write_sdk_usage(
                license_key=license_key,
                engine=event.engine,
                qubits=event.qubits,
                duration_ms=event.duration_ms,
            )
            _log_sdk_event(
                license_key,
                "computation",
                f"{event.engine} q={event.qubits} {event.duration_ms:.1f}ms",
                client_ip,
                event.duration_ms,
            )
            accepted += 1
        except Exception as e:
            logger.warning(f"Failed to store SDK event: {e}")
            failed += 1

    logger.info(
        f"SDK report: key={license_key[:8]}… events={len(body.events)} "
        f"accepted={accepted} failed={failed} ip={client_ip}"
    )

    return {
        "accepted": accepted,
        "failed": failed,
        "total": len(body.events),
    }


@router.post(
    "/sdk/error",
    summary="Report error from client server",
    tags=["SDK Telemetry"],
)
async def sdk_error(body: ErrorReport, request: Request):
    """
    Called by the client SDK when an error occurs on the client server.
    Used for support diagnostics and detecting engine issues in the field.

    No JWT required — authentication via X-License-Key header only.
    """
    license_key = _require_license_key(request)
    client_ip = _extract_ip(request)

    row = _get_license_row(license_key)
    if not row:
        raise HTTPException(status_code=403, detail="Недійсна або неактивна ліцензія")

    logger.error(
        f"SDK ERROR report: key={license_key[:8]}… "
        f"type={body.error_type} engine={body.engine} qubits={body.qubits} "
        f"sdk={body.sdk_version} ip={client_ip} "
        f"msg={body.message[:200]}"
    )

    _log_sdk_event(
        license_key,
        "sdk_error",
        f"{body.error_type}:{body.message[:60]}",
        client_ip,
        0.0,
    )

    return {
        "received": True,
        "error_type": body.error_type,
        "ticket_ref": f"ERR-{int(time.time())}",
    }


@router.get(
    "/sdk/version",
    summary="Get latest SDK version (public)",
    tags=["SDK Telemetry"],
)
async def sdk_latest_version():
    """
    Public endpoint — returns the latest available SDK version.
    The client SDK polls this to detect available updates.
    No authentication required.
    """
    return {
        "latest_version": LATEST_SDK_VERSION,
        "release_notes_url": "/docs/sdk/changelog",
    }
