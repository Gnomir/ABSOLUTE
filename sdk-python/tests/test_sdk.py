"""
A.B.S.O.L.U.T.E. Python SDK v3.0.0 — unit tests

Tests run entirely offline: all HTTP calls are intercepted via unittest.mock.
No API server required.
"""

import json
from unittest.mock import MagicMock, patch
import pytest

from absolute_sdk import AbsoluteClient
from absolute_sdk.exceptions import (
    AuthenticationError,
    LicenseError,
    RateLimitError,
    ServerError,
    AbsoluteConnectionError,
)
from absolute_sdk.models import (
    AmplitudeResult,
    HealthResult,
    BenchmarkResult,
    LogisticsRouteResult,
    LogisticsCostResult,
    LogisticsMultimodalResult,
    FinancePortfolioResult,
    FinanceBSMResult,
    FinanceFixedIncomeResult,
    FinanceCreditRiskResult,
    FinanceVaRResult,
    PharmaScreenResult,
    PharmaADMETResult,
    GovernmentBudgetResult,
    GovernmentTaxResult,
    GovernmentComplianceResult,
    GovernmentDebtResult,
    GovernmentRIAResult,
    GovernmentKPIResult,
    GovernmentProcurementResult,
    DefensePUFResult,
    DefenseSitRepResult,
    DefenseSTANAGResult,
    DefenseISRResult,
    DefenseEWResult,
    SynergyResult,
    SecurityAuditResult,
)


# ─── Fixtures ─────────────────────────────────────────────────────────────────

AMPLITUDE_PAYLOAD = {
    "qubits": 1000,
    "probability": 0.000976,
    "amplitude_x": 0.03124,
    "amplitude_y": 0.03124,
    "dominant_amplitude": 0.03124,
    "engine": "rust_native",
    "ops_per_second": 80_000_000,
    "complexity": "O(1)",
    "execution_time_ms": 0.012,
}

HEALTH_PAYLOAD = {
    "status": "healthy",
    "engine": "rust_native",
    "uptime_seconds": 3600.0,
    "total_computations": 1_000_000,
    "rust_available": True,
    "wasm_available": True,
    "redis_connected": True,
    "version": "1.0.0",
}

LOGISTICS_PAYLOAD = {
    "qubits": 500,
    "nodes": 500,
    "optimal_route_efficiency": 0.9312,
    "fuel_savings_pct": 34.5,
    "time_savings_pct": 27.8,
    "engine": "rust_native",
    "execution_time_ms": 0.008,
}

FINANCE_PAYLOAD = {
    "qubits": 200,
    "assets": 200,
    "expected_return": 0.142,
    "sharpe_ratio": 2.31,
    "risk_score": 0.18,
    "max_drawdown": 0.07,
    "engine": "rust_native",
    "execution_time_ms": 0.007,
}

BENCHMARK_PAYLOAD = {
    "benchmarks": [
        {"engine": "rust_native",              "qubits": 100,         "ops_per_sec": 80_000_000, "execution_time_ms": 0.0125, "complexity": "O(1)"},
        {"engine": "wasm_log_tensor",          "qubits": 1_024,       "ops_per_sec": 4_500_000,  "execution_time_ms": 0.222,  "complexity": "O(1)"},
        {"engine": "wasm_unlimited_sovereign", "qubits": 10_000_000,  "ops_per_sec": 4_500_000,  "execution_time_ms": 0.222,  "complexity": "O(1)"},
    ]
}


def _mock_transport(return_value: dict):
    """Return a SyncTransport with patched get/post returning *return_value*."""
    mock = MagicMock()
    mock.get.return_value = return_value
    mock.post.return_value = return_value
    mock.base_url = "http://localhost:8000"
    return mock


# ─── Model tests ─────────────────────────────────────────────────────────────

class TestAmplitudeResult:
    def test_from_dict(self):
        r = AmplitudeResult.from_dict(AMPLITUDE_PAYLOAD)
        assert r.qubits == 1000
        assert r.probability == pytest.approx(0.000976)
        assert r.engine == "rust_native"
        assert r.ops_per_second == 80_000_000
        assert r.complexity == "O(1)"

    def test_str(self):
        r = AmplitudeResult.from_dict(AMPLITUDE_PAYLOAD)
        s = str(r)
        assert "1,000" in s
        assert "rust_native" in s

    def test_raw_preserved(self):
        r = AmplitudeResult.from_dict(AMPLITUDE_PAYLOAD)
        assert r.raw == AMPLITUDE_PAYLOAD


class TestHealthResult:
    def test_from_dict(self):
        h = HealthResult.from_dict(HEALTH_PAYLOAD)
        assert h.status == "healthy"
        assert h.is_healthy is True
        assert h.rust_available is True
        assert h.total_computations == 1_000_000

    def test_unhealthy(self):
        d = {**HEALTH_PAYLOAD, "status": "degraded"}
        h = HealthResult.from_dict(d)
        assert h.is_healthy is False


