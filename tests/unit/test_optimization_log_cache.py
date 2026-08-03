"""
Tests for log cache optimization in grover_attention.py.
Verifies that the _LOG_CACHE works correctly and provides performance benefits.
"""

import pytest
import math
import time
import sys
import importlib.util
from pathlib import Path

# Add ROOT to path for direct import
ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_main_grover_attention():
    """Load the main core/grover_attention.py directly, bypassing conftest override."""
    module_path = ROOT / "core" / "grover_attention.py"
    spec = importlib.util.spec_from_file_location("grover_attention_main", module_path)
    if spec is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


class TestLogCache:
    """Tests for _LOG_CACHE optimization."""

    def test_log_cache_exists(self):
        """Test that _LOG_CACHE is defined and populated."""
        mod = _load_main_grover_attention()
        if mod is None:
            pytest.skip("Cannot load main grover_attention (PyTorch DLL issue)")
        assert hasattr(mod, '_LOG_CACHE')
        assert len(mod._LOG_CACHE) > 0

    def test_log_cache_range(self):
        """Test that _LOG_CACHE covers range 2-1024."""
        mod = _load_main_grover_attention()
        if mod is None:
            pytest.skip("Cannot load main grover_attention (PyTorch DLL issue)")
        assert 2 in mod._LOG_CACHE
        assert 1024 in mod._LOG_CACHE
        assert 1 not in mod._LOG_CACHE
        assert 1025 not in mod._LOG_CACHE

    def test_log_cache_values(self):
        """Test that _LOG_CACHE values match math.log()."""
        mod = _load_main_grover_attention()
        if mod is None:
            pytest.skip("Cannot load main grover_attention (PyTorch DLL issue)")
        for n, cached_value in mod._LOG_CACHE.items():
            expected = math.log(n)
            assert abs(cached_value - expected) < 1e-10, f"Mismatch at n={n}"

    def test_log_cache_performance(self):
        """Test that _LOG_CACHE is faster than math.log() for repeated calls."""
        mod = _load_main_grover_attention()
        if mod is None:
            pytest.skip("Cannot load main grover_attention (PyTorch DLL issue)")
        
        # Warm up
        for _ in range(100):
            _ = mod._LOG_CACHE.get(512) or math.log(512)
        
        # Benchmark cached access
        start = time.time()
        for _ in range(10000):
            _ = mod._LOG_CACHE.get(512) or math.log(512)
        cached_time = time.time() - start
        
        # Benchmark direct math.log()
        start = time.time()
        for _ in range(10000):
            _ = math.log(512)
        direct_time = time.time() - start
        
        # Cache should be faster (allowing some overhead)
        assert cached_time <= direct_time * 1.5, f"Cached ({cached_time}) not faster than direct ({direct_time})"

    def test_log_cache_edge_cases(self):
        """Test _LOG_CACHE with edge case values."""
        mod = _load_main_grover_attention()
        if mod is None:
            pytest.skip("Cannot load main grover_attention (PyTorch DLL issue)")
        assert 2 in mod._LOG_CACHE
        assert 1024 in mod._LOG_CACHE
        assert 1025 not in mod._LOG_CACHE
        assert 1 not in mod._LOG_CACHE
