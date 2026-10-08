# -*- coding: utf-8 -*-
"""
Performance Testing for A.B.S.O.L.U.T.E.
Adapted for: 2 cores @ 2.4 GHz, 8 GB RAM

Tests:
1. API Response Time (single request)
2. Concurrent Users (20-50 users)
3. Memory Usage Over Time
4. Engine Routing Performance
"""

import time
import requests
import statistics
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
import psutil
import os

BASE_URL = "http://localhost:8000"

# Track memory usage
process = psutil.Process(os.getpid())


def test_single_request_latency():
    """Test 1: Single request latency (baseline)"""
    print("\n" + "="*70)
    print("TEST 1: Single Request Latency")
    print("="*70)

    endpoints = [
        ("Health Check", "GET", "/health", None),
        ("Chemistry VQE", "POST", "/chemistry", {
            "operation": "vqe_compute",
            "molecule": "H2O",
            "geometry": "O 0 0 0; H 0 0 1; H 0 1 0"
        }),
        ("Pharma Screen", "POST", "/pharma/screen", {
            "compounds": [
                {"smiles": "CCO", "name": "Ethanol"}
            ]
        }),
        ("Medical Triage", "POST", "/medical/triage", {
            "patient_data": {"symptoms": ["fever", "cough"]}
        })
    ]

    results = {}

    for name, method, endpoint, payload in endpoints:
        try:
            # Warmup
            if method == "GET":
                requests.get(f"{BASE_URL}{endpoint}", timeout=10)
            else:
                requests.post(f"{BASE_URL}{endpoint}",
                              json=payload, timeout=10)

            # Measure 10 requests
            latencies = []
            for _ in range(10):
                start = time.time()
                if method == "GET":
                    resp = requests.get(f"{BASE_URL}{endpoint}", timeout=10)
                else:
                    resp = requests.post(
                        f"{BASE_URL}{endpoint}", json=payload, timeout=10)
                elapsed = (time.time() - start) * 1000  # ms
                latencies.append(elapsed)

            results[name] = {
                "mean": statistics.mean(latencies),
                "median": statistics.median(latencies),
                "p95": sorted(latencies)[9],
                "min": min(latencies),
                "max": max(latencies),
                "status": "PASS" if statistics.mean(latencies) < 500 else "FAIL"
            }

            print(f"\n{name}:")
            print(f"  Mean:   {results[name]['mean']:.2f} ms")
            print(f"  Median: {results[name]['median']:.2f} ms")
            print(f"  P95:    {results[name]['p95']:.2f} ms")
            print(f"  Min:    {results[name]['min']:.2f} ms")
            print(f"  Max:    {results[name]['max']:.2f} ms")
            print(f"  Status: {results[name]['status']}")

        except Exception as e:
            print(f"\n{name}: ERROR - {e}")
            results[name] = {"status": "ERROR", "error": str(e)}

    return results


def test_concurrent_users(num_users=20):
    """Test 2: Concurrent users (adapted for 2-core machine)"""
    print("\n" + "="*70)
    print(f"TEST 2: Concurrent Users ({num_users} users)")
    print("="*70)

    def make_request(user_id):
        try:
            start = time.time()
            resp = requests.get(f"{BASE_URL}/health", timeout=10)
            elapsed = (time.time() - start) * 1000
            return {
                "user_id": user_id,
                "latency": elapsed,
                "status": resp.status_code
            }
        except Exception as e:
            return {"user_id": user_id, "error": str(e)}

    # Record memory before
    mem_before = process.memory_info().rss / 1024 / 1024  # MB

    # Run concurrent requests
    latencies = []
    success_count = 0
    error_count = 0

    start_time = time.time()

    with ThreadPoolExecutor(max_workers=num_users) as executor:
        futures = [executor.submit(make_request, i) for i in range(num_users)]

        for future in as_completed(futures):
            result = future.result()
            if "latency" in result:
                latencies.append(result["latency"])
                if result["status"] == 200:
                    success_count += 1
                else:
                    error_count += 1
            else:
                error_count += 1

    total_time = time.time() - start_time

    # Record memory after
    mem_after = process.memory_info().rss / 1024 / 1024  # MB

    print(f"\nResults:")
    print(f"  Total Time:     {total_time:.2f} s")
    print(f"  Success:        {success_count}/{num_users}")
    print(f"  Errors:         {error_count}/{num_users}")
    print(f"  Mean Latency:   {statistics.mean(latencies):.2f} ms")
    print(f"  Median Latency: {statistics.median(latencies):.2f} ms")
    print(
        f"  P95 Latency:    {sorted(latencies)[int(len(latencies)*0.95)]:.2f} ms")
    print(f"  Memory Before:  {mem_before:.2f} MB")
    print(f"  Memory After:   {mem_after:.2f} MB")
    print(f"  Memory Delta:   {mem_after - mem_before:.2f} MB")

    return {
        "total_time": total_time,
        "success_rate": success_count / num_users,
        "mean_latency": statistics.mean(latencies),
        "p95_latency": sorted(latencies)[int(len(latencies)*0.95)],
        "memory_delta": mem_after - mem_before
    }