class TestLogisticsRouteResult:
    def test_from_dict(self):
        r = LogisticsRouteResult.from_dict(LOGISTICS_PAYLOAD)
        assert r.nodes == 500
        assert r.optimal_route_efficiency == pytest.approx(0.9312)
        assert r.fuel_savings_pct == pytest.approx(34.5)


class TestFinancePortfolioResult:
    def test_from_dict(self):
        r = FinancePortfolioResult.from_dict(FINANCE_PAYLOAD)
        assert r.assets == 200
        assert r.sharpe_ratio == pytest.approx(2.31)


# ─── Client tests ─────────────────────────────────────────────────────────────

class TestAbsoluteClientCompute:
    def setup_method(self):
        self.client = AbsoluteClient(api_url="http://localhost:8000", license_key="TEST-KEY")
        self.client._transport = _mock_transport(AMPLITUDE_PAYLOAD)

    def test_compute_returns_amplitude_result(self):
        result = self.client.compute(qubits=1000)
        assert isinstance(result, AmplitudeResult)
        assert result.qubits == 1000

    def test_compute_calls_correct_endpoint(self):
        self.client.compute(qubits=1000, targets=[1.0], performance_priority="speed")
        self.client._transport.post.assert_called_once_with(
            "/api/v1/optimize/compute",
            {"qubits": 1000, "targets": [1.0], "performance_priority": "speed"},
        )

    def test_compute_default_targets(self):
        self.client.compute(qubits=500)
        call_kwargs = self.client._transport.post.call_args[0][1]
        assert call_kwargs["targets"] == [1.0]

    def test_batch_compute(self):
        batch_payload = {"results": [AMPLITUDE_PAYLOAD, AMPLITUDE_PAYLOAD]}
        self.client._transport.post.return_value = batch_payload
        results = self.client.batch_compute([
            {"qubits": 100},
            {"qubits": 200},
        ])
        assert len(results) == 2
        assert all(isinstance(r, AmplitudeResult) for r in results)


class TestAbsoluteClientHealth:
    def setup_method(self):
        self.client = AbsoluteClient()
        self.client._transport = _mock_transport(HEALTH_PAYLOAD)

    def test_health_returns_health_result(self):
        h = self.client.health()
        assert isinstance(h, HealthResult)
        assert h.is_healthy

    def test_health_calls_correct_endpoint(self):
        self.client.health()
        self.client._transport.get.assert_called_once_with("/health")


class TestAbsoluteClientBenchmark:
    def setup_method(self):
        self.client = AbsoluteClient()
        self.client._transport = _mock_transport(BENCHMARK_PAYLOAD)

    def test_benchmark_returns_list(self):
        results = self.client.benchmark()
        assert len(results) == 3
        assert all(isinstance(r, BenchmarkResult) for r in results)

    def test_benchmark_engines(self):
        results = self.client.benchmark()
        engines = [r.engine for r in results]
        assert "rust_native" in engines
        assert "wasm_log_tensor" in engines
        assert "wasm_unlimited_sovereign" in engines

    def test_benchmark_custom_params(self):
        self.client.benchmark(iterations=5, qubit_sizes=[100, 2000])
        self.client._transport.post.assert_called_once_with(
            "/api/v1/benchmark",
            {"iterations": 5, "qubit_sizes": [100, 2000]},
        )


# ─── Module tests ─────────────────────────────────────────────────────────────

class TestLogisticsModule:
    def setup_method(self):
        self.transport = _mock_transport(LOGISTICS_PAYLOAD)
        self.client = AbsoluteClient()
        # Replace transport on both client and the already-constructed module
        self.client._transport = self.transport
        self.client.logistics._t = self.transport

    def test_optimize_route(self):
        r = self.client.logistics.optimize_route(nodes=500, vehicle_count=10)
        assert isinstance(r, LogisticsRouteResult)
        assert r.nodes == 500

    def test_default_vehicle_count(self):
        self.client.logistics.optimize_route(nodes=500)
        payload = self.transport.post.call_args[0][1]
        assert payload["vehicle_count"] == 50  # 500 // 10


class TestFinanceModule:
    def setup_method(self):
        self.transport = _mock_transport(FINANCE_PAYLOAD)
        self.client = AbsoluteClient()
        self.client._transport = self.transport
        self.client.finance._t = self.transport

    def test_optimize_portfolio(self):
        r = self.client.finance.optimize_portfolio(assets=200, risk_tolerance=0.4)
        assert isinstance(r, FinancePortfolioResult)
        assert r.assets == 200


# ─── Exception mapping tests ─────────────────────────────────────────────────

