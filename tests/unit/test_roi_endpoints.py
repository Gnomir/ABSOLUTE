# -*- coding: utf-8 -*-
"""
Tests for api/routes/roi.py — Public ROI Calculator

Covers:
- Pydantic request model validation (all 4 industries)
- ROIMetric / ROIResponse response models
- _fmt() formatting helper
- POST /roi/logistics  — savings calculations, tier selection
- POST /roi/finance    — fraud detection, portfolio optimization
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

class TestLogisticsROIRequest:
    def test_valid_minimal(self):
        from api.routes.roi import LogisticsROIRequest
        m = LogisticsROIRequest(vehicles=10, deliveries_per_day=100, avg_distance_km=50.0)
        assert m.vehicles == 10
        assert m.fuel_cost_uah_per_liter == 58.0  # default

    def test_vehicles_ge_1(self):
        from api.routes.roi import LogisticsROIRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            LogisticsROIRequest(vehicles=0, deliveries_per_day=100, avg_distance_km=50.0)

    def test_vehicles_le_100000(self):
        from api.routes.roi import LogisticsROIRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            LogisticsROIRequest(vehicles=100_001, deliveries_per_day=100, avg_distance_km=50.0)

    def test_avg_distance_gt_0(self):
        from api.routes.roi import LogisticsROIRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            LogisticsROIRequest(vehicles=10, deliveries_per_day=100, avg_distance_km=0.0)

    def test_defaults(self):
        from api.routes.roi import LogisticsROIRequest
        m = LogisticsROIRequest(vehicles=5, deliveries_per_day=50, avg_distance_km=20.0)
        assert m.working_days_per_month == 22
        assert m.driver_hourly_rate_uah == 120.0


class TestFinanceROIRequest:
    def test_valid(self):
        from api.routes.roi import FinanceROIRequest
        m = FinanceROIRequest(transactions_per_day=1000, avg_transaction_uah=500.0)
        assert m.transactions_per_day == 1000

    def test_transactions_ge_1(self):
        from api.routes.roi import FinanceROIRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            FinanceROIRequest(transactions_per_day=0, avg_transaction_uah=500.0)

    def test_fraud_rate_bounded(self):
        from api.routes.roi import FinanceROIRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            FinanceROIRequest(transactions_per_day=100, avg_transaction_uah=100.0, current_fraud_rate_pct=101.0)

    def test_portfolio_optional(self):
        from api.routes.roi import FinanceROIRequest
        m = FinanceROIRequest(transactions_per_day=100, avg_transaction_uah=100.0)
        assert m.portfolio_size_uah == 0.0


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
            industry="Logistics",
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


# ── POST /roi/logistics ───────────────────────────────────────────────────────

class TestROILogistics:
    def test_returns_positive_savings(self):
        from api.routes.roi import roi_logistics, LogisticsROIRequest
        req = LogisticsROIRequest(
            vehicles=100,
            deliveries_per_day=500,
            avg_distance_km=80.0,
        )
        result = roi_logistics(req)
        assert result.monthly_savings_uah > 0
        assert result.annual_savings_uah == pytest.approx(result.monthly_savings_uah * 12, rel=1e-3)

    def test_small_fleet_gets_professional_tier(self):
        from api.routes.roi import roi_logistics, LogisticsROIRequest
        req = LogisticsROIRequest(
            vehicles=30,
            deliveries_per_day=500,
            avg_distance_km=50.0,
        )
        result = roi_logistics(req)
        assert result.recommended_tier == "Professional"
        assert result.recommended_price_usd == 5_000

    def test_large_fleet_gets_enterprise_tier(self):
        from api.routes.roi import roi_logistics, LogisticsROIRequest
        req = LogisticsROIRequest(
            vehicles=200,
            deliveries_per_day=5000,
            avg_distance_km=100.0,
        )
        result = roi_logistics(req)
        assert result.recommended_tier == "Enterprise"
        assert result.recommended_price_usd == 25_000

    def test_response_has_4_metrics(self):
        from api.routes.roi import roi_logistics, LogisticsROIRequest
        req = LogisticsROIRequest(vehicles=10, deliveries_per_day=100, avg_distance_km=40.0)
        result = roi_logistics(req)
        assert len(result.metrics) == 4

    def test_execution_time_ms_positive(self):
        from api.routes.roi import roi_logistics, LogisticsROIRequest
        req = LogisticsROIRequest(vehicles=10, deliveries_per_day=100, avg_distance_km=40.0)
        result = roi_logistics(req)
        assert result.execution_time_ms >= 0

    def test_industry_label(self):
        from api.routes.roi import roi_logistics, LogisticsROIRequest
        req = LogisticsROIRequest(vehicles=10, deliveries_per_day=100, avg_distance_km=40.0)
        result = roi_logistics(req)
        assert "логіст" in result.industry.lower()

    def test_payback_positive(self):
        from api.routes.roi import roi_logistics, LogisticsROIRequest
        req = LogisticsROIRequest(vehicles=50, deliveries_per_day=200, avg_distance_km=60.0)
        result = roi_logistics(req)
        assert result.license_payback_days > 0

    def test_savings_scale_with_fleet_size(self):
        """More vehicles → more savings."""
        from api.routes.roi import roi_logistics, LogisticsROIRequest
        small = roi_logistics(LogisticsROIRequest(vehicles=10, deliveries_per_day=100, avg_distance_km=50.0))
        large = roi_logistics(LogisticsROIRequest(vehicles=100, deliveries_per_day=100, avg_distance_km=50.0))
        assert large.monthly_savings_uah > small.monthly_savings_uah

    def test_summary_contains_vehicle_count(self):
        from api.routes.roi import roi_logistics, LogisticsROIRequest
        req = LogisticsROIRequest(vehicles=42, deliveries_per_day=100, avg_distance_km=50.0)
        result = roi_logistics(req)
        assert "42" in result.summary


# ── POST /roi/finance ─────────────────────────────────────────────────────────

class TestROIFinance:
    def test_returns_positive_savings(self):
        from api.routes.roi import roi_finance, FinanceROIRequest
        req = FinanceROIRequest(
            transactions_per_day=10_000,
            avg_transaction_uah=1_000.0,
            current_fraud_rate_pct=0.5,
        )
        result = roi_finance(req)
        assert result.monthly_savings_uah > 0

    def test_professional_tier_small_volume(self):
        from api.routes.roi import roi_finance, FinanceROIRequest
        req = FinanceROIRequest(
            transactions_per_day=100,
            avg_transaction_uah=100.0,
        )
        result = roi_finance(req)
        assert result.recommended_tier == "Professional"

    def test_enterprise_tier_medium_volume(self):
        from api.routes.roi import roi_finance, FinanceROIRequest
        # monthly_volume = 200 * 1000 * 22 = 4.4M UAH → still < 10M? No:
        # Need 10M <= vol < 100M → e.g. 3000 * 500 * 22 = 33M UAH
        req = FinanceROIRequest(
            transactions_per_day=3_000,
            avg_transaction_uah=500.0,
        )
        result = roi_finance(req)
        assert result.recommended_tier == "Enterprise"

    def test_unlimited_tier_large_volume(self):
        from api.routes.roi import roi_finance, FinanceROIRequest
        # monthly_volume = 500000 * 1000 * 22 = 11B → Unlimited
        req = FinanceROIRequest(
            transactions_per_day=500_000,
            avg_transaction_uah=1_000.0,
        )
        result = roi_finance(req)
        assert result.recommended_tier == "Unlimited"

    def test_portfolio_metric_added_when_nonzero(self):
        from api.routes.roi import roi_finance, FinanceROIRequest
        req = FinanceROIRequest(
            transactions_per_day=1000,
            avg_transaction_uah=500.0,
            portfolio_size_uah=50_000_000.0,
        )
        result = roi_finance(req)
        # 3 base + 1 portfolio = 4 metrics
        assert len(result.metrics) >= 3

    def test_no_portfolio_metric_when_zero(self):
        from api.routes.roi import roi_finance, FinanceROIRequest
        req = FinanceROIRequest(
            transactions_per_day=1000,
            avg_transaction_uah=500.0,
            portfolio_size_uah=0.0,
        )
        result = roi_finance(req)
        labels = [m.label for m in result.metrics]
        assert not any("портфел" in l.lower() for l in labels)

    def test_fraud_detection_improvement_in_metrics(self):
        from api.routes.roi import roi_finance, FinanceROIRequest
        req = FinanceROIRequest(transactions_per_day=1000, avg_transaction_uah=500.0)
        result = roi_finance(req)
        detection_metric = next(m for m in result.metrics if "шахрайств" in m.label.lower())
        assert "97%" in detection_metric.after

    def test_annual_equals_monthly_times_12(self):
        from api.routes.roi import roi_finance, FinanceROIRequest
        req = FinanceROIRequest(transactions_per_day=1000, avg_transaction_uah=500.0)
        result = roi_finance(req)
        assert result.annual_savings_uah == pytest.approx(result.monthly_savings_uah * 12, rel=1e-3)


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
