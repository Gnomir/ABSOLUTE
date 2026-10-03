# -*- coding: utf-8 -*-
"""
Tests for api/utils/org_manager.py — Team/Organization accounts.

Covers:
  - create_organization / get_organization / list_members / list_my_orgs
  - add_member / remove_member permission rules (owner-only, no self-removal
    of the owner, duplicate-member 409, unregistered-email 404)
  - resolve_account_id: personal identity by default, org:{id} when a
    verified member supplies X-Organization-Id, 403 for non-members
"""
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi import HTTPException


def _session_ctx(session):
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=session)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx


# ─── create_organization / reads ───────────────────────────────────────────

class TestCreateAndRead:
    @pytest.mark.asyncio
    async def test_create_organization_inserts_org_and_owner_membership(self):
        from api.utils import org_manager

        session = AsyncMock()
        session.execute = AsyncMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)
        begin_ctx = MagicMock()
        begin_ctx.__aenter__ = AsyncMock(return_value=None)
        begin_ctx.__aexit__ = AsyncMock(return_value=False)
        session.begin = MagicMock(return_value=begin_ctx)

        with patch("api.utils.org_manager.AsyncSessionLocal", return_value=session):
            result = await org_manager.create_organization("owner@example.com", "Lab A")

        assert result["owner_user_id"] == "owner@example.com"
        assert result["name"] == "Lab A"
        assert session.execute.call_count == 2
        org_insert_sql = session.execute.call_args_list[0][0][0].text
        member_insert_sql = session.execute.call_args_list[1][0][0].text
        assert "INSERT INTO organizations" in org_insert_sql
        assert "INSERT INTO organization_members" in member_insert_sql
        assert "'owner'" in member_insert_sql

    @pytest.mark.asyncio
    async def test_get_role_returns_none_for_non_member(self):
        from api.utils import org_manager

        result = MagicMock()
        result.fetchone.return_value = None
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.org_manager.AsyncSessionLocal", return_value=session):
            role = await org_manager.get_role("org-1", "nobody@example.com")

        assert role is None

    @pytest.mark.asyncio
    async def test_get_role_returns_stored_role(self):
        from api.utils import org_manager

        result = MagicMock()
        result.fetchone.return_value = ("member",)
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.org_manager.AsyncSessionLocal", return_value=session):
            role = await org_manager.get_role("org-1", "member@example.com")

        assert role == "member"


# ─── add_member ─────────────────────────────────────────────────────────────

class TestAddMember:
    @pytest.mark.asyncio
    async def test_non_owner_cannot_add_member(self):
        from api.utils import org_manager

        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="member")):
            with pytest.raises(HTTPException) as exc:
                await org_manager.add_member("org-1", "actor@example.com", "new@example.com")
        assert exc.value.status_code == 403

    @pytest.mark.asyncio
    async def test_add_member_rejects_unregistered_email(self):
        from api.utils import org_manager

        user_check = MagicMock()
        user_check.fetchone.return_value = None  # no such user
        session = AsyncMock()
        session.execute = AsyncMock(return_value=user_check)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="owner")):
            with patch("api.utils.org_manager.AsyncSessionLocal", return_value=session):
                with pytest.raises(HTTPException) as exc:
                    await org_manager.add_member("org-1", "owner@example.com", "ghost@example.com")
        assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_add_member_rejects_duplicate(self):
        from api.utils import org_manager

        user_check = MagicMock()
        user_check.fetchone.return_value = (1,)  # user exists
        existing_check = MagicMock()
        existing_check.fetchone.return_value = (1,)  # already a member

        session = AsyncMock()
        session.execute = AsyncMock(side_effect=[user_check, existing_check])
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="owner")):
            with patch("api.utils.org_manager.AsyncSessionLocal", return_value=session):
                with pytest.raises(HTTPException) as exc:
                    await org_manager.add_member("org-1", "owner@example.com", "existing@example.com")
        assert exc.value.status_code == 409

    @pytest.mark.asyncio
    async def test_add_member_success(self):
        from api.utils import org_manager

        user_check = MagicMock()
        user_check.fetchone.return_value = (1,)
        existing_check = MagicMock()
        existing_check.fetchone.return_value = None
        insert_result = MagicMock()

        session = AsyncMock()
        session.execute = AsyncMock(side_effect=[user_check, existing_check, insert_result])
        session.commit = AsyncMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="owner")):
            with patch("api.utils.org_manager.AsyncSessionLocal", return_value=session):
                result = await org_manager.add_member("org-1", "owner@example.com", "new@example.com")

        assert result == {"org_id": "org-1", "user_id": "new@example.com", "role": "member"}
        session.commit.assert_awaited_once()


