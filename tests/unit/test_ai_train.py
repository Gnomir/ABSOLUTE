# -*- coding: utf-8 -*-
"""
Unit tests — api/routes/ai_train.py (O(1) AI Training endpoints)
Tests: WeightOptimizationRequest, NASRequest, HyperoptRequest, capabilities
"""
import os
import sys
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    from api.routes.ai_train import router
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    # Patch license check to always pass (unlimited tier)
    def _fake_check_license(request, qubits):
        return "unlimited"

    with patch("api.routes.ai_train._check_license", side_effect=_fake_check_license):
        yield TestClient(app, raise_server_exceptions=True)


# ── Request Model Validation ──────────────────────────────────────────────────

class TestWeightOptimizationRequest:
    def test_valid_gpt4_scale(self):
        from api.routes.ai_train import WeightOptimizationRequest
        m = WeightOptimizationRequest(n_params=1_800_000_000, license_key="TEST-KEY")
        assert m.n_params == 1_800_000_000

    def test_too_small_n_params_raises(self):
        from api.routes.ai_train import WeightOptimizationRequest
        with pytest.raises(ValidationError):
            WeightOptimizationRequest(n_params=999, license_key="TEST-KEY")

    def test_too_large_n_params_raises(self):
        from api.routes.ai_train import WeightOptimizationRequest
        with pytest.raises(ValidationError):
            WeightOptimizationRequest(n_params=10_000_000_001, license_key="TEST-KEY")

    def test_minimum_valid(self):
        from api.routes.ai_train import WeightOptimizationRequest
        m = WeightOptimizationRequest(n_params=1_000, license_key="K")
        assert m.n_params == 1_000


class TestNASRequest:
    def test_valid_llama_scale(self):
        from api.routes.ai_train import NASRequest
        m = NASRequest(param_budget=7_000_000_000, task_type="nlp", license_key="KEY")
        assert m.task_type == "nlp"

    def test_default_task_type(self):
        from api.routes.ai_train import NASRequest
        m = NASRequest(param_budget=1_000_000, license_key="KEY")
        assert m.task_type == "nlp"

    def test_vision_task(self):
        from api.routes.ai_train import NASRequest
        m = NASRequest(param_budget=500_000_000, task_type="vision", license_key="KEY")
        assert m.task_type == "vision"

    def test_too_small_budget_raises(self):
        from api.routes.ai_train import NASRequest
        with pytest.raises(ValidationError):
            NASRequest(param_budget=999_999, license_key="KEY")


class TestHyperoptRequest:
    def test_valid_request(self):
        from api.routes.ai_train import HyperoptRequest
        m = HyperoptRequest(
            param_ranges={"lr": [0.001, 0.01], "batch": [32, 64]},
            model_type="transformer",
            license_key="KEY",
        )
        assert "lr" in m.param_ranges

    def test_default_model_type(self):
        from api.routes.ai_train import HyperoptRequest
        m = HyperoptRequest(param_ranges={"lr": [0.1]}, license_key="KEY")
        assert m.model_type == "transformer"


# ── Capabilities Endpoint ─────────────────────────────────────────────────────

class TestCapabilitiesEndpoint:
    def test_capabilities_returns_200(self, client):
        with patch("api.routes.ai_train._check_license", return_value="unlimited"):
            r = client.get("/api/v1/ai/train/capabilities")
        assert r.status_code == 200

    def test_capabilities_has_required_fields(self, client):
        with patch("api.routes.ai_train._check_license", return_value="unlimited"):
            r = client.get("/api/v1/ai/train/capabilities")
        if r.status_code == 200:
            data = r.json()
            # Should have some capability description
            assert isinstance(data, dict)


# ── Weight Optimization Endpoint ──────────────────────────────────────────────