class TestExceptionMapping:
    """Verify _raise_for_status maps HTTP codes to correct exceptions."""

    def _make_http_error(self, code: int, detail: str = "error"):
        import urllib.error
        from io import BytesIO
        body = json.dumps({"detail": detail}).encode()
        err = urllib.error.HTTPError(
            url="http://localhost/test",
            code=code,
            msg=detail,
            hdrs=MagicMock(),  # type: ignore
            fp=BytesIO(body),
        )
        err.read = lambda: body
        return err

    def _patched_client(self, http_error):
        client = AbsoluteClient(license_key="KEY")
        original_urlopen = __import__("urllib.request", fromlist=["urlopen"]).urlopen

        def raise_error(*args, **kwargs):
            raise http_error

        client._transport._urlopen = raise_error
        return client

    def test_401_raises_authentication_error(self):
        from absolute_sdk._http import _raise_for_status
        with pytest.raises(AuthenticationError):
            _raise_for_status(401, b'{"detail":"unauthorized"}', "http://test")

    def test_403_raises_license_error(self):
        from absolute_sdk._http import _raise_for_status
        with pytest.raises(LicenseError):
            _raise_for_status(403, b'{"detail":"quota exceeded"}', "http://test")

    def test_429_raises_rate_limit_error(self):
        from absolute_sdk._http import _raise_for_status
        with pytest.raises(RateLimitError):
            _raise_for_status(429, b'{"detail":"too many requests"}', "http://test")

    def test_500_raises_server_error(self):
        from absolute_sdk._http import _raise_for_status
        with pytest.raises(ServerError):
            _raise_for_status(500, b'{"detail":"internal error"}', "http://test")

    def test_200_does_not_raise(self):
        from absolute_sdk._http import _raise_for_status
        _raise_for_status(200, b'{"ok": true}', "http://test")  # no exception


# ─── Context manager ──────────────────────────────────────────────────────────

class TestContextManager:
    def test_with_statement(self):
        with AbsoluteClient() as client:
            assert isinstance(client, AbsoluteClient)

    def test_repr(self):
        client = AbsoluteClient(api_url="http://myserver:9000")
        assert "myserver:9000" in repr(client)


# ─── New model tests (v3.0.0) ─────────────────────────────────────────────────

class TestLogisticsCostResult:
    def test_from_dict(self):
        d = {
            "distance_km": 500.0, "total_cost": 850.0, "cost_per_km": 1.70,
            "cost_per_delivery": 85.0, "co2_emissions_kg": 62.5,
            "vehicle_type": "truck_7.5t", "engine": "rust_native",
            "execution_time_ms": 0.01,
        }
        r = LogisticsCostResult.from_dict(d)
        assert r.distance_km == pytest.approx(500.0)
        assert r.vehicle_type == "truck_7.5t"
        assert r.co2_emissions_kg == pytest.approx(62.5)

    def test_defaults(self):
        r = LogisticsCostResult.from_dict({})
        assert r.distance_km == 0.0
        assert r.vehicle_type == "truck_7.5t"


class TestLogisticsMultimodalResult:
    def test_from_dict(self):
        d = {
            "recommended_mode": "rail", "mode_comparison": [{"mode": "road"}, {"mode": "rail"}],
            "cost_savings_pct": 22.5, "co2_reduction_pct": 45.0,
            "reliability_score": 0.88, "engine": "rust_native", "execution_time_ms": 0.02,
        }
        r = LogisticsMultimodalResult.from_dict(d)
        assert r.recommended_mode == "rail"
        assert len(r.mode_comparison) == 2
        assert r.co2_reduction_pct == pytest.approx(45.0)


class TestFinanceBSMResult:
    def test_from_dict(self):
        d = {
            "option_type": "call", "price": 12.45, "delta": 0.62, "gamma": 0.018,
            "vega": 0.234, "theta": -0.045, "rho": 0.091, "moneyness": "ITM",
            "engine": "rust_native", "execution_time_ms": 0.005,
        }
        r = FinanceBSMResult.from_dict(d)
        assert r.option_type == "call"
        assert r.price == pytest.approx(12.45)
        assert r.delta == pytest.approx(0.62)
        assert r.moneyness == "ITM"

    def test_defaults(self):
        r = FinanceBSMResult.from_dict({})
        assert r.option_type == "call"
        assert r.moneyness == "ATM"


class TestFinanceFixedIncomeResult:
    def test_from_dict(self):
        d = {
            "face_value": 1000.0, "price": 987.5, "ytm": 0.0523,
            "macaulay_duration": 6.8, "modified_duration": 6.5,
            "convexity": 52.3, "dv01": 0.064, "engine": "rust_native",
            "execution_time_ms": 0.007,
        }
        r = FinanceFixedIncomeResult.from_dict(d)
        assert r.face_value == pytest.approx(1000.0)
        assert r.ytm == pytest.approx(0.0523)
        assert r.dv01 == pytest.approx(0.064)


class TestFinanceCreditRiskResult:
    def test_from_dict(self):
        d = {
            "altman_z_score": 2.87, "probability_of_default": 0.043,
            "lgd": 0.45, "ead": 500_000.0, "expected_loss": 9_675.0,
            "rwa": 400_000.0, "capital_requirement": 32_000.0,
            "credit_rating": "BBB", "engine": "rust_native", "execution_time_ms": 0.008,
        }
        r = FinanceCreditRiskResult.from_dict(d)
        assert r.altman_z_score == pytest.approx(2.87)
        assert r.probability_of_default == pytest.approx(0.043)
        assert r.credit_rating == "BBB"


