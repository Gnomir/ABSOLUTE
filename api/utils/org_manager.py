"""
Team / Organization Accounts — shared credits + shared compound libraries.

An organization is represented to `credit_accounts` / `compound_library`
(both bare VARCHAR user_id, no FK to `users`) as an ordinary account holder
under the `org:{org_id}` convention — zero changes needed in
`credit_manager.py` or the compound-library SQL to support sharing.

MVP role model: exactly one `owner` per organization (creator), any number
of `member`s. Membership is added by the owner directly via email — no
invite-accept flow.
"""
from __future__ import annotations

import logging
import uuid
from typing import Optional

from fastapi import HTTPException, Request
from sqlalchemy import text

from api.db.database import AsyncSessionLocal

logger = logging.getLogger(__name__)

ORG_ACCOUNT_PREFIX = "org:"


def org_account_id(org_id: str) -> str:
    return f"{ORG_ACCOUNT_PREFIX}{org_id}"


# ─── Organization CRUD ──────────────────────────────────────────────────────

async def create_organization(owner_email: str, name: str) -> dict:
    org_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as session:
        async with session.begin():
            await session.execute(text("""
                INSERT INTO organizations (id, name, owner_user_id)
                VALUES (:id, :name, :owner)
            """), {"id": org_id, "name": name[:256], "owner": owner_email})
            await session.execute(text("""
                INSERT INTO organization_members (org_id, user_id, role)
                VALUES (:org_id, :user_id, 'owner')
            """), {"org_id": org_id, "user_id": owner_email})
    return {"id": org_id, "name": name, "owner_user_id": owner_email}


async def get_role(org_id: str, user_id: str) -> Optional[str]:
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT role FROM organization_members
            WHERE org_id = :org_id AND user_id = :user_id
        """), {"org_id": org_id, "user_id": user_id})
        rec = row.fetchone()
    return rec[0] if rec else None


async def list_members(org_id: str) -> list[dict]:
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT user_id, role, joined_at FROM organization_members
            WHERE org_id = :org_id
            ORDER BY joined_at ASC
        """), {"org_id": org_id})
        return [
            {"user_id": r[0], "role": r[1],
             "joined_at": r[2].isoformat() if r[2] else None}
            for r in rows
        ]


async def list_my_orgs(user_id: str) -> list[dict]:
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT o.id, o.name, o.owner_user_id, m.role, o.created_at
            FROM organization_members m
            JOIN organizations o ON o.id = m.org_id
            WHERE m.user_id = :user_id
            ORDER BY o.created_at ASC
        """), {"user_id": user_id})
        return [
            {"id": r[0], "name": r[1], "owner_user_id": r[2], "role": r[3],
             "created_at": r[4].isoformat() if r[4] else None}
            for r in rows
        ]


async def get_organization(org_id: str) -> Optional[dict]:
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT id, name, owner_user_id, created_at FROM organizations
            WHERE id = :id
        """), {"id": org_id})
        rec = row.fetchone()
    if not rec:
        return None
    return {"id": rec[0], "name": rec[1], "owner_user_id": rec[2],
            "created_at": rec[3].isoformat() if rec[3] else None}


async def add_member(org_id: str, actor_email: str, target_email: str) -> dict:
    actor_role = await get_role(org_id, actor_email)
    if actor_role != "owner":
        raise HTTPException(403, "Only the organization owner can add members")

    async with AsyncSessionLocal() as session:
        user_row = await session.execute(
            text("SELECT 1 FROM users WHERE email = :email"), {"email": target_email})
        if user_row.fetchone() is None:
            raise HTTPException(404, "No registered user with this email")

        existing = await session.execute(text("""
            SELECT 1 FROM organization_members
            WHERE org_id = :org_id AND user_id = :user_id
        """), {"org_id": org_id, "user_id": target_email})
        if existing.fetchone() is not None:
            raise HTTPException(409, "User is already a member of this organization")

        await session.execute(text("""
            INSERT INTO organization_members (org_id, user_id, role)
            VALUES (:org_id, :user_id, 'member')
        """), {"org_id": org_id, "user_id": target_email})
        await session.commit()

    return {"org_id": org_id, "user_id": target_email, "role": "member"}


async def remove_member(org_id: str, actor_email: str, target_email: str) -> None:
    actor_role = await get_role(org_id, actor_email)
    if actor_role != "owner":
        raise HTTPException(403, "Only the organization owner can remove members")

    org = await get_organization(org_id)
    if org and org["owner_user_id"] == target_email:
        raise HTTPException(400, "Cannot remove the organization owner — delete the organization instead")

    async with AsyncSessionLocal() as session:
        result = await session.execute(text("""
            DELETE FROM organization_members
            WHERE org_id = :org_id AND user_id = :user_id
            RETURNING id
        """), {"org_id": org_id, "user_id": target_email})
        await session.commit()
        deleted = result.fetchone()
    if not deleted:
        raise HTTPException(404, "User is not a member of this organization")


# ─── Account resolution (used by pharma_library.py, future org billing) ────

async def resolve_account_id(request: Request) -> str:
    """
    Resolve which account (personal user_id, or a shared `org:{id}` pool)
    a request should read/write against.

    Personal identity comes from a verified JWT, or — when no JWT is
    present — a verified developer API key (`Authorization: Bearer
    aqoe_live_*`/`aqoe_test_*` or `X-API-Key`, checked by sha256 hash
    against `developer_api_keys`, see
    api/middleware/developer_key_auth.py::resolve_developer_key_identity).
    Both are authenticated lookups against a secret the caller possesses,
    never an arbitrary client-supplied user_id claim — the JWT-only
    restriction this docstring used to state was about not trusting a bare
    header value, not about excluding other authenticated identity sources.
    This is what lets an MCP server or third-party coding agent, configured
    with a client's own personal developer key, write pharma/screening
    results into that specific client's history (see
    api/routes/pharma.py::_persist_pharma_history) instead of those runs
    silently going unsaved. `X-Organization-Id` opts into the shared
    context, but only if the caller is live-verified as a member; a
    non-member supplying someone else's org id gets a 403, not a silent
    fallback to their personal account.
    """
    from fastapi import HTTPException
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user

    try:
        user = await get_current_user(request)
        user_id = user.get("user_id", user.get("sub", ""))
    except HTTPException:
        from api.middleware.developer_key_auth import resolve_developer_key_identity

        meta = await resolve_developer_key_identity(request)
        if not meta or not meta.get("user_id"):
            raise
        user_id = meta["user_id"]

    org_id = request.headers.get("X-Organization-Id")
    if not org_id:
        return user_id

    role = await get_role(org_id, user_id)
    if role is None:
        raise HTTPException(403, "You are not a member of this organization")

    return org_account_id(org_id)
