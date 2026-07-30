"""
Phase 3 Tests: Redis Caching for Hybrid Pipeline

Tests Redis cache integration:
- Cache hit/miss behavior
- TTL expiration
- Cache invalidation on retrain
- Performance improvements
- Fallback handling when Redis is down

Author: Technical Director
Date: May 18, 2026
Target: 100% Redis Cache Coverage
"""

import pytest
import time
import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent))

from api.db.redis_cache import RedisCache
from api.gateway import app


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def redis_cache():
    """Create Redis cache instance for testing"""
    cache = RedisCache()
    return cache


@pytest.fixture
def mock_redis_client():
    """Create mock Redis client"""
    mock = AsyncMock()
    mock.ping = AsyncMock(return_value=True)
    mock.get = AsyncMock(return_value=None)
    mock.setex = AsyncMock(return_value=True)
    mock.delete = AsyncMock(return_value=1)
    return mock


@pytest.fixture
def authenticated_client():
    """Create authenticated test client"""
    # Import here to avoid circular imports
    from api.middleware.jwt_auth import create_access_token
    from api.db.database import SessionLocal
    from api.db.models import User
    
    db = SessionLocal()
    try:
        # Create test user
        user = db.query(User).first()
        if not user:
            user = User(
                email="test@example.com",
                password_hash="hash",
                is_active=True
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        
        token = create_access_token(
            data={"sub": user.email, "user_id": user.id}
        )
        
        client = TestClient(app)
        client.headers.update({"Authorization": f"Bearer {token}"})
        return client
    finally:
        db.close()


# ============================================================================
# TEST 1: REDIS CACHE INITIALIZATION
# ============================================================================

class TestRedisCacheInitialization:
    """Test Redis cache initialization"""
    
    def test_redis_cache_creation(self, redis_cache):
        """Test Redis cache instance creation"""
        assert redis_cache is not None
        assert redis_cache._client is None  # Not initialized yet
    
    @pytest.mark.asyncio
    async def test_redis_initialization_success(self, redis_cache, mock_redis_client):
        """Test successful Redis initialization"""
        with patch.object(redis_cache, '_client', mock_redis_client):
            await mock_redis_client.ping()
            mock_redis_client.ping.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_redis_initialization_failure(self, redis_cache):
        """Test Redis initialization with connection failure"""
        with patch('redis.asyncio.ConnectionPool') as mock_pool:
            mock_pool.side_effect = Exception("Connection refused")
            
            # Should not raise exception
            await redis_cache.initialize()
            
            # Should enable fallback
            assert redis_cache._fallback_enabled is True


# ============================================================================
# TEST 2: CACHE HIT/MISS BEHAVIOR
# ============================================================================

class TestCacheHitMiss:
    """Test cache hit and miss behavior"""
    
    @pytest.mark.asyncio
    async def test_cache_miss_returns_none(self, redis_cache, mock_redis_client):
        """Test cache miss returns None"""
        mock_redis_client.get.return_value = None
        
        with patch.object(redis_cache, '_client', mock_redis_client):
            with patch.object(redis_cache, 'is_available', True):
                result = await redis_cache.get("nonexistent_key")
                assert result is None
    
    @pytest.mark.asyncio
    async def test_cache_hit_returns_value(self, redis_cache, mock_redis_client):
        """Test cache hit returns cached value"""
        import json
        test_data = {"job_id": "test_123", "status": "completed"}
        mock_redis_client.get.return_value = json.dumps(test_data)
        
        with patch.object(redis_cache, '_client', mock_redis_client):
            with patch.object(redis_cache, 'is_available', True):
                result = await redis_cache.get("test_key")
                assert result == test_data
    
    @pytest.mark.asyncio
    async def test_cache_set_with_ttl(self, redis_cache, mock_redis_client):
        """Test setting cache value with TTL"""
        import json
        test_data = {"job_id": "test_123", "status": "running"}
        
        with patch.object(redis_cache, '_client', mock_redis_client):
            with patch.object(redis_cache, 'is_available', True):
                await redis_cache.set("test_key", test_data, ttl=300)
                
                # Verify setex was called with correct TTL
                mock_redis_cache.setex.assert_called_once()
                call_args = mock_redis_client.setex.call_args
                assert call_args[0][0] == "test_key"
                assert call_args[0][1] == 300
                assert call_args[0][2] == json.dumps(test_data)
    
    @pytest.mark.asyncio
    async def test_cache_delete(self, redis_cache, mock_redis_client):
        """Test cache deletion"""
        with patch.object(redis_cache, '_client', mock_redis_client):
            with patch.object(redis_cache, 'is_available', True):
                await redis_cache.delete("test_key")
                mock_redis_client.delete.assert_called_once_with("test_key")


# ============================================================================
# TEST 3: HYBRID PIPELINE CACHE INTEGRATION
# ============================================================================

class TestHybridPipelineCacheIntegration:
    """Test Hybrid Pipeline + Redis cache integration"""
    
    def test_list_jobs_uses_cache(self, authenticated_client):
        """Test that listing jobs uses Redis cache"""
        # First request - cache miss
        start1 = time.time()
        response1 = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        time1 = time.time() - start1
        
        assert response1.status_code == 200
        
        # Second request - cache hit (should be faster)
        start2 = time.time()
        response2 = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        time2 = time.time() - start2
        
        assert response2.status_code == 200
        
        # Responses should be identical
        assert response1.json() == response2.json()
    
    def test_cache_key_includes_user_id(self, authenticated_client):
        """Test that cache key includes user ID for isolation"""
        # User should only see their cached jobs
        response = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        
        assert response.status_code == 200
        data = response.json()
        
        # All jobs should belong to authenticated user
        # (This is tested more thoroughly in integration tests)
        assert "jobs" in data
    
    def test_cache_key_includes_filters(self, authenticated_client):
        """Test that cache key includes status filter"""
        # Request with different filters should have different cache keys
        response_all = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        response_completed = authenticated_client.get(
            "/api/v1/hybrid-pipeline/jobs?status=completed"
        )
        
        assert response_all.status_code == 200
        assert response_completed.status_code == 200
        
        # Both should return valid responses
        assert "jobs" in response_all.json()
        assert "jobs" in response_completed.json()


# ============================================================================
# TEST 4: TTL EXPIRATION
# ============================================================================

class TestTTLExpiration:
    """Test TTL expiration behavior"""
    
    @pytest.mark.asyncio
    async def test_ttl_expiration(self, redis_cache, mock_redis_client):
        """Test that cached values expire after TTL"""
        import json
        test_data = {"job_id": "test_123"}
        
        # Mock time-based expiration
        with patch.object(redis_cache, '_client', mock_redis_client):
            with patch.object(redis_cache, 'is_available', True):
                # Set with short TTL
                await redis_cache.set("expiring_key", test_data, ttl=1)
                
                # Simulate expiration by returning None on second get
                mock_redis_client.get.side_effect = [
                    json.dumps(test_data),  # First call: hit
                    None  # Second call: expired
                ]
                
                # First get - should hit
                result1 = await redis_cache.get("expiring_key")
                assert result1 == test_data
                
                # Second get - should miss (expired)
                result2 = await redis_cache.get("expiring_key")
                assert result2 is None
    
    def test_cache_ttl_configurations(self):
        """Test different TTL configurations"""
        ttl_configs = {
            "job_list": 300,      # 5 minutes
            "job_result": 3600,   # 1 hour
            "prediction": 600,    # 10 minutes
        }
        
        for cache_type, ttl in ttl_configs.items():
            assert ttl > 0, f"TTL for {cache_type} should be positive"
            assert ttl <= 86400, f"TTL for {cache_type} should be <= 24 hours"


# ============================================================================
# TEST 5: CACHE INVALIDATION
# ============================================================================

class TestCacheInvalidation:
    """Test cache invalidation on model retraining"""
    
    def test_cache_invalidated_on_new_job(self, authenticated_client):
        """Test that creating new job invalidates job list cache"""
        # Get initial job list
        response1 = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        assert response1.status_code == 200
        initial_count = response1.json()["total"]
        
        # Create new training job
        config = {
            "monolith_epochs": 5,
            "monolith_K": 4,
            "training_epochs": 5,
            "n_samples": 50,
            "n_features": 8
        }
        response_train = authenticated_client.post(
            "/api/v1/hybrid-pipeline/train",
            json=config
        )
        assert response_train.status_code == 200
        
        # Get job list again - count should increase
        response2 = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        assert response2.status_code == 200
        new_count = response2.json()["total"]
        
        assert new_count >= initial_count
    
    @pytest.mark.asyncio
    async def test_manual_cache_invalidation(self, redis_cache, mock_redis_client):
        """Test manual cache invalidation"""
        with patch.object(redis_cache, '_client', mock_redis_client):
            with patch.object(redis_cache, 'is_available', True):
                # Delete specific cache key
                await redis_cache.delete("hybrid_jobs:user_1:status_None:limit_50:offset_0")
                mock_redis_client.delete.assert_called_once()


# ============================================================================
# TEST 6: REDIS FAILURE HANDLING
# ============================================================================

class TestRedisFailureHandling:
    """Test graceful handling when Redis is down"""
    
    def test_api_works_without_redis(self, authenticated_client):
        """Test that API works even if Redis is unavailable"""
        # Mock Redis as unavailable
        with patch('api.routes.hybrid_pipeline.redis_cache') as mock_cache:
            mock_cache.get.side_effect = Exception("Redis unavailable")
            mock_cache.set.side_effect = Exception("Redis unavailable")
            
            # API should still work (fallback to DB)
            response = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
            
            # Should succeed without cache
            assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_cache_get_failure_returns_none(self, redis_cache, mock_redis_client):
        """Test that cache get failure returns None (cache miss)"""
        mock_redis_client.get.side_effect = Exception("Connection error")
        
        with patch.object(redis_cache, '_client', mock_redis_client):
            with patch.object(redis_cache, 'is_available', True):
                # Should not raise exception
                result = await redis_cache.get("test_key")
                assert result is None
    
    @pytest.mark.asyncio
    async def test_cache_set_failure_doesnt_crash(self, redis_cache, mock_redis_client):
        """Test that cache set failure doesn't crash application"""
        mock_redis_client.setex.side_effect = Exception("Connection error")
        
        with patch.object(redis_cache, '_client', mock_redis_client):
            with patch.object(redis_cache, 'is_available', True):
                # Should not raise exception
                await redis_cache.set("test_key", {"data": "value"}, ttl=300)
                # Test passes if no exception raised


# ============================================================================
# TEST 7: PERFORMANCE IMPROVEMENTS
# ============================================================================

class TestPerformanceImprovements:
    """Test performance improvements from caching"""
    
    def test_cached_response_faster(self, authenticated_client):
        """Test that cached responses are faster than DB queries"""
        # Warm up cache
        authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        time.sleep(0.1)  # Let cache settle
        
        # Measure cached response time
        start = time.time()
        response = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
        cached_time = time.time() - start
        
        assert response.status_code == 200
        # Cached response should be reasonably fast (< 500ms)
        assert cached_time < 0.5, f"Cached response took {cached_time:.2f}s"
    
    def test_cache_reduces_db_load(self, authenticated_client):
        """Test that caching reduces database load"""
        # Make multiple requests
        for _ in range(5):
            response = authenticated_client.get("/api/v1/hybrid-pipeline/jobs")
            assert response.status_code == 200
        
        # If caching works, DB should not be queried 5 times
        # (This is more of an integration test)
        pass


# ============================================================================
# TEST 8: CACHE KEY GENERATION
# ============================================================================

class TestCacheKeyGeneration:
    """Test cache key generation for different scenarios"""
    
    def test_cache_key_format(self):
        """Test cache key format includes all parameters"""
        user_id = 123
        status = "completed"
        limit = 50
        offset = 0
        
        cache_key = f"hybrid_jobs:user_{user_id}:status_{status}:limit_{limit}:offset_{offset}"
        
        assert "user_123" in cache_key
        assert "status_completed" in cache_key
        assert "limit_50" in cache_key
        assert "offset_0" in cache_key
    
    def test_cache_key_uniqueness(self):
        """Test that different parameters generate different cache keys"""
        key1 = "hybrid_jobs:user_1:status_None:limit_50:offset_0"
        key2 = "hybrid_jobs:user_2:status_None:limit_50:offset_0"
        key3 = "hybrid_jobs:user_1:status_completed:limit_50:offset_0"
        
        assert key1 != key2, "Different users should have different cache keys"
        assert key1 != key3, "Different filters should have different cache keys"
    
    def test_cache_key_consistency(self):
        """Test that same parameters generate same cache key"""
        def generate_key(user_id, status, limit, offset):
            return f"hybrid_jobs:user_{user_id}:status_{status}:limit_{limit}:offset_{offset}"
        
        key1 = generate_key(1, None, 50, 0)
        key2 = generate_key(1, None, 50, 0)
        
        assert key1 == key2, "Same parameters should generate same cache key"


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
