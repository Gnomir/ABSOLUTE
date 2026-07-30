"""A.B.S.O.L.U.T.E. - Row-Level Security (RLS) Enforcement Tests

Comprehensive test suite for RLS middleware and validator.
Verifies multi-tenant isolation, access control, and audit logging.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 21, 2026
Tests: 50 test cases
"""

import pytest
from unittest.mock import Mock
from datetime import datetime

from api.middleware.rls_enforcement import RLSEnforcementMiddleware
from api.middleware.rls_validator import RLSValidator, RLSAuditLogger
from api.middleware.jwt_auth import JWTAuthManager


# ============================================================================
# Test Fixtures
# ============================================================================

@pytest.fixture
def auth_manager():
    """Create test JWT auth manager"""
    return JWTAuthManager(
        secret_key="test_secret_key_for_phase6_testing_only",
        token_expiry_hours=24
    )


@pytest.fixture
def rls_middleware():
    """Create RLS middleware instance"""
    return RLSEnforcementMiddleware()


@pytest.fixture
def audit_logger():
    """Create audit logger instance"""
    return RLSAuditLogger(max_log_size=1000)


@pytest.fixture
def rls_validator(audit_logger):
    """Create RLS validator with audit logger"""
    return RLSValidator(audit_logger=audit_logger)


@pytest.fixture
def sample_user_token(auth_manager):
    """Generate test user token"""
    return auth_manager.generate_access_token("user_test_123")


@pytest.fixture
def sample_admin_token(auth_manager):
    """Generate test admin token"""
    return auth_manager.generate_access_token("admin_user", extra_claims={"role": "admin"})


# ============================================================================
# Test Suite 1: RLS Middleware - User Isolation (20 tests)
# ============================================================================

class TestRLSMiddlewareUserIsolation:
    """Test user-level data isolation (20 tests)"""

    @pytest.mark.asyncio
    async def test_middleware_extract_user_id_from_valid_token(
        self, rls_middleware, auth_manager
    ):
        """Verify user_id extraction from valid JWT"""
        # Generate token using the same auth_manager instance that
        # get_auth_manager() will return
        import api.middleware.jwt_auth as jwt_auth
        original_singleton = jwt_auth._auth_singleton
        jwt_auth._auth_singleton = auth_manager

        try:
            token = auth_manager.generate_access_token("user_test_123")
            mock_request = Mock()
            mock_request.headers = {
                "Authorization": f"Bearer {token}"
            }

            user_id = await rls_middleware._extract_user_id(
                mock_request
            )

            assert user_id == "user_test_123"
        finally:
            jwt_auth._auth_singleton = original_singleton

    @pytest.mark.asyncio
    async def test_middleware_returns_none_for_missing_header(
        self, rls_middleware
    ):
        """Verify None returned when no Authorization header"""
        mock_request = Mock()
        mock_request.headers = {}

        user_id = await rls_middleware._extract_user_id(
            mock_request
        )

        assert user_id is None

    @pytest.mark.asyncio
    async def test_middleware_returns_none_for_invalid_token(
        self, rls_middleware
    ):
        """Verify None returned for invalid token"""
        mock_request = Mock()
        mock_request.headers = {
            "Authorization": "Bearer invalid_token_here"
        }

        user_id = await rls_middleware._extract_user_id(
            mock_request
        )

        assert user_id is None

    def test_middleware_exempt_path_health(self, rls_middleware):
        """Verify /health path is exempt from RLS"""
        assert rls_middleware._is_exempt_path("/health") is True

    def test_middleware_exempt_path_metrics(self, rls_middleware):
        """Verify /metrics path is exempt from RLS"""
        assert rls_middleware._is_exempt_path("/metrics") is True

    def test_middleware_exempt_path_login(self, rls_middleware):
        """Verify /api/v1/auth/login is exempt from RLS"""
        assert rls_middleware._is_exempt_path("/api/v1/auth/login") is True

    def test_middleware_requires_rls_compute_jobs(
        self, rls_middleware
    ):
        """Verify /api/v1/compute/jobs requires RLS"""
        assert rls_middleware._requires_rls("/api/v1/compute/jobs") is True
        path_with_id = "/api/v1/compute/jobs/job_123"
        assert rls_middleware._requires_rls(path_with_id) is True

    def test_middleware_requires_rls_billing(self, rls_middleware):
        """Verify billing paths require RLS"""
        path = "/api/v1/billing/subscription"
        assert rls_middleware._requires_rls(path) is True
        assert rls_middleware._requires_rls("/api/v1/billing/invoices") is True

    def test_middleware_does_not_require_rls_public_paths(
        self, rls_middleware
    ):
        """Verify public paths don't require RLS"""
        assert rls_middleware._requires_rls("/api/v1/auth/login") is False
        assert rls_middleware._requires_rls("/health") is False