class TestFinanceVaRResult:
    def test_from_dict(self):
        d = {
            "portfolio_value": 1_000_000.0, "var_95": 15_234.0, "var_99": 22_456.0,
            "cvar_95": 19_800.0, "cvar_99": 28_100.0, "horizon_days": 1,
            "n_simulations": 10000, "stress_results": [{"scenario": "2008_gfc"}],
            "engine": "rust_native", "execution_time_ms": 45.0,
        }
        r = FinanceVaRResult.from_dict(d)
        assert r.var_99 >= r.var_95           # mathematical guarantee
        assert r.cvar_99 >= r.var_99          # CVaR ≥ VaR
        assert len(r.stress_results) == 1
        assert r.n_simulations == 10000


class TestPharmaADMETResult:
    def test_from_dict(self):
        d = {
            "compounds_analyzed": 1,
            "results": [
                {
                    "compound": "Ibuprofen",
                    "toxicity": "LOW"
                }
            ],
            "engine": "rust_native", "execution_time_ms": 0.012,
        }
        r = PharmaADMETResult.from_dict(d)
        assert r.results[0]["compound"] == "Ibuprofen"

    def test_defaults(self):
        r = PharmaADMETResult.from_dict({})
        assert r.compounds_analyzed == 0
        assert r.results == []


class TestGovernmentNewModels:
    def test_tax_result(self):
        d = {
            "tax_system": "vat", "theoretical_revenue": 1e9, "actual_revenue": 8.2e8,
            "tax_gap_pct": 18.0, "gap_risk_score": 0.62, "risk_level": "HIGH",
            "engine": "rust_native", "execution_time_ms": 0.01,
        }
        r = GovernmentTaxResult.from_dict(d)
        assert r.tax_gap_pct == pytest.approx(18.0)
        assert r.risk_level == "HIGH"

    def test_compliance_result(self):
        d = {
            "agency_name": "Ministry of Finance", "overall_score": 82.0,
            "compliance_level": "COMPLIANT", "domain_scores": {"gdpr": 85, "aml": 80},
            "recommendations": ["Implement MFA"], "engine": "rust_native",
            "execution_time_ms": 0.02,
        }
        r = GovernmentComplianceResult.from_dict(d)
        assert r.compliance_level == "COMPLIANT"
        assert r.overall_score == pytest.approx(82.0)

    def test_debt_result(self):
        d = {
            "total_debt": 5e10, "debt_gdp_ratio": 0.78, "wam": 7.2, "wac": 4.5,
            "sustainability_score": 62.0, "risk_level": "MODERATE",
            "refinancing_risk": 0.28, "engine": "rust_native", "execution_time_ms": 0.015,
        }
        r = GovernmentDebtResult.from_dict(d)
        assert r.debt_gdp_ratio == pytest.approx(0.78)
        assert r.risk_level == "MODERATE"

    def test_ria_result(self):
        d = {
            "regulation_title": "EU Digital Markets Act", "bcr": 2.4,
            "ria_score": 78.5, "net_benefit_b": 1.2, "total_compliance_cost_b": 0.5,
            "total_benefit_b": 1.7, "implementation_risk": "LOW",
            "eu_ai_act_applies": True, "ai_risk_classification": "HIGH",
            "engine": "rust_native", "execution_time_ms": 0.02,
        }
        r = GovernmentRIAResult.from_dict(d)
        assert r.bcr == pytest.approx(2.4)
        assert r.eu_ai_act_applies is True
        assert r.ai_risk_classification == "HIGH"

    def test_kpi_result(self):
        d = {
            "agencies_analyzed": 12, "avg_egdi_index": 0.742,
            "avg_dea_efficiency": 0.81, "top_performers": [{"name": "Ministry A"}],
            "cofog_breakdown": {"01": 2, "03": 5}, "engine": "rust_native",
            "execution_time_ms": 0.03,
        }
        r = GovernmentKPIResult.from_dict(d)
        assert r.avg_egdi_index == pytest.approx(0.742)
        assert len(r.top_performers) == 1

    def test_procurement_result(self):
        d = {
            "tenders_analyzed": 50, "avg_meat_score": 0.76, "competition_index": 0.64,
            "risk_breakdown": {"CRITICAL": 2, "HIGH": 5, "MEDIUM": 18, "LOW": 25},
            "eu_threshold_violations": 3, "avg_tenderers": 3.2,
            "engine": "rust_native", "execution_time_ms": 0.04,
        }
        r = GovernmentProcurementResult.from_dict(d)
        assert r.avg_meat_score == pytest.approx(0.76)
        assert r.eu_threshold_violations == 3
        assert r.risk_breakdown["CRITICAL"] == 2


