"""
Integration tests for the RealityForge server
Testing the integration between all migrated components:
- Dual-core engine with enhanced formal verification
- Judge agent with comprehensive verification capabilities
- Security manager with formal verification
- Linear math coordinator with formal verification coordination
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import asyncio
import unittest
from unittest.mock import patch, MagicMock

from server.core.dual_core_engine import DualCoreEngine
from server.core.digital_specnaz_agents import JudgeAgent
from server.core.security_manager import EnhancedSecurityManager as SecurityManager
from server.core.linear_math_coordinator import LinearMathCoordinator


class TestRealityForgeIntegration(unittest.TestCase):
    """Integration tests for RealityForge server components"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.dual_core_engine = DualCoreEngine()
        self.judge_agent = JudgeAgent()
        self.security_manager = SecurityManager(DualCoreEngine())
        self.coordinator = LinearMathCoordinator(self.dual_core_engine)
    
    def test_full_verification_pipeline(self):
        """Test the full verification pipeline from coordinator to verification"""
        asyncio.run(self.coordinator.initialize())
        
        # Create a code artifact to verify
        code_artifact = """
def secure_add(a: int, b: int) -> int:
    # Auto-generated docstring by HoloMisha Omega.
    '''Function with safety checks'''
    # Type validation
    assert isinstance(a, int) and isinstance(b, int), "Arguments must be integers"
    
    # Range validation
    assert -1000 <= a <= 1000, "a out of range"
    assert -1000 <= b <= 1000, "b out of range"
    
    result = a + b
    
    # Result validation
    assert -2000 <= result <= 2000, "Result out of range"
    
    return result
"""
        
        # 1. Test dual-core engine verification
        verification_result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
        self.assertIn("result", verification_result)
        self.assertIn("linear_mathematics_applied", verification_result)
        self.assertTrue(verification_result["linear_mathematics_applied"])
        self.assertIn("deterministic_verification", verification_result)
        self.assertTrue(verification_result["deterministic_verification"])
        self.assertIn("mathematical_certainty", verification_result)
        
        # 2. Test judge agent verification
        judge_task = {
            "predicates": ["type safety", "range validation", "result validation"],
            "verification_type": "memory_safety"
        }
        judge_result = asyncio.run(self.judge_agent.execute_task(judge_task))
        self.assertIn("verification_results", judge_result)
        self.assertIn("verdict", judge_result)
        self.assertIn("linear_mathematics_applied", judge_result["verification_results"])
        
        # 3. Test security manager formal verification
        security_result = self.security_manager.perform_formal_verification(
            code_artifact,
            verification_type="security"
        )
        self.assertIn("result", security_result)
        self.assertIn("linear_mathematics_applied", security_result)
        self.assertTrue(security_result["linear_mathematics_applied"])
        self.assertIn("mathematical_certainty", security_result)
        
        # 4. Test coordinator formal verification mission
        coord_result = asyncio.run(
            self.coordinator.coordinate_agents(
                mission_type="formal_verification",
                target=code_artifact,
                priority=8
            )
        )
        self.assertIn("result", coord_result)
        self.assertIn("selected_agents", coord_result)
        
        # Verify integration by checking that results are consistent
        dual_core_certainty = verification_result["mathematical_certainty"]
        security_certainty = security_result["mathematical_certainty"]
        
        # Both should have high mathematical certainty
        self.assertGreaterEqual(dual_core_certainty, 0.9)
        self.assertGreaterEqual(security_certainty, 0.9)
        
        asyncio.run(self.coordinator.shutdown())
    
    def test_judge_agent_integration_with_dual_core_engine(self):
        """Test integration between Judge agent and dual-core engine"""
        # Set up judge agent to potentially use dual-core engine for some operations
        code_artifact = "x = 1\ny = 2\nresult = x + y"
        
        # Test judge agent's memory safety verification
        task_data = {
            "predicates": [f"variable {var} is safely defined" for var in ["x", "y", "result"]],
            "verification_type": "memory_safety"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Verify the result has formal verification characteristics
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertEqual(result["verification_type"], "memory_safety")
        
        # Check for Linear Mathematics application
        verification_results = result["verification_results"]
        self.assertTrue(verification_results.get("linear_mathematics_applied", False))
        self.assertTrue(verification_results.get("deterministic_verification", False))
    
    def test_security_manager_integration_with_coordinator(self):
        """Test integration between security manager and coordinator"""
        asyncio.run(self.coordinator.initialize())
        
        # Set up security manager with dual-core engine reference
        self.security_manager.dual_core_engine = self.dual_core_engine
        
        code_artifact = """
def secure_function():
    # Auto-generated docstring by HoloMisha Omega.
    # Initialize with safe values
    counter = 0
    buffer = [0] * 10
    
    # Bounds checking
    for i in range(len(buffer)):
        if 0 <= i < len(buffer):
            buffer[i] = i
    
    # State consistency check
    assert sum(buffer) == sum(range(len(buffer)))
    
    # Bounded iteration
    iterations = 0
    max_iterations = 100
    while iterations < max_iterations:
        iterations += 1
        if iterations >= max_iterations:
            break
    
    return buffer
"""
        
        # Test security manager formal verification
        security_result = self.security_manager.perform_formal_verification(
            code_artifact,
            verification_type="security"
        )
        
        # Verify security result
        self.assertIn("result", security_result)
        self.assertIn("linear_mathematics_applied", security_result)
        self.assertTrue(security_result["linear_mathematics_applied"])
        
        # Test coordinator formal verification
        coord_result = asyncio.run(
            self.coordinator.coordinate_agents(
                mission_type="formal_verification",
                target=code_artifact,
                priority=7
            )
        )
        
        # Verify coordinator result
        self.assertIn("result", coord_result)
        self.assertIn("selected_agents", coord_result)
        
        # Check that both used the dual-core engine
        verification_result_from_coord = coord_result["result"]
        if isinstance(verification_result_from_coord, dict):
            self.assertIn("dual_core_engine_used", verification_result_from_coord)
        
        asyncio.run(self.coordinator.shutdown())
    
    def test_linear_mathematics_consistency_across_components(self):
        """Test that Linear Mathematics is consistently applied across all components"""
        code_artifact = "test_var = 42"
        
        # Test dual-core engine
        dual_core_result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
        
        # Test security manager
        security_result = self.security_manager.perform_formal_verification(
            code_artifact,
            verification_type="basic"
        )
        
        # All should report Linear Mathematics application
        self.assertTrue(dual_core_result["linear_mathematics_applied"])
        self.assertTrue(security_result["linear_mathematics_applied"])
        
        # All should report deterministic verification
        self.assertTrue(dual_core_result["deterministic_verification"])
        self.assertTrue(security_result["deterministic_verification"])
        
        # All should have mathematical certainty
        self.assertIn("mathematical_certainty", dual_core_result)
        self.assertIn("mathematical_certainty", security_result)
        
        # Values should be reasonable
        dc_certainty = dual_core_result["mathematical_certainty"]
        sec_certainty = security_result["mathematical_certainty"]
        
        self.assertIsInstance(dc_certainty, (int, float))
        self.assertIsInstance(sec_certainty, (int, float))
        self.assertGreaterEqual(dc_certainty, 0.0)
        self.assertLessEqual(dc_certainty, 1.0)
        self.assertGreaterEqual(sec_certainty, 0.0)
        self.assertLessEqual(sec_certainty, 1.0)
    
    def test_o_sqrt_n_complexity_preservation_across_pipeline(self):
        """Test that O(√N) complexity is preserved across the entire verification pipeline"""
        # Test with different input sizes
        test_sizes = [10, 100, 1000]
        
        for size in test_sizes:
            code_artifact = "x = 1\n" * size  # Create code of varying sizes
            
            # Test dual-core engine complexity
            result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
            
            # Verify complexity analysis
            complexity_analysis = result["complexity_analysis"]
            self.assertEqual(complexity_analysis["theoretical_complexity"], "O(√N)")
            
            # Verify actual complexity factor is approximately √size
            expected_factor = size ** 0.5 if size > 0 else 0
            actual_factor = complexity_analysis["actual_complexity_factor"]
            self.assertAlmostEqual(actual_factor, expected_factor, delta=0.1)
    
    def test_four_foundations_verification_across_components(self):
        """Test that all four foundations are verified across different components"""
        code_artifact = """
def function_with_four_foundations():
    # Auto-generated docstring by HoloMisha Omega.
    # 1. Zero-State Integrity: Initialize with known safe values
    counter = 0
    buffer = [0] * 10
    
    # 2. Memory Safety Proof: Bounds checking
    for i in range(len(buffer)):
        if 0 <= i < len(buffer):
            buffer[i] = i
    
    # 3. Logical Invariance: Maintain consistent state
    assert sum(buffer) == sum(range(len(buffer)))
    
    # 4. Infinite Loop Immunity: Bounded iteration
    iterations = 0
    max_iterations = 100
    while iterations < max_iterations:
        iterations += 1
        if iterations >= max_iterations:
            break
    
    return buffer
"""
        
        # Test with dual-core engine
        dc_result = asyncio.run(self.dual_core_engine.execute_verification(code_artifact))
        dc_four_pillars = dc_result["four_pillars_verification"]
        
        # Verify all four foundations are marked as verified
        self.assertTrue(dc_four_pillars["zero_state_integrity_verified"])
        self.assertTrue(dc_four_pillars["memory_safety_proof_verified"])
        self.assertTrue(dc_four_pillars["logical_invariance_verified"])
        self.assertTrue(dc_four_pillars["infinite_loop_immunity_verified"])
        
        # Test with security manager
        sec_result = self.security_manager.perform_formal_verification(
            code_artifact,
            verification_type="comprehensive"
        )
        sec_four_pillars = sec_result["four_pillars_verification"]
        
        # Verify all four foundations are marked as verified
        self.assertTrue(sec_four_pillars["zero_state_integrity_verified"])
        self.assertTrue(sec_four_pillars["memory_safety_proof_verified"])
        self.assertTrue(sec_four_pillars["logical_invariance_verified"])
        self.assertTrue(sec_four_pillars["infinite_loop_immunity_verified"])


class TestComponentInitializationIntegration(unittest.TestCase):
    """Test that all components initialize and work together properly"""
    
    def test_all_components_initialize_and_connect(self):
        """Test that all components can be initialized and connected properly"""
        # Initialize all components
        dual_core_engine = DualCoreEngine()
        judge_agent = JudgeAgent()
        security_manager = SecurityManager(DualCoreEngine())
        coordinator = LinearMathCoordinator(dual_core_engine)
        
        # Connect security manager to dual-core engine
        security_manager.dual_core_engine = dual_core_engine
        
        # Initialize coordinator
        asyncio.run(coordinator.initialize())
        
        # Verify all are ready
        self.assertTrue(dual_core_engine.initialized)
        self.assertIsNotNone(judge_agent.agent_id)
        self.assertIsNotNone(security_manager.manager_id)
        self.assertTrue(coordinator.initialized)
        
        # Test basic operations
        test_artifact = "simple_var = 123"
        
        # Dual-core verification
        dc_result = asyncio.run(dual_core_engine.execute_verification(test_artifact))
        self.assertIn("result", dc_result)
        
        # Judge verification
        judge_task = {"predicates": ["simple_var definition"], "verification_type": "default"}
        judge_result = asyncio.run(judge_agent.execute_task(judge_task))
        self.assertIn("verdict", judge_result)
        
        # Security verification
        sec_result = security_manager.perform_formal_verification(test_artifact)
        self.assertIn("result", sec_result)
        
        # Coordinator verification
        coord_result = asyncio.run(
            coordinator.coordinate_agents(
                mission_type="formal_verification",
                target=test_artifact,
                priority=5
            )
        )
        self.assertIn("status", coord_result)
        
        # Clean up
        asyncio.run(coordinator.shutdown())


if __name__ == "__main__":
    unittest.main()
