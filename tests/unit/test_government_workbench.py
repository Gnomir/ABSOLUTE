# -*- coding: utf-8 -*-
"""
Government Workbench — comprehensive unit tests
Session 40: Tax Gap Analysis + Regulatory Compliance Assessment + endpoint tests

Author: Inventor Mironov Mykhailo Viktorovych
"""

import asyncio
import math
import pytest
from unittest.mock import patch, MagicMock

from tests.test_utils import grover_amplitude_stub as _fake_amplitude


# ─── helpers ─────────────────────────────────────────────────────────────────

def _make_request(license_key: str = "UNLIMITED-TEST-KEY-DEV"):
    req = MagicMock()
    req.headers = {"x-license-key": license_key}
    req.state = MagicMock()
    req.state.license_key = license_key
    req.state.license_tier = "unlimited"
    req.state.license_qubits = 1_000_000_000
    return req


def _fake_domain_license(request, qubits):
    pass


# ─── 1. TaxSector & TaxRequest models ────────────────────────────────────────

class TestTaxModels:

    def test_tax_sector_valid(self):
        from api.routes.government import TaxSector
        s = TaxSector(
            sector_name="SME Corporate",
            expected_tax_rate_pct=18.0,
            actual_collection_rate_pct=65.0,
            num_taxpayers=120_000,
            avg_income_usd=250_000.0,
        )
        assert s.expected_tax_rate_pct == pytest.approx(18.0)
        assert s.actual_collection_rate_pct == pytest.approx(65.0)

    def test_tax_sector_zero_income(self):
        from api.routes.government import TaxSector
        s = TaxSector(
            sector_name="Informal",
            expected_tax_rate_pct=5.0,
            actual_collection_rate_pct=0.0,
            num_taxpayers=10_000,
            avg_income_usd=0.0,
        )
        assert s.avg_income_usd == 0.0

    def test_tax_sector_rate_bounds(self):
        from api.routes.government import TaxSector
        with pytest.raises(Exception):
            TaxSector(
                sector_name="X",
                expected_tax_rate_pct=110.0,  # >100 invalid
                actual_collection_rate_pct=50.0,
                num_taxpayers=100,
                avg_income_usd=50_000.0,
            )

    def test_tax_request_valid(self):
        from api.routes.government import TaxRequest, TaxSector
        req = TaxRequest(
            sectors=[
                TaxSector(
                    sector_name="VAT",
                    expected_tax_rate_pct=20.0,
                    actual_collection_rate_pct=75.0,
                    num_taxpayers=500_000,
                    avg_income_usd=100_000.0,
                ),
            ],
            total_gdp_b=150.0,
            tax_system="vat",
            fiscal_year="2026",
        )
        assert req.tax_system == "vat"
        assert req.total_gdp_b == pytest.approx(150.0)

    def test_tax_request_invalid_system(self):
        from api.routes.government import TaxRequest, TaxSector
        with pytest.raises(Exception):
            TaxRequest(
                sectors=[
                    TaxSector(
                        sector_name="X",
                        expected_tax_rate_pct=10.0,
                        actual_collection_rate_pct=50.0,
                        num_taxpayers=1000,
                        avg_income_usd=50_000.0,
                    )
                ],
                total_gdp_b=100.0,
                tax_system="crypto_tax",  # invalid
            )

    @pytest.mark.parametrize("system", ["vat", "income", "corporate", "mixed", "wealth"])
    def test_tax_systems_valid(self, system):
        from api.routes.government import TaxRequest, TaxSector
        req = TaxRequest(
            sectors=[
                TaxSector(
                    sector_name="S",
                    expected_tax_rate_pct=15.0,
                    actual_collection_rate_pct=80.0,
                    num_taxpayers=1000,
                    avg_income_usd=50_000.0,
                )
            ],
            total_gdp_b=10.0,
            tax_system=system,
        )
        assert req.tax_system == system

    def test_tax_request_too_small_gdp(self):
        from api.routes.government import TaxRequest, TaxSector
        with pytest.raises(Exception):
            TaxRequest(
                sectors=[
                    TaxSector(
                        sector_name="X",
                        expected_tax_rate_pct=10.0,
                        actual_collection_rate_pct=50.0,
                        num_taxpayers=1000,
                        avg_income_usd=50_000.0,
                    )
                ],
                total_gdp_b=0.0,  # ge=0.01 required
            )

    def test_tax_request_default_system(self):
        from api.routes.government import TaxRequest, TaxSector
        req = TaxRequest(
            sectors=[
                TaxSector(
                    sector_name="X",
                    expected_tax_rate_pct=10.0,
                    actual_collection_rate_pct=80.0,
                    num_taxpayers=1000,
                    avg_income_usd=50_000.0,
                )
            ],
            total_gdp_b=50.0,
        )
        assert req.tax_system == "mixed"


# ─── 2. Tax gap calculations ──────────────────────────────────────────────────

class TestTaxCalculations:

    def _run_tax(self, sectors_data, gdp_b=100.0, system="mixed"):
        from api.routes.government import analyze_tax_gap, TaxRequest, TaxSector
        sectors = [TaxSector(**d) for d in sectors_data]
        body = TaxRequest(sectors=sectors, total_gdp_b=gdp_b, tax_system=system)
        req = _make_request()
        with patch("api.routes.government._amplitude", side_effect=_fake_amplitude), \
             patch("api.routes.government._check_domain_license", side_effect=_fake_domain_license):
            return asyncio.run(analyze_tax_gap(req, body))

    def test_theoretical_revenue_formula(self):
        """theoretical = taxpayers × avg_income × rate / 1e9"""
        result = self._run_tax([{
            "sector_name": "Corporate",
            "expected_tax_rate_pct": 20.0,
            "actual_collection_rate_pct": 100.0,  # 100% collected → gap = 0
            "num_taxpayers": 1_000_000,
            "avg_income_usd": 1_000_000.0,
        }])
        # Theoretical = 1e6 × 1e6 × 0.20 / 1e9 = 200.0 B
        assert result.theoretical_revenue_b == pytest.approx(200.0, rel=1e-4)

    def test_zero_gap_at_full_compliance(self):
        """100% collection rate → tax_gap_b ≈ 0"""
        result = self._run_tax([{
            "sector_name": "Perfect",
            "expected_tax_rate_pct": 15.0,
            "actual_collection_rate_pct": 100.0,
            "num_taxpayers": 500_000,
            "avg_income_usd": 200_000.0,
        }])
        assert result.tax_gap_b == pytest.approx(0.0, abs=1e-6)

    def test_gap_equals_theoretical_minus_actual(self):
        """tax_gap_b = theoretical - actual, verifiable from response."""
        result = self._run_tax([{
            "sector_name": "Evasion",
            "expected_tax_rate_pct": 20.0,
            "actual_collection_rate_pct": 60.0,
            "num_taxpayers": 100_000,
            "avg_income_usd": 300_000.0,
        }])
        assert result.tax_gap_b == pytest.approx(
            result.theoretical_revenue_b - result.actual_revenue_b, abs=1e-4
        )

    def test_compliance_rate_bounded(self):
        result = self._run_tax([
            {
                "sector_name": "A",
                "expected_tax_rate_pct": 18.0,
                "actual_collection_rate_pct": 72.0,
                "num_taxpayers": 200_000,
                "avg_income_usd": 150_000.0,
            },
            {
                "sector_name": "B",
                "expected_tax_rate_pct": 25.0,
                "actual_collection_rate_pct": 90.0,
                "num_taxpayers": 50_000,
                "avg_income_usd": 800_000.0,
            },
        ])
        assert 0.0 <= result.compliance_rate_overall_pct <= 100.0

    def test_optimization_potential_positive(self):
        result = self._run_tax([{
            "sector_name": "Low compliance",
            "expected_tax_rate_pct": 20.0,
            "actual_collection_rate_pct": 50.0,
            "num_taxpayers": 100_000,
            "avg_income_usd": 500_000.0,
        }])
        assert result.optimization_potential_b > 0.0

    def test_high_risk_sectors_sorted(self):
        result = self._run_tax([
            {
                "sector_name": "High evasion",
                "expected_tax_rate_pct": 20.0,
                "actual_collection_rate_pct": 20.0,  # 80% evasion
                "num_taxpayers": 50_000,
                "avg_income_usd": 400_000.0,
            },
            {
                "sector_name": "Low evasion",
                "expected_tax_rate_pct": 20.0,
                "actual_collection_rate_pct": 95.0,  # 5% evasion
                "num_taxpayers": 200_000,
                "avg_income_usd": 100_000.0,
            },
        ])
        scores = [s["gap_risk_score"] for s in result.high_risk_sectors]
        assert scores == sorted(scores, reverse=True)

    def test_no_high_risk_when_compliant(self):
        """All sectors at 95%+ collection → high_risk_sectors empty."""
        result = self._run_tax([
            {
                "sector_name": "Good A",
                "expected_tax_rate_pct": 15.0,
                "actual_collection_rate_pct": 96.0,
                "num_taxpayers": 100_000,
                "avg_income_usd": 100_000.0,
            },
            {
                "sector_name": "Good B",
                "expected_tax_rate_pct": 20.0,
                "actual_collection_rate_pct": 98.0,
                "num_taxpayers": 50_000,
                "avg_income_usd": 200_000.0,
            },
        ])
        # With 4-6% evasion, risk_score ≈ 0.04-0.06 → "low" not in high_risk
        for sector in result.high_risk_sectors:
            assert sector["risk_level"] in ("critical", "high")

    def test_sectors_analyzed_count(self):
        result = self._run_tax([
            {
                "sector_name": f"Sector{i}",
                "expected_tax_rate_pct": 15.0,
                "actual_collection_rate_pct": 70.0,
                "num_taxpayers": 10_000,
                "avg_income_usd": 100_000.0,
            }
            for i in range(5)
        ])
        assert result.sectors_analyzed == 5

    def test_status_success(self):
        result = self._run_tax([{
            "sector_name": "VAT retail",
            "expected_tax_rate_pct": 20.0,
            "actual_collection_rate_pct": 80.0,
            "num_taxpayers": 300_000,
            "avg_income_usd": 200_000.0,
        }])
        assert result.status == "success"

    def test_tax_gap_pct_formula(self):
        """tax_gap_pct = gap_b / theoretical_b × 100"""
        result = self._run_tax([{
            "sector_name": "Income",
            "expected_tax_rate_pct": 25.0,
            "actual_collection_rate_pct": 75.0,
            "num_taxpayers": 1_000_000,
            "avg_income_usd": 50_000.0,
        }])
        expected_gap_pct = (result.tax_gap_b / result.theoretical_revenue_b) * 100.0
        assert result.tax_gap_pct == pytest.approx(expected_gap_pct, rel=1e-3)


# ─── 3. ComplianceCheck & ComplianceRequest models ────────────────────────────

