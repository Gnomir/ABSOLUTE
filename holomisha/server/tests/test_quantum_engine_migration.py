"""
Tests for Quantum Engine Migration to Dual-Core Engine in the new server
Validating enhanced formal verification capabilities and Linear Mathematics implementation
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import unittest
import asyncio
import numpy as np
from unittest.mock import AsyncMock, MagicMock, patch

from server.core.dual_core_engine import DualCoreEngine
from server.core.linear_math_coordinator import LinearMathCoordinator


class TestQuantumEngineMigration(unittest.TestCase):
    """Test suite for migrated quantum engine capabilities with enhanced formal verification"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.dual_core_engine = DualCoreEngine()
        
    def test_deterministic_verification_with_mathematical_certainty(self):
        """Test deterministic verification with mathematical certainty"""
        code_artifact = """
def sample_function():
    # Auto-generated docstring by HoloMisha Omega.
    x = 1
    y = 2
    return x + y
"""
        
        # Run verification multiple times to ensure determinism
        results = []
        for _ in range(5):
            result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
            results.append(result)
        
        # All results should be identical (deterministic)
        first_result = results[0]
        for result in results[1:]:
            self.assertEqual(result["result"], first_result["result"])
            self.assertEqual(result["deterministic_verification"], first_result["deterministic_verification"])
            self.assertEqual(result["linear_mathematics_applied"], first_result["linear_mathematics_applied"])
            self.assertEqual(result["mathematical_certainty"], first_result["mathematical_certainty"])
    
    def test_o_sqrt_n_complexity_maintained(self):
        """Test that O(√N) complexity is maintained in migrated engine"""
        # Test various input sizes to confirm √N scaling
        test_sizes = [10, 100, 1000, 10000]
        
        for size in test_sizes:
            # Create a test code artifact of the given size
            code_artifact = "x = 1\n" * size
            
            # Execute verification
            result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
            
            # Verify that complexity analysis shows O(√N)
            complexity_analysis = result.get("complexity_analysis", {})
            self.assertEqual(complexity_analysis.get("theoretical_complexity"), "O(√N)")
            
            # Verify actual complexity factor is approximately √N where N = len(artifact)
            n = len(code_artifact)
            expected_sqrt_n = n ** 0.5 if n > 0 else 0
            actual_factor = complexity_analysis.get("actual_complexity_factor", 0)

            # Allow small tolerance for floating point comparison
            self.assertAlmostEqual(actual_factor, expected_sqrt_n, delta=0.1)
    
    def test_linear_mathematics_transformation_with_adaptive_matrix_sizing(self):
        """Test Linear Mathematics transformation with adaptive matrix sizing"""
        code_artifact = """
def adaptive_matrix_func():
    # Auto-generated docstring by HoloMisha Omega.
    data = [1, 2, 3, 4, 5]
    result = []
    for item in data:
        result.append(item * 2)
    return result
"""
        
        result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
        
        # Check that linear mathematics was applied
        self.assertTrue(result["linear_mathematics_applied"])
        self.assertTrue(result["deterministic_verification"])
        self.assertIn("input_vector", result)
        self.assertIn("result_vector", result)
        self.assertIn("properties_checked", result)
        self.assertIn("property_results", result)
        
        # Verify matrix operations were performed
        self.assertTrue(result.get("sparse_matrix_operations_available", False))
    
    def test_performance_metrics_tracking(self):
        """Test performance metrics tracking"""
        code_artifact = "x = 1"
        
        result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
        
        # Check performance metrics
        self.assertIn("performance", result)
        performance = result["performance"]
        self.assertIn("duration_nanoseconds", performance)
        self.assertIn("code_size", performance)
        self.assertIn("sqrt_n_complexity", performance)
        
        # Duration should be a positive number
        self.assertGreater(performance["duration_nanoseconds"], 0)
        
        # Code size should match the input
        self.assertEqual(performance["code_size"], len(code_artifact))
    
    def test_mathematical_precision_and_system_optimization(self):
        """Test mathematical precision and system optimization features"""
        code_artifact = """
def precise_calculation():
    # Auto-generated docstring by HoloMisha Omega.
    a = 3.14159265358979323846264338327950288  # Pi to high precision
    b = 2.71828182845904523536028747135266249  # e to high precision
    c = (1 + 5**0.5) / 2  # Golden ratio to high precision
    return a * b * c
"""
        
        result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
        
        # Verify precision metrics
        self.assertIn("verification_confidence", result)
        confidence = result["verification_confidence"]
        self.assertIsInstance(confidence, float)
        self.assertGreaterEqual(confidence, 0.0)
        self.assertLessEqual(confidence, 1.0)
        
        # Check system tolerance
        self.assertIn("system_tolerance", result)
        tolerance = result["system_tolerance"]
        self.assertGreater(tolerance, 0)
    
    def test_python_fallback_engine_formal_verification_methods(self):
        """Test Python fallback engine with formal verification methods"""
        code_artifact = """
def safe_function():
    # Auto-generated docstring by HoloMisha Omega.
    # Zero-State Integrity: Initialize with known safe values
    counter = 0
    buffer = [0] * 10
    
    # Memory Safety Proof: Bounds checking
    for i in range(len(buffer)):
        if 0 <= i < len(buffer):
            buffer[i] = i
    
    # Logical Invariance: Maintain consistent state
    assert sum(buffer) == sum(range(len(buffer)))
    
    # Infinite Loop Immunity: Bounded iteration
    iterations = 0
    max_iterations = 100
    while iterations < max_iterations:
        iterations += 1
        if iterations >= max_iterations:
            break
    
    return buffer
"""
        
        result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
        
        # Verify that the Python fallback was used (since we didn't mock Rust)
        self.assertEqual(result["core_used"], "python")
        
        # Check that all properties were verified
        self.assertIn("properties_checked", result)
        self.assertIn("property_results", result)
        
        # Verify four pillars verification
        self.assertIn("four_pillars_verification", result)
        four_pillars = result["four_pillars_verification"]
        
        self.assertTrue(four_pillars.get("zero_state_integrity_verified", False))
        self.assertTrue(four_pillars.get("memory_safety_proof_verified", False))
        self.assertTrue(four_pillars.get("logical_invariance_verified", False))
        self.assertTrue(four_pillars.get("infinite_loop_immunity_verified", False))
    
    def test_both_cores_support_enhanced_verification_methods(self):
        """Test that both Rust and Python cores support enhanced verification methods"""
        code_artifact = "simple_var = 42"
        
        result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
        
        # Since we don't have the Rust implementation, we should get Python results
        # but the interface should be the same for both cores
        expected_fields = [
            "verification_type",
            "result", 
            "linear_mathematics_applied",
            "deterministic_verification",
            "mathematical_proof_available",
            "verification_confidence",
            "input_vector",
            "result_vector",
            "properties_checked",
            "property_results",
            "system_tolerance",
            "complexity_analysis",
            "four_pillars_verification",
            "nanosecond_verification",
            "execution_time_in_range",
            "performance",
            "core_used",
            "mathematical_certainty",
            "complexity_class_verified"
        ]
        
        for field in expected_fields:
            self.assertIn(field, result, f"Missing field: {field}")
    
    def test_maintain_o_sqrt_n_complexity_in_both_cores(self):
        """Test that O(√N) complexity is maintained in both cores"""
        # Test with different sized inputs
        small_input = "x = 1"
        medium_input = "x = 1\n" * 100
        large_input = "x = 1\n" * 10000
        
        for test_input in [small_input, medium_input, large_input]:
            result = asyncio.run(self.dual_core_engine.execute_verification(test_input))
            
            # Verify complexity analysis
            complexity_analysis = result.get("complexity_analysis", {})
            self.assertEqual(complexity_analysis.get("theoretical_complexity"), "O(√N)")
            
            # Verify actual complexity factor calculation
            expected_sqrt_n = len(test_input) ** 0.5 if len(test_input) > 0 else 0
            actual_factor = complexity_analysis.get("actual_complexity_factor", 0)
            self.assertAlmostEqual(actual_factor, expected_sqrt_n, delta=0.1)
    
    def test_preserve_mathematical_certainty_in_all_verification_operations(self):
        """Test that mathematical certainty is preserved in all verification operations"""
        test_cases = [
            "x = 1",
            "def simple_func(): return 42",
            "class SimpleClass: pass",
            "import math\nresult = math.sqrt(16)"
        ]
        
        for code_artifact in test_cases:
            result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
            
            # Verify mathematical certainty is present and valid
            self.assertIn("mathematical_certainty", result)
            certainty = result["mathematical_certainty"]
            self.assertIsInstance(certainty, float)
            self.assertGreaterEqual(certainty, 0.0)
            self.assertLessEqual(certainty, 1.0)
            
            # Verify deterministic verification
            self.assertTrue(result["deterministic_verification"])
            
            # Verify linear mathematics application
            self.assertTrue(result["linear_mathematics_applied"])