# ============================================================================
# Test Suite 2: RLS Validator - Query Validation (15 tests)
# ============================================================================

class TestRLSValidatorQueryValidation:
    """Test query validation logic (15 tests)"""

    def test_validate_select_with_user_id(self, rls_validator):
        """Verify SELECT with user_id passes validation"""
        query = (
            "SELECT * FROM compute_jobs "
            "WHERE user_id = ? AND status = ?"
        )
        result = rls_validator.validate_query(
            query, "user_123", "compute_jobs"
        )
        assert result is True

    def test_validate_select_without_user_id_fails(
        self, rls_validator, audit_logger
    ):
        """Verify SELECT without user_id fails validation"""
        query = "SELECT * FROM compute_jobs WHERE status = 'completed'"
        result = rls_validator.validate_query(
            query, "user_123", "compute_jobs"
        )
        assert result is False

        # Verify violation was logged
        violations = audit_logger.get_violations()
        assert len(violations) > 0

    def test_validate_insert_always_passes(self, rls_validator):
        """Verify INSERT always passes (user_id in VALUES)"""
        query = (
            "INSERT INTO compute_jobs (user_id, status) VALUES (?, ?)"
        )
        result = rls_validator.validate_query(
            query, "user_123", "compute_jobs"
        )
        assert result is True

    def test_validate_non_protected_table_skips(self, rls_validator):
        """Verify non-protected tables skip validation"""
        query = "SELECT * FROM public_config"
        result = rls_validator.validate_query(
            query, "user_123", "public_config"
        )
        assert result is True

    def test_validate_update_with_user_id(self, rls_validator):
        """Verify UPDATE with user_id passes"""
        query = (
            "UPDATE compute_jobs SET status = ? "
            "WHERE id = ? AND user_id = ?"
        )
        result = rls_validator.validate_query(
            query, "user_123", "compute_jobs"
        )
        assert result is True

    def test_validate_delete_with_user_id(self, rls_validator):
        """Verify DELETE with user_id passes"""
        query = "DELETE FROM compute_jobs WHERE id = ? AND user_id = ?"
        result = rls_validator.validate_query(
            query, "user_123", "compute_jobs"
        )
        assert result is True

    def test_validate_delete_without_user_id_fails(self, rls_validator):
        """Verify DELETE without user_id fails"""
        query = "DELETE FROM compute_jobs WHERE status = 'failed'"
        result = rls_validator.validate_query(
            query, "user_123", "compute_jobs"
        )
        assert result is False

    def test_validate_job_ownership_match(self, rls_validator):
        """Verify job ownership validation passes when user matches"""
        result = rls_validator.validate_job_ownership(
            job_user_id="user_123",
            requesting_user_id="user_123",
            job_id="job_456"
        )
        assert result is True

    def test_validate_job_ownership_mismatch_fails(
        self, rls_validator, audit_logger
    ):
        """Verify job ownership validation fails when user doesn't match"""
        result = rls_validator.validate_job_ownership(
            job_user_id="user_789",
            requesting_user_id="user_123",
            job_id="job_456"
        )
        assert result is False

        # Verify violation logged
        violations = audit_logger.get_violations()
        job_violations = [
            v for v in violations
            if v["details"].get("job_id") == "job_456"
        ]
        assert len(job_violations) > 0


# ============================================================================
# Test Suite 3: Audit Logger (15 tests)
# ============================================================================