# ─── remove_member ──────────────────────────────────────────────────────────

class TestRemoveMember:
    @pytest.mark.asyncio
    async def test_non_owner_cannot_remove_member(self):
        from api.utils import org_manager

        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="member")):
            with pytest.raises(HTTPException) as exc:
                await org_manager.remove_member("org-1", "actor@example.com", "target@example.com")
        assert exc.value.status_code == 403

    @pytest.mark.asyncio
    async def test_cannot_remove_the_owner(self):
        from api.utils import org_manager

        org = {"id": "org-1", "name": "Lab", "owner_user_id": "owner@example.com"}
        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="owner")):
            with patch("api.utils.org_manager.get_organization", AsyncMock(return_value=org)):
                with pytest.raises(HTTPException) as exc:
                    await org_manager.remove_member("org-1", "owner@example.com", "owner@example.com")
        assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_remove_member_not_found(self):
        from api.utils import org_manager

        org = {"id": "org-1", "name": "Lab", "owner_user_id": "owner@example.com"}
        result = MagicMock()
        result.fetchone.return_value = None
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.commit = AsyncMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="owner")):
            with patch("api.utils.org_manager.get_organization", AsyncMock(return_value=org)):
                with patch("api.utils.org_manager.AsyncSessionLocal", return_value=session):
                    with pytest.raises(HTTPException) as exc:
                        await org_manager.remove_member("org-1", "owner@example.com", "nobody@example.com")
        assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_remove_member_success(self):
        from api.utils import org_manager

        org = {"id": "org-1", "name": "Lab", "owner_user_id": "owner@example.com"}
        result = MagicMock()
        result.fetchone.return_value = (7,)
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.commit = AsyncMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="owner")):
            with patch("api.utils.org_manager.get_organization", AsyncMock(return_value=org)):
                with patch("api.utils.org_manager.AsyncSessionLocal", return_value=session):
                    await org_manager.remove_member("org-1", "owner@example.com", "member@example.com")
        session.commit.assert_awaited_once()


# ─── resolve_account_id ─────────────────────────────────────────────────────

