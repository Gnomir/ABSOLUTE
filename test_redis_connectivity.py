"""
Test Redis connectivity on different hosts and ports
"""
import redis
import socket

def test_connection(host, port, timeout=2):
    """Test if we can connect to Redis"""
    try:
        r = redis.Redis(host=host, port=port, socket_timeout=timeout, socket_connect_timeout=timeout)
        if r.ping():
            info = r.info()
            print(f"  ✅ SUCCESS: {host}:{port}")
            print(f"     Redis version: {info.get('redis_version')}")
            print(f"     Connected clients: {info.get('connected_clients')}")
            print(f"     Used memory: {info.get('used_memory_human')}")
            print(f"     Uptime: {info.get('uptime_in_seconds')} seconds")
            return True
        else:
            print(f"  ❌ PING failed: {host}:{port}")
            return False
    except redis.ConnectionError as e:
        print(f"  ❌ Connection failed: {host}:{port} - {str(e)[:80]}")
        return False
    except Exception as e:
        print(f"  ❌ Error: {host}:{port} - {str(e)[:80]}")
        return False

def check_port(host, port):
    """Check if port is open"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex((host, port))
        sock.close()
        if result == 0:
            print(f"  ✅ Port {port} is OPEN on {host}")
            return True
        else:
            print(f"  ❌ Port {port} is CLOSED on {host}")
            return False
    except Exception as e:
        print(f"  ❌ Error checking port: {e}")
        return False

print("=" * 70)
print("Redis Connectivity Test")
print("=" * 70)

# Test common Redis hosts/ports
hosts_to_test = [
    ("localhost", 6379),
    ("127.0.0.1", 6379),
    ("::1", 6379),
    ("0.0.0.0", 6379),
    ("localhost", 6380),
    ("127.0.0.1", 6380),
]

print("\n1. Testing Redis connections...")
for host, port in hosts_to_test:
    test_connection(host, port)

print("\n2. Checking port status...")
for host, port in hosts_to_test:
    check_port(host, port)

# Try to find Redis by scanning common ports
print("\n3. Scanning common Redis ports on 127.0.0.1...")
for port in [6379, 6380, 6381, 26379]:
    check_port("127.0.0.1", port)

print("\n4. Checking if any process is listening on port 6379...")
import subprocess
try:
    result = subprocess.run(["netstat", "-ano"], capture_output=True, text=True)
    for line in result.stdout.split('\n'):
        if ':6379' in line and 'LISTENING' in line:
            print(f"  {line.strip()}")
except Exception as e:
    print(f"  Error: {e}")

print("\n" + "=" * 70)
print("Done!")
print("=" * 70)
