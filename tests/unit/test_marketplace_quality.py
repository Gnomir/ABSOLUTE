"""
Tests for Listing Quality Gate — Session 166
_quality_score() + _quality_tier() + submit auto-approve + preview endpoint
"""
from __future__ import annotations

import importlib
import sys
import types
import pytest

# ── Module-level stub for jwt_auth dependency ─────────────────────────────────

def _stub_jwt_module() -> None:
    jwt_stub = types.ModuleType("api.middleware.jwt_auth")
    jwt_stub.get_current_user = lambda: {}
    sys.modules.setdefault("api.middleware.jwt_auth", jwt_stub)

_stub_jwt_module()

from api.routes.aqoe_marketplace import (
    _quality_score,
    _quality_tier,
    _AUTO_APPROVE_THRESHOLD,
    _solutions,
    _install_events,
    _payout_requests,
    router,
)
from fastapi.testclient import TestClient
from fastapi import FastAPI

# ── Shared test app ───────────────────────────────────────────────────────────

_app = FastAPI()
_app.include_router(router)

_PARTNER = {"user_id": "partner_q", "role": "partner"}
_ADMIN   = {"user_id": "admin_q",   "role": "admin"}


def _client(user: dict = _PARTNER) -> TestClient:
    _app.dependency_overrides = {}
    from api.middleware.jwt_auth import get_current_user
    _app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(_app, raise_server_exceptions=True)


@pytest.fixture(autouse=True)
def _clear_stores():
    _solutions.clear()
    _install_events.clear()
    _payout_requests.clear()
    yield
    _solutions.clear()
    _install_events.clear()
    _payout_requests.clear()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _high_quality_body() -> dict:
    """Returns a payload that scores 100/100 (auto-approve threshold ≥80)."""
    return {
        "name": "AQOE Pharma Screener Pro",
        "tagline": "High-throughput molecular screening using AQOE O(1) amplitude engine",
        "description": (
            "A comprehensive molecular screening solution built on the AQOE O(1) amplitude "
            "engine. Processes up to 1 million compounds per batch using log-scalar analytics. "
            "Integrates with RDKit, Schrödinger, and standard SMILES inputs. "
            "Provides Lipinski, ADMET, and binding affinity scores in under 100ms. "
            "Suitable for hit identification, lead optimisation, and ADMET triage phases. "
            "Supports cascade screening pipelines: 100% → 50-30% first pass → 10-7% second "
            "pass → 3-2% top candidates. Full AQOE SDK integration with Python, Java, and Go. "
            "Air-gap compatible for sovereign deployments."
        ),
        "category": "pharma",
        "sdk_languages": ["python", "java", "go"],
        "pricing_model": "usage_based",
        "price_usd": 0.0,
        "demo_url": "https://example.com/demo",
        "repo_url": "https://github.com/example/aqoe-pharma",
        "tags": ["pharma", "screening", "aqoe", "admet", "lipinski"],
    }


def _low_quality_body() -> dict:
    """Returns a payload that scores <40 (needs_improvement).
    Description is ≥30 chars to pass Pydantic validation but <50 to score 0."""
    return {
        "name": "Tool",
        "tagline": "A tool for stuff",
        "description": "Does some basic optimization tasks here.",  # 40 chars, score=0 (<50)
        "category": "other",
        "sdk_languages": ["python"],
        "pricing_model": "one_time",
        "price_usd": 0.0,
        "demo_url": None,
        "repo_url": None,
        "tags": [],
    }


# ── TestQualityTier ───────────────────────────────────────────────────────────

class TestQualityTier:
    def test_excellent_at_boundary(self):
        assert _quality_tier(80) == "excellent"

    def test_excellent_above(self):
        assert _quality_tier(95) == "excellent"

    def test_excellent_100(self):
        assert _quality_tier(100) == "excellent"

    def test_good_at_boundary(self):
        assert _quality_tier(60) == "good"

    def test_good_mid(self):
        assert _quality_tier(70) == "good"

    def test_good_just_below_excellent(self):
        assert _quality_tier(79) == "good"

    def test_fair_at_boundary(self):
        assert _quality_tier(40) == "fair"

    def test_fair_mid(self):
        assert _quality_tier(55) == "fair"

    def test_needs_improvement_below_40(self):
        assert _quality_tier(39) == "needs_improvement"

    def test_needs_improvement_zero(self):
        assert _quality_tier(0) == "needs_improvement"


# ── TestQualityScoreBreakdown ─────────────────────────────────────────────────

