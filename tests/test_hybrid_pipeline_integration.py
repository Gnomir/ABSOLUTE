"""
Integration Tests for Hybrid Pipeline API with Authentication

Tests:
- JWT authentication requirements
- User isolation (users see only their jobs)
- Database integration
- End-to-end training workflow
- Error handling and validation

Author: Technical Director
Date: May 18, 2026
Target: 100% API Endpoint Coverage
"""

from api.middleware.jwt_auth import create_access_token
from api.db.models import User, HybridPipelineJob
from api.db.database import get_db, SessionLocal
from api.gateway import app
import pytest
import time
import uuid
import sys
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def db_session():
    """Create database session for testing"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def test_user(db_session):
    """Create test user"""
    user = User(
        email=f"test_{uuid.uuid4().hex[:8]}@example.com",
        password_hash="hashed_password_for_testing",
        role="user",
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


@pytest.fixture
def auth_token(test_user):
    """Create JWT token for test user"""
    token = create_access_token(
        data={"sub": test_user.email, "user_id": test_user.id}
    )
    return token


@pytest.fixture
def authenticated_client(auth_token):
    """Create authenticated test client"""
    client = TestClient(app)
    client.headers.update({
        "Authorization": f"Bearer {auth_token}"
    })
    return client


@pytest.fixture
def unauthenticated_client():
    """Create unauthenticated test client"""
    return TestClient(app)


@pytest.fixture
def training_config():
    """Standard training configuration for tests"""
    return {
        "monolith_epochs": 10,
        "monolith_K": 4,
        "target_symmetry": 0.85,
        "training_epochs": 10,
        "learning_rate": 0.001,
        "n_samples": 100,
        "n_features": 16,
        "batch_size": 16
    }


# ============================================================================
# TEST 1: AUTHENTICATION REQUIREMENTS
# ============================================================================

class TestAuthenticationRequirements:
    """Test that endpoints require authentication"""

    def test_train_requires_auth(self, unauthenticated_client, training_config):
        """Test that training endpoint requires authentication"""
        response = unauthenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=training_config
        )

        # Should return 401 Unauthorized
        assert response.status_code in [401, 403], \
            f"Expected 401/403, got {response.status_code}"

    def test_list_jobs_requires_auth(self, unauthenticated_client):
        """Test that list jobs endpoint requires authentication"""
        response = unauthenticated_client.get("/api/v1/hybrid-pipeline/jobs")

        # Should return 401 Unauthorized
        assert response.status_code in [401, 403], \
            f"Expected 401/403, got {response.status_code}"

    def test_train_with_auth(self, authenticated_client, training_config):
        """Test that training works with valid authentication"""
        response = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=training_config
        )

        # Should succeed
        assert response.status_code == 200, \
            f"Expected 200, got {response.status_code}: {response.text}"

        data = response.json()
        assert "job_id" in data
        assert data["status"] in ["pending", "queued"]

    def test_list_jobs_with_auth(self, authenticated_client, training_config):
        """Test that listing jobs works with authentication"""
        # Create a job first
        authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=training_config
        )

        # List jobs
        response = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")

        assert response.status_code == 200
        data = response.json()
        assert "jobs" in data
        assert "total" in data


# ============================================================================
# TEST 2: USER ISOLATION
# ============================================================================

class TestUserIsolation:
    """Test that users can only see their own jobs"""

    def test_user_sees_only_own_jobs(self, db_session, training_config):
        """Test that users see only their own jobs"""
        # Create two users
        user1 = User(
            email=f"user1_{uuid.uuid4().hex[:8]}@example.com",
            password_hash="hash",
            is_active=True
        )
        user2 = User(
            email=f"user2_{uuid.uuid4().hex[:8]}@example.com",
            password_hash="hash",
            is_active=True
        )
        db_session.add_all([user1, user2])
        db_session.commit()

        # Create jobs for each user
        job1 = HybridPipelineJob(
            job_id=f"job_user1_{uuid.uuid4().hex[:8]}",
            user_id=user1.id,
            status="completed",
            **training_config
        )
        job2 = HybridPipelineJob(
            job_id=f"job_user2_{uuid.uuid4().hex[:8]}",
            user_id=user2.id,
            status="completed",
            **training_config
        )
        db_session.add_all([job1, job2])
        db_session.commit()

        # Create authenticated client for user1
        token1 = create_access_token(
            data={"sub": user1.email, "user_id": user1.id}
        )
        client1 = TestClient(app)
        client1.headers.update({"Authorization": f"Bearer {token1}"})

        # User1 should see only 1 job
        response = client1.get("/api/v1/hybrid-pipeline/jobs")
        assert response.status_code == 200
        data = response.json()

        # Should see only user1's job
        assert data["total"] == 1
        assert data["jobs"][0]["job_id"] == job1.job_id

    def test_cannot_access_other_user_job(self, db_session):
        """Test that users cannot access other users' jobs"""
        # Create user and job
        user = User(
            email=f"user_{uuid.uuid4().hex[:8]}@example.com",
            password_hash="hash",
            is_active=True
        )
        db_session.add(user)
        db_session.commit()

        other_job = HybridPipelineJob(
            job_id=f"other_job_{uuid.uuid4().hex[:8]}",
            user_id=999999,  # Different user
            status="completed"
        )
        db_session.add(other_job)
        db_session.commit()

        # Try to access with authenticated client
        token = create_access_token(
            data={"sub": user.email, "user_id": user.id}
        )
        client = TestClient(app)
        client.headers.update({"Authorization": f"Bearer {token}"})

        # Should not see other user's job
        response = client.get("/api/v1/hybrid-pipeline/jobs")
        assert response.status_code == 200
        data = response.json()

        # Should not include other_job
        job_ids = [job["job_id"] for job in data["jobs"]]
        assert other_job.job_id not in job_ids


