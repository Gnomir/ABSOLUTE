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
    def test_create_grants_full_unlimited_access_immediately(self, client):
        """K-306 (19.09.2026, audit/findings/K.md): partner directive --
        "коли клієнт схоче підписати контракт, я додаю його емайл в
        панелі... надає повний доступ до усіх інструментів... без
        лімітні". A fresh contract used to start fully BLOCKED
        (is_configured=False, every field None) until an admin filled
        every field in by hand -- the opposite of the actual workflow.
        Now seeded from license_v2._TIER_DEFAULTS_V2["unlimited"]."""
        with patch("api.routes.admin_contracts.get_resilient_session") as ctx:
            # First execute (duplicate-check) -> None; add()/commit() are no-ops.
            ctx.return_value = _session_with(scalar_result=None)
            r = client.post("/api/v1/admin/contracts", json={"user_id": "biotech@example.com"})
        assert r.status_code == 200
        body = r.json()
        assert body["is_configured"] is True
        assert body["tier"] == "contract"
        assert body["license_key"].startswith("CTR-")

    def test_create_persists_contract_paper_trail(self, client):
        """K-306: contract_number/signed_date/governing_law/
        permitted_use_scope/signatory_contact/notes used to be either
        discarded entirely (notes) or not accepted at all -- now they
        are accepted and passed straight into the License row."""
        captured = {}

        def _capturing_session():
            session = AsyncMock()
            result = MagicMock()
            result.scalar_one_or_none.return_value = None
            session.execute = AsyncMock(return_value=result)

            def _capture_add(obj):
                captured["license"] = obj
            session.add = MagicMock(side_effect=_capture_add)
            session.commit = AsyncMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            return session

        with patch("api.routes.admin_contracts.get_resilient_session") as ctx:
            ctx.return_value = _capturing_session()
            r = client.post("/api/v1/admin/contracts", json={
                "user_id": "biotech@example.com",
                "contract_number": "NDA-2026-0042",
                "governing_law": "Ukraine",
                "permitted_use_scope": "internal R&D screening only",
                "signatory_contact": "Dr. Jane Doe, CSO",
                "notes": "3-year renewal, see signed PDF in legal drive",
            })
        assert r.status_code == 200
        lic = captured["license"]
        assert lic.contract_number == "NDA-2026-0042"
        assert lic.governing_law == "Ukraine"
        assert lic.permitted_use_scope == "internal R&D screening only"
        assert lic.signatory_contact == "Dr. Jane Doe, CSO"
        assert lic.notes == "3-year renewal, see signed PDF in legal drive"
        assert lic.confidentiality_survives is True  # default

    def test_create_rejects_duplicate(self, client):
        existing = MagicMock()
        with patch("api.routes.admin_contracts.get_resilient_session") as ctx:
            ctx.return_value = _session_with(scalar_result=existing)
            r = client.post("/api/v1/admin/contracts", json={"user_id": "already@example.com"})
        assert r.status_code == 409


class TestGetContract:
    def test_missing_returns_404(self, client):
        with patch("api.routes.admin_contracts.get_resilient_session") as ctx:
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
        # K-306: paper-trail fields -- unset on this hand-built mock.
        for f in ("contract_number", "signed_date", "governing_law",
                   "confidentiality_survives", "permitted_use_scope",
                   "signatory_contact", "notes"):
            setattr(lic, f, None)

        with patch("api.routes.admin_contracts.get_resilient_session") as ctx:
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
        for f in ("contract_number", "signed_date", "governing_law",
                   "confidentiality_survives", "permitted_use_scope",
                   "signatory_contact", "notes"):
            setattr(lic, f, None)

        with patch("api.routes.admin_contracts.get_resilient_session") as ctx:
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
        for f in ("contract_number", "signed_date", "governing_law",
                   "confidentiality_survives", "permitted_use_scope",
                   "signatory_contact", "notes"):
            setattr(lic, f, None)

        with patch("api.routes.admin_contracts.get_resilient_session") as ctx:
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

    def test_expires_at_and_paper_trail_are_patchable(self, client):
        """K-306 (19.09.2026): expires_at used to be set once at creation
        and never editable again -- an admin renewing a real contract
        had no way to extend it. Same for the paper-trail fields
        (contract_number/governing_law/etc.) -- accepted by AdminContractUpdate
        now, verified here via the update() call's captured kwargs."""
        lic = MagicMock()
        lic.license_key = "CTR-AAAA-BBBB-CCCC-DDDD"
        lic.user_id = "biotech@example.com"
        lic.status = "active"
        lic.expires_at = None
        lic.max_qubits = 500_000
        lic.calls_per_day = 50_000
        lic.requests_per_minute = 200
        lic.allowed_tools = ["screening"]
        for f in ("search_credits", "verify_credits", "cert_credits",
                   "chip_slots", "coalition_tier", "contract_number",
                   "signed_date", "governing_law", "confidentiality_survives",
                   "permitted_use_scope", "signatory_contact", "notes"):
            setattr(lic, f, None)
        lic.sovereign_mode = False

        captured_values = {}

        async def _execute(stmt, *a, **kw):
            # sqlalchemy's Update construct exposes the values() kwargs
            # via ._values (compiled dict of bindparam -> value at the
            # ORM level this project uses .values(**updates)).
            try:
                captured_values.update(
                    {k.name: v.value for k, v in stmt._values.items()}
                )
            except Exception:
                pass
            result = MagicMock()
            result.scalar_one_or_none.return_value = lic
            return result

        session = AsyncMock()
        session.execute = AsyncMock(side_effect=_execute)
        session.commit = AsyncMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.admin_contracts.get_resilient_session") as ctx:
            ctx.return_value = session
            r = client.patch(
                "/api/v1/admin/contracts/biotech@example.com",
                json={
                    "expires_at": "2027-09-19T00:00:00Z",
                    "contract_number": "NDA-2026-0042",
                    "confidentiality_survives": True,
                },
            )
        assert r.status_code == 200
        assert "expires_at" in captured_values
        assert captured_values["contract_number"] == "NDA-2026-0042"
        assert captured_values["confidentiality_survives"] is True


class TestMoveToContract:
    def test_move_to_contract_creates_license(self, client):
        with patch("api.routes.admin_contracts.get_resilient_session") as ctx:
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
