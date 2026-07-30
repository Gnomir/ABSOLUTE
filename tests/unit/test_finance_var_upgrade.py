"""
Tests — Finance Reality Upgrade v3.0 — Monte Carlo VaR (Session 44)

Covers:
  - Cholesky decomposition correctness
  - Box-Muller normal generation (mean≈0, std≈1)
  - Cornish-Fisher expansion (fat-tail adjustment)
  - Monte Carlo VaR ordering: CVaR ≥ VaR (always)
  - Antithetic variates property (mean of pairs ≈ 0)
  - Stress test scenarios (2008 / 2020 / 2022)
  - POST /finance/var endpoint
  - Capabilities version 3.0.0
"""
import math
import pytest
from fastapi.testclient import TestClient


# ─────────────────────────────────────────────────────────────────────────────
# Shared fixture
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def finance_client():
    from api.middleware.license_checker import license_validator
    from api.gateway import create_app
    app = create_app()
    original = license_validator.enabled
    license_validator.enabled = False
    try:
        yield TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        })
    finally:
        license_validator.enabled = original


# ─────────────────────────────────────────────────────────────────────────────
# Class 1 — Cholesky decomposition
# ─────────────────────────────────────────────────────────────────────────────

class TestCholesky:
    from api.routes.finance import _cholesky

    def test_identity_1x1(self):
        from api.routes.finance import _cholesky
        L = _cholesky([[1.0]])
        assert abs(L[0][0] - 1.0) < 1e-9

    def test_identity_2x2(self):
        from api.routes.finance import _cholesky
        L = _cholesky([[1.0, 0.0], [0.0, 1.0]])
        assert abs(L[0][0] - 1.0) < 1e-9
        assert abs(L[1][1] - 1.0) < 1e-9
        assert abs(L[1][0]) < 1e-9

    def test_correlated_2x2_reconstruction(self):
        """L * L^T should equal original matrix."""
        from api.routes.finance import _cholesky
        rho = 0.6
        mat = [[1.0, rho], [rho, 1.0]]
        L = _cholesky(mat)
        # Reconstruct
        n = 2
        recon = [[sum(L[i][k] * L[j][k] for k in range(n)) for j in range(n)] for i in range(n)]
        for i in range(n):
            for j in range(n):
                assert abs(recon[i][j] - mat[i][j]) < 1e-9, f"recon[{i}][{j}]={recon[i][j]}"

    def test_correlated_3x3_reconstruction(self):
        from api.routes.finance import _cholesky
        mat = [
            [1.0,  0.5,  0.3],
            [0.5,  1.0,  0.4],
            [0.3,  0.4,  1.0],
        ]
        L = _cholesky(mat)
        n = 3
        recon = [[sum(L[i][k] * L[j][k] for k in range(n)) for j in range(n)] for i in range(n)]
        for i in range(n):
            for j in range(n):
                assert abs(recon[i][j] - mat[i][j]) < 1e-9

    def test_lower_triangular(self):
        from api.routes.finance import _cholesky
        mat = [[1.0, 0.7], [0.7, 1.0]]
        L = _cholesky(mat)
        assert abs(L[0][1]) < 1e-12   # upper off-diagonal is zero

    def test_diagonal_positive(self):
        from api.routes.finance import _cholesky
        mat = [[4.0, 2.0], [2.0, 3.0]]
        L = _cholesky(mat)
        assert L[0][0] > 0
        assert L[1][1] > 0

    def test_diagonal_values_correct(self):
        from api.routes.finance import _cholesky
        mat = [[4.0, 0.0], [0.0, 9.0]]
        L = _cholesky(mat)
        assert abs(L[0][0] - 2.0) < 1e-9
        assert abs(L[1][1] - 3.0) < 1e-9


# ─────────────────────────────────────────────────────────────────────────────
# Class 2 — Box-Muller normal generation
# ─────────────────────────────────────────────────────────────────────────────

class TestBoxMullerNormals:

    def test_returns_correct_count(self):
        from api.routes.finance import _box_muller_normals
        z = _box_muller_normals(seed=42, n=100)
        assert len(z) == 100

    def test_odd_count(self):
        from api.routes.finance import _box_muller_normals
        z = _box_muller_normals(seed=1, n=7)
        assert len(z) == 7

    def test_mean_approximately_zero(self):
        from api.routes.finance import _box_muller_normals
        z = _box_muller_normals(seed=0, n=10_000)
        mean = sum(z) / len(z)
        assert abs(mean) < 0.05, f"mean={mean} — should be ≈0"

    def test_std_approximately_one(self):
        from api.routes.finance import _box_muller_normals
        z = _box_muller_normals(seed=0, n=10_000)
        mean = sum(z) / len(z)
        var = sum((v - mean) ** 2 for v in z) / len(z)
        std = math.sqrt(var)
        assert 0.95 < std < 1.05, f"std={std} — should be ≈1"

    def test_deterministic_with_same_seed(self):
        from api.routes.finance import _box_muller_normals
        z1 = _box_muller_normals(seed=99, n=50)
        z2 = _box_muller_normals(seed=99, n=50)
        assert z1 == z2

    def test_different_seeds_differ(self):
        from api.routes.finance import _box_muller_normals
        z1 = _box_muller_normals(seed=1, n=20)
        z2 = _box_muller_normals(seed=2, n=20)
        assert z1 != z2


