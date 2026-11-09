# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Load Test Suite — Locust
Sprint 7: Added SDK telemetry, compute endpoints, unlimited license key.

Usage:
    pip install locust
    locust -f tests/load/locustfile.py --host=http://localhost:8000

    # Headless (CI/CD):
    locust -f tests/load/locustfile.py --host=http://localhost:8000 \
           --headless -u 50 -r 5 -t 60s \
           --csv=tests/load/results/run

Scenarios:
    PublicUser        — ROI + health + benchmark specs          (~38% of load)
    AuthenticatedUser — login + license + billing               (~23%)
    SDKUser           — SDK heartbeat + telemetry report        (~15%)
    PharmaUser        — screen-smiles + vqe + pharma-chem lookup (~15%, added
                         2026-08-03 — fresh-VITAEngine-per-call path, never
                         previously load-tested; see class docstring)
    AdminUser         — admin + metrics                         (~8%)

Performance Targets (Sprint 7):
    Success rate   >99.9%
    Avg response   <500ms   (baseline 100 concurrent)
    P95 response   <1000ms
    Throughput     >500 RPS
"""

import json
import random
import time
from locust import HttpUser, task, between, events
from locust.exception import StopUser


API = "/api/v1"

# Use unlimited tier key for load testing to avoid rate-limit interference
TEST_LICENSE_KEY = "UNLIMITED-TEST-KEY-DEV"

ROI_LOGISTICS_PAYLOAD = {
    "vehicles": 50,
    "deliveries_per_day": 500,
    "avg_distance_km": 75.0,
    "fuel_cost_uah_per_liter": 58.0,
    "fuel_consumption_per_100km": 12.0,
    "driver_hourly_rate_uah": 120.0,
    "working_days_per_month": 22,
}

ROI_FINANCE_PAYLOAD = {
    "transactions_per_day": 5_000,
    "avg_transaction_uah": 1_500.0,
    "current_fraud_rate_pct": 0.4,
    "portfolio_size_uah": 50_000_000.0,
    "current_portfolio_return_pct": 14.0,
}

ROI_GOVERNMENT_PAYLOAD = {
    "annual_budget_uah": 100_000_000.0,
    "departments": 20,
    "current_waste_pct": 18.0,
    "emergency_units": 10,
}

SDK_REPORT_PAYLOAD = {
    "events": [
        {
            "engine": "rust_native",
            "qubits": 1000,
            "batch_size": 10000,
            "duration_ms": 57.3,
            "ops_per_sec": 174_000_000,
            "module": "logistics",
            "success": True,
        }
    ]
}


# ── Public User (no auth) ─────────────────────────────────────────────────────

class PublicUser(HttpUser):
    """
    Potential client exploring ROI + public benchmark.
    Weight: 50% of virtual users.
    """
    weight = 5
    wait_time = between(1, 3)

    @task(5)
    def health_check(self):
        with self.client.get("/health", catch_response=True) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(10)
    def roi_logistics(self):
        with self.client.post(
            f"{API}/roi/logistics",
            json={**ROI_LOGISTICS_PAYLOAD, "vehicles": random.randint(10, 200)},
            catch_response=True,
        ) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(8)
    def roi_finance(self):
        with self.client.post(
            f"{API}/roi/finance",
            json=ROI_FINANCE_PAYLOAD,
            catch_response=True,
        ) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(6)
    def roi_government(self):
        with self.client.post(
            f"{API}/roi/government",
            json=ROI_GOVERNMENT_PAYLOAD,
            catch_response=True,
        ) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(3)
    def benchmark_specs(self):
        with self.client.get(f"{API}/benchmark/specs", catch_response=True) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(2)
    def benchmark_quick(self):
        with self.client.get(
            f"{API}/benchmark/quick",
            name=f"{API}/benchmark/quick",
            catch_response=True,
        ) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(3)
    def sdk_version(self):
        """Public SDK version check — no auth required."""
        with self.client.get(f"{API}/sdk/version", catch_response=True) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")


# ── SDK User — client SDK running on customer server ─────────────────────────

class SDKUser(HttpUser):
    """
    Simulates A.B.S.O.L.U.T.E. SDK installed on a customer server.
    Sends periodic heartbeats and computation reports.
    Weight: 20% of virtual users.
    """
    weight = 2
    wait_time = between(3, 8)

    def on_start(self):
        self.license_key = TEST_LICENSE_KEY
        self.sdk_version = "1.0.0"
        self._sdk_headers = {"X-License-Key": self.license_key}

    @task(5)
    def heartbeat(self):
        """SDK license heartbeat — most frequent SDK call."""
        with self.client.post(
            f"{API}/sdk/heartbeat",
            json={
                "sdk_version": self.sdk_version,
                "server_fingerprint": "sha256:abc123def456",
                "uptime_seconds": random.randint(3600, 86400),
            },
            headers=self._sdk_headers,
            name=f"{API}/sdk/heartbeat",
            catch_response=True,
        ) as r:
            if r.status_code == 200:
                data = r.json()
                if data.get("update_available"):
                    self.sdk_version = data.get("latest_sdk_version", self.sdk_version)
            elif r.status_code == 403:
                r.failure("License invalid")
            else:
                r.failure(f"HTTP {r.status_code}")

    @task(8)
    def report_computations(self):
        """Batch computation report — main telemetry payload."""
        engines = ["rust_native", "wasm_log_tensor", "wasm_unlimited"]
        modules = ["logistics", "finance", "defense", "pharma", "government"]
        events = [
            {
                "engine": random.choice(engines),
                "qubits": random.choice([500, 1000, 1023, 100_000, 1_000_000]),
                "batch_size": random.choice([100, 1000, 10000]),
                "duration_ms": round(random.uniform(10, 500), 1),
                "ops_per_sec": random.randint(1_000_000, 174_000_000),
                "module": random.choice(modules),
                "success": True,
            }
            for _ in range(random.randint(1, 10))
        ]
        with self.client.post(
            f"{API}/sdk/report",
            json={"events": events},
            headers=self._sdk_headers,
            name=f"{API}/sdk/report",
            catch_response=True,
        ) as r:
            if r.status_code not in (200, 403):
                r.failure(f"HTTP {r.status_code}")

    @task(1)
    def report_error(self):
        """SDK error report — rare."""
        with self.client.post(
            f"{API}/sdk/error",
            json={
                "error_type": "EngineTimeout",
                "message": "WASM engine warm-up timeout",
                "engine": "wasm_log_tensor",
                "qubits": 1_000_000,
                "sdk_version": self.sdk_version,
            },
            headers=self._sdk_headers,
            name=f"{API}/sdk/error",
            catch_response=True,
        ) as r:
            if r.status_code not in (200, 403):
                r.failure(f"HTTP {r.status_code}")


# ── Pharma User — hits the no-shared-cache VITAEngine path ───────────────────
#
# engines/pharma_adapter.py::PharmaEngineAdapter.new_engine() deliberately
# creates a fresh VITAEngine per call (no shared cache — cross-tenant
# confidentiality, session 222), unlike chemistry's singleton+LRU(256). This
# is the worst-case concurrency path in the whole API and had never been
# load-tested before this file gained this class.

PHARMA_SMILES = [
    "CC(=O)OC1=CC=CC=C1C(=O)O",       # Aspirin
    "CC(C)Cc1ccc(cc1)C(C)C(=O)O",     # Ibuprofen
    "CC(=O)Nc1ccc(O)cc1",             # Paracetamol
]

PHARMA_VQE_MOLECULES = ["H2", "LiH", "H2O", "BeH2"]


class PharmaUser(HttpUser):
    """
    Drug-discovery client hitting screen-smiles / vqe / pharma-chem lookup.

    screen-smiles and vqe (api/routes/pharma.py) route through
    PharmaEngineAdapter.new_engine() -- a fresh, uncached VITAEngine per
    request (session 222, cross-tenant confidentiality). pharma-chem/lookup
    (api/routes/pharma_chem.py) does NOT -- it uses its own process-wide
    singleton (_get_engine()), same pattern as chemistry.py. Its tail
    latency comes from a different source entirely: real, uncached PubChem
    network round-trips on a cache miss (see docs/reports/
    LOAD_TEST_PHARMA_20260803.md's 2026-08-04 correction -- an earlier
    version of this docstring wrongly attributed lookup's latency to the
    same cause as the other two).
    """
    weight = 2
    wait_time = between(2, 6)

    def on_start(self):
        self._headers = {"X-License-Key": TEST_LICENSE_KEY}

    @task(6)
    def screen_smiles(self):
        with self.client.post(
            f"{API}/pharma/screen-smiles",
            json={
                "compounds": PHARMA_SMILES,
                "target_protein": "COX-2",
                "top_hits": 10,
            },
            headers=self._headers,
            name=f"{API}/pharma/screen-smiles",
            catch_response=True,
        ) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(2)
    def vqe(self):
        with self.client.post(
            f"{API}/pharma/vqe",
            json={
                "molecule": random.choice(PHARMA_VQE_MOLECULES),
                "basis_set": "sto-3g",
                "max_iterations": 50,
            },
            headers=self._headers,
            name=f"{API}/pharma/vqe",
            timeout=30,
            catch_response=True,
        ) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(3)
    def pharma_chem_lookup(self):
        with self.client.post(
            f"{API}/pharma-chem/lookup",
            json={"molecule": random.choice(["Ibuprofen", "Aspirin", "Paracetamol"])},
            headers=self._headers,
            name=f"{API}/pharma-chem/lookup",
            catch_response=True,
        ) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")


# ── Authenticated User ────────────────────────────────────────────────────────

class AuthenticatedUser(HttpUser):
    """
    Paying client: dashboard usage — license, billing, subscription.
    Weight: 25% of virtual users.
    """
    weight = 3
    wait_time = between(2, 5)

    def on_start(self):
        self.token = None
        self.license_key = TEST_LICENSE_KEY

        resp = self.client.post(
            f"{API}/auth/login",
            json={"user_id": "admin", "password": "Admin123!"},
        )
        if resp.status_code == 200:
            data = resp.json()
            self.token = data.get("access_token")
        else:
            raise StopUser()

    def _headers(self):
        h = {"X-License-Key": self.license_key}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    @task(4)
    def get_profile(self):
        with self.client.get(
            f"{API}/auth/me", headers=self._headers(), catch_response=True
        ) as r:
            if r.status_code not in (200, 401):
                r.failure(f"HTTP {r.status_code}")

    @task(8)
    def roi_logistics(self):
        with self.client.post(
            f"{API}/roi/logistics",
            json={**ROI_LOGISTICS_PAYLOAD, "vehicles": random.randint(10, 200)},
            headers=self._headers(),
            catch_response=True,
        ) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(5)
    def get_license_info(self):
        with self.client.get(
            f"{API}/license/info",
            headers=self._headers(),
            catch_response=True,
        ) as r:
            if r.status_code not in (200, 404, 400):
                r.failure(f"HTTP {r.status_code}")

    @task(5)
    def get_license_usage(self):
        with self.client.get(
            f"{API}/license/usage",
            headers=self._headers(),
            catch_response=True,
        ) as r:
            if r.status_code not in (200, 404, 400):
                r.failure(f"HTTP {r.status_code}")

    @task(3)
    def get_subscription(self):
        with self.client.get(
            f"{API}/billing/subscription",
            headers=self._headers(),
            catch_response=True,
        ) as r:
            if r.status_code not in (200, 404, 503):
                r.failure(f"HTTP {r.status_code}")

    @task(2)
    def get_billing_plans(self):
        with self.client.get(
            f"{API}/billing/plans",
            headers=self._headers(),
            catch_response=True,
        ) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(3)
    def get_audit_log(self):
        with self.client.get(
            f"{API}/license/audit-log",
            headers=self._headers(),
            catch_response=True,
        ) as r:
            if r.status_code not in (200, 404, 400):
                r.failure(f"HTTP {r.status_code}")


# ── Admin User ────────────────────────────────────────────────────────────────

class AdminUser(HttpUser):
    """
    Admin operations: health, metrics, system monitoring.
    Weight: 5% of virtual users.
    """
    weight = 1
    wait_time = between(5, 12)

    def on_start(self):
        self.token = None
        resp = self.client.post(
            f"{API}/auth/login",
            json={"user_id": "admin", "password": "Admin123!"},
        )
        if resp.status_code == 200:
            self.token = resp.json().get("access_token")
        else:
            raise StopUser()

    def _headers(self):
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    @task(5)
    def health_check(self):
        with self.client.get("/health", catch_response=True) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")

    @task(4)
    def metrics(self):
        with self.client.get("/metrics", catch_response=True) as r:
            if r.status_code not in (200, 404):
                r.failure(f"HTTP {r.status_code}")

    @task(3)
    def admin_health(self):
        with self.client.get(
            f"{API}/admin/health",
            headers=self._headers(),
            catch_response=True,
        ) as r:
            if r.status_code not in (200, 401, 403):
                r.failure(f"HTTP {r.status_code}")

    @task(2)
    def admin_analytics(self):
        with self.client.get(
            f"{API}/admin/analytics/overview",
            headers=self._headers(),
            catch_response=True,
        ) as r:
            if r.status_code not in (200, 401, 403):
                r.failure(f"HTTP {r.status_code}")

    @task(1)
    def benchmark_quick(self):
        with self.client.get(
            f"{API}/benchmark/quick",
            headers=self._headers(),
            name=f"{API}/benchmark/quick [admin]",
            timeout=30,
            catch_response=True,
        ) as r:
            if r.status_code not in (200, 403):
                r.failure(f"HTTP {r.status_code}")


# ── Event hooks ───────────────────────────────────────────────────────────────

@events.request.add_listener
def on_request(request_type, name, response_time, response_length,
               exception, context, **kwargs):
    """Log slow requests (>1s) and 429s for investigation."""
    if response_time > 1000:
        print(f"SLOW [{request_type}] {name}: {response_time:.0f}ms")


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    print("=" * 60)
    print("A.B.S.O.L.U.T.E. Sprint 7 Load Test")
    print(f"Target: {environment.host}")
    print(f"License key: {TEST_LICENSE_KEY[:12]}...")
    print("=" * 60)


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    stats = environment.stats.total
    avg = stats.avg_response_time
    p95 = stats.get_response_time_percentile(0.95)
    rps = stats.current_rps
    fail_pct = (stats.num_failures / stats.num_requests * 100) if stats.num_requests else 0

    avg_ok  = "✅" if avg  < 500   else "❌"
    p95_ok  = "✅" if p95  < 1000  else "❌"
    rps_ok  = "✅" if rps  > 500   else "❌"
    fail_ok = "✅" if fail_pct < 0.1 else "❌"

    print("\n" + "=" * 60)
    print("A.B.S.O.L.U.T.E. Sprint 7 Load Test Results")
    print(f"  Total requests : {stats.num_requests}")
    print(f"  Failures       : {stats.num_failures} ({fail_pct:.2f}%) {fail_ok}")
    print(f"  Avg response   : {avg:.0f}ms  (target <500ms)  {avg_ok}")
    print(f"  P95 response   : {p95:.0f}ms  (target <1000ms) {p95_ok}")
    print(f"  RPS            : {rps:.1f}    (target >500 RPS) {rps_ok}")
    print("=" * 60)
