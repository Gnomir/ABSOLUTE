# -*- coding: utf-8 -*-
"""
Tests for api/routes/roi.py — Public ROI Calculator

Covers:
- Pydantic request model validation (all remaining industries)
- ROIMetric / ROIResponse response models
- _fmt() formatting helper
- POST /roi/pharma     — compound cost reduction, time savings
- POST /roi/government — budget waste reduction, emergency dispatch

All endpoints are public (no license key required).

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import pytest


# ── _fmt helper ───────────────────────────────────────────────────────────────

class TestFmtHelper:
    def test_integer_format(self):
        from api.routes.roi import _fmt
        assert "1 000" in _fmt(1000.0)

    def test_currency_prefix(self):
        from api.routes.roi import _fmt
        result = _fmt(500.0)
        assert result.startswith("₴")

    def test_custom_currency(self):
        from api.routes.roi import _fmt
        result = _fmt(500.0, currency="$")
        assert result.startswith("$")

    def test_decimals(self):
        from api.routes.roi import _fmt
        result = _fmt(1234.567, currency="₴", decimals=2)
        assert "1 234" in result

    def test_zero(self):
        from api.routes.roi import _fmt
        result = _fmt(0.0)
        assert "0" in result


# ── Request Model Validation ──────────────────────────────────────────────────

class TestPharmaROIRequest:
    def test_valid(self):
        from api.routes.roi import PharmaROIRequest
        m = PharmaROIRequest(compounds_per_screen=1000)
        assert m.compounds_per_screen == 1000
        assert m.cost_per_compound_usd == 500.0  # default

    def test_compounds_ge_1(self):
        from api.routes.roi import PharmaROIRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            PharmaROIRequest(compounds_per_screen=0)

    def test_defaults(self):
        from api.routes.roi import PharmaROIRequest
        m = PharmaROIRequest(compounds_per_screen=500)
        assert m.screens_per_year == 4
        assert m.current_screening_days == 180


class TestGovernmentROIRequest:
    def test_valid(self):
        from api.routes.roi import GovernmentROIRequest
        m = GovernmentROIRequest(annual_budget_uah=100_000_000.0, departments=10)
        assert m.annual_budget_uah == 100_000_000.0

    def test_budget_gt_0(self):
        from api.routes.roi import GovernmentROIRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            GovernmentROIRequest(annual_budget_uah=0.0, departments=10)

    def test_departments_ge_2(self):
        from api.routes.roi import GovernmentROIRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            GovernmentROIRequest(annual_budget_uah=1_000_000.0, departments=1)

    def test_emergency_units_default_zero(self):
        from api.routes.roi import GovernmentROIRequest
        m = GovernmentROIRequest(annual_budget_uah=10_000_000.0, departments=5)
        assert m.emergency_units == 0


# ── Response Models ───────────────────────────────────────────────────────────

class TestROIResponseModels:
    def test_roi_metric(self):
        from api.routes.roi import ROIMetric
        m = ROIMetric(label="Test", before="₴100", after="₴50", savings="₴50", savings_pct=50.0)
        assert m.savings_pct == 50.0

    def test_roi_response_defaults(self):
        from api.routes.roi import ROIResponse, ROIMetric
        r = ROIResponse(
            industry="Pharma",
            monthly_savings_uah=100000.0,
            annual_savings_uah=1200000.0,
            license_payback_days=15.0,
            recommended_tier="Professional",
            recommended_price_usd=5000,
            execution_time_ms=0.5,
            metrics=[],
            summary="Test summary",
        )
        assert r.cta == "Підпишіть NDA та отримайте повний розрахунок з вашими реальними даними"


# ── POST /roi/pharma ──────────────────────────────────────────────────────────

class TestROIPharma:
    def test_returns_positive_savings(self):
        from api.routes.roi import roi_pharma, PharmaROIRequest
        req = PharmaROIRequest(compounds_per_screen=10_000)
        result = roi_pharma(req)
        assert result.monthly_savings_uah > 0

    def test_enterprise_tier_default(self):
        from api.routes.roi import roi_pharma, PharmaROIRequest
        req = PharmaROIRequest(compounds_per_screen=1_000)
        result = roi_pharma(req)
        assert result.recommended_tier == "Enterprise"

    def test_unlimited_tier_large_screen(self):
        from api.routes.roi import roi_pharma, PharmaROIRequest
        # >100k compounds/year = Unlimited
        req = PharmaROIRequest(compounds_per_screen=30_000, screens_per_year=4)
        result = roi_pharma(req)
        assert result.recommended_tier == "Unlimited"

    def test_94pct_cost_reduction_in_metrics(self):
        from api.routes.roi import roi_pharma, PharmaROIRequest
        req = PharmaROIRequest(compounds_per_screen=1_000)
        result = roi_pharma(req)
        cost_metric = next(m for m in result.metrics if "вартість" in m.label.lower())
        assert cost_metric.savings_pct == 94.0

    def test_has_3_metrics(self):
        from api.routes.roi import roi_pharma, PharmaROIRequest
        req = PharmaROIRequest(compounds_per_screen=500)
        result = roi_pharma(req)
        assert len(result.metrics) == 3

    def test_industry_label(self):
        from api.routes.roi import roi_pharma, PharmaROIRequest
        req = PharmaROIRequest(compounds_per_screen=500)
        result = roi_pharma(req)
        assert "фарм" in result.industry.lower()

    def test_annual_12x_monthly(self):
        from api.routes.roi import roi_pharma, PharmaROIRequest
        req = PharmaROIRequest(compounds_per_screen=2_000)
        result = roi_pharma(req)
        assert result.annual_savings_uah == pytest.approx(result.monthly_savings_uah * 12, rel=1e-3)


# ── POST /roi/government ──────────────────────────────────────────────────────

class TestROIGovernment:
    def test_returns_positive_savings(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        req = GovernmentROIRequest(annual_budget_uah=100_000_000.0, departments=10)
        result = roi_government(req)
        assert result.monthly_savings_uah > 0

    def test_professional_tier_small_budget(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        req = GovernmentROIRequest(annual_budget_uah=10_000_000.0, departments=5)
        result = roi_government(req)
        assert result.recommended_tier == "Professional"

    def test_enterprise_tier_medium_budget(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        req = GovernmentROIRequest(annual_budget_uah=100_000_000.0, departments=20)
        result = roi_government(req)
        assert result.recommended_tier == "Enterprise"

    def test_unlimited_tier_large_budget(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        req = GovernmentROIRequest(annual_budget_uah=1_000_000_000.0, departments=100)
        result = roi_government(req)
        assert result.recommended_tier == "Unlimited"

    def test_emergency_metric_added_when_nonzero(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        req = GovernmentROIRequest(
            annual_budget_uah=50_000_000.0,
            departments=10,
            emergency_units=20,
        )
        result = roi_government(req)
        labels = [m.label for m in result.metrics]
        assert any("екстрен" in l.lower() for l in labels)

    def test_emergency_increases_savings(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        base = GovernmentROIRequest(annual_budget_uah=50_000_000.0, departments=10, emergency_units=0)
        with_emergency = GovernmentROIRequest(annual_budget_uah=50_000_000.0, departments=10, emergency_units=10)
        from api.routes.roi import roi_government
        r_base = roi_government(base)
        r_emerg = roi_government(with_emergency)
        assert r_emerg.monthly_savings_uah > r_base.monthly_savings_uah

    def test_no_emergency_metric_when_zero(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        req = GovernmentROIRequest(annual_budget_uah=50_000_000.0, departments=10, emergency_units=0)
        result = roi_government(req)
        labels = [m.label for m in result.metrics]
        assert not any("екстрен" in l.lower() for l in labels)

    def test_78pct_waste_reduction(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        req = GovernmentROIRequest(annual_budget_uah=100_000_000.0, departments=10, current_waste_pct=20.0)
        result = roi_government(req)
        waste_metric = next(m for m in result.metrics if "неефектив" in m.label.lower())
        assert waste_metric.savings_pct == 78.0

    def test_summary_contains_budget(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        req = GovernmentROIRequest(annual_budget_uah=50_000_000.0, departments=5)
        result = roi_government(req)
        assert "50 000 000" in result.summary or "50" in result.summary

    def test_industry_label(self):
        from api.routes.roi import roi_government, GovernmentROIRequest
        req = GovernmentROIRequest(annual_budget_uah=50_000_000.0, departments=5)
        result = roi_government(req)
        assert "держав" in result.industry.lower()
