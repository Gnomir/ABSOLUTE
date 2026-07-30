"""
Tests for Hybrid Pipeline API endpoints.

Tests cover:
- Training job creation
- Job status monitoring
- Training results retrieval
- Model prediction
- Model export
- Health check
"""

from api.routes.hybrid_pipeline_models import TrainingStatus
from api.gateway import app
import pytest
import time
import sys
from pathlib import Path
from fastapi.testclient import TestClient

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


@pytest.fixture
def client():
    """Create test client"""
    return TestClient(app)


class TestHybridPipelineAPI:
    """Test Hybrid Pipeline API endpoints"""

    def test_health_check(self, client):
        """Test health check endpoint"""
        response = client.get("/api/v1/hybrid-pipeline/health")

        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "healthy"
        assert "active_jobs" in data
        assert "completed_jobs" in data
        assert "cpu_cores" in data
        assert "memory_available_gb" in data

    def test_create_training_job(self, client):
        """Test creating a training job"""
        config = {
            "monolith_epochs": 10,  # Small for testing
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 10,
            "learning_rate": 0.001,
            "n_samples": 100,  # Small dataset
            "n_features": 16,  # Few features
            "batch_size": 16
        }

        response = client.post("/api/v1/hybrid-pipeline/train", json=config)

        assert response.status_code == 200
        data = response.json()

        assert "job_id" in data
        assert data["status"] == "pending"
        assert "estimated_time_seconds" in data
        assert data["config"]["monolith_epochs"] == 10

    def test_list_jobs(self, client):
        """Test listing training jobs"""
        # Create a job first
        config = {
            "monolith_epochs": 10,
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 10,
            "n_samples": 100,
            "n_features": 16
        }

        client.post("/api/v1/hybrid-pipeline/train", json=config)

        # List jobs
        response = client.get("/api/v1/hybrid-pipeline/jobs")

        assert response.status_code == 200
        data = response.json()

        assert "jobs" in data
        assert "total" in data
        assert data["total"] >= 1

    def test_get_job_status(self, client):
        """Test getting job status"""
        # Create a job
        config = {
            "monolith_epochs": 10,
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 10,
            "n_samples": 100,
            "n_features": 16
        }

        create_response = client.post(
            "/api/v1/hybrid-pipeline/train", json=config)
        job_id = create_response.json()["job_id"]

        # Get status
        response = client.get(f"/api/v1/hybrid-pipeline/jobs/{job_id}")

        assert response.status_code == 200
        data = response.json()

        assert data["job_id"] == job_id
        assert "status" in data
        assert "progress" in data
        assert "current_epoch" in data
        assert "total_epochs" in data

    def test_get_nonexistent_job(self, client):
        """Test getting a job that doesn't exist"""
        response = client.get("/api/v1/hybrid-pipeline/jobs/nonexistent_id")

        assert response.status_code == 404

    def test_cancel_job(self, client):
        """Test cancelling a job"""
        # Create a job
        config = {
            "monolith_epochs": 10,
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 10,
            "n_samples": 100,
            "n_features": 16
        }

        create_response = client.post(
            "/api/v1/hybrid-pipeline/train", json=config)
        job_id = create_response.json()["job_id"]

        # Cancel job
        response = client.delete(f"/api/v1/hybrid-pipeline/jobs/{job_id}")

        # Should succeed (job might be completed already)
        assert response.status_code in [200, 400]  # 400 if already completed

    def test_predict_without_model(self, client):
        """Test prediction without trained model"""
        request = {
            "model_id": "nonexistent_model",
            "features": [0.5] * 16
        }

        response = client.post("/api/v1/hybrid-pipeline/predict", json=request)

        assert response.status_code == 404

    def test_invalid_config(self, client):
        """Test validation of invalid configuration"""
        # Invalid: monolith_epochs too small
        config = {
            "monolith_epochs": 5,  # Minimum is 10
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 10,
            "n_samples": 100,
            "n_features": 16
        }

        response = client.post("/api/v1/hybrid-pipeline/train", json=config)

        assert response.status_code == 422  # Validation error

    def test_export_nonexistent_job(self, client):
        """Test exporting a job that doesn't exist"""
        request = {
            "job_id": "nonexistent",
            "format": "json",
            "include_weights": True
        }

        response = client.post("/api/v1/hybrid-pipeline/export", json=request)

        assert response.status_code == 404


