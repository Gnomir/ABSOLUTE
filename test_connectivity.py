"""Quick connectivity test for PostgreSQL and Redis"""
# Load .env file FIRST before any imports
from api.db.database import test_connection, _IS_SQLITE, _DATABASE_URL_STR
import redis
import asyncio
from dotenv import load_dotenv
load_dotenv()


print("=" * 70)
print("A.B.S.O.L.U.T.E. Infrastructure Connectivity Test")
print("=" * 70)

# Test PostgreSQL
print("\n[1/2] Testing PostgreSQL...")
print(f"  Database URL: {_DATABASE_URL_STR}")
print(f"  Backend: {'PostgreSQL' if not _IS_SQLITE else 'SQLite (FALLBACK!)'}")

if not _IS_SQLITE:
    result = asyncio.run(test_connection())
    if result:
        print("  [PASS] PostgreSQL is CONNECTED and HEALTHY")
    else:
        print("  [FAIL] PostgreSQL connection FAILED")
else:
    print("  [WARN] Using SQLite fallback - PostgreSQL not configured")
    print("  Set DB_PASSWORD environment variable to use PostgreSQL")

# Test Redis
print("\n[2/2] Testing Redis...")
try:
    r = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True)
    r.ping()

    info = r.info('server')
    version = info.get('redis_version', 'unknown')

    # Test operations
    r.set("test:connectivity", "ok")
    value = r.get("test:connectivity")
    r.delete("test:connectivity")

    print(f"  [PASS] Redis is CONNECTED and HEALTHY (v{version})")
    print(f"  Read/Write test: {value}")

    r.close()
except Exception as e:
    print(f"  [FAIL] Redis connection FAILED: {e}")

print("\n" + "=" * 70)
print("Infrastructure test complete")
print("=" * 70)
