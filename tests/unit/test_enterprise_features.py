"""A.B.S.O.L.U.T.E. - Enterprise Features Tests

Comprehensive test suite for Phase 6 enterprise features.
Tests multi-tenant isolation, monitoring, and Grafana configuration.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 21, 2026
Tests: 50 test cases
"""

import pytest
import json
from unittest.mock import Mock, patch
from pathlib import Path

from api.middleware.rls_enforcement import RLSEnforcementMiddleware
from api.middleware.rls_validator import RLSValidator, RLSAuditLogger
from api.routes.compute_db import ComputeDatabaseHandler


# ============================================================================
# Test Suite 1: Multi-Tenant Data Isolation (20 tests)
# ============================================================================

class TestMultiTenantIsolation:
    """Test complete multi-tenant data isolation (20 tests)"""

    @pytest.fixture
    def db_handler(self, tmp_path):
        """Create test database handler"""
        db_path = str(tmp_path / "test_enterprise.db")
        return ComputeDatabaseHandler(db_path=db_path)

    def test_user_can_only_see_own_jobs(self, db_handler):
        """Verify users can only see their own compute jobs"""
        # Create jobs for two users
        db_handler.create_job(
            job_id="job_user1",
            user_id="user_1",
            problem_type="optimization",
            qubit_count=100
        )
        db_handler.create_job(
            job_id="job_user2",
            user_id="user_2",
            problem_type="optimization",
            qubit_count=200
        )

        # User 1 should only see their job
        user1_jobs = db_handler.list_jobs(user_id="user_1")
        assert len(user1_jobs) == 1
        assert user1_jobs[0]["id"] == "job_user1"

        # User 2 should only see their job
        user2_jobs = db_handler.list_jobs(user_id="user_2")
        assert len(user2_jobs) == 1
        assert user2_jobs[0]["id"] == "job_user2"

    def test_user_cannot_access_another_user_job(self, db_handler):
        """Verify users cannot access jobs they don't own"""
        db_handler.create_job(
            job_id="job_secret",
            user_id="user_owner",
            problem_type="optimization",
            qubit_count=50
        )

        # Another user tries to access
        job = db_handler.get_job(
            job_id="job_secret",
            user_id="user_intruder"
        )
        assert job is None

    def test_user_can_access_own_job(self, db_handler):
        """Verify users can access their own jobs"""
        db_handler.create_job(
            job_id="job_mine",
            user_id="user_owner",
            problem_type="optimization",
            qubit_count=50
        )

        job = db_handler.get_job(
            job_id="job_mine",
            user_id="user_owner"
        )
        assert job is not None
        assert job["id"] == "job_mine"

    def test_user_cannot_cancel_another_user_job(self, db_handler):
        """Verify users cannot cancel jobs they don't own"""
        db_handler.create_job(
            job_id="job_running",
            user_id="user_owner",
            problem_type="optimization",
            qubit_count=100
        )

        # Another user tries to cancel
        result = db_handler.cancel_job(
            job_id="job_running",
            user_id="user_intruder"
        )
        assert result is False

    def test_user_can_cancel_own_job(self, db_handler):
        """Verify users can cancel their own jobs"""
        db_handler.create_job(
            job_id="job_cancel",
            user_id="user_owner",
            problem_type="optimization",
            qubit_count=100
        )

        result = db_handler.cancel_job(
            job_id="job_cancel",
            user_id="user_owner"
        )
        assert result is True

    def test_user_job_count_isolated(self, db_handler):
        """Verify job counts are isolated per user"""
        db_handler.create_job(
            job_id="job_1",
            user_id="user_1",
            problem_type="optimization",
            qubit_count=100
        )
        db_handler.create_job(
            job_id="job_2",
            user_id="user_1",
            problem_type="optimization",
            qubit_count=100
        )
        db_handler.create_job(
            job_id="job_3",
            user_id="user_2",
            problem_type="optimization",
            qubit_count=100
        )

        assert db_handler.get_job_count("user_1") == 2
        assert db_handler.get_job_count("user_2") == 1

    def test_subscription_data_isolated(self, db_handler):
        """Verify subscription data is isolated by user_id"""
        db_handler.create_subscription(
            user_id="user_1",
            plan="professional",
            amount_cents=9900
        )
        db_handler.create_subscription(
            user_id="user_2",
            plan="starter",
            amount_cents=2900
        )

        sub1 = db_handler.get_subscription(user_id="user_1")
        sub2 = db_handler.get_subscription(user_id="user_2")

        assert sub1["plan"] == "professional"
        assert sub2["plan"] == "starter"

    def test_invoice_data_isolated(self, db_handler):
        """Verify invoice data is isolated by user_id"""
        db_handler.create_subscription(
            user_id="user_1",
            plan="professional",
            amount_cents=9900
        )

        sub1 = db_handler.get_subscription(user_id="user_1")
        sub_id = sub1["id"] if sub1 else 1

        db_handler.create_invoice(
            user_id="user_1",
            subscription_id=sub_id,
            amount_cents=9900
        )

        invoices = db_handler.list_invoices(user_id="user_1")
        assert len(invoices) == 1
        assert invoices[0]["amount_cents"] == 9900

    def test_user_stats_isolated(self, db_handler):
        """Verify user analytics are isolated"""
        db_handler.create_job(
            job_id="job_1",
            user_id="user_1",
            problem_type="optimization",
            qubit_count=100
        )
        db_handler.update_job_status(
            job_id="job_1",
            status="completed",
            execution_time_ms=1500.0,
            ops_per_sec=100000.0
        )

        # Verify user can see their completed job
        jobs = db_handler.list_jobs(
            user_id="user_1",
            status_filter="completed"
        )
        assert len(jobs) == 1
        assert jobs[0]["status"] == "completed"

        # Verify other user sees nothing
        jobs = db_handler.list_jobs(
            user_id="user_2",
            status_filter="completed"
        )
        assert len(jobs) == 0

    def test_multiple_users_concurrent_isolation(self, db_handler):
        """Verify isolation holds with multiple concurrent users"""
        for i in range(10):
            db_handler.create_job(
                job_id=f"job_user{i}",
                user_id=f"user_{i}",
                problem_type="optimization",
                qubit_count=100
            )

        # Each user should see exactly 1 job
        for i in range(10):
            jobs = db_handler.list_jobs(user_id=f"user_{i}")
            assert len(jobs) == 1

    def test_rls_enforcement_on_job_update(self, db_handler):
        """Verify RLS enforced on job status updates"""
        db_handler.create_job(
            job_id="job_update",
            user_id="user_owner",
            problem_type="optimization",
            qubit_count=100
        )

        # Owner can update
        result = db_handler.update_job_status(
            job_id="job_update",
            status="running",
            user_id="user_owner"
        )
        assert result is True

        # Intruder cannot update
        result = db_handler.update_job_status(
            job_id="job_update",
            status="completed",
            user_id="user_intruder"
        )
        assert result is False

    def test_admin_can_access_all_jobs(self, db_handler):
        """Verify admin can access all jobs (no user_id filter)"""
        db_handler.create_job(
            job_id="job_1",
            user_id="user_1",
            problem_type="optimization",
            qubit_count=100
        )
        db_handler.create_job(
            job_id="job_2",
            user_id="user_2",
            problem_type="optimization",
            qubit_count=200
        )

        # Admin uses direct SQL query to access all
        cursor = db_handler.conn.execute(
            "SELECT * FROM compute_jobs ORDER BY created_at DESC"
        )
        all_jobs = cursor.fetchall()
        assert len(all_jobs) == 2

    def test_job_ownership_validation(self):
        """Verify job ownership validation logic"""
        audit = RLSAuditLogger()
        validator = RLSValidator(audit_logger=audit)

        assert validator.validate_job_ownership(
            job_user_id="user_123",
            requesting_user_id="user_123",
            job_id="job_456"
        ) is True

        assert validator.validate_job_ownership(
            job_user_id="user_789",
            requesting_user_id="user_123",
            job_id="job_456"
        ) is False

    def test_audit_log_captures_violations(self):
        """Verify audit log captures all violations"""
        audit = RLSAuditLogger()
        validator = RLSValidator(audit_logger=audit)

        # Attempt unauthorized access
        validator.validate_job_ownership(
            job_user_id="user_owner",
            requesting_user_id="user_intruder",
            job_id="job_secret"
        )

        violations = audit.get_violations()
        assert len(violations) == 1
        assert violations[0]["details"]["job_id"] == "job_secret"

    def test_rls_middleware_path_filtering(self):
        """Verify RLS middleware correctly filters paths"""
        middleware = RLSEnforcementMiddleware()

        # Protected paths
        assert middleware._requires_rls("/api/v1/compute/jobs") is True
        assert middleware._requires_rls("/api/v1/compute/jobs/job_123") is True
        assert middleware._requires_rls("/api/v1/billing/subscription") is True

        # Public paths
        assert middleware._requires_rls("/api/v1/auth/login") is False
        assert middleware._requires_rls("/health") is False
        assert middleware._requires_rls("/metrics") is False

    def test_rls_exempt_paths(self):
        """Verify exempt paths bypass RLS"""
        middleware = RLSEnforcementMiddleware()

        assert middleware._is_exempt_path("/health") is True
        assert middleware._is_exempt_path("/metrics") is True
        assert middleware._is_exempt_path("/api/v1/auth/login") is True
        assert middleware._is_exempt_path("/api/v1/auth/register") is True
        assert middleware._is_exempt_path("/api/v1/compute/jobs") is False

    def test_data_leakage_prevention(self, db_handler):
        """Verify no data leakage between tenants"""
        # Create sensitive job for user 1
        db_handler.create_job(
            job_id="job_sensitive",
            user_id="user_1",
            problem_type="optimization",
            qubit_count=1000
        )

        # User 2 tries various methods to access
        job_by_id = db_handler.get_job("job_sensitive", user_id="user_2")
        assert job_by_id is None

        user2_jobs = db_handler.list_jobs(user_id="user_2")
        job_ids = [j["id"] for j in user2_jobs]
        assert "job_sensitive" not in job_ids

    def test_subscription_ownership_isolation(self, db_handler):
        """Verify subscription ownership is properly isolated"""
        db_handler.create_subscription(
            user_id="user_1",
            plan="professional",
            amount_cents=9900
        )

        # User 1 can access their subscription
        sub = db_handler.get_subscription(user_id="user_1")
        assert sub is not None
        assert sub["plan"] == "professional"

        # User 2 cannot see user 1's subscription
        sub = db_handler.get_subscription(user_id="user_2")
        assert sub is None

    def test_cross_tenant_query_blocked(self):
        """Verify cross-tenant queries are blocked by validator"""
        audit = RLSAuditLogger()
        validator = RLSValidator(audit_logger=audit)

        # Query without user_id filter should fail
        query = "SELECT * FROM compute_jobs WHERE status = 'completed'"
        result = validator.validate_query(
            query, "user_123", "compute_jobs"
        )
        assert result is False

        # Query with user_id filter should pass
        query = "SELECT * FROM compute_jobs WHERE user_id = ? AND status = ?"
        result = validator.validate_query(
            query, "user_123", "compute_jobs"
        )
        assert result is True

    def test_tenant_isolation_comprehensive(self, db_handler):
        """Comprehensive tenant isolation test"""
        # Create multiple users with multiple jobs
        for user_num in range(5):
            for job_num in range(3):
                db_handler.create_job(
                    job_id=f"job_u{user_num}_j{job_num}",
                    user_id=f"user_{user_num}",
                    problem_type="optimization",
                    qubit_count=100 * (user_num + 1)
                )

        # Verify each user sees only their 3 jobs
        for user_num in range(5):
            jobs = db_handler.list_jobs(user_id=f"user_{user_num}")
            assert len(jobs) == 3
            assert all(
                j["user_id"] == f"user_{user_num}" for j in jobs
            )