class TestDefenseNewModels:
    def test_puf_result(self):
        d = {
            "challenge_bits": 128, "iff_result": "FRIEND", "authenticated": True,
            "certainty": 0.9850, "intra_hd": 0.04, "inter_hd": 0.49,
            "entropy_bits": 108.5, "classification": "SECRET",
            "engine": "rust_native", "execution_time_ms": 0.003,
        }
        r = DefensePUFResult.from_dict(d)
        assert r.iff_result == "FRIEND"
        assert r.authenticated is True
        assert r.intra_hd < 0.10    # genuine PUF: intra-HD < 10%
        assert abs(r.inter_hd - 0.5) < 0.10  # inter-HD ≈ 50%

    def test_sitrep_result(self):
        d = {
            "overall_readiness_pct": 82.0, "combat_effectiveness": 0.78,
            "logistics_score": 0.75, "comms_reliability_pct": 92.0,
            "feasibility": "GO", "mission_duration_h": 48.0,
            "engine": "rust_native", "execution_time_ms": 0.01,
        }
        r = DefenseSitRepResult.from_dict(d)
        assert r.feasibility == "GO"
        assert r.overall_readiness_pct == pytest.approx(82.0)

    def test_stanag_result(self):
        d = {
            "n_systems": 5, "interoperability_index": 0.87,
            "nato_certified_count": 3, "nato_qualified_count": 1,
            "nato_conditional_count": 1, "non_compliant_count": 0,
            "recommendations": ["Upgrade IFF firmware"],
            "engine": "rust_native", "execution_time_ms": 0.02,
        }
        r = DefenseSTANAGResult.from_dict(d)
        assert r.interoperability_index == pytest.approx(0.87)
        assert r.nato_certified_count == 3
        assert (r.nato_certified_count + r.nato_qualified_count +
                r.nato_conditional_count + r.non_compliant_count) == r.n_systems

    def test_isr_result(self):
        d = {
            "n_sensors": 4, "fused_pd": 0.9724, "fused_far": 0.0089,
            "snr_estimate": 18.5, "environment": "urban",
            "sensor_contributions": [{"type": "radar", "pd": 0.82}],
            "engine": "rust_native", "execution_time_ms": 0.015,
        }
        r = DefenseISRResult.from_dict(d)
        assert r.fused_pd == pytest.approx(0.9724)
        assert r.fused_far < r.fused_pd   # Pd > FAR (meaningful sensor)
        assert r.environment == "urban"

    def test_ew_result(self):
        d = {
            "n_emitters": 6, "spectrum_congestion": 0.72, "hostile_count": 3,
            "avg_jamming_effectiveness": 0.81, "elint_value": 0.64,
            "ew_effectiveness": "HIGH", "engine": "rust_native", "execution_time_ms": 0.018,
        }
        r = DefenseEWResult.from_dict(d)
        assert r.ew_effectiveness == "HIGH"
        assert r.avg_jamming_effectiveness == pytest.approx(0.81)
        assert r.hostile_count == 3


class TestSynergyResult:
    def test_from_dict(self):
        d = {
            "verified": True, "certainty": 0.995, "complexity": "O(√N)",
            "transport": "http", "certificate_id": "sha256abc123",
            "engine": "rust_native", "execution_time_ms": 12.4,
        }
        r = SynergyResult.from_dict(d)
        assert r.verified is True
        assert r.certainty == pytest.approx(0.995)
        assert r.complexity == "O(√N)"
        assert r.certificate_id == "sha256abc123"

    def test_immutable_hash_fallback(self):
        d = {"verified": True, "certainty": 0.99, "immutable_hash": "fallback_hash"}
        r = SynergyResult.from_dict(d)
        assert r.certificate_id == "fallback_hash"

    def test_unverified(self):
        r = SynergyResult.from_dict({"verified": False, "certainty": 0.0})
        assert r.verified is False


class TestSecurityAuditResult:
    def test_from_dict(self):
        d = {
            "verdict": "SECURE", "aggregate_score": 0.91,
            "agent_findings": [
                {"agent": "SCOUT", "score": 0.95, "findings": []},
                {"agent": "AEGIS", "score": 0.88, "findings": ["TLS 1.2 in use"]},
            ],
            "sha256_proof": "abc123def456",
            "engine": "holomisha_specnaz", "execution_time_ms": 850.0,
        }
        r = SecurityAuditResult.from_dict(d)
        assert r.verdict == "SECURE"
        assert r.aggregate_score == pytest.approx(0.91)
        assert len(r.agent_findings) == 2
        assert r.sha256_proof == "abc123def456"

    def test_defaults(self):
        r = SecurityAuditResult.from_dict({})
        assert r.verdict == "REVIEW_NEEDED"
        assert r.aggregate_score == 0.0


# ─── New module tests (v3.0.0) ────────────────────────────────────────────────