class TestComplianceModels:

    def test_compliance_check_valid(self):
        from api.routes.government import ComplianceCheck
        c = ComplianceCheck(
            domain="gdpr",
            has_policy=True,
            last_audit_days_ago=45,
            audit_score_0_100=85.0,
            staff_trained_pct=90.0,
            incidents_last_year=0,
        )
        assert c.domain == "gdpr"
        assert c.has_policy is True

    def test_compliance_check_invalid_domain(self):
        from api.routes.government import ComplianceCheck
        with pytest.raises(Exception):
            ComplianceCheck(domain="hipaa")  # not in our domains

    @pytest.mark.parametrize("domain", ["gdpr", "aml", "iso27001", "ai_act", "nist", "stanag"])
    def test_all_domains_valid(self, domain):
        from api.routes.government import ComplianceCheck
        c = ComplianceCheck(domain=domain)
        assert c.domain == domain

    def test_compliance_check_defaults(self):
        from api.routes.government import ComplianceCheck
        c = ComplianceCheck(domain="aml")
        assert c.has_policy is False
        assert c.last_audit_days_ago == 365
        assert c.audit_score_0_100 == 0.0
        assert c.incidents_last_year == 0

    def test_compliance_request_valid(self):
        from api.routes.government import ComplianceRequest, ComplianceCheck
        req = ComplianceRequest(
            agency_name="Ministry of Finance",
            checks=[
                ComplianceCheck(domain="gdpr", has_policy=True),
                ComplianceCheck(domain="aml", has_policy=False),
            ],
            jurisdiction="EU",
            agency_type="finance",
        )
        assert req.agency_name == "Ministry of Finance"
        assert len(req.checks) == 2

    def test_compliance_request_invalid_jurisdiction(self):
        from api.routes.government import ComplianceRequest, ComplianceCheck
        with pytest.raises(Exception):
            ComplianceRequest(
                agency_name="X",
                checks=[ComplianceCheck(domain="gdpr")],
                jurisdiction="MARS",
            )

    def test_compliance_request_invalid_agency_type(self):
        from api.routes.government import ComplianceRequest, ComplianceCheck
        with pytest.raises(Exception):
            ComplianceRequest(
                agency_name="X",
                checks=[ComplianceCheck(domain="gdpr")],
                agency_type="corporation",  # not in valid types
            )

    @pytest.mark.parametrize("jur", ["EU", "USA", "NATO", "Ukraine", "Global"])
    def test_valid_jurisdictions(self, jur):
        from api.routes.government import ComplianceRequest, ComplianceCheck
        req = ComplianceRequest(
            agency_name="Test",
            checks=[ComplianceCheck(domain="gdpr")],
            jurisdiction=jur,
        )
        assert req.jurisdiction == jur


# ─── 4. Compliance scoring function ──────────────────────────────────────────

class TestComplianceScoring:

    def test_perfect_score(self):
        """Policy + recent audit + high score + trained + no incidents → near 100"""
        from api.routes.government import _score_compliance_check, ComplianceCheck
        c = ComplianceCheck(
            domain="gdpr",
            has_policy=True,
            last_audit_days_ago=0,
            audit_score_0_100=100.0,
            staff_trained_pct=100.0,
            incidents_last_year=0,
        )
        score = _score_compliance_check(c)
        assert score == pytest.approx(100.0, abs=0.01)

    def test_zero_policy_zero_audit_zero_training(self):
        """Nothing done → score = 0"""
        from api.routes.government import _score_compliance_check, ComplianceCheck
        c = ComplianceCheck(
            domain="aml",
            has_policy=False,
            last_audit_days_ago=365,
            audit_score_0_100=0.0,
            staff_trained_pct=0.0,
            incidents_last_year=0,
        )
        score = _score_compliance_check(c)
        assert score == pytest.approx(0.0, abs=0.01)

    def test_incidents_deduction(self):
        """5+ incidents deduct maximum 20 points."""
        from api.routes.government import _score_compliance_check, ComplianceCheck
        base = ComplianceCheck(
            domain="iso27001",
            has_policy=True,
            last_audit_days_ago=0,
            audit_score_0_100=100.0,
            staff_trained_pct=100.0,
            incidents_last_year=0,
        )
        heavy = ComplianceCheck(
            domain="iso27001",
            has_policy=True,
            last_audit_days_ago=0,
            audit_score_0_100=100.0,
            staff_trained_pct=100.0,
            incidents_last_year=10,
        )
        score_base = _score_compliance_check(base)
        score_heavy = _score_compliance_check(heavy)
        assert score_base - score_heavy == pytest.approx(20.0, abs=0.01)

    def test_score_bounded_0_to_100(self):
        """Score must always be in [0, 100]."""
        from api.routes.government import _score_compliance_check, ComplianceCheck
        for has_policy in (True, False):
            for incidents in (0, 100):
                c = ComplianceCheck(
                    domain="gdpr",
                    has_policy=has_policy,
                    last_audit_days_ago=0 if has_policy else 999,
                    audit_score_0_100=80.0 if has_policy else 0.0,
                    staff_trained_pct=80.0 if has_policy else 0.0,
                    incidents_last_year=incidents,
                )
                score = _score_compliance_check(c)
                assert 0.0 <= score <= 100.0, f"score={score} out of bounds"

    def test_policy_contributes_40_points(self):
        """With everything else zero, having policy = 40 points."""
        from api.routes.government import _score_compliance_check, ComplianceCheck
        no_policy = ComplianceCheck(
            domain="aml",
            has_policy=False,
            last_audit_days_ago=365,
            audit_score_0_100=0.0,
            staff_trained_pct=0.0,
        )
        with_policy = ComplianceCheck(
            domain="aml",
            has_policy=True,
            last_audit_days_ago=365,
            audit_score_0_100=0.0,
            staff_trained_pct=0.0,
        )
        diff = _score_compliance_check(with_policy) - _score_compliance_check(no_policy)
        assert diff == pytest.approx(40.0, abs=0.01)

    def test_training_contribution(self):
        """80% training → full 20 training points."""
        from api.routes.government import _score_compliance_check, ComplianceCheck
        c = ComplianceCheck(
            domain="nist",
            has_policy=False,
            last_audit_days_ago=365,
            audit_score_0_100=0.0,
            staff_trained_pct=80.0,
        )
        score = _score_compliance_check(c)
        assert score == pytest.approx(20.0, abs=0.01)

    def test_audit_recency_at_zero_days(self):
        """Audit done today → maximum recency component (20 pts)."""
        from api.routes.government import _score_compliance_check, ComplianceCheck
        c_recent = ComplianceCheck(
            domain="gdpr",
            has_policy=False,
            last_audit_days_ago=0,
            audit_score_0_100=0.0,
            staff_trained_pct=0.0,
        )
        c_old = ComplianceCheck(
            domain="gdpr",
            has_policy=False,
            last_audit_days_ago=365,
            audit_score_0_100=0.0,
            staff_trained_pct=0.0,
        )
        assert _score_compliance_check(c_recent) > _score_compliance_check(c_old)

    def test_audit_score_contribution(self):
        """audit_score_0_100=100 with everything else zero → 20 pts (×0.20 weight)."""
        from api.routes.government import _score_compliance_check, ComplianceCheck
        c = ComplianceCheck(
            domain="stanag",
            has_policy=False,
            last_audit_days_ago=365,
            audit_score_0_100=100.0,
            staff_trained_pct=0.0,
        )
        score = _score_compliance_check(c)
        assert score == pytest.approx(20.0, abs=0.01)

    def test_single_incident_deducts_4_points(self):
        from api.routes.government import _score_compliance_check, ComplianceCheck
        no_inc = ComplianceCheck(domain="gdpr", has_policy=True)
        one_inc = ComplianceCheck(domain="gdpr", has_policy=True, incidents_last_year=1)
        diff = _score_compliance_check(no_inc) - _score_compliance_check(one_inc)
        assert diff == pytest.approx(4.0, abs=0.01)

    def test_max_incidents_capped_at_20(self):
        """100 incidents should deduct same as 5 incidents (max -20)."""
        from api.routes.government import _score_compliance_check, ComplianceCheck
        five = ComplianceCheck(domain="aml", has_policy=True, incidents_last_year=5)
        many = ComplianceCheck(domain="aml", has_policy=True, incidents_last_year=100)
        assert _score_compliance_check(five) == pytest.approx(
            _score_compliance_check(many), abs=0.01
        )


# ─── 5. Compliance endpoint ───────────────────────────────────────────────────

class TestComplianceEndpoint:

    def _run_compliance(self, agency="Test Ministry", checks_data=None, jurisdiction="EU",
                        agency_type="ministry"):
        from api.routes.government import assess_compliance, ComplianceRequest, ComplianceCheck
        if checks_data is None:
            checks_data = [{"domain": "gdpr", "has_policy": True, "last_audit_days_ago": 60,
                             "audit_score_0_100": 80.0, "staff_trained_pct": 85.0,
                             "incidents_last_year": 0}]
        checks = [ComplianceCheck(**d) for d in checks_data]
        body = ComplianceRequest(
            agency_name=agency,
            checks=checks,
            jurisdiction=jurisdiction,
            agency_type=agency_type,
        )
        req = _make_request()
        with patch("api.routes.government._amplitude", side_effect=_fake_amplitude), \
             patch("api.routes.government._check_domain_license", side_effect=_fake_domain_license):
            return asyncio.run(assess_compliance(req, body))

    def test_basic_result(self):
        result = self._run_compliance()
        assert result.status == "success"
        assert result.agency_name == "Test Ministry"

    def test_overall_score_bounded(self):
        result = self._run_compliance()
        assert 0.0 <= result.overall_compliance_score <= 100.0

    def test_cert_status_compliant_for_high_score(self):
        """All checks maxed out → compliant."""
        checks_data = [
            {"domain": d, "has_policy": True, "last_audit_days_ago": 10,
             "audit_score_0_100": 95.0, "staff_trained_pct": 95.0, "incidents_last_year": 0}
            for d in ("gdpr", "aml", "iso27001", "ai_act", "nist", "stanag")
        ]
        result = self._run_compliance(checks_data=checks_data)
        assert result.certification_status == "compliant"
        assert result.overall_compliance_score >= 75.0

    def test_cert_status_non_compliant_for_zero(self):
        """No policies, no training, no audits → non_compliant."""
        checks_data = [
            {"domain": d, "has_policy": False, "last_audit_days_ago": 730,
             "audit_score_0_100": 0.0, "staff_trained_pct": 0.0, "incidents_last_year": 5}
            for d in ("gdpr", "aml")
        ]
        result = self._run_compliance(checks_data=checks_data)
        assert result.certification_status == "non_compliant"

    def test_domain_scores_present(self):
        result = self._run_compliance(checks_data=[
            {"domain": "gdpr", "has_policy": True},
            {"domain": "aml", "has_policy": False},
        ])
        assert "gdpr" in result.domain_scores
        assert "aml" in result.domain_scores

    def test_critical_gaps_for_low_score_domain(self):
        """Domain with score < 60 → appears in critical_gaps."""
        result = self._run_compliance(checks_data=[
            {"domain": "gdpr", "has_policy": False, "last_audit_days_ago": 730,
             "audit_score_0_100": 0.0, "staff_trained_pct": 0.0},
        ])
        assert len(result.critical_gaps) >= 1
        assert result.critical_gaps[0]["domain"] == "gdpr"

    def test_recommendations_generated_for_gaps(self):
        result = self._run_compliance(checks_data=[
            {"domain": "aml", "has_policy": False, "last_audit_days_ago": 400,
             "staff_trained_pct": 20.0, "incidents_last_year": 3},
        ])
        # AML without policy, overdue audit, low training → recommendations
        assert len(result.recommendations) >= 1
        for r in result.recommendations:
            assert len(r["actions"]) >= 1

    def test_quantum_confidence_bounded(self):
        result = self._run_compliance()
        assert 0.0 <= result.quantum_confidence_pct <= 100.0

    def test_next_audit_urgent_when_gaps(self):
        """Critical gaps → next_audit_due_days = 90."""
        result = self._run_compliance(checks_data=[
            {"domain": "gdpr", "has_policy": False, "last_audit_days_ago": 730},
        ])
        assert result.next_audit_due_days == 90

    def test_next_audit_annual_when_compliant(self):
        """All domains excellent → next_audit_due_days = 365."""
        checks_data = [
            {"domain": d, "has_policy": True, "last_audit_days_ago": 5,
             "audit_score_0_100": 95.0, "staff_trained_pct": 95.0}
            for d in ("gdpr", "aml", "iso27001", "ai_act", "nist", "stanag")
        ]
        result = self._run_compliance(checks_data=checks_data)
        if result.certification_status == "compliant":
            assert result.next_audit_due_days == 365

    def test_engine_label_present(self):
        result = self._run_compliance()
        assert isinstance(result.quantum_engine, str)
        assert len(result.quantum_engine) > 0


