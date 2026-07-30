"""
Run Redis diagnostics using PowerShell
"""
import subprocess
import sys


def run_diagnostics():
    print("=" * 70)
    print("Running Redis Diagnostics...")
    print("=" * 70)

    # Check Redis service
    print("\n1. Checking Redis Windows Service...")
    try:
        result = subprocess.run(
            ["C:\\Program Files\\PowerShell\\7\\pwsh.exe",
             "-Command",
             "Get-Service | Where-Object {$_.Name -like '*redis*'} | Format-Table Name, Status, StartType -AutoSize"],
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        print(result.stdout)
        if result.stderr:
            print(f"Errors: {result.stderr}")
    except Exception as e:
        print(f"Error: {e}")

    # Check Redis process
    print("\n2. Checking Redis Process...")
    try:
        result = subprocess.run(
            ["tasklist"],
            capture_output=True,
            text=True
        )
        redis_processes = [line for line in result.stdout.split(
            '\n') if 'redis' in line.lower()]
        if redis_processes:
            print("Redis processes found:")
            for proc in redis_processes:
                print(f"  {proc}")
        else:
            print("No Redis processes found")
    except Exception as e:
        print(f"Error: {e}")

    # Check port 6379
    print("\n3. Checking Port 6379...")
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True,
            text=True
        )
        port_lines = [line for line in result.stdout.split(
            '\n') if ':6379' in line and 'LISTENING' in line]
        if port_lines:
            print("Port 6379 is LISTENING:")
            for line in port_lines:
                print(f"  {line.strip()}")
        else:
            print("Port 6379 is NOT listening")
    except Exception as e:
        print(f"Error: {e}")

    # Test Redis connection
    print("\n4. Testing Redis Connection...")
    try:
        import redis
        r = redis.Redis(host='localhost', port=6379,
                        socket_timeout=2, socket_connect_timeout=2)
        if r.ping():
            print("✅ Redis connection successful!")
            info = r.info()
            print(f"Redis version: {info.get('redis_version', 'unknown')}")
        else:
            print("❌ Redis ping failed")
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")

    # Check if redis-cli exists
    print("\n5. Checking redis-cli...")
    try:
        result = subprocess.run(
            ["where", "redis-cli"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print(f"✅ redis-cli found: {result.stdout.strip()}")
        else:
            print("❌ redis-cli not found in PATH")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    run_diagnostics()
