# -*- coding: utf-8 -*-
"""
Solver Result Cache — LRU Cache for Repeated Queries
═══════════════════════════════════════════════════════════════════════════════

Caches solver results for identical problem instances:
  - Deterministic results (same seed → same solution)
  - LRU eviction policy
  - Configurable cache size
  - Thread-safe implementation

Author: ORACLE — Projection Optimization Theory
Date: July 2026
═══════════════════════════════════════════════════════════════════════════════

"""

import hashlib
import time
from collections import OrderedDict
from typing import Any, Optional, Dict
from threading import Lock


# ══════════════════════════════════════════════════════════════════════════════
# LRU CACHE
# ══════════════════════════════════════════════════════════════════════════════

class SolverCache:
    """
    LRU cache for solver results.
    
    Key: problem_type + parameters hash
    Value: cached result with timestamp
    """
    
    def __init__(self, max_size: int = 1000, ttl_seconds: int = 3600):
        """
        Initialize cache.
        
        Args:
            max_size: Maximum cache entries
            ttl_seconds: Time-to-live for cache entries
        """
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self._cache: OrderedDict = OrderedDict()
        self._lock = Lock()
        self._hits = 0
        self._misses = 0
    
    def _make_key(self, problem_type: str, params: Dict[str, Any]) -> str:
        """Create cache key from problem type and parameters."""
        # Sort params for consistent hashing
        sorted_params = sorted(params.items())
        key_str = f"{problem_type}:{sorted_params}"
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def get(self, problem_type: str, params: Dict[str, Any]) -> Optional[Any]:
        """Get cached result if available."""
        with self._lock:
            key = self._make_key(problem_type, params)
            
            if key in self._cache:
                entry = self._cache[key]
                # Check TTL
                if time.time() - entry["timestamp"] < self.ttl_seconds:
                    self._hits += 1
                    self._cache.move_to_end(key)
                    return entry["result"]
                else:
                    # Expired
                    del self._cache[key]
            
            self._misses += 1
            return None
    
    def set(self, problem_type: str, params: Dict[str, Any], result: Any):
        """Cache a result."""
        with self._lock:
            key = self._make_key(problem_type, params)
            
            # Evict if at capacity
            if len(self._cache) >= self.max_size:
                self._cache.popitem(last=False)
            
            self._cache[key] = {
                "result": result,
                "timestamp": time.time(),
            }
    
    def clear(self):
        """Clear cache."""
        with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0
    
    def stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        total = self._hits + self._misses
        return {
            "size": len(self._cache),
            "max_size": self.max_size,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": self._hits / total if total > 0 else 0,
        }


# Global cache instance
_cache = SolverCache(max_size=1000, ttl_seconds=3600)


def get_cache() -> SolverCache:
    """Get global cache instance."""
    return _cache


def cached_solve(problem_type: str, params: Dict[str, Any], 
                 solver_fn: callable) -> Any:
    """
    Solve with caching.
    
    Args:
        problem_type: Problem type name
        params: Solver parameters
        solver_fn: Solver function to call on cache miss
    
    Returns:
        Cached or computed result
    """
    # Check cache
    cached = _cache.get(problem_type, params)
    if cached is not None:
        return cached
    
    # Compute result
    result = solver_fn(**params)
    
    # Cache result
    _cache.set(problem_type, params, result)
    
    return result


# ══════════════════════════════════════════════════════════════════════════════
# MODULE METADATA
# ══════════════════════════════════════════════════════════════════════════════

__version__ = "1.0.0"
__author__ = "ORACLE — Projection Optimization Theory"
__date__ = "2026-07-11"
__status__ = "PRODUCTION READY"

__all__ = [
    "SolverCache",
    "get_cache",
    "cached_solve",
]