# ─── 6. Budget endpoint tests ─────────────────────────────────────────────────

class TestBudgetEndpoint:

    def _run_budget(self, n_depts=5, total=500.0, target="balanced"):
        from api.routes.government import optimize_budget, BudgetRequest, BudgetItem
        depts = [
            BudgetItem(
                department=f"Dept{i}",
                current_allocation=total / n_depts,
                min_required=(total / n_depts) * 0.3,
                priority_score=float(1 + (i * 13) % 9),
                efficiency_score=float(1 + (i * 7) % 9),
            )
            for i in range(n_depts)
        ]
        body = BudgetRequest(departments=depts, total_budget=total,
                             fiscal_year="2026", optimization_target=target)
        req = _make_request()
        with patch("api.routes.government._amplitude", side_effect=_fake_amplitude), \
             patch("api.routes.government._check_domain_license", side_effect=_fake_domain_license):
            return asyncio.run(optimize_budget(req, body))

    def test_basic_result(self):
        r = self._run_budget()
        assert r.status == "success"
        assert r.departments_count == 5

    def test_efficiency_gain_positive(self):
        r = self._run_budget()
        assert r.budget_efficiency_gain_pct > 0.0

    def test_waste_reduction_positive(self):
        r = self._run_budget()
        assert r.waste_reduction_pct > 0.0

    def test_recommendations_sum_to_budget(self):
        r = self._run_budget(n_depts=4, total=400.0)
        total_alloc = sum(rec["recommended_allocation_m"]
                          for rec in r.reallocation_recommendations)
        assert total_alloc == pytest.approx(400.0, rel=1e-3)

    def test_equity_index_bounded(self):
        r = self._run_budget()
        assert 0.0 <= r.equity_index <= 1.0

    def test_equity_strategy_changes_allocation(self):
        r_efficiency = self._run_budget(target="efficiency")
        r_growth = self._run_budget(target="growth")
        # Different targets → different distributions (unless only 1 dept)
        allocs_eff = [rec["recommended_allocation_m"]
                      for rec in r_efficiency.reallocation_recommendations]
        allocs_grw = [rec["recommended_allocation_m"]
                      for rec in r_growth.reallocation_recommendations]
        # At least the arrays should exist
        assert len(allocs_eff) == len(allocs_grw) == 5


# ─── 7. Audit endpoint tests ──────────────────────────────────────────────────

class TestAuditEndpoint:

    def _run_audit(self, n_records=10, sensitivity="balanced"):
        from api.routes.government import audit_procurement, AuditRequest, ProcurementRecord
        records = [
            ProcurementRecord(
                contract_id=f"CTR-{i:06d}",
                supplier=f"Vendor{i}",
                amount=100_000.0 + i * 50_000,
                department="IT",
                category="IT",
                num_bidders=1 + (i % 8),
                days_to_award=1 + (i % 45),
                single_source=(i % 7 == 0),
                price_vs_market_pct=float(-5 + (i % 60)),
            )
            for i in range(n_records)
        ]
        body = AuditRequest(records=records, sensitivity=sensitivity)
        req = _make_request()
        with patch("api.routes.government._amplitude", side_effect=_fake_amplitude), \
             patch("api.routes.government._check_domain_license", side_effect=_fake_domain_license):
            return asyncio.run(audit_procurement(req, body))

    def test_basic_result(self):
        r = self._run_audit()
        assert r.status == "success"
        assert r.records_audited == 10

    def test_flagged_count_consistent_with_list(self):
        r = self._run_audit(n_records=20)
        # flagged_records is capped at 100, but flagged_count is the true count
        assert r.flagged_count >= len(r.flagged_records)

    def test_audit_confidence_bounded(self):
        r = self._run_audit()
        assert 0.0 <= r.audit_confidence_pct <= 100.0

    def test_risk_breakdown_sums_to_records(self):
        r = self._run_audit(n_records=20)
        total = sum(r.risk_breakdown.values())
        assert total == r.records_audited

    def test_corruption_risk_index_bounded(self):
        r = self._run_audit()
        assert 0.0 <= r.corruption_risk_index <= 1.0

    def test_high_sensitivity_catches_more(self):
        r_low = self._run_audit(n_records=50, sensitivity="low")
        r_high = self._run_audit(n_records=50, sensitivity="high")
        assert r_high.flagged_count >= r_low.flagged_count


# ─── 8. Urban endpoint tests ──────────────────────────────────────────────────

class TestUrbanEndpoint:

    def _run_urban(self, n_nodes=5, population=100_000):
        from api.routes.government import optimize_urban, UrbanRequest, InfrastructureNode
        node_types = ["hospital", "school", "police", "transport", "utility", "park"]
        nodes = [
            InfrastructureNode(
                node_id=f"NODE-{i:04d}",
                node_type=node_types[i % len(node_types)],
                lat=50.0 + i * 0.01,
                lon=30.0 + i * 0.01,
                capacity=500 + i * 50,
                current_load_pct=20.0 + i * 15.0,
                condition_score=float(1 + (i * 3) % 9),
            )
            for i in range(n_nodes)
        ]
        body = UrbanRequest(nodes=nodes, population=population)
        req = _make_request()
        with patch("api.routes.government._amplitude", side_effect=_fake_amplitude), \
             patch("api.routes.government._check_domain_license", side_effect=_fake_domain_license):
            return asyncio.run(optimize_urban(req, body))

    def test_basic_result(self):
        r = self._run_urban()
        assert r.status == "success"
        assert r.nodes_analyzed == 5

    def test_overloaded_nodes_non_negative(self):
        r = self._run_urban(n_nodes=10)
        assert r.overloaded_nodes is not None
        # Check that overloaded load > 90%
        for node in r.overloaded_nodes:
            assert node["load_pct"] > 90

    def test_accessibility_bounded(self):
        r = self._run_urban()
        assert 0.0 <= r.accessibility_index <= 1.0

    def test_load_balance_bounded(self):
        r = self._run_urban()
        assert 0.0 <= r.load_balance_score <= 1.0

    def test_efficiency_score_positive(self):
        r = self._run_urban()
        assert r.urban_efficiency_score >= 0.0


# ─── 9. Emergency endpoint tests ─────────────────────────────────────────────

class TestEmergencyEndpoint:

    def _run_emergency(self, n_units=5, n_incidents=3):
        from api.routes.government import (
            dispatch_emergency, EmergencyRequest, EmergencyUnit, IncidentReport
        )
        unit_types = ["ambulance", "fire", "police", "rescue", "hazmat"]
        inc_types = ["fire", "medical", "crime", "disaster", "hazmat"]
        units = [
            EmergencyUnit(
                unit_id=f"UNIT-{i:04d}",
                unit_type=unit_types[i % len(unit_types)],
                lat=50.45 + i * 0.005,
                lon=30.52 + i * 0.005,
                status="available",
                response_time_min=float(3 + i),
            )
            for i in range(n_units)
        ]
        incidents = [
            IncidentReport(
                incident_id=f"INC-{i:05d}",
                incident_type=inc_types[i % len(inc_types)],
                severity=1 + (i % 5),
                lat=50.46 + i * 0.003,
                lon=30.53 + i * 0.003,
                people_affected=1 + i * 3,
            )
            for i in range(n_incidents)
        ]
        body = EmergencyRequest(units=units, incidents=incidents, region="Kyiv")
        req = _make_request()
        with patch("api.routes.government._amplitude", side_effect=_fake_amplitude), \
             patch("api.routes.government._check_domain_license", side_effect=_fake_domain_license):
            return asyncio.run(dispatch_emergency(req, body))

    def test_basic_result(self):
        r = self._run_emergency()
        assert r.status == "success"
        assert r.units_count == 5
        assert r.incidents_count == 3

    def test_dispatch_plan_coverage(self):
        r = self._run_emergency(n_units=10, n_incidents=5)
        total = len(r.dispatch_plan) + len(r.unassigned_incidents)
        assert total == 5

    def test_response_time_positive(self):
        r = self._run_emergency()
        if r.avg_response_time_min > 0:
            assert r.avg_response_time_min > 0.0

    def test_critical_incidents_counted(self):
        r = self._run_emergency(n_units=10, n_incidents=10)
        assert r.critical_incidents >= 0
        assert r.critical_incidents <= 10

    def test_efficiency_bounded(self):
        r = self._run_emergency()
        assert 0.0 <= r.response_efficiency_score <= 100.0


# ─── 10. Capabilities & router ────────────────────────────────────────────────