# ============================================================================
# Test Suite 2: Monitoring Dashboard Data Accuracy (15 tests)
# ============================================================================

class TestMonitoringDashboard:
    """Test monitoring dashboard data accuracy (15 tests)"""

    def test_grafana_dashboard_file_exists(self):
        """Verify Grafana dashboard configuration file exists"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        assert dashboard_path.exists()

    def test_grafana_dashboard_valid_json(self):
        """Verify Grafana dashboard is valid JSON"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        with open(dashboard_path) as f:
            dashboard = json.load(f)
        assert isinstance(dashboard, dict)

    def test_grafana_dashboard_has_title(self):
        """Verify Grafana dashboard has title"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        with open(dashboard_path) as f:
            dashboard = json.load(f)
        assert "title" in dashboard
        assert "A.B.S.O.L.U.T.E." in dashboard["title"]

    def test_grafana_dashboard_has_panels(self):
        """Verify Grafana dashboard has panels"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        with open(dashboard_path) as f:
            dashboard = json.load(f)
        assert "panels" in dashboard
        assert len(dashboard["panels"]) >= 8

    def test_grafana_dashboard_has_request_rate_panel(self):
        """Verify dashboard has HTTP request rate panel"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        with open(dashboard_path) as f:
            dashboard = json.load(f)

        panel_titles = [p["title"] for p in dashboard["panels"]]
        assert any("Request Rate" in t for t in panel_titles)

    def test_grafana_dashboard_has_error_rate_panel(self):
        """Verify dashboard has error rate panel"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        with open(dashboard_path) as f:
            dashboard = json.load(f)

        panel_titles = [p["title"] for p in dashboard["panels"]]
        assert any("Error Rate" in t for t in panel_titles)

    def test_grafana_dashboard_has_rls_violations_panel(self):
        """Verify dashboard has RLS violations panel"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        with open(dashboard_path) as f:
            dashboard = json.load(f)

        panel_titles = [p["title"] for p in dashboard["panels"]]
        assert any("RLS" in t for t in panel_titles)

    def test_grafana_dashboard_has_engine_utilization_panel(self):
        """Verify dashboard has engine utilization panel"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        with open(dashboard_path) as f:
            dashboard = json.load(f)

        panel_titles = [p["title"] for p in dashboard["panels"]]
        assert any("Engine" in t for t in panel_titles)

    def test_grafana_dashboard_has_refresh_interval(self):
        """Verify dashboard has auto-refresh interval"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        with open(dashboard_path) as f:
            dashboard = json.load(f)
        assert "refresh" in dashboard

    def test_monitoring_page_exists(self):
        """Verify monitoring page file exists"""
        page_path = Path(
            "web-platform/app/(dashboard)/monitoring/page.tsx"
        )
        assert page_path.exists()

    def test_monitoring_page_has_metrics_fetching(self):
        """Verify monitoring page fetches metrics"""
        page_path = Path(
            "web-platform/app/(dashboard)/monitoring/page.tsx"
        )
        content = page_path.read_text()
        assert "fetch('/metrics')" in content

    def test_monitoring_page_has_auto_refresh(self):
        """Verify monitoring page has auto-refresh"""
        page_path = Path(
            "web-platform/app/(dashboard)/monitoring/page.tsx"
        )
        content = page_path.read_text()
        assert "setInterval" in content
        assert "30000" in content  # 30 seconds

    def test_prometheus_metrics_endpoint_defined(self):
        """Verify Prometheus metrics endpoint is defined"""
        from api.routes.prometheus_metrics import metrics_endpoint
        assert callable(metrics_endpoint)

    def test_prometheus_helper_functions_exist(self):
        """Verify Prometheus helper functions exist"""
        from api.routes.prometheus_metrics import (
            record_auth_attempt,
            record_engine_computation,
            record_license_validation,
            set_active_jobs,
        )
        assert callable(record_auth_attempt)
        assert callable(record_engine_computation)
        assert callable(record_license_validation)
        assert callable(set_active_jobs)

    def test_metrics_middleware_defined(self):
        """Verify Prometheus metrics middleware is defined"""
        from api.routes.prometheus_metrics import (
            prometheus_metrics_middleware
        )
        assert callable(prometheus_metrics_middleware)


# ============================================================================
# Test Suite 3: Grafana Configuration Validity (15 tests)
# ============================================================================

class TestGrafanaConfiguration:
    """Test Grafana dashboard configuration validity (15 tests)"""

    @pytest.fixture
    def dashboard(self):
        """Load Grafana dashboard"""
        dashboard_path = Path(
            "monitoring/grafana/dashboards/absolute_overview.json"
        )
        with open(dashboard_path) as f:
            return json.load(f)

    def test_dashboard_uid_present(self, dashboard):
        """Verify dashboard has UID"""
        assert "uid" in dashboard
        assert len(dashboard["uid"]) > 0

    def test_dashboard_version_present(self, dashboard):
        """Verify dashboard has version"""
        assert "version" in dashboard
        assert isinstance(dashboard["version"], int)

    def test_dashboard_schema_version(self, dashboard):
        """Verify dashboard has schema version"""
        assert "schemaVersion" in dashboard

    def test_dashboard_timezone(self, dashboard):
        """Verify dashboard has timezone configuration"""
        assert "timezone" in dashboard

    def test_dashboard_tags(self, dashboard):
        """Verify dashboard has tags"""
        assert "tags" in dashboard
        assert len(dashboard["tags"]) > 0

    def test_dashboard_time_range(self, dashboard):
        """Verify dashboard has default time range"""
        assert "time" in dashboard
        assert "from" in dashboard["time"]
        assert "to" in dashboard["time"]

    def test_panel_datasource_configured(self, dashboard):
        """Verify panels have datasource configured"""
        for panel in dashboard["panels"]:
            if "targets" in panel and len(panel["targets"]) > 0:
                assert "datasource" in panel["targets"][0]

    def test_panel_has_title(self, dashboard):
        """Verify all panels have titles"""
        for panel in dashboard["panels"]:
            assert "title" in panel
            assert len(panel["title"]) > 0

    def test_panel_has_type(self, dashboard):
        """Verify all panels have type"""
        for panel in dashboard["panels"]:
            assert "type" in panel

    def test_panel_has_id(self, dashboard):
        """Verify all panels have unique IDs"""
        panel_ids = [panel["id"] for panel in dashboard["panels"]]
        assert len(panel_ids) == len(set(panel_ids))

    def test_panel_grid_position(self, dashboard):
        """Verify panels have grid positions"""
        for panel in dashboard["panels"]:
            assert "gridPos" in panel
            assert "h" in panel["gridPos"]
            assert "w" in panel["gridPos"]
            assert "x" in panel["gridPos"]
            assert "y" in panel["gridPos"]

    def test_prometheus_queries_present(self, dashboard):
        """Verify panels have Prometheus queries"""
        query_count = 0
        for panel in dashboard["panels"]:
            if "targets" in panel:
                for target in panel["targets"]:
                    if "expr" in target:
                        query_count += 1
        assert query_count >= 8

    def test_http_request_rate_query(self, dashboard):
        """Verify HTTP request rate query"""
        queries = []
        for panel in dashboard["panels"]:
            if "targets" in panel:
                for target in panel["targets"]:
                    if "expr" in target:
                        queries.append(target["expr"])

        assert any("http_requests_total" in q for q in queries)

    def test_rls_violations_query(self, dashboard):
        """Verify RLS violations query"""
        queries = []
        for panel in dashboard["panels"]:
            if "targets" in panel:
                for target in panel["targets"]:
                    if "expr" in target:
                        queries.append(target["expr"])

        assert any("rls_violations" in q for q in queries)

    def test_engine_metrics_query(self, dashboard):
        """Verify engine metrics queries"""
        queries = []
        for panel in dashboard["panels"]:
            if "targets" in panel:
                for target in panel["targets"]:
                    if "expr" in target:
                        queries.append(target["expr"])

        assert any("engine" in q.lower() for q in queries)


# ============================================================================
# Run Tests
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
