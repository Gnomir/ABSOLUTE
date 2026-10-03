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

async def resolve_account_id(request: Request, *, allow_license_key: bool = True) -> str:
    """
    Resolve which account (personal user_id, or a shared `org:{id}` pool)
    a request should read/write against.

    `allow_license_key=False` (K-453) opts a caller OUT of the
    license-key fallback below -- for a route where "my account" means a
    specific human's own data (e.g. pharma_discovery.py's
    use_real_library=True, which reads the caller's own saved compound
    library: TestRealLibraryIdentityResolution's own tests exist
    specifically to assert this falls through to 401 rather than
    silently substituting a license-key-derived pseudo-account that
    could be shared across an entire team). The new default (True) is
    correct for job-queue/history attribution (prefilter/unified upload,
    etc.) where "one history bucket per license key" is the intended
    scope, not a security gap.

    Personal identity comes from a verified JWT, or — when no JWT is
    present — a verified developer API key (`Authorization: Bearer
    aqoe_live_*`/`aqoe_test_*` or `X-API-Key`, checked by sha256 hash
    against `developer_api_keys`, see
    api/middleware/developer_key_auth.py::resolve_developer_key_identity),
    or — when neither is present — an `X-License-Key` header (read raw,
    not via `request.state.license_key` — see the inline comment in the
    except-block below for why; in production, `license_checker.py`
    middleware has already rejected the request before this ever runs
    unless that key is genuinely valid). All three are authenticated
    lookups against a secret the caller possesses, never an arbitrary
    client-supplied user_id claim — the JWT-only restriction this docstring
    used to state was about not trusting a bare header value, not about
    excluding other authenticated identity sources. This is what lets an
    MCP server or third-party coding agent, configured with a client's own
    personal developer key, write pharma/screening results into that
    specific client's history (see
    api/routes/pharma.py::_persist_pharma_history) instead of those runs
    silently going unsaved. `X-Organization-Id` opts into the shared
    context, but only if the caller is live-verified as a member; a
    non-member supplying someone else's org id gets a 403, not a silent
    fallback to their personal account.

    K-453 (03.10.2026, site/CLI identical-tools audit, audit/findings/K.md):
    the license-key fallback was missing entirely until this fix -- any
    endpoint that calls this function to attribute an async job/history
    row to an account (prefilter/unified upload, among ~14 call sites)
    unconditionally 401'd for a caller authenticated with a plain
    X-License-Key, live-confirmed with the SAME key that works fine on
    sibling endpoints (screen-smiles/admet-smiles/vqe) which never call
    this function at all. A license key can be shared across a team, so
    it is intentionally scoped to a stable, per-KEY pseudo-identity
    (sha256-derived, "license:" prefixed) rather than treated as a
    per-person user_id -- distinct job history per license key, not
    attributable to an individual the way a JWT or developer key is.
    """
    from fastapi import HTTPException
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user

    try:
        user = await get_current_user(request)
        user_id = user.get("user_id", user.get("sub", ""))
    except HTTPException:
        from api.middleware.developer_key_auth import resolve_developer_key_identity

        meta = await resolve_developer_key_identity(request)
        if meta and meta.get("user_id"):
            user_id = meta["user_id"]
        elif not allow_license_key:
            raise
        else:
            # Raw header, not request.state.license_key -- in TEST_MODE /
            # ENABLE_LICENSE_VALIDATION=false dev-bypass, license_checker.py
            # injects a PLACEHOLDER into request.state.license_key
            # ("test-license-key"/"dev-mode-key") even when the caller sent
            # no header at all, which would otherwise make every anonymous
            # request resolve to the same fake account and break the
            # existing "no credentials -> 401" tests/contract. Reading the
            # header directly means this fallback only engages for a caller
            # that actually presented a key; in production
            # (ENABLE_LICENSE_VALIDATION=true) license_checker.py has
            # already rejected the request before this ever runs if that
            # key weren't genuinely valid, so this is still only ever
            # reached with an already-validated key there.
            license_key = request.headers.get("X-License-Key")
            if not license_key:
                raise
            import hashlib
            user_id = "license:" + hashlib.sha256(license_key.encode()).hexdigest()[:16]

    org_id = request.headers.get("X-Organization-Id")
    if not org_id:
        return user_id

    role = await get_role(org_id, user_id)
    if role is None:
        raise HTTPException(403, "You are not a member of this organization")

    return org_account_id(org_id)
