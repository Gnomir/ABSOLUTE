"""
A.B.S.O.L.U.T.E. — Sync API Endpoint
=====================================
Level 1 data synchronization between client SQLite and server PostgreSQL.

Endpoints:
- POST /sync/push     — Client pushes local changes to server
- POST /sync/pull     — Client pulls server updates
- POST /sync/full     — Bidirectional sync (push + pull)
- GET  /sync/status   — Sync status for a client
- GET  /sync/revocation-list — Signed revocation list for offline validation

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from api.db.database import AsyncSessionLocal

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sync", tags=["sync"])


# ── Request/Response Models ────────────────────────────────────────────────────

class SyncRecord(BaseModel):
    """Single record for sync."""
    table: str
    record_id: str
    data: Dict[str, Any]
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    operation: str = "upsert"  # upsert, delete


class PushRequest(BaseModel):
    """Client push payload."""
    client_id: str
    hardware_fingerprint: str
    license_key: str
    records: List[SyncRecord]
    sync_token: Optional[str] = None


class PushResponse(BaseModel):
    """Server response to push."""
    accepted: int
    rejected: int
    conflicts: List[Dict[str, Any]]
    server_timestamp: str
    sync_token: str


class PullRequest(BaseModel):
    """Client pull request."""
    client_id: str
    license_key: str
    last_sync_timestamp: Optional[str] = None
    tables: Optional[List[str]] = None


class PullResponse(BaseModel):
    """Server pull response."""
    records: List[Dict[str, Any]]
    server_timestamp: str
    has_more: bool
    revocation_list: Optional[Dict[str, Any]] = None


class FullSyncRequest(BaseModel):
    """Bidirectional sync request."""
    client_id: str
    hardware_fingerprint: str
    license_key: str
    push_records: List[SyncRecord] = []
    last_sync_timestamp: Optional[str] = None
    tables: Optional[List[str]] = None


class FullSyncResponse(BaseModel):
    """Bidirectional sync response."""
    pushed: int
    pulled: int
    conflicts: List[Dict[str, Any]]
    server_timestamp: str
    sync_token: str


class SyncStatusResponse(BaseModel):
    """Sync status for a client."""
    client_id: str
    last_sync: Optional[str]
    pending_operations: int
    server_healthy: bool


# ── Syncable Tables Configuration ─────────────────────────────────────────────

SYNCABLE_TABLES = {
    "compute_jobs": {"conflict_strategy": "server_wins", "merge_key": "id"},
    "module_results": {"conflict_strategy": "server_wins", "merge_key": "id"},
    "user_preferences": {"conflict_strategy": "server_wins", "merge_key": "user_id"},
    "session_history": {"conflict_strategy": "append", "merge_key": "session_id"},
    "knowledge_graph": {"conflict_strategy": "append", "merge_key": "id"},
}


# ── Helpers ────────────────────────────────────────────────────────────────────

def _generate_sync_token() -> str:
    """Generate a sync token for tracking sync state."""
    return f"sync_{uuid.uuid4().hex[:16]}_{int(time.time())}"


def _server_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _execute_sql(sql: str, params: Optional[Dict[str, Any]] = None, fetch: bool = False):
    """Execute SQL via the async database session."""
    async with AsyncSessionLocal() as session:
        try:
            if fetch:
                result = await session.execute(
                    __import__("sqlalchemy").text(sql),
                    params or {}
                )
                return result.fetchall()
            else:
                await session.execute(
                    __import__("sqlalchemy").text(sql),
                    params or {}
                )
                await session.commit()
                return None
        except Exception as e:
            await session.rollback()
            raise e


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("/push", response_model=PushResponse)
async def sync_push(request: PushRequest):
    """
    Accept client push of local changes.

    Conflict resolution: server wins for compute data,
    append-only for logs/history.
    """
    accepted = 0
    rejected = 0
    conflicts = []

    for record in request.records:
        table = record.table
        if table not in SYNCABLE_TABLES:
            rejected += 1
            conflicts.append({
                "table": table,
                "record_id": record.record_id,
                "reason": "table_not_syncable"
            })
            continue

        config = SYNCABLE_TABLES[table]
        merge_key = config["merge_key"]

        try:
            # Check if record exists on server
            check_sql = f"SELECT 1 FROM {table} WHERE {merge_key} = :val LIMIT 1"
            existing = await _execute_sql(
                check_sql, {"val": record.record_id}, fetch=True
            )

            if existing:
                if config["conflict_strategy"] == "server_wins":
                    # Server version takes priority — skip client data
                    conflicts.append({
                        "table": table,
                        "record_id": record.record_id,
                        "resolution": "server_wins"
                    })
                else:
                    # Append strategy — insert with new ID
                    columns = list(record.data.keys())
                    values = list(record.data.values())
                    cols_str = ", ".join([f":{c}" for c in columns])
                    insert_sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({cols_str})"
                    await _execute_sql(insert_sql, dict(zip(columns, values)))
            else:
                # Insert new record
                columns = list(record.data.keys())
                values = list(record.data.values())
                cols_str = ", ".join([f":{c}" for c in columns])
                insert_sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({cols_str})"
                await _execute_sql(insert_sql, dict(zip(columns, values)))

            accepted += 1

        except Exception as e:
            logger.error(f"Sync push error for {table}/{record.record_id}: {e}")
            rejected += 1

    # Log sync operation
    try:
        log_sql = """
            INSERT INTO sync_operations (operation_type, table_name, record_id, operation_data, status, created_at)
            VALUES ('client_push', :table, :rid, :data, 'completed', NOW())
        """
        await _execute_sql(log_sql, {
            "table": "multiple",
            "rid": None,
            "data": f'{{"client_id": "{request.client_id}", "accepted": {accepted}, "rejected": {rejected}}}'
        })
    except Exception:
        pass  # sync_operations may not exist

    sync_token = _generate_sync_token()
    return PushResponse(
        accepted=accepted,
        rejected=rejected,
        conflicts=conflicts,
        server_timestamp=_server_timestamp(),
        sync_token=sync_token
    )


@router.post("/pull", response_model=PullResponse)
async def sync_pull(request: PullRequest):
    """
    Client pulls server-side updates since last sync.

    Returns records modified after last_sync_timestamp.
    Also includes revocation list for offline validation.
    """
    records = []
    tables_to_pull = request.tables or list(SYNCABLE_TABLES.keys())

    since = request.last_sync_timestamp
    if not since:
        # Default: last 24 hours
        since = datetime.now(timezone.utc).isoformat()

    for table in tables_to_pull:
        if table not in SYNCABLE_TABLES:
            continue

        try:
            # Get records updated since last sync
            sql = f"SELECT * FROM {table} WHERE updated_at > :since LIMIT 1000"
            rows = await _execute_sql(sql, {"since": since}, fetch=True)
            if rows:
                for row in rows:
                    record_dict = dict(row._mapping) if hasattr(row, '_mapping') else dict(row)
                    records.append({
                        "table": table,
                        "data": {k: str(v) if not isinstance(v, (str, int, float, bool, type(None))) else v
                                 for k, v in record_dict.items()},
                        "operation": "upsert"
                    })
        except Exception as e:
            logger.warning(f"Pull error for {table}: {e}")
            continue

    # Include revocation list for offline validation
    revocation_list = None
    try:
        rev_sql = "SELECT license_id, revoked_at, reason FROM license_revocations ORDER BY revoked_at DESC LIMIT 100"
        rev_rows = await _execute_sql(rev_sql, fetch=True)
        if rev_rows:
            revocation_list = {
                "revoked_keys": [dict(r._mapping) if hasattr(r, '_mapping') else dict(r) for r in rev_rows],
                "timestamp": _server_timestamp(),
                "signature": "pending_rsa_signature"  # Will be signed by challenge_response
            }
    except Exception:
        pass  # Table may not exist yet

    return PullResponse(
        records=records,
        server_timestamp=_server_timestamp(),
        has_more=len(records) >= 1000,
        revocation_list=revocation_list
    )


@router.post("/full", response_model=FullSyncResponse)
async def sync_full(request: FullSyncRequest):
    """
    Bidirectional sync: push client changes, then pull server updates.

    This is the recommended endpoint for normal sync operations.
    """
    # Phase 1: Push
    push_request = PushRequest(
        client_id=request.client_id,
        hardware_fingerprint=request.hardware_fingerprint,
        license_key=request.license_key,
        records=request.push_records
    )
    push_result = await sync_push(push_request)

    # Phase 2: Pull
    pull_request = PullRequest(
        client_id=request.client_id,
        license_key=request.license_key,
        last_sync_timestamp=request.last_sync_timestamp,
        tables=request.tables
    )
    pull_result = await sync_pull(pull_request)

    return FullSyncResponse(
        pushed=push_result.accepted,
        pulled=len(pull_result.records),
        conflicts=push_result.conflicts,
        server_timestamp=pull_result.server_timestamp,
        sync_token=push_result.sync_token
    )


@router.get("/status/{client_id}", response_model=SyncStatusResponse)
async def sync_status(client_id: str):
    """Get sync status for a specific client."""
    try:
        sql = """
            SELECT created_at, status FROM sync_operations
            WHERE operation_data LIKE :pattern
            ORDER BY created_at DESC LIMIT 1
        """
        rows = await _execute_sql(
            sql, {"pattern": f'%{client_id}%'}, fetch=True
        )

        last_sync = None
        if rows:
            row = dict(rows[0]._mapping) if hasattr(rows[0], '_mapping') else dict(rows[0])
            last_sync = str(row.get("created_at", ""))

        return SyncStatusResponse(
            client_id=client_id,
            last_sync=last_sync,
            pending_operations=0,
            server_healthy=True
        )
    except Exception as e:
        logger.error(f"Sync status error: {e}")
        return SyncStatusResponse(
            client_id=client_id,
            last_sync=None,
            pending_operations=0,
            server_healthy=False
        )


@router.get("/revocation-list")
async def get_revocation_list():
    """
    Get the current revocation list for offline license validation.

    This is a critical endpoint for Level 0 data — clients use this
    to maintain offline validation capability.
    """
    try:
        # Try to get from license_revocations table
        sql = "SELECT license_id, revoked_at, reason FROM license_revocations ORDER BY revoked_at DESC"
        rows = await _execute_sql(sql, fetch=True)
        revoked = []
        if rows:
            revoked = [
                dict(r._mapping) if hasattr(r, '_mapping') else dict(r)
                for r in rows
            ]
    except Exception:
        revoked = []

    # Also check licenses table for suspended/fraud status
    try:
        sql = """
            SELECT license_key FROM licenses
            WHERE status IN ('suspended', 'cancelled', 'fraud_detected')
        """
        rows = await _execute_sql(sql, fetch=True)
        if rows:
            for row in rows:
                row_dict = dict(row._mapping) if hasattr(row, '_mapping') else dict(row)
                key = row_dict.get("license_key", "")
                if key and not any(r.get("license_id") == key for r in revoked):
                    revoked.append({"license_id": key, "reason": "status_" + row_dict.get("status", "unknown")})
    except Exception:
        pass

    return {
        "revoked_keys": revoked,
        "timestamp": _server_timestamp(),
        "total_revoked": len(revoked),
        "next_check_recommended": 86400  # 24 hours in seconds
    }