class TestFinanceModuleNewMethods:
    def setup_method(self):
        self.transport = _mock_transport(FINANCE_PAYLOAD)
        self.client = AbsoluteClient()
        self.client._transport = self.transport
        self.client.finance._t = self.transport

    def test_blackscholes_calls_correct_endpoint(self):
        self.transport.post.return_value = {
            "option_type": "call", "price": 5.32, "delta": 0.52,
            "gamma": 0.02, "vega": 0.18, "theta": -0.04, "rho": 0.08,
            "moneyness": "ATM", "engine": "rust_native", "execution_time_ms": 0.005,
        }
        r = self.client.finance.blackscholes(
            spot=100.0, strike=100.0, expiry=0.5, volatility=0.20
        )
        assert isinstance(r, FinanceBSMResult)
        call_args = self.transport.post.call_args[0]
        assert call_args[0] == "/api/v1/finance/blackscholes"
        assert call_args[1]["spot"] == 100.0

    def test_var_calls_correct_endpoint(self):
        self.transport.post.return_value = {
            "portfolio_value": 1_000_000.0, "var_95": 15000.0, "var_99": 22000.0,
            "cvar_95": 19000.0, "cvar_99": 27000.0, "horizon_days": 1,
            "n_simulations": 10000, "stress_results": [],
            "engine": "rust_native", "execution_time_ms": 40.0,
        }
        positions = [{"symbol": "AAPL", "weight_pct": 50.0, "annual_vol_pct": 25.0}]
        r = self.client.finance.var(positions=positions, portfolio_value=1_000_000)
        assert isinstance(r, FinanceVaRResult)
        call_args = self.transport.post.call_args[0]
        assert call_args[0] == "/api/v1/finance/var"
        assert call_args[1]["positions"] == positions


class TestDefenseModuleNewMethods:
    def setup_method(self):
        self.transport = _mock_transport({})
        self.client = AbsoluteClient()
        self.client._transport = self.transport
        self.client.defense._t = self.transport

    def test_stanag_calls_correct_endpoint(self):
        self.transport.post.return_value = {
            "n_systems": 3, "interoperability_index": 0.82,
            "nato_certified_count": 2, "nato_qualified_count": 1,
            "nato_conditional_count": 0, "non_compliant_count": 0,
            "recommendations": [], "engine": "rust_native", "execution_time_ms": 0.02,
        }
        systems = [{"platform_type": "UAV", "loi_required": 4, "loi_achieved": 4,
                    "encryption_level": "secret", "interface_type": "cdl",
                    "latency_ms": 50.0, "iff_certified": True, "proprietary_waveforms": False}]
        r = self.client.defense.stanag(systems=systems)
        assert isinstance(r, DefenseSTANAGResult)
        assert self.transport.post.call_args[0][0] == "/api/v1/defense/stanag"

    def test_isr_fusion_calls_correct_endpoint(self):
        self.transport.post.return_value = {
            "n_sensors": 2, "fused_pd": 0.95, "fused_far": 0.02,
            "snr_estimate": 15.0, "environment": "clear",
            "sensor_contributions": [], "engine": "rust_native", "execution_time_ms": 0.01,
        }
        sensors = [{"sensor_type": "radar", "pd": 0.85, "false_alarm_rate": 0.05,
                    "coverage_km2": 500.0, "weight": 1.0}]
        r = self.client.defense.isr_fusion(sensors=sensors, environment="clear")
        assert isinstance(r, DefenseISRResult)
        assert self.transport.post.call_args[0][0] == "/api/v1/defense/isr"

    def test_ew_analysis_calls_correct_endpoint(self):
        self.transport.post.return_value = {
            "n_emitters": 2, "spectrum_congestion": 0.50, "hostile_count": 1,
            "avg_jamming_effectiveness": 0.70, "elint_value": 0.60,
            "ew_effectiveness": "HIGH", "engine": "rust_native", "execution_time_ms": 0.015,
        }
        emitters = [{"freq_mhz": 433.0, "power_dbm": 20.0, "modulation": "fm",
                     "bandwidth_mhz": 5.0, "is_hostile": True}]
        r = self.client.defense.ew_analysis(emitters=emitters)
        assert isinstance(r, DefenseEWResult)
        assert self.transport.post.call_args[0][0] == "/api/v1/defense/ew"


class TestGovernmentModuleNewMethods:
    def setup_method(self):
        self.transport = _mock_transport({})
        self.client = AbsoluteClient()
        self.client._transport = self.transport
        self.client.government._t = self.transport

    def test_kpi_dashboard_endpoint(self):
        self.transport.post.return_value = {
            "agencies_analyzed": 5, "avg_egdi_index": 0.75, "avg_dea_efficiency": 0.80,
            "top_performers": [], "cofog_breakdown": {}, "engine": "rust_native",
            "execution_time_ms": 0.03,
        }
        agencies = [{"name": "MOF", "cofog_code": "01", "budget_m": 500.0,
                     "staff_count": 1200, "services_count": 80,
                     "avg_processing_days": 3.5, "open_data_score": 75,
                     "services_digital_pct": 90, "citizen_satisfaction_0_100": 72}]
        r = self.client.government.kpi_dashboard(agencies=agencies)
        assert isinstance(r, GovernmentKPIResult)
        assert self.transport.post.call_args[0][0] == "/api/v1/government/kpi"

    def test_procurement_endpoint(self):
        self.transport.post.return_value = {
            "tenders_analyzed": 10, "avg_meat_score": 0.72, "competition_index": 0.60,
            "risk_breakdown": {}, "eu_threshold_violations": 1, "avg_tenderers": 3.0,
            "engine": "rust_native", "execution_time_ms": 0.04,
        }
        tenders = [{"title": "IT Services", "value_eur": 200_000.0, "tenderers": 4,
                    "publication_in_ojeu": True, "sole_source": False,
                    "standstill_days": 10, "meat_weights": {}}]
        r = self.client.government.procurement(tenders=tenders)
        assert isinstance(r, GovernmentProcurementResult)
        assert self.transport.post.call_args[0][0] == "/api/v1/government/procurement"


