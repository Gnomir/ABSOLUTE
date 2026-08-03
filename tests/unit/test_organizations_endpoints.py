# -*- coding: utf-8 -*-
"""
Tests for api/routes/organizations.py — Team/Organization account endpoints.

DB/permission logic itself is covered in tests/unit/test_org_manager.py;
these tests verify route wiring: status codes, request/response shape,
and that each endpoint delegates to the right org_manager function.
"""
import os
import pytest
from unittest.mock import AsyncMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi import FastAPI
from fastapi.testclient import TestClient

_TEST_USER = "orgtest_owner@example.com"


async def _fake_user(request):
    return {"user_id": _TEST_USER, "sub": _TEST_USER}


@pytest.fixture
def client():
    from api.routes.organizations import router

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_user):
        yield TestClient(app)


class TestCreateOrganization:
    def test_create_success(self, client):
        with patch("api.utils.org_manager.create_organization",
                   AsyncMock(return_value={"id": "org-1", "name": "Lab A",
                                            "owner_user_id": _TEST_USER})):
            resp = client.post("/api/v1/org", json={"name": "Lab A"})
        assert resp.status_code == 200
        assert resp.json()["id"] == "org-1"

    def test_create_rejects_empty_name(self, client):
        resp = client.post("/api/v1/org", json={"name": ""})
        assert resp.status_code == 422


class TestListMine:
    def test_list_mine(self, client):
        orgs = [{"id": "org-1", "name": "Lab A", "owner_user_id": _TEST_USER,
                 "role": "owner", "created_at": None}]
        with patch("api.utils.org_manager.list_my_orgs", AsyncMock(return_value=orgs)):
            resp = client.get("/api/v1/org/mine")
        assert resp.status_code == 200
        assert resp.json()["organizations"] == orgs


class TestGetOrganization:
    def test_non_member_gets_403(self, client):
        with patch("api.utils.org_manager.get_role", AsyncMock(return_value=None)):
            resp = client.get("/api/v1/org/org-1")
        assert resp.status_code == 403

    def test_member_sees_info_and_members(self, client):
        org = {"id": "org-1", "name": "Lab A", "owner_user_id": _TEST_USER,
               "created_at": None}
        members = [{"user_id": _TEST_USER, "role": "owner", "joined_at": None}]
        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="owner")):
            with patch("api.utils.org_manager.get_organization", AsyncMock(return_value=org)):
                with patch("api.utils.org_manager.list_members", AsyncMock(return_value=members)):
                    resp = client.get("/api/v1/org/org-1")
        assert resp.status_code == 200
        body = resp.json()
        assert body["your_role"] == "owner"
        assert body["members"] == members

    def test_org_not_found_after_role_check(self, client):
        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="owner")):
            with patch("api.utils.org_manager.get_organization", AsyncMock(return_value=None)):
                resp = client.get("/api/v1/org/org-missing")
        assert resp.status_code == 404


class TestAddMember:
    def test_add_member_delegates_and_returns_result(self, client):
        with patch("api.utils.org_manager.add_member",
                   AsyncMock(return_value={"org_id": "org-1", "user_id": "new@example.com",
                                            "role": "member"})) as mock_add:
            resp = client.post("/api/v1/org/org-1/members", json={"email": "new@example.com"})
        assert resp.status_code == 200
        mock_add.assert_awaited_once_with("org-1", _TEST_USER, "new@example.com")

    def test_add_member_propagates_403_from_manager(self, client):
        from fastapi import HTTPException

        with patch("api.utils.org_manager.add_member",
                   AsyncMock(side_effect=HTTPException(403, "Only the organization owner can add members"))):
            resp = client.post("/api/v1/org/org-1/members", json={"email": "new@example.com"})
        assert resp.status_code == 403


class TestRemoveMember:
    def test_remove_member_delegates(self, client):
        with patch("api.utils.org_manager.remove_member", AsyncMock(return_value=None)) as mock_remove:
            resp = client.delete("/api/v1/org/org-1/members/gone@example.com")
        assert resp.status_code == 200
        mock_remove.assert_awaited_once_with("org-1", _TEST_USER, "gone@example.com")


class TestOrganizationCredits:
    def test_non_member_gets_403(self, client):
        with patch("api.utils.org_manager.get_role", AsyncMock(return_value=None)):
            resp = client.get("/api/v1/org/org-1/credits")
        assert resp.status_code == 403

    def test_member_sees_balance(self, client):
        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="member")):
            with patch("api.utils.credit_manager.get_balance", AsyncMock(return_value=42)):
                resp = client.get("/api/v1/org/org-1/credits")
        assert resp.status_code == 200
        assert resp.json()["balance"] == 42
