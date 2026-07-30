"""A.B.S.O.L.U.T.E. - Load Testing with Locust

Production load testing suite for API performance validation.
Tests baseline, normal, peak, and stress scenarios.

Author: Chief Architect
Date: 18 квітня 2026
Status: PRODUCTION READY

Usage:
    # Install locust
    pip install locust

    # Run web UI
    locust -f tests/performance/load_test_locust.py --host=http://localhost:8000

    # Run headless (baseline test)
    locust -f tests/performance/load_test_locust.py \
        --host=http://localhost:8000 \
        --headless \
        -u 100 \
        -r 10 \
        --run-time 60s \
        --csv results/baseline

    # Run stress test
    locust -f tests/performance/load_test_locust.py \
        --host=http://localhost:8000 \
        --headless \
        -u 1000 \
        -r 100 \
        --run-time 300s \
        --csv results/stress
"""

import time
import json
from locust import HttpUser, task, between, events
from typing import Optional


class APIUser(HttpUser):
    """Simulated API user for load testing."""

    # Wait between 1-3 seconds between tasks
    wait_time = between(1, 3)

    # Authentication token (set via on_start)
    auth_token: Optional[str] = None
    test_job_id: Optional[str] = None

    def on_start(self):
        """Called when a simulated user starts."""
        # Login to get auth token
        response = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "test@example.com",
                "password": "TestPassword123!",
            },
        )

        if response.status_code == 200:
            data = response.json()
            self.auth_token = data.get("access_token")
        else:
            print(f"Login failed: {response.status_code}")

    @task(10)
    def health_check(self):
        """Test health endpoint (most common)."""
        self.client.get("/health")

    @task(8)
    def get_compute_jobs(self):
        """List compute jobs."""
        headers = {}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"

        self.client.get(
            "/api/v1/compute/jobs?limit=10&offset=0",
            headers=headers,
            name="/api/v1/compute/jobs",
        )

    @task(7)
    def get_engine_status(self):
        """Get engine status."""
        self.client.get(
            "/api/v1/compute/engines/status",
            name="/api/v1/compute/engines/status",
        )

    @task(5)
    def create_compute_job(self):
        """Create a new compute job."""
        if not self.auth_token:
            return

        headers = {"Authorization": f"Bearer {self.auth_token}"}

        response = self.client.post(
            "/api/v1/compute/jobs",
            headers=headers,
            json={
                "problem_type": "optimization",
                "qubit_count": 1000,
                "algorithm_params": {"iterations": 100},
                "performance_priority": "balanced",
                "target": 1.0,
            },
            name="/api/v1/compute/jobs POST",
        )

        if response.status_code == 200:
            data = response.json()
            self.test_job_id = data.get("job_id")

    @task(4)
    def get_job_status(self):
        """Get status of a specific job."""
        if not self.auth_token or not self.test_job_id:
            return

        headers = {"Authorization": f"Bearer {self.auth_token}"}

        self.client.get(
            f"/api/v1/compute/jobs/{self.test_job_id}",
            headers=headers,
            name="/api/v1/compute/jobs/[job_id]",
        )

    @task(3)
    def run_benchmark(self):
        """Run performance benchmark."""
        headers = {}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"

        self.client.post(
            "/api/v1/compute/benchmark",
            headers=headers,
            json={
                "qubit_count": 1000,
                "iterations": 100,
            },
            name="/api/v1/compute/benchmark",
        )

    @task(2)
    def get_subscription(self):
        """Get current subscription."""
        if not self.auth_token:
            return

        headers = {"Authorization": f"Bearer {self.auth_token}"}

        self.client.get(
            "/api/v1/billing/subscription",
            headers=headers,
            name="/api/v1/billing/subscription",
        )

    @task(2)
    def get_plans(self):
        """Get available plans."""
        self.client.get(
            "/api/v1/billing/plans",
            name="/api/v1/billing/plans",
        )

    @task(1)
    def get_invoices(self):
        """Get invoice history."""
        if not self.auth_token:
            return

        headers = {"Authorization": f"Bearer {self.auth_token}"}

        self.client.get(
            "/api/v1/billing/invoices",
            headers=headers,
            name="/api/v1/billing/invoices",
        )

    @task(1)
    def prometheus_metrics(self):
        """Scrape Prometheus metrics."""
        self.client.get(
            "/metrics",
            name="/metrics",
        )


# ============================================================================
# Custom Event Handlers for Test Reporting
# ============================================================================


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Called when load test starts."""
    print("=" * 80)
    print("A.B.S.O.L.U.T.E. Load Test Started")
    print("=" * 80)
    print(f"Target: {environment.host}")
    print(f"Start Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Called when load test completes."""
    print("\n" + "=" * 80)
    print("A.B.S.O.L.U.T.E. Load Test Completed")
    print("=" * 80)

    # Get statistics
    stats = environment.runner.stats

    print(f"\nTotal Requests: {stats.total.num_requests}")
    print(f"Total Failures: {stats.total.num_failures}")
    print(f"Failure Rate: {(stats.total.num_failures / max(stats.total.num_requests, 1)) * 100:.2f}%")
    print(f"Average Response Time: {stats.total.avg_response_time:.2f}ms")
    print(f"Median Response Time: {stats.total.median_response_time:.2f}ms")
    print(f"95th Percentile: {stats.total.get_response_time_percentile(0.95):.2f}ms")
    print(f"99th Percentile: {stats.total.get_response_time_percentile(0.99):.2f}ms")
    print(f"Requests/sec: {stats.total.current_rps:.2f}")

    print("\nEndpoint Breakdown:")
    for endpoint in stats.entries:
        method, name = endpoint
        endpoint_stats = stats.get(name, method)
        print(
            f"  {method} {name}: "
            f"{endpoint_stats.num_requests} reqs, "
            f"avg={endpoint_stats.avg_response_time:.2f}ms, "
            f"failures={endpoint_stats.num_failures}"
        )

    print("=" * 80)
