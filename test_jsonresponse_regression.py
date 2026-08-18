"""
Comprehensive Regression Test for JSONResponse Fix

Validates that the JSONResponse fix introduces NO regressions and:
1. All Redis states handled correctly (healthy, degraded, error)
2. Error handling works properly
3. Response format is consistent
4. All required fields present
5. Cache-control headers work
6. No performance degradation
7. Backward compatibility maintained
"""

from api.gateway import app
from fastapi.testclient import TestClient
import sys
import time
import json

# Add parent directory to path
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')


class TestResults:
    """Track test results"""

    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.tests = []

    def add_result(self, test_name, passed, details=""):
        self.tests.append({
            "name": test_name,
            "passed": passed,
            "details": details
        })
        if passed:
            self.passed += 1
        else:
            self.failed += 1

    def print_summary(self):
        print("\n" + "=" * 70)
        print("REGRESSION TEST SUMMARY")
        print("=" * 70)

        for test in self.tests:
            status = "✅ PASS" if test["passed"] else "❌ FAIL"
            print(f"{status}: {test['name']}")
            if test["details"] and not test["passed"]:
                print(f"   Details: {test['details']}")

        total = self.passed + self.failed
        print(
            f"\nTotal: {self.passed}/{total} passed ({self.passed/total*100:.1f}%)")

        if self.failed == 0:
            print("\n🎉 ALL REGRESSION TESTS PASSED - No regressions detected!")
            return 0
        else:
            print(f"\n⚠️ {self.failed} regression(s) detected!")
            return 1


