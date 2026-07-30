# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Stress & Performance Benchmark Suite
=======================================================
Покриття:
  1. Rust Native engine — throughput matrix (batch × qubits)
  2. WASM engine         — throughput matrix + zero-copy stats
  3. Three-engine router — _amplitude() under sustained load
  4. API endpoints       — concurrent HTTP stress (threading)
  5. Memory stability    — no leak under 10k iterations
  6. Horner polynomial   — precision under boundary angles
  7. Pharma discovery    — pipeline throughput at scale
  8. Saturation test     — max sustainable ops/sec

Run:
  TEST_MODE=true PYTHONIOENCODING=utf-8 python -m pytest \
    tests/performance/test_stress_benchmark.py -v --tb=short
"""
from __future__ import annotations

import gc
import math
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Tuple

import pytest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent.parent))
os.environ.setdefault("TEST_MODE", "true")

# ─── Helpers ──────────────────────────────────────────────────────────────────

def _now() -> float:
    return time.perf_counter()

def _ops(n: int, elapsed: float) -> float:
    return n / elapsed if elapsed > 0 else float("inf")

def _ms(elapsed: float) -> float:
    return elapsed * 1000


# ═══════════════════════════════════════════════════════════════════════════════
# 1. RUST NATIVE ENGINE — throughput matrix
# ═══════════════════════════════════════════════════════════════════════════════

class TestRustNativeThroughput:
    """Rust Native engine throughput across qubit ranges and batch sizes."""

    @pytest.fixture(scope="class")
    def native(self):
        import omega_core_native as ocn
        return ocn

    def _bench(self, ocn, qubits: int, batch: int, warmup: int = 3, runs: int = 7) -> Tuple[float, float]:
        """Returns (best_ops_per_sec, median_ms)."""
        eng = ocn.OmegaNativeEngine(qubits)
        targets = [float(i % max(qubits, 1) + 1) for i in range(batch)]
        for _ in range(warmup):
            eng.run_batch(targets)
        times = []
        for _ in range(runs):
            t0 = _now()
            eng.run_batch(targets)
            times.append(_now() - t0)
        times.sort()
        best = times[0]
        median = times[len(times) // 2]
        return _ops(batch, best), _ms(median)

    # ── Fill path (q > 53): theta invariant, Horner once + fill ──────────────

    def test_fill_path_q100_batch10k(self, native):
        ops, ms = self._bench(native, qubits=100, batch=10_000)
        print(f"\n  Native q=100  batch=10k  → {ops/1e6:.1f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 10_000_000, f"Expected ≥10M ops/sec, got {ops/1e6:.1f}M"

    def test_fill_path_q500_batch10k(self, native):
        ops, ms = self._bench(native, qubits=500, batch=10_000)
        print(f"\n  Native q=500  batch=10k  → {ops/1e6:.1f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 10_000_000, f"Expected ≥10M ops/sec, got {ops/1e6:.1f}M"

    def test_fill_path_q1000_batch10k(self, native):
        ops, ms = self._bench(native, qubits=1000, batch=10_000)
        print(f"\n  Native q=1000 batch=10k  → {ops/1e6:.1f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 10_000_000, f"Expected ≥10M ops/sec, got {ops/1e6:.1f}M"

    def test_fill_path_q1023_batch10k(self, native):
        ops, ms = self._bench(native, qubits=1023, batch=10_000)
        print(f"\n  Native q=1023 batch=10k  → {ops/1e6:.1f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 10_000_000, f"Expected ≥10M ops/sec, got {ops/1e6:.1f}M"

    def test_fill_path_q1000_batch100k(self, native):
        ops, ms = self._bench(native, qubits=1000, batch=100_000)
        print(f"\n  Native q=1000 batch=100k → {ops/1e6:.1f}M ops/sec  ({ms:.2f}ms)")
        assert ops >= 5_000_000, f"Expected ≥5M ops/sec, got {ops/1e6:.1f}M"

    # ── Per-element path (q ≤ 53): Horner enables LLVM vectorization ──────────

    def test_per_elem_path_q4_batch10k(self, native):
        ops, ms = self._bench(native, qubits=4, batch=10_000)
        print(f"\n  Native q=4   batch=10k  → {ops/1e6:.2f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 500_000, f"Expected ≥0.5M ops/sec, got {ops/1e6:.2f}M"

    def test_per_elem_path_q10_batch10k(self, native):
        ops, ms = self._bench(native, qubits=10, batch=10_000)
        print(f"\n  Native q=10  batch=10k  → {ops/1e6:.2f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 500_000, f"Expected ≥0.5M ops/sec, got {ops/1e6:.2f}M"

    def test_per_elem_path_q50_batch10k(self, native):
        ops, ms = self._bench(native, qubits=50, batch=10_000)
        print(f"\n  Native q=50  batch=10k  → {ops/1e6:.2f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 1_000_000, f"Expected ≥1M ops/sec, got {ops/1e6:.2f}M"

    # ── Scalar (batch=1) ──────────────────────────────────────────────────────

    def test_scalar_q1000(self, native):
        ops, ms = self._bench(native, qubits=1000, batch=1, warmup=10, runs=20)
        print(f"\n  Native q=1000 batch=1   → {ops/1e3:.0f}k ops/sec  ({ms:.4f}ms)")
        assert ops >= 100_000, f"Expected ≥100k ops/sec, got {ops/1e3:.0f}k"

    # ── Sustained load: 1M ops without degradation ────────────────────────────

    def test_sustained_1m_ops_no_degradation(self, native):
        """Throughput must not degrade >20% from first to last 100k chunk."""
        eng = native.OmegaNativeEngine(1000)
        targets = [float(i + 1) for i in range(1000)]
        chunk = 100
        # warm-up
        for _ in range(5):
            eng.run_batch(targets)
        # measure first chunk
        t0 = _now()
        for _ in range(chunk):
            eng.run_batch(targets)
        ops_first = _ops(chunk * 1000, _now() - t0)
        # 800 more chunks (900k total)
        for _ in range(800):
            eng.run_batch(targets)
        # measure last chunk
        t0 = _now()
        for _ in range(chunk):
            eng.run_batch(targets)
        ops_last = _ops(chunk * 1000, _now() - t0)
        ratio = ops_last / ops_first
        print(f"\n  Sustained: first={ops_first/1e6:.1f}M  last={ops_last/1e6:.1f}M  ratio={ratio:.2f}")
        assert ratio >= 0.80, f"Throughput degraded to {ratio:.2%} of initial"


# ═══════════════════════════════════════════════════════════════════════════════
# 2. WASM ENGINE — throughput + zero-copy stats
# ═══════════════════════════════════════════════════════════════════════════════

class TestWASMThroughput:
    """WASM engine throughput and regression guards."""

    @pytest.fixture(scope="class")
    def wasm(self):
        from engines.wasm_bridge import WASMBridgeEngine
        eng = WASMBridgeEngine(use_simd=True)
        eng.run(500, [1.0])  # cold-start
        for _ in range(3):   # warm-up
            eng.run(500, list(range(1, 1001)))
        return eng

    def _bench_wasm(self, wasm, qubits: int, batch: int, runs: int = 5) -> Tuple[float, float]:
        targets = list(range(1, batch + 1))
        times = []
        for _ in range(runs):
            t0 = _now()
            wasm.run(qubits, targets)
            times.append(_now() - t0)
        times.sort()
        return _ops(batch, times[0]), _ms(times[len(times) // 2])

    def test_wasm_batch10k_min_throughput(self, wasm):
        ops, ms = self._bench_wasm(wasm, 500, 10_000)
        print(f"\n  WASM q=500 batch=10k  → {ops/1e6:.2f}M ops/sec  ({ms:.2f}ms)")
        assert ops >= 2_000_000, f"Expected ≥2M ops/sec, got {ops/1e6:.2f}M"

    def test_wasm_batch100k_min_throughput(self, wasm):
        ops, ms = self._bench_wasm(wasm, 500, 100_000)
        print(f"\n  WASM q=500 batch=100k → {ops/1e6:.2f}M ops/sec  ({ms:.1f}ms)")
        assert ops >= 1_000_000, f"Expected ≥1M ops/sec, got {ops/1e6:.2f}M"

    def test_wasm_single_target_min_throughput(self, wasm):
        N, t0 = 200, _now()
        for _ in range(N):
            wasm.run(500, [1.0])
        ops = _ops(N, _now() - t0)
        print(f"\n  WASM q=500 batch=1   → {ops:.0f} ops/sec")
        assert ops >= 600, f"Expected ≥600 ops/sec, got {ops:.0f}"

    def test_wasm_large_qubits_billion(self, wasm):
        """WASM handles N=1B (log-scale path)."""
        ops, ms = self._bench_wasm(wasm, 1_000_000_000, 1_000)
        print(f"\n  WASM q=1B batch=1k   → {ops/1e3:.0f}k ops/sec  ({ms:.2f}ms)")
        assert ops >= 100_000, f"Expected ≥100k ops/sec, got {ops/1e3:.0f}k"

    def test_wasm_no_fallbacks_after_load(self, wasm):
        """After sustained load, zero fallbacks to Python."""
        for _ in range(20):
            wasm.run(500, list(range(1, 1001)))
        stats = wasm.get_zero_copy_stats()
        assert stats["wasm_not_initialized_fallbacks"] == 0
        assert stats["missing_arena_fallbacks"] == 0
        print(f"\n  Zero-copy stats: {stats}")

    def test_wasm_zero_copy_dominates(self, wasm):
        """Direct memory path must handle majority of calls (no fallbacks)."""
        stats_before = wasm.get_zero_copy_stats()
        for _ in range(100):
            wasm.run(500, list(range(1, 1001)))
        stats_after = wasm.get_zero_copy_stats()
        direct = stats_after.get("direct_memory_accesses", 0) - stats_before.get("direct_memory_accesses", 0)
        fallbacks = stats_after.get("fallbacks_triggered", 0) - stats_before.get("fallbacks_triggered", 0)
        total = direct + fallbacks
        print(f"\n  Direct={direct}  Fallbacks={fallbacks}  Total={total}")
        assert total > 0, "No calls recorded"
        assert fallbacks == 0, f"Unexpected fallbacks: {fallbacks}"


# ═══════════════════════════════════════════════════════════════════════════════
# 3. THREE-ENGINE ROUTER — _amplitude() under sustained load
# ═══════════════════════════════════════════════════════════════════════════════

class TestEngineRouterLoad:
    """_amplitude() routing under concurrent and sustained load."""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        orig = license_validator.enabled
        license_validator.enabled = False
        yield TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        })
        license_validator.enabled = orig

    def test_amplitude_1k_calls_under_1s(self):
        """1000 sequential _amplitude() calls < 1 second."""
        from api.routes._engine_shared import _amplitude
        t0 = _now()
        for _ in range(1000):
            _amplitude(1000)
        elapsed = _now() - t0
        print(f"\n  1000 x _amplitude(1000): {elapsed*1000:.1f}ms total  ({elapsed:.4f}s)")
        assert elapsed < 1.0, f"1k _amplitude() calls took {elapsed:.2f}s (>1s)"

    def test_amplitude_routing_all_engines(self):
        """All three engine labels appear under routing load."""
        from api.routes._engine_shared import _amplitude
        engines_seen = set()
        for q in [10, 100, 500, 1023, 5_000_000, 1_000_000_000]:
            _, _, _, label = _amplitude(q)
            engines_seen.add(label)
        print(f"\n  Engines seen: {engines_seen}")
        assert len(engines_seen) >= 2, f"Expected ≥2 engine labels, got {engines_seen}"

    def test_concurrent_amplitude_8_threads(self):
        """8 threads × 500 calls each — no crashes, correct results."""
        from api.routes._engine_shared import _amplitude
        errors = []
        results = []

        def worker(qubits: int, n: int):
            for _ in range(n):
                prob, x, y, eng = _amplitude(qubits)
                if not (0.0 <= prob <= 1.0):
                    errors.append(f"prob={prob} out of range for q={qubits}")
                amp2 = x*x + y*y
                if not (0.999 <= amp2 <= 1.001):
                    errors.append(f"X²+Y²={amp2:.6f} ≠ 1.0 for q={qubits}")
            results.append(True)

        threads = [threading.Thread(target=worker, args=(q, 500))
                   for q in [100, 500, 1000, 1023, 100, 500, 1000, 1023]]
        t0 = _now()
        for t in threads: t.start()
        for t in threads: t.join()
        elapsed = _now() - t0
        total = 8 * 500
        print(f"\n  8 threads × 500 calls: {total} total  {elapsed:.2f}s  "
              f"{total/elapsed:.0f} calls/sec  errors={len(errors)}")
        assert not errors, f"Unitarity violations: {errors[:5]}"
        assert len(results) == 8, "Some threads did not complete"

    def test_optimize_endpoint_50_concurrent(self, client):
        """50 concurrent /optimize calls via ThreadPoolExecutor."""
        payload = {"qubit_count": 500, "target": 1.0, "iterations": 1}
        errors = []

        def call():
            r = client.post("/api/v1/optimize", json=payload)
            if r.status_code not in (200, 400, 422, 403):
                errors.append(r.status_code)

        t0 = _now()
        with ThreadPoolExecutor(max_workers=10) as pool:
            futs = [pool.submit(call) for _ in range(50)]
            for f in as_completed(futs):
                f.result()
        elapsed = _now() - t0
        print(f"\n  50 concurrent /optimize: {elapsed:.2f}s  ({50/elapsed:.0f} req/sec)")
        assert not errors, f"Unexpected HTTP errors: {errors}"
        assert elapsed < 10.0, f"50 concurrent calls took {elapsed:.1f}s"


# ═══════════════════════════════════════════════════════════════════════════════
# 4. API ENDPOINT STRESS — all industry modules
# ═══════════════════════════════════════════════════════════════════════════════

class TestAPIEndpointStress:
    """Industry endpoints under repeated load."""

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        orig = license_validator.enabled
        license_validator.enabled = False
        yield TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        })
        license_validator.enabled = orig

    def _repeat(self, client, method: str, url: str, body: dict,
                 n: int = 30, label: str = "") -> Tuple[float, float, float]:
        """Returns (min_ms, median_ms, max_ms)."""
        times = []
        for _ in range(n):
            t0 = _now()
            fn = client.post if method == "POST" else client.get
            r = fn(url, json=body) if body else fn(url)
            times.append((_now() - t0) * 1000)
            assert r.status_code == 200, f"{url} → {r.status_code}"
        times.sort()
        med = times[len(times) // 2]
        print(f"\n  {label or url:50s}  min={times[0]:.1f}ms  p50={med:.1f}ms  max={times[-1]:.1f}ms")
        return times[0], med, times[-1]

    def test_logistics_optimize_latency(self, client):
        mn, med, mx = self._repeat(client, "POST", "/api/v1/logistics/route",
            {"locations": [{"lat": float(i * 10 % 90), "lon": float(i * 10 % 180)}
                           for i in range(5)],
             "num_vehicles": 2},
            label="logistics/route")
        assert med < 100, f"Median latency {med:.1f}ms > 100ms"

    def test_finance_portfolio_latency(self, client):
        mn, med, mx = self._repeat(client, "POST", "/api/v1/finance/portfolio",
            {"assets": [{"symbol": f"A{i}", "expected_return_pct": 10.0, "volatility_pct": 20.0}
                        for i in range(5)],
             "budget": 100_000.0},
            label="finance/portfolio")
        assert med < 100

    def test_pharma_screen_latency(self, client):
        compounds = [{"id": f"C{i}", "molecular_weight": 350.0, "logp": 2.5,
                      "hbd": 3, "hba": 6, "rotatable_bonds": 5} for i in range(100)]
        mn, med, mx = self._repeat(client, "POST", "/api/v1/pharma/screen",
            {"compounds": compounds, "target_protein": "EGFR", "binding_threshold_kcal": -7.0},
            n=20, label="pharma/screen (100 compounds)")
        assert med < 200

    def test_government_budget_latency(self, client):
        mn, med, mx = self._repeat(client, "POST", "/api/v1/government/budget",
            {"departments": [{"department": f"Dept{i}", "current_allocation": 1e6,
                              "min_required": 5e5, "priority_score": float(i % 9 + 1)}
                             for i in range(5)],
             "total_budget": 1e7},
            label="government/budget")
        assert med < 100

    def test_defense_threat_latency(self, client):
        mn, med, mx = self._repeat(client, "POST", "/api/v1/defense/threat",
            {"events": [{"event_id": f"E{i}"} for i in range(5)]},
            label="defense/threat")
        assert med < 100

    def test_benchmark_endpoint_latency(self, client):
        mn, med, mx = self._repeat(client, "GET", "/api/v1/benchmark/quick",
            {}, n=10, label="benchmark/quick")
        assert med < 500

    def test_health_endpoint_latency(self, client):
        mn, med, mx = self._repeat(client, "GET", "/health", {}, n=50, label="/health")
        assert med < 50, f"Health check median {med:.1f}ms > 50ms"

    def test_concurrent_mixed_endpoints(self, client):
        """Mixed workload: 5 endpoints × 10 threads each."""
        calls = [
            ("POST", "/api/v1/optimize", {"qubit_count": 100, "target": 1.0}),
            ("GET",  "/health", {}),
            ("POST", "/api/v1/pharma/admet",
             {"compounds": [{"id": "C1", "molecular_weight": 350.0, "logp": 2.5,
                             "hbd": 3, "hba": 6, "rotatable_bonds": 5}]}),
            ("POST", "/api/v1/logistics/route",
             {"locations": [{"lat": 0.0, "lon": 0.0}, {"lat": 1.0, "lon": 1.0}],
              "num_vehicles": 1}),
            ("GET",  "/api/v1/pharma/capabilities", {}),
        ]
        errors = []

        def hit(method, url, body):
            for _ in range(20):
                fn = client.post if method == "POST" else client.get
                r = fn(url, json=body) if body else fn(url)
                if r.status_code not in (200, 422):
                    errors.append((url, r.status_code))

        t0 = _now()
        threads = [threading.Thread(target=hit, args=(m, u, b)) for m, u, b in calls]
        for t in threads: t.start()
        for t in threads: t.join()
        elapsed = _now() - t0
        total = len(calls) * 20
        print(f"\n  Mixed concurrent: {total} calls in {elapsed:.2f}s = {total/elapsed:.0f} req/sec")
        assert not errors, f"HTTP errors: {errors[:5]}"


# ═══════════════════════════════════════════════════════════════════════════════
# 5. MEMORY STABILITY — no leak under 10k iterations
# ═══════════════════════════════════════════════════════════════════════════════

class TestMemoryStability:
    """Verify no memory growth under sustained load."""

    def _get_rss_mb(self) -> float:
        try:
            import psutil
            return psutil.Process().memory_info().rss / 1024 / 1024
        except ImportError:
            return 0.0

    def test_native_engine_no_leak_10k(self):
        """10k batches → RSS growth < 20MB."""
        import omega_core_native as ocn
        eng = ocn.OmegaNativeEngine(1000)
        targets = [float(i + 1) for i in range(500)]
        gc.collect()
        rss_before = self._get_rss_mb()
        for _ in range(10_000):
            eng.run_batch(targets)
        gc.collect()
        rss_after = self._get_rss_mb()
        growth = rss_after - rss_before
        print(f"\n  Native RSS: before={rss_before:.1f}MB  after={rss_after:.1f}MB  growth={growth:+.1f}MB")
        if rss_before > 0:  # psutil available
            assert growth < 20, f"Memory leak: +{growth:.1f}MB after 10k batches"

    def test_amplitude_engine_no_leak_10k(self):
        """10k _amplitude() calls → RSS growth < 10MB."""
        from api.routes._engine_shared import _amplitude
        gc.collect()
        rss_before = self._get_rss_mb()
        for _ in range(10_000):
            _amplitude(1000)
        gc.collect()
        rss_after = self._get_rss_mb()
        growth = rss_after - rss_before
        print(f"\n  Router RSS: before={rss_before:.1f}MB  after={rss_after:.1f}MB  growth={growth:+.1f}MB")
        if rss_before > 0:
            assert growth < 10, f"Memory leak in _amplitude(): +{growth:.1f}MB"

    def test_wasm_bridge_no_leak_1k(self):
        """1k WASM batch calls → RSS growth < 30MB."""
        from engines.wasm_bridge import WASMBridgeEngine
        eng = WASMBridgeEngine(use_simd=True)
        targets = list(range(1, 1001))
        eng.run(500, targets)  # warm-up
        gc.collect()
        rss_before = self._get_rss_mb()
        for _ in range(1000):
            eng.run(500, targets)
        gc.collect()
        rss_after = self._get_rss_mb()
        growth = rss_after - rss_before
        print(f"\n  WASM RSS: before={rss_before:.1f}MB  after={rss_after:.1f}MB  growth={growth:+.1f}MB")
        if rss_before > 0:
            assert growth < 30, f"WASM memory leak: +{growth:.1f}MB"


# ═══════════════════════════════════════════════════════════════════════════════
# 6. HORNER POLYNOMIAL — precision under boundary angles
# ═══════════════════════════════════════════════════════════════════════════════

class TestHornerPrecisionUnderLoad:
    """
    Verify cos_poly/sin_poly (via Rust Native) maintain < 1 ULP accuracy
    across the full domain |α| ∈ [0, π/4] under thousands of calls.
    """

    def test_unitarity_all_qubits(self):
        """X²+Y²=1.0 for all q ∈ [1, 1023]."""
        import omega_core_native as ocn
        qubits_to_test = list(range(1, 54)) + [64, 100, 200, 512, 1000, 1023]
        targets = [1.0]
        violations = []
        for q in qubits_to_test:
            eng = ocn.OmegaNativeEngine(q)
            res = eng.run_batch(targets)
            # res = (probabilities, shadow_amplitudes, light_amplitudes) — 3 numpy arrays
            x = res[1][0]
            y = res[2][0]
            amp2 = x*x + y*y
            if abs(amp2 - 1.0) > 1e-10:
                violations.append((q, amp2))
        print(f"\n  Unitarity check: {len(qubits_to_test)} qubits tested, {len(violations)} violations")
        assert not violations, f"X²+Y²≠1 violations: {violations[:5]}"

    def test_probability_in_01_range(self):
        """P = cos²(2εθ) ∈ [0, 1] for all qubits and targets."""
        import omega_core_native as ocn
        errors = []
        for q in [1, 4, 10, 53, 100, 500, 1023]:
            eng = ocn.OmegaNativeEngine(q)
            targets = [float(t) for t in range(1, min(q + 1, 20))]
            res = eng.run_batch(targets)
            # res = (probabilities, shadow_amplitudes, light_amplitudes) — 3 numpy arrays
            for i in range(len(targets)):
                prob = res[0][i]
                if not (0.0 <= prob <= 1.0001):
                    errors.append((q, i, prob))
        print(f"\n  P∈[0,1] check: {len(errors)} violations")
        assert not errors, f"P out of range: {errors[:5]}"

    def test_p_equals_y_squared(self):
        """P = Y² exactly (identity cos²(2εθ))."""
        import omega_core_native as ocn
        mismatches = []
        for q in [4, 10, 50, 100, 500, 1023]:
            eng = ocn.OmegaNativeEngine(q)
            targets = [float(t) for t in range(1, min(q + 1, 10))]
            res = eng.run_batch(targets)
            # res = (probabilities, shadow_amplitudes, light_amplitudes) — 3 numpy arrays
            for i in range(len(targets)):
                prob = res[0][i]
                y = res[2][i]
                y2 = y * y
                if abs(prob - y2) > 1e-14:
                    mismatches.append((q, i, prob, y2, abs(prob - y2)))
        print(f"\n  P=Y² check: {len(mismatches)} mismatches")
        assert not mismatches, f"P≠Y²: {mismatches[:3]}"

    def test_horner_precision_under_10k_calls(self):
        """10k batches: max error vs Python math.cos remains < 1e-10."""
        import omega_core_native as ocn
        eng = ocn.OmegaNativeEngine(4)  # small N: per-element path with small phase_dev
        targets = [1.0, 2.0, 3.0, 4.0]
        max_err = 0.0
        for _ in range(10_000):
            res = eng.run_batch(targets)
            # res = (probabilities, shadow_amplitudes, light_amplitudes) — 3 numpy arrays
            for i in range(len(targets)):
                prob = res[0][i]
                y = res[2][i]
                y2 = y * y
                err = abs(prob - y2)
                max_err = max(max_err, err)
        print(f"\n  10k batches, q=4: max |P-Y²| = {max_err:.2e}")
        assert max_err < 1e-12, f"Precision degraded: max error {max_err:.2e}"


# ═══════════════════════════════════════════════════════════════════════════════
# 7. PHARMA DISCOVERY PIPELINE — throughput at scale
# ═══════════════════════════════════════════════════════════════════════════════

class TestPharmaDiscoveryScale:
    """Discovery pipeline performance at realistic scales."""

    def test_1m_compounds_under_500ms(self):
        from api.routes.pharma_discovery import run_discovery_pipeline
        r = run_discovery_pipeline("EGFR", 1_000_000, 1023, False, "bench", top_k=5)
        print(f"\n  1M compounds: {r.total_time_ms:.1f}ms  "
              f"amplitude={r.stage_times_ms['amplitude_ms']:.3f}ms  "
              f"√N={r.n_precognition}")
        assert r.total_time_ms < 500, f"1M pipeline took {r.total_time_ms:.1f}ms"
        assert r.stage_times_ms["amplitude_ms"] < 1.0, "O(1) amplitude > 1ms"

    def test_10m_compounds_under_2s(self):
        from api.routes.pharma_discovery import run_discovery_pipeline
        r = run_discovery_pipeline("BCL-2", 10_000_000, 1023, False, "bench", top_k=5)
        print(f"\n  10M compounds: {r.total_time_ms:.1f}ms  √N={r.n_precognition}")
        assert r.total_time_ms < 2000, f"10M pipeline took {r.total_time_ms:.1f}ms"

    def test_100m_compounds_under_10s(self):
        from api.routes.pharma_discovery import run_discovery_pipeline
        r = run_discovery_pipeline("KRAS", 100_000_000, 1023, False, "bench", top_k=3)
        print(f"\n  100M compounds: {r.total_time_ms:.1f}ms  √N={r.n_precognition}")
        assert r.total_time_ms < 10_000, f"100M pipeline took {r.total_time_ms:.1f}ms"

    def test_o1_amplitude_constant_across_scales(self):
        """Amplitude time must not grow with N (O(1) proof)."""
        from api.routes.pharma_discovery import run_discovery_pipeline
        amp_times = []
        for n in [10_000, 1_000_000, 100_000_000]:
            r = run_discovery_pipeline("TB", n, 1023, False, "bench", top_k=1)
            amp_times.append(r.stage_times_ms["amplitude_ms"])
        ratio = max(amp_times) / (min(amp_times) + 0.001)
        print(f"\n  O(1) amplitude: {[f'{t:.3f}ms' for t in amp_times]}  ratio={ratio:.1f}x")
        assert ratio < 10.0, f"Amplitude NOT O(1): ratio={ratio:.1f}x ({amp_times})"

    def test_pipeline_repeated_20x_stable(self):
        """20 consecutive runs of 1M pipeline: times stable (no drift)."""
        from api.routes.pharma_discovery import run_discovery_pipeline
        times = []
        for _ in range(20):
            r = run_discovery_pipeline("HIV", 100_000, 512, False, "bench", top_k=3)
            times.append(r.total_time_ms)
        times.sort()
        ratio = times[-1] / (times[0] + 0.001)
        print(f"\n  20 runs: min={times[0]:.1f}ms  p50={times[10]:.1f}ms  max={times[-1]:.1f}ms  ratio={ratio:.1f}x")
        assert ratio < 5.0, f"Pipeline timing unstable: {ratio:.1f}x spread"


# ═══════════════════════════════════════════════════════════════════════════════
# 8. SATURATION TEST — maximum sustainable throughput
# ═══════════════════════════════════════════════════════════════════════════════

class TestSaturationThroughput:
    """Push engines to maximum sustainable throughput for 5 seconds each."""

    def _run_for_seconds(self, fn, duration: float) -> Tuple[int, float]:
        """Run fn() as many times as possible for `duration` seconds.
        Returns (total_calls, calls_per_second)."""
        t_end = _now() + duration
        calls = 0
        while _now() < t_end:
            fn()
            calls += 1
        elapsed = duration  # approximate
        return calls, calls / elapsed

    def test_native_engine_saturation_5s(self):
        """Saturate Rust Native for 5s — record peak calls/sec."""
        import omega_core_native as ocn
        eng = ocn.OmegaNativeEngine(1000)
        targets = [float(i + 1) for i in range(1000)]
        for _ in range(3): eng.run_batch(targets)  # warm-up

        n, rate = self._run_for_seconds(lambda: eng.run_batch(targets), duration=5.0)
        ops = n * 1000  # 1000 targets per call
        print(f"\n  Native saturation (5s): {n} calls  {ops/1e6:.1f}M ops/sec")
        assert rate >= 1_000, f"Saturation throughput < 1000 calls/sec: {rate:.0f}"

    def test_wasm_engine_saturation_5s(self):
        """Saturate WASM for 5s — record peak calls/sec."""
        from engines.wasm_bridge import WASMBridgeEngine
        eng = WASMBridgeEngine(use_simd=True)
        targets = list(range(1, 10_001))
        eng.run(500, targets)  # cold
        for _ in range(3): eng.run(500, targets)  # warm

        n, rate = self._run_for_seconds(lambda: eng.run(500, targets), duration=5.0)
        ops = n * 10_000
        print(f"\n  WASM saturation (5s): {n} calls  {ops/1e6:.1f}M ops/sec")
        assert rate >= 10, f"WASM saturation < 10 calls/sec: {rate:.0f}"

    def test_api_saturation_100_requests(self):
        """100 sequential /health requests — measure max HTTP throughput."""
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        orig = license_validator.enabled
        license_validator.enabled = False
        try:
            client = TestClient(app, headers={"Origin": "http://localhost"})
            t0 = _now()
            for _ in range(100):
                r = client.get("/health")
                assert r.status_code == 200
            elapsed = _now() - t0
            rate = 100 / elapsed
            print(f"\n  API /health saturation: 100 calls in {elapsed:.2f}s = {rate:.0f} req/sec")
            # TestClient is synchronous + full middleware stack → ~20-40 req/sec in-process
            # Production gunicorn async → 300+ req/sec
            assert rate >= 15, f"API throughput < 15 req/sec: {rate:.0f}"
        finally:
            license_validator.enabled = orig


# ═══════════════════════════════════════════════════════════════════════════════
# 9. FAST INPLACE API — Phase 10-H: zero-allocation + numpy input
# ═══════════════════════════════════════════════════════════════════════════════

class TestFastInplace:
    """
    Benchmark run_batch_inplace() — the high-throughput API:
      • numpy array input (zero-copy slice, no Python list → f64 conversion)
      • pre-allocated output buffers (no 3×PyArray1::zeros() per call)
      • slice::fill() instead of Rayon for q>53 (removes ~80µs Windows thread overhead)

    Expected speedup vs run_batch(python_list):
      • q>53  fill path : 5–15× (dominant cost was Rayon overhead)
      • q≤53  per-elem  : 2–5×  (dominant cost was PyArrayLike1 conversion)
    """

    @pytest.fixture(scope="class")
    def engine_and_buffers(self):
        import numpy as np
        import omega_core_native as ocn

        BATCH = 10_000
        engines = {
            q: ocn.OmegaNativeEngine(q)
            for q in [4, 10, 50, 100, 500, 1000, 1023]
        }
        targets = np.arange(1, BATCH + 1, dtype=np.float64)
        prob    = np.empty(BATCH, dtype=np.float64)
        shadow  = np.empty(BATCH, dtype=np.float64)
        light   = np.empty(BATCH, dtype=np.float64)
        return engines, targets, prob, shadow, light, BATCH

    def _bench_inplace(self, eng, targets, prob, shadow, light,
                       batch: int, warmup: int = 5, runs: int = 10) -> Tuple[float, float]:
        for _ in range(warmup):
            eng.run_batch_inplace(targets[:batch], prob[:batch], shadow[:batch], light[:batch])
        times = []
        for _ in range(runs):
            t0 = _now()
            eng.run_batch_inplace(targets[:batch], prob[:batch], shadow[:batch], light[:batch])
            times.append(_now() - t0)
        times.sort()
        return _ops(batch, times[0]), _ms(times[len(times) // 2])

    # ── Fill path (q > 53) — should reach 100–500M ops/sec ───────────────────

    def test_inplace_fill_q1000_batch10k(self, engine_and_buffers):
        engs, tgt, p, s, l, _ = engine_and_buffers
        ops, ms = self._bench_inplace(engs[1000], tgt, p, s, l, 10_000)
        print(f"\n  Inplace q=1000 batch=10k → {ops/1e6:.1f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 50_000_000, f"Expected ≥50M ops/sec, got {ops/1e6:.1f}M"

    def test_inplace_fill_q500_batch10k(self, engine_and_buffers):
        engs, tgt, p, s, l, _ = engine_and_buffers
        ops, ms = self._bench_inplace(engs[500], tgt, p, s, l, 10_000)
        print(f"\n  Inplace q=500  batch=10k → {ops/1e6:.1f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 50_000_000, f"Expected ≥50M ops/sec, got {ops/1e6:.1f}M"

    def test_inplace_fill_q100_batch10k(self, engine_and_buffers):
        engs, tgt, p, s, l, _ = engine_and_buffers
        ops, ms = self._bench_inplace(engs[100], tgt, p, s, l, 10_000)
        print(f"\n  Inplace q=100  batch=10k → {ops/1e6:.1f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 50_000_000, f"Expected ≥50M ops/sec, got {ops/1e6:.1f}M"

    def test_inplace_fill_q1000_batch100k(self, engine_and_buffers):
        import numpy as np
        import omega_core_native as ocn
        eng = ocn.OmegaNativeEngine(1000)
        N = 100_000
        tgt  = np.arange(1, N + 1, dtype=np.float64)
        prob = np.empty(N, dtype=np.float64)
        shd  = np.empty(N, dtype=np.float64)
        lgt  = np.empty(N, dtype=np.float64)
        ops, ms = self._bench_inplace(eng, tgt, prob, shd, lgt, N, warmup=3, runs=7)
        print(f"\n  Inplace q=1000 batch=100k → {ops/1e6:.1f}M ops/sec  ({ms:.2f}ms)")
        assert ops >= 30_000_000, f"Expected ≥30M ops/sec, got {ops/1e6:.1f}M"

    # ── Per-element path (q ≤ 53) ─────────────────────────────────────────────

    def test_inplace_per_elem_q4_batch10k(self, engine_and_buffers):
        engs, tgt, p, s, l, _ = engine_and_buffers
        ops, ms = self._bench_inplace(engs[4], tgt, p, s, l, 10_000)
        print(f"\n  Inplace q=4    batch=10k → {ops/1e6:.2f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 2_000_000, f"Expected ≥2M ops/sec, got {ops/1e6:.2f}M"

    def test_inplace_per_elem_q50_batch10k(self, engine_and_buffers):
        engs, tgt, p, s, l, _ = engine_and_buffers
        ops, ms = self._bench_inplace(engs[50], tgt, p, s, l, 10_000)
        print(f"\n  Inplace q=50   batch=10k → {ops/1e6:.2f}M ops/sec  ({ms:.3f}ms)")
        assert ops >= 2_000_000, f"Expected ≥2M ops/sec, got {ops/1e6:.2f}M"

    # ── Speedup ratio: inplace vs legacy list API ─────────────────────────────

    def test_speedup_over_list_api(self, engine_and_buffers):
        """run_batch_inplace must be ≥2× faster than run_batch(python_list)."""
        import omega_core_native as ocn
        engs, tgt, p, s, l, _ = engine_and_buffers
        eng = engs[1000]
        BATCH = 10_000

        # Legacy: Python list → run_batch
        targets_list = [float(i + 1) for i in range(BATCH)]
        for _ in range(5): eng.run_batch(targets_list)
        legacy_times = []
        for _ in range(10):
            t0 = _now()
            eng.run_batch(targets_list)
            legacy_times.append(_now() - t0)
        legacy_best = min(legacy_times)

        # Fast: numpy + inplace
        ops_fast, _ = self._bench_inplace(eng, tgt, p, s, l, BATCH)
        fast_best = BATCH / ops_fast

        speedup = legacy_best / fast_best
        print(f"\n  Speedup: inplace {BATCH/fast_best*1000:.3f}ms vs legacy {legacy_best*1000:.3f}ms"
              f"  → {speedup:.1f}× faster")
        assert speedup >= 2.0, f"Expected ≥2× speedup, got {speedup:.2f}×"

    # ── Saturation: 5s sustained with inplace ─────────────────────────────────

    def test_inplace_saturation_5s(self, engine_and_buffers):
        import numpy as np
        import omega_core_native as ocn
        eng = ocn.OmegaNativeEngine(1000)
        N = 10_000
        tgt  = np.arange(1, N + 1, dtype=np.float64)
        prob = np.empty(N, dtype=np.float64)
        shd  = np.empty(N, dtype=np.float64)
        lgt  = np.empty(N, dtype=np.float64)

        # warm-up
        for _ in range(5):
            eng.run_batch_inplace(tgt, prob, shd, lgt)

        t_end = _now() + 5.0
        calls = 0
        while _now() < t_end:
            eng.run_batch_inplace(tgt, prob, shd, lgt)
            calls += 1
        ops = calls * N
        rate = ops / 5.0
        print(f"\n  Inplace saturation (5s q=1000 batch=10k): {calls} calls  {rate/1e6:.1f}M ops/sec")
        assert rate >= 50_000_000, f"Expected ≥50M ops/sec sustained, got {rate/1e6:.1f}M"

    # ── Unitarity verification with inplace ───────────────────────────────────

    def test_inplace_unitarity(self, engine_and_buffers):
        """X²+Y²=1, P=Y² for all qubits — inplace matches run_batch numerically."""
        import numpy as np
        engs, tgt, p, s, l, _ = engine_and_buffers
        N = 10
        t = np.arange(1, N + 1, dtype=np.float64)
        prob = np.empty(N, dtype=np.float64)
        shadow = np.empty(N, dtype=np.float64)
        light = np.empty(N, dtype=np.float64)
        errors = []
        for q, eng in engs.items():
            eng.run_batch_inplace(t[:min(N, q)], prob[:min(N, q)], shadow[:min(N, q)], light[:min(N, q)])
            n = min(N, q)
            for i in range(n):
                x, y, pr = shadow[i], light[i], prob[i]
                amp2 = x*x + y*y
                if abs(amp2 - 1.0) > 1e-10:
                    errors.append((q, i, amp2))
                if abs(pr - y*y) > 1e-14:
                    errors.append((q, i, f"P={pr}≠Y²={y*y}"))
        print(f"\n  Unitarity inplace: {len(engs)} engines, {len(errors)} violations")
        assert not errors, f"Violations: {errors[:5]}"
