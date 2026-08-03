"""
Integration tests — Military ↔ Core ↔ API end-to-end.
Verifies that military routes correctly connect to core engine.
"""

import sys
import time
import types
import pytest

# Mock numpy
_np = types.ModuleType("numpy")
if "numpy" not in sys.modules:
    sys.modules["numpy"] = _np


class TestMilitaryCoreIntegration:
    """Integration tests for military module."""

    def test_iff_route_imports(self):
        """Test IFF route can import core engine."""
        # This tests the import chain: military.routes.iff → api.routes._engine_shared
        # If this works, the connection is valid
        try:
            from military.routes.iff import router
            assert router is not None
        except ImportError as e:
            # If torch DLL fails, skip
            if "torch" in str(e) or "DLL" in str(e):
                pytest.skip("PyTorch DLL issue")
            else:
                raise

    def test_freq_hop_independence(self):
        """Test FHSS module works independently."""
        from military.routes.freq_hop import _fxhash64, _fhss_next_state
        
        # Test FxHash64
        result = _fxhash64(12345)
        assert isinstance(result, int)
        assert 0 <= result <= 0xFFFFFFFFFFFFFFFF
        
        # Test FHSS state transition
        next_state = _fhss_next_state(1000, 5000)
        assert isinstance(next_state, int)

    def test_priority_queue_thread_safety(self):
        """Test priority queue is thread-safe."""
        import threading
        from military.utils.priority_queue import MilitaryPriorityQueue, PriorityEvent, Priority
        
        queue = MilitaryPriorityQueue(max_size=100)
        errors = []
        
        def worker(worker_id):
            try:
                for i in range(50):
                    queue.put(PriorityEvent(Priority.LOW, time.time(), f"TEST_{worker_id}", f"data{i}"))
            except Exception as e:
                errors.append(str(e))
        
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        assert len(errors) == 0
        assert queue.size() > 0

    def test_pattern_recognition_basic(self):
        """Test pattern recognition module works."""
        from military.sensors.pattern_recognition import ThreatPatternRecognizer
        
        recognizer = ThreatPatternRecognizer()
        
        # Add events
        for i in range(10):
            recognizer.add_event({'type': 4, 'intensity': 0.5}, time.time() + i)
        
        # Detect patterns
        patterns = recognizer.detect_patterns()
        assert isinstance(patterns, list)

    def test_energy_manager_basic(self):
        """Test energy manager module works."""
        from military.utils.energy_manager import EnergyManager, PowerMode
        
        manager = EnergyManager(battery_mah=5000)
        manager.set_mode(PowerMode.LOW_POWER)
        
        metrics = manager.get_metrics()
        assert metrics.power_mw > 0
        assert metrics.remaining_hours > 0
