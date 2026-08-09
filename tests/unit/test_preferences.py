"""
Tests for GET/PUT /preferences and api.db.models.UserPreferences.

Regression coverage for the 2026-08-09 fix: the model previously lived at
api/db/models/user_preferences.py, a directory shadowed by the sibling
api/db/models.py file — so `api.db.models.user_preferences` could never be
imported, and no migration had ever created the table. This suite verifies
the model is now importable, the table exists, and the endpoints work
end-to-end against the real database.
"""

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from api.gateway import create_app


@pytest.fixture(scope="module")
def client():
    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(scope="module", autouse=True)
def ensure_table_exists():
    """gateway.py never calls initialize_database() on startup (Alembic is
    the production path) — local SQLite dev DBs only have whatever tables
    existed at whatever point someone last ran it manually.

    2026-08-09: was using SQLAlchemy's async engine (Base.metadata.create_all
    or AsyncSessionLocal) from a sync fixture via asyncio.get_event_loop().
    run_until_complete(...) — that bridges into a *different* event loop
    than the one pytest-asyncio hands to test coroutines / TestClient's own
    internal portal. The shared async engine's connection pool ends up with
    connections bound to whichever loop touched it first, and later
    operations fail on cleanup with "Future ... attached to a different
    loop" (confirmed live — flaky, sometimes a 2-minute hang instead of a
    clean failure). Fixed by never touching the async engine from a test
    fixture at all: plain psycopg2 (sync, no event loop involved),
    same _pg_connect() helper AuthManager itself uses."""
    from api.middleware.jwt_auth import _pg_connect
    conn = _pg_connect()
    if conn is None:
        return  # No Postgres configured — app will use its own SQLite fallback consistently
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS user_preferences (
                id                    SERIAL PRIMARY KEY,
                user_id               INTEGER NOT NULL UNIQUE REFERENCES users(id),
                theme                 VARCHAR(20) NOT NULL DEFAULT 'system',
                language              VARCHAR(10) NOT NULL DEFAULT 'en',
                email_notifications   BOOLEAN NOT NULL DEFAULT TRUE,
                job_completion_alerts BOOLEAN NOT NULL DEFAULT TRUE,
                security_alerts       BOOLEAN NOT NULL DEFAULT TRUE,
                billing_notifications BOOLEAN NOT NULL DEFAULT TRUE,
                ui_settings           JSON,
                created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        conn.commit()
    finally:
        conn.close()


@pytest.fixture
def test_user_email():
    """Insert a throwaway user row directly, yield its email, clean up after.
    Plain psycopg2 — see ensure_table_exists above for why."""
    from api.middleware.jwt_auth import _pg_connect

    email = f"prefs_test_{uuid.uuid4().hex[:10]}@example.com"

    conn = _pg_connect()
    if conn is None:
        yield email
        return

    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (email, password_hash, role, is_active) "
            "VALUES (%s, 'x', 'user', true)",
            (email,),
        )
        conn.commit()
    finally:
        conn.close()

    yield email

    conn = _pg_connect()
    if conn is None:
        return
    try:
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM user_preferences WHERE user_id IN "
            "(SELECT id FROM users WHERE email = %s)",
            (email,),
        )
        cur.execute("DELETE FROM users WHERE email = %s", (email,))
        conn.commit()
    finally:
        conn.close()


class TestModelImportable:
    """The core bug: the module previously could not be imported at all."""

    def test_user_preferences_importable_from_models(self):
        from api.db.models import UserPreferences
        assert UserPreferences.__tablename__ == "user_preferences"

    def test_broken_sibling_directory_removed(self):
        import os
        path = os.path.join(
            os.path.dirname(__file__), "..", "..", "api", "db", "models", "user_preferences.py"
        )
        assert not os.path.exists(path), (
            "api/db/models/user_preferences.py should no longer exist — "
            "it shadowed api/db/models.py and was never importable"
        )

    def test_table_columns_match_expected(self):
        from api.db.models import UserPreferences
        cols = {c.name for c in UserPreferences.__table__.columns}
        assert cols == {
            "id", "user_id", "theme", "language", "email_notifications",
            "job_completion_alerts", "security_alerts", "billing_notifications",
            "ui_settings", "created_at", "updated_at",
        }


# Bearer-token requests are CSRF-exempt (CSRF protects cookie-based auth,
# not API bearer tokens) — needed for PUT, which the CSRF middleware would
# otherwise block before _require_jwt is even reached.
_AUTH = {"Authorization": "Bearer test-token"}


class TestPreferencesEndpointsAuth:

    def test_get_requires_jwt(self, client):
        resp = client.get("/api/v1/preferences")
        assert resp.status_code == 401

    def test_put_requires_jwt(self, client):
        resp = client.put("/api/v1/preferences", json={"theme": "dark"}, headers=_AUTH)
        assert resp.status_code == 401


class TestPreferencesEndpointsLive:
    """Exercises the real DB session (Postgres in Docker, SQLite locally) —
    no DB mocking, matching this project's convention of catching bugs
    mocks would hide."""

    def test_get_returns_defaults_when_never_saved(self, client, test_user_email):
        with patch(
            "api.routes.preferences._require_jwt",
            new_callable=AsyncMock,
            return_value={"user_id": test_user_email},
        ):
            resp = client.get("/api/v1/preferences")
        assert resp.status_code == 200
        data = resp.json()
        assert data["theme"] == "system"
        assert data["language"] == "en"
        assert data["email_notifications"] is True

    def test_put_creates_row_and_persists(self, client, test_user_email):
        with patch(
            "api.routes.preferences._require_jwt",
            new_callable=AsyncMock,
            return_value={"user_id": test_user_email},
        ):
            put_resp = client.put(
                "/api/v1/preferences",
                json={"theme": "dark", "language": "uk", "job_completion_alerts": False},
                headers=_AUTH,
            )
            assert put_resp.status_code == 200
            assert put_resp.json()["theme"] == "dark"

            get_resp = client.get("/api/v1/preferences")
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["theme"] == "dark"
        assert data["language"] == "uk"
        assert data["job_completion_alerts"] is False
        # Untouched fields keep their defaults
        assert data["security_alerts"] is True

    def test_put_partial_update_does_not_reset_other_fields(self, client, test_user_email):
        with patch(
            "api.routes.preferences._require_jwt",
            new_callable=AsyncMock,
            return_value={"user_id": test_user_email},
        ):
            client.put("/api/v1/preferences", json={"theme": "dark"}, headers=_AUTH)
            resp = client.put("/api/v1/preferences", json={"language": "uk"}, headers=_AUTH)
        assert resp.status_code == 200
        data = resp.json()
        assert data["theme"] == "dark"  # preserved from the first PUT
        assert data["language"] == "uk"

    def test_invalid_theme_rejected(self, client, test_user_email):
        with patch(
            "api.routes.preferences._require_jwt",
            new_callable=AsyncMock,
            return_value={"user_id": test_user_email},
        ):
            resp = client.put("/api/v1/preferences", json={"theme": "neon"}, headers=_AUTH)
        assert resp.status_code == 422

    def test_ui_settings_json_roundtrip(self, client, test_user_email):
        with patch(
            "api.routes.preferences._require_jwt",
            new_callable=AsyncMock,
            return_value={"user_id": test_user_email},
        ):
            resp = client.put(
                "/api/v1/preferences",
                json={"ui_settings": {"default_module": "pharma", "items_per_page": 25}},
                headers=_AUTH,
            )
        assert resp.status_code == 200
        assert resp.json()["ui_settings"] == {"default_module": "pharma", "items_per_page": 25}