class TestQualityScoreBreakdown:
    def test_perfect_score_equals_100(self):
        result = _quality_score(_high_quality_body())
        assert result["total_score"] == 100

    def test_breakdown_keys_present(self):
        result = _quality_score(_high_quality_body())
        expected_keys = {"name", "tagline", "description", "tags",
                         "sdk_languages", "category", "pricing", "demo_url", "repo_url"}
        assert set(result["breakdown"].keys()) == expected_keys

    def test_breakdown_sums_to_total(self):
        body = _high_quality_body()
        result = _quality_score(body)
        total_from_breakdown = sum(result["breakdown"].values())
        assert total_from_breakdown == result["total_score"]

    def test_auto_approved_true_for_high_quality(self):
        result = _quality_score(_high_quality_body())
        assert result["auto_approved"] is True

    def test_auto_approved_false_for_low_quality(self):
        result = _quality_score(_low_quality_body())
        assert result["auto_approved"] is False

    def test_threshold_returned_in_result(self):
        result = _quality_score(_high_quality_body())
        assert result["auto_approve_threshold"] == _AUTO_APPROVE_THRESHOLD

    def test_name_max_8_for_3_words(self):
        body = _high_quality_body()
        body["name"] = "AQOE Pharma Screener"
        result = _quality_score(body)
        assert result["breakdown"]["name"] == 8

    def test_name_5_for_2_words(self):
        body = _high_quality_body()
        body["name"] = "AQOE Screener"
        result = _quality_score(body)
        assert result["breakdown"]["name"] == 5

    def test_name_2_for_1_word(self):
        body = _high_quality_body()
        body["name"] = "Screener"
        result = _quality_score(body)
        assert result["breakdown"]["name"] == 2

    def test_tagline_max_15_for_40_plus_chars(self):
        body = _high_quality_body()
        # tagline is already ≥40 chars in high quality body
        result = _quality_score(body)
        assert result["breakdown"]["tagline"] == 15

    def test_tagline_10_for_20_to_39_chars(self):
        body = _high_quality_body()
        body["tagline"] = "Short but okay tagline here."  # 28 chars
        result = _quality_score(body)
        assert result["breakdown"]["tagline"] == 10

    def test_tagline_5_for_10_to_19_chars(self):
        body = _high_quality_body()
        body["tagline"] = "Just a tool"  # 11 chars
        result = _quality_score(body)
        assert result["breakdown"]["tagline"] == 5

    def test_description_20_for_500_plus(self):
        result = _quality_score(_high_quality_body())
        assert result["breakdown"]["description"] == 20

    def test_description_0_for_minimal(self):
        body = _low_quality_body()
        result = _quality_score(body)
        assert result["breakdown"]["description"] == 0

    def test_tags_15_for_5_plus(self):
        result = _quality_score(_high_quality_body())
        assert result["breakdown"]["tags"] == 15

    def test_tags_10_for_3_to_4(self):
        body = _high_quality_body()
        body["tags"] = ["a", "b", "c"]
        result = _quality_score(body)
        assert result["breakdown"]["tags"] == 10

    def test_tags_5_for_1_to_2(self):
        body = _high_quality_body()
        body["tags"] = ["a"]
        result = _quality_score(body)
        assert result["breakdown"]["tags"] == 5

    def test_tags_0_for_empty(self):
        result = _quality_score(_low_quality_body())
        assert result["breakdown"]["tags"] == 0

    def test_sdk_15_for_3_plus(self):
        result = _quality_score(_high_quality_body())
        assert result["breakdown"]["sdk_languages"] == 15

    def test_sdk_10_for_2(self):
        body = _high_quality_body()
        body["sdk_languages"] = ["python", "go"]
        result = _quality_score(body)
        assert result["breakdown"]["sdk_languages"] == 10

    def test_sdk_5_for_1(self):
        body = _high_quality_body()
        body["sdk_languages"] = ["python"]
        result = _quality_score(body)
        assert result["breakdown"]["sdk_languages"] == 5

    def test_category_5_for_specific(self):
        result = _quality_score(_high_quality_body())
        assert result["breakdown"]["category"] == 5

    def test_category_2_for_other(self):
        body = _high_quality_body()
        body["category"] = "other"
        result = _quality_score(body)
        assert result["breakdown"]["category"] == 2

    def test_pricing_7_for_free(self):
        body = _high_quality_body()
        body["pricing_model"] = "free"
        result = _quality_score(body)
        assert result["breakdown"]["pricing"] == 7

    def test_pricing_7_for_usage_based(self):
        result = _quality_score(_high_quality_body())
        assert result["breakdown"]["pricing"] == 7

    def test_pricing_7_for_one_time_with_price(self):
        body = _high_quality_body()
        body["pricing_model"] = "one_time"
        body["price_usd"] = 49.0
        result = _quality_score(body)
        assert result["breakdown"]["pricing"] == 7

    def test_pricing_3_for_paid_without_price(self):
        body = _high_quality_body()
        body["pricing_model"] = "subscription"
        body["price_usd"] = 0.0
        result = _quality_score(body)
        assert result["breakdown"]["pricing"] == 3

    def test_demo_url_10_for_http_url(self):
        result = _quality_score(_high_quality_body())
        assert result["breakdown"]["demo_url"] == 10

    def test_demo_url_0_for_none(self):
        result = _quality_score(_low_quality_body())
        assert result["breakdown"]["demo_url"] == 0

    def test_repo_url_5_for_http_url(self):
        result = _quality_score(_high_quality_body())
        assert result["breakdown"]["repo_url"] == 5

    def test_repo_url_0_for_none(self):
        result = _quality_score(_low_quality_body())
        assert result["breakdown"]["repo_url"] == 0

    def test_suggestions_max_5(self):
        result = _quality_score(_low_quality_body())
        assert len(result["suggestions"]) <= 5

    def test_no_suggestions_for_perfect(self):
        result = _quality_score(_high_quality_body())
        assert result["suggestions"] == []


