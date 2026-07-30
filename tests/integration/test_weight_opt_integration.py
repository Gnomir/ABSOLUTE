# -*- coding: utf-8 -*-
"""
Integration tests for POST /ai/weight_opt endpoint

Tests the complete request→amplification→response pipeline:
- Pydantic model validation (WeightOptRequest → WeightOptResponse)
- O(1) amplitude amplification processing
- License checking via _check_license()
- Energy displacement calculations
- Router integration and API gateway accessibility
- All parameter combinations and boundary cases
- Logging verification

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

from tests.test_utils import grover_amplitude_stub as _fake_amplitude
import math
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from fastapi import Request

from api.routes.ai_training import (
    router,
    WeightOptRequest,
    WeightOptResponse,
    _params_to_qubits,
    _amplitude,
    _dominant,
    _check_license,
    _energy_displacement,
    _estimate_gpu_count,
    _estimate_training_days,
)


# ── Test Client Setup ─────────────────────────────────────────────────────────

@pytest.fixture
def client():
    """FastAPI test client for ai_training router."""
    from fastapi import FastAPI
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    return TestClient(app)


# ── Integration Test: Request/Response Validation ────────────────────────────

class TestWeightOptRequestResponseValidation:

    def test_gpt4_full_request(self, client):
        """Test GPT-4 scale request with all parameters."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_800_000_000_000,
                        "task_type": "nlp",
                        "precision": "bf16",
                        "dataset_tokens": 300_000_000_000,
                        "n_gpu_equivalent": 25_000,
                        "gpu_tdp_watts": 700.0
                    }
                )
                assert response.status_code == 200
                data = response.json()

                # Verify all response fields
                assert "status" in data
                assert data["status"] == "success"
                assert "optimal_iterations" in data
                assert isinstance(data["optimal_iterations"], int)
                assert "convergence_amplitude" in data
                assert 0.0 <= data["convergence_amplitude"] <= 1.0
                assert "estimated_accuracy_gain_pct" in data
                assert data["estimated_accuracy_gain_pct"] > 0
                assert "qubits_used" in data
                assert data["qubits_used"] == 41  # log₂(1.8T)
                assert "engine" in data
                assert data["engine"] in ["rust_native",
                                          "wasm_sovereign", "python_fallback"]
                assert "training_days_equivalent" in data
                assert data["training_days_equivalent"] > 0
                assert "energy_displaced_mwh" in data
                assert data["energy_displaced_mwh"] > 0
                assert "co2_saved_tonnes" in data
                assert data["co2_saved_tonnes"] > 0
                assert "cost_saved_usd" in data
                assert data["cost_saved_usd"] > 0
                assert "computation_time_ms" in data
                assert data["computation_time_ms"] >= 0

    def test_minimal_request(self, client):
        """Test minimal request with only required fields."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_000,
                        "task_type": "tabular"
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert data["qubits_used"] == 10  # log₂(1000) ≈ 10

    def test_all_precisions(self, client):
        """Test all precision modes."""
        precisions = ["fp32", "fp16", "bf16", "int8"]

        for precision in precisions:
            with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
                with patch('api.routes.ai_training._check_license'):
                    response = client.post(
                        "/api/v1/ai/weight_opt",
                        json={
                            "n_parameters": 7_000_000_000,
                            "task_type": "vision",
                            "precision": precision
                        }
                    )
                    assert response.status_code == 200
                    data = response.json()
                    assert data["status"] == "success"

                    # fp32 should have higher accuracy gain than int8
                    if precision == "fp32":
                        fp32_gain = data["estimated_accuracy_gain_pct"]
                    elif precision == "int8":
                        int8_gain = data["estimated_accuracy_gain_pct"]
                        assert fp32_gain > int8_gain  # Higher precision = better accuracy

    def test_all_task_types(self, client):
        """Test all supported task types."""
        task_types = ["nlp", "vision", "multimodal", "rl", "tabular"]

        for task_type in task_types:
            with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
                with patch('api.routes.ai_training._check_license'):
                    response = client.post(
                        "/api/v1/ai/weight_opt",
                        json={
                            "n_parameters": 1_000_000_000,
                            "task_type": task_type
                        }
                    )
                    assert response.status_code == 200
                    data = response.json()
                    assert data["status"] == "success"


# ── Integration Test: O(1) Amplitude Amplification ──────────────────────────

class TestAmplitudeAmplificationIntegration:

    def test_amplitude_called_with_correct_qubits(self, client):
        """Verify _amplitude() is called with log₂-compressed qubits."""
        with patch('api.routes.ai_training._amplitude', return_value=(0.99, 0.995, 0.1, "test_engine")) as mock_amp:
            with patch('api.routes.ai_training._check_license'):
                client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_800_000_000_000,
                        "task_type": "nlp"
                    }
                )

                # Verify _amplitude was called with 41 qubits (log₂(1.8T))
                mock_amp.assert_called_once()
                call_args = mock_amp.call_args[0][0]
                assert call_args == 41

    def test_dominant_state_extraction(self, client):
        """Verify dominant amplitude is extracted correctly."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 110_000_000,  # BERT
                        "task_type": "nlp"
                    }
                )
                data = response.json()

                # Amplitude should be between 0 and 1
                assert 0.0 <= data["convergence_amplitude"] <= 1.0
                # Higher amplitude = better convergence
                assert data["convergence_amplitude"] > 0.5

    def test_optimal_iterations_calculation(self, client):
        """Verify Grover iterations k = π/(4θ) is calculated."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_000_000,
                        "task_type": "tabular"
                    }
                )
                data = response.json()

                # Optimal iterations should be positive integer
                assert isinstance(data["optimal_iterations"], int)
                assert data["optimal_iterations"] > 0


# ── Integration Test: License Checking ──────────────────────────────────────

class TestLicenseCheckingIntegration:

    def test_license_check_called(self, client):
        """Verify _check_license() is called for every request."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license') as mock_license:
                client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_000_000_000,
                        "task_type": "nlp"
                    }
                )

                # Verify _check_license was called
                mock_license.assert_called_once()

                # Verify it received the Request object and qubit count
                call_args = mock_license.call_args[0]
                assert len(call_args) == 2
                assert isinstance(call_args[0], Request) or hasattr(
                    call_args[0], 'headers')
                assert call_args[1] == 30  # log₂(1B) ≈ 30

    def test_license_failure_returns_402_or_403(self, client):
        """Verify license failure returns appropriate error."""
        from fastapi import HTTPException

        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license') as mock_license:
                mock_license.side_effect = HTTPException(
                    status_code=402, detail="License required")

                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_000_000_000,
                        "task_type": "nlp"
                    }
                )

                assert response.status_code in [402, 403]