class TestSynergyClientMethod:
    def setup_method(self):
        self.client = AbsoluteClient()
        self.transport = _mock_transport({
            "verified": True, "certainty": 0.995, "complexity": "O(√N)",
            "transport": "http", "certificate_id": "cert123",
            "engine": "rust_native", "execution_time_ms": 12.0,
        })
        self.client._transport = self.transport

    def test_synergy_returns_synergy_result(self):
        r = self.client.synergy(qubits=1024)
        assert isinstance(r, SynergyResult)
        assert r.verified is True

    def test_synergy_calls_correct_endpoint(self):
        self.client.synergy(qubits=512)
        self.transport.post.assert_called_once_with(
            "/api/v1/synergy/verify-architecture",
            {"qubits": 512, "targets": [1.0], "performance_priority": "accuracy"},
        )


class TestDeveloperKeyAuth:
    def test_developer_key_sets_authorization_header(self):
        from absolute_sdk._http import _build_headers
        headers = _build_headers("", developer_key="aqoe_live_abc123")
        assert headers.get("Authorization") == "Bearer aqoe_live_abc123"
        assert "X-License-Key" not in headers

    def test_license_key_sets_x_license_key(self):
        from absolute_sdk._http import _build_headers
        headers = _build_headers("ABS-PRO-2026-XXXX")
        assert headers.get("X-License-Key") == "ABS-PRO-2026-XXXX"
        assert "Authorization" not in headers

    def test_developer_key_takes_precedence(self):
        from absolute_sdk._http import _build_headers
        headers = _build_headers("license_key", developer_key="aqoe_live_abc123")
        assert headers.get("Authorization") == "Bearer aqoe_live_abc123"
        assert "X-License-Key" not in headers

    def test_user_agent_is_v4(self):
        from absolute_sdk._http import _build_headers
        headers = _build_headers("")
        assert "4.0.0" in headers["User-Agent"]

    def test_client_accepts_developer_key(self):
        client = AbsoluteClient(developer_key="aqoe_live_abc123")
        assert client._transport.developer_key == "aqoe_live_abc123"


class TestNewModuleClasses:
    def setup_method(self):
        self.transport = _mock_transport({"status": "ok"})
        self.client = AbsoluteClient()
        self.client._transport = self.transport
        # Wire all new modules
        for mod_name in ("chemistry", "uit", "military", "energy",
                         "sovereign", "coalition", "security", "lab", "credits"):
            getattr(self.client, mod_name)._t = self.transport

    def test_chemistry_vqe_endpoint(self):
        self.client.chemistry.vqe("H2O")
        assert self.transport.post.call_args[0][0] == "/api/v1/chemistry"
        assert self.transport.post.call_args[0][1]["operation"] == "vqe_compute"

    def test_security_audit_endpoint(self):
        self.transport.post.return_value = {
            "verdict": "SECURE", "aggregate_score": 0.9, "agent_findings": [],
            "sha256_proof": "abc", "engine": "holomisha", "execution_time_ms": 500.0,
        }
        r = self.client.security.audit()
        assert isinstance(r, SecurityAuditResult)
        assert self.transport.post.call_args[0][0] == "/api/v1/security/audit"

    def test_credits_packages_endpoint(self):
        self.client.credits.packages()
        self.transport.get.assert_called_with("/api/v1/billing/credits/packages")

    def test_credits_balance_endpoint(self):
        self.client.credits.balance()
        self.transport.get.assert_called_with("/api/v1/billing/credits/balance")

    def test_lab_start_session_endpoint(self):
        self.client.lab.start_session(mode="auto")
        assert self.transport.post.call_args[0][0] == "/api/v1/lab/session/start"
        assert self.transport.post.call_args[0][1]["mode"] == "auto"

    def test_energy_optimize_grid_endpoint(self):
        self.client.energy.optimize_grid(nodes=1000, renewable_fraction=0.85)
        assert self.transport.post.call_args[0][0] == "/api/v1/energy/optimize"

    def test_sovereign_assess_endpoint(self):
        self.client.sovereign.assess(threat_level=0.7)
        assert self.transport.post.call_args[0][0] == "/api/v1/sovereign/assess"


