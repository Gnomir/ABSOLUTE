"""
Redis Installation and Configuration Diagnostic Script
Identifies why Redis is not running and provides actionable recommendations.
"""

import subprocess
import sys
import os


def check_redis_installed():
    """Check if Redis is installed on the system"""
    print("=" * 70)
    print("REDIS INSTALLATION DIAGNOSTIC")
    print("=" * 70)
    
    # Check common Redis executable locations on Windows
    redis_paths = [
        r"C:\Program Files\Redis\redis-server.exe",
        r"C:\Program Files\Redis\redis-server",
        r"C:\Redis\redis-server.exe",
        r"C:\Redis\redis-server",
    ]
    
    # Check PATH
    print("\n1. Checking PATH for redis-server...")
    try:
        result = subprocess.run(
            ["where", "redis-server"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print(f"   ✅ Found in PATH: {result.stdout.strip()}")
            return True
        else:
            print(f"   ❌ Not found in PATH")
    except Exception as e:
        print(f"   ❌ Error checking PATH: {e}")
    
    # Check common locations
    print("\n2. Checking common installation paths...")
    found = False
    for path in redis_paths:
        if os.path.exists(path):
            print(f"   ✅ Found: {path}")
            found = True
        else:
            print(f"   ❌ Not found: {path}")
    
    return found


def check_redis_service():
    """Check if Redis Windows service exists"""
    print("\n" + "=" * 70)
    print("REDIS SERVICE CHECK")
    print("=" * 70)
    
    print("\n3. Checking Windows Services...")
    try:
        result = subprocess.run(
            ["sc", "query"],
            capture_output=True,
            text=True
        )
        services = result.stdout.lower()
        
        if "redis" in services:
            print("   ✅ Redis service found")
            # Get service details
            result = subprocess.run(
                ["sc", "query", "redis"],
                capture_output=True,
                text=True
            )
            print(f"   Service details:\n{result.stdout}")
            return True
        else:
            print("   ❌ No Redis service found")
            return False
    except Exception as e:
        print(f"   ❌ Error checking services: {e}")
        return False


def check_redis_process():
    """Check if Redis process is running"""
    print("\n" + "=" * 70)
    print("REDIS PROCESS CHECK")
    print("=" * 70)
    
    print("\n4. Checking running processes...")
    try:
        result = subprocess.run(
            ["tasklist"],
            capture_output=True,
            text=True
        )
        processes = result.stdout.lower()
        
        if "redis" in processes:
            print("   ✅ Redis process is running")
            for line in result.stdout.split('\n'):
                if 'redis' in line.lower():
                    print(f"      {line.strip()}")
            return True
        else:
            print("   ❌ Redis process is NOT running")
            return False
    except Exception as e:
        print(f"   ❌ Error checking processes: {e}")
        return False


def check_redis_port():
    """Check if port 6379 is in use"""
    print("\n" + "=" * 70)
    print("REDIS PORT CHECK (6379)")
    print("=" * 70)
    
    print("\n5. Checking port 6379...")
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True,
            text=True
        )
        
        listening = False
        for line in result.stdout.split('\n'):
            if ':6379' in line and 'LISTENING' in line:
                print(f"   ✅ Port 6379 is LISTENING: {line.strip()}")
                listening = True
        
        if not listening:
            print("   ❌ Port 6379 is NOT listening")
            print("   This means Redis is not running")
        
        return listening
    except Exception as e:
        print(f"   ❌ Error checking port: {e}")
        return False


def test_redis_connection():
    """Test Redis connection via Python client"""
    print("\n" + "=" * 70)
    print("REDIS CONNECTION TEST")
    print("=" * 70)
    
    print("\n6. Testing Redis connection via Python client...")
    try:
        import redis
        r = redis.Redis(
            host='localhost',
            port=6379,
            socket_timeout=2,
            socket_connect_timeout=2
        )
        
        if r.ping():
            print("   ✅ Redis connection successful!")
            info = r.info()
            print(f"   Redis version: {info.get('redis_version', 'unknown')}")
            print(f"   Connected clients: {info.get('connected_clients', 0)}")
            print(f"   Used memory: {info.get('used_memory_human', 'unknown')}")
            return True
        else:
            print("   ❌ Redis ping failed")
            return False
    except Exception as e:
        print(f"   ❌ Redis connection failed: {e}")
        return False


def check_docker_redis():
    """Check if Redis is running in Docker"""
    print("\n" + "=" * 70)
    print("DOCKER REDIS CHECK")
    print("=" * 70)
    
    print("\n7. Checking Docker containers...")
    try:
        result = subprocess.run(
            ["docker", "ps", "-a"],
            capture_output=True,
            text=True
        )
        
        if "redis" in result.stdout.lower():
            print("   ✅ Redis Docker container found")
            for line in result.stdout.split('\n'):
                if 'redis' in line.lower():
                    print(f"      {line.strip()}")
            return True
        else:
            print("   ❌ No Redis Docker container found")
            return False
    except Exception as e:
        print(f"   ❌ Docker not available or error: {e}")
        return False


def provide_recommendations():
    """Provide actionable recommendations"""
    print("\n" + "=" * 70)
    print("RECOMMENDATIONS")
    print("=" * 70)
    
    print("""
Based on the diagnostic results, here are your options to get Redis running:

OPTION 1: Install Redis for Windows (Recommended for Production)
-------------------------------------------------------------------
1. Download Redis for Windows from:
   https://github.com/microsoftarchive/redis/releases
   (Use Redis-x64-3.2.100.msi)

2. Install with default settings (port 6379)

3. Redis will automatically start as a Windows Service

4. Verify installation:
   redis-cli ping
   (Should return: PONG)

OPTION 2: Run Redis via Docker (Recommended for Development)
-------------------------------------------------------------------
1. Install Docker Desktop for Windows:
   https://www.docker.com/products/docker-desktop

2. Start Redis container:
   docker run -d --name redis -p 6379:6379 redis:latest

3. Verify:
   docker ps
   redis-cli ping

OPTION 3: Use WSL2 Redis (Linux Subsystem)
-------------------------------------------------------------------
1. Enable WSL2 in Windows
2. Install Ubuntu from Microsoft Store
3. Install Redis in Ubuntu:
   sudo apt update
   sudo apt install redis-server
4. Start Redis:
   sudo service redis-server start
5. Access from Windows via localhost:6379

OPTION 4: Continue with In-Memory Fallback (Current State)
-------------------------------------------------------------------
Your system is CURRENTLY working correctly with in-memory fallback!

Benefits:
✅ No external dependencies
✅ Zero configuration needed
✅ Perfect for development and testing
✅ BoundedDict prevents memory leaks (max 10,000 entries)

Limitations:
❌ Cache not shared across workers
❌ Cache lost on server restart
❌ Not suitable for production multi-worker deployment

RECOMMENDATION:
- For DEVELOPMENT: Current setup is FINE
- For PRODUCTION: Install Redis (Option 1 or 2)
- For STAGING: Use Docker Redis (Option 2)
""")


def main():
    """Run all diagnostics"""
    print("\n" + "=" * 70)
    print("A.B.S.O.L.U.T.E. Redis Diagnostic Tool")
    print("=" * 70)
    print(f"Date: {__import__('datetime').datetime.now()}")
    print()
    
    # Run all checks
    installed = check_redis_installed()
    has_service = check_redis_service()
    process_running = check_redis_process()
    port_listening = check_redis_port()
    connection_works = test_redis_connection()
    docker_redis = check_docker_redis()
    
    # Summary
    print("\n" + "=" * 70)
    print("DIAGNOSTIC SUMMARY")
    print("=" * 70)
    
    print(f"""
Redis Installation: {'✅ Installed' if installed else '❌ Not installed'}
Windows Service:    {'✅ Exists' if has_service else '❌ Not found'}
Process Running:    {'✅ Yes' if process_running else '❌ No'}
Port 6379 Active:   {'✅ Yes' if port_listening else '❌ No'}
Connection Works:   {'✅ Yes' if connection_works else '❌ No'}
Docker Redis:       {'✅ Found' if docker_redis else '❌ Not found'}
""")
    
    if connection_works:
        print("✅ Redis is fully operational!")
    else:
        print("⚠️ Redis is NOT running - System is using in-memory fallback")
        print("   This is EXPECTED BEHAVIOR and NOT an error!")
    
    # Provide recommendations
    provide_recommendations()
    
    return 0 if connection_works else 1


if __name__ == "__main__":
    sys.exit(main())
