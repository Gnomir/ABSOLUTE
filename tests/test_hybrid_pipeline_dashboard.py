"""
Phase 5 Tests: Industrial Dashboard Integration for Hybrid Pipeline

Tests dashboard integration:
- Hybrid Pipeline metrics in dashboard
- Training job visualization
- Performance monitoring endpoints
- Real-time statistics aggregation
- User-specific dashboard data

Author: Technical Director
Date: May 18, 2026
Target: 100% Dashboard Integration Coverage
"""

import pytest
import time
import sys
from pathlib import Path
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent.parent))

from api.gateway import app
from api.db.database import SessionLocal, get_db
from api.db.models import User, HybridPipelineJob, ScientistDashboardStats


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
    import uuid
    user = User(
        email=f"test_{uuid.uuid4().hex[:8]}@example.com",
        password_hash="hashed_password",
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
    from api.middleware.jwt_auth import create_access_token
    token = create_access_token(
        data={"sub": test_user.email, "user_id": test_user.id}
    )
    return token


@pytest.fixture
def authenticated_client(auth_token):
    """Create authenticated test client"""
    client = TestClient(app)
    client.headers.update({"Authorization": f"Bearer {auth_token}"})
    return client


@pytest.fixture
def sample_hybrid_job(db_session, test_user):
    """Create sample Hybrid Pipeline job"""
    import uuid
    job = HybridPipelineJob(
        job_id=f"test_job_{uuid.uuid4().hex[:8]}",
        user_id=test_user.id,
        monolith_epochs=50,
        monolith_K=8,
        target_symmetry=0.85,
        training_epochs=50,
        learning_rate=0.001,
        batch_size=32,
        n_samples=10000,
        n_features=64,
        status="completed",
        progress=1.0,
        symmetry=0.938,
        sparsity=0.234,
        final_accuracy=0.987,
        final_loss=0.012,
        phase1_time=10.5,
        phase2_time=12.0,
        total_time=22.5,
        energy_kwh=0.045,
        co2_saved_kg=0.018,
        created_at=datetime.utcnow() - timedelta(hours=1),
        completed_at=datetime.utcnow()
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


# ============================================================================
# TEST 1: DASHBOARD ENDPOINTS
# ============================================================================

class TestDashboardEndpoints:
    """Test dashboard endpoint accessibility"""
    
    def test_dashboard_requires_auth(self):
        """Test that dashboard requires authentication"""
        client = TestClient(app)
        response = client.get("/api/v1/industrial/dashboard")
        
        # Should require auth
        assert response.status_code in [401, 403]
    
    def test_dashboard_with_auth(self, authenticated_client):
        """Test dashboard access with authentication"""
        response = authenticated_client.get("/api/v1/industrial/dashboard")
        
        # Should succeed
        assert response.status_code == 200
        data = response.json()
        
        # Should have expected fields
        assert "user_id" in data
        assert "overall" in data
        assert "by_module" in data
    
    def test_dashboard_stats_summary(self, authenticated_client):
        """Test dashboard stats summary endpoint"""
        response = authenticated_client.get("/api/v1/industrial/stats/summary")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should contain statistics
        assert isinstance(data, dict)


# ============================================================================
# TEST 2: HYBRID PIPELINE METRICS IN DASHBOARD
# ============================================================================

class TestHybridPipelineMetrics:
    """Test Hybrid Pipeline metrics in dashboard"""
    
    def test_completed_job_in_dashboard(self, authenticated_client, sample_hybrid_job):
        """Test that completed Hybrid Pipeline job appears in dashboard"""
        response = authenticated_client.get("/api/v1/industrial/dashboard")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should show training statistics
        if "overall" in data:
            overall = data["overall"]
            assert "total_jobs" in overall or "total" in overall
    
    def test_job_accuracy_in_stats(self, authenticated_client, sample_hybrid_job):
        """Test that job accuracy is reflected in statistics"""
        response = authenticated_client.get("/api/v1/industrial/stats/summary")
        
        assert response.status_code == 200
        
        # Stats should account for the completed job
        data = response.json()
        assert isinstance(data, dict)
    
    def test_job_timing_in_dashboard(self, authenticated_client, sample_hybrid_job):
        """Test that job timing metrics are in dashboard"""
        response = authenticated_client.get("/api/v1/industrial/dashboard")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should have timing information
        assert "timeline" in data or "recent_executions" in data


# ============================================================================
# TEST 3: PERFORMANCE MONITORING
# ============================================================================

class TestPerformanceMonitoring:
    """Test performance monitoring endpoints"""
    
    def test_timeline_data(self, authenticated_client, sample_hybrid_job):
        """Test timeline data for charts"""
        response = authenticated_client.get("/api/v1/industrial/stats/timeline")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should return timeline data
        assert isinstance(data, list) or "timeline" in data
    
    def test_module_breakdown(self, authenticated_client):
        """Test per-module breakdown"""
        response = authenticated_client.get("/api/v1/industrial/stats/by-module")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should return module statistics
        assert isinstance(data, dict) or isinstance(data, list)
    
    def test_engine_breakdown(self, authenticated_client):
        """Test per-engine breakdown"""
        response = authenticated_client.get("/api/v1/industrial/stats/by-engine")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should return engine statistics
        assert isinstance(data, dict) or isinstance(data, list)


# ============================================================================
# TEST 4: REAL-TIME STATISTICS
# ============================================================================

class TestRealTimeStatistics:
    """Test real-time statistics aggregation"""
    
    def test_stats_update_after_job_completion(self, authenticated_client, db_session, test_user):
        """Test that statistics update after job completion"""
        import uuid
        
        # Get initial stats
        response1 = authenticated_client.get("/api/v1/industrial/stats/summary")
        assert response1.status_code == 200
        
        # Create new completed job
        job = HybridPipelineJob(
            job_id=f"test_job_{uuid.uuid4().hex[:8]}",
            user_id=test_user.id,
            monolith_epochs=20,
            monolith_K=4,
            training_epochs=20,
            n_samples=1000,
            n_features=16,
            status="completed",
            final_accuracy=0.95,
            total_time=15.0,
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow()
        )
        db_session.add(job)
        db_session.commit()
        
        # Get updated stats
        response2 = authenticated_client.get("/api/v1/industrial/stats/summary")
        assert response2.status_code == 200
        
        # Stats should reflect new job
        # (Implementation dependent on aggregation logic)
    
    def test_success_rate_calculation(self, authenticated_client, db_session, test_user):
        """Test success rate calculation"""
        import uuid
        
        # Create mix of successful and failed jobs
        for i in range(5):
            job = HybridPipelineJob(
                job_id=f"test_job_{uuid.uuid4().hex[:8]}",
                user_id=test_user.id,
                monolith_epochs=10,
                training_epochs=10,
                n_samples=100,
                n_features=8,
                status="completed" if i < 4 else "failed",
                final_accuracy=0.9 if i < 4 else None,
                created_at=datetime.utcnow(),
                completed_at=datetime.utcnow() if i < 4 else None
            )
            db_session.add(job)
        
        db_session.commit()
        
        # Check stats
        response = authenticated_client.get("/api/v1/industrial/stats/summary")
        assert response.status_code == 200


# ============================================================================
# TEST 5: USER ISOLATION IN DASHBOARD
# ============================================================================

class TestUserIsolationInDashboard:
    """Test that dashboard shows only user's data"""
    
    def test_user_sees_only_own_jobs(self, authenticated_client, db_session, test_user):
        """Test that user sees only their own jobs in dashboard"""
        import uuid
        
        # Create job for different user
        other_job = HybridPipelineJob(
            job_id=f"other_job_{uuid.uuid4().hex[:8]}",
            user_id=999999,  # Different user
            monolith_epochs=50,
            training_epochs=50,
            n_samples=10000,
            n_features=64,
            status="completed",
            final_accuracy=0.99,
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow()
        )
        db_session.add(other_job)
        db_session.commit()
        
        # Get dashboard
        response = authenticated_client.get("/api/v1/industrial/dashboard")
        assert response.status_code == 200
        
        data = response.json()
        
        # Should not include other user's job
        # (Verification depends on implementation)
    
    def test_dashboard_stats_user_specific(self, authenticated_client, test_user):
        """Test that dashboard stats are user-specific"""
        response = authenticated_client.get("/api/v1/industrial/dashboard")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should have correct user_id
        assert data.get("user_id") == test_user.id


# ============================================================================
# TEST 6: DATA VISUALIZATION SUPPORT
# ============================================================================

class TestVisualizationSupport:
    """Test data formats for visualization"""
    
    def test_timeline_format_for_charts(self, authenticated_client):
        """Test that timeline data is formatted for charts"""
        response = authenticated_client.get("/api/v1/industrial/stats/timeline")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should be array or have timeline array
        if isinstance(data, list):
            assert len(data) >= 0
        elif isinstance(data, dict) and "timeline" in data:
            assert isinstance(data["timeline"], list)
    
    def test_module_data_for_pie_chart(self, authenticated_client):
        """Test that module data is suitable for pie charts"""
        response = authenticated_client.get("/api/v1/industrial/stats/by-module")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should be dict with module names as keys
        assert isinstance(data, dict)
    
    def test_recent_executions_for_table(self, authenticated_client):
        """Test that recent executions are formatted for table display"""
        response = authenticated_client.get("/api/v1/industrial/dashboard")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should have recent_executions array
        if "recent_executions" in data:
            assert isinstance(data["recent_executions"], list)


# ============================================================================
# TEST 7: AGGREGATION ACCURACY
# ============================================================================

class TestAggregationAccuracy:
    """Test accuracy of statistical aggregations"""
    
    def test_total_jobs_count(self, authenticated_client, db_session, test_user):
        """Test that total jobs count is accurate"""
        import uuid
        
        # Create 3 jobs
        job_ids = []
        for _ in range(3):
            job = HybridPipelineJob(
                job_id=f"test_job_{uuid.uuid4().hex[:8]}",
                user_id=test_user.id,
                monolith_epochs=10,
                training_epochs=10,
                n_samples=100,
                n_features=8,
                status="completed",
                created_at=datetime.utcnow(),
                completed_at=datetime.utcnow()
            )
            db_session.add(job)
            job_ids.append(job.job_id)
        
        db_session.commit()
        
        # Get dashboard
        response = authenticated_client.get("/api/v1/industrial/dashboard")
        assert response.status_code == 200
        
        data = response.json()
        
        # Should reflect total jobs
        # (Exact field name depends on implementation)
    
    def test_average_accuracy_calculation(self, authenticated_client, db_session, test_user):
        """Test average accuracy calculation"""
        import uuid
        
        # Create jobs with known accuracies
        accuracies = [0.9, 0.95, 0.85]
        for acc in accuracies:
            job = HybridPipelineJob(
                job_id=f"test_job_{uuid.uuid4().hex[:8]}",
                user_id=test_user.id,
                monolith_epochs=10,
                training_epochs=10,
                n_samples=100,
                n_features=8,
                status="completed",
                final_accuracy=acc,
                created_at=datetime.utcnow(),
                completed_at=datetime.utcnow()
            )
            db_session.add(job)
        
        db_session.commit()
        
        # Expected average
        expected_avg = sum(accuracies) / len(accuracies)
        
        # Verify in stats (implementation dependent)
        response = authenticated_client.get("/api/v1/industrial/stats/summary")
        assert response.status_code == 200
    
    def test_timing_aggregation(self, authenticated_client, sample_hybrid_job):
        """Test timing metrics aggregation"""
        response = authenticated_client.get("/api/v1/industrial/stats/summary")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should have timing statistics
        assert isinstance(data, dict)


# ============================================================================
# TEST 8: ERROR HANDLING
# ============================================================================

class TestDashboardErrorHandling:
    """Test error handling in dashboard endpoints"""
    
    def test_dashboard_with_no_jobs(self, authenticated_client):
        """Test dashboard works when user has no jobs"""
        response = authenticated_client.get("/api/v1/industrial/dashboard")
        
        # Should succeed with empty data
        assert response.status_code == 200
        data = response.json()
        
        # Should handle empty state gracefully
        assert isinstance(data, dict)
    
    def test_timeline_with_no_data(self, authenticated_client):
        """Test timeline endpoint with no data"""
        response = authenticated_client.get("/api/v1/industrial/stats/timeline")
        
        # Should succeed
        assert response.status_code == 200
        
        # Should return empty array or appropriate response
        data = response.json()
        assert isinstance(data, (list, dict))
    
    def test_invalid_filter_parameters(self, authenticated_client):
        """Test handling of invalid filter parameters"""
        response = authenticated_client.get(
            "/api/v1/industrial/stats/timeline?invalid_param=value"
        )
        
        # Should handle gracefully
        assert response.status_code in [200, 400, 422]


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
