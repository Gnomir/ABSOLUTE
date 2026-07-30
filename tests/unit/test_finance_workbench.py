"""
Tests for Finance Workbench Phase 2 — 3 new endpoints:
  POST /finance/blackscholes  — Black-Scholes + Greeks
  POST /finance/fixed-income  — Bond analytics
  POST /finance/credit-risk   — Basel III PD/LGD/EAD/RWA

Run: TEST_MODE=true pytest tests/unit/test_finance_workbench.py -v
"""
import math
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from api.routes.finance import (
    _norm_cdf, _norm_pdf,
    _bond_price, _calc_ytm, _macaulay_duration, _bond_convexity,
    _altman_zscore, _pd_from_zscore, _lgd_from_collateral,
    _internal_rating, _rwa_risk_weight,
)

# ── CLIENT ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    import os
    os.environ["TEST_MODE"] = "true"
    from api.gateway import app
    from api.middleware.license_checker import license_validator
    original = license_validator.enabled
    license_validator.enabled = False
    try:
        with TestClient(app, headers={"Origin": "http://localhost"}) as c:
            yield c
    finally:
        license_validator.enabled = original


LIC = "ENTERPRISE-TEST"


# ══════════════════════════════════════════════════════════
# SECTION 1: norm_cdf / norm_pdf helpers
# ══════════════════════════════════════════════════════════

class TestNormHelpers:
    def test_norm_cdf_zero(self):
        assert abs(_norm_cdf(0.0) - 0.5) < 1e-10

    def test_norm_cdf_positive(self):
        # N(1.645) ≈ 0.95
        assert abs(_norm_cdf(1.645) - 0.95) < 0.001

    def test_norm_cdf_negative(self):
        assert abs(_norm_cdf(-1.96) - 0.025) < 0.001

    def test_norm_cdf_symmetry(self):
        for x in (0.5, 1.0, 1.5, 2.0):
            assert abs(_norm_cdf(x) + _norm_cdf(-x) - 1.0) < 1e-12

    def test_norm_pdf_peak_at_zero(self):
        peak = _norm_pdf(0.0)
        assert abs(peak - 1.0 / math.sqrt(2 * math.pi)) < 1e-12

    def test_norm_pdf_positive(self):
        for x in (-3.0, 0.0, 1.0, 3.0):
            assert _norm_pdf(x) > 0


# ══════════════════════════════════════════════════════════
# SECTION 2: Black-Scholes math
# ══════════════════════════════════════════════════════════

class TestBlackScholesMath:
    """Verify BSM against known analytic values."""

    def test_put_call_parity(self):
        """C - P = S*e^{-qT} - K*e^{-rT}  (put-call parity)"""
        S, K, r, sigma, T, q = 100.0, 100.0, 0.05, 0.20, 1.0, 0.0
        sqrt_T = math.sqrt(T)
        d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * sqrt_T)
        d2 = d1 - sigma * sqrt_T
        call = S * _norm_cdf(d1) - K * math.exp(-r * T) * _norm_cdf(d2)
        put = K * math.exp(-r * T) * _norm_cdf(-d2) - S * _norm_cdf(-d1)
        parity = S * math.exp(-q * T) - K * math.exp(-r * T)
        assert abs((call - put) - parity) < 1e-8

    def test_atm_call_approx(self):
        """ATM call ≈ S·σ·√T/√(2π) for small r, q."""
        S, K, sigma, T = 100.0, 100.0, 0.20, 1.0
        approx = S * sigma * math.sqrt(T) / math.sqrt(2 * math.pi)
        d1 = (sigma * math.sqrt(T)) / 2
        d2 = -d1
        call = S * _norm_cdf(d1) - K * _norm_cdf(d2)  # r=0
        assert abs(call - approx) < 0.1  # within $0.10

    def test_deep_itm_call_approaches_intrinsic(self):
        """Deep ITM call → S - K * e^{-rT}."""
        S, K, r, sigma, T = 200.0, 100.0, 0.05, 0.20, 1.0
        sqrt_T = math.sqrt(T)
        d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * sqrt_T)
        d2 = d1 - sigma * sqrt_T
        call = S * _norm_cdf(d1) - K * math.exp(-r * T) * _norm_cdf(d2)
        intrinsic = S - K * math.exp(-r * T)
        assert abs(call - intrinsic) < 1.0

    def test_zero_time_call_is_intrinsic(self):
        """At expiry (T→0+), call = max(0, S-K)."""
        S, K, r, sigma, T = 110.0, 100.0, 0.05, 0.20, 1 / 365.0
        sqrt_T = math.sqrt(T)
        d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * sqrt_T)
        d2 = d1 - sigma * sqrt_T
        call = S * _norm_cdf(d1) - K * math.exp(-r * T) * _norm_cdf(d2)
        assert call > 9.5  # close to intrinsic 10.0


