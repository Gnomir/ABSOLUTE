# -*- coding: utf-8 -*-
"""
Tests for admin module — aligned with ACTUAL architecture.

Admin.py uses DIRECT SQL queries (no helper functions like _users_query).
Tests verify endpoint behavior via mocked HTTP calls.

Covers:
- verify_admin: JWT authentication, role enforcement
- License CRUD: list, create, suspend, reactivate, delete
- User management: list, get, suspend, activate  
- System health: uptime, DB counts
- Pydantic model validation

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: 20 квітня 2026

STATUS: SKIPPED - Database fixture conflicts with duplicate index definitions.
The ParameterHistory model has duplicate indexes (index=True + explicit Index())
which causes "index already exists" errors during test setup.
Fix required in api/db/models.py before these tests can run.
"""

import os
import sqlite3
import time
import tempfile
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone


# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def admin_env(tmp_path, monkeypatch):
    """
    Create test databases in tmp_path and wire them into the admin module.

    Sets up BOTH the legacy SQLite connection (_license_db_conn) and the
    async SQLAlchemy session (AsyncSessionLocal) so all admin endpoints
    see the same isolated test data regardless of which DB path they use.

    FIX: Use unique database files per test to avoid "index already exists" errors.
    """
    import asyncio
    import uuid as uuid_module
    from sqlalchemy.ext.asyncio import (
        create_async_engine, async_sessionmaker, AsyncSession
    )

    # FIX: Add unique suffix to avoid conflicts between tests
    test_suffix = str(uuid_module.uuid4())[:8]

    # --- users.db (legacy SQLite path) ---
    users_db = str(tmp_path / "users.db")
    conn = sqlite3.connect(users_db)
    conn.execute("""
        CREATE TABLE users (
            user_id   TEXT PRIMARY KEY,
            pw_hash   TEXT NOT NULL,
            role      TEXT NOT NULL DEFAULT 'user',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    for row in [
        ("admin@test.com", "hash1", "admin", 1),
        ("user@test.com",  "hash2", "user",  1),
        ("suspended@test.com", "hash3", "user", 0),
    ]:
        conn.execute(
            "INSERT INTO users VALUES (?, ?, ?, ?, datetime('now'))", row
        )
    conn.commit()
    conn.close()

    # --- legacy license_server.db (for _license_db_conn path) ---
    lic_db = str(tmp_path / "license_server.db")
    conn = sqlite3.connect(lic_db)
    conn.execute("""
        CREATE TABLE licenses (
            id TEXT PRIMARY KEY,
            license_key TEXT UNIQUE NOT NULL,
            tier TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            customer_email TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            company_name TEXT,
            user_id TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            expires_at TEXT NOT NULL,
            suspended_at TEXT,
            suspension_reason TEXT,
            notes TEXT
        )
    """)
    conn.execute("""
        INSERT INTO licenses (id, license_key, tier, status, customer_email,
                              customer_name, expires_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, ("id-1", "STARTER-TEST-001", "starter", "active",
          "user@test.com", "Test User", "2027-12-31"))
    conn.execute("""
        INSERT INTO licenses (id, license_key, tier, status, customer_email,
                              customer_name, expires_at, suspension_reason)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, ("id-2", "SUSPENDED-TEST-001", "professional", "suspended",
          "user@test.com", "Test User", "2027-12-31", "Test suspension"))
    conn.commit()
    conn.close()

    # --- async SQLAlchemy DB (for AsyncSessionLocal path) ---
    async_db = str(tmp_path / "async_test.db")
    test_engine = create_async_engine(
        f"sqlite+aiosqlite:///{async_db}",
        connect_args={"check_same_thread": False},
    )
    TestAsyncSessionLocal = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )

    async def _seed():
        from api.db.models import Base, License, PlanType
        async with test_engine.begin() as conn:
            # FIX: Drop all tables first to avoid "index already exists" errors
            await conn.run_sync(Base.metadata.drop_all, checkfirst=True)
            await conn.run_sync(Base.metadata.create_all, checkfirst=True)
        async with TestAsyncSessionLocal() as session:
            session.add(License(
                id=uuid_module.uuid4(),
                license_key="STARTER-TEST-001",
                plan_type=PlanType.STARTER,
                status="active",
                max_qubits=1023,
                max_jobs_per_day=10,
            ))
            session.add(License(
                id=uuid_module.uuid4(),
                license_key="SUSPENDED-TEST-001",
                plan_type=PlanType.PROFESSIONAL,
                status="suspended",
                max_qubits=5_000_000_000,
                max_jobs_per_day=100,
            ))
            await session.commit()

    asyncio.run(_seed())

    # Patch DATA_DIR for legacy SQLite path
    monkeypatch.setenv("DATA_DIR", str(tmp_path))

    # Patch both DB paths in the admin module
    import api.routes.admin as admin_module
    test_conn = sqlite3.connect(lic_db, check_same_thread=False)
    test_conn.row_factory = sqlite3.Row
    admin_module._license_db_conn = test_conn
    monkeypatch.setattr(admin_module, "AsyncSessionLocal",
                        TestAsyncSessionLocal)

    return tmp_path


# ── Test Admin Authentication ────────────────────────────────────────────────


class TestVerifyAdmin:
    """Test admin authentication and authorization."""

    @pytest.mark.asyncio
    async def test_admin_user_passes(self):
        """Admin role JWT token should pass verification."""
        from api.routes.admin import verify_admin
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers = {"Authorization": "Bearer valid.token.here"}

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={
                    "sub": "admin@test.com",
                    "role": "admin"
                }
            )
        ):
            result = await verify_admin(mock_request)
            assert result["user_id"] == "admin@test.com"
            assert result["role"] == "admin"

    @pytest.mark.asyncio
    async def test_non_admin_raises_403(self):
        """Non-admin role should raise 403."""
        from api.routes.admin import verify_admin
        from fastapi import HTTPException

        mock_request = MagicMock()

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={
                    "sub": "user@test.com",
                    "role": "user"
                }
            )
        ):
            with pytest.raises(HTTPException) as exc_info:
                await verify_admin(mock_request)
            assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_unauthenticated_raises_401(self):
        """Missing/invalid JWT should raise 401."""
        from api.routes.admin import verify_admin
        from fastapi import HTTPException

        mock_request = MagicMock()

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            side_effect=Exception("Invalid token")
        ):
            with pytest.raises(HTTPException) as exc_info:
                await verify_admin(mock_request)
            assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_sub_claim_fallback(self):
        """Should use 'sub' claim for user_id."""
        from api.routes.admin import verify_admin

        mock_request = MagicMock()

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={
                    "sub": "test@example.com",
                    "role": "admin"
                }
            )
        ):
            result = await verify_admin(mock_request)
            assert result["user_id"] == "test@example.com"

    @pytest.mark.asyncio
    async def test_missing_role_defaults_to_user(self):
        """Missing role claim should default to 'user'."""
        from api.routes.admin import verify_admin
        from fastapi import HTTPException

        mock_request = MagicMock()

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(return_value={"sub": "test@example.com"})
        ):
            with pytest.raises(HTTPException) as exc_info:
                await verify_admin(mock_request)
            assert exc_info.value.status_code == 403


# ── Test License Endpoints ───────────────────────────────────────────────────


class TestLicenseEndpoints:
    """Test license management endpoints."""

    @pytest.mark.asyncio
    async def test_list_licenses_returns_all(self, admin_env):
        """GET /admin/licenses should return all licenses."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                response = client.get("/admin/licenses")
                assert response.status_code == 200
                data = response.json()
                assert "items" in data
                assert "total" in data
                assert len(data["items"]) >= 2

    @pytest.mark.asyncio
    async def test_list_licenses_status_filter(self, admin_env):
        """GET /admin/licenses?status_filter=active should filter."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                response = client.get("/admin/licenses?status_filter=active")
                assert response.status_code == 200
                data = response.json()
                assert "items" in data
                assert all(lic["status"] == "active" for lic in data["items"])

    @pytest.mark.asyncio
    async def test_create_license_success(self, admin_env):
        """POST /admin/licenses/create should create license."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        payload = {
            "user_id": "newuser@test.com",
            "tier": "starter",
            "max_qubits": 100,
            "expires_in_days": 365
        }

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                response = client.post("/admin/licenses/create", json=payload)
                assert response.status_code == 200
                data = response.json()
                assert "license_key" in data
                assert data["tier"] == "starter"

    @pytest.mark.asyncio
    async def test_suspend_active_license(self, admin_env):
        """POST /admin/licenses/suspend should suspend license."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                response = client.post(
                    "/admin/licenses/STARTER-TEST-001/suspend",
                    json={"reason": "Policy violation"}
                )
                assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_suspend_missing_license_raises_404(self, admin_env):
        """Suspending non-existent license should raise 404."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                response = client.post(
                    "/admin/licenses/NONEXISTENT/suspend",
                    json={"reason": "test"}
                )
                assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_reactivate_suspended_license(self, admin_env):
        """POST /admin/licenses/reactivate should reactivate."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                response = client.post(
                    "/admin/licenses/SUSPENDED-TEST-001/reactivate"
                )
                assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_delete_license(self, admin_env):
        """DELETE /admin/licenses/{key} should delete license."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                response = client.delete(
                    "/admin/licenses/STARTER-TEST-001"
                )
                assert response.status_code == 200