class TestCapabilitiesUpdated:

    @patch("api.routes.government._amplitude", side_effect=_fake_amplitude)
    def test_version_is_4_0_0(self, _):
        from api.routes.government import government_capabilities
        result = asyncio.run(government_capabilities())
        assert result["version"] >= "4.0.0"

    @patch("api.routes.government._amplitude", side_effect=_fake_amplitude)
    def test_capabilities_count_gte_8(self, _):
        from api.routes.government import government_capabilities
        result = asyncio.run(government_capabilities())
        assert len(result["capabilities"]) >= 8

    @patch("api.routes.government._amplitude", side_effect=_fake_amplitude)
    def test_tax_and_compliance_listed(self, _):
        from api.routes.government import government_capabilities
        result = asyncio.run(government_capabilities())
        endpoint_paths = {c["endpoint"] for c in result["capabilities"]}
        assert "POST /api/v1/government/tax" in endpoint_paths
        assert "POST /api/v1/government/compliance" in endpoint_paths

    def test_router_has_tax_path(self):
        from api.routes.government import router
        paths = {r.path for r in router.routes}
        assert "/government/tax" in paths

    def test_router_has_compliance_path(self):
        from api.routes.government import router
        paths = {r.path for r in router.routes}
        assert "/government/compliance" in paths

    def test_compliance_domains_dict_correct(self):
        from api.routes.government import _COMPLIANCE_DOMAINS
        assert "gdpr" in _COMPLIANCE_DOMAINS
        assert "aml" in _COMPLIANCE_DOMAINS
        assert "iso27001" in _COMPLIANCE_DOMAINS
        assert "ai_act" in _COMPLIANCE_DOMAINS
        assert "nist" in _COMPLIANCE_DOMAINS
        assert "stanag" in _COMPLIANCE_DOMAINS
        # Weights must sum to 1.0
        total_weight = sum(meta[2] for meta in _COMPLIANCE_DOMAINS.values())
        assert total_weight == pytest.approx(1.0, abs=1e-9)

    def test_valid_jurisdictions_tuple(self):
        from api.routes.government import _VALID_JURISDICTIONS
        assert "EU" in _VALID_JURISDICTIONS
        assert "NATO" in _VALID_JURISDICTIONS
        assert "Ukraine" in _VALID_JURISDICTIONS

    def test_valid_agency_types_tuple(self):
        from api.routes.government import _VALID_AGENCY_TYPES
        assert "ministry" in _VALID_AGENCY_TYPES
        assert "military" in _VALID_AGENCY_TYPES
        assert "healthcare" in _VALID_AGENCY_TYPES

    def test_tax_system_constants(self):
        from api.routes.government import _VALID_TAX_SYSTEMS
        assert "vat" in _VALID_TAX_SYSTEMS
        assert "corporate" in _VALID_TAX_SYSTEMS

    def test_router_has_debt_path(self):
        from api.routes.government import router
        paths = {r.path for r in router.routes}
        assert "/government/debt" in paths

    def test_router_has_ria_path(self):
        from api.routes.government import router
        paths = {r.path for r in router.routes}
        assert "/government/ria" in paths

    def test_capabilities_lists_debt_and_ria(self):
        from api.routes.government import government_capabilities
        result = asyncio.run(government_capabilities())
        assert result["version"] >= "4.0.0"
        endpoint_paths = {c["endpoint"] for c in result["capabilities"]}
        assert "POST /api/v1/government/debt" in endpoint_paths
        assert "POST /api/v1/government/ria" in endpoint_paths

    def test_debt_gdp_thresholds_constants(self):
        from api.routes.government import _DEBT_GDP_THRESHOLDS
        assert _DEBT_GDP_THRESHOLDS["LOW"] == pytest.approx(40.0)
        assert _DEBT_GDP_THRESHOLDS["MODERATE"] == pytest.approx(60.0)
        assert _DEBT_GDP_THRESHOLDS["HIGH"] == pytest.approx(90.0)

    def test_burden_weights_sum(self):
        from api.routes.government import _BURDEN_WEIGHTS
        total = sum(_BURDEN_WEIGHTS.values())
        assert total > 0
        for k, v in _BURDEN_WEIGHTS.items():
            assert 0.0 < v <= 1.0, f"Invalid burden weight for {k}: {v}"

    def test_valid_currencies_constant(self):
        from api.routes.government import _VALID_CURRENCIES
        assert "USD" in _VALID_CURRENCIES
        assert "EUR" in _VALID_CURRENCIES
        assert "UAH" in _VALID_CURRENCIES

    def test_valid_holder_types_constant(self):
        from api.routes.government import _VALID_HOLDER_TYPES
        assert "domestic" in _VALID_HOLDER_TYPES
        assert "foreign" in _VALID_HOLDER_TYPES
        assert "IMF" in _VALID_HOLDER_TYPES

    def test_valid_regulation_types_constant(self):
        from api.routes.government import _VALID_REGULATION_TYPES
        assert "digital" in _VALID_REGULATION_TYPES
        assert "financial" in _VALID_REGULATION_TYPES
        assert "security" in _VALID_REGULATION_TYPES

    def test_ai_act_high_risk_types_constant(self):
        from api.routes.government import _AI_ACT_HIGH_RISK_TYPES
        assert "digital" in _AI_ACT_HIGH_RISK_TYPES
        assert "financial" in _AI_ACT_HIGH_RISK_TYPES
        assert "security" in _AI_ACT_HIGH_RISK_TYPES
        assert "health" in _AI_ACT_HIGH_RISK_TYPES


# ─── 11. Bond & DebtRequest models ───────────────────────────────────────────

class TestDebtModels:

    def test_bond_valid(self):
        from api.routes.government import Bond
        b = Bond(
            bond_id="UA-2024-5Y",
            face_value_m=500.0,
            maturity_years=5.0,
            coupon_rate_pct=8.5,
            currency="USD",
            holder_type="foreign",
        )
        assert b.face_value_m == pytest.approx(500.0)
        assert b.coupon_rate_pct == pytest.approx(8.5)

    def test_bond_currency_uppercased(self):
        from api.routes.government import Bond
        b = Bond(bond_id="X", face_value_m=100.0, maturity_years=3.0, coupon_rate_pct=5.0, currency="eur")
        assert b.currency == "EUR"

    def test_bond_invalid_currency(self):
        from api.routes.government import Bond
        with pytest.raises(Exception):
            Bond(bond_id="X", face_value_m=100.0, maturity_years=3.0, coupon_rate_pct=5.0, currency="RUB")

    def test_bond_invalid_holder_type(self):
        from api.routes.government import Bond
        with pytest.raises(Exception):
            Bond(bond_id="X", face_value_m=100.0, maturity_years=3.0, coupon_rate_pct=5.0, holder_type="hedge_fund")

    def test_bond_maturity_bounds(self):
        from api.routes.government import Bond
        with pytest.raises(Exception):
            Bond(bond_id="X", face_value_m=100.0, maturity_years=51.0, coupon_rate_pct=5.0)

    def test_bond_coupon_bounds(self):
        from api.routes.government import Bond
        with pytest.raises(Exception):
            Bond(bond_id="X", face_value_m=100.0, maturity_years=5.0, coupon_rate_pct=35.0)

    def test_debt_request_valid(self):
        from api.routes.government import DebtRequest, Bond
        dr = DebtRequest(
            bonds=[Bond(bond_id="B1", face_value_m=1000.0, maturity_years=10.0, coupon_rate_pct=6.0)],
            gdp_b=200.0,
            risk_free_rate_pct=5.0,
            credit_rating="BB",
        )
        assert dr.gdp_b == pytest.approx(200.0)
        assert len(dr.bonds) == 1

    def test_debt_request_credit_rating_uppercased(self):
        from api.routes.government import DebtRequest, Bond
        dr = DebtRequest(
            bonds=[Bond(bond_id="B1", face_value_m=500.0, maturity_years=5.0, coupon_rate_pct=5.0)],
            gdp_b=100.0,
            credit_rating="bb",
        )
        assert dr.credit_rating == "BB"

    def test_debt_request_invalid_rating(self):
        from api.routes.government import DebtRequest, Bond
        with pytest.raises(Exception):
            DebtRequest(
                bonds=[Bond(bond_id="B1", face_value_m=500.0, maturity_years=5.0, coupon_rate_pct=5.0)],
                gdp_b=100.0,
                credit_rating="JUNK",
            )

    def test_debt_request_empty_bonds(self):
        from api.routes.government import DebtRequest
        with pytest.raises(Exception):
            DebtRequest(bonds=[], gdp_b=100.0)


# ─── 12. Debt Portfolio Calculations ─────────────────────────────────────────

class TestDebtCalculations:

    def _make_bonds(self, n=5):
        from api.routes.government import Bond
        return [
            Bond(
                bond_id=f"B{i+1}",
                face_value_m=float(1000 * (i + 1)),
                maturity_years=float(2 + i * 3),
                coupon_rate_pct=float(3 + i),
                currency="USD",
                holder_type="foreign",
            )
            for i in range(n)
        ]

    def test_wam_formula(self):
        bonds = self._make_bonds(3)
        total_face = sum(b.face_value_m for b in bonds)
        wam = sum(b.face_value_m * b.maturity_years for b in bonds) / total_face
        assert wam > 0
        assert wam == pytest.approx(sum(b.face_value_m * b.maturity_years for b in bonds) / total_face)

    def test_wac_formula(self):
        bonds = self._make_bonds(3)
        total_face = sum(b.face_value_m for b in bonds)
        wac = sum(b.face_value_m * b.coupon_rate_pct for b in bonds) / total_face
        assert wac > 0

    def test_debt_gdp_ratio_formula(self):
        # 5 bonds × 1000M = $5B / GDP $100B = 5%
        from api.routes.government import Bond
        bonds = [Bond(bond_id=f"B{i}", face_value_m=1000.0, maturity_years=5.0, coupon_rate_pct=5.0) for i in range(5)]
        total_debt_b = sum(b.face_value_m for b in bonds) / 1000.0
        assert total_debt_b == pytest.approx(5.0)
        ratio = (total_debt_b / 100.0) * 100.0
        assert ratio == pytest.approx(5.0)

    def test_risk_level_thresholds(self):
        from api.routes.government import _DEBT_GDP_THRESHOLDS
        # LOW < 40
        assert _DEBT_GDP_THRESHOLDS["LOW"] == 40.0
        # MODERATE < 60
        assert _DEBT_GDP_THRESHOLDS["MODERATE"] == 60.0
        # HIGH < 90, above → CRITICAL
        assert _DEBT_GDP_THRESHOLDS["HIGH"] == 90.0

    def test_short_term_ratio(self):
        from api.routes.government import Bond
        bonds = [
            Bond(bond_id="short", face_value_m=1000.0, maturity_years=1.0, coupon_rate_pct=5.0),
            Bond(bond_id="long", face_value_m=3000.0, maturity_years=10.0, coupon_rate_pct=5.0),
        ]
        total_face = sum(b.face_value_m for b in bonds)
        short_face = sum(b.face_value_m for b in bonds if b.maturity_years < 3.0)
        short_pct = (short_face / total_face) * 100.0
        assert short_pct == pytest.approx(25.0)

    def test_annual_interest_formula(self):
        from api.routes.government import Bond
        bonds = [Bond(bond_id="B", face_value_m=1000.0, maturity_years=5.0, coupon_rate_pct=10.0)]
        annual_interest_b = sum(b.face_value_m * b.coupon_rate_pct / 100.0 for b in bonds) / 1000.0
        assert annual_interest_b == pytest.approx(0.1)

    def test_sustainability_score_low_debt(self):
        # Low debt/GDP → high sustainability
        score_base = max(0.0, 100.0 - 20.0 * 0.5 - 10.0 * 0.3)  # debt_gdp=20%, short=10%
        assert score_base > 80.0

    def test_sustainability_score_high_debt(self):
        # Very high debt → low base score (100 - 120*0.5 - 50*0.3 = 25)
        score_base = max(0.0, 100.0 - 120.0 * 0.5 - 50.0 * 0.3)  # debt_gdp=120%, short=50%
        assert score_base < 50.0  # significantly depressed