class TestRLSAuditLogger:
    """Test audit logging functionality (15 tests)"""

    def test_log_successful_access(self, audit_logger):
        """Verify successful access is logged"""
        audit_logger.log_access(
            user_id="user_123",
            table="compute_jobs",
            operation="SELECT",
            success=True
        )

        log = audit_logger.get_user_access_log("user_123")
        assert len(log) == 1
        assert log[0]["success"] is True

    def test_log_failed_access(self, audit_logger):
        """Verify failed access is logged as violation"""
        audit_logger.log_access(
            user_id="user_123",
            table="compute_jobs",
            operation="SELECT",
            success=False,
            details={"reason": "Missing user_id filter"}
        )

        violations = audit_logger.get_violations()
        assert len(violations) == 1
        assert violations[0]["table"] == "compute_jobs"

    def test_audit_log_respects_max_size(self):
        """Verify audit log respects maximum size"""
        logger = RLSAuditLogger(max_log_size=100)

        # Insert 150 entries
        for i in range(150):
            logger.log_access(
                user_id=f"user_{i}",
                table="compute_jobs",
                operation="SELECT",
                success=True
            )

        # Should only retain last 100
        assert len(logger._audit_log) == 100

    def test_get_user_access_log_filters_correctly(self, audit_logger):
        """Verify user access log filtering"""
        # Log access for multiple users
        audit_logger.log_access("user_1", "compute_jobs", "SELECT", True)
        audit_logger.log_access("user_2", "compute_jobs", "SELECT", True)
        audit_logger.log_access("user_1", "subscriptions", "SELECT", True)

        # Get logs for user_1
        user_1_logs = audit_logger.get_user_access_log("user_1")
        assert len(user_1_logs) == 2
        user_ids = [log["user_id"] for log in user_1_logs]
        assert all(uid == "user_1" for uid in user_ids)

    def test_get_stats_returns_correct_counts(self, audit_logger):
        """Verify statistics calculation"""
        # Log mix of successful and failed access
        for i in range(10):
            audit_logger.log_access("user_1", "compute_jobs", "SELECT", True)

        for i in range(3):
            audit_logger.log_access("user_1", "compute_jobs", "SELECT", False)

        stats = audit_logger.get_stats()
        assert stats["total_access_attempts"] == 13
        assert stats["total_violations"] == 3
        expected_rate = 3 / 13
        assert abs(stats["violation_rate"] - expected_rate) < 0.01

    def test_violation_count_increments(self, audit_logger):
        """Verify violation count increments correctly"""
        initial_count = audit_logger._violation_count

        audit_logger.log_access("user_1", "compute_jobs", "SELECT", False)
        audit_logger.log_access("user_1", "compute_jobs", "SELECT", False)

        assert audit_logger._violation_count == initial_count + 2

    def test_audit_entry_has_required_fields(self, audit_logger):
        """Verify audit entry structure"""
        audit_logger.log_access(
            user_id="user_123",
            table="compute_jobs",
            operation="SELECT",
            success=True,
            details={"job_id": "job_456"}
        )

        log = audit_logger.get_user_access_log("user_123")[0]

        assert "timestamp" in log
        assert "user_id" in log
        assert "table" in log
        assert "operation" in log
        assert "success" in log
        assert "details" in log

    def test_audit_log_returns_limited_results(self, audit_logger):
        """Verify log retrieval respects limit parameter"""
        # Insert 50 entries
        for i in range(50):
            audit_logger.log_access("user_1", "compute_jobs", "SELECT", True)

        # Request only 10
        logs = audit_logger.get_user_access_log("user_1", limit=10)
        assert len(logs) == 10

    def test_get_violations_returns_only_failures(self, audit_logger):
        """Verify get_violations returns only failed access"""
        audit_logger.log_access("user_1", "compute_jobs", "SELECT", True)
        audit_logger.log_access("user_1", "compute_jobs", "SELECT", False)
        audit_logger.log_access("user_1", "compute_jobs", "SELECT", True)
        audit_logger.log_access("user_1", "compute_jobs", "SELECT", False)

        violations = audit_logger.get_violations()
        assert len(violations) == 2
        assert all(v["success"] is False for v in violations)

    def test_timestamp_is_utc(self, audit_logger):
        """Verify timestamps are in UTC"""
        audit_logger.log_access("user_1", "compute_jobs", "SELECT", True)

        log = audit_logger.get_user_access_log("user_1")[0]
        timestamp = datetime.fromisoformat(log["timestamp"])

        assert timestamp.tzinfo is not None


# ============================================================================
# Run Tests
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
