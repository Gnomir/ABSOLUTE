"""
Extended Load Testing for A.B.S.O.L.U.T.E.
Test: 50-100 concurrent users
Adapted for: 2 cores @ 2.4 GHz, 8 GB RAM
"""

import time
import requests
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed
import psutil
import os

BASE_URL = "http://localhost:8000"
process = psutil.Process(os.getpid())


def load_test_concurrent(num_users, endpoint="/health", method="GET", payload=None):
    """Test concurrent users with specific endpoint"""
    print(f"\n{'='*70}")
    print(f"LOAD TEST: {num_users} concurrent users -> {endpoint}")
    print(f"{'='*70}")
    
    def make_request(user_id):
        try:
            start = time.time()
            if method == "GET":
                resp = requests.get(f"{BASE_URL}{endpoint}", timeout=30)
            else:
                resp = requests.post(f"{BASE_URL}{endpoint}", json=payload, timeout=30)
            elapsed = (time.time() - start) * 1000
            return {
                "user_id": user_id,
                "latency": elapsed,
                "status": resp.status_code,
                "success": resp.status_code == 200
            }
        except Exception as e:
            return {"user_id": user_id, "error": str(e), "success": False}
    
    # Record system stats before
    mem_before = process.memory_info().rss / 1024 / 1024
    cpu_before = psutil.cpu_percent(interval=0.1)
    
    # Run test
    results = []
    start_time = time.time()
    
    with ThreadPoolExecutor(max_workers=num_users) as executor:
        futures = [executor.submit(make_request, i) for i in range(num_users)]
        
        for future in as_completed(futures):
            results.append(future.result())
    
    total_time = time.time() - start_time
    
    # Record system stats after
    mem_after = process.memory_info().rss / 1024 / 1024
    cpu_after = psutil.cpu_percent(interval=0.1)
    
    # Analyze results
    successes = sum(1 for r in results if r.get("success"))
    failures = num_users - successes
    latencies = [r["latency"] for r in results if "latency" in r]
    
    print(f"\nResults:")
    print(f"  Total Time:      {total_time:.2f} s")
    print(f"  Success Rate:    {successes}/{num_users} ({successes/num_users*100:.1f}%)")
    print(f"  Failures:        {failures}/{num_users}")
    print(f"  Throughput:      {num_users/total_time:.2f} req/s")
    
    if latencies:
        print(f"  Mean Latency:    {statistics.mean(latencies):.2f} ms")
        print(f"  Median Latency:  {statistics.median(latencies):.2f} ms")
        sorted_lat = sorted(latencies)
        p95_idx = int(len(sorted_lat) * 0.95)
        p99_idx = int(len(sorted_lat) * 0.99)
        print(f"  P95 Latency:     {sorted_lat[p95_idx]:.2f} ms")
        print(f"  P99 Latency:     {sorted_lat[p99_idx]:.2f} ms")
        print(f"  Min Latency:     {min(latencies):.2f} ms")
        print(f"  Max Latency:     {max(latencies):.2f} ms")
    
    print(f"  Memory Before:   {mem_before:.2f} MB")
    print(f"  Memory After:    {mem_after:.2f} MB")
    print(f"  Memory Delta:    {mem_after - mem_before:.2f} MB")
    print(f"  CPU Before:      {cpu_before:.1f}%")
    print(f"  CPU After:       {cpu_after:.1f}%")
    
    return {
        "num_users": num_users,
        "endpoint": endpoint,
        "total_time": total_time,
        "success_rate": successes / num_users,
        "throughput": num_users / total_time,
        "mean_latency": statistics.mean(latencies) if latencies else 0,
        "p95_latency": sorted(latencies)[int(len(latencies)*0.95)] if latencies else 0,
        "memory_delta": mem_after - mem_before
    }