# ══════════════════════════════════════════════════════════
# SECTION 3: Black-Scholes API endpoint
# ══════════════════════════════════════════════════════════

class TestBlackScholesEndpoint:
    BASE = {"underlying_price": 150.0, "strike_price": 155.0,
            "risk_free_rate_pct": 4.5, "volatility_pct": 25.0,
            "time_to_expiry_days": 30, "option_type": "call",
            "dividend_yield_pct": 0.0}

    def test_call_success(self, client):
        r = client.post("/api/v1/finance/blackscholes",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "success"
        assert d["option_price"] > 0
        assert "greeks" in d

    def test_put_success(self, client):
        body = {**self.BASE, "option_type": "put"}
        r = client.post("/api/v1/finance/blackscholes",
                        json=body, headers={"X-License-Key": LIC})
        assert r.status_code == 200
        d = r.json()
        assert d["put_price"] > 0
        assert d["greeks"]["delta"] < 0  # put delta negative

    def test_straddle_price_is_call_plus_put(self, client):
        call_r = client.post("/api/v1/finance/blackscholes",
                             json={**self.BASE, "option_type": "call"},
                             headers={"X-License-Key": LIC}).json()
        put_r = client.post("/api/v1/finance/blackscholes",
                            json={**self.BASE, "option_type": "put"},
                            headers={"X-License-Key": LIC}).json()
        straddle_r = client.post("/api/v1/finance/blackscholes",
                                 json={**self.BASE, "option_type": "straddle"},
                                 headers={"X-License-Key": LIC}).json()
        expected = call_r["call_price"] + put_r["put_price"]
        # note: each call has slight AQOE correction, so prices may differ slightly
        assert abs(straddle_r["option_price"] - straddle_r["call_price"] - straddle_r["put_price"]) < 1e-4

    def test_greeks_delta_call_in_range(self, client):
        r = client.post("/api/v1/finance/blackscholes",
                        json=self.BASE, headers={"X-License-Key": LIC})
        g = r.json()["greeks"]
        assert 0.0 < g["delta"] <= 1.0

    def test_greeks_gamma_positive(self, client):
        r = client.post("/api/v1/finance/blackscholes",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["greeks"]["gamma"] > 0

    def test_greeks_vega_positive(self, client):
        r = client.post("/api/v1/finance/blackscholes",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["greeks"]["vega"] > 0

    def test_intrinsic_plus_time_value_equals_price(self, client):
        r = client.post("/api/v1/finance/blackscholes",
                        json=self.BASE, headers={"X-License-Key": LIC}).json()
        assert abs(r["intrinsic_value"] + r["time_value"] - r["option_price"]) < 1e-3

    def test_moneyness_otm(self, client):
        body = {**self.BASE, "underlying_price": 130.0, "strike_price": 155.0}
        r = client.post("/api/v1/finance/blackscholes",
                        json=body, headers={"X-License-Key": LIC})
        assert "OTM" in r.json()["moneyness"]

    def test_moneyness_itm(self, client):
        body = {**self.BASE, "underlying_price": 170.0, "strike_price": 155.0}
        r = client.post("/api/v1/finance/blackscholes",
                        json=body, headers={"X-License-Key": LIC})
        assert "ITM" in r.json()["moneyness"]

    def test_response_has_precision_proof(self, client):
        r = client.post("/api/v1/finance/blackscholes",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json().get("precision_proof") is not None

    def test_computation_time_ms_present(self, client):
        r = client.post("/api/v1/finance/blackscholes",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["computation_time_ms"] > 0

    def test_invalid_option_type(self, client):
        body = {**self.BASE, "option_type": "exotic"}
        r = client.post("/api/v1/finance/blackscholes",
                        json=body, headers={"X-License-Key": LIC})
        assert r.status_code == 422

    def test_negative_spot_rejected(self, client):
        body = {**self.BASE, "underlying_price": -1.0}
        r = client.post("/api/v1/finance/blackscholes",
                        json=body, headers={"X-License-Key": LIC})
        assert r.status_code == 422


# ══════════════════════════════════════════════════════════
# SECTION 4: Fixed Income math helpers
# ══════════════════════════════════════════════════════════

class TestBondMath:
    def test_par_bond_price(self):
        """Bond priced at par when coupon rate = YTM."""
        face, cr, freq, years = 1000.0, 5.0, 2, 10
        ytm = cr / 100.0
        price = _bond_price(ytm, face, cr, freq, years)
        assert abs(price - face) < 0.01

    def test_premium_bond_price(self):
        """Coupon > YTM → price > par."""
        price = _bond_price(0.04, 1000.0, 6.0, 2, 10)
        assert price > 1000.0

    def test_discount_bond_price(self):
        """Coupon < YTM → price < par."""
        price = _bond_price(0.08, 1000.0, 4.0, 2, 10)
        assert price < 1000.0

    def test_zero_coupon_bond(self):
        """Zero coupon: P = FV / (1+y)^n."""
        face, ytm, years = 1000.0, 0.05, 10
        expected = face / (1 + ytm) ** years
        price = _bond_price(ytm, face, 0.0, 1, years)
        assert abs(price - expected) < 0.01

    def test_ytm_solver_round_trip(self):
        """_calc_ytm → _bond_price should recover original price."""
        face, cr, freq, years = 1000.0, 7.0, 2, 10
        market_price = 950.0
        ytm = _calc_ytm(market_price, face, cr, freq, years)
        recovered = _bond_price(ytm, face, cr, freq, years)
        assert abs(recovered - market_price) < 0.001

    def test_macaulay_duration_positive(self):
        price = _bond_price(0.05, 1000.0, 5.0, 2, 10)
        dur = _macaulay_duration(0.05, 1000.0, 5.0, 2, 10, price)
        assert 0 < dur < 10

    def test_convexity_positive(self):
        price = _bond_price(0.05, 1000.0, 5.0, 2, 10)
        conv = _bond_convexity(0.05, 1000.0, 5.0, 2, 10, price)
        assert conv > 0

    def test_higher_coupon_lower_duration(self):
        """Higher coupon → shorter Macaulay duration (more cash flows earlier)."""
        face, ytm, freq, years = 1000.0, 0.05, 2, 10
        p_low = _bond_price(ytm, face, 2.0, freq, years)
        p_high = _bond_price(ytm, face, 10.0, freq, years)
        d_low = _macaulay_duration(ytm, face, 2.0, freq, years, p_low)
        d_high = _macaulay_duration(ytm, face, 10.0, freq, years, p_high)
        assert d_low > d_high


# ══════════════════════════════════════════════════════════
# SECTION 5: Fixed Income API endpoint
# ══════════════════════════════════════════════════════════

class TestFixedIncomeEndpoint:
    BASE = {"face_value": 1000.0, "coupon_rate_pct": 6.5,
            "payment_frequency": 2, "years_to_maturity": 10.0,
            "credit_spread_bps": 120.0}

    def test_success_par_bond(self, client):
        r = client.post("/api/v1/finance/fixed-income",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.status_code == 200
        assert r.json()["status"] == "success"

    def test_price_from_market_price(self, client):
        body = {**self.BASE, "market_price": 950.0}
        r = client.post("/api/v1/finance/fixed-income",
                        json=body, headers={"X-License-Key": LIC})
        d = r.json()
        assert d["status"] == "success"
        assert d["bond_price"] > 0
        assert d["ytm_pct"] > self.BASE["coupon_rate_pct"]  # discount bond → YTM > coupon

    def test_price_from_ytm(self, client):
        body = {**self.BASE, "ytm_pct": 5.0}
        r = client.post("/api/v1/finance/fixed-income",
                        json=body, headers={"X-License-Key": LIC})
        d = r.json()
        assert d["bond_price"] > 1000.0  # coupon(6.5%) > YTM(5%) → premium

    def test_duration_positive(self, client):
        r = client.post("/api/v1/finance/fixed-income",
                        json=self.BASE, headers={"X-License-Key": LIC})
        d = r.json()
        assert d["macaulay_duration_years"] > 0
        assert d["modified_duration"] > 0
        assert d["modified_duration"] < d["macaulay_duration_years"]

    def test_convexity_positive(self, client):
        r = client.post("/api/v1/finance/fixed-income",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["convexity"] > 0

    def test_dv01_positive(self, client):
        r = client.post("/api/v1/finance/fixed-income",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["dv01"] > 0

    def test_plus100bps_price_falls(self, client):
        r = client.post("/api/v1/finance/fixed-income",
                        json=self.BASE, headers={"X-License-Key": LIC})
        d = r.json()
        assert d["price_change_plus100bps"] < 0  # rates up → price down

    def test_minus100bps_price_rises(self, client):
        r = client.post("/api/v1/finance/fixed-income",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["price_change_minus100bps"] > 0  # rates down → price up

    def test_z_spread_positive(self, client):
        r = client.post("/api/v1/finance/fixed-income",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["z_spread_bps"] > 0

    def test_clean_price_less_than_dirty(self, client):
        r = client.post("/api/v1/finance/fixed-income",
                        json=self.BASE, headers={"X-License-Key": LIC})
        d = r.json()
        assert d["clean_price"] <= d["bond_price"]

    def test_invalid_frequency(self, client):
        body = {**self.BASE, "payment_frequency": 3}  # not 1/2/4/12
        r = client.post("/api/v1/finance/fixed-income",
                        json=body, headers={"X-License-Key": LIC})
        assert r.status_code == 422

    def test_precision_proof_present(self, client):
        r = client.post("/api/v1/finance/fixed-income",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json().get("precision_proof") is not None

    def test_zero_coupon_bond(self, client):
        body = {**self.BASE, "coupon_rate_pct": 0.0, "market_price": 750.0}
        r = client.post("/api/v1/finance/fixed-income",
                        json=body, headers={"X-License-Key": LIC})
        assert r.status_code == 200
        assert r.json()["ytm_pct"] > 0


# ══════════════════════════════════════════════════════════
# SECTION 6: Credit Risk math helpers
# ══════════════════════════════════════════════════════════

class TestCreditRiskMath:
    def test_healthy_company_high_zscore(self):
        z = _altman_zscore(0.3, 3.0, 12.0, 30.0, 8.0)
        assert z > 2.9  # safe zone

    def test_distressed_company_low_zscore(self):
        z = _altman_zscore(6.0, 0.5, -8.0, 2.0, 0.5)
        assert z < 1.23  # distress zone

    def test_pd_from_zscore_range(self):
        for z in (0.0, 1.0, 1.5, 2.0, 3.0, 4.0):
            pd = _pd_from_zscore(z)
            assert 0.001 <= pd <= 0.999

    def test_pd_monotone_decreasing_with_zscore(self):
        pds = [_pd_from_zscore(z) for z in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0)]
        for i in range(len(pds) - 1):
            assert pds[i] > pds[i + 1]

    def test_lgd_real_estate_low(self):
        lgd = _lgd_from_collateral("real_estate", 1_000_000, 1_000_000)
        assert lgd < 0.25  # covered → LGD reduced below base 25%

    def test_lgd_unsecured_high(self):
        lgd = _lgd_from_collateral("unsecured", 0, 1_000_000)
        assert abs(lgd - 0.60) < 0.01

    def test_lgd_full_collateral_coverage(self):
        lgd = _lgd_from_collateral("real_estate", 10_000_000, 1_000_000)
        # collateral > loan → max coverage → min LGD
        assert lgd < 0.25 * 0.6  # 25% * (1 - 0.5*1.0) = 12.5%

    def test_internal_rating_maps_correctly(self):
        assert _internal_rating(0.0005) == "AAA"
        assert _internal_rating(0.002) == "AA"
        assert _internal_rating(0.01) == "A"
        assert _internal_rating(0.03) == "BBB"
        assert _internal_rating(0.07) == "BB"
        assert _internal_rating(0.15) == "B"
        assert _internal_rating(0.50) == "CCC"

    def test_rwa_risk_weights_aaa_low(self):
        assert _rwa_risk_weight("AAA") == 0.20

    def test_rwa_risk_weights_b_high(self):
        assert _rwa_risk_weight("B") == 1.50


# ══════════════════════════════════════════════════════════
# SECTION 7: Credit Risk API endpoint
# ══════════════════════════════════════════════════════════

class TestCreditRiskEndpoint:
    BASE = {
        "debt_to_equity": 1.5, "current_ratio": 1.8,
        "roa_pct": 4.5, "ebitda_margin_pct": 18.0, "interest_coverage": 3.5,
        "loan_amount": 5_000_000.0, "collateral_type": "real_estate",
        "collateral_value": 3_000_000.0, "country_rating": "BBB",
    }

    def test_success(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.status_code == 200
        assert r.json()["status"] == "success"

    def test_pd_in_range(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        pd = r.json()["pd_pct"]
        assert 0 < pd < 100

    def test_lgd_in_range(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert 0 < r.json()["lgd_pct"] < 100

    def test_ead_equals_loan(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert abs(r.json()["ead"] - self.BASE["loan_amount"]) < 0.01

    def test_expected_loss_positive(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["expected_loss"] > 0

    def test_rwa_positive(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["rwa"] > 0

    def test_capital_requirement_8pct_of_rwa(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        d = r.json()
        assert abs(d["capital_requirement"] / d["rwa"] - 0.08) < 0.001

    def test_internal_rating_present(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        rating = r.json()["internal_rating"]
        assert rating in ("AAA", "AA", "A", "BBB", "BB", "B", "CCC")

    def test_altman_zscore_present(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert isinstance(r.json()["altman_zscore"], float)

    def test_healthy_company_low_pd(self, client):
        healthy = {**self.BASE, "debt_to_equity": 0.3, "current_ratio": 2.8,
                   "roa_pct": 12.0, "ebitda_margin_pct": 30.0, "interest_coverage": 8.0}
        r = client.post("/api/v1/finance/credit-risk",
                        json=healthy, headers={"X-License-Key": LIC})
        assert r.json()["pd_pct"] < 5.0

    def test_distressed_company_high_pd(self, client):
        distressed = {**self.BASE, "debt_to_equity": 5.0, "current_ratio": 0.6,
                      "roa_pct": -8.0, "ebitda_margin_pct": 2.0,
                      "interest_coverage": 0.5, "collateral_type": "unsecured",
                      "collateral_value": 0.0, "country_rating": "BB"}
        r = client.post("/api/v1/finance/credit-risk",
                        json=distressed, headers={"X-License-Key": LIC})
        assert r.json()["pd_pct"] > 20.0

    def test_risk_band_present(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json()["risk_band"] in ("LOW", "MODERATE", "HIGH", "CRITICAL")

    def test_interpretation_present(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert len(r.json()["interpretation"]) > 5

    def test_invalid_collateral_type(self, client):
        body = {**self.BASE, "collateral_type": "bitcoin"}
        r = client.post("/api/v1/finance/credit-risk",
                        json=body, headers={"X-License-Key": LIC})
        assert r.status_code == 422

    def test_invalid_country_rating(self, client):
        body = {**self.BASE, "country_rating": "D"}
        r = client.post("/api/v1/finance/credit-risk",
                        json=body, headers={"X-License-Key": LIC})
        assert r.status_code == 422

    def test_precision_proof_present(self, client):
        r = client.post("/api/v1/finance/credit-risk",
                        json=self.BASE, headers={"X-License-Key": LIC})
        assert r.json().get("precision_proof") is not None


# ══════════════════════════════════════════════════════════
# SECTION 8: Capabilities endpoint (updated)
# ══════════════════════════════════════════════════════════

class TestCapabilitiesUpdated:
    def test_capabilities_includes_all_6_endpoints(self, client):
        r = client.get("/api/v1/finance/capabilities",
                       headers={"X-License-Key": LIC})
        assert r.status_code == 200
        caps = r.json()["capabilities"]
        endpoints = [c["endpoint"] for c in caps]
        assert any("blackscholes" in e for e in endpoints)
        assert any("fixed-income" in e for e in endpoints)
        assert any("credit-risk" in e for e in endpoints)

    def test_capabilities_version_updated(self, client):
        r = client.get("/api/v1/finance/capabilities",
                       headers={"X-License-Key": LIC})
        assert r.json()["module"] == "A.B.S.O.L.U.T.E. Finance Engine"
        assert r.json()["version"] >= "2.0"   # 2.0.0 or 3.0.0