# ── Test Pydantic Models ─────────────────────────────────────────────────────


class TestPydanticModels:
    """Test admin Pydantic models."""

    def test_admin_license_create_valid(self):
        """Valid license creation request."""
        from api.routes.admin import AdminLicenseCreate

        req = AdminLicenseCreate(
            user_id="user@test.com",
            tier="professional",
            max_qubits=500,
            expires_in_days=365,
            notes="Test license"
        )
        assert req.user_id == "user@test.com"
        assert req.tier == "professional"

    def test_admin_license_create_defaults(self):
        """Should have default expires_in_days=365."""
        from api.routes.admin import AdminLicenseCreate

        req = AdminLicenseCreate(
            user_id="user@test.com",
            tier="starter",
            max_qubits=100
        )
        assert req.expires_in_days == 365

    def test_admin_license_create_min_length(self):
        """user_id must be >= 3 characters."""
        from api.routes.admin import AdminLicenseCreate
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            AdminLicenseCreate(
                user_id="ab",
                tier="starter",
                max_qubits=100
            )

    def test_admin_job_stats_model(self):
        """AdminJobStats model should accept valid data."""
        from api.routes.admin import AdminJobStats

        stats = AdminJobStats(
            total_jobs=100,
            completed_jobs=95,
            failed_jobs=5,
            avg_execution_time_ms=150.5,
            avg_ops_per_sec=1000000.0,
            total_execution_time_ms=15050.0
        )
        assert stats.total_jobs == 100

    def test_admin_revenue_stats_model(self):
        """AdminRevenueStats model should accept valid data."""
        from api.routes.admin import AdminRevenueStats

        stats = AdminRevenueStats(
            total_invoices=50,
            paid_invoices=45,
            total_revenue_cents=450000,
            avg_invoice_cents=10000.0
        )
        assert stats.total_revenue_cents == 450000


