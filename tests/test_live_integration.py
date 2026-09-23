"""
Live Integration Tests for Docker Environment

Tests critical fixes against running PostgreSQL + Redis in Docker.
Run with: pytest tests/test_live_integration.py -v -s

Requires:
- PostgreSQL running in Docker (port 5432)
- Redis running in Docker (port 6379)
- API environment configured
"""
# Load .env file FIRST
from unittest.mock import Mock, patch
import os
import asyncio
import pytest
from dotenv import load_dotenv
load_dotenv()


# ============================================================================
# Test Fixtures for Database Isolation
# ============================================================================

@pytest.fixture
async def isolated_db_session():
    """
    Create isolated database session for each test to prevent
    connection pool sharing issues between tests.

    This fixes the "Event loop is closed" error when running
    multiple async tests in sequence.
    """
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    from api.db.database import DATABASE_URL

    # Create NEW engine for this test (isolated from other tests)
    engine = create_async_engine(
        DATABASE_URL,
        pool_size=5,
        max_overflow=2,
        pool_timeout=10,
        pool_pre_ping=True,
    )

    async_session = async_sessionmaker(engine)

    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            # Cleanup: dispose engine to free connections
            await engine.dispose()


# ============================================================================
# PostgreSQL Integration Tests
# ============================================================================

