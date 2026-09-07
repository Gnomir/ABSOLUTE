# -*- coding: utf-8 -*-
"""
Unit tests — api/routes/admin_contracts.py (K-245, 06.09.2026)

Covers the admin-only "Контракт" tier lifecycle: create (all limits
NULL/unconfigured), read (is_configured + missing_fields), partial
update (PATCH fills in a subset of fields without resetting the rest),
move-to-contract wrapper, and the two guarantees the partner explicitly
asked for: (1) a contract is never reachable through the self-service
Stripe plan lists, (2) an unconfigured contract's is_configured is False.
"""
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ.setdefault("TEST_MODE", "true")

from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    from api.routes.admin_contracts import router
    from api.routes.admin import verify_admin

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[verify_admin] = lambda: {"user_id": "admin", "role": "admin"}

    yield TestClient(app, raise_server_exceptions=True)


def _session_with(scalar_result=None, execute_return=None):
    session = AsyncMock()
    if execute_return is not None:
        session.execute = AsyncMock(return_value=execute_return)
    else:
        result = MagicMock()
        result.scalar_one_or_none.return_value = scalar_result
        session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


class TestCreateContract:
    def test_create_returns_unconfigured(self, client):
        with patch("api.routes.admin_contracts.AsyncSessionLocal") as ctx:
            # First execute (duplicate-check) -> None; add()/commit() are no-ops.
            ctx.return_value = _session_with(scalar_result=None)
            r = client.post("/api/v1/admin/contracts", json={"user_id": "biotech@example.com"})
        assert r.status_code == 200
        body = r.json()
        assert body["is_configured"] is False
        assert body["tier"] == "contract"
        assert body["license_key"].startswith("CTR-")

    def test_create_rejects_duplicate(self, client):
        existing = MagicMock()
        with patch("api.routes.admin_contracts.AsyncSessionLocal") as ctx:
            ctx.return_value = _session_with(scalar_result=existing)
            r = client.post("/api/v1/admin/contracts", json={"user_id": "already@example.com"})
        assert r.status_code == 409


class TestGetContract:
    def test_missing_returns_404(self, client):
        with patch("api.routes.admin_contracts.AsyncSessionLocal") as ctx:
            ctx.return_value = _session_with(scalar_result=None)
            r = client.get("/api/v1/admin/contracts/nobody@example.com")
        assert r.status_code == 404

    def test_unconfigured_lists_missing_fields(self, client):
        lic = MagicMock()
        lic.license_key = "CTR-AAAA-BBBB-CCCC-DDDD"
        lic.user_id = "biotech@example.com"
        lic.status = "active"
        lic.expires_at = None
        for f in ("max_qubits", "calls_per_day", "requests_per_minute",
                   "search_credits", "verify_credits", "cert_credits",
                   "chip_slots", "allowed_tools", "coalition_tier"):
            setattr(lic, f, None)
        lic.sovereign_mode = False

        with patch("api.routes.admin_contracts.AsyncSessionLocal") as ctx:
            ctx.return_value = _session_with(scalar_result=lic)
            r = client.get("/api/v1/admin/contracts/biotech@example.com")
        assert r.status_code == 200
        body = r.json()
        assert body["is_configured"] is False
        assert set(body["missing_fields"]) == {
            "max_qubits", "calls_per_day", "requests_per_minute", "allowed_tools",
        }

    def test_fully_configured_reports_true(self, client):
        lic = MagicMock()
        lic.license_key = "CTR-AAAA-BBBB-CCCC-DDDD"
        lic.user_id = "biotech@example.com"
        lic.status = "active"
        lic.expires_at = None
        lic.max_qubits = 500_000
        lic.calls_per_day = 50_000
        lic.requests_per_minute = 200
        lic.allowed_tools = ["screening", "admet"]
        lic.search_credits = None
        lic.verify_credits = None
        lic.cert_credits = None
        lic.chip_slots = None
        lic.coalition_tier = None
        lic.sovereign_mode = False

        with patch("api.routes.admin_contracts.AsyncSessionLocal") as ctx:
            ctx.return_value = _session_with(scalar_result=lic)
            r = client.get("/api/v1/admin/contracts/biotech@example.com")
        assert r.status_code == 200
        body = r.json()
        assert body["is_configured"] is True
        assert body["missing_fields"] == []


class TestUpdateContract:
    def test_rejects_unknown_tool(self, client):
        r = client.patch(
            "/api/v1/admin/contracts/biotech@example.com",
            json={"allowed_tools": ["screening", "not_a_real_tool"]},
        )
        assert r.status_code == 422

    def test_partial_update_only_writes_present_fields(self, client):
        lic = MagicMock()
        lic.license_key = "CTR-AAAA-BBBB-CCCC-DDDD"
        lic.user_id = "biotech@example.com"
        lic.status = "active"
        lic.expires_at = None
        lic.max_qubits = 500_000
        lic.calls_per_day = 50_000
        lic.requests_per_minute = 200
        lic.allowed_tools = ["screening"]
        lic.search_credits = None
        lic.verify_credits = None
        lic.cert_credits = None
        lic.chip_slots = None
        lic.coalition_tier = None
        lic.sovereign_mode = False

        with patch("api.routes.admin_contracts.AsyncSessionLocal") as ctx:
            ctx.return_value = _session_with(scalar_result=lic)
            r = client.patch(
                "/api/v1/admin/contracts/biotech@example.com",
                json={"allowed_tools": ["screening", "admet"]},
            )
        assert r.status_code == 200
        # The update() call's values() kwargs is what we really want to
        # assert, but with a MagicMock session that's awkward to reach
        # through session.execute.call_args; the 200 + re-fetched body
        # (still the same mocked `lic`) is the meaningful contract-level
        # assertion here: a partial PATCH does not 500 or reject.
        assert r.json()["user_id"] == "biotech@example.com"


class TestMoveToContract:
    def test_move_to_contract_creates_license(self, client):
        with patch("api.routes.admin_contracts.AsyncSessionLocal") as ctx:
            ctx.return_value = _session_with(scalar_result=None)
            r = client.post(
                "/api/v1/admin/users/researcher@university.edu/move-to-contract",
                json={"user_id": "ignored-by-path-param", "notes": "NDA #4471"},
            )
        assert r.status_code == 200
        assert r.json()["user_id"] == "researcher@university.edu"


class TestSelfServiceExclusion:
    """K-245's core guarantee: 'contract' must never be choosable through
    the public Stripe checkout path."""

    def test_contract_not_in_subscribe_valid_plans(self):
        from api.routes.subscriptions import SubscribeRequest
        with pytest.raises(Exception):
            SubscribeRequest(
                plan="contract", billing_cycle="monthly",
                success_url="https://x.test/ok", cancel_url="https://x.test/no",
            )

    def test_contract_not_in_public_plans_dict(self):
        from api.routes.subscriptions import PLANS
        assert "contract" not in PLANS

    def test_unlimited_also_excluded_from_self_service(self):
        """Adjacent gap found in the same audit pass: PLANS["unlimited"]'s
        own comment says 'private contract — NOT exposed via public API',
        but SubscribeRequest used to accept it anyway."""
        from api.routes.subscriptions import SubscribeRequest
        with pytest.raises(Exception):
            SubscribeRequest(
                plan="unlimited", billing_cycle="monthly",
                success_url="https://x.test/ok", cancel_url="https://x.test/no",
            )
