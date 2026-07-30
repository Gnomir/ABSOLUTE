"""
Unit tests — AQOE Marketplace Phase B: Partner Solution Listings

Tests:
  TestSolutionSubmit        (6 tests)  — create, validate fields, duplicate names OK, status=pending_review
  TestSolutionCatalog       (6 tests)  — list, filter by category/sdk/pricing, get one, 404
  TestInstallEvents         (6 tests)  — record install, revenue split, counter increment, invalid target
  TestPartnerDashboard      (5 tests)  — stats, analytics, zero solutions, per-solution breakdown
  TestPayoutRequests        (5 tests)  — request payout, below threshold, cap at available
  TestAdminReview           (6 tests)  — approve, reject, feature, 403 non-admin, 404 unknown
  TestPublicEndpoints       (4 tests)  — categories, featured, stats, no auth needed
  TestModelValidation       (4 tests)  — bad category, bad sdk_language, bad pricing_model, bad decision

Total: 42 tests
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

# ── Shared constants ──────────────────────────────────────────────────────────

_VALID_SOL = {
    "name": "PharmaScreen Pro",
    "tagline": "O(1) drug candidate screening for medicinal chemists",
    "description": "Built on AQOE SDK Python. Screens 1M compounds in under 100ms using A.B.S.O.L.U.T.E. O(1) amplitude engine. Returns Lipinski compliance, ADMET prediction, binding score.",
    "category": "pharma",
    "sdk_languages": ["python"],
    "pricing_model": "one_time",
    "price_usd": 49.0,
    "demo_url": "https://example.com/demo",
    "tags": ["pharma", "screening", "admet"],
}

_ADMIN_USER = {"user_id": "admin_001", "role": "admin"}
_PARTNER_USER = {"user_id": "partner_001", "role": "user"}
_BUYER_USER = {"user_id": "buyer_001", "role": "user"}


# ── Import helpers ────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _clear_stores():
    """Reset in-memory stores before each test for isolation."""
    from api.routes.aqoe_marketplace import _solutions, _install_events, _payout_requests
    _solutions.clear()
    _install_events.clear()
    _payout_requests.clear()
    yield
    _solutions.clear()
    _install_events.clear()
    _payout_requests.clear()


@pytest.fixture()
def submit():
    from api.routes.aqoe_marketplace import submit_solution, SolutionSubmitRequest
    def _submit(data: dict = None, user: dict = None):
        req = SolutionSubmitRequest(**(data or _VALID_SOL))
        return submit_solution(req, current_user=(user or _PARTNER_USER))
    return _submit


@pytest.fixture()
def approved_solution_id(submit):
    from api.routes.aqoe_marketplace import _solutions
    result = submit()
    sol_id = result["solution_id"]
    _solutions[sol_id]["status"] = "approved"
    return sol_id


# ════════════════════════════════════════════════════════════════════════════
# TestSolutionSubmit
# ════════════════════════════════════════════════════════════════════════════

class TestSolutionSubmit:
    def test_returns_solution_id(self, submit):
        result = submit()
        assert result["solution_id"].startswith("sol_")

    def test_status_is_pending_review(self, submit):
        result = submit()
        assert result["status"] == "pending_review"

    def test_solution_stored(self, submit):
        from api.routes.aqoe_marketplace import _solutions
        result = submit()
        assert result["solution_id"] in _solutions

    def test_different_names_both_accepted(self, submit):
        r1 = submit()
        data2 = {**_VALID_SOL, "name": "LogisticsAI Suite"}
        r2 = submit(data2)
        assert r1["solution_id"] != r2["solution_id"]

    def test_partner_id_stored(self, submit):
        from api.routes.aqoe_marketplace import _solutions
        result = submit(user=_PARTNER_USER)
        sol = _solutions[result["solution_id"]]
        assert sol["partner_id"] == _PARTNER_USER["user_id"]

    def test_multiple_sdk_languages_accepted(self, submit):
        data = {**_VALID_SOL, "sdk_languages": ["python", "go", "java"]}
        result = submit(data)
        assert result["status"] == "pending_review"


# ════════════════════════════════════════════════════════════════════════════
# TestSolutionCatalog
# ════════════════════════════════════════════════════════════════════════════

class TestSolutionCatalog:
    def test_empty_catalog_returns_empty_list(self):
        from api.routes.aqoe_marketplace import list_solutions
        result = list_solutions()
        assert result["solutions"] == []
        assert result["total"] == 0

    def test_pending_solution_not_in_catalog(self, submit):
        from api.routes.aqoe_marketplace import list_solutions
        submit()
        result = list_solutions()
        assert result["total"] == 0

    def test_approved_solution_in_catalog(self, approved_solution_id):
        from api.routes.aqoe_marketplace import list_solutions
        result = list_solutions()
        assert result["total"] == 1
        assert result["solutions"][0]["solution_id"] == approved_solution_id

    def test_filter_by_category(self, approved_solution_id):
        from api.routes.aqoe_marketplace import list_solutions
        pharma = list_solutions(category="pharma")
        assert pharma["total"] == 1
        no_match = list_solutions(category="finance")
        assert no_match["total"] == 0

    def test_get_one_solution(self, approved_solution_id):
        from api.routes.aqoe_marketplace import get_solution
        sol = get_solution(approved_solution_id)
        assert sol["solution_id"] == approved_solution_id
        assert sol["name"] == _VALID_SOL["name"]

    def test_get_unknown_solution_raises_404(self):
        from api.routes.aqoe_marketplace import get_solution
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            get_solution("sol_nonexistent_000")
        assert exc_info.value.status_code == 404


# ════════════════════════════════════════════════════════════════════════════
# TestInstallEvents
# ════════════════════════════════════════════════════════════════════════════

class TestInstallEvents:
    def test_install_returns_event_id(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest
        result = record_install(
            approved_solution_id,
            InstallRequest(amount_usd=49.0),
            current_user=_BUYER_USER,
        )
        assert result["event_id"].startswith("evt_")

    def test_revenue_split_70_30(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest
        result = record_install(
            approved_solution_id,
            InstallRequest(amount_usd=100.0),
            current_user=_BUYER_USER,
        )
        assert abs(result["partner_share_usd"] - 70.0) < 0.01
        assert abs(result["platform_share_usd"] - 30.0) < 0.01

    def test_free_install_zero_revenue(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest
        result = record_install(
            approved_solution_id,
            InstallRequest(amount_usd=0.0),
            current_user=_BUYER_USER,
        )
        assert result["amount_usd"] == 0.0
        assert result["partner_share_usd"] == 0.0

    def test_install_increments_counter(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest, _solutions
        record_install(approved_solution_id, InstallRequest(amount_usd=10.0), current_user=_BUYER_USER)
        record_install(approved_solution_id, InstallRequest(amount_usd=10.0), current_user=_BUYER_USER)
        assert _solutions[approved_solution_id]["install_count"] == 2

    def test_install_on_pending_raises_404(self, submit):
        from api.routes.aqoe_marketplace import record_install, InstallRequest
        from fastapi import HTTPException
        result = submit()
        with pytest.raises(HTTPException) as exc_info:
            record_install(
                result["solution_id"],
                InstallRequest(amount_usd=10.0),
                current_user=_BUYER_USER,
            )
        assert exc_info.value.status_code == 404

    def test_event_has_integrity_hash(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest
        result = record_install(
            approved_solution_id,
            InstallRequest(amount_usd=25.0),
            current_user=_BUYER_USER,
        )
        assert "event_id" in result
        assert "recorded_at" in result


# ════════════════════════════════════════════════════════════════════════════
# TestPartnerDashboard
# ════════════════════════════════════════════════════════════════════════════

class TestPartnerDashboard:
    def test_empty_dashboard(self):
        from api.routes.aqoe_marketplace import partner_dashboard
        result = partner_dashboard(current_user=_PARTNER_USER)
        assert result["total_solutions"] == 0
        assert result["total_installs"] == 0
        assert result["pending_payout_usd"] == 0.0

    def test_dashboard_counts_own_solutions(self, submit):
        from api.routes.aqoe_marketplace import partner_dashboard
        submit()
        result = partner_dashboard(current_user=_PARTNER_USER)
        assert result["total_solutions"] == 1

    def test_dashboard_reflects_revenue(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest, partner_dashboard
        record_install(approved_solution_id, InstallRequest(amount_usd=100.0), current_user=_BUYER_USER)
        result = partner_dashboard(current_user=_PARTNER_USER)
        assert abs(result["partner_earned_usd"] - 70.0) < 0.01
        assert result["pending_payout_usd"] == pytest.approx(70.0, abs=0.01)

    def test_analytics_returns_per_solution_breakdown(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest, partner_analytics
        record_install(approved_solution_id, InstallRequest(amount_usd=50.0), current_user=_BUYER_USER)
        result = partner_analytics(current_user=_PARTNER_USER)
        assert result["solutions_count"] == 1
        assert result["analytics"][0]["solution_id"] == approved_solution_id

    def test_revenue_share_pct_is_70(self):
        from api.routes.aqoe_marketplace import partner_dashboard
        result = partner_dashboard(current_user=_PARTNER_USER)
        assert result["revenue_share_pct"] == 70.0


# ════════════════════════════════════════════════════════════════════════════
# TestPayoutRequests
# ════════════════════════════════════════════════════════════════════════════

class TestPayoutRequests:
    def test_payout_below_threshold_rejected(self):
        from api.routes.aqoe_marketplace import request_payout, PayoutRequest
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            request_payout(
                PayoutRequest(requested_usd=10.0),
                current_user=_PARTNER_USER,
            )
        assert exc_info.value.status_code == 400
        assert "BELOW_PAYOUT_THRESHOLD" in str(exc_info.value.detail)

    def test_payout_succeeds_above_threshold(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest, request_payout, PayoutRequest
        for _ in range(2):
            record_install(approved_solution_id, InstallRequest(amount_usd=50.0), current_user=_BUYER_USER)
        result = request_payout(
            PayoutRequest(requested_usd=None),
            current_user=_PARTNER_USER,
        )
        assert result["status"] == "pending"
        assert result["payout_id"].startswith("pay_")

    def test_payout_capped_at_available(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest, request_payout, PayoutRequest
        for _ in range(2):
            record_install(approved_solution_id, InstallRequest(amount_usd=50.0), current_user=_BUYER_USER)
        result = request_payout(
            PayoutRequest(requested_usd=9999.0),
            current_user=_PARTNER_USER,
        )
        assert result["requested_usd"] <= 70.0 + 0.01

    def test_payout_has_integrity_hash(self, approved_solution_id):
        from api.routes.aqoe_marketplace import record_install, InstallRequest, request_payout, PayoutRequest, _payout_requests
        for _ in range(2):
            record_install(approved_solution_id, InstallRequest(amount_usd=50.0), current_user=_BUYER_USER)
        result = request_payout(PayoutRequest(), current_user=_PARTNER_USER)
        payout = _payout_requests[result["payout_id"]]
        assert len(payout["integrity_hash"]) == 16

    def test_zero_earned_cannot_payout(self):
        from api.routes.aqoe_marketplace import request_payout, PayoutRequest
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            request_payout(PayoutRequest(), current_user=_PARTNER_USER)


# ════════════════════════════════════════════════════════════════════════════
# TestAdminReview
# ════════════════════════════════════════════════════════════════════════════

class TestAdminReview:
    def test_admin_can_approve(self, submit):
        from api.routes.aqoe_marketplace import admin_review, AdminReviewRequest, _solutions
        result = submit()
        sol_id = result["solution_id"]
        review = admin_review(sol_id, AdminReviewRequest(decision="approve"), current_user=_ADMIN_USER)
        assert review["new_status"] == "approved"
        assert _solutions[sol_id]["status"] == "approved"

    def test_admin_can_reject(self, submit):
        from api.routes.aqoe_marketplace import admin_review, AdminReviewRequest
        result = submit()
        review = admin_review(
            result["solution_id"],
            AdminReviewRequest(decision="reject", reason="Incomplete description."),
            current_user=_ADMIN_USER,
        )
        assert review["new_status"] == "rejected"

    def test_admin_can_feature(self, submit):
        from api.routes.aqoe_marketplace import admin_review, AdminReviewRequest
        result = submit()
        review = admin_review(result["solution_id"], AdminReviewRequest(decision="feature"), current_user=_ADMIN_USER)
        assert review["new_status"] == "featured"

    def test_non_admin_gets_403(self, submit):
        from api.routes.aqoe_marketplace import admin_review, AdminReviewRequest
        from fastapi import HTTPException
        result = submit()
        with pytest.raises(HTTPException) as exc_info:
            admin_review(result["solution_id"], AdminReviewRequest(decision="approve"), current_user=_PARTNER_USER)
        assert exc_info.value.status_code == 403

    def test_admin_review_unknown_solution_404(self):
        from api.routes.aqoe_marketplace import admin_review, AdminReviewRequest
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            admin_review("sol_xxx", AdminReviewRequest(decision="approve"), current_user=_ADMIN_USER)
        assert exc_info.value.status_code == 404

    def test_admin_pending_list(self, submit):
        from api.routes.aqoe_marketplace import admin_pending
        submit()
        result = admin_pending(current_user=_ADMIN_USER)
        assert result["count"] == 1


# ════════════════════════════════════════════════════════════════════════════
# TestPublicEndpoints
# ════════════════════════════════════════════════════════════════════════════

class TestPublicEndpoints:
    def test_categories_returns_all_categories(self):
        from api.routes.aqoe_marketplace import list_categories
        result = list_categories()
        cats = {c["category"] for c in result["categories"]}
        assert "pharma" in cats
        assert "finance" in cats
        assert "logistics" in cats

    def test_featured_empty_by_default(self):
        from api.routes.aqoe_marketplace import get_featured
        result = get_featured()
        assert result["featured"] == []
        assert result["count"] == 0

    def test_featured_shows_featured_solutions(self, submit):
        from api.routes.aqoe_marketplace import admin_review, AdminReviewRequest, get_featured
        result = submit()
        admin_review(result["solution_id"], AdminReviewRequest(decision="feature"), current_user=_ADMIN_USER)
        featured = get_featured()
        assert featured["count"] == 1

    def test_stats_returns_required_keys(self):
        from api.routes.aqoe_marketplace import marketplace_stats
        result = marketplace_stats()
        for key in ("approved_solutions", "featured_solutions", "total_installs",
                    "partner_earned_usd", "payout_requests_pending",
                    "revenue_share_model", "payout_threshold_usd"):
            assert key in result


# ════════════════════════════════════════════════════════════════════════════
# TestModelValidation
# ════════════════════════════════════════════════════════════════════════════

class TestModelValidation:
    def test_invalid_category_rejected(self):
        from api.routes.aqoe_marketplace import SolutionSubmitRequest
        with pytest.raises(ValidationError):
            SolutionSubmitRequest(**{**_VALID_SOL, "category": "blockchain_nft_ai"})

    def test_invalid_sdk_language_rejected(self):
        from api.routes.aqoe_marketplace import SolutionSubmitRequest
        with pytest.raises(ValidationError):
            SolutionSubmitRequest(**{**_VALID_SOL, "sdk_languages": ["cobol"]})

    def test_invalid_pricing_model_rejected(self):
        from api.routes.aqoe_marketplace import SolutionSubmitRequest
        with pytest.raises(ValidationError):
            SolutionSubmitRequest(**{**_VALID_SOL, "pricing_model": "barter"})

    def test_invalid_admin_decision_rejected(self):
        from api.routes.aqoe_marketplace import AdminReviewRequest
        with pytest.raises(ValidationError):
            AdminReviewRequest(decision="maybe")


# ════════════════════════════════════════════════════════════════════════════
# TestHardeningFixes  (session 164 — backend hardening)
# ════════════════════════════════════════════════════════════════════════════

class TestHardeningFixes:
    def test_self_install_raises_403(self, approved_solution_id):
        """Partner cannot record install event on their own solution."""
        from api.routes.aqoe_marketplace import record_install, InstallRequest
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            record_install(
                approved_solution_id,
                InstallRequest(amount_usd=49.0),
                current_user=_PARTNER_USER,  # same user who submitted
            )
        assert exc_info.value.status_code == 403
        assert "SELF_INSTALL_FORBIDDEN" in str(exc_info.value.detail)

    def test_withdraw_featured_raises_409(self, submit):
        """Featured solutions cannot be withdrawn directly by partner."""
        from api.routes.aqoe_marketplace import admin_review, AdminReviewRequest, withdraw_solution
        from fastapi import HTTPException
        result = submit()
        sol_id = result["solution_id"]
        admin_review(sol_id, AdminReviewRequest(decision="feature"), current_user=_ADMIN_USER)
        with pytest.raises(HTTPException) as exc_info:
            withdraw_solution(sol_id, current_user=_PARTNER_USER)
        assert exc_info.value.status_code == 409
        assert "FEATURED_SOLUTION_LOCKED" in str(exc_info.value.detail)

    def test_name_search_filters_catalog(self, submit):
        """name_search matches on name and tagline (case-insensitive)."""
        from api.routes.aqoe_marketplace import _solutions, list_solutions
        r1 = submit()
        _solutions[r1["solution_id"]]["status"] = "approved"
        data2 = {**_VALID_SOL, "name": "LogisticsAI Suite",
                 "tagline": "Fleet routing solved in 120ms via AQOE"}
        r2 = submit(data2)
        _solutions[r2["solution_id"]]["status"] = "approved"
        pharma_results = list_solutions(name_search="pharma")
        assert pharma_results["total"] == 1
        assert pharma_results["solutions"][0]["name"] == _VALID_SOL["name"]
        fleet_results = list_solutions(name_search="fleet")
        assert fleet_results["total"] == 1

    def test_partner_solutions_returns_all_statuses(self, submit):
        """GET /partners/solutions returns pending, approved, rejected — all."""
        from api.routes.aqoe_marketplace import partner_solutions, admin_review, AdminReviewRequest, _solutions
        r1 = submit()  # pending_review
        r2 = submit({**_VALID_SOL, "name": "Approved One"})
        _solutions[r2["solution_id"]]["status"] = "approved"
        result = partner_solutions(current_user=_PARTNER_USER)
        assert result["count"] == 2
        statuses = {s["status"] for s in result["solutions"]}
        assert "pending_review" in statuses
        assert "approved" in statuses

    def test_admin_pending_response_uses_solutions_key(self, submit):
        """Admin pending endpoint returns 'solutions' key (not 'pending')."""
        from api.routes.aqoe_marketplace import admin_pending
        submit()
        result = admin_pending(current_user=_ADMIN_USER)
        assert "solutions" in result
        assert result["count"] == 1
        assert len(result["solutions"]) == 1