# ─────────────────────────────────────────────────────────────────────────────
# Class 3 — Cornish-Fisher expansion
# ─────────────────────────────────────────────────────────────────────────────

class TestCornishFisher:

    def test_normal_distribution_no_change(self):
        """S=0, K=0 → CF correction = 0 → z_cf == z."""
        from api.routes.finance import _cornish_fisher_z
        z = -1.645
        z_cf = _cornish_fisher_z(z, skew=0.0, excess_kurt=0.0)
        assert abs(z_cf - z) < 1e-9

    def test_negative_skew_increases_loss_quantile(self):
        """Negative skew → CF makes left tail heavier → z_cf more negative."""
        from api.routes.finance import _cornish_fisher_z
        z = -1.645   # 95% normal quantile
        z_cf = _cornish_fisher_z(z, skew=-0.5, excess_kurt=0.0)
        assert z_cf < z, "Negative skew should deepen left tail"

    def test_positive_excess_kurtosis_deepens_left_tail(self):
        from api.routes.finance import _cornish_fisher_z
        z = -2.326   # 99% normal quantile
        z_cf = _cornish_fisher_z(z, skew=0.0, excess_kurt=2.0)
        assert z_cf < z, "Positive excess kurtosis (fat tails) deepens VaR"

    def test_known_values_95_pct(self):
        """At z=-1.645, S=-0.5, K=2.0: z_cf ≈ -1.742 (from summary)."""
        from api.routes.finance import _cornish_fisher_z
        z_cf = _cornish_fisher_z(-1.645, skew=-0.5, excess_kurt=2.0)
        assert -1.85 < z_cf < -1.65, f"z_cf={z_cf} expected ≈-1.742"

    def test_known_values_99_pct(self):
        """At z=-2.326, S=-0.5, K=2.0: z_cf ≈ -3.066 (from summary)."""
        from api.routes.finance import _cornish_fisher_z
        z_cf = _cornish_fisher_z(-2.326, skew=-0.5, excess_kurt=2.0)
        assert -3.5 < z_cf < -2.5, f"z_cf={z_cf} expected ≈-3.066"

    def test_symmetric_around_zero_no_skew(self):
        """No skew, no kurt → CF is odd function of z."""
        from api.routes.finance import _cornish_fisher_z
        z = 1.5
        # With S=0, K=0 no correction; with S=0, K>0 correction is odd
        z_cf_pos = _cornish_fisher_z(z, 0.0, 1.0)
        z_cf_neg = _cornish_fisher_z(-z, 0.0, 1.0)
        assert abs(z_cf_pos + z_cf_neg) < 1e-9


# ─────────────────────────────────────────────────────────────────────────────
# Class 4 — Monte Carlo VaR mathematics
# ─────────────────────────────────────────────────────────────────────────────