# ============================================================================
# TEST 3: DATABASE INTEGRATION
# ============================================================================

class TestDatabaseIntegration:
    """Test PostgreSQL database integration"""

    def test_job_created_in_database(self, authenticated_client, db_session, training_config):
        """Test that training job is created in database"""
        # Create job via API
        response = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=training_config
        )

        assert response.status_code == 200
        job_id = response.json()["job_id"]

        # Verify in database
        db_job = db_session.query(HybridPipelineJob).filter(
            HybridPipelineJob.job_id == job_id
        ).first()

        assert db_job is not None
        assert db_job.job_id == job_id
        assert db_job.monolith_epochs == training_config["monolith_epochs"]
        assert db_job.n_features == training_config["n_features"]

    def test_job_configuration_saved(self, authenticated_client, db_session):
        """Test that job configuration is properly saved"""
        config = {
            "monolith_epochs": 25,
            "monolith_K": 6,
            "target_symmetry": 0.90,
            "training_epochs": 30,
            "learning_rate": 0.005,
            "batch_size": 32,
            "n_samples": 500,
            "n_features": 32
        }

        response = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=config
        )

        assert response.status_code == 200
        job_id = response.json()["job_id"]

        # Verify in database
        db_job = db_session.query(HybridPipelineJob).filter(
            HybridPipelineJob.job_id == job_id
        ).first()

        assert db_job.monolith_epochs == 25
        assert db_job.monolith_K == 6
        assert db_job.target_symmetry == 0.90
        assert db_job.training_epochs == 30
        assert db_job.learning_rate == 0.005
        assert db_job.batch_size == 32

    def test_job_status_tracking(self, authenticated_client, db_session, training_config):
        """Test that job status is tracked in database"""
        response = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=training_config
        )

        job_id = response.json()["job_id"]

        # Check initial status
        db_job = db_session.query(HybridPipelineJob).filter(
            HybridPipelineJob.job_id == job_id
        ).first()

        assert db_job.status in ["queued", "pending", "running"]

    def test_job_user_association(self, authenticated_client, db_session, test_user, training_config):
        """Test that job is associated with correct user"""
        response = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=training_config
        )

        job_id = response.json()["job_id"]

        # Verify user association
        db_job = db_session.query(HybridPipelineJob).filter(
            HybridPipelineJob.job_id == job_id
        ).first()

        assert db_job.user_id == test_user.id


