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
        """_LOG_CACHE must not be slower than math.log() for repeated calls.

        ISS-069: this used `time.time()`, whose resolution on this Windows
        host is **15.625 ms** (`time.get_clock_info('time').resolution`),
        to time a loop that takes well under 1 ms. The result was quantised
        to 0.0 or to noise — observed failures included
        "Cached (0.0015) not faster than direct (0.0)" — so the test was a
        coin flip regardless of how fast the cache actually is. Measured
        over 4 consecutive runs it failed 3 times with no code change.

        `time.perf_counter()` has 100 ns resolution here, and the iteration
        count is raised so the measurement spans milliseconds rather than
        microseconds. With that, the real ratio is reproducible: measured
        with `timeit` over 2M calls, `math.log(512)` is 68.45 ns and
        `_LOG_CACHE[512]` is 29.37 ns (2.33x).

        Conditions: AC power, Windows "Best performance", CPython 3.11.6.
        The assertion keeps a 1.5x allowance because a CI host may be
        loaded; it is a "not slower" guard, not a published number.
        """
        mod = _load_main_grover_attention()
        if mod is None:
            pytest.skip("Cannot load main grover_attention (PyTorch DLL issue)")

        cache = mod._LOG_CACHE
        iterations = 200_000

        # Warm up both paths so neither pays first-call costs.
        for _ in range(1000):
            _ = cache[512]
            _ = math.log(512)

        start = time.perf_counter()
        for _ in range(iterations):
            _ = cache[512]
        cached_time = time.perf_counter() - start

        start = time.perf_counter()
        for _ in range(iterations):
            _ = math.log(512)
        direct_time = time.perf_counter() - start

        # Guard against measuring nothing at all -- the defect this test had.
        assert direct_time > 1e-4, (
            f"benchmark too short to measure ({direct_time}s); raise "
            f"`iterations`"
        )
        assert cached_time <= direct_time * 1.5, (
            f"Cached ({cached_time:.6f}s) slower than direct "
            f"({direct_time:.6f}s) over {iterations} calls"
        )

    def test_log_cache_edge_cases(self):
        """Test _LOG_CACHE with edge case values."""
        mod = _load_main_grover_attention()
        if mod is None:
            pytest.skip("Cannot load main grover_attention (PyTorch DLL issue)")
        assert 2 in mod._LOG_CACHE
        assert 1024 in mod._LOG_CACHE
        assert 1025 not in mod._LOG_CACHE
        assert 1 not in mod._LOG_CACHE
