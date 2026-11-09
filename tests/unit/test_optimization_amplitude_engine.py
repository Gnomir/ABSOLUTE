"""
Tests for optimized AmplitudeEngine in amplitude_engine.py.
Verifies that optimizations preserve correctness and improve performance.
"""

import pytest
import time


class TestAmplitudeEngineOptimization:
    """Tests for AmplitudeEngine optimizations."""

    def test_run_correctness(self):
        """Test that run() produces correct results."""
        from core.amplitude_engine import AmplitudeEngine
        
        engine = AmplitudeEngine(qubit_count=10)
        result = engine.run()
        
        # Result should be between 0 and 1
        assert 0.0 <= result <= 1.0
        
        # Should be deterministic
        result2 = engine.run()
        assert result == result2

    def test_stable_form_correctness(self):
        """Test that numerically stable form produces correct results."""
        from core.amplitude_engine import AmplitudeEngine
        
        # Test with N >= 54 (uses stable form)
        engine = AmplitudeEngine(qubit_count=100)
        result = engine.run()
        
        # Result should be valid
        assert 0.0 <= result <= 1.0
        assert not (result != result)  # Check for NaN

    def test_direct_form_correctness(self):
        """Test that direct form produces correct results for small N."""
        from core.amplitude_engine import AmplitudeEngine
        
        # Test with N < 54 (uses direct form)
        engine = AmplitudeEngine(qubit_count=10)
        result = engine.run()
        
        # Result should be valid
        assert 0.0 <= result <= 1.0
        assert not (result != result)  # Check for NaN

    def test_performance_consistency(self):
        """Test that performance is consistent across calls."""
        from core.amplitude_engine import AmplitudeEngine
        
        engine = AmplitudeEngine(qubit_count=50)
        
        # Run multiple times
        times = []
        for _ in range(10):
            start = time.perf_counter()
            engine.run()
            times.append(time.perf_counter() - start)

        # Should have consistent performance. run() is cached (sub-µs), so allow an
        # absolute floor: time.time() returned 0.0 for every call and 0 < 0 failed.
        avg_time = sum(times) / len(times)
        for t in times:
            assert abs(t - avg_time) < max(avg_time * 0.5, 1e-4), f"Inconsistent performance: {t} vs {avg_time}"

    def test_precision_parameter(self):
        """Test that precision parameter works correctly."""
        from core.amplitude_engine import AmplitudeEngine
        
        # Test different precision levels
        for precision in [2, 4, 6, 8]:
            engine = AmplitudeEngine(qubit_count=10, precision=precision)
            result = engine.run()
            
            # Result should have correct precision
            decimal_places = len(str(result).split('.')[-1]) if '.' in str(result) else 0
            assert decimal_places <= precision + 1  # Allow some floating point error

    def test_large_n_performance(self):
        """Test performance with large N values."""
        from core.amplitude_engine import AmplitudeEngine
        
        # Test with large N
        engine = AmplitudeEngine(qubit_count=1000)
        
        start = time.time()
        result = engine.run()
        elapsed = time.time() - start
        
        # Should complete quickly
        assert elapsed < 1.0, f"Large N too slow: {elapsed}s"
        
        # Result should be valid
        assert 0.0 <= result <= 1.0