# ============================================================================
# TEST 4: END-TO-END TRAINING WORKFLOW
# ============================================================================

class TestEndToEndWorkflow:
    """Test complete training workflow"""

    def test_full_training_lifecycle(self, authenticated_client, training_config):
        """Test complete training lifecycle"""
        # 1. Create training job
        response = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=training_config
        )

        assert response.status_code == 200
        job_id = response.json()["job_id"]

        # 2. Wait for training to complete
        time.sleep(5)  # Give it time to train

        # 3. Check job status
        response = authenticated_client.get(
            f"/api/v1/hybrid-pipeline/jobs/{job_id}"
        )

        # May still be training or completed
        assert response.status_code == 200
        data = response.json()
        assert "job_id" in data

    def test_multiple_sequential_jobs(self, authenticated_client, training_config):
        """Test creating multiple jobs sequentially"""
        job_ids = []

        # Create 3 jobs
        for i in range(3):
            response = authenticated_client.post(
                "/api/v1/hybrid-pipeline/train",
                json=training_config
            )

            assert response.status_code == 200
            job_ids.append(response.json()["job_id"])

        # List all jobs
        response = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        assert response.status_code == 200

        data = response.json()
        assert data["total"] >= 3

        # Verify all job IDs are present
        returned_ids = [job["job_id"] for job in data["jobs"]]
        for job_id in job_ids:
            assert job_id in returned_ids

    def test_job_listing_pagination(self, authenticated_client, training_config):
        """Test job listing pagination"""
        # Create 5 jobs
        for _ in range(5):
            authenticated_client.post(
                "/api/v1/hybrid-pipeline/train",
                json=training_config
            )

        # Test pagination with limit=2
        response = authenticated_client.get(
            "/api/v1/hybrid-pipeline/jobs?limit=2&offset=0"
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["jobs"]) <= 2
        assert data["total"] >= 5


# ============================================================================
# TEST 5: INPUT VALIDATION AND ERROR HANDLING
# ============================================================================

class TestInputValidation:
    """Test input validation and error handling"""

    def test_invalid_config_rejected(self, authenticated_client):
        """Test that invalid configuration is rejected"""
        invalid_config = {
            "monolith_epochs": -1,  # Invalid
            "n_features": 0  # Invalid
        }

        response = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=invalid_config
        )

        # Should return validation error
        assert response.status_code in [400, 422]

    def test_missing_required_fields(self, authenticated_client):
        """Test that missing required fields are caught"""
        incomplete_config = {
            "monolith_epochs": 10
            # Missing other required fields
        }

        response = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=incomplete_config
        )

        # Should return validation error
        assert response.status_code in [400, 422]

    def test_invalid_job_id_format(self, authenticated_client):
        """Test handling of invalid job ID"""
        response = authenticated_client.get(
            "/api/v1/hybrid-pipeline/jobs/nonexistent_job"
        )

        # Should return 404
        assert response.status_code == 404

    def test_health_check_endpoint(self, authenticated_client):
        """Test health check endpoint"""
        response = authenticated_client.get("/api/v1/hybrid-pipeline/health")

        assert response.status_code == 200
        data = response.json()
        assert "status" in data


# ============================================================================
# TEST 6: PERFORMANCE METRICS
# ============================================================================

class TestPerformanceMetrics:
    """Test performance and timing metrics"""

    def test_training_response_time(self, authenticated_client, training_config):
        """Test that training job creation is fast"""
        start_time = time.time()

        response = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=training_config
        )

        elapsed = time.time() - start_time

        assert response.status_code == 200
        assert elapsed < 1.0, \
            f"Job creation should take < 1s, took {elapsed:.2f}s"

    def test_job_listing_response_time(self, authenticated_client, training_config):
        """Test that job listing is fast"""
        # Create some jobs
        for _ in range(3):
            authenticated_client.post(
                "/api/v1/hybrid-pipeline/train",
                json=training_config
            )

        start_time = time.time()
        response = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        elapsed = time.time() - start_time

        assert response.status_code == 200
        assert elapsed < 0.5, \
            f"Job listing should take < 0.5s, took {elapsed:.2f}s"


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