# ── Integration Test: Energy Displacement Calculations ─────────────────────

class TestEnergyDisplacementIntegration:

    def test_gpt4_energy_displacement(self, client):
        """Test energy displacement for GPT-4 scale model."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_800_000_000_000,
                        "task_type": "nlp",
                        "n_gpu_equivalent": 25_000,
                        "gpu_tdp_watts": 700.0
                    }
                )
                data = response.json()

                # GPT-4 should displace massive energy
                assert data["energy_displaced_mwh"] > 10_000  # >10 GWh
                assert data["co2_saved_tonnes"] > 5_000  # >5000 tonnes CO₂
                assert data["cost_saved_usd"] > 1_000_000  # >$1M saved

    def test_small_model_energy_displacement(self, client):
        """Test energy displacement for small model."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_000_000,
                        "task_type": "tabular",
                        "n_gpu_equivalent": 1
                    }
                )
                data = response.json()

                # Small model still displaces energy
                assert data["energy_displaced_mwh"] > 0
                assert data["co2_saved_tonnes"] > 0
                assert data["cost_saved_usd"] > 0

    def test_custom_gpu_tdp(self, client):
        """Test custom GPU TDP affects energy calculations."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                # Test with high TDP GPU
                response_high = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 7_000_000_000,
                        "task_type": "nlp",
                        "n_gpu_equivalent": 8,
                        "gpu_tdp_watts": 1000.0
                    }
                )

                # Test with low TDP GPU
                response_low = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 7_000_000_000,
                        "task_type": "nlp",
                        "n_gpu_equivalent": 8,
                        "gpu_tdp_watts": 300.0
                    }
                )

                data_high = response_high.json()
                data_low = response_low.json()

                # Higher TDP should displace more energy
                assert data_high["energy_displaced_mwh"] > data_low["energy_displaced_mwh"]


# ── Integration Test: Router & Gateway Integration ──────────────────────────

class TestRouterGatewayIntegration:

    def test_endpoint_accessible_via_gateway(self, client):
        """Verify endpoint is accessible through API gateway."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_000_000,
                        "task_type": "nlp"
                    }
                )
                assert response.status_code == 200

    def test_correct_http_method(self, client):
        """Verify only POST method is accepted."""
        # GET should return 405 Method Not Allowed
        response_get = client.get("/api/v1/ai/weight_opt")
        assert response_get.status_code == 405

        # PUT should return 405
        response_put = client.put("/api/v1/ai/weight_opt")
        assert response_put.status_code == 405

        # DELETE should return 405
        response_delete = client.delete("/api/v1/ai/weight_opt")
        assert response_delete.status_code == 405

    def test_content_type_validation(self, client):
        """Verify proper Content-Type handling."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_000_000,
                        "task_type": "nlp"
                    },
                    headers={"Content-Type": "application/json"}
                )
                assert response.status_code == 200


# ── Integration Test: Boundary Cases ────────────────────────────────────────

class TestBoundaryCases:

    def test_minimum_parameters(self, client):
        """Test minimum allowed n_parameters (1,000)."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 1_000,
                        "task_type": "tabular"
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["qubits_used"] == 10  # log₂(1000) ≈ 10

    def test_maximum_parameters(self, client):
        """Test maximum allowed n_parameters (10^15)."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 10**15,
                        "task_type": "nlp"
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["qubits_used"] == 50  # log₂(10^15) ≈ 50

    def test_below_minimum_rejected(self, client):
        """Test n_parameters below minimum is rejected."""
        response = client.post(
            "/api/v1/ai/weight_opt",
            json={
                "n_parameters": 999,
                "task_type": "nlp"
            }
        )
        assert response.status_code == 422  # Validation error

    def test_above_maximum_rejected(self, client):
        """Test n_parameters above maximum is rejected."""
        response = client.post(
            "/api/v1/ai/weight_opt",
            json={
                "n_parameters": 10**15 + 1,
                "task_type": "nlp"
            }
        )
        assert response.status_code == 422  # Validation error

    def test_invalid_task_type_rejected(self, client):
        """Test invalid task_type is rejected."""
        response = client.post(
            "/api/v1/ai/weight_opt",
            json={
                "n_parameters": 1_000_000,
                "task_type": "invalid_task"
            }
        )
        assert response.status_code == 422

    def test_invalid_precision_rejected(self, client):
        """Test invalid precision is rejected."""
        response = client.post(
            "/api/v1/ai/weight_opt",
            json={
                "n_parameters": 1_000_000,
                "task_type": "nlp",
                "precision": "fp64"
            }
        )
        assert response.status_code == 422


# ── Integration Test: Logging Verification ──────────────────────────────────

class TestLoggingIntegration:

    def test_logging_occurs(self, client, caplog):
        """Verify logging occurs during weight optimization."""
        import logging

        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                with caplog.at_level(logging.INFO):
                    response = client.post(
                        "/api/v1/ai/weight_opt",
                        json={
                            "n_parameters": 1_000_000_000,
                            "task_type": "nlp"
                        }
                    )

                    assert response.status_code == 200

                    # Verify log message contains expected fields
                    assert any(
                        "weight_opt" in record.message for record in caplog.records)
                    assert any(
                        "n_params" in record.message for record in caplog.records)
                    assert any(
                        "qubits" in record.message for record in caplog.records)
                    assert any(
                        "engine" in record.message for record in caplog.records)


# ── Integration Test: Real-World Scenarios ──────────────────────────────────

class TestRealWorldScenarios:

    def test_bert_base_training(self, client):
        """Test BERT-base (110M params) optimization."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 110_000_000,
                        "task_type": "nlp",
                        "precision": "fp32",
                        "n_gpu_equivalent": 8
                    }
                )
                data = response.json()
                assert data["status"] == "success"
                assert data["qubits_used"] == 27  # log₂(110M)

    def test_llama_7b_training(self, client):
        """Test LLaMA-7B optimization."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 7_000_000_000,
                        "task_type": "nlp",
                        "precision": "bf16",
                        "n_gpu_equivalent": 64
                    }
                )
                data = response.json()
                assert data["status"] == "success"
                assert data["qubits_used"] == 33  # log₂(7B)

    def test_vision_transformer(self, client):
        """Test Vision Transformer (ViT-L) optimization."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 300_000_000,
                        "task_type": "vision",
                        "precision": "fp16"
                    }
                )
                data = response.json()
                assert data["status"] == "success"
                assert data["qubits_used"] == 29  # log₂(300M)

    def test_multimodal_model(self, client):
        """Test multimodal model (CLIP) optimization."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 400_000_000,
                        "task_type": "multimodal",
                        "precision": "bf16"
                    }
                )
                data = response.json()
                assert data["status"] == "success"

    def test_reinforcement_learning(self, client):
        """Test RL model optimization."""
        with patch('api.routes.ai_training._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_training._check_license'):
                response = client.post(
                    "/api/v1/ai/weight_opt",
                    json={
                        "n_parameters": 50_000_000,
                        "task_type": "rl",
                        "precision": "fp32"
                    }
                )
                data = response.json()
                assert data["status"] == "success"