class TestDualCoreEngineIntegration(unittest.TestCase):
    """Test dual-core engine integration with other components"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.dual_core_engine = DualCoreEngine()
    
    def test_integration_with_linear_math_coordinator(self):
        """Test integration between dual-core engine and linear math coordinator"""
        # Create a coordinator with the dual-core engine
        coordinator = LinearMathCoordinator(self.dual_core_engine)
        
        # Initialize the coordinator
        asyncio.run(coordinator.initialize())
        
        # Test linear transformation using the dual-core engine
        input_vector = [1.0, 2.0, 3.0]
        result = asyncio.run(coordinator.execute_linear_transformation(input_vector))
        
        # Verify the result contains expected fields
        self.assertIn("linear_math_metadata", result)
        linear_meta = result["linear_math_metadata"]
        self.assertTrue(linear_meta["linear_mathematics_applied"])
        self.assertEqual(linear_meta["theoretical_complexity"], "O(√N)")
        
        # Verify the dual-core engine was used
        self.assertIn("execution_result", result)
        
        # Clean up
        asyncio.run(coordinator.shutdown())
    
    def test_verification_with_different_input_sizes(self):
        """Test verification with different input sizes to validate scalability"""
        sizes_to_test = [1, 10, 100, 1000]
        
        for size in sizes_to_test:
            code_artifact = "\n".join([f"x{i} = {i}" for i in range(size)])
            
            result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
            
            # Verify core functionality regardless of size
            self.assertIn("result", result)
            self.assertIn("linear_mathematics_applied", result)
            self.assertIn("deterministic_verification", result)
            self.assertIn("mathematical_certainty", result)
            self.assertIn("complexity_analysis", result)
            
            # Verify complexity analysis
            complexity_analysis = result["complexity_analysis"]
            self.assertEqual(complexity_analysis["theoretical_complexity"], "O(√N)")
            
            # Verify actual complexity factor is approximately √N where N = len(artifact)
            n = len(code_artifact)
            expected_factor = n ** 0.5 if n > 0 else 0
            actual_factor = complexity_analysis["actual_complexity_factor"]
            self.assertAlmostEqual(actual_factor, expected_factor, delta=0.1)


class TestEdgeCasesAndRobustness(unittest.TestCase):
    """Test edge cases and robustness of the migrated quantum engine"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.dual_core_engine = DualCoreEngine()
    
    def test_empty_code_artifact(self):
        """Test handling of empty code artifact"""
        result = asyncio.run(self.dual_core_engine.execute_verification(""))
        
        # Should handle empty input gracefully
        self.assertIn("result", result)
        self.assertIn("linear_mathematics_applied", result)
        self.assertIn("deterministic_verification", result)
        
        # Complexity analysis should handle zero-size input
        complexity_analysis = result["complexity_analysis"]
        self.assertEqual(complexity_analysis["actual_complexity_factor"], 0)
    
    def test_extremely_large_code_artifact(self):
        """Test handling of extremely large code artifact"""
        # Create a large code artifact
        large_artifact = "x = 1\n" * 100000  # 100k lines
        
        result = asyncio.run(self.dual_core_engine.execute_verification(large_artifact))
        
        # Should handle large input without crashing
        self.assertIn("result", result)
        self.assertIn("linear_mathematics_applied", result)
        self.assertIn("deterministic_verification", result)
        
        # Complexity analysis should reflect large size
        complexity_analysis = result["complexity_analysis"]
        expected_factor = len(large_artifact) ** 0.5
        actual_factor = complexity_analysis["actual_complexity_factor"]
        self.assertAlmostEqual(actual_factor, expected_factor, delta=1.0)
    
    def test_malformed_code_artifact(self):
        """Test handling of malformed code artifact"""
        malformed_code = "def unclosed_function(\n    bad syntax here\n    another bad line"
        
        result = asyncio.run(self.dual_core_engine.execute_verification(malformed_code))
        
        # Should handle malformed code gracefully
        self.assertIn("result", result)
        self.assertIn("linear_mathematics_applied", result)
        self.assertIn("deterministic_verification", result)
    
    def test_special_characters_and_unicode(self):
        """Test handling of special characters and unicode"""
        unicode_code = """
def greet(name: str) -> str:
    # Auto-generated docstring by HoloMisha Omega.
    greeting = "РџСЂРёРІС–С‚, дё–з•Њ, рџЊЌ"  # Hello in multiple languages/scripts
    return f"{greeting} {name}!"

result = greet("Alice")
"""
        
        result = asyncio.run(self.dual_core_engine.execute_verification(unicode_code))
        
        # Should handle unicode characters gracefully
        self.assertIn("result", result)
        self.assertIn("linear_mathematics_applied", result)
        self.assertIn("deterministic_verification", result)


if __name__ == "__main__":
    unittest.main()
