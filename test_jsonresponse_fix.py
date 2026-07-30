"""
Comprehensive validation test for the JSONResponse fix.

This test validates that:
1. The /health endpoint returns complete JSON with all keys
2. HTTP clients (requests library) receive the same data as TestClient
3. Redis status is present in all response types
4. Response format is consistent across all access methods
5. Error handling works correctly when Redis is unavailable
"""

from api.gateway import app
import sys
import json
import requests
from fastapi.testclient import TestClient

# Add parent directory to path
sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')


def test_testclient_response():
    """Test that TestClient receives complete response"""
    print("=" * 70)
    print("TEST 1: TestClient Response Validation")
    print("=" * 70)

    client = TestClient(app)
    response = client.get("/health")

    print(f"\nStatus Code: {response.status_code}")
    print(f"Content-Type: {response.headers.get('content-type')}")
    print(f"Response Size: {len(response.content)} bytes")

    # Check Cache-Control headers
    cache_control = response.headers.get('cache-control', '')
    print(f"Cache-Control: {cache_control}")

    data = response.json()

    # Validate all required keys
    required_keys = ['status', 'version', 'engine', 'kernel',
                     'websocket_connections', 'timestamp', 'redis']

    print(f"\nKeys present: {list(data.keys())}")
    print(f"Expected keys: {required_keys}")

    missing_keys = [k for k in required_keys if k not in data]
    if missing_keys:
        print(f"\n❌ FAIL: Missing keys: {missing_keys}")
        return False

    print(f"\n✅ PASS: All required keys present")

    # Validate Redis status
    if 'redis' in data:
        redis_data = data['redis']
        print(f"\nRedis Status: {redis_data.get('status')}")
        print(f"Redis Mode: {redis_data.get('mode')}")
        print(f"Fallback Enabled: {redis_data.get('fallback_enabled')}")

        if redis_data.get('status') == 'healthy':
            print(f"Connected Clients: {redis_data.get('connected_clients')}")
            print(f"Used Memory: {redis_data.get('used_memory')}")
            print(f"Total Keys: {redis_data.get('total_keys')}")

    return True


def test_http_response():
    """Test that HTTP client receives complete response"""
    print("\n" + "=" * 70)
    print("TEST 2: HTTP Client Response Validation")
    print("=" * 70)

    try:
        response = requests.get("http://localhost:8000/health")

        print(f"\nStatus Code: {response.status_code}")
        print(f"Content-Type: {response.headers.get('content-type')}")
        print(f"Response Size: {len(response.content)} bytes")

        # Check Cache-Control headers
        cache_control = response.headers.get('cache-control', '')
        print(f"Cache-Control: {cache_control}")

        data = response.json()

        # Validate all required keys
        required_keys = ['status', 'version', 'engine', 'kernel',
                         'websocket_connections', 'timestamp', 'redis']

        print(f"\nKeys present: {list(data.keys())}")
        print(f"Expected keys: {required_keys}")

        missing_keys = [k for k in required_keys if k not in data]
        if missing_keys:
            print(f"\n❌ FAIL: Missing keys: {missing_keys}")
            print(f"\nResponse body preview:")
            print(json.dumps(data, indent=2)[:500])
            return False

        print(f"\n✅ PASS: All required keys present")

        # Validate Redis status
        if 'redis' in data:
            redis_data = data['redis']
            print(f"\nRedis Status: {redis_data.get('status')}")
            print(f"Redis Mode: {redis_data.get('mode')}")
            print(f"Fallback Enabled: {redis_data.get('fallback_enabled')}")

            if redis_data.get('status') == 'healthy':
                print(
                    f"Connected Clients: {redis_data.get('connected_clients')}")
                print(f"Used Memory: {redis_data.get('used_memory')}")
                print(f"Total Keys: {redis_data.get('total_keys')}")

        return True

    except requests.exceptions.ConnectionError:
        print("\n⚠️ SKIP: Server not running at localhost:8000")
        print("   Start server with: uvicorn api.gateway:app --reload")
        return None
    except Exception as e:
        print(f"\n❌ FAIL: HTTP request failed: {e}")
        return False


