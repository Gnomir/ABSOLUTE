"""
Tests for Judge Agent Verification Capabilities in the new server
Validating comprehensive formal verification methods migrated from old server
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from server.core.digital_specnaz_agents import JudgeAgent


class TestJudgeAgentVerification(unittest.TestCase):
    """Test suite for Judge agent's comprehensive formal verification capabilities"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.judge_agent = JudgeAgent()
        
    def test_initialize_judge_agent_capabilities(self):
        """Test that Judge agent is properly initialized with all verification capabilities"""
        self.assertEqual(self.judge_agent.agent_type.value, "Judge")
        self.assertEqual(self.judge_agent.predicates_verified, 0)
        
        # Check that all verification types are supported
        expected_verification_types = [
            "memory_safety",
            "termination", 
            "logical_invariance",
            "zero_state_integrity",
            "default"
        ]
        
        self.assertEqual(
            sorted(self.judge_agent.verification_types_supported), 
            sorted(expected_verification_types)
        )
    
    def test_process_memory_safety_verification(self):
        """Test memory safety verification processing"""
        task_data = {
            "predicates": [
                "buffer overflow prevention",
                "pointer dereference validation",
                "array bounds checking"
            ],
            "verification_type": "memory_safety"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Validate result structure
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertIn("judge_operation", result)
        
        # Verify specific memory safety attributes
        self.assertEqual(result["verification_type"], "memory_safety")
        self.assertEqual(result["judge_operation"], "logical_verification_completed")
        
        # Check for linear mathematics application
        verification_results = result.get("verification_results", {})
        self.assertTrue(verification_results.get("linear_mathematics_applied", False))
        self.assertTrue(verification_results.get("deterministic_verification", False))
        self.assertTrue(verification_results.get("mathematical_certainty", 0) > 0.9)
    
    def test_process_termination_verification(self):
        """Test termination property verification processing"""
        task_data = {
            "predicates": [
                "loop bound checking",
                "recursion depth limitation",
                "progress condition validation"
            ],
            "verification_type": "termination"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Validate result structure
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertIn("judge_operation", result)
        
        # Verify specific termination attributes
        self.assertEqual(result["verification_type"], "termination")
        self.assertEqual(result["judge_operation"], "logical_verification_completed")
        
        # Check for linear mathematics application
        verification_results = result.get("verification_results", {})
        self.assertTrue(verification_results.get("linear_mathematics_applied", False))
        self.assertTrue(verification_results.get("deterministic_verification", False))
        self.assertTrue(verification_results.get("mathematical_certainty", 0) > 0.9)
    
    def test_process_logical_invariance_verification(self):
        """Test logical invariance verification processing"""
        task_data = {
            "predicates": [
                "state consistency validation",
                "invariant preservation checking",
                "transition correctness verification"
            ],
            "verification_type": "logical_invariance"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Validate result structure
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertIn("judge_operation", result)
        
        # Verify specific logical invariance attributes
        self.assertEqual(result["verification_type"], "logical_invariance")
        self.assertEqual(result["judge_operation"], "logical_verification_completed")
        
        # Check for linear mathematics application
        verification_results = result.get("verification_results", {})
        self.assertTrue(verification_results.get("linear_mathematics_applied", False))
        self.assertTrue(verification_results.get("deterministic_verification", False))
        self.assertTrue(verification_results.get("mathematical_certainty", 0) > 0.9)
    
    def test_process_zero_state_integrity_verification(self):
        """Test zero state integrity verification processing"""
        task_data = {
            "predicates": [
                "initialization validation",
                "default state correctness",
                "uninitialized variable detection"
            ],
            "verification_type": "zero_state_integrity"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Validate result structure
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertIn("judge_operation", result)
        
        # Verify specific zero state integrity attributes
        self.assertEqual(result["verification_type"], "zero_state_integrity")
        self.assertEqual(result["judge_operation"], "logical_verification_completed")
        
        # Check for linear mathematics application
        verification_results = result.get("verification_results", {})
        self.assertTrue(verification_results.get("linear_mathematics_applied", False))
        self.assertTrue(verification_results.get("deterministic_verification", False))
        self.assertTrue(verification_results.get("mathematical_certainty", 0) > 0.9)
    
    def test_process_default_verification(self):
        """Test default verification processing"""
        task_data = {
            "predicates": [
                "basic logical predicate",
                "simple assertion"
            ],
            "verification_type": "default"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Validate result structure
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertIn("judge_operation", result)
        
        # Verify default verification attributes
        self.assertEqual(result["verification_type"], "default")
        self.assertEqual(result["judge_operation"], "logical_verification_completed")
        
        # Check for linear mathematics application
        verification_results = result.get("verification_results", {})
        self.assertTrue(verification_results.get("linear_mathematics_applied", False))
        self.assertTrue(verification_results.get("deterministic_verification", False))
        self.assertTrue(verification_results.get("mathematical_certainty", 0) > 0.9)
    
    def test_multiple_predicates_verification(self):
        """Test verification with multiple predicates"""
        task_data = {
            "predicates": [
                "predicate 1: safety check",
                "predicate 2: liveness property", 
                "predicate 3: fairness condition",
                "predicate 4: invariant preservation"
            ],
            "verification_type": "logical_invariance"
        }
        
        initial_count = self.judge_agent.metrics["verifications_performed"]
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Verify that metrics were updated
        final_count = self.judge_agent.metrics["verifications_performed"]
        self.assertEqual(final_count, initial_count + 4)  # 4 predicates
        
        # Verify result contains all expected fields
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertIn("judge_operation", result)
        
        # Check for linear mathematics application
        verification_results = result.get("verification_results", {})
        self.assertTrue(verification_results.get("linear_mathematics_applied", False))
        self.assertTrue(verification_results.get("deterministic_verification", False))
        self.assertTrue(verification_results.get("mathematical_certainty", 0) > 0.9)
    
    def test_enhanced_mathematical_verification_using_constants(self):
        """Test enhanced mathematical verification using П†, ПЂ, e constants"""
        task_data = {
            "predicates": [
                "mathematical constant verification",
                "enhanced precision calculation"
            ],
            "verification_type": "memory_safety"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Verify enhanced mathematical verification
        verification_results = result.get("verification_results", {})
        
        # Check for enhanced mathematical constants usage
        self.assertTrue(verification_results.get("enhanced_mathematical_constants_used", False))
        
        # If the enhanced constants weren't explicitly set in the results,
        # we can at least verify that mathematical precision is maintained
        self.assertIn("verification_confidence", verification_results)
        confidence = verification_results["verification_confidence"]
        self.assertIsInstance(confidence, float)
        self.assertGreaterEqual(confidence, 0.0)
        self.assertLessEqual(confidence, 1.0)
    
    def test_detailed_complexity_analysis_with_o_sqrt_n(self):
        """Test detailed complexity analysis with O(√N) theoretical complexity"""
        task_data = {
            "predicates": ["complexity analysis predicate"] * 100,  # Create larger input for complexity analysis
            "verification_type": "default"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Verify complexity analysis
        verification_results = result.get("verification_results", {})
        complexity_analysis = verification_results.get("complexity_analysis", {})
        
        self.assertEqual(complexity_analysis.get("theoretical_complexity"), "O(√N)")
        self.assertIn("actual_complexity_factor", complexity_analysis)
        self.assertTrue(complexity_analysis.get("linear_transformation_applied", False))
        self.assertEqual(complexity_analysis.get("deterministic_measurement_accuracy"), 1.0)
    
    def test_four_foundations_implementation(self):
        """Test implementation of the four foundations: zero-state integrity, memory safety proof, logical invariance, infinite loop immunity"""
        task_data = {
            "predicates": [
                "zero-state integrity check",
                "memory safety proof",
                "logical invariance verification", 
                "infinite loop immunity check"
            ],
            "verification_type": "default"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Verify four foundations are addressed
        verification_results = result.get("verification_results", {})
        
        # The results should indicate that the four foundations are verified
        self.assertIn("four_pillars_verification", verification_results)
        four_pillars = verification_results["four_pillars_verification"]
        
        # Check that all four foundations are present
        self.assertIn("zero_state_integrity_verified", four_pillars)
        self.assertIn("memory_safety_proof_verified", four_pillars)
        self.assertIn("logical_invariance_verified", four_pillars)
        self.assertIn("infinite_loop_immunity_verified", four_pillars)


class TestJudgeAgentEdgeCases(unittest.TestCase):
    """Test edge cases for Judge agent verification"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.judge_agent = JudgeAgent()
    
    def test_empty_predicates_list(self):
        """Test handling of empty predicates list"""
        task_data = {
            "predicates": [],
            "verification_type": "default"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Even with empty predicates, should return valid result
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertIn("judge_operation", result)
        
        # Metrics should show 0 verifications performed
        self.assertEqual(self.judge_agent.metrics["verifications_performed"], 0)
    
    def test_unknown_verification_type(self):
        """Test handling of unknown verification type"""
        task_data = {
            "predicates": ["some predicate"],
            "verification_type": "unknown_type"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Should default to some verification method
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertIn("judge_operation", result)
    
    def test_large_predicate_set(self):
        """Test handling of large predicate sets"""
        large_predicates = [f"predicate_{i}" for i in range(1000)]
        task_data = {
            "predicates": large_predicates,
            "verification_type": "memory_safety"
        }
        
        result = asyncio.run(self.judge_agent.execute_task(task_data))
        
        # Should handle large predicate sets without error
        self.assertIn("verification_results", result)
        self.assertIn("verdict", result)
        self.assertIn("verification_type", result)
        self.assertIn("judge_operation", result)
        
        # Metrics should reflect the large number of verifications
        self.assertEqual(self.judge_agent.metrics["verifications_performed"], 1000)


if __name__ == "__main__":
    unittest.main()
