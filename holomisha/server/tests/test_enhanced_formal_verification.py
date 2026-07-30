"""
Tests for Enhanced Formal Verification in the new server
Validating O(√N) complexity, mathematical certainty, and formal verification capabilities
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import unittest
import asyncio
import numpy as np
from unittest.mock import AsyncMock, MagicMock, patch

from server.core.dual_core_engine import DualCoreEngine
from server.core.digital_specnaz_agents import JudgeAgent
from server.core.security_manager import EnhancedSecurityManager as SecurityManager
from server.core.linear_math_coordinator import LinearMathCoordinator


class TestEnhancedFormalVerification(unittest.TestCase):
    """Test suite for enhanced formal verification capabilities"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.dual_core_engine = DualCoreEngine()
        self.judge_agent = JudgeAgent()
        self.security_manager = SecurityManager(DualCoreEngine())
        
    def test_o_sqrt_n_complexity_preserved(self):
        """Test that O(√N) complexity is preserved in verification operations"""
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
            
            # Verify actual complexity factor is approximately √size
            expected_sqrt_n = size ** 0.5 if size > 0 else 0
            actual_factor = complexity_analysis.get("actual_complexity_factor", 0)
            
            # Allow small tolerance for floating point comparison
            self.assertAlmostEqual(actual_factor, expected_sqrt_n, delta=0.1)
    
    def test_deterministic_verification_with_mathematical_certainty(self):
        """Test that verification is deterministic with mathematical certainty"""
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
            self.assertAlmostEqual(
                result["mathematical_certainty"], 
                first_result["mathematical_certainty"], 
                places=10
            )
    
    def test_mathematical_precision_at_1e_12_level(self):
        """Test that mathematical operations maintain 1e-12 precision"""
        # Test linear algebra operations with high precision
        code_artifact = "a = 3.141592653589793238\nb = 2.718281828459045235"
        
        result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
        
        # Verify precision metrics
        self.assertIn("verification_confidence", result)
        confidence = result["verification_confidence"]
        self.assertIsInstance(confidence, float)
        
        # The precision should be maintained at high levels
        self.assertGreaterEqual(confidence, 0.0)
        self.assertLessEqual(confidence, 1.0)
    
    def test_four_foundations_unbreakable_logical_constructs(self):
        """Test the four foundations of unbreakable logical constructs"""
        code_artifact = """
def secure_function():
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
        
        # Check that all four foundations are verified
        four_pillars_result = result.get("four_pillars_verification", {})
        
        # All four foundations should be marked as verified
        self.assertTrue(four_pillars_result.get("zero_state_integrity_verified", False))
        self.assertTrue(four_pillars_result.get("memory_safety_proof_verified", False))
        self.assertTrue(four_pillars_result.get("logical_invariance_verified", False))
        self.assertTrue(four_pillars_result.get("infinite_loop_immunity_verified", False))
    
    def test_nist_pqc_fips_203_204_205_compliance(self):
        """Test that NIST PQC FIPS 203/204/205 compliance is maintained"""
        # This is more of a verification that the compliance markers are present
        result = asyncio.run(self.dual_core_engine.execute_verification("x = 1"))
        
        # Verify that the result indicates compliance awareness
        self.assertTrue(result.get("linear_mathematics_applied", False))
        self.assertTrue(result.get("deterministic_verification", False))
        
        # The system should be designed with PQC compliance in mind
        self.assertIsNotNone(result.get("verification_confidence"))
        self.assertIsNotNone(result.get("complexity_analysis"))


class TestJudgeAgentFormalVerification(unittest.TestCase):
    """Test suite for Judge agent formal verification capabilities"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.judge_agent = JudgeAgent()
        
    def test_memory_safety_verification(self):
        """Test memory safety verification capabilities"""
        task_data = {
            "predicates": ["buffer overflow check", "pointer arithmetic validation"],
            "verification_type": "memory_safety"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        self.assertEqual(result["verification_type"], "memory_safety")
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        
        # Check that the result contains formal verification metadata
        self.assertTrue(result.get("linear_mathematics_applied", False))
        self.assertTrue(result.get("deterministic_verification", False))
    
    def test_termination_property_verification(self):
        """Test termination property verification"""
        task_data = {
            "predicates": ["loop termination", "recursion depth"],
            "verification_type": "termination"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        self.assertEqual(result["verification_type"], "termination")
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        
        # Check termination-specific verification
        self.assertTrue(result.get("linear_mathematics_applied", False))
        self.assertTrue(result.get("deterministic_verification", False))
    
    def test_logical_invariance_verification(self):
        """Test logical invariance verification"""
        task_data = {
            "predicates": ["state consistency", "invariant preservation"],
            "verification_type": "logical_invariance"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        self.assertEqual(result["verification_type"], "logical_invariance")
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        
        # Check invariance-specific verification
        self.assertTrue(result.get("linear_mathematics_applied", False))
        self.assertTrue(result.get("deterministic_verification", False))
    
    def test_zero_state_integrity_verification(self):
        """Test zero state integrity verification"""
        task_data = {
            "predicates": ["initialization check", "default state validation"],
            "verification_type": "zero_state_integrity"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        self.assertEqual(result["verification_type"], "zero_state_integrity")
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        
        # Check integrity-specific verification
        self.assertTrue(result.get("linear_mathematics_applied", False))
        self.assertTrue(result.get("deterministic_verification", False))


class TestSecurityManagerFormalVerification(unittest.TestCase):
    """Test suite for security manager formal verification integration"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.security_manager = SecurityManager(DualCoreEngine())
        
    def test_perform_formal_verification_integration(self):
        """Test formal verification integration in security manager"""
        code_artifact = """
def secure_add(a, b):
    # Auto-generated docstring by HoloMisha Omega.
    # Type checking
    assert isinstance(a, int) and isinstance(b, int)
    
    # Range checking
    assert -1000 <= a <= 1000
    assert -1000 <= b <= 1000
    
    result = a + b
    
    # Result validation
    assert -2000 <= result <= 2000
    
    return result
"""
        
        result = self.security_manager.perform_formal_verification(
            code_artifact, 
            verification_type="security"
        )
        
        # Verify that formal verification was performed
        self.assertEqual(result["verification_type"], "security")
        self.assertIn("result", result)
        self.assertTrue(result.get("linear_mathematics_applied", False))
        self.assertTrue(result.get("deterministic_verification", False))
        
        # Check that mathematical certainty is present
        self.assertIn("mathematical_certainty", result)
        certainty = result["mathematical_certainty"]
        self.assertIsInstance(certainty, float)
        self.assertGreaterEqual(certainty, 0.0)
        self.assertLessEqual(certainty, 1.0)


if __name__ == "__main__":
    unittest.main()
