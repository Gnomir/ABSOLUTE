# -*- coding: utf-8 -*-
"""
Unit tests — AI Training Marketplace (Phase 3)
Tests: credit packages, balance, consume endpoints, LicenseV2 extension
"""
import os
import sys
import pytest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from fastapi.testclient import TestClient


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    with patch.dict(os.environ, {"TEST_MODE": "true", "ALLOWED_ORIGINS": "http://localhost"}):
        from api.gateway import create_app
        app = create_app()
    return TestClient(app, raise_server_exceptions=True,
                      headers={"Origin": "http://localhost"})


# ── LicenseV2 extension tests ─────────────────────────────────────────────────

class TestLicenseV2Extension:
    def test_search_credits_in_starter(self):
        from api.utils.license_v2 import LicenseV2
        lic = LicenseV2.from_state({"tier": "starter", "valid": True})
        assert lic.search_credits == 50

    def test_search_credits_in_professional(self):
        from api.utils.license_v2 import LicenseV2
        lic = LicenseV2.from_state({"tier": "professional", "valid": True})
        assert lic.search_credits == 1_000

    def test_cert_credits_in_starter(self):
        from api.utils.license_v2 import LicenseV2
        lic = LicenseV2.from_state({"tier": "starter", "valid": True})
        assert lic.cert_credits == 1

    def test_cert_credits_in_enterprise(self):
        from api.utils.license_v2 import LicenseV2
        lic = LicenseV2.from_state({"tier": "enterprise", "valid": True})
        assert lic.cert_credits == 100

    def test_unlimited_tier_has_minus_one(self):
        from api.utils.license_v2 import LicenseV2
        lic = LicenseV2.from_state({"tier": "unlimited", "valid": True})
        assert lic.search_credits == -1
        assert lic.cert_credits == -1
        assert lic.verify_credits == -1

    def test_to_dict_includes_new_fields(self):
        from api.utils.license_v2 import LicenseV2
        lic = LicenseV2.from_state({"tier": "professional", "valid": True})
        d = lic.to_dict()
        assert "search_credits" in d
        assert "cert_credits" in d
        assert d["search_credits"] == 1_000
        assert d["cert_credits"] == 10

    def test_all_tiers_have_search_credits(self):
        from api.utils.license_v2 import LicenseV2, _TIER_DEFAULTS_V2
        for tier in _TIER_DEFAULTS_V2:
            assert "search_credits" in _TIER_DEFAULTS_V2[tier], f"Missing search_credits in {tier}"
            assert "cert_credits" in _TIER_DEFAULTS_V2[tier], f"Missing cert_credits in {tier}"


class TestCreditConsumption:
    @pytest.mark.asyncio
    async def test_search_credit_unlimited_always_allowed(self):
        from api.utils.license_v2 import LicenseV2, check_and_consume_search_credit
        lic = LicenseV2.from_state({"tier": "unlimited", "valid": True})
        allowed, remaining = await check_and_consume_search_credit("test-key", lic)
        assert allowed is True
        assert remaining == -1

    @pytest.mark.asyncio
    async def test_search_credit_zero_blocked(self):
        from api.utils.license_v2 import LicenseV2, check_and_consume_search_credit
        lic = LicenseV2.from_state({"tier": "starter", "valid": True,
                                    "search_credits": 0})
        allowed, remaining = await check_and_consume_search_credit("test-key", lic)
        assert allowed is False
        assert remaining == 0

    @pytest.mark.asyncio
    async def test_cert_credit_unlimited_allowed(self):
        from api.utils.license_v2 import LicenseV2, check_and_consume_cert_credit
        lic = LicenseV2.from_state({"tier": "unlimited", "valid": True})
        allowed, remaining = await check_and_consume_cert_credit("test-key", lic)
        assert allowed is True
        assert remaining == -1

    @pytest.mark.asyncio
    async def test_cert_credit_zero_blocked(self):
        from api.utils.license_v2 import LicenseV2, check_and_consume_cert_credit
        lic = LicenseV2.from_state({"tier": "starter", "valid": True,
                                    "cert_credits": 0})
        allowed, remaining = await check_and_consume_cert_credit("test-key", lic)
        assert allowed is False

    @pytest.mark.asyncio
    async def test_balance_unlimited_tier(self):
        from api.utils.license_v2 import LicenseV2, get_marketplace_balance
        lic = LicenseV2.from_state({"tier": "unlimited", "valid": True})
        bal = await get_marketplace_balance("test-key", lic)
        assert bal["search"]["unlimited"] is True
        assert bal["verify"]["unlimited"] is True
        assert bal["cert"]["unlimited"] is True

    @pytest.mark.asyncio
    async def test_balance_starter_has_limits(self):
        from api.utils.license_v2 import LicenseV2, get_marketplace_balance
        lic = LicenseV2.from_state({"tier": "starter", "valid": True})
        bal = await get_marketplace_balance("test-key", lic)
        assert bal["search"]["total"] == 50
        assert bal["verify"]["total"] == 100
        assert bal["cert"]["total"] == 1
        assert bal["tier"] == "starter"


