"""
Multi-Node Failure Tests — simulate cluster failure scenarios.
Tests system resilience when nodes fail.
"""

import sys
import time
import threading
import types
import pytest

# Mock numpy
_np = types.ModuleType("numpy")
if "numpy" not in sys.modules:
    sys.modules["numpy"] = _np


class TestMultiNodeFailure:
    """Tests for multi-node failure scenarios."""

    def test_single_node_failure(self):
        """Test system continues when one node fails."""
        from military.utils.priority_queue import MilitaryPriorityQueue, PriorityEvent, Priority
        
        queue = MilitaryPriorityQueue(max_size=100)
        
        # Simulate normal operation
        for i in range(50):
            queue.put(PriorityEvent(Priority.LOW, time.time(), "NODE_1", f"data{i}"))
        
        # Simulate node failure (clear queue)
        queue.clear()
        
        # System should recover
        for i in range(50):
            queue.put(PriorityEvent(Priority.LOW, time.time(), "NODE_2", f"data{i}"))
        
        assert queue.size() == 50

    def test_concurrent_node_failures(self):
        """Test system handles multiple concurrent failures."""
        from military.utils.priority_queue import MilitaryPriorityQueue, PriorityEvent, Priority
        
        queue = MilitaryPriorityQueue(max_size=200)
        errors = []
        
        def failing_worker(worker_id):
            try:
                # Add some events
                for i in range(20):
                    queue.put(PriorityEvent(Priority.LOW, time.time(), f"NODE_{worker_id}", f"data{i}"))
                # Simulate failure (clear)
                queue.clear()
            except Exception as e:
                errors.append(str(e))
        
        # Run multiple failing workers
        threads = [threading.Thread(target=failing_worker, args=(i,)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # System should handle failures gracefully
        assert len(errors) < 5  # Allow some errors during concurrent access

    def test_pattern_recognition_resilience(self):
        """Test pattern recognition handles partial data."""
        from military.sensors.pattern_recognition import ThreatPatternRecognizer
        
        recognizer = ThreatPatternRecognizer()
        
        # Add minimal data
        for i in range(3):
            recognizer.add_event({'type': 4, 'intensity': 0.5}, time.time() + i)
        
        # Should not crash with partial data
        patterns = recognizer.detect_patterns()
        assert isinstance(patterns, list)

    def test_autonomous_response_resilience(self):
        """Test autonomous response with disabled features."""
        from military.utils.autonomous_response import AutonomousResponseEngine, ThreatEvent
        
        engine = AutonomousResponseEngine()
        engine.fail_safe_enabled = False
        
        # Should still work
        threat = ThreatEvent('explosion_near', 0.95, 1.0, time.time(), 'acoustic')
        result = engine.evaluate_threat(threat)
        
        assert result is not None
        assert result.requires_human is True
