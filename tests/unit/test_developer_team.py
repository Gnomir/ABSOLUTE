"""
Unit tests — Open AQOE Developer Platform: Team Collaboration Endpoints

Tests:
  1.  GET /developer/team — returns 200
  2.  GET /developer/team — requires auth (401 without token)
  3.  GET /developer/team — empty list for new user
  4.  GET /developer/team — has "members" and "total" keys
  5.  POST /developer/team/invite — returns 201
  6.  POST /developer/team/invite — requires auth
  7.  POST /developer/team/invite — member appears in list after invite
  8.  POST /developer/team/invite — duplicate invite → 409
  9.  POST /developer/team/invite — invalid email → 422
  10. POST /developer/team/invite — invalid role → 422
  11. POST /developer/team/invite — default role is developer
  12. POST /developer/team/invite — invited member has pending status
  13. POST /developer/team/invite — invited member has required fields
  14. DELETE /developer/team/{id} — returns 204
  15. DELETE /developer/team/{id} — member removed from list
  16. DELETE /developer/team/{id} — unknown id → 404
  17. DELETE /developer/team/{id} — requires auth
  18. PUT /developer/team/{id}/role — returns 200
  19. PUT /developer/team/{id}/role — role updated in list
  20. PUT /developer/team/{id}/role — unknown id → 404
  21. PUT /developer/team/{id}/role — invalid role → 422
  22. User isolation — members from user A not visible to user B
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


USER_A = {"user_id": "team_user_a", "sub": "team_user_a", "role": "user"}
USER_B = {"user_id": "team_user_b", "sub": "team_user_b", "role": "user"}


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    import api.routes.developer as dev_mod

    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: USER_A

    dev_mod._TEAM_MEMBERS.clear()

    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c

    dev_mod._TEAM_MEMBERS.clear()


@pytest.fixture()
def client_b():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    import api.routes.developer as dev_mod

    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: USER_B

    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture()
def unauthed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


class TestListTeam:
    def test_returns_200(self, client):
        assert client.get("/api/v1/developer/team").status_code == 200

    def test_requires_auth(self, unauthed_client):
        r = unauthed_client.get("/api/v1/developer/team")
        assert r.status_code in (401, 403)

    def test_empty_for_new_user(self, client):
        data = client.get("/api/v1/developer/team").json()
        assert data["members"] == []
        assert data["total"] == 0

    def test_has_required_keys(self, client):
        data = client.get("/api/v1/developer/team").json()
        assert "members" in data
        assert "total" in data


class TestInviteTeamMember:
    def test_returns_201(self, client):
        r = client.post("/api/v1/developer/team/invite", json={"email": "alice@example.com", "role": "developer"})
        assert r.status_code == 201

    def test_requires_auth(self, unauthed_client):
        r = unauthed_client.post("/api/v1/developer/team/invite", json={"email": "alice@example.com"})
        assert r.status_code in (401, 403)

    def test_member_appears_in_list(self, client):
        client.post("/api/v1/developer/team/invite", json={"email": "bob@example.com", "role": "viewer"})
        data = client.get("/api/v1/developer/team").json()
        emails = [m["email"] for m in data["members"]]
        assert "bob@example.com" in emails

    def test_duplicate_invite_409(self, client):
        client.post("/api/v1/developer/team/invite", json={"email": "carol@example.com"})
        r2 = client.post("/api/v1/developer/team/invite", json={"email": "carol@example.com"})
        assert r2.status_code == 409

    def test_invalid_email_422(self, client):
        r = client.post("/api/v1/developer/team/invite", json={"email": "not-an-email", "role": "developer"})
        assert r.status_code == 422

    def test_invalid_role_422(self, client):
        r = client.post("/api/v1/developer/team/invite", json={"email": "dave@example.com", "role": "superuser"})
        assert r.status_code == 422

    def test_default_role_is_developer(self, client):
        r = client.post("/api/v1/developer/team/invite", json={"email": "eve@example.com"})
        assert r.json()["role"] == "developer"

    def test_pending_status(self, client):
        r = client.post("/api/v1/developer/team/invite", json={"email": "frank@example.com"})
        assert r.json()["status"] == "pending"

    def test_required_fields_present(self, client):
        r = client.post("/api/v1/developer/team/invite", json={"email": "grace@example.com", "role": "admin", "note": "Lead dev"})
        member = r.json()
        required = {"id", "email", "role", "status", "invited_at", "note"}
        assert required <= set(member.keys())


class TestRemoveTeamMember:
    def _invite(self, client, email: str = "del@example.com") -> str:
        r = client.post("/api/v1/developer/team/invite", json={"email": email})
        return r.json()["id"]

    def test_returns_204(self, client):
        mid = self._invite(client)
        r = client.delete(f"/api/v1/developer/team/{mid}")
        assert r.status_code == 204

    def test_member_removed(self, client):
        mid = self._invite(client, "todel@example.com")
        client.delete(f"/api/v1/developer/team/{mid}")
        data = client.get("/api/v1/developer/team").json()
        ids = [m["id"] for m in data["members"]]
        assert mid not in ids

    def test_unknown_id_404(self, client):
        r = client.delete("/api/v1/developer/team/nonexistent_id")
        assert r.status_code == 404

    def test_requires_auth(self, unauthed_client):
        r = unauthed_client.delete("/api/v1/developer/team/some_id")
        assert r.status_code in (401, 403)


class TestUpdateTeamRole:
    def _invite(self, client, email: str = "role@example.com") -> str:
        r = client.post("/api/v1/developer/team/invite", json={"email": email, "role": "viewer"})
        return r.json()["id"]

    def test_returns_200(self, client):
        mid = self._invite(client)
        r = client.put(f"/api/v1/developer/team/{mid}/role", json={"role": "admin"})
        assert r.status_code == 200

    def test_role_updated(self, client):
        mid = self._invite(client, "update@example.com")
        client.put(f"/api/v1/developer/team/{mid}/role", json={"role": "developer"})
        data = client.get("/api/v1/developer/team").json()
        member = next(m for m in data["members"] if m["id"] == mid)
        assert member["role"] == "developer"

    def test_unknown_id_404(self, client):
        r = client.put("/api/v1/developer/team/nonexistent/role", json={"role": "viewer"})
        assert r.status_code == 404

    def test_invalid_role_422(self, client):
        mid = self._invite(client, "badrole@example.com")
        r = client.put(f"/api/v1/developer/team/{mid}/role", json={"role": "superuser"})
        assert r.status_code == 422


class TestUserIsolation:
    def test_user_isolation(self, client, client_b):
        import api.routes.developer as dev_mod
        dev_mod._TEAM_MEMBERS.clear()

        client.post("/api/v1/developer/team/invite", json={"email": "private@a.com"})
        data_b = client_b.get("/api/v1/developer/team").json()
        emails_b = [m["email"] for m in data_b["members"]]
        assert "private@a.com" not in emails_b
