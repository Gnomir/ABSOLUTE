# -*- coding: utf-8 -*-
"""
Tests for api/routes/optimize.py

Covers:
- OptimizeRequest validation (engine type, qubit_count, locations NaN/Inf)
- OptimizeResponse model
- GET /optimize/engines — static list
- POST /optimize — license check (401/403), invalid engine (400),
  success for logistics / finance / general, result fields

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import math
import pytest
from unittest.mock import MagicMock, patch
from pydantic import ValidationError


# ── OptimizeRequest Validation ────────────────────────────────────────────────

class TestOptimizeRequestModel:
    def test_valid_logistics(self):
        from api.routes.optimize import OptimizeRequest
        m = OptimizeRequest(engine="logistics", qubit_count=500)
        assert m.engine == "logistics"

    def test_valid_finance(self):
        from api.routes.optimize import OptimizeRequest
        m = OptimizeRequest(engine="finance", qubit_count=1000)
        assert m.qubit_count == 1000

    def test_valid_general(self):
        from api.routes.optimize import OptimizeRequest
        m = OptimizeRequest(engine="general", qubit_count=100)
        assert m.engine == "general"

    def test_qubit_count_ge_1(self):
        from api.routes.optimize import OptimizeRequest
        with pytest.raises(ValidationError):
            OptimizeRequest(engine="general", qubit_count=0)

    def test_qubit_count_le_5_billion(self):
        from api.routes.optimize import OptimizeRequest
        with pytest.raises(ValidationError):
            OptimizeRequest(engine="general", qubit_count=5_000_000_001)

    def test_locations_none_ok(self):
        from api.routes.optimize import OptimizeRequest
        m = OptimizeRequest(engine="logistics",
                            qubit_count=100, locations=None)
        assert m.locations is None

    def test_valid_locations(self):
        from api.routes.optimize import OptimizeRequest
        m = OptimizeRequest(
            engine="logistics",
            qubit_count=100,
            locations=[[50.45, 30.52], [50.44, 30.51]],
        )
        assert len(m.locations) == 2

    def test_nan_in_locations_raises(self):
        from api.routes.optimize import OptimizeRequest
        with pytest.raises(ValidationError):
            OptimizeRequest(
                engine="logistics",
                qubit_count=100,
                locations=[[float("nan"), 30.52]],
            )

    def test_inf_in_locations_raises(self):
        from api.routes.optimize import OptimizeRequest
        with pytest.raises(ValidationError):
            OptimizeRequest(
                engine="logistics",
                qubit_count=100,
                locations=[[50.45, float("inf")]],
            )

    def test_negative_inf_in_locations_raises(self):
        from api.routes.optimize import OptimizeRequest
        with pytest.raises(ValidationError):
            OptimizeRequest(
                engine="logistics",
                qubit_count=100,
                locations=[[float("-inf"), 30.0]],
            )

    def test_constraints_optional(self):
        from api.routes.optimize import OptimizeRequest
        m = OptimizeRequest(engine="general", qubit_count=100)
        assert m.constraints is None


# ── OptimizeResponse Model ────────────────────────────────────────────────────

class TestOptimizeResponseModel:
    def test_valid(self):
        from api.routes.optimize import OptimizeResponse
        r = OptimizeResponse(
            status="success",
            engine="logistics",
            qubit_count=1000,
            result={"type": "logistics", "amplitude": 0.99},
            computation_time=0.0005,
            confidence=0.99,
        )
        assert r.status == "success"
        assert r.confidence == 0.99


# ── LICENSE_QUBIT_LIMITS ──────────────────────────────────────────────────────

class TestOptimizeLicenseLimits:
    def test_starter_limit(self):
        from api.routes.optimize import LICENSE_QUBIT_LIMITS
        assert LICENSE_QUBIT_LIMITS["starter"] == 20_000

    def test_all_tiers_present(self):
        from api.routes.optimize import LICENSE_QUBIT_LIMITS
        assert {"starter", "professional", "enterprise", "unlimited"}.issubset(
            set(LICENSE_QUBIT_LIMITS.keys())
        )


# ── GET /optimize/engines ─────────────────────────────────────────────────────

class TestListEngines:
    @pytest.mark.asyncio
    async def test_returns_three_engines(self):
        from api.routes.optimize import list_engines
        result = await list_engines()
        assert "engines" in result
        assert len(result["engines"]) == 3

    @pytest.mark.asyncio
    async def test_engine_names(self):
        from api.routes.optimize import list_engines
        result = await list_engines()
        names = {e["name"] for e in result["engines"]}
        assert names == {"logistics", "finance", "general"}

    @pytest.mark.asyncio
    async def test_each_engine_has_description(self):
        from api.routes.optimize import list_engines
        result = await list_engines()
        for eng in result["engines"]:
            assert "description" in eng
            assert "max_qubits" in eng

    @pytest.mark.asyncio
    async def test_max_qubits_positive(self):
        from api.routes.optimize import list_engines
        result = await list_engines()
        for eng in result["engines"]:
            assert eng["max_qubits"] > 0


# ── POST /optimize ────────────────────────────────────────────────────────────

class TestRunOptimization:
    def _make_request(self, tier="professional"):
        req = MagicMock()
        req.state.license = {"tier": tier}
        req.state.license_key = "TEST-LICENSE-KEY"
        return req

    @pytest.mark.asyncio
    async def test_missing_license_raises_401(self):
        from api.routes.optimize import run_optimization, OptimizeRequest
        from fastapi import HTTPException

        req = MagicMock()
        req.state.license = None
        body = OptimizeRequest(engine="general", qubit_count=100)

        with pytest.raises(HTTPException) as exc:
            await run_optimization(request=req, optimize_request=body)
        assert exc.value.status_code == 401

    @pytest.mark.asyncio
    async def test_qubit_over_tier_raises_403(self):
        from api.routes.optimize import run_optimization, OptimizeRequest
        from fastapi import HTTPException

        req = self._make_request(tier="starter")
        # starter limit = 20,000; qubit_count=20,001 exceeds it
        body = OptimizeRequest(engine="general", qubit_count=20_001)

        with pytest.raises(HTTPException) as exc:
            await run_optimization(request=req, optimize_request=body)
        assert exc.value.status_code == 403

    @pytest.mark.asyncio
    async def test_invalid_engine_raises_400(self):
        from api.routes.optimize import run_optimization, OptimizeRequest
        from fastapi import HTTPException

        req = self._make_request(tier="professional")
        body = OptimizeRequest(engine="quantum_xyz", qubit_count=100)

        with patch("api.routes.optimize._run_quantum_amplitude",
                   return_value=(0.9, 0.95, 0.31, "rust_native")):
            with pytest.raises(HTTPException) as exc:
                await run_optimization(request=req, optimize_request=body)
        assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_logistics_success(self):
        from api.routes.optimize import run_optimization, OptimizeRequest

        req = self._make_request(tier="professional")
        body = OptimizeRequest(engine="logistics", qubit_count=500)

        with patch("api.routes.optimize._run_quantum_amplitude",
                   return_value=(0.95, 0.97, 0.22, "rust_native")):
            result = await run_optimization(request=req, optimize_request=body)

        assert result.status == "success"
        assert result.engine == "logistics"
        assert "estimated_fuel_savings_pct" in result.result
        assert "route_quality_score" in result.result
        assert result.confidence >= 0.0

    @pytest.mark.asyncio
    async def test_finance_success(self):
        from api.routes.optimize import run_optimization, OptimizeRequest

        req = self._make_request(tier="professional")
        body = OptimizeRequest(engine="finance", qubit_count=500)

        with patch("api.routes.optimize._run_quantum_amplitude",
                   return_value=(0.88, 0.93, 0.36, "rust_native")):
            result = await run_optimization(request=req, optimize_request=body)

        assert result.status == "success"
        assert result.engine == "finance"
        assert "risk_reduction_pct" in result.result
        assert "sharpe_ratio_improvement" in result.result

    @pytest.mark.asyncio
    async def test_general_success(self):
        from api.routes.optimize import run_optimization, OptimizeRequest

        req = self._make_request(tier="professional")
        body = OptimizeRequest(engine="general", qubit_count=200)

        with patch("api.routes.optimize._run_quantum_amplitude",
                   return_value=(0.9, 0.95, 0.31, "rust_native")):
            result = await run_optimization(request=req, optimize_request=body)

        assert result.status == "success"
        assert result.engine == "general"
        assert "x_component" in result.result
        assert "y_component" in result.result

    @pytest.mark.asyncio
    async def test_computation_time_positive(self):
        from api.routes.optimize import run_optimization, OptimizeRequest

        req = self._make_request()
        body = OptimizeRequest(engine="general", qubit_count=100)

        with patch("api.routes.optimize._run_quantum_amplitude",
                   return_value=(0.9, 0.95, 0.31, "rust_native")):
            result = await run_optimization(request=req, optimize_request=body)

        assert result.computation_time >= 0

    @pytest.mark.asyncio
    async def test_confidence_capped_at_1(self):
        """confidence = min(prob, 1.0) — never exceeds 1."""
        from api.routes.optimize import run_optimization, OptimizeRequest

        req = self._make_request()
        body = OptimizeRequest(engine="general", qubit_count=100)

        with patch("api.routes.optimize._run_quantum_amplitude",
                   return_value=(2.0, 1.0, 0.0, "rust_native")):
            result = await run_optimization(request=req, optimize_request=body)

        assert result.confidence <= 1.0

    @pytest.mark.asyncio
    async def test_qubit_count_in_response(self):
        from api.routes.optimize import run_optimization, OptimizeRequest

        req = self._make_request(tier="unlimited")
        body = OptimizeRequest(engine="logistics", qubit_count=777)

        with patch("api.routes.optimize._run_quantum_amplitude",
                   return_value=(0.9, 0.95, 0.31, "rust_native")):
            result = await run_optimization(request=req, optimize_request=body)

        assert result.qubit_count == 777

    @pytest.mark.asyncio
    async def test_engine_exception_returns_500(self):
        from api.routes.optimize import run_optimization, OptimizeRequest
        from fastapi import HTTPException

        req = self._make_request()
        body = OptimizeRequest(engine="general", qubit_count=100)

        with patch("api.routes.optimize._run_quantum_amplitude",
                   side_effect=RuntimeError("engine crash")):
            with pytest.raises(HTTPException) as exc:
                await run_optimization(request=req, optimize_request=body)
        assert exc.value.status_code == 500

    @pytest.mark.asyncio
    async def test_result_contains_quantum_engine_label(self):
        from api.routes.optimize import run_optimization, OptimizeRequest

        req = self._make_request()
        body = OptimizeRequest(engine="logistics", qubit_count=500)

        with patch("api.routes.optimize._run_quantum_amplitude",
                   return_value=(0.9, 0.95, 0.31, "wasm_log_tensor")):
            result = await run_optimization(request=req, optimize_request=body)

        assert result.result["quantum_engine"] == "wasm_log_tensor"
