"""
Manual Redis Fallback Test - Direct Validation
================================================
Tests Redis health monitoring using direct process control
"""
import sys
import time
import requests
import subprocess
import os

try:
    import redis
except ImportError:
    print("ERROR: redis package required. Install: pip install redis")
    sys.exit(1)

HEALTH_URL = "http://localhost:8000/health"


def get_health():
    """Get health endpoint"""
    try:
        resp = requests.get(HEALTH_URL, timeout=5)
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


def check_redis():
    """Check if Redis is available"""
    try:
        r = redis.Redis(host='localhost', port=6379)
        return r.ping()
    except:
        return False


def find_redis_pid():
    """Find Redis PID from netstat"""
    try:
        result = subprocess.run(
            ['netstat', '-ano'],
            capture_output=True,
            text=True
        )
        for line in result.stdout.split('\n'):
            if ':6379' in line and 'LISTENING' in line:
                parts = line.split()
                if parts:
                    pid = parts[-1]
                    return int(pid)
    except:
        pass
    return None


def kill_redis(pid):
    """Kill Redis process"""
    try:
        subprocess.run(
            ['taskkill', '/PID', str(pid), '/F'],
            capture_output=True
        )
        return True
    except:
        return False


def start_redis():
    """Start Redis server"""
    redis_paths = [
        r"C:\Program Files\Redis\redis-server.exe",
        "redis-server.exe",
        "redis-server"
    ]

    for path in redis_paths:
        try:
            subprocess.Popen(
                [path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            return True
        except:
            continue
    return False


def main():
    print("=" * 80)
    print("MANUAL REDIS FALLBACK TEST")
    print("=" * 80)
    print()

    # Phase 1: Initial Healthy State
    print("PHASE 1: Initial Healthy State")
    print("-" * 80)

    redis_available = check_redis()
    print(f"✓ Redis PING: {redis_available}")

    health = get_health()
    print(f"✓ Health status: {health.get('status')}")
    print(f"✓ Redis in response: {'redis' in health}")

    if 'redis' in health:
        print(f"  Redis status: {health['redis']['status']}")
        print(f"  Redis mode: {health['redis']['mode']}")
        print(f"  Fallback enabled: {health['redis']['fallback_enabled']}")

    print()

    # Monitor for 30 seconds
    print("Monitoring for 30 seconds...")
    for i in range(3):
        time.sleep(10)
        h = get_health()
        print(f"  [{i+1}] Status: {h.get('status')}, Has redis key: {'redis' in h}")

    print()

    # Phase 2: Stop Redis
    print("PHASE 2: Stopping Redis")
    print("-" * 80)

    pid = find_redis_pid()
    if pid:
        print(f"✓ Found Redis PID: {pid}")
        print(f"  Killing process...")
        kill_redis(pid)
        time.sleep(5)

        redis_available = check_redis()
        print(f"✓ Redis PING after kill: {redis_available}")

        # Wait for system to detect
        print("  Waiting for system to detect...")
        time.sleep(15)

        health = get_health()
        print(f"✓ Health status: {health.get('status')}")
        print(f"✓ Redis in response: {'redis' in health}")

        if 'redis' in health:
            print(f"  Redis status: {health['redis']['status']}")
            print(f"  Redis mode: {health['redis']['mode']}")
            print(f"  Fallback enabled: {health['redis']['fallback_enabled']}")

        # Monitor during fallback
        print("\nMonitoring during fallback (30 seconds)...")
        for i in range(3):
            time.sleep(10)
            h = get_health()
            has_redis = 'redis' in h
            redis_status = h.get('redis', {}).get('status', 'N/A')
            print(f"  [{i+1}] Status: {h.get('status')}, Redis: {redis_status}")
    else:
        print("✗ Could not find Redis PID")
        print("  Trying Redis SHUTDOWN command...")
        try:
            r = redis.Redis(host='localhost', port=6379)
            r.shutdown(nosave=True)
            time.sleep(5)
            print("✓ Redis SHUTDOWN sent")
        except Exception as e:
            print(f"✗ Failed: {e}")

    print()

    # Phase 3: Restart Redis
    print("PHASE 3: Restarting Redis")
    print("-" * 80)

    print("  Starting Redis...")
    started = start_redis()

    if started:
        print("✓ Redis start command sent")
        print("  Waiting for Redis to be ready...")

        for i in range(10):
            time.sleep(3)
            if check_redis():
                print(f"✓ Redis available after {i*3} seconds")
                break
        else:
            print("⚠ Redis may not be fully ready yet")

        time.sleep(10)

        health = get_health()
        print(f"✓ Health status: {health.get('status')}")
        print(f"✓ Redis in response: {'redis' in health}")

        if 'redis' in health:
            print(f"  Redis status: {health['redis']['status']}")
            print(f"  Redis mode: {health['redis']['mode']}")

            if health['redis']['status'] == 'healthy':
                print(
                    f"  Connected clients: {health['redis'].get('connected_clients')}")
                print(f"  Used memory: {health['redis'].get('used_memory')}")
                print(f"  Total keys: {health['redis'].get('total_keys')}")

        # Monitor during recovery
        print("\nMonitoring during recovery (30 seconds)...")
        for i in range(3):
            time.sleep(10)
            h = get_health()
            has_redis = 'redis' in h
            redis_status = h.get('redis', {}).get('status', 'N/A')
            print(f"  [{i+1}] Status: {h.get('status')}, Redis: {redis_status}")
    else:
        print("✗ Failed to start Redis automatically")
        print("  Please start Redis manually and re-test")

    print()
    print("=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
