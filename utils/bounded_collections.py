"""
Bounded Data Structures - Memory-Safe Collections

Purpose: Prevent unbounded memory growth (BUG #2/#3/#13/#24)
Features: 
  - BoundedDict with automatic eviction
  - BoundedList with maximum size enforcement
  - Thread-safe operations
  - Configurable eviction policies

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: 16 April 2026
"""

from collections import OrderedDict, deque
from typing import Any, Dict, List, Optional
import threading
import time


class BoundedDict(OrderedDict):
    """
    Thread-safe dictionary with maximum size limit.

    Automatically evicts oldest entries when capacity is reached.
    Prevents memory leaks from unbounded dictionary growth.

    Security: CVE-2026-002 (Memory exhaustion DoS prevention)
    """

    def __init__(
        self,
        max_size: int = 10_000,
        eviction_policy: str = "oldest_first",
        ttl_seconds: Optional[float] = None
    ):
        """
        Initialize bounded dictionary.

        Args:
            max_size: Maximum number of entries (default: 10,000)
            eviction_policy: "oldest_first" or "lru" (least recently used)
            ttl_seconds: Time-to-live for entries (None = no expiration)

        Raises:
            ValueError: If max_size < 1
        """
        if max_size < 1:
            raise ValueError(f"max_size must be >= 1, got {max_size}")

        super().__init__()
        self.max_size = max_size
        self.eviction_policy = eviction_policy
        self.ttl_seconds = ttl_seconds
        self._lock = threading.RLock()

        # H-004/H-005 FIX: Track insertion time separately from value.
        # Previously TTL only fired for dict values containing 'created_at'.
        # Now we track insertion time independently so any value type expires.
        self._insert_times: Dict[str, float] = {}

        # Track access times for LRU policy
        if eviction_policy == "lru":
            self._access_times: Dict[str, float] = {}

    def __setitem__(self, key: str, value: Any):
        """
        Set item with automatic eviction if at capacity.

        Thread-safe and enforces max_size limit.
        """
        with self._lock:
            now = time.time()
            # If key exists, update it (refresh insertion time)
            if key in self:
                super().__setitem__(key, value)
                self._insert_times[key] = now
                if self.eviction_policy == "lru":
                    self._access_times[key] = now
                return

            # Evict if at capacity
            while len(self) >= self.max_size:
                self._evict_one()

            # Add new item, recording insertion timestamp
            super().__setitem__(key, value)
            self._insert_times[key] = now
            if self.eviction_policy == "lru":
                self._access_times[key] = now

    def _is_expired(self, key: str) -> bool:
        """
        Return True if key exists but its TTL has elapsed.
        Must be called with lock held.
        """
        if self.ttl_seconds is None:
            return False
        insert_t = self._insert_times.get(key)
        if insert_t is None:
            return False
        return (time.time() - insert_t) > self.ttl_seconds

    def __getitem__(self, key: str) -> Any:
        """
        Get item with TTL check and LRU tracking.

        H-004 FIX: TTL check now uses _insert_times (independent of value
        type) instead of inspecting the stored value for a 'created_at' key.

        Raises:
            KeyError: If key not found or expired
        """
        with self._lock:
            if not super().__contains__(key):
                raise KeyError(key)

            # H-004 FIX: Check TTL against insertion time, any value type
            if self._is_expired(key):
                super().__delitem__(key)
                self._insert_times.pop(key, None)
                if self.eviction_policy == "lru":
                    self._access_times.pop(key, None)
                raise KeyError(f"Key '{key}' expired")

            # Update access time for LRU (MUST happen before return)
            if self.eviction_policy == "lru":
                self._access_times[key] = time.time()

            return super().__getitem__(key)

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get item with default value (no exception on missing).
        HIGH-204 FIX: Use try/except around __getitem__ to avoid
        potential race condition between TTL check and retrieval.
        """
        try:
            return self[key]  # __getitem__ has its own lock
        except KeyError:
            return default

    def __delitem__(self, key: str):
        """Delete item with thread safety."""
        with self._lock:
            super().__delitem__(key)
            self._insert_times.pop(key, None)
            if self.eviction_policy == "lru":
                self._access_times.pop(key, None)

    def _evict_one(self):
        """
        Evict one entry based on policy.

        Must be called with lock held.
        """
        if not self:
            return

        if self.eviction_policy == "lru" and self._access_times:
            # Evict least recently used
            oldest_key = min(self._access_times, key=self._access_times.get)
            del self[oldest_key]
        else:
            # Evict oldest (first inserted)
            self.popitem(last=False)

    def cleanup_expired(self) -> int:
        """
        Remove all expired entries.

        H-004 FIX: Uses _insert_times (not value internals) for TTL check,
        so entries of any type (list, int, str, dict) are correctly expired.

        Returns:
            Number of entries removed
        """
        if self.ttl_seconds is None:
            return 0

        with self._lock:
            now = time.time()
            expired_keys = [
                key for key, insert_t in list(self._insert_times.items())
                if (now - insert_t) > self.ttl_seconds
            ]
            for key in expired_keys:
                if super().__contains__(key):
                    super().__delitem__(key)
                self._insert_times.pop(key, None)
                if self.eviction_policy == "lru":
                    self._access_times.pop(key, None)

            return len(expired_keys)

    def clear(self):
        """Clear all entries."""
        with self._lock:
            super().clear()
            self._insert_times.clear()
            if self.eviction_policy == "lru":
                self._access_times.clear()

    def __len__(self):
        """Thread-safe length."""
        with self._lock:
            return super().__len__()

    def __contains__(self, key: str) -> bool:
        """
        Thread-safe containment check with TTL enforcement.

        H-005 FIX: Previously delegated to OrderedDict.__contains__ without
        TTL check, so expired entries appeared as present. Now expired entries
        are evicted and reported as absent.
        """
        with self._lock:
            if not super().__contains__(key):
                return False
            if self._is_expired(key):
                super().__delitem__(key)
                self._insert_times.pop(key, None)
                if self.eviction_policy == "lru":
                    self._access_times.pop(key, None)
                return False
            return True

    def keys(self):
        """Thread-safe keys."""
        with self._lock:
            return list(super().keys())

    def values(self):
        """Thread-safe values."""
        with self._lock:
            return list(super().values())

    def items(self):
        """Thread-safe items."""
        with self._lock:
            return list(super().items())

    def get_stats(self) -> Dict[str, Any]:
        """Get dictionary statistics."""
        with self._lock:
            return {
                "current_size": len(self),
                "max_size": self.max_size,
                "utilization_pct": (len(self) / self.max_size) * 100,
                "eviction_policy": self.eviction_policy,
                "ttl_seconds": self.ttl_seconds
            }


class BoundedList:
    """
    Thread-safe list with maximum size limit.

    Automatically removes oldest entries when capacity is reached.
    Prevents memory leaks from unbounded list growth.
    """

    def __init__(self, max_size: int = 10_000):
        """
        Initialize bounded list.

        Args:
            max_size: Maximum number of entries

        Raises:
            ValueError: If max_size < 1
        """
        if max_size < 1:
            raise ValueError(f"max_size must be >= 1, got {max_size}")

        self.max_size = max_size
        # M-015 FIX: Use deque with maxlen for O(1) append+evict.
        # Previously used list.pop(0) which is O(n) — caused O(n²) behaviour
        # at 50k+ entries (verified by benchmark test).
        self._list: deque = deque(maxlen=max_size)
        self._lock = threading.RLock()

    def append(self, item: Any):
        """
        Append item with automatic eviction if at capacity.
        deque(maxlen=N) automatically drops oldest item — O(1).
        """
        with self._lock:
            self._list.append(item)

    def extend(self, items: List[Any]):
        """Extend list with multiple items."""
        with self._lock:
            self._list.extend(items)

    def __getitem__(self, index: int) -> Any:
        """Get item by index."""
        with self._lock:
            return self._list[index]

    def __len__(self) -> int:
        """Get current length."""
        with self._lock:
            return len(self._list)

    def __contains__(self, item: Any) -> bool:
        """Check if item exists."""
        with self._lock:
            return item in self._list

    def copy(self) -> List[Any]:
        """Return a shallow copy as a regular list (thread-safe snapshot)."""
        with self._lock:
            return list(self._list)

    def __iter__(self):
        """Iterate over items (snapshot to avoid lock contention)."""
        with self._lock:
            items = list(self._list)
        return iter(items)

    def clear(self):
        """Clear all items."""
        with self._lock:
            self._list.clear()

    def get_stats(self) -> Dict[str, Any]:
        """Get list statistics."""
        with self._lock:
            return {
                "current_size": len(self._list),
                "max_size": self.max_size,
                "utilization_pct": (len(self._list) / self.max_size) * 100
            }


class BoundedSet:
    """
    Thread-safe set with maximum size limit.

    Automatically removes random entries when capacity is reached.
    Prevents memory leaks from unbounded set growth.
    """

    def __init__(self, max_size: int = 10_000):
        """
        Initialize bounded set.

        Args:
            max_size: Maximum number of entries
        """
        if max_size < 1:
            raise ValueError(f"max_size must be >= 1, got {max_size}")

        self.max_size = max_size
        self._set: set = set()
        self._lock = threading.RLock()

    def add(self, item: Any):
        """Add item with automatic eviction if at capacity."""
        with self._lock:
            if item in self._set:
                return

            # Evict if at capacity
            while len(self._set) >= self.max_size:
                self._set.pop()  # Remove arbitrary item

            self._set.add(item)

    def remove(self, item: Any):
        """Remove item."""
        with self._lock:
            self._set.discard(item)

    def __contains__(self, item: Any) -> bool:
        """Check if item exists."""
        with self._lock:
            return item in self._set

    def __len__(self) -> int:
        """Get current size."""
        with self._lock:
            return len(self._set)

    def clear(self):
        """Clear all items."""
        with self._lock:
            self._set.clear()

    def get_stats(self) -> Dict[str, Any]:
        """Get set statistics."""
        with self._lock:
            return {
                "current_size": len(self._set),
                "max_size": self.max_size,
                "utilization_pct": (len(self._set) / self.max_size) * 100
            }