def mixed_workload_test(num_users=30):
    """Test with mixed endpoint calls (realistic workload)"""
    print(f"\n{'='*70}")
    print(f"MIXED WORKLOAD TEST: {num_users} users, varied endpoints")
    print(f"{'='*70}")
    
    endpoints = [
        ("GET", "/health", None, 0.4),  # 40% health checks
        ("POST", "/chemistry", {"operation": "vqe_compute", "molecule": "H2O"}, 0.3),  # 30% chemistry
        ("POST", "/pharma/screen", {"compounds": [{"smiles": "CCO", "name": "Ethanol"}]}, 0.3),  # 30% pharma
    ]
    
    def make_mixed_request(user_id):
        import random
        rand = random.random()
        cumulative = 0
        
        for method, endpoint, payload, probability in endpoints:
            cumulative += probability
            if rand < cumulative:
                return make_request(user_id, method, endpoint, payload)
        
        return make_request(user_id, "GET", "/health", None)
    
    def make_request(user_id, method, endpoint, payload):
        try:
            start = time.time()
            if method == "GET":
                resp = requests.get(f"{BASE_URL}{endpoint}", timeout=30)
            else:
                resp = requests.post(f"{BASE_URL}{endpoint}", json=payload, timeout=30)
            elapsed = (time.time() - start) * 1000
            return {
                "user_id": user_id,
                "latency": elapsed,
                "status": resp.status_code,
                "success": resp.status_code == 200,
                "endpoint": endpoint
            }
        except Exception as e:
            return {"user_id": user_id, "error": str(e), "success": False}
    
    mem_before = process.memory_info().rss / 1024 / 1024
    start_time = time.time()
    
    results = []
    with ThreadPoolExecutor(max_workers=num_users) as executor:
        futures = [executor.submit(make_mixed_request, i) for i in range(num_users)]
        
        for future in as_completed(futures):
            results.append(future.result())
    
    total_time = time.time() - start_time
    mem_after = process.memory_info().rss / 1024 / 1024
    
    successes = sum(1 for r in results if r.get("success"))
    latencies = [r["latency"] for r in results if "latency" in r]
    
    print(f"\nResults:")
    print(f"  Total Time:      {total_time:.2f} s")
    print(f"  Success Rate:    {successes}/{num_users} ({successes/num_users*100:.1f}%)")
    print(f"  Throughput:      {num_users/total_time:.2f} req/s")
    print(f"  Mean Latency:    {statistics.mean(latencies):.2f} ms")
    print(f"  P95 Latency:     {sorted(latencies)[int(len(latencies)*0.95)]:.2f} ms")
    print(f"  Memory Delta:    {mem_after - mem_before:.2f} MB")
    
    # Breakdown by endpoint
    endpoint_stats = {}
    for r in results:
        if r.get("endpoint"):
            ep = r["endpoint"]
            if ep not in endpoint_stats:
                endpoint_stats[ep] = []
            if "latency" in r:
                endpoint_stats[ep].append(r["latency"])
    
    print(f"\n  Breakdown by Endpoint:")
    for ep, lats in endpoint_stats.items():
        print(f"    {ep}: {len(lats)} requests, mean={statistics.mean(lats):.2f} ms")
    
    return {
        "num_users": num_users,
        "total_time": total_time,
        "success_rate": successes / num_users,
        "throughput": num_users / total_time,
        "mean_latency": statistics.mean(latencies)
    }