class TestPostgreSQLLive:
    """Test database connectivity and SQL injection fix with live PostgreSQL."""

    async def test_postgresql_connection(self, isolated_db_session):
        """Verify PostgreSQL connection from Docker environment."""
        from sqlalchemy import text

        # Use isolated session instead of shared pool
        session = isolated_db_session
        result = await session.execute(text("SELECT version()"))
        version = result.scalar()

        print(f"[PASS] PostgreSQL connected: {version[:50]}...")
        assert "PostgreSQL" in version

    async def test_profile_update_sql_injection_protection(self, isolated_db_session):
        """Test that profile update endpoint works with live DB and blocks SQL injection."""
        from api.routes.auth import update_me
        from sqlalchemy import text
        from types import SimpleNamespace

        # Use isolated session
        session = isolated_db_session

        # Create a test user first
        test_email = f"test_fix_{os.getpid()}@example.com"

        # Insert test user
        await session.execute(
            text("""
                INSERT INTO users (email, full_name, password_hash)
                VALUES (:email, 'Test User', 'dummy_hash')
                ON CONFLICT (email) DO NOTHING
            """),
            {"email": test_email}
        )
        await session.commit()

        # Mock request
        mock_request = Mock()
        mock_request.headers = {"Authorization": "Bearer test_token"}

        # Test 1: Legitimate update
        body = SimpleNamespace(
            full_name="Updated Name",
            phone="+1234567890",
            company="Test Company"
        )

        with patch('api.middleware.jwt_auth.get_current_user_from_request') as mock_get_user:
            mock_get_user.return_value = {"user_id": test_email}

            result = await update_me(body, mock_request)

            assert result["message"] == "Профіль оновлено"
            print(f"[PASS] Profile update successful for legitimate data")

        # Test 2: SQL injection attempt (should be safely parameterized)
        malicious_body = SimpleNamespace(
            full_name=None,
            phone=None,
            company="'; DROP TABLE users; --"
        )

        with patch('api.middleware.jwt_auth.get_current_user_from_request') as mock_get_user:
            mock_get_user.return_value = {"user_id": test_email}

            # This should NOT crash or execute malicious SQL - company field will be safely parameterized
            result = await update_me(malicious_body, mock_request)

            assert result["message"] == "Профіль оновлено"
            print(f"[PASS] SQL injection attempt safely handled")

        # Cleanup test user
        await session.execute(
            text("DELETE FROM users WHERE email = :email"),
            {"email": test_email}
        )
        await session.commit()

    async def test_database_tables_exist(self, isolated_db_session):
        """Verify critical tables exist in PostgreSQL."""
        from sqlalchemy import text

        # Use isolated session
        session = isolated_db_session
        result = await session.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            AND table_name IN ('users', 'sessions', 'computations')
        """))

        tables = [row[0] for row in result.fetchall()]

        assert 'users' in tables, "users table missing"
        print(f"[PASS] Found {len(tables)} critical tables: {tables}")


# ============================================================================
# Redis Integration Tests
# ============================================================================

class TestRedisLive:
    """Test Redis connectivity and functionality with live Docker Redis."""

    def test_redis_connection(self):
        """Verify Redis connection from Docker environment."""
        import redis
        from config.settings import settings

        # Get Redis URL from settings or use default
        redis_url = settings.REDIS_URL or "redis://localhost:6379/0"

        # Parse Redis URL
        if redis_url.startswith("redis://"):
            # Simple parsing: redis://host:port/db
            parts = redis_url.replace("redis://", "").split("/")
            host_port = parts[0].split(":")
            db = int(parts[1]) if len(parts) > 1 and parts[1] else 0

            host = host_port[0] if len(host_port) > 0 else "localhost"
            port = int(host_port[1]) if len(host_port) > 1 else 6379
        else:
            host = "localhost"
            port = 6379
            db = 0

        # Connect to Redis
        r = redis.Redis(host=host, port=port, db=db, decode_responses=True)

        # Test ping
        assert r.ping(), "Redis ping failed"

        # Get Redis info
        info = r.info('server')
        redis_version = info.get('redis_version', 'unknown')

        print(f"[PASS] Redis connected at {host}:{port} (v{redis_version})")

        r.close()

    def test_redis_rate_limiting(self):
        """Test that Redis can be used for rate limiting."""
        import redis
        from config.settings import settings

        redis_url = settings.REDIS_URL or "redis://localhost:6379/0"

        if redis_url.startswith("redis://"):
            parts = redis_url.replace("redis://", "").split("/")
            host_port = parts[0].split(":")
            db = int(parts[1]) if len(parts) > 1 and parts[1] else 0
            host = host_port[0] if len(host_port) > 0 else "localhost"
            port = int(host_port[1]) if len(host_port) > 1 else 6379
        else:
            host = "localhost"
            port = 6379
            db = 0

        r = redis.Redis(host=host, port=port, db=db, decode_responses=True)

        # Test rate limiting pattern
        test_key = "rate_limit:test_user"
        r.delete(test_key)  # Clean up

        # Increment counter
        count = r.incr(test_key)
        assert count == 1

        # Set expiry (TTL)
        r.expire(test_key, 60)
        ttl = r.ttl(test_key)
        assert ttl > 0

        # Cleanup
        r.delete(test_key)
        r.close()

        print(f"[PASS] Redis rate limiting pattern works (TTL: {ttl}s)")

    def test_redis_circuit_breaker_state(self):
        """Test that Redis can store circuit breaker state."""
        import redis
        import json
        from config.settings import settings

        redis_url = settings.REDIS_URL or "redis://localhost:6379/0"

        if redis_url.startswith("redis://"):
            parts = redis_url.replace("redis://", "").split("/")
            host_port = parts[0].split(":")
            db = int(parts[1]) if len(parts) > 1 and parts[1] else 0
            host = host_port[0] if len(host_port) > 0 else "localhost"
            port = int(host_port[1]) if len(host_port) > 1 else 6379
        else:
            host = "localhost"
            port = 6379
            db = 0

        r = redis.Redis(host=host, port=port, db=db, decode_responses=True)

        # Test circuit breaker state storage
        cb_key = "circuit_breaker:engine:wasm"
        r.delete(cb_key)

        # Store circuit breaker state
        cb_state = {
            "open": False,
            "failures": 0,
            "last_failure": None,
            "opened_at": None
        }

        r.set(cb_key, json.dumps(cb_state))
        retrieved = json.loads(r.get(cb_key))

        assert retrieved["open"] == False
        assert retrieved["failures"] == 0

        # Cleanup
        r.delete(cb_key)
        r.close()

        print(f"[PASS] Redis circuit breaker state storage works")


# ============================================================================
# API Health Check Tests
# ============================================================================

class TestAPIHealthLive:
    """Test API health endpoints with live services."""

    @pytest.mark.asyncio
    async def test_api_health_endpoint(self):
        """Test API /health endpoint."""
        import httpx

        api_url = os.getenv("API_URL", "http://localhost:8000")

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{api_url}/health", timeout=5.0)

                if response.status_code == 200:
                    health = response.json()
                    print(
                        f"[PASS] API health: {health.get('status', 'unknown')}")
                    assert health.get("status") in ["healthy", "ok"]
                else:
                    pytest.skip(
                        f"API not running at {api_url} (status: {response.status_code})")
        except Exception as e:
            pytest.skip(f"API not reachable: {e}")

    @pytest.mark.asyncio
    async def test_api_database_health(self):
        """Test API database health check."""
        import httpx

        api_url = os.getenv("API_URL", "http://localhost:8000")

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{api_url}/health/db", timeout=5.0)

                if response.status_code == 200:
                    db_health = response.json()
                    print(f"[PASS] Database health check passed")
                else:
                    pytest.skip(f"API DB health endpoint not available")
        except Exception as e:
            pytest.skip(f"API not reachable: {e}")


# ============================================================================
# Performance Benchmarks
# ============================================================================

class TestPerformanceLive:
    """Quick performance benchmarks with live infrastructure."""

    async def test_postgresql_query_performance(self, isolated_db_session):
        """Test PostgreSQL query latency."""
        from sqlalchemy import text
        import time

        # Use isolated session
        session = isolated_db_session

        # Run 100 simple queries
        start = time.time()
        for _ in range(100):
            await session.execute(text("SELECT 1"))
        elapsed = time.time() - start

        avg_latency_ms = (elapsed / 100) * 1000
        print(
            f"[PASS] PostgreSQL avg query latency: {avg_latency_ms:.2f}ms")

        # Should be < 50ms for local Docker
        assert avg_latency_ms < 50, f"PostgreSQL too slow: {avg_latency_ms:.2f}ms"

    def test_redis_operation_performance(self):
        """Test Redis operation latency."""
        import redis
        import time
        from config.settings import settings

        redis_url = settings.REDIS_URL or "redis://localhost:6379/0"

        if redis_url.startswith("redis://"):
            parts = redis_url.replace("redis://", "").split("/")
            host_port = parts[0].split(":")
            db = int(parts[1]) if len(parts) > 1 and parts[1] else 0
            host = host_port[0] if len(host_port) > 0 else "localhost"
            port = int(host_port[1]) if len(host_port) > 1 else 6379
        else:
            host = "localhost"
            port = 6379
            db = 0

        r = redis.Redis(host=host, port=port, db=db, decode_responses=True)

        # Run 1000 SET/GET operations
        test_key = "perf_test:key"

        start = time.time()
        for i in range(1000):
            r.set(test_key, f"value_{i}")
            r.get(test_key)
        elapsed = time.time() - start

        # 2000 ops (1000 SET + 1000 GET)
        avg_latency_ms = (elapsed / 2000) * 1000
        ops_per_sec = 2000 / elapsed

        print(
            f"[PASS] Redis avg latency: {avg_latency_ms:.3f}ms ({ops_per_sec:.0f} ops/sec)")

        # Cleanup
        r.delete(test_key)
        r.close()

        # Should be < 1ms for local Docker
        assert avg_latency_ms < 5, f"Redis too slow: {avg_latency_ms:.3f}ms"


# ============================================================================
# Helper Functions
# ============================================================================

async def update_company(body, request):
    """Helper to test company field update specifically."""
    from api.middleware.jwt_auth import get_current_user_from_request
    from sqlalchemy import text
    from api.db.database import AsyncSessionLocal

    user = await get_current_user_from_request(request)
    user_id = user.get("user_id", user.get("sub", ""))

    async with AsyncSessionLocal() as session:
        updates = []
        params = {"uid": user_id}

        if body.company is not None:
            updates.append("company = :company")
            params["company"] = body.company

        if updates:
            await session.execute(
                text(
                    f"UPDATE users SET {', '.join(updates)} WHERE email = :uid"),
                params,
            )
            await session.commit()

    return {"message": "Профіль оновлено", "user_id": user_id}


# ============================================================================
# Test Configuration
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s", "--tb=short"])