class TestResolveAccountId:
    @pytest.mark.asyncio
    async def test_no_org_header_returns_personal_user_id(self):
        from api.utils import org_manager

        request = MagicMock()
        request.headers = {}

        async def fake_user(req):
            return {"user_id": "solo@example.com", "sub": "solo@example.com"}

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_user):
            account_id = await org_manager.resolve_account_id(request)
        assert account_id == "solo@example.com"

    @pytest.mark.asyncio
    async def test_org_header_with_membership_returns_org_account(self):
        from api.utils import org_manager

        request = MagicMock()
        request.headers = {"X-Organization-Id": "org-42"}

        async def fake_user(req):
            return {"user_id": "member@example.com", "sub": "member@example.com"}

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_user):
            with patch("api.utils.org_manager.get_role", AsyncMock(return_value="member")):
                account_id = await org_manager.resolve_account_id(request)
        assert account_id == "org:org-42"

    @pytest.mark.asyncio
    async def test_no_jwt_falls_back_to_developer_key(self):
        """сесія 238: an MCP server / third-party agent authenticated with a
        client's own personal developer key (no JWT/cookie at all) should
        still resolve to that client's account -- this is what makes
        _persist_pharma_history actually save agent-driven runs instead of
        them silently going unsaved (previously JWT was the only accepted
        identity source)."""
        from api.utils import org_manager
        from fastapi import HTTPException

        request = MagicMock()
        request.headers = {}

        async def no_jwt(req):
            raise HTTPException(status_code=401, detail="Not authenticated")

        async def fake_dev_key(req):
            return {"key_id": "k1", "user_id": "agent-client@example.com", "tier": "developer"}

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=no_jwt):
            with patch("api.middleware.developer_key_auth.resolve_developer_key_identity",
                       side_effect=fake_dev_key):
                account_id = await org_manager.resolve_account_id(request)
        assert account_id == "agent-client@example.com"

    @pytest.mark.asyncio
    async def test_no_jwt_and_no_developer_key_raises_401(self):
        """Neither identity source present -- must raise, never fall back to
        an unauthenticated/anonymous account."""
        from api.utils import org_manager
        from fastapi import HTTPException

        request = MagicMock()
        request.headers = {}

        async def no_jwt(req):
            raise HTTPException(status_code=401, detail="Not authenticated")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=no_jwt):
            with patch("api.middleware.developer_key_auth.resolve_developer_key_identity",
                       AsyncMock(return_value=None)):
                with pytest.raises(HTTPException) as exc_info:
                    await org_manager.resolve_account_id(request)
        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_no_jwt_no_dev_key_falls_back_to_license_key(self):
        """K-453 (03.10.2026, site/CLI identical-tools audit,
        audit/findings/K.md): live-confirmed `aqoe prefilter upload`/
        `aqoe unified upload` 401'd with the SAME X-License-Key that
        works fine on sibling pharma endpoints (screen-smiles/
        admet-smiles/vqe), which never call resolve_account_id() at all.
        A caller authenticated with a plain license key (no JWT, no
        developer key) must now resolve to a stable, per-KEY
        pseudo-identity instead of being rejected outright."""
        from api.utils import org_manager
        from fastapi import HTTPException

        request = MagicMock()
        request.headers = {"X-License-Key": "UNLIMITED-TEST-KEY-DEV"}

        async def no_jwt(req):
            raise HTTPException(status_code=401, detail="Not authenticated")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=no_jwt):
            with patch("api.middleware.developer_key_auth.resolve_developer_key_identity",
                       AsyncMock(return_value=None)):
                account_id = await org_manager.resolve_account_id(request)
        assert account_id.startswith("license:")
        assert len(account_id) == len("license:") + 16

        # Deterministic -- the same key always resolves to the same
        # pseudo-account (job history must persist across calls).
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=no_jwt):
            with patch("api.middleware.developer_key_auth.resolve_developer_key_identity",
                       AsyncMock(return_value=None)):
                account_id_2 = await org_manager.resolve_account_id(request)
        assert account_id_2 == account_id

    @pytest.mark.asyncio
    async def test_allow_license_key_false_still_raises(self):
        """K-453: routes where "my account" must mean one verified human
        (e.g. pharma_discovery.py's use_real_library=True reading the
        caller's own saved compound library) opt out of the license-key
        fallback entirely via allow_license_key=False -- a license key
        can be shared across a whole team, which is exactly the
        TestRealLibraryIdentityResolution tests' own concern."""
        from api.utils import org_manager
        from fastapi import HTTPException

        request = MagicMock()
        request.headers = {"X-License-Key": "UNLIMITED-TEST-KEY-DEV"}

        async def no_jwt(req):
            raise HTTPException(status_code=401, detail="Not authenticated")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=no_jwt):
            with patch("api.middleware.developer_key_auth.resolve_developer_key_identity",
                       AsyncMock(return_value=None)):
                with pytest.raises(HTTPException) as exc_info:
                    await org_manager.resolve_account_id(request, allow_license_key=False)
        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_valid_jwt_never_touches_developer_key_path(self):
        """A valid JWT should resolve directly -- the developer-key fallback
        must not even be consulted when JWT auth already succeeded."""
        from api.utils import org_manager

        request = MagicMock()
        request.headers = {}

        async def fake_user(req):
            return {"user_id": "jwt-user@example.com", "sub": "jwt-user@example.com"}

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_user):
            with patch("api.middleware.developer_key_auth.resolve_developer_key_identity",
                       AsyncMock(side_effect=AssertionError("should not be called"))):
                account_id = await org_manager.resolve_account_id(request)
        assert account_id == "jwt-user@example.com"

    @pytest.mark.asyncio
    async def test_org_header_without_membership_raises_403(self):
        from api.utils import org_manager

        request = MagicMock()
        request.headers = {"X-Organization-Id": "org-42"}

        async def fake_user(req):
            return {"user_id": "outsider@example.com", "sub": "outsider@example.com"}

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_user):
            with patch("api.utils.org_manager.get_role", AsyncMock(return_value=None)):
                with pytest.raises(HTTPException) as exc:
                    await org_manager.resolve_account_id(request)
        assert exc.value.status_code == 403