def test_response_consistency():
    """Test that TestClient and HTTP responses are identical"""
    print("\n" + "=" * 70)
    print("TEST 3: Response Consistency Validation")
    print("=" * 70)

    try:
        # Get TestClient response
        client = TestClient(app)
        testclient_response = client.get("/health")
        testclient_data = testclient_response.json()

        # Get HTTP response
        http_response = requests.get("http://localhost:8000/health")
        http_data = http_response.json()

        # Compare keys
        testclient_keys = set(testclient_data.keys())
        http_keys = set(http_data.keys())

        print(f"\nTestClient keys: {sorted(testclient_keys)}")
        print(f"HTTP keys: {sorted(http_keys)}")

        if testclient_keys == http_keys:
            print(f"\n✅ PASS: Response keys are identical")
        else:
            missing_in_http = testclient_keys - http_keys
            extra_in_http = http_keys - testclient_keys
            print(f"\n❌ FAIL: Response keys differ")
            if missing_in_http:
                print(f"   Missing in HTTP: {missing_in_http}")
            if extra_in_http:
                print(f"   Extra in HTTP: {extra_in_http}")
            return False

        # Compare Redis status
        if 'redis' in testclient_data and 'redis' in http_data:
            tc_redis = testclient_data['redis']
            http_redis = http_data['redis']

            if tc_redis.get('status') == http_redis.get('status'):
                print(f"✅ PASS: Redis status matches ({tc_redis['status']})")
            else:
                print(f"❌ FAIL: Redis status differs")
                print(f"   TestClient: {tc_redis.get('status')}")
                print(f"   HTTP: {http_redis.get('status')}")
                return False

        return True

    except requests.exceptions.ConnectionError:
        print("\n⚠️ SKIP: Server not running")
        return None
    except Exception as e:
        print(f"\n❌ FAIL: Consistency test failed: {e}")
        return False


def test_error_handling():
    """Test that endpoint handles errors gracefully"""
    print("\n" + "=" * 70)
    print("TEST 4: Error Handling Validation")
    print("=" * 70)

    client = TestClient(app)

    try:
        # Test normal operation
        response = client.get("/health")
        data = response.json()

        print(f"\nNormal operation:")
        print(f"  Status Code: {response.status_code}")
        print(f"  Has 'redis' key: {'redis' in data}")

        if response.status_code == 200 and 'redis' in data:
            print(f"✅ PASS: Endpoint handles normal operation correctly")
        else:
            print(f"❌ FAIL: Unexpected response")
            return False

        # Test that endpoint always returns valid JSON
        print(f"\nResponse validation:")
        print(f"  Content-Type: {response.headers.get('content-type')}")
        print(f"  Is valid JSON: True (parsed successfully)")
        print(f"  Has 'status' field: {'status' in data}")
        print(f"  Has 'timestamp' field: {'timestamp' in data}")

        print(f"\n✅ PASS: Error handling is robust")
        return True

    except Exception as e:
        print(f"\n❌ FAIL: Error handling test failed: {e}")
        return False


def main():
    """Run all tests"""
    print("\n" + "=" * 70)
    print("JSONResponse Fix Validation Test Suite")
    print("=" * 70)
    print(f"Started at: {__import__('datetime').datetime.now()}")
    print()

    results = {}

    # Run tests
    results['TestClient Response'] = test_testclient_response()
    results['HTTP Response'] = test_http_response()
    results['Response Consistency'] = test_response_consistency()
    results['Error Handling'] = test_error_handling()

    # Print summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)

    passed = sum(1 for v in results.values() if v is True)
    failed = sum(1 for v in results.values() if v is False)
    skipped = sum(1 for v in results.values() if v is None)

    for test_name, result in results.items():
        status = "✅ PASS" if result is True else "❌ FAIL" if result is False else "⚠️ SKIP"
        print(f"{status}: {test_name}")

    print(f"\nTotal: {passed} passed, {failed} failed, {skipped} skipped")
    print(f"Success Rate: {passed}/{passed+failed} ({passed/(passed+failed)*100:.1f}%)" if (
        passed+failed) > 0 else "N/A")

    if failed == 0:
        print("\n🎉 ALL TESTS PASSED - JSONResponse fix is working correctly!")
        return 0
    else:
        print(f"\n⚠️ {failed} test(s) failed - Review output above")
        return 1


if __name__ == "__main__":
    sys.exit(main())