# ── API endpoint tests ────────────────────────────────────────────────────────

class TestMarketplaceEndpoints:
    def test_packages_public_no_auth(self, client):
        r = client.get("/api/v1/marketplace/packages")
        assert r.status_code == 200
        body = r.json()
        assert "packages" in body
        assert len(body["packages"]) >= 6

    def test_packages_have_all_types(self, client):
        r = client.get("/api/v1/marketplace/packages")
        types = {p["type"] for p in r.json()["packages"]}
        assert "search" in types
        assert "verify" in types
        assert "cert" in types
        assert "bundle" in types

    def test_packages_have_charity_note(self, client):
        r = client.get("/api/v1/marketplace/packages")
        assert "Come Back Alive" in r.json()["charity_note"]

    def test_tiers_public(self, client):
        r = client.get("/api/v1/marketplace/tiers")
        assert r.status_code == 200
        tiers = r.json()["tiers"]
        names = [t["tier"] for t in tiers]
        assert "starter" in names
        assert "professional" in names
        assert "enterprise" in names
        assert "unlimited" in names

    def test_tiers_show_credits(self, client):
        r = client.get("/api/v1/marketplace/tiers")
        starter = next(t for t in r.json()["tiers"] if t["tier"] == "starter")
        assert starter["search_credits"] == 50
        assert starter["cert_credits"] == 1

    def test_consume_search_no_license(self, client):
        r = client.post("/api/v1/marketplace/consume-search",
                        json={"license_key": "UNLIMITED-TEST-KEY-DEV"})
        # No license in state → fallback to starter tier → optimistic allow
        assert r.status_code in (200, 429)

    def test_consume_verify_no_license(self, client):
        r = client.post("/api/v1/marketplace/consume-verify",
                        json={"license_key": "UNLIMITED-TEST-KEY-DEV"})
        assert r.status_code in (200, 429)

    def test_consume_cert_no_license(self, client):
        r = client.post("/api/v1/marketplace/consume-cert",
                        json={"license_key": "UNLIMITED-TEST-KEY-DEV",
                              "task_label": "finance_system_v1"})
        assert r.status_code in (200, 429)

    def test_consume_response_structure(self, client):
        r = client.post("/api/v1/marketplace/consume-search",
                        json={"license_key": "UNLIMITED-TEST-KEY-DEV"})
        if r.status_code == 200:
            body = r.json()
            assert "allowed" in body
            assert "credit_type" in body
            assert body["credit_type"] == "search"
            assert "remaining" in body
            assert "unlimited" in body

    def test_balance_requires_license(self, client):
        # TEST_MODE bypass always injects a valid license state, so we mock
        # _build_license directly to simulate the "no license" production path.
        with patch("api.routes.marketplace._build_license",
                   return_value=(None, "Valid license required. Include X-License-Key header.")):
            r = client.get("/api/v1/marketplace/balance")
        assert r.status_code == 401

    def test_package_search_100_pricing(self, client):
        r = client.get("/api/v1/marketplace/packages")
        pkg = next(p for p in r.json()["packages"] if p["id"] == "search_100")
        assert pkg["quantity"] == 100
        assert pkg["price_usd"] == 9.00
        assert pkg["per_unit_usd"] == pytest.approx(0.09)

    def test_package_cert_1_pricing(self, client):
        r = client.get("/api/v1/marketplace/packages")
        pkg = next(p for p in r.json()["packages"] if p["id"] == "cert_1")
        assert pkg["price_usd"] == 49.00

    def test_bundle_enterprise_includes_chips(self, client):
        r = client.get("/api/v1/marketplace/packages")
        bundle = next(p for p in r.json()["packages"] if p["id"] == "bundle_enterprise")
        assert bundle["includes"]["chip_slots"] == 10
        assert bundle["includes"]["search"] == 5_000

    def test_consume_cert_with_label(self, client):
        r = client.post("/api/v1/marketplace/consume-cert",
                        json={"license_key": "UNLIMITED-TEST-KEY-DEV",
                              "task_label": "pharma_drug_screening_v2"})
        if r.status_code == 200:
            assert r.json()["task_label"] == "pharma_drug_screening_v2"