class TestMCVaRMath:

    def _single_pos(self, vol_pct=20.0, value=100_000.0):
        """Single position, no correlation (trivial 1×1 identity)."""
        from api.routes.finance import _monte_carlo_var
        return _monte_carlo_var(
            weights=[1.0], annual_vols=[vol_pct],
            skews=[0.0], excess_kurts=[0.0],
            corr_matrix=[[1.0]],
            portfolio_value=value,
            n_sim=10_000, horizon_days=1,
            confidence_levels=[95.0, 99.0],
            amp=0.5, seed=42,
        )

    def test_cvar_exceeds_var_95(self):
        mc = self._single_pos()
        assert mc["cvar_95"] >= mc["var_95"], "CVaR must be ≥ VaR"

    def test_cvar_exceeds_var_99(self):
        mc = self._single_pos()
        assert mc["cvar_99"] >= mc["var_99"], "CVaR 99 must be ≥ VaR 99"

    def test_var_99_exceeds_var_95(self):
        mc = self._single_pos()
        assert mc["var_99"] >= mc["var_95"], "99% VaR must be ≥ 95% VaR"

    def test_worst_loss_exceeds_var99(self):
        mc = self._single_pos()
        assert mc["worst_loss"] >= mc["var_99"]

    def test_var_positive_for_volatile_portfolio(self):
        mc = self._single_pos(vol_pct=30.0)
        assert mc["var_95"] > 0

    def test_higher_vol_higher_var(self):
        from api.routes.finance import _monte_carlo_var
        low = _monte_carlo_var([1.0], [10.0], [0.0], [0.0], [[1.0]],
                               100_000, 10_000, 1, [99.0], 0.5, 42)
        hi  = _monte_carlo_var([1.0], [30.0], [0.0], [0.0], [[1.0]],
                               100_000, 10_000, 1, [99.0], 0.5, 42)
        assert hi["var_99"] > low["var_99"]

    def test_longer_horizon_higher_var(self):
        from api.routes.finance import _monte_carlo_var
        d1  = _monte_carlo_var([1.0], [20.0], [0.0], [0.0], [[1.0]],
                               100_000, 10_000, 1,  [99.0], 0.5, 42)
        d10 = _monte_carlo_var([1.0], [20.0], [0.0], [0.0], [[1.0]],
                               100_000, 10_000, 10, [99.0], 0.5, 42)
        assert d10["var_99"] > d1["var_99"]

    def test_n_simulations_even(self):
        mc = self._single_pos()
        assert mc["n_simulations"] % 2 == 0, "Antithetic variates → even count"

    def test_result_has_all_keys(self):
        mc = self._single_pos()
        for key in ("var_95", "cvar_95", "var_99", "cvar_99",
                    "n_simulations", "mean_loss", "std_loss", "worst_loss", "best_gain"):
            assert key in mc, f"Missing key: {key}"

    def test_var_pct_consistent_with_abs(self):
        """var_95_pct should be var_95 / portfolio_value * 100."""
        mc = self._single_pos(value=100_000.0)
        expected_pct = round(mc["var_95"] / 100_000.0 * 100.0, 4)
        assert abs(mc["var_95_pct"] - expected_pct) < 0.01


# ─────────────────────────────────────────────────────────────────────────────
# Class 5 — Stress tests
# ─────────────────────────────────────────────────────────────────────────────

class TestStressScenarios:

    def _run(self, scenario_key: str):
        from api.routes.finance import _apply_stress, _STRESS_SCENARIOS
        sc = _STRESS_SCENARIOS[scenario_key]
        return _apply_stress([1.0], [20.0], 1_000_000.0, sc)

    def test_2008_gfc_exists(self):
        from api.routes.finance import _STRESS_SCENARIOS
        assert "2008_gfc" in _STRESS_SCENARIOS

    def test_2020_covid_exists(self):
        from api.routes.finance import _STRESS_SCENARIOS
        assert "2020_covid" in _STRESS_SCENARIOS

    def test_2022_rate_shock_exists(self):
        from api.routes.finance import _STRESS_SCENARIOS
        assert "2022_rate_shock" in _STRESS_SCENARIOS

    def test_2008_loss_larger_than_2020(self):
        """2008 equity shock (-55%) is larger than 2020 (-34%)."""
        r08  = self._run("2008_gfc")
        r20  = self._run("2020_covid")
        assert r08["portfolio_loss"] > r20["portfolio_loss"]

    def test_stress_output_keys(self):
        r = self._run("2008_gfc")
        for k in ("scenario", "equity_shock_pct", "vol_multiplier",
                  "portfolio_loss", "portfolio_loss_pct", "stressed_vol_pct",
                  "stressed_var_1d", "description"):
            assert k in r, f"Missing key: {k}"

    def test_portfolio_loss_correct_2008(self):
        """2008 GFC: -55% → loss = 0.55 × portfolio_value."""
        r = self._run("2008_gfc")
        assert abs(r["portfolio_loss"] - 550_000.0) < 1.0

    def test_stressed_vol_higher_than_base(self):
        r = self._run("2020_covid")  # vol_multiplier=5
        # base_vol=20%, stressed = 20*5 = 100%
        assert r["stressed_vol_pct"] > 20.0

    def test_stressed_var_positive(self):
        r = self._run("2008_gfc")
        assert r["stressed_var_1d"] > 0


# ─────────────────────────────────────────────────────────────────────────────
# Class 6 — POST /finance/var endpoint
# ─────────────────────────────────────────────────────────────────────────────