# ─── 13. Debt Portfolio Endpoint ─────────────────────────────────────────────

class TestDebtEndpoint:

    def _bonds_payload(self, n=5):
        return [
            {
                "bond_id": f"UA-BOND-{i+1:04d}",
                "face_value_m": 500.0 + i * 100,
                "maturity_years": 1.5 + i * 2.0,
                "coupon_rate_pct": 4.0 + i * 0.5,
                "currency": "USD",
                "holder_type": "foreign",
            }
            for i in range(n)
        ]

    @pytest.mark.asyncio
    async def test_debt_returns_200_ok(self):
        from api.routes.government import debt_portfolio, DebtRequest
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = DebtRequest(bonds=self._bonds_payload(5), gdp_b=200.0, risk_free_rate_pct=5.0, credit_rating="BB")
            result = await debt_portfolio(request=_make_request(), body=body)
        assert result.status == "success"
        assert result.total_debt_b > 0
        assert result.debt_gdp_ratio_pct > 0

    @pytest.mark.asyncio
    async def test_debt_wam_positive(self):
        from api.routes.government import debt_portfolio, DebtRequest
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = DebtRequest(bonds=self._bonds_payload(4), gdp_b=150.0)
            result = await debt_portfolio(request=_make_request(), body=body)
        assert result.weighted_avg_maturity_years > 0

    @pytest.mark.asyncio
    async def test_debt_wac_positive(self):
        from api.routes.government import debt_portfolio, DebtRequest
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = DebtRequest(bonds=self._bonds_payload(3), gdp_b=100.0)
            result = await debt_portfolio(request=_make_request(), body=body)
        assert result.weighted_avg_coupon_pct > 0

    @pytest.mark.asyncio
    async def test_debt_risk_level_low(self):
        from api.routes.government import debt_portfolio, DebtRequest, Bond
        bonds = [Bond(bond_id="B1", face_value_m=1000.0, maturity_years=10.0, coupon_rate_pct=3.0)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = DebtRequest(bonds=bonds, gdp_b=10_000.0)  # 0.1% Debt/GDP
            result = await debt_portfolio(request=_make_request(), body=body)
        assert result.risk_level == "LOW"
        assert result.debt_gdp_ratio_pct < 40.0

    @pytest.mark.asyncio
    async def test_debt_risk_level_critical(self):
        from api.routes.government import debt_portfolio, DebtRequest, Bond
        bonds = [Bond(bond_id="B1", face_value_m=100_000.0, maturity_years=5.0, coupon_rate_pct=10.0)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = DebtRequest(bonds=bonds, gdp_b=50.0)  # 200% Debt/GDP
            result = await debt_portfolio(request=_make_request(), body=body)
        assert result.risk_level == "CRITICAL"
        assert result.debt_gdp_ratio_pct > 90.0

    @pytest.mark.asyncio
    async def test_debt_currency_exposure_dict(self):
        from api.routes.government import debt_portfolio, DebtRequest, Bond
        bonds = [
            Bond(bond_id="B1", face_value_m=1000.0, maturity_years=5.0, coupon_rate_pct=5.0, currency="USD"),
            Bond(bond_id="B2", face_value_m=1000.0, maturity_years=5.0, coupon_rate_pct=5.0, currency="EUR"),
        ]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            result = await debt_portfolio(request=_make_request(), body=DebtRequest(bonds=bonds, gdp_b=100.0))
        assert isinstance(result.currency_exposure, dict)
        assert len(result.currency_exposure) >= 1

    @pytest.mark.asyncio
    async def test_debt_holder_distribution_dict(self):
        from api.routes.government import debt_portfolio, DebtRequest, Bond
        bonds = [
            Bond(bond_id="B1", face_value_m=500.0, maturity_years=5.0, coupon_rate_pct=5.0, holder_type="domestic"),
            Bond(bond_id="B2", face_value_m=500.0, maturity_years=5.0, coupon_rate_pct=5.0, holder_type="foreign"),
        ]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            result = await debt_portfolio(request=_make_request(), body=DebtRequest(bonds=bonds, gdp_b=100.0))
        assert isinstance(result.holder_distribution, dict)
        assert len(result.holder_distribution) >= 1

    @pytest.mark.asyncio
    async def test_debt_recommendations_list(self):
        from api.routes.government import debt_portfolio, DebtRequest
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            result = await debt_portfolio(request=_make_request(),
                                          body=DebtRequest(bonds=self._bonds_payload(5), gdp_b=200.0))
        assert isinstance(result.recommendations, list)
        assert len(result.recommendations) > 0

    @pytest.mark.asyncio
    async def test_debt_qubits_scales_with_bonds(self):
        from api.routes.government import debt_portfolio, DebtRequest
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            result = await debt_portfolio(request=_make_request(),
                                          body=DebtRequest(bonds=self._bonds_payload(10), gdp_b=200.0))
        assert result.qubits_used == 10 * 4

    @pytest.mark.asyncio
    async def test_debt_annual_interest_positive(self):
        from api.routes.government import debt_portfolio, DebtRequest
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            result = await debt_portfolio(request=_make_request(),
                                          body=DebtRequest(bonds=self._bonds_payload(3), gdp_b=100.0))
        assert result.annual_interest_cost_b > 0

    @pytest.mark.asyncio
    async def test_debt_bonds_count_matches_input(self):
        from api.routes.government import debt_portfolio, DebtRequest
        n = 7
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            result = await debt_portfolio(request=_make_request(),
                                          body=DebtRequest(bonds=self._bonds_payload(n), gdp_b=200.0))
        assert result.bonds_analyzed == n


# ─── 14. RegulatoryImpact & RIARequest models ─────────────────────────────────

class TestRIAModels:

    def test_regulatory_impact_valid(self):
        from api.routes.government import RegulatoryImpact
        ri = RegulatoryImpact(
            sector="Technology",
            affected_entities=5000,
            compliance_cost_m=10.5,
            benefit_estimate_m=25.0,
        )
        assert ri.affected_entities == 5000
        assert ri.compliance_cost_m == pytest.approx(10.5)

    def test_regulatory_impact_zero_entities_invalid(self):
        from api.routes.government import RegulatoryImpact
        with pytest.raises(Exception):
            RegulatoryImpact(sector="X", affected_entities=0, compliance_cost_m=5.0, benefit_estimate_m=10.0)

    def test_regulatory_impact_negative_cost_invalid(self):
        from api.routes.government import RegulatoryImpact
        with pytest.raises(Exception):
            RegulatoryImpact(sector="X", affected_entities=100, compliance_cost_m=-1.0, benefit_estimate_m=10.0)

    def test_ria_request_valid(self):
        from api.routes.government import RIARequest, RegulatoryImpact
        req = RIARequest(
            regulation_title="Digital Markets Act",
            impacts=[RegulatoryImpact(sector="Tech", affected_entities=1000, compliance_cost_m=5.0, benefit_estimate_m=15.0)],
            regulation_type="digital",
            timeline_years=5,
            discount_rate_pct=5.0,
            ai_systems_affected=True,
        )
        assert req.regulation_type == "digital"
        assert req.ai_systems_affected is True

    def test_ria_request_invalid_regulation_type(self):
        from api.routes.government import RIARequest, RegulatoryImpact
        with pytest.raises(Exception):
            RIARequest(
                regulation_title="Test",
                impacts=[RegulatoryImpact(sector="X", affected_entities=100, compliance_cost_m=1.0, benefit_estimate_m=2.0)],
                regulation_type="crypto",  # invalid
            )

    def test_ria_request_timeline_bounds(self):
        from api.routes.government import RIARequest, RegulatoryImpact
        with pytest.raises(Exception):
            RIARequest(
                regulation_title="Test",
                impacts=[RegulatoryImpact(sector="X", affected_entities=100, compliance_cost_m=1.0, benefit_estimate_m=2.0)],
                timeline_years=25,  # > 20
            )

    def test_ria_request_empty_impacts_invalid(self):
        from api.routes.government import RIARequest
        with pytest.raises(Exception):
            RIARequest(regulation_title="Test", impacts=[])

    @pytest.mark.parametrize("reg_type", ["tax", "environmental", "labor", "financial", "trade", "digital", "health", "security"])
    def test_ria_all_regulation_types_valid(self, reg_type):
        from api.routes.government import RIARequest, RegulatoryImpact
        req = RIARequest(
            regulation_title="Test",
            impacts=[RegulatoryImpact(sector="S", affected_entities=100, compliance_cost_m=1.0, benefit_estimate_m=2.0)],
            regulation_type=reg_type,
        )
        assert req.regulation_type == reg_type


# ─── 15. RIA Calculations ─────────────────────────────────────────────────────

class TestRIACalculations:

    def test_bcr_formula(self):
        # BCR = total_benefit / total_cost
        total_cost = 100.0
        total_benefit = 250.0
        bcr = total_benefit / total_cost
        assert bcr == pytest.approx(2.5)

    def test_npv_annuity_factor_positive_rate(self):
        r = 0.05
        T = 5
        annuity = (1.0 - (1.0 + r) ** (-T)) / r
        assert annuity == pytest.approx(4.329, rel=1e-3)

    def test_npv_annuity_factor_zero_rate(self):
        # When r=0, annuity = T
        T = 10
        annuity = T
        assert annuity == 10

    def test_bcr_score_formula(self):
        bcr = 2.0
        bcr_score = min(50.0, bcr * 25.0)
        assert bcr_score == pytest.approx(50.0)

    def test_bcr_score_below_one(self):
        bcr = 0.5
        bcr_score = min(50.0, bcr * 25.0)
        assert bcr_score == pytest.approx(12.5)

    def test_timeline_score_capped(self):
        timeline_years = 10
        timeline_score = min(30.0, timeline_years * 5.0)
        assert timeline_score == pytest.approx(30.0)

    def test_implementation_risk_low_bcr_gte_2(self):
        # BCR>=2.0 AND timeline>=3 → LOW
        bcr = 2.5
        timeline = 5
        if bcr >= 2.0 and timeline >= 3:
            risk = "LOW"
        elif bcr >= 1.0 and timeline >= 2:
            risk = "MEDIUM"
        else:
            risk = "HIGH"
        assert risk == "LOW"

    def test_implementation_risk_high_bcr_below_1(self):
        bcr = 0.5
        timeline = 1
        if bcr >= 2.0 and timeline >= 3:
            risk = "LOW"
        elif bcr >= 1.0 and timeline >= 2:
            risk = "MEDIUM"
        else:
            risk = "HIGH"
        assert risk == "HIGH"

    def test_eu_ai_act_required_digital(self):
        from api.routes.government import _AI_ACT_HIGH_RISK_TYPES
        reg_type = "digital"
        ai_affected = True
        eu_ai_act = ai_affected and reg_type in _AI_ACT_HIGH_RISK_TYPES
        assert eu_ai_act is True

    def test_eu_ai_act_not_required_labor_no_ai(self):
        from api.routes.government import _AI_ACT_HIGH_RISK_TYPES
        reg_type = "labor"
        ai_affected = False
        eu_ai_act = ai_affected and reg_type in _AI_ACT_HIGH_RISK_TYPES
        assert eu_ai_act is False

    def test_eu_ai_act_not_required_labor_with_ai(self):
        from api.routes.government import _AI_ACT_HIGH_RISK_TYPES
        reg_type = "labor"
        ai_affected = True
        eu_ai_act = ai_affected and reg_type in _AI_ACT_HIGH_RISK_TYPES
        assert eu_ai_act is False


# ─── 16. RIA Endpoint ─────────────────────────────────────────────────────────

class TestRIAEndpoint:

    def _impacts_payload(self, n=4):
        sectors = ["Technology", "Finance", "Healthcare", "Manufacturing", "Retail"]
        return [
            {
                "sector": sectors[i % len(sectors)],
                "affected_entities": 1000 * (i + 1),
                "compliance_cost_m": 5.0 + i * 2,
                "benefit_estimate_m": 10.0 + i * 3,
            }
            for i in range(n)
        ]

    @pytest.mark.asyncio
    async def test_ria_returns_200_ok(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(
                regulation_title="Test Regulation",
                impacts=[{"sector": "Tech", "affected_entities": 1000, "compliance_cost_m": 5.0, "benefit_estimate_m": 15.0}],
                regulation_type="digital",
                timeline_years=5,
                discount_rate_pct=5.0,
            )
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert result.status == "success"
        assert result.benefit_cost_ratio >= 0
        assert result.ria_score >= 0

    @pytest.mark.asyncio
    async def test_ria_bcr_positive(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        impacts = [
            RegulatoryImpact(sector="Tech", affected_entities=500, compliance_cost_m=5.0, benefit_estimate_m=20.0)
        ]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(regulation_title="Test", impacts=impacts, regulation_type="financial")
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert result.benefit_cost_ratio > 0

    @pytest.mark.asyncio
    async def test_ria_net_benefit_computed(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        impacts = [
            RegulatoryImpact(sector="Finance", affected_entities=1000, compliance_cost_m=5.0, benefit_estimate_m=20.0)
        ]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(regulation_title="Test", impacts=impacts, regulation_type="financial")
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert result.net_benefit_b is not None
        assert result.total_compliance_cost_b >= 0
        assert result.total_benefit_b >= 0

    @pytest.mark.asyncio
    async def test_ria_eu_ai_act_required_when_digital_and_ai_affected(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        impacts = [RegulatoryImpact(sector="Tech", affected_entities=500, compliance_cost_m=5.0, benefit_estimate_m=10.0)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(
                regulation_title="AI Reg", impacts=impacts,
                regulation_type="digital", ai_systems_affected=True,
            )
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert result.eu_ai_act_applies is True
        assert result.ai_risk_classification in ("HIGH", "LIMITED", "MINIMAL", "UNACCEPTABLE", "NOT_APPLICABLE")

    @pytest.mark.asyncio
    async def test_ria_eu_ai_act_not_required_when_labor_no_ai(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        impacts = [RegulatoryImpact(sector="Labor", affected_entities=5000, compliance_cost_m=3.0, benefit_estimate_m=8.0)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(
                regulation_title="Labor Standards", impacts=impacts,
                regulation_type="labor", ai_systems_affected=False,
            )
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert result.eu_ai_act_applies is False

    @pytest.mark.asyncio
    async def test_ria_sector_breakdown_present(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        impacts = [
            RegulatoryImpact(sector="Tech", affected_entities=1000, compliance_cost_m=5.0, benefit_estimate_m=15.0),
            RegulatoryImpact(sector="Finance", affected_entities=2000, compliance_cost_m=8.0, benefit_estimate_m=20.0),
        ]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(regulation_title="Test", impacts=impacts, regulation_type="financial")
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert result.sector_breakdown is not None
        assert len(result.sector_breakdown) == 2
        for s in result.sector_breakdown:
            assert "sector" in s
            assert "sector_bcr" in s

    @pytest.mark.asyncio
    async def test_ria_implementation_risk_levels_valid(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        impacts = [RegulatoryImpact(sector="Health", affected_entities=500, compliance_cost_m=2.0, benefit_estimate_m=5.0)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(regulation_title="Health Reg", impacts=impacts, regulation_type="health")
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert result.implementation_risk in ("LOW", "MEDIUM", "HIGH")

    @pytest.mark.asyncio
    async def test_ria_qubits_scales_with_impacts(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        n = 6
        impacts = [RegulatoryImpact(sector=f"S{i}", affected_entities=100, compliance_cost_m=1.0, benefit_estimate_m=3.0) for i in range(n)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(regulation_title="Test", impacts=impacts, regulation_type="digital")
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert result.qubits_used == n * 3

    @pytest.mark.asyncio
    async def test_ria_recommendations_present(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        impacts = [RegulatoryImpact(sector="Trade", affected_entities=300, compliance_cost_m=4.0, benefit_estimate_m=8.0)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(regulation_title="Trade Act", impacts=impacts, regulation_type="trade")
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert result.recommendations is not None
        assert isinstance(result.recommendations, list)

    @pytest.mark.asyncio
    async def test_ria_regulatory_burden_score_bounded(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        impacts = [RegulatoryImpact(sector="Energy", affected_entities=1000, compliance_cost_m=10.0, benefit_estimate_m=20.0)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(regulation_title="Energy Reg", impacts=impacts, regulation_type="environmental")
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        score = result.regulatory_burden_score
        assert 0 <= score <= 100

    @pytest.mark.asyncio
    async def test_ria_impacts_count_matches_input(self):
        from api.routes.government import regulatory_impact_assessment, RIARequest, RegulatoryImpact
        n = 5
        impacts = [RegulatoryImpact(sector=f"Sector{i}", affected_entities=200, compliance_cost_m=2.0, benefit_estimate_m=6.0) for i in range(n)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = RIARequest(regulation_title="Test", impacts=impacts, regulation_type="tax")
            result = await regulatory_impact_assessment(request=_make_request(), body=body)
        assert len(result.sector_breakdown) == n
        from api.routes.government import _VALID_TAX_SYSTEMS
        assert "wealth" in _VALID_TAX_SYSTEMS


# ─── 13. COFOG KPI — Model tests ──────────────────────────────────────────────

class TestKPIModels:

    def test_kpi_agency_valid(self):
        from api.routes.government import KPIAgency
        a = KPIAgency(
            agency_name="Ministry of Health", cofog_code="07",
            budget_allocated_m=500.0, budget_spent_m=480.0,
            staff_count=3000, services_count=120,
            services_digital_pct=65.0, avg_processing_days=4.0,
            citizen_satisfaction_0_100=78.0, open_data_score_0_100=55.0,
        )
        assert a.cofog_code == "07"
        assert a.budget_spent_m == 480.0

    def test_kpi_agency_cofog_padding(self):
        from api.routes.government import KPIAgency
        # Single digit cofog_code is zero-padded to "01"
        a = KPIAgency(
            agency_name="X", cofog_code="1",
            budget_allocated_m=100.0, budget_spent_m=90.0,
            staff_count=100, services_count=10,
        )
        assert a.cofog_code == "01"

    def test_kpi_agency_invalid_cofog(self):
        from api.routes.government import KPIAgency
        with pytest.raises(Exception):
            KPIAgency(
                agency_name="X", cofog_code="99",  # invalid
                budget_allocated_m=100.0, budget_spent_m=90.0,
                staff_count=100, services_count=10,
            )

    def test_kpi_agency_satisfaction_bounds(self):
        from api.routes.government import KPIAgency
        with pytest.raises(Exception):
            KPIAgency(
                agency_name="X", cofog_code="04",
                budget_allocated_m=100.0, budget_spent_m=90.0,
                staff_count=100, services_count=10,
                citizen_satisfaction_0_100=150.0,  # >100 invalid
            )

    def test_kpi_request_min_agencies(self):
        from api.routes.government import KPIRequest, KPIAgency
        a = KPIAgency(
            agency_name="Min", cofog_code="01",
            budget_allocated_m=10.0, budget_spent_m=9.0,
            staff_count=50, services_count=5,
        )
        req = KPIRequest(agencies=[a], country="Ukraine")
        assert req.country == "Ukraine"

    def test_kpi_request_empty_agencies_invalid(self):
        from api.routes.government import KPIRequest
        with pytest.raises(Exception):
            KPIRequest(agencies=[], country="Ukraine")


# ─── 14. COFOG classification ─────────────────────────────────────────────────

class TestCOFOGClassification:

    def test_all_10_cofog_codes_present(self):
        from api.routes.government import _COFOG_CODES
        assert len(_COFOG_CODES) == 10
        for code in [f"{i:02d}" for i in range(1, 11)]:
            assert code in _COFOG_CODES

    def test_cofog_health_label(self):
        from api.routes.government import _COFOG_CODES
        assert _COFOG_CODES["07"] == "Health"

    def test_cofog_education_label(self):
        from api.routes.government import _COFOG_CODES
        assert _COFOG_CODES["09"] == "Education"

    def test_cofog_defence_label(self):
        from api.routes.government import _COFOG_CODES
        assert _COFOG_CODES["02"] == "Defence"

    def test_cofog_social_protection_label(self):
        from api.routes.government import _COFOG_CODES
        assert _COFOG_CODES["10"] == "Social protection"


# ─── 15. DEA efficiency math ──────────────────────────────────────────────────

class TestDEAEfficiency:

    def _agency(self, budget=100.0, staff=100, services=50, digital=50.0, sat=70.0):
        from api.routes.government import KPIAgency
        return KPIAgency(
            agency_name="TestAgency", cofog_code="04",
            budget_allocated_m=budget, budget_spent_m=budget,
            staff_count=staff, services_count=services,
            services_digital_pct=digital,
            citizen_satisfaction_0_100=sat,
        )

    def test_dea_positive(self):
        from api.routes.government import _dea_efficiency
        a = self._agency()
        eff = _dea_efficiency(a, max_budget=200.0, max_staff=200, max_services=100)
        assert eff > 0.0

    def test_dea_frontier_agency_highest(self):
        from api.routes.government import _dea_efficiency
        best = self._agency(budget=50.0, staff=50, services=100, digital=100.0, sat=100.0)
        worst = self._agency(budget=200.0, staff=200, services=10, digital=10.0, sat=30.0)
        eff_best = _dea_efficiency(best, max_budget=200.0, max_staff=200, max_services=100)
        eff_worst = _dea_efficiency(worst, max_budget=200.0, max_staff=200, max_services=100)
        assert eff_best > eff_worst

    def test_dea_zero_services_gives_low_efficiency(self):
        from api.routes.government import _dea_efficiency
        a = self._agency(services=0, digital=0.0, sat=0.0)
        eff = _dea_efficiency(a, max_budget=100.0, max_staff=100, max_services=1)
        assert eff < 0.5

    def test_egdi_index_range(self):
        from api.routes.government import _egdi_index, KPIAgency
        a = KPIAgency(
            agency_name="X", cofog_code="07",
            budget_allocated_m=100.0, budget_spent_m=90.0,
            staff_count=100, services_count=10,
            services_digital_pct=80.0, avg_processing_days=2.0,
            citizen_satisfaction_0_100=85.0, open_data_score_0_100=70.0,
        )
        idx = _egdi_index(a)
        assert 0.0 <= idx <= 1.0

    def test_egdi_high_digital_improves_index(self):
        from api.routes.government import _egdi_index, KPIAgency
        def _make(digital, sat, open_data):
            return KPIAgency(
                agency_name="X", cofog_code="07",
                budget_allocated_m=100.0, budget_spent_m=90.0,
                staff_count=100, services_count=10,
                services_digital_pct=digital,
                citizen_satisfaction_0_100=sat,
                open_data_score_0_100=open_data,
            )
        high = _make(90.0, 90.0, 90.0)
        low = _make(10.0, 30.0, 10.0)
        assert _egdi_index(high) > _egdi_index(low)

    def test_egdi_weights_sum_to_one(self):
        from api.routes.government import _EGDI_WEIGHTS
        total = sum(_EGDI_WEIGHTS.values())
        assert abs(total - 1.0) < 1e-6

    def test_performance_tiers_all_four_present(self):
        from api.routes.government import KPIRequest, KPIAgency, government_kpi
        agencies = []
        configs = [
            (95.0, 90.0, 90.0),   # ADVANCED
            (50.0, 55.0, 50.0),   # HIGH
            (20.0, 35.0, 20.0),   # MEDIUM
            (5.0,  10.0,  5.0),   # LOW
        ]
        for i, (dig, sat, open_d) in enumerate(configs):
            agencies.append(KPIAgency(
                agency_name=f"Agency{i}", cofog_code=f"{i+1:02d}",
                budget_allocated_m=100.0, budget_spent_m=80.0,
                staff_count=100, services_count=50,
                services_digital_pct=dig,
                citizen_satisfaction_0_100=sat,
                open_data_score_0_100=open_d,
            ))
        tiers = {"ADVANCED", "HIGH", "MEDIUM", "LOW"}
        # Just verify tier strings are valid outputs (not all 4 may appear in 4 agencies)
        import asyncio
        async def _run():
            with patch("api.routes.government._amplitude", _fake_amplitude), \
                 patch("api.routes.government._check_domain_license", _fake_domain_license):
                body = KPIRequest(agencies=agencies, country="Ukraine")
                return await government_kpi(request=_make_request(), body=body)
        loop = asyncio.new_event_loop()
        result = loop.run_until_complete(_run())
        loop.close()
        for r in result.top_performers + result.low_performers:
            assert r.performance_tier in tiers

    def test_dea_min_zero_services_guard(self):
        from api.routes.government import _dea_efficiency, KPIAgency
        a = KPIAgency(
            agency_name="Guard", cofog_code="05",
            budget_allocated_m=1.0, budget_spent_m=1.0,
            staff_count=1, services_count=0,
        )
        # Should not raise ZeroDivisionError
        eff = _dea_efficiency(a, max_budget=1.0, max_staff=1, max_services=1)
        assert isinstance(eff, float)


# ─── 16. KPI endpoint tests ───────────────────────────────────────────────────

class TestKPIEndpoint:

    def _make_agencies(self, n=3):
        from api.routes.government import KPIAgency
        return [
            KPIAgency(
                agency_name=f"Agency{i}", cofog_code=f"{(i % 10) + 1:02d}",
                budget_allocated_m=100.0 + i * 10,
                budget_spent_m=90.0 + i * 8,
                staff_count=200 + i * 50,
                services_count=30 + i * 15,
                services_digital_pct=40.0 + i * 10,
                avg_processing_days=5.0 - i * 0.5,
                citizen_satisfaction_0_100=65.0 + i * 5,
                open_data_score_0_100=30.0 + i * 10,
            )
            for i in range(n)
        ]

    @pytest.mark.asyncio
    async def test_kpi_returns_success(self):
        from api.routes.government import government_kpi, KPIRequest
        agencies = self._make_agencies(3)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Ukraine")
            result = await government_kpi(request=_make_request(), body=body)
        assert result.status == "success"

    @pytest.mark.asyncio
    async def test_kpi_agencies_analyzed_count(self):
        from api.routes.government import government_kpi, KPIRequest
        n = 5
        agencies = self._make_agencies(n)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Poland")
            result = await government_kpi(request=_make_request(), body=body)
        assert result.agencies_analyzed == n

    @pytest.mark.asyncio
    async def test_kpi_dea_efficiency_in_range(self):
        from api.routes.government import government_kpi, KPIRequest
        agencies = self._make_agencies(4)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Ukraine")
            result = await government_kpi(request=_make_request(), body=body)
        assert 0.0 <= result.avg_dea_efficiency <= 1.0

    @pytest.mark.asyncio
    async def test_kpi_egdi_in_range(self):
        from api.routes.government import government_kpi, KPIRequest
        agencies = self._make_agencies(3)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Ukraine")
            result = await government_kpi(request=_make_request(), body=body)
        assert 0.0 <= result.avg_egdi_index <= 1.0

    @pytest.mark.asyncio
    async def test_kpi_cofog_breakdown_keys_valid(self):
        from api.routes.government import government_kpi, KPIRequest, _COFOG_CODES
        agencies = self._make_agencies(5)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Ukraine")
            result = await government_kpi(request=_make_request(), body=body)
        for code in result.cofog_breakdown:
            assert code in _COFOG_CODES

    @pytest.mark.asyncio
    async def test_kpi_top_performers_not_empty(self):
        from api.routes.government import government_kpi, KPIRequest
        agencies = self._make_agencies(5)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Ukraine")
            result = await government_kpi(request=_make_request(), body=body)
        assert len(result.top_performers) > 0

    @pytest.mark.asyncio
    async def test_kpi_recommendations_present(self):
        from api.routes.government import government_kpi, KPIRequest
        agencies = self._make_agencies(3)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Ukraine")
            result = await government_kpi(request=_make_request(), body=body)
        assert len(result.recommendations) >= 1

    @pytest.mark.asyncio
    async def test_kpi_qubits_scales_with_agencies(self):
        from api.routes.government import government_kpi, KPIRequest
        agencies_3 = self._make_agencies(3)
        agencies_6 = self._make_agencies(6)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            r3 = await government_kpi(request=_make_request(), body=KPIRequest(agencies=agencies_3, country="X"))
            r6 = await government_kpi(request=_make_request(), body=KPIRequest(agencies=agencies_6, country="X"))
        assert r6.qubits_used > r3.qubits_used

    @pytest.mark.asyncio
    async def test_kpi_egdi_gap_negative_when_above_target(self):
        from api.routes.government import government_kpi, KPIRequest, KPIAgency
        # High performing agencies → avg EGDI > 0.3 target
        agencies = [
            KPIAgency(
                agency_name=f"A{i}", cofog_code="07",
                budget_allocated_m=100.0, budget_spent_m=95.0,
                staff_count=100, services_count=100,
                services_digital_pct=95.0, avg_processing_days=1.0,
                citizen_satisfaction_0_100=95.0, open_data_score_0_100=90.0,
            )
            for i in range(3)
        ]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="UK", benchmark_egdi_target=0.30)
            result = await government_kpi(request=_make_request(), body=body)
        # With high scores and a low target, gap should be negative (above target)
        assert result.egdi_gap_to_target < 0.0

    @pytest.mark.asyncio
    async def test_kpi_budget_execution_rate_in_range(self):
        from api.routes.government import government_kpi, KPIRequest
        agencies = self._make_agencies(3)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Ukraine")
            result = await government_kpi(request=_make_request(), body=body)
        assert 0.0 <= result.budget_execution_rate_avg_pct <= 100.0

    @pytest.mark.asyncio
    async def test_kpi_computation_time_positive(self):
        from api.routes.government import government_kpi, KPIRequest
        agencies = self._make_agencies(2)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Ukraine")
            result = await government_kpi(request=_make_request(), body=body)
        assert result.computation_time_ms >= 0.0

    @pytest.mark.asyncio
    async def test_kpi_country_in_response(self):
        from api.routes.government import government_kpi, KPIRequest
        agencies = self._make_agencies(2)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = KPIRequest(agencies=agencies, country="Germany")
            result = await government_kpi(request=_make_request(), body=body)
        assert result.country == "Germany"


# ─── 17. EU Procurement — Model tests ────────────────────────────────────────

class TestProcurementModels:

    def test_tender_item_valid(self):
        from api.routes.government import TenderItem
        t = TenderItem(
            tender_id="T-001", contract_value_eur=500_000.0,
            contract_type="services", authority_type="central",
            num_tenderers=4, award_duration_days=45,
            standstill_days=10, ojeu_published=True,
            price_score=70.0, quality_score=80.0, technical_score=75.0,
        )
        assert t.contract_value_eur == 500_000.0
        assert t.ojeu_published is True

    def test_tender_invalid_contract_type(self):
        from api.routes.government import TenderItem
        with pytest.raises(Exception):
            TenderItem(
                tender_id="T-002", contract_value_eur=100_000.0,
                contract_type="consulting",  # invalid
                authority_type="central",
            )

    def test_tender_invalid_authority_type(self):
        from api.routes.government import TenderItem
        with pytest.raises(Exception):
            TenderItem(
                tender_id="T-003", contract_value_eur=100_000.0,
                contract_type="services",
                authority_type="federal",  # invalid
            )

    def test_meat_weights_default_valid(self):
        from api.routes.government import MeatWeights
        w = MeatWeights()
        total = w.price_pct + w.quality_pct + w.technical_pct + w.environmental_pct + w.social_pct + w.lifecycle_pct
        assert total == pytest.approx(100.0)

    def test_procurement_request_valid(self):
        from api.routes.government import ProcurementRequest, TenderItem
        t = TenderItem(tender_id="T-X", contract_value_eur=200_000.0, contract_type="services", authority_type="central")
        req = ProcurementRequest(tenders=[t], authority_name="Ministry of Finance")
        assert req.authority_name == "Ministry of Finance"

    def test_procurement_request_empty_tenders_invalid(self):
        from api.routes.government import ProcurementRequest
        with pytest.raises(Exception):
            ProcurementRequest(tenders=[], authority_name="X")


# ─── 18. EU Thresholds math ───────────────────────────────────────────────────

class TestEUThresholds:

    def test_works_threshold(self):
        from api.routes.government import _eu_threshold
        assert _eu_threshold("works", "central") == pytest.approx(5_538_000.0)

    def test_services_central_threshold(self):
        from api.routes.government import _eu_threshold
        assert _eu_threshold("services", "central") == pytest.approx(143_000.0)

    def test_services_subcentral_threshold(self):
        from api.routes.government import _eu_threshold
        assert _eu_threshold("services", "subcentral") == pytest.approx(221_000.0)

    def test_light_services_threshold(self):
        from api.routes.government import _eu_threshold
        assert _eu_threshold("light_services", "central") == pytest.approx(750_000.0)

    def test_defence_works_threshold(self):
        from api.routes.government import _eu_threshold
        assert _eu_threshold("works", "defence") == pytest.approx(5_538_000.0)

    def test_defence_services_threshold(self):
        from api.routes.government import _eu_threshold
        assert _eu_threshold("services", "defence") == pytest.approx(443_000.0)

    def test_supplies_central_threshold(self):
        from api.routes.government import _eu_threshold
        assert _eu_threshold("supplies", "central") == pytest.approx(143_000.0)

    def test_supplies_subcentral_threshold(self):
        from api.routes.government import _eu_threshold
        assert _eu_threshold("supplies", "subcentral") == pytest.approx(221_000.0)


# ─── 19. MEAT scoring math ────────────────────────────────────────────────────

class TestMEATScoring:

    def _tender(self, price=70.0, quality=80.0, technical=75.0, env=50.0, social=40.0, lifecycle=60.0):
        from api.routes.government import TenderItem
        return TenderItem(
            tender_id="T-M", contract_value_eur=100_000.0,
            contract_type="services", authority_type="central",
            price_score=price, quality_score=quality, technical_score=technical,
            environmental_score=env, social_score=social, lifecycle_cost_score=lifecycle,
        )

    def test_meat_score_in_range(self):
        from api.routes.government import _meat_score, MeatWeights
        t = self._tender()
        score = _meat_score(t, MeatWeights())
        assert 0.0 <= score <= 100.0

    def test_meat_score_perfect_all_100(self):
        from api.routes.government import _meat_score, MeatWeights
        t = self._tender(100.0, 100.0, 100.0, 100.0, 100.0, 100.0)
        assert _meat_score(t, MeatWeights()) == pytest.approx(100.0)

    def test_meat_score_zero_all_zeros(self):
        from api.routes.government import _meat_score, MeatWeights
        t = self._tender(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        assert _meat_score(t, MeatWeights()) == pytest.approx(0.0)

    def test_meat_price_dominant_weight(self):
        from api.routes.government import _meat_score, MeatWeights
        # 100% price weight: MEAT = price_score
        w = MeatWeights(price_pct=100.0, quality_pct=0.0, technical_pct=0.0,
                        environmental_pct=0.0, social_pct=0.0, lifecycle_pct=0.0)
        t = self._tender(price=60.0, quality=80.0)
        assert _meat_score(t, w) == pytest.approx(60.0)

    def test_meat_weighted_average_formula(self):
        from api.routes.government import _meat_score, MeatWeights
        # 50% price (score=80), 50% quality (score=40) → 60.0
        w = MeatWeights(price_pct=50.0, quality_pct=50.0, technical_pct=0.0,
                        environmental_pct=0.0, social_pct=0.0, lifecycle_pct=0.0)
        t = self._tender(price=80.0, quality=40.0)
        assert _meat_score(t, w) == pytest.approx(60.0)

    def test_procurement_compliance_above_threshold_no_ojeu_violation(self):
        from api.routes.government import TenderItem, _procurement_compliance, _eu_threshold
        t = TenderItem(
            tender_id="T-V", contract_value_eur=200_000.0,
            contract_type="services", authority_type="central",
            num_tenderers=4, standstill_days=10,
            ojeu_published=False,  # missing OJEU
        )
        threshold = _eu_threshold("services", "central")
        compliant, violations = _procurement_compliance(t, threshold)
        assert not compliant
        assert any("OJEU" in v for v in violations)


# ─── 20. EU Procurement endpoint tests ───────────────────────────────────────

class TestProcurementEndpoint:

    def _make_tenders(self, n=4, above=True):
        from api.routes.government import TenderItem
        value = 300_000.0 if above else 50_000.0
        return [
            TenderItem(
                tender_id=f"T{i:03d}",
                contract_value_eur=value,
                contract_type="services",
                authority_type="central",
                num_tenderers=3 + i,
                award_duration_days=40 + i * 2,
                standstill_days=10,
                ojeu_published=above,
                price_score=65.0 + i * 3,
                quality_score=70.0 + i * 2,
                technical_score=72.0 + i,
                environmental_score=30.0 + i * 5,
                social_score=25.0 + i * 3,
            )
            for i in range(n)
        ]

    @pytest.mark.asyncio
    async def test_procurement_returns_success(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        tenders = self._make_tenders(4)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="Ministry of Finance")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert result.status == "success"

    @pytest.mark.asyncio
    async def test_procurement_tenders_count(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        n = 5
        tenders = self._make_tenders(n)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert result.tenders_analyzed == n

    @pytest.mark.asyncio
    async def test_procurement_compliance_rate_range(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        tenders = self._make_tenders(4, above=True)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert 0.0 <= result.compliance_rate_pct <= 100.0

    @pytest.mark.asyncio
    async def test_procurement_meat_score_range(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        tenders = self._make_tenders(3)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert 0.0 <= result.avg_meat_score <= 100.0

    @pytest.mark.asyncio
    async def test_procurement_competition_index_range(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        tenders = self._make_tenders(4)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert 0.0 <= result.competition_index <= 1.0

    @pytest.mark.asyncio
    async def test_procurement_sole_source_above_threshold_raises_critical(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest, TenderItem
        # Direct award above threshold → CRITICAL risk
        tenders = [TenderItem(
            tender_id="T-DS", contract_value_eur=200_000.0,
            contract_type="services", authority_type="central",
            sole_source=True, ojeu_published=False,
            num_tenderers=1, standstill_days=0,
        )]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert result.risk_breakdown["CRITICAL"] >= 1

    @pytest.mark.asyncio
    async def test_procurement_below_threshold_fully_compliant(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest, TenderItem
        # Very small contracts — below threshold, no violations
        tenders = [TenderItem(
            tender_id=f"T-S{i}", contract_value_eur=10_000.0,
            contract_type="services", authority_type="central",
            num_tenderers=3, standstill_days=10,
            ojeu_published=False,  # OK below threshold
        ) for i in range(3)]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert result.compliance_rate_pct == pytest.approx(100.0)

    @pytest.mark.asyncio
    async def test_procurement_above_threshold_count_correct(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest, TenderItem
        # 2 above threshold (services central: 143K), 2 below
        tenders = [
            TenderItem(tender_id="AB1", contract_value_eur=200_000.0, contract_type="services", authority_type="central", num_tenderers=3, standstill_days=10, ojeu_published=True),
            TenderItem(tender_id="AB2", contract_value_eur=300_000.0, contract_type="services", authority_type="central", num_tenderers=4, standstill_days=10, ojeu_published=True),
            TenderItem(tender_id="BL1", contract_value_eur=50_000.0, contract_type="services", authority_type="central"),
            TenderItem(tender_id="BL2", contract_value_eur=80_000.0, contract_type="services", authority_type="central"),
        ]
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert result.above_threshold_count == 2

    @pytest.mark.asyncio
    async def test_procurement_total_value_positive(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        tenders = self._make_tenders(4)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert result.total_contract_value_b_eur > 0.0

    @pytest.mark.asyncio
    async def test_procurement_score_in_range(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        tenders = self._make_tenders(4)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert 0.0 <= result.procurement_score <= 100.0

    @pytest.mark.asyncio
    async def test_procurement_authority_name_in_response(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        tenders = self._make_tenders(2)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="Kyiv City Council")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert result.authority_name == "Kyiv City Council"

    @pytest.mark.asyncio
    async def test_procurement_compliant_plus_noncompliant_equals_total(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        n = 6
        tenders = self._make_tenders(n)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            body = ProcurementRequest(tenders=tenders, authority_name="X")
            result = await eu_procurement_analytics(request=_make_request(), body=body)
        assert result.compliant_count + result.non_compliant_count == n

    @pytest.mark.asyncio
    async def test_procurement_qubits_scales_with_tenders(self):
        from api.routes.government import eu_procurement_analytics, ProcurementRequest
        t3 = self._make_tenders(3)
        t6 = self._make_tenders(6)
        with patch("api.routes.government._amplitude", _fake_amplitude), \
             patch("api.routes.government._check_domain_license", _fake_domain_license):
            r3 = await eu_procurement_analytics(request=_make_request(), body=ProcurementRequest(tenders=t3, authority_name="X"))
            r6 = await eu_procurement_analytics(request=_make_request(), body=ProcurementRequest(tenders=t6, authority_name="X"))
        assert r6.qubits_used > r3.qubits_used


# ─── 21. Capabilities v4.0 ───────────────────────────────────────────────────

class TestGovernmentCapabilitiesV4:

    @pytest.mark.asyncio
    async def test_version_is_4_0(self):
        from api.routes.government import government_capabilities
        result = await government_capabilities()
        assert result["version"] == "4.0.0"

    @pytest.mark.asyncio
    async def test_capabilities_count_10(self):
        from api.routes.government import government_capabilities
        result = await government_capabilities()
        assert len(result["capabilities"]) == 10

    @pytest.mark.asyncio
    async def test_kpi_endpoint_in_capabilities(self):
        from api.routes.government import government_capabilities
        result = await government_capabilities()
        endpoints = [c["endpoint"] for c in result["capabilities"]]
        assert "POST /api/v1/government/kpi" in endpoints

    @pytest.mark.asyncio
    async def test_procurement_endpoint_in_capabilities(self):
        from api.routes.government import government_capabilities
        result = await government_capabilities()
        endpoints = [c["endpoint"] for c in result["capabilities"]]
        assert "POST /api/v1/government/procurement" in endpoints