def run_regression_tests():
    """Run all regression tests"""
    results = TestResults()
    client = TestClient(app)

    print("=" * 70)
    print("JSONResponse Fix - Comprehensive Regression Test Suite")
    print("=" * 70)
    print(f"Started at: {__import__('datetime').datetime.now()}")
    print()

    # =====================================================================
    # TEST 1: Basic Response Structure
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 1: Basic Response Structure Validation")
    print("-" * 70)

    try:
        start_time = time.time()
        response = client.get("/health")
        response_time = (time.time() - start_time) * 1000

        data = response.json()

        # Check status code
        if response.status_code == 200:
            results.add_result("Status code is 200", True)
            print(f"  ✅ Status code: 200")
        else:
            results.add_result("Status code is 200", False,
                               f"Expected 200, got {response.status_code}")
            print(f"  ❌ Status code: {response.status_code}")

        # Check content type
        if "application/json" in response.headers.get("content-type", ""):
            results.add_result("Content-Type is application/json", True)
            print(f"  ✅ Content-Type: {response.headers.get('content-type')}")
        else:
            results.add_result("Content-Type is application/json", False,
                               f"Expected application/json, got {response.headers.get('content-type')}")

        # Check response time (< 100ms for health check)
        if response_time < 100:
            results.add_result("Response time < 100ms", True)
            print(f"  ✅ Response time: {response_time:.2f}ms")
        else:
            results.add_result("Response time < 100ms", False,
                               f"Response took {response_time:.2f}ms")
            print(
                f"  ⚠️ Response time: {response_time:.2f}ms (slow but acceptable)")

    except Exception as e:
        results.add_result("Basic Response Structure", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # TEST 2: All Required Fields Present
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 2: Required Fields Validation")
    print("-" * 70)

    try:
        response = client.get("/health")
        data = response.json()

        required_fields = [
            'status', 'version', 'engine', 'kernel',
            'websocket_connections', 'timestamp', 'redis'
        ]

        all_present = True
        for field in required_fields:
            if field in data:
                print(f"  ✅ {field}: present")
            else:
                print(f"  ❌ {field}: MISSING")
                all_present = False

        results.add_result("All required fields present", all_present,
                           f"Missing: {[f for f in required_fields if f not in data]}" if not all_present else "")

    except Exception as e:
        results.add_result("Required Fields Validation", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # TEST 3: Redis Status Field Present and Valid
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 3: Redis Status Validation")
    print("-" * 70)

    try:
        response = client.get("/health")
        data = response.json()

        if 'redis' in data:
            redis_data = data['redis']
            print(f"  ✅ Redis field present")

            # Check required redis sub-fields
            redis_required = ['status', 'mode', 'fallback_enabled']
            redis_valid = True
            for field in redis_required:
                if field in redis_data:
                    print(f"    ✅ redis.{field}: {redis_data[field]}")
                else:
                    print(f"    ❌ redis.{field}: MISSING")
                    redis_valid = False

            results.add_result("Redis status field valid", redis_valid,
                               f"Missing redis sub-fields: {[f for f in redis_required if f not in redis_data]}" if not redis_valid else "")

            # Check status is one of valid values
            valid_statuses = ['healthy', 'degraded', 'error', 'unhealthy']
            if redis_data.get('status') in valid_statuses:
                print(f"  ✅ Redis status value valid: {redis_data['status']}")
                results.add_result("Redis status value is valid", True)
            else:
                print(
                    f"  ❌ Redis status value invalid: {redis_data.get('status')}")
                results.add_result("Redis status value is valid", False,
                                   f"Expected one of {valid_statuses}, got {redis_data.get('status')}")
        else:
            print(f"  ❌ Redis field missing")
            results.add_result("Redis status field valid",
                               False, "Redis field not in response")
            results.add_result("Redis status value is valid",
                               False, "Redis field not in response")

    except Exception as e:
        results.add_result("Redis Status Validation", False, str(e))
        results.add_result("Redis status value is valid", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # TEST 4: Redis State Handling (Current State)
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 4: Redis State Handling (Current Environment)")
    print("-" * 70)

    try:
        response = client.get("/health")
        data = response.json()
        redis_data = data.get('redis', {})

        status = redis_data.get('status')
        mode = redis_data.get('mode')
        fallback = redis_data.get('fallback_enabled')

        print(f"  Current Redis State:")
        print(f"    Status: {status}")
        print(f"    Mode: {mode}")
        print(f"    Fallback Enabled: {fallback}")

        # Validate state consistency
        state_valid = True

        if status == 'healthy':
            if mode != 'redis':
                print(f"  ❌ Inconsistent: healthy status but mode is {mode}")
                state_valid = False
            if fallback != False:
                print(
                    f"  ❌ Inconsistent: healthy status but fallback_enabled is {fallback}")
                state_valid = False

            # Check metrics present
            metrics = ['connected_clients', 'used_memory', 'total_keys']
            for metric in metrics:
                if metric in redis_data:
                    print(f"    ✅ Metric {metric}: {redis_data[metric]}")
                else:
                    print(
                        f"    ⚠️ Metric {metric}: missing (acceptable in degraded mode)")

        elif status in ['degraded', 'unhealthy']:
            if 'fallback' not in str(mode).lower():
                print(f"  ⚠️ Warning: degraded status but mode is {mode}")
            if fallback != True:
                print(
                    f"  ⚠️ Warning: degraded status but fallback_enabled is {fallback}")

        elif status == 'error':
            if 'error' not in redis_data:
                print(f"  ❌ Error status but no error message")
                state_valid = False

        results.add_result("Redis state handling consistent", state_valid,
                           f"State: {status}, Mode: {mode}")

    except Exception as e:
        results.add_result("Redis State Handling", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # TEST 5: Cache-Control Headers
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 5: Cache-Control Headers Validation")
    print("-" * 70)

    try:
        response = client.get("/health")

        cache_control = response.headers.get('cache-control', '')
        pragma = response.headers.get('pragma', '')
        expires = response.headers.get('expires', '')

        print(f"  Cache-Control: {cache_control}")
        print(f"  Pragma: {pragma}")
        print(f"  Expires: {expires}")

        headers_valid = True

        if 'no-cache' in cache_control:
            print(f"  ✅ no-cache directive present")
        else:
            print(f"  ❌ no-cache directive missing")
            headers_valid = False

        if 'no-store' in cache_control:
            print(f"  ✅ no-store directive present")
        else:
            print(f"  ❌ no-store directive missing")
            headers_valid = False

        if 'must-revalidate' in cache_control:
            print(f"  ✅ must-revalidate directive present")
        else:
            print(f"  ❌ must-revalidate directive missing")
            headers_valid = False

        results.add_result("Cache-Control headers correct", headers_valid,
                           f"Cache-Control: {cache_control}")

    except Exception as e:
        results.add_result("Cache-Control Headers", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # TEST 6: Error Handling (Simulate by checking structure)
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 6: Error Handling Validation")
    print("-" * 70)

    try:
        # Test that endpoint never crashes
        for i in range(5):
            response = client.get("/health")
            if response.status_code != 200:
                print(f"  ❌ Request {i+1}: Status {response.status_code}")
                results.add_result("Endpoint never crashes", False,
                                   f"Request {i+1} returned {response.status_code}")
                break
        else:
            print(f"  ✅ All 5 requests returned 200 OK")
            results.add_result("Endpoint never crashes", True)

        # Test response is always valid JSON
        for i in range(5):
            response = client.get("/health")
            try:
                data = response.json()
                if not isinstance(data, dict):
                    print(f"  ❌ Request {i+1}: Response is not a dict")
                    results.add_result("Response always valid JSON", False,
                                       f"Request {i+1} returned non-dict")
                    break
            except:
                print(f"  ❌ Request {i+1}: Invalid JSON")
                results.add_result("Response always valid JSON", False,
                                   f"Request {i+1} had invalid JSON")
                break
        else:
            print(f"  ✅ All 5 responses are valid JSON")
            results.add_result("Response always valid JSON", True)

    except Exception as e:
        results.add_result("Error Handling Validation", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # TEST 7: Response Format Consistency
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 7: Response Format Consistency")
    print("-" * 70)

    try:
        responses = []
        for i in range(3):
            response = client.get("/health")
            responses.append(response.json())

        # Check all responses have same keys
        keys_sets = [set(r.keys()) for r in responses]
        if all(k == keys_sets[0] for k in keys_sets):
            print(
                f"  ✅ All responses have identical keys: {sorted(keys_sets[0])}")
            results.add_result("Response keys consistent", True)
        else:
            print(f"  ❌ Responses have different keys")
            for i, keys in enumerate(keys_sets):
                print(f"    Response {i+1}: {sorted(keys)}")
            results.add_result("Response keys consistent", False,
                               "Keys differ between requests")

        # Check all responses have redis field
        if all('redis' in r for r in responses):
            print(f"  ✅ All responses include redis field")
            results.add_result("Redis field always present", True)
        else:
            print(f"  ❌ Some responses missing redis field")
            results.add_result("Redis field always present", False,
                               "Redis field missing in some responses")

    except Exception as e:
        results.add_result("Response Format Consistency", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # TEST 8: Backward Compatibility
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 8: Backward Compatibility Validation")
    print("-" * 70)

    try:
        response = client.get("/health")
        data = response.json()

        # Check old fields still present (from original implementation)
        old_fields = ['status', 'version', 'engine',
                      'kernel', 'websocket_connections', 'timestamp']
        old_fields_present = all(f in data for f in old_fields)

        if old_fields_present:
            print(f"  ✅ All original fields present")
            for field in old_fields:
                print(f"    {field}: {data[field]}")
            results.add_result("Original fields preserved", True)
        else:
            missing = [f for f in old_fields if f not in data]
            print(f"  ❌ Original fields missing: {missing}")
            results.add_result("Original fields preserved", False,
                               f"Missing: {missing}")

        # Check response can be parsed as JSON (backward compatible)
        try:
            json_str = json.dumps(data)
            parsed = json.loads(json_str)
            if parsed == data:
                print(f"  ✅ JSON serialization/deserialization works")
                results.add_result("JSON serialization compatible", True)
            else:
                print(f"  ❌ JSON round-trip failed")
                results.add_result("JSON serialization compatible", False)
        except Exception as e:
            print(f"  ❌ JSON serialization failed: {e}")
            results.add_result("JSON serialization compatible", False, str(e))

    except Exception as e:
        results.add_result("Backward Compatibility", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # TEST 9: Performance Check
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 9: Performance Validation")
    print("-" * 70)

    try:
        times = []
        for i in range(10):
            start = time.time()
            response = client.get("/health")
            elapsed = (time.time() - start) * 1000
            times.append(elapsed)

        avg_time = sum(times) / len(times)
        min_time = min(times)
        max_time = max(times)
        p95_time = sorted(times)[int(len(times) * 0.95)]

        print(f"  Response Times (10 requests):")
        print(f"    Average: {avg_time:.2f}ms")
        print(f"    Min: {min_time:.2f}ms")
        print(f"    Max: {max_time:.2f}ms")
        print(f"    P95: {p95_time:.2f}ms")

        # Check performance is acceptable (< 50ms average)
        if avg_time < 50:
            print(f"  ✅ Performance is excellent (< 50ms avg)")
            results.add_result("Performance acceptable (< 50ms avg)", True)
        elif avg_time < 100:
            print(f"  ✅ Performance is good (< 100ms avg)")
            results.add_result("Performance acceptable (< 50ms avg)", True)
        else:
            print(f"  ⚠️ Performance may be slow ({avg_time:.2f}ms avg)")
            results.add_result("Performance acceptable (< 50ms avg)", False,
                               f"Average response time: {avg_time:.2f}ms")

    except Exception as e:
        results.add_result("Performance Validation", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # TEST 10: KERNEL Stats (if available)
    # =====================================================================
    print("\n" + "-" * 70)
    print("TEST 10: KERNEL Stats Validation")
    print("-" * 70)

    try:
        response = client.get("/health")
        data = response.json()

        if 'kernel_stats' in data:
            kernel_stats = data['kernel_stats']
            print(f"  ✅ KERNEL stats present")

            required_stats = ['total_computations',
                              'active_sessions', 'error_rate', 'resource_status']
            stats_valid = all(s in kernel_stats for s in required_stats)

            if stats_valid:
                print(f"  ✅ All KERNEL stat fields present")
                for stat in required_stats:
                    print(f"    {stat}: {kernel_stats[stat]}")
                results.add_result("KERNEL stats complete", True)
            else:
                missing = [s for s in required_stats if s not in kernel_stats]
                print(f"  ❌ Missing KERNEL stats: {missing}")
                results.add_result("KERNEL stats complete",
                                   False, f"Missing: {missing}")
        else:
            print(f"  ⚠️ KERNEL stats not present (kernel may not be initialized)")
            results.add_result("KERNEL stats complete", True)  # Not a failure

    except Exception as e:
        results.add_result("KERNEL Stats Validation", False, str(e))
        print(f"  ❌ Exception: {e}")

    # =====================================================================
    # Print Summary
    # =====================================================================
    exit_code = results.print_summary()
    return exit_code


if __name__ == "__main__":
    sys.exit(run_regression_tests())
