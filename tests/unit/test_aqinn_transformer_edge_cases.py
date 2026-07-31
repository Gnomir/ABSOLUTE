"""
Edge case tests for AQINN Transformer.
Tests boundary conditions and error handling.
"""

import pytest
import torch


class TestGroverKVCacheEdgeCases:
    """
    Edge cases for GroverKVCache (the ring-buffer KV-cache).

    Historically imported as `PagedGroverCache`, but core/aqinn_transformer.py
    now has two distinct classes: `GroverKVCache` (simple ring-buffer, the
    API this suite actually exercises — max_size, insert(keys, values) with
    optional amplitudes, .utilization/.eviction_rate) and `PagedGroverCache`
    (newer block-paged design — max_tokens/page_size, mandatory 3-way insert,
    no .eviction_rate). This suite was never updated when the two split.
    """

    def test_import(self):
        """Test that aqinn_transformer can be imported."""
        from core.aqinn_transformer import GroverKVCache as PagedGroverCache
        assert PagedGroverCache is not None

    def test_instantiation(self):
        """Test basic instantiation."""
        from core.aqinn_transformer import GroverKVCache as PagedGroverCache
        cache = PagedGroverCache(max_size=100, d_model=64)
        assert cache is not None

    def test_zero_max_size(self):
        """Test with zero max_size."""
        from core.aqinn_transformer import GroverKVCache as PagedGroverCache
        cache = PagedGroverCache(max_size=0, d_model=64)
        assert cache.utilization == 0.0

    def test_utilization_empty(self):
        """Test utilization when empty."""
        from core.aqinn_transformer import GroverKVCache as PagedGroverCache
        cache = PagedGroverCache(max_size=100, d_model=64)
        assert cache.utilization == 0.0

    def test_eviction_rate_empty(self):
        """Test eviction rate when empty."""
        from core.aqinn_transformer import GroverKVCache as PagedGroverCache
        cache = PagedGroverCache(max_size=100, d_model=64)
        assert cache.eviction_rate == 0.0

    def test_insert_single(self):
        """Test inserting a single item."""
        from core.aqinn_transformer import GroverKVCache as PagedGroverCache
        cache = PagedGroverCache(max_size=100, d_model=64)
        
        keys = torch.randn(1, 64)
        values = torch.randn(1, 64)
        
        evicted = cache.insert(keys, values)
        assert isinstance(evicted, int)

    def test_insert_multiple(self):
        """Test inserting multiple items."""
        from core.aqinn_transformer import GroverKVCache as PagedGroverCache
        cache = PagedGroverCache(max_size=100, d_model=64)
        
        keys = torch.randn(10, 64)
        values = torch.randn(10, 64)
        
        evicted = cache.insert(keys, values)
        assert isinstance(evicted, int)

    def test_insert_overflow(self):
        """Test inserting when cache is full."""
        from core.aqinn_transformer import GroverKVCache as PagedGroverCache
        cache = PagedGroverCache(max_size=5, d_model=64)
        
        # Fill cache
        keys = torch.randn(10, 64)
        values = torch.randn(10, 64)
        
        evicted = cache.insert(keys, values)
        assert evicted > 0

    def test_insert_with_amplitudes(self):
        """Test inserting with amplitude values."""
        from core.aqinn_transformer import GroverKVCache as PagedGroverCache
        cache = PagedGroverCache(max_size=100, d_model=64)
        
        keys = torch.randn(5, 64)
        values = torch.randn(5, 64)
        amplitudes = torch.rand(5)
        
        evicted = cache.insert(keys, values, amplitudes)
        assert isinstance(evicted, int)