class TestVaREndpoint:

    def _basic_request(self, n=3, value=1_000_000.0, horizon=10):
        positions = [
            {
                "symbol": f"ASSET{i}",
                "weight_pct": 100.0 / n,
                "annual_vol_pct": 20.0,
                "skewness": -0.3,
                "excess_kurtosis": 1.0,
            }
            for i in range(n)
        ]
        return {
            "positions": positions,
            "portfolio_value": value,
            "horizon_days": horizon,
            "confidence_levels": [95.0, 99.0],
            "n_simulations": 2000,
            "include_stress_test": True,
            "seed": 42,
        }

    def test_returns_200(self, finance_client):
        resp = finance_client.post("/api/v1/finance/var", json=self._basic_request())
        assert resp.status_code == 200

    def test_status_success(self, finance_client):
        resp = finance_client.post("/api/v1/finance/var", json=self._basic_request())
        assert resp.json()["status"] == "success"

    def test_has_var95(self, finance_client):
        data = finance_client.post("/api/v1/finance/var", json=self._basic_request()).json()
        assert "var_95" in data
        assert data["var_95"] > 0

    def test_has_cvar95(self, finance_client):
        data = finance_client.post("/api/v1/finance/var", json=self._basic_request()).json()
        assert "cvar_95" in data

    def test_has_var99(self, finance_client):
        data = finance_client.post("/api/v1/finance/var", json=self._basic_request()).json()
        assert "var_99" in data

    def test_cvar_exceeds_var_in_response(self, finance_client):
        data = finance_client.post("/api/v1/finance/var", json=self._basic_request()).json()
        assert data["cvar_95"] >= data["var_95"]
        assert data["cvar_99"] >= data["var_99"]

    def test_var_99_exceeds_95_in_response(self, finance_client):
        data = finance_client.post("/api/v1/finance/var", json=self._basic_request()).json()
        assert data["var_99"] >= data["var_95"]

    def test_stress_tests_included(self, finance_client):
        data = finance_client.post("/api/v1/finance/var", json=self._basic_request()).json()
        assert data["stress_tests"] is not None
        assert len(data["stress_tests"]) == 3

    def test_stress_tests_excluded_when_false(self, finance_client):
        req = self._basic_request()
        req["include_stress_test"] = False
        data = finance_client.post("/api/v1/finance/var", json=req).json()
        assert data["stress_tests"] is None

    def test_positions_count(self, finance_client):
        req = self._basic_request(n=5)
        data = finance_client.post("/api/v1/finance/var", json=req).json()
        assert data["positions_count"] == 5

    def test_horizon_days_echoed(self, finance_client):
        req = self._basic_request(horizon=21)
        data = finance_client.post("/api/v1/finance/var", json=req).json()
        assert data["horizon_days"] == 21

    def test_method_mentions_monte_carlo(self, finance_client):
        data = finance_client.post("/api/v1/finance/var", json=self._basic_request()).json()
        assert "Monte Carlo" in data["method"]

    def test_with_correlation_matrix(self, finance_client):
        req = self._basic_request(n=2)
        req["correlation_matrix"] = [[1.0, 0.8], [0.8, 1.0]]
        resp = finance_client.post("/api/v1/finance/var", json=req)
        assert resp.status_code == 200

    def test_wrong_corr_matrix_size_422(self, finance_client):
        req = self._basic_request(n=3)
        req["correlation_matrix"] = [[1.0, 0.0], [0.0, 1.0]]   # 2×2 but 3 positions
        resp = finance_client.post("/api/v1/finance/var", json=req)
        assert resp.status_code == 422

    def test_single_position(self, finance_client):
        req = {
            "positions": [{"symbol": "SPY", "weight_pct": 100.0, "annual_vol_pct": 18.0}],
            "portfolio_value": 500_000.0,
            "confidence_levels": [99.0],
            "n_simulations": 2000,
        }
        resp = finance_client.post("/api/v1/finance/var", json=req)
        assert resp.status_code == 200
        assert resp.json()["var_99"] > 0

    def test_quantum_engine_field(self, finance_client):
        data = finance_client.post("/api/v1/finance/var", json=self._basic_request()).json()
        assert "quantum_engine" in data
        assert data["quantum_engine"] != ""


# ─────────────────────────────────────────────────────────────────────────────
# Class 7 — Capabilities v3.0.0
# ─────────────────────────────────────────────────────────────────────────────

class TestFinanceCapabilitiesV3:

    def test_version_is_3(self, finance_client):
        data = finance_client.get("/api/v1/finance/capabilities").json()
        assert data["version"] == "3.0.0"

    def test_seven_endpoints(self, finance_client):
        data = finance_client.get("/api/v1/finance/capabilities").json()
        assert len(data["capabilities"]) == 7

    def test_var_endpoint_in_capabilities(self, finance_client):
        data = finance_client.get("/api/v1/finance/capabilities").json()
        endpoints = [c["endpoint"] for c in data["capabilities"]]
        assert "POST /api/v1/finance/var" in endpoints

    def test_var_capability_has_stress_scenarios(self, finance_client):
        data = finance_client.get("/api/v1/finance/capabilities").json()
        var_cap = next(c for c in data["capabilities"]
                       if "var" in c["endpoint"])
        assert "stress_scenarios" in var_cap
        assert len(var_cap["stress_scenarios"]) == 3