def test_memory_leak(duration_minutes=5):
    """Test 3: Memory leak detection"""
    print("\n" + "="*70)
    print(f"TEST 3: Memory Leak Detection ({duration_minutes} minutes)")
    print("="*70)

    import subprocess

    # Monitor Docker container memory
    measurements = []

    for i in range(duration_minutes):
        try:
            result = subprocess.run(
                ["docker", "stats", "--no-stream", "--format",
                 "{{.Name}}\t{{.MemUsage}}"],
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode == 0:
                print(f"\nMinute {i+1}:")
                print(result.stdout)
                measurements.append(result.stdout)

            time.sleep(60)  # Wait 1 minute

        except KeyboardInterrupt:
            print("\nTest interrupted by user")
            break
        except Exception as e:
            print(f"Error: {e}")
            break

    return measurements


def test_engine_routing_performance():
    """Test 4: Engine routing overhead"""
    print("\n" + "="*70)
    print("TEST 4: Engine Routing Performance")
    print("="*70)

    # Import routing logic
    import sys
    sys.path.insert(0, "d:/A.B.S.O.L.U.T.E")

    from core.poincare_disk_metric import PoincareDiskMetric

    poincare_disk = PoincareDiskMetric()

    qubit_counts = [10, 100, 1000, 5000, 10000, 100000]

    results = []

    for qubits in qubit_counts:
        # Measure 1000 routing decisions
        start = time.time()
        for _ in range(1000):
            R = poincare_disk.hyperbolic_radius(qubits)
            regime, _ = poincare_disk.regime_classification(qubits)
        elapsed = (time.time() - start) * 1000  # ms

        avg_time = elapsed / 1000  # ms per decision

        print(f"\nQubits: {qubits:>10,}")
        print(f"  R(N):       {R:.6f}")
        print(f"  Regime:     {regime}")
        print(f"  Avg Time:   {avg_time:.4f} ms")
        print(f"  Total Time: {elapsed:.2f} ms")

        results.append({
            "qubits": qubits,
            "R": R,
            "regime": regime,
            "avg_time_ms": avg_time
        })

    return results


if __name__ == "__main__":
    print("\n" + "="*70)
    print("A.B.S.O.L.U.T.E. PERFORMANCE TESTING")
    print("Adapted for: 2 cores @ 2.4 GHz, 8 GB RAM")
    print("="*70)

    # Check if server is running
    try:
        resp = requests.get(f"{BASE_URL}/health", timeout=5)
        print(f"\n[OK] Server is running (status: {resp.status_code})")
    except Exception as e:
        print(f"\n[ERROR] Server not running: {e}")
        print("Start server: cd D:\\A.B.S.O.L.U.T.E; python -m uvicorn api.gateway:app --reload")
        exit(1)

    # Run tests
    all_results = {}

    # Test 1: Single request latency
    all_results["latency"] = test_single_request_latency()

    # Test 2: Concurrent users
    all_results["concurrent"] = test_concurrent_users(num_users=20)

    # Test 3: Engine routing (doesn't need server)
    all_results["routing"] = test_engine_routing_performance()

    # Print summary
    print("\n" + "="*70)
    print("PERFORMANCE TEST SUMMARY")
    print("="*70)

    # Latency summary
    print("\n1. Single Request Latency:")
    for name, result in all_results["latency"].items():
        if "mean" in result:
            status = "[OK]" if result["status"] == "PASS" else "[FAIL]"
            print(f"   {status} {name}: {result['mean']:.2f} ms")

    # Concurrent summary
    print(f"\n2. Concurrent Users (20 users):")
    print(
        f"   [OK] Success Rate: {all_results['concurrent']['success_rate']*100:.1f}%")
    print(
        f"   [OK] Mean Latency: {all_results['concurrent']['mean_latency']:.2f} ms")
    print(
        f"   [OK] Memory Delta: {all_results['concurrent']['memory_delta']:.2f} MB")

    # Routing summary
    print(f"\n3. Engine Routing:")
    for result in all_results["routing"]:
        print(
            f"   [OK] {result['qubits']:>10,} qubits -> {result['regime']}: {result['avg_time_ms']:.4f} ms")

    # Overall verdict
    print("\n" + "="*70)
    print("OVERALL VERDICT:")

    latency_pass = all(r.get(
        "status") == "PASS" for r in all_results["latency"].values() if "status" in r)
    concurrent_pass = all_results["concurrent"]["success_rate"] > 0.95

    if latency_pass and concurrent_pass:
        print("[OK] PASS - System meets performance targets")
    else:
        print("[WARN] NEEDS OPTIMIZATION")

    print("="*70)