class TestComplianceModule:
    def setup_method(self):
        self.transport = _mock_transport({"status": "ok"})
        self.client = AbsoluteClient()
        self.client._transport = self.transport
        self.client.compliance._t = self.transport

    def test_assess_endpoint(self):
        self.client.compliance.assess(system_id="sys-1", domain="pharma")
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/article9/assess"
        body = self.transport.post.call_args[0][1]
        assert body["system_id"] == "sys-1"
        assert body["domain"] == "pharma"
        assert "description" not in body

    def test_assess_endpoint_includes_description_when_given(self):
        self.client.compliance.assess(system_id="sys-1", domain="pharma", description="x")
        assert self.transport.post.call_args[0][1]["description"] == "x"

    def test_report_endpoint(self):
        self.client.compliance.report("assess-1")
        self.transport.get.assert_called_with("/api/v1/compliance/article9/report/assess-1")

    def test_gap_analysis_endpoint(self):
        self.client.compliance.gap_analysis("assess-1")
        self.transport.get.assert_called_with("/api/v1/compliance/article9/gap-analysis/assess-1")

    def test_certify_endpoint(self):
        self.client.compliance.certify(system_id="sys-1", assessment_id="assess-1")
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/article9/certify"
        body = self.transport.post.call_args[0][1]
        assert body["system_id"] == "sys-1"
        assert body["assessment_id"] == "assess-1"
        assert body["include_evidence_package"] is False

    def test_full_package_endpoint(self):
        self.client.compliance.full_package(system_id="sys-1", domain="pharma")
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/article9/full-package"
        assert self.transport.post.call_args[0][1]["domain"] == "pharma"

    def test_standards_endpoint(self):
        self.client.compliance.standards()
        self.transport.get.assert_called_with("/api/v1/compliance/standards")

    def test_domains_endpoint(self):
        self.client.compliance.domains()
        self.transport.get.assert_called_with("/api/v1/compliance/domains")

    def test_pipeline_drift_scan_endpoint(self):
        self.client.compliance.pipeline_drift_scan("x = 1", filename="pipeline.py")
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/pipeline-drift/scan"
        body = self.transport.post.call_args[0][1]
        assert body["source_code"] == "x = 1"
        assert body["filename"] == "pipeline.py"

    def test_data_provenance_check_endpoint_requires_domain(self):
        self.client.compliance.data_provenance_check(
            dataset_id="ds-1", domain="pharma",
            design_choices="a real, sufficiently long design rationale",
            quality_attestation=True,
        )
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/data-provenance/check"
        body = self.transport.post.call_args[0][1]
        assert body["dataset_id"] == "ds-1"
        assert body["domain"] == "pharma"
        assert body["design_choices"] == "a real, sufficiently long design rationale"
        assert body["quality_attestation"] is True
        assert "collection_origin_and_purpose" not in body

    def test_human_oversight_check_endpoint_requires_domain(self):
        self.client.compliance.human_oversight_check(
            system_id="sys-1", domain="pharma",
            monitoring_and_anomaly_detection="real-time drift monitor on all inference calls",
        )
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/human-oversight/check"
        body = self.transport.post.call_args[0][1]
        assert body["system_id"] == "sys-1"
        assert body["domain"] == "pharma"
        assert body["involves_biometric_identification"] is False
        assert body["monitoring_and_anomaly_detection"] == "real-time drift monitor on all inference calls"
        assert "override_mechanism" not in body

    def test_data_bias_check_endpoint(self):
        self.client.compliance.data_bias_check("ds-1", ["CCO", "CCN"])
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/data-bias/check"
        body = self.transport.post.call_args[0][1]
        assert body["dataset_id"] == "ds-1"
        assert body["smiles"] == ["CCO", "CCN"]

    def test_uncertainty_quantification_check_endpoint(self):
        self.client.compliance.uncertainty_quantification_check("CCO", "bbb_classifier")
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/uncertainty-quantification/check"
        body = self.transport.post.call_args[0][1]
        assert body["smiles"] == "CCO"
        assert body["model"] == "bbb_classifier"

    def test_audit_trail_check_endpoint(self):
        records = [{"timestamp": "2026-08-22T00:00:00Z", "user_id": "u1", "action": "create"}]
        self.client.compliance.audit_trail_check(records)
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/audit-trail/check"
        assert self.transport.post.call_args[0][1]["sample_records"] == records

    def test_genomic_sanitizer_check_endpoint(self):
        self.client.compliance.genomic_sanitizer_check(">seq1 patient@example.com")
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/genomic-sanitizer/check"
        assert self.transport.post.call_args[0][1]["text"] == ">seq1 patient@example.com"

    def test_representation_robustness_check_endpoint(self):
        self.client.compliance.representation_robustness_check("CCO", "bbb_classifier", n_variants=5)
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/representation-robustness/check"
        body = self.transport.post.call_args[0][1]
        assert body["n_variants"] == 5

    def test_feature_attribution_check_endpoint(self):
        self.client.compliance.feature_attribution_check("CCO", "bbb_classifier", top_k=3)
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/feature-attribution/check"
        assert self.transport.post.call_args[0][1]["top_k"] == 3

    def test_engine_consensus_check_endpoint(self):
        self.client.compliance.engine_consensus_check(53)
        assert self.transport.post.call_args[0][0] == "/api/v1/compliance/engine-consensus/check"
        assert self.transport.post.call_args[0][1]["n_qubits"] == 53


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