def sustained_load_test(duration_seconds=60, users=20):
    """Test sustained load over time"""
    print(f"\n{'='*70}")
    print(f"SUSTAINED LOAD TEST: {users} users for {duration_seconds}s")
    print(f"{'='*70}")
    
    import threading
    
    stop_flag = threading.Event()
    request_count = [0]
    error_count = [0]
    latencies = []
    
    def worker():
        while not stop_flag.is_set():
            try:
                start = time.time()
                resp = requests.get(f"{BASE_URL}/health", timeout=10)
                elapsed = (time.time() - start) * 1000
                latencies.append(elapsed)
                if resp.status_code == 200:
                    request_count[0] += 1
                else:
                    error_count[0] += 1
            except:
                error_count[0] += 1
            time.sleep(0.5)  # 2 requests per second per user
    
    mem_before = process.memory_info().rss / 1024 / 1024
    start_time = time.time()
    
    # Start workers
    threads = []
    for i in range(users):
        t = threading.Thread(target=worker)
        t.start()
        threads.append(t)
    
    # Monitor every 10 seconds
    try:
        for i in range(duration_seconds // 10):
            time.sleep(10)
            elapsed = time.time() - start_time
            current_mem = process.memory_info().rss / 1024 / 1024
            print(f"  [{elapsed:.0f}s] Requests: {request_count[0]}, Errors: {error_count[0]}, Memory: {current_mem:.2f} MB")
    except KeyboardInterrupt:
        print("\n  Test interrupted")
    
    stop_flag.set()
    
    for t in threads:
        t.join(timeout=5)
    
    total_time = time.time() - start_time
    mem_after = process.memory_info().rss / 1024 / 1024
    
    print(f"\nResults:")
    print(f"  Duration:        {total_time:.2f} s")
    print(f"  Total Requests:  {request_count[0]}")
    print(f"  Total Errors:    {error_count[0]}")
    print(f"  Throughput:      {request_count[0]/total_time:.2f} req/s")
    print(f"  Mean Latency:    {statistics.mean(latencies):.2f} ms")
    print(f"  Memory Before:   {mem_before:.2f} MB")
    print(f"  Memory After:    {mem_after:.2f} MB")
    print(f"  Memory Delta:    {mem_after - mem_before:.2f} MB")
    
    return {
        "duration": total_time,
        "total_requests": request_count[0],
        "total_errors": error_count[0],
        "throughput": request_count[0] / total_time,
        "mean_latency": statistics.mean(latencies),
        "memory_delta": mem_after - mem_before
    }


if __name__ == "__main__":
    print("\n" + "="*70)
    print("A.B.S.O.L.U.T.E. EXTENDED LOAD TESTING")
    print("Adapted for: 2 cores @ 2.4 GHz, 8 GB RAM")
    print("="*70)
    
    # Check if server is running
    try:
        resp = requests.get(f"{BASE_URL}/health", timeout=5)
        print(f"\n[OK] Server is running (status: {resp.status_code})")
    except Exception as e:
        print(f"\n[ERROR] Server not running: {e}")
        exit(1)
    
    all_results = {}
    
    # Test 1: 50 concurrent users
    print("\n" + "="*70)
    print("PHASE 1: 50 CONCURRENT USERS")
    print("="*70)
    all_results["50_users"] = load_test_concurrent(50, "/health")
    
    # Test 2: Mixed workload (30 users)
    print("\n" + "="*70)
    print("PHASE 2: MIXED WORKLOAD (30 users)")
    print("="*70)
    all_results["mixed"] = mixed_workload_test(30)
    
    # Test 3: Sustained load (60 seconds, 20 users)
    print("\n" + "="*70)
    print("PHASE 3: SUSTAINED LOAD (60s, 20 users)")
    print("="*70)
    all_results["sustained"] = sustained_load_test(60, 20)
    
    # Summary
    print("\n" + "="*70)
    print("EXTENDED LOAD TEST SUMMARY")
    print("="*70)
    
    print(f"\n1. 50 Concurrent Users:")
    r = all_results["50_users"]
    print(f"   [OK] Success Rate: {r['success_rate']*100:.1f}%")
    print(f"   [OK] Throughput:   {r['throughput']:.2f} req/s")
    print(f"   [OK] P95 Latency:  {r['p95_latency']:.2f} ms")
    print(f"   [OK] Memory Delta: {r['memory_delta']:.2f} MB")
    
    print(f"\n2. Mixed Workload (30 users):")
    r = all_results["mixed"]
    print(f"   [OK] Success Rate: {r['success_rate']*100:.1f}%")
    print(f"   [OK] Throughput:   {r['throughput']:.2f} req/s")
    print(f"   [OK] Mean Latency: {r['mean_latency']:.2f} ms")
    
    print(f"\n3. Sustained Load (60s):")
    r = all_results["sustained"]
    print(f"   [OK] Total Requests: {r['total_requests']}")
    print(f"   [OK] Total Errors:   {r['total_errors']}")
    print(f"   [OK] Throughput:     {r['throughput']:.2f} req/s")
    print(f"   [OK] Memory Delta:   {r['memory_delta']:.2f} MB")
    
    # Overall verdict
    print("\n" + "="*70)
    print("OVERALL VERDICT:")
    
    all_pass = (
        all_results["50_users"]["success_rate"] > 0.95 and
        all_results["mixed"]["success_rate"] > 0.95 and
        all_results["sustained"]["total_errors"] < 10
    )
    
    if all_pass:
        print("[OK] PASS - System handles extended load successfully")
    else:
        print("[WARN] NEEDS OPTIMIZATION")
    
    print("="*70)