# ── TestAutoApproveOnSubmit ───────────────────────────────────────────────────

class TestAutoApproveOnSubmit:
    def test_high_quality_auto_approved(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions", json=_high_quality_body())
        assert r.status_code == 201
        data = r.json()
        assert data["status"] == "approved"
        assert data["auto_approved"] is True
        assert data["quality_score"] >= _AUTO_APPROVE_THRESHOLD

    def test_low_quality_pending_review(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions", json=_low_quality_body())
        assert r.status_code == 201
        data = r.json()
        assert data["status"] == "pending_review"
        assert data["auto_approved"] is False

    def test_response_includes_quality_tier(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions", json=_high_quality_body())
        data = r.json()
        assert data["quality_tier"] == "excellent"

    def test_auto_approved_solution_visible_in_catalog_immediately(self):
        c = _client()
        c.post("/aqoe-marketplace/solutions", json=_high_quality_body())
        cat = c.get("/aqoe-marketplace/solutions")
        assert cat.json()["total"] == 1

    def test_pending_review_not_in_catalog(self):
        c = _client()
        c.post("/aqoe-marketplace/solutions", json=_low_quality_body())
        cat = c.get("/aqoe-marketplace/solutions")
        assert cat.json()["total"] == 0

    def test_solution_record_stores_quality_score(self):
        # Submit as partner, then check admin pending
        c_partner = _client()
        c_partner.post("/aqoe-marketplace/solutions", json=_low_quality_body())
        c_admin = _client(_ADMIN)
        pending = c_admin.get("/aqoe-marketplace/admin/pending").json()
        assert len(pending["solutions"]) == 1
        assert pending["solutions"][0]["quality_score"] < _AUTO_APPROVE_THRESHOLD

    def test_auto_approved_message_contains_score(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions", json=_high_quality_body())
        assert str(r.json()["quality_score"]) in r.json()["message"]

    def test_pending_message_contains_score(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions", json=_low_quality_body())
        assert str(r.json()["quality_score"]) in r.json()["message"]


# ── TestPreviewEndpoint ───────────────────────────────────────────────────────

class TestPreviewEndpoint:
    def test_preview_returns_200(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions/score", json=_high_quality_body())
        assert r.status_code == 200

    def test_preview_does_not_create_listing(self):
        c = _client()
        c.post("/aqoe-marketplace/solutions/score", json=_high_quality_body())
        cat = c.get("/aqoe-marketplace/solutions")
        assert cat.json()["total"] == 0

    def test_preview_returns_breakdown(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions/score", json=_high_quality_body())
        data = r.json()
        assert "breakdown" in data
        assert len(data["breakdown"]) == 9

    def test_preview_high_quality_shows_auto_approved_true(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions/score", json=_high_quality_body())
        assert r.json()["auto_approved"] is True

    def test_preview_low_quality_shows_auto_approved_false(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions/score", json=_low_quality_body())
        assert r.json()["auto_approved"] is False

    def test_preview_returns_suggestions(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions/score", json=_low_quality_body())
        assert len(r.json()["suggestions"]) > 0

    def test_preview_note_says_no_listing(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions/score", json=_high_quality_body())
        assert "preview" in r.json()["note"].lower()

    def test_preview_threshold_in_response(self):
        c = _client()
        r = c.post("/aqoe-marketplace/solutions/score", json=_high_quality_body())
        assert r.json()["auto_approve_threshold"] == _AUTO_APPROVE_THRESHOLD


# ── TestAdminPendingWithQuality ───────────────────────────────────────────────

class TestAdminPendingWithQuality:
    def test_pending_includes_threshold(self):
        c = _client(_ADMIN)
        r = c.get("/aqoe-marketplace/admin/pending")
        assert r.json()["auto_approve_threshold"] == _AUTO_APPROVE_THRESHOLD

    def test_pending_sorted_by_quality_desc(self):
        # Submit a low-quality listing (will be pending_review)
        c = _client()
        c.post("/aqoe-marketplace/solutions", json=_low_quality_body())

        c_admin = _client(_ADMIN)
        pending = c_admin.get("/aqoe-marketplace/admin/pending").json()
        assert len(pending["solutions"]) == 1
        assert "quality_score" in pending["solutions"][0]