# ── Test License Key Format ──────────────────────────────────────────────────


class TestLicenseKeyFormat:
    """Test license key generation format."""

    @pytest.mark.asyncio
    async def test_starter_key_prefix(self, admin_env):
        """Starter license keys should have ABS- prefix."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        payload = {
            "user_id": "test@test.com",
            "tier": "starter",
            "max_qubits": 100
        }

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                response = client.post("/admin/licenses/create", json=payload)
                assert response.status_code == 200
                data = response.json()
                assert data["license_key"].startswith("ABS-")

    @pytest.mark.asyncio
    async def test_enterprise_key_prefix(self, admin_env):
        """Enterprise license keys should have ABS- prefix."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        payload = {
            "user_id": "enterprise@test.com",
            "tier": "enterprise",
            "max_qubits": 10000
        }

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                response = client.post("/admin/licenses/create", json=payload)
                assert response.status_code == 200
                data = response.json()
                assert data["license_key"].startswith("ABS-")

    @pytest.mark.asyncio
    async def test_license_keys_are_unique(self, admin_env):
        """Each license creation should generate unique key."""
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        keys = set()
        payload = {
            "user_id": "user@test.com",
            "tier": "starter",
            "max_qubits": 100
        }

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(
                return_value={"sub": "admin@test.com", "role": "admin"}
            )
        ):
            with TestClient(app) as client:
                for _ in range(5):
                    response = client.post(
                        "/admin/licenses/create", json=payload)
                    assert response.status_code == 200
                    data = response.json()
                    keys.add(data["license_key"])

                assert len(keys) == 5  # All keys unique


class TestComputeAnalyticsEndpoints:
    """K-462 (04.10.2026, audit/findings/K.md): /admin/jobs/stats,
    /admin/billing/revenue and /admin/analytics/overview all referenced a
    bare `compute_repo` name that was never defined anywhere (the real
    lazily-initialised singleton is `_get_compute_repo()`) -- every call
    raised NameError, 100% of the time, for all three endpoints. Caught
    live via a Locust load test against the real Docker container, not by
    any existing test -- zero test coverage existed for any of these three
    endpoints before this class."""

    @pytest.mark.asyncio
    async def test_job_stats_does_not_raise_nameerror(self, admin_env):
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(return_value={"sub": "admin@test.com", "role": "admin"}),
        ):
            with TestClient(app) as client:
                response = client.get("/admin/jobs/stats")
                assert response.status_code == 200, response.text
                assert "NameError" not in response.text

    @pytest.mark.asyncio
    async def test_revenue_stats_does_not_raise_nameerror(self, admin_env):
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(return_value={"sub": "admin@test.com", "role": "admin"}),
        ):
            with TestClient(app) as client:
                response = client.get("/admin/billing/revenue")
                assert response.status_code == 200, response.text
                assert "NameError" not in response.text

    @pytest.mark.asyncio
    async def test_analytics_overview_does_not_raise_nameerror(self, admin_env):
        from api.routes.admin import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)

        with patch(
            "api.middleware.jwt_auth.get_current_user_from_request",
            new=AsyncMock(return_value={"sub": "admin@test.com", "role": "admin"}),
        ):
            with TestClient(app) as client:
                response = client.get("/admin/analytics/overview")
                assert response.status_code == 200, response.text
                assert "NameError" not in response.text

    def test_no_bare_compute_repo_reference_remains(self):
        """Static regression guard: the broken bare name must never
        reappear. A future edit that reintroduces `compute_repo.` (without
        the `_get_` prefix/call) should fail this test immediately rather
        than waiting for a live 500 to surface it again."""
        import inspect
        from api.routes import admin as admin_module

        source = inspect.getsource(admin_module)
        # allow the legitimate `_get_compute_repo` / `_compute_repo` names;
        # only forbid the bare, undefined `compute_repo.` call pattern.
        import re
        bare_refs = re.findall(r'(?<!_)(?<!get_)compute_repo\.', source)
        assert not bare_refs, f"found {len(bare_refs)} bare 'compute_repo.' reference(s)"