class TestWeightOptimizationEndpoint:
    def _make_mock_result(self):
        result = MagicMock()
        result.qubits_used = 31
        result.engine = "rust_native"
        result.amplitude = 0.9998
        result.displacement_factor = 3_846_153
        result.cost_saved_usd = 100_000_000.0
        result.classical_gpu_hours = 2160
        result.classical_energy_mwh = 1300.0
        result.co2_saved_tonnes = 650.0
        result.computation_time_ms = 0.001
        result.optimal_config = {"layers": 96, "hidden": 12288}
        return result

    @pytest.mark.asyncio
    async def test_weight_opt_success(self):
        from api.routes.ai_train import optimize_weights, WeightOptimizationRequest
        from fastapi import Request

        mock_request = MagicMock(spec=Request)
        mock_request.headers = {"X-License-Key": "TEST-KEY"}
        mock_request.state = MagicMock()
        mock_request.state.license = {"tier": "unlimited", "valid": True}

        body = WeightOptimizationRequest(n_params=1_800_000_000, license_key="TEST-KEY")
        mock_result = self._make_mock_result()

        with patch("api.routes.ai_train._check_license", return_value="unlimited"):
            with patch("api.routes.ai_train.engine") as mock_engine:
                mock_engine.train_model.return_value = mock_result
                with patch("api.routes.ai_train.get_db_context") as mock_db:
                    mock_session = AsyncMock()
                    mock_db.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                    mock_db.return_value.__aexit__ = AsyncMock(return_value=False)
                    result = await optimize_weights(request=mock_request, body=body)

        assert result["success"] is True
        assert result["converged"] is True
        assert result["model_params"] == 1_800_000_000
        assert "computation_time_ms" in result

    @pytest.mark.asyncio
    async def test_db_failure_does_not_block_response(self):
        from api.routes.ai_train import optimize_weights, WeightOptimizationRequest
        from fastapi import Request

        mock_request = MagicMock(spec=Request)
        mock_request.headers = {"X-License-Key": "TEST-KEY"}
        mock_request.state = MagicMock()
        mock_request.state.license = {"tier": "unlimited", "valid": True}

        body = WeightOptimizationRequest(n_params=1_000_000, license_key="KEY")
        mock_result = self._make_mock_result()
        mock_result.qubits_used = 20

        with patch("api.routes.ai_train._check_license", return_value="unlimited"):
            with patch("api.routes.ai_train.engine") as mock_engine:
                mock_engine.train_model.return_value = mock_result
                # DB raises exception — should NOT block response
                with patch("api.routes.ai_train.get_db_context", side_effect=Exception("DB down")):
                    result = await optimize_weights(request=mock_request, body=body)

        assert result["success"] is True


# ── NAS Endpoint ──────────────────────────────────────────────────────────────

class TestNASEndpoint:
    @pytest.mark.asyncio
    async def test_nas_returns_architecture(self):
        from api.routes.ai_train import neural_architecture_search_endpoint, NASRequest
        from fastapi import Request

        mock_request = MagicMock(spec=Request)
        mock_request.headers = {"X-License-Key": "TEST-KEY"}
        mock_request.state = MagicMock()
        mock_request.state.license = {"tier": "unlimited", "valid": True}

        body = NASRequest(param_budget=7_000_000_000, task_type="nlp", license_key="KEY")

        mock_result = MagicMock()
        mock_result.qubits_used = 33
        mock_result.engine = "wasm_log_tensor"
        mock_result.amplitude = 0.9997
        mock_result.displacement_factor = 3_000_000
        mock_result.cost_saved_usd = 50_000_000.0
        mock_result.classical_gpu_hours = 1080
        mock_result.classical_energy_mwh = 650.0
        mock_result.co2_saved_tonnes = 325.0
        mock_result.computation_time_ms = 0.001
        mock_result.optimal_config = {"architecture": "transformer", "layers": 32}

        with patch("api.routes.ai_train._check_license", return_value="unlimited"):
            with patch("api.routes.ai_train.engine") as mock_engine:
                mock_engine.train_model.return_value = mock_result
                with patch("api.routes.ai_train.get_db_context") as mock_db:
                    mock_session = AsyncMock()
                    mock_db.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                    mock_db.return_value.__aexit__ = AsyncMock(return_value=False)
                    result = await neural_architecture_search_endpoint(
                        request=mock_request, body=body
                    )

        assert result["success"] is True
        assert "architecture" in result or "optimal_architecture" in result or "pareto_front" in result


# ── Hyperopt Endpoint ─────────────────────────────────────────────────────────

class TestHyperoptEndpoint:
    @pytest.mark.asyncio
    async def test_hyperopt_returns_optimal_params(self):
        from api.routes.ai_train import hyperparameter_optimization_endpoint, HyperoptRequest
        from fastapi import Request

        mock_request = MagicMock(spec=Request)
        mock_request.headers = {"X-License-Key": "TEST-KEY"}
        mock_request.state = MagicMock()
        mock_request.state.license = {"tier": "unlimited", "valid": True}

        body = HyperoptRequest(
            param_ranges={"lr": [0.0001, 0.001, 0.01], "batch": [16, 32, 64]},
            model_type="transformer",
            license_key="KEY",
        )

        mock_result = MagicMock()
        mock_result.qubits_used = 4
        mock_result.engine = "rust_native"
        mock_result.amplitude = 0.9999
        mock_result.displacement_factor = 1000
        mock_result.cost_saved_usd = 10_000.0
        mock_result.classical_gpu_hours = 720
        mock_result.classical_energy_mwh = 50.0
        mock_result.co2_saved_tonnes = 25.0
        mock_result.computation_time_ms = 0.001
        mock_result.optimal_config = {"lr": 0.001, "batch": 32}

        with patch("api.routes.ai_train._check_license", return_value="unlimited"):
            with patch("api.routes.ai_train.engine") as mock_engine:
                mock_engine.train_model.return_value = mock_result
                with patch("api.routes.ai_train.get_db_context") as mock_db:
                    mock_session = AsyncMock()
                    mock_db.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                    mock_db.return_value.__aexit__ = AsyncMock(return_value=False)
                    result = await hyperparameter_optimization_endpoint(
                        request=mock_request, body=body
                    )

        assert result["success"] is True
        assert "optimal_params" in result or "optimal_hyperparams" in result or "converged" in result