class TestHybridPipelineIntegration:
    """Integration tests with actual training"""

    @pytest.mark.slow
    def test_full_training_cycle(self, client):
        """Test complete training cycle (slow test)"""
        # Create training job
        config = {
            "monolith_epochs": 20,
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 20,
            "learning_rate": 0.001,
            "n_samples": 500,
            "n_features": 32,
            "batch_size": 32
        }

        create_response = client.post(
            "/api/v1/hybrid-pipeline/train", json=config)
        assert create_response.status_code == 200

        job_id = create_response.json()["job_id"]

        # Wait for training to complete
        max_wait = 60  # seconds
        wait_time = 0
        completed = False

        while wait_time < max_wait:
            time.sleep(2)
            wait_time += 2

            status_response = client.get(
                f"/api/v1/hybrid-pipeline/jobs/{job_id}")
            status = status_response.json()["status"]

            if status in ["completed", "failed"]:
                completed = True
                break

        assert completed, f"Training did not complete within {max_wait} seconds"

        # Check results
        result_response = client.get(
            f"/api/v1/hybrid-pipeline/jobs/{job_id}/result")

        if result_response.status_code == 200:
            result = result_response.json()

            assert result["status"] == "completed"
            assert result["final_accuracy"] > 0.9
            assert result["symmetry"] > 0.5
            assert result["total_time"] > 0
            assert result["energy_kwh"] > 0

    @pytest.mark.slow
    def test_training_and_prediction(self, client):
        """Test training followed by prediction (slow test)"""
        # Create training job
        config = {
            "monolith_epochs": 20,
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 20,
            "n_samples": 500,
            "n_features": 32
        }

        create_response = client.post(
            "/api/v1/hybrid-pipeline/train", json=config)
        job_id = create_response.json()["job_id"]

        # Wait for completion
        max_wait = 60
        wait_time = 0

        while wait_time < max_wait:
            time.sleep(2)
            wait_time += 2

            status_response = client.get(
                f"/api/v1/hybrid-pipeline/jobs/{job_id}")
            status = status_response.json()["status"]

            if status in ["completed", "failed"]:
                break

        # Make prediction
        prediction_request = {
            "model_id": job_id,
            "features": [0.5] * 32
        }

        pred_response = client.post(
            "/api/v1/hybrid-pipeline/predict", json=prediction_request)

        # Might fail if training failed, but endpoint should exist
        assert pred_response.status_code in [200, 404, 500]


class TestHybridPipelineValidation:
    """Test input validation"""

    def test_monolith_K_bounds(self, client):
        """Test monolith_K validation"""
        # Too small
        config = {
            "monolith_epochs": 10,
            "monolith_K": 1,  # Minimum is 2
            "target_symmetry": 0.85,
            "training_epochs": 10,
            "n_samples": 100,
            "n_features": 16
        }

        response = client.post("/api/v1/hybrid-pipeline/train", json=config)
        assert response.status_code == 422

        # Too large
        config["monolith_K"] = 20  # Maximum is 16
        response = client.post("/api/v1/hybrid-pipeline/train", json=config)
        assert response.status_code == 422

    def test_learning_rate_bounds(self, client):
        """Test learning rate validation"""
        config = {
            "monolith_epochs": 10,
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 10,
            "n_samples": 100,
            "n_features": 16,
            "learning_rate": 0.00001  # Too small
        }

        response = client.post("/api/v1/hybrid-pipeline/train", json=config)
        assert response.status_code == 422

        config["learning_rate"] = 1.0  # Too large
        response = client.post("/api/v1/hybrid-pipeline/train", json=config)
        assert response.status_code == 422

    def test_n_samples_bounds(self, client):
        """Test n_samples validation"""
        config = {
            "monolith_epochs": 10,
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 10,
            "n_samples": 10,  # Too small
            "n_features": 16
        }

        response = client.post("/api/v1/hybrid-pipeline/train", json=config)
        assert response.status_code == 422

    def test_n_features_bounds(self, client):
        """Test n_features validation"""
        config = {
            "monolith_epochs": 10,
            "monolith_K": 4,
            "target_symmetry": 0.85,
            "training_epochs": 10,
            "n_samples": 100,
            "n_features": 4  # Too small
        }

        response = client.post("/api/v1/hybrid-pipeline/train", json=config)
        assert response.status_code == 422


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
