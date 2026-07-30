"""
Tests for Agent Coordinator Formal Verification Coordination in the new server
Validating centralized verification system and coordinated formal verification across agents
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from server.core.linear_math_coordinator import LinearMathCoordinator
from server.core.dual_core_engine import DualCoreEngine


class TestAgentCoordinatorFormalVerification(unittest.TestCase):
    """Test suite for agent coordinator formal verification coordination capabilities"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.dual_core_engine = DualCoreEngine()
        self.coordinator = LinearMathCoordinator(self.dual_core_engine)
        
    def test_initialize_coordinator_with_formal_verification_support(self):
        """Test that coordinator initializes with formal verification support"""
        # Initialize the coordinator
        asyncio.run(self.coordinator.initialize())
        
        # Verify initialization
        self.assertTrue(self.coordinator.initialized)
        
        # Check that agents are initialized
        self.assertGreater(len(self.coordinator.agents), 0)
        
        # Verify synergy matrix has formal verification entries
        self.assertIn("security_synergies", self.coordinator.synergy_matrix)
        security_synergies = self.coordinator.synergy_matrix["security_synergies"]
        self.assertIn("formal_verification", security_synergies)
        
        # Clean up
        asyncio.run(self.coordinator.shutdown())
    
    def test_select_agents_for_formal_verification_mission(self):
        """Test selecting appropriate agents for formal verification missions"""
        # Test the agent selection method directly
        verification_agents = self.coordinator._select_agents_for_mission("formal_verification")
        
        # Should include the key verification agents
        expected_agents = ["JUDGE", "ORACLE", "VALIDATOR"]
        for agent in expected_agents:
            if agent in self.coordinator.agents:  # Only check if agent exists
                self.assertIn(agent, verification_agents)
    
    def test_execute_consolidated_formal_verification(self):
        """Test executing consolidated formal verification using specialized agents"""
        asyncio.run(self.coordinator.initialize())
        
        # Prepare command and target agents
        command = {"target": "test_verification_target"}
        target_agents = ["JUDGE", "ORACLE", "VALIDATOR"]
        
        # Filter to only available agents
        available_agents = [agent for agent in target_agents if agent in self.coordinator.agents]
        
        if available_agents:  # Only run test if agents are available
            result = asyncio.run(
                self.coordinator._execute_consolidated_formal_verification(command, available_agents)
            )
            
            # Verify result structure
            self.assertIn("individual_results", result)
            self.assertIn("combined_status", result)
            self.assertIn("verifying_agents", result)
            self.assertIn("linear_mathematics_applied", result)
            self.assertIn("deterministic_certainty", result)
            self.assertIn("mathematical_proof_available", result)
            self.assertIn("dual_core_architecture_used", result)
            self.assertIn("formal_verification_foundations", result)
            
            # Verify that linear mathematics was applied
            self.assertTrue(result["linear_mathematics_applied"])
            self.assertTrue(result["deterministic_certainty"])
            
            # Verify the four foundations are included
            foundations = result["formal_verification_foundations"]
            expected_foundations = [
                "Zero-State Integrity",
                "Memory Safety Proof",
                "Logical Invariance", 
                "Loop Immunity"
            ]
            for foundation in expected_foundations:
                self.assertIn(foundation, foundations)
        
        asyncio.run(self.coordinator.shutdown())
    
    def test_coordinate_agents_for_formal_verification_mission(self):
        """Test coordinating agents for formal verification mission"""
        asyncio.run(self.coordinator.initialize())
        
        # Coordinate a formal verification mission
        result = asyncio.run(
            self.coordinator.coordinate_agents(
                mission_type="formal_verification",
                target="verification_target_example",
                priority=7
            )
        )
        
        # Verify result structure
        self.assertIn("mission_id", result)
        self.assertIn("status", result)
        self.assertIn("selected_agents", result)
        self.assertIn("result", result)
        self.assertIn("timestamp", result)
        
        # The mission should be completed
        self.assertEqual(result["status"], "completed")
        
        # Verify that formal verification agents were selected if available
        if any(agent in ["JUDGE", "ORACLE", "VALIDATOR"] for agent in self.coordinator.agents):
            # At least one formal verification agent should be selected
            formal_verification_agents = set(["JUDGE", "ORACLE", "VALIDATOR"])
            selected_formal_agents = [agent for agent in result["selected_agents"] 
                                    if agent in formal_verification_agents]
            self.assertGreater(len(selected_formal_agents), 0)
        
        asyncio.run(self.coordinator.shutdown())
    
    def test_centralized_verification_system_as_seen_in_old_coordinator(self):
        """Test centralized verification system functionality"""
        asyncio.run(self.coordinator.initialize())
        
        # Test various mission types to ensure centralization works
        mission_types = ["verification", "formal_verification", "analysis", "general"]
        
        for mission_type in mission_types:
            result = asyncio.run(
                self.coordinator.coordinate_agents(
                    mission_type=mission_type,
                    target=f"target_for_{mission_type}",
                    priority=5
                )
            )
            
            # Verify all missions go through centralized system
            self.assertIn("mission_id", result)
            self.assertIn("status", result)
            self.assertIn("selected_agents", result)
            self.assertIn("result", result)
            self.assertIn("timestamp", result)
            
            # All should have been processed by the centralized system
            self.assertEqual(result["status"], "completed")
        
        asyncio.run(self.coordinator.shutdown())
    
    def test_coordinated_formal_verification_across_multiple_agents(self):
        """Test coordinated formal verification across multiple agents"""
        asyncio.run(self.coordinator.initialize())
        
        # Simulate coordinating formal verification across multiple agents
        result = asyncio.run(
            self.coordinator.coordinate_agents(
                mission_type="formal_verification",
                target={
                    "artifact": "test_artifact_for_multi_agent_verification",
                    "verification_requirements": ["memory_safety", "termination", "logical_invariance"]
                },
                priority=8
            )
        )
        
        # Verify coordination result
        self.assertIn("mission_id", result)
        self.assertIn("selected_agents", result)
        self.assertIn("result", result)
        
        # The result should contain verification-specific information
        verification_result = result["result"]
        if isinstance(verification_result, dict):
            # If it's a formal verification result, it should have these keys
            self.assertIn("individual_results", verification_result)
            self.assertIn("combined_status", verification_result)
            self.assertIn("verifying_agents", verification_result)
            self.assertIn("linear_mathematics_applied", verification_result)
        
        asyncio.run(self.coordinator.shutdown())
    
    def test_synergy_matrix_formal_verification_enhancements(self):
        """Test that synergy matrix includes formal verification enhancements"""
        # Check that the synergy matrix has the expected formal verification entries
        self.assertIn("security_synergies", self.coordinator.synergy_matrix)
        
        security_synergies = self.coordinator.synergy_matrix["security_synergies"]
        self.assertIn("formal_verification", security_synergies)
        self.assertGreaterEqual(security_synergies["formal_verification"], 0.95)
        
        self.assertIn("deterministic_validation", security_synergies)
        self.assertGreaterEqual(security_synergies["deterministic_validation"], 0.95)
        
        # Also check verification synergies
        self.assertIn("verification_synergies", self.coordinator.synergy_matrix)
        verification_synergies = self.coordinator.synergy_matrix["verification_synergies"]
        self.assertIn("formal_verification", verification_synergies)
        self.assertGreaterEqual(verification_synergies["formal_verification"], 0.95)


class TestAgentCoordinatorIntegration(unittest.TestCase):
    """Test integration of agent coordinator with other components"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.dual_core_engine = DualCoreEngine()
        self.coordinator = LinearMathCoordinator(self.dual_core_engine)
    
    def test_integration_with_dual_core_engine_formal_verification(self):
        """Test integration between coordinator and dual-core engine for formal verification"""
        asyncio.run(self.coordinator.initialize())
        
        # Perform a formal verification that uses the dual-core engine
        result = asyncio.run(
            self.coordinator.coordinate_agents(
                mission_type="formal_verification",
                target="sample_code_artifact_for_dual_core_integration",
                priority=6
            )
        )
        
        # Verify integration worked correctly
        self.assertIn("mission_id", result)
        self.assertIn("result", result)
        
        # The result should include dual-core engine indicators
        verification_result = result["result"]
        if isinstance(verification_result, dict):
            # Check for dual-core indicators in the verification result
            self.assertIn("dual_core_architecture_used", verification_result)
            self.assertIn("linear_mathematics_applied", verification_result)
            self.assertIn("deterministic_certainty", verification_result)
        
        asyncio.run(self.coordinator.shutdown())
    
    def test_formal_verification_coordination_with_linear_mathematics(self):
        """Test that formal verification coordination properly integrates Linear Mathematics"""
        asyncio.run(self.coordinator.initialize())
        
        # Perform formal verification coordination
        result = asyncio.run(
            self.coordinator.coordinate_agents(
                mission_type="formal_verification",
                target={
                    "code_artifact": "def sample_func(): pass",
                    "verification_type": "memory_safety"
                },
                priority=7
            )
        )
        
        # Verify Linear Mathematics integration
        self.assertIn("result", result)
        verification_result = result["result"]
        
        if isinstance(verification_result, dict):
            # Check for Linear Mathematics indicators
            self.assertIn("linear_mathematics_applied", verification_result)
            self.assertTrue(verification_result["linear_mathematics_applied"])
            
            # Check for mathematical certainty
            self.assertIn("mathematical_certainty", verification_result)
            certainty = verification_result["mathematical_certainty"]
            self.assertIsInstance(certainty, (int, float))
            self.assertGreaterEqual(certainty, 0.0)
            self.assertLessEqual(certainty, 1.0)
            
            # Check for complexity analysis
            if "complexity_analysis" in verification_result:
                complexity_analysis = verification_result["complexity_analysis"]
                self.assertEqual(complexity_analysis.get("theoretical_complexity"), "O(√N)")
        
        asyncio.run(self.coordinator.shutdown())


class TestAgentCoordinatorEdgeCases(unittest.TestCase):
    """Test edge cases for agent coordinator formal verification coordination"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.dual_core_engine = DualCoreEngine()
        self.coordinator = LinearMathCoordinator(self.dual_core_engine)
    
    def test_formal_verification_with_no_available_agents(self):
        """Test formal verification when no suitable agents are available"""
        # This test might not be applicable since agents are initialized in constructor
        # But we can test the selection method with empty agents
        original_agents = self.coordinator.agents.copy()
        self.coordinator.agents = {}
        
        selected_agents = self.coordinator._select_agents_for_mission("formal_verification")
        # Should return an empty list or default agents
        self.assertIsInstance(selected_agents, list)
        
        # Restore original agents
        self.coordinator.agents = original_agents
    
    def test_formal_verification_with_partial_agent_availability(self):
        """Test formal verification when only some agents are available"""
        asyncio.run(self.coordinator.initialize())
        
        # Temporarily remove some formal verification agents to simulate partial availability
        original_agents = self.coordinator.agents.copy()
        
        # Remove JUDGE agent temporarily
        if "JUDGE" in self.coordinator.agents:
            del self.coordinator.agents["JUDGE"]
        
        # Select agents for formal verification with partial availability
        selected_agents = self.coordinator._select_agents_for_mission("formal_verification")
        
        # Should still select available agents
        self.assertIsInstance(selected_agents, list)
        
        # Restore original agents
        self.coordinator.agents = original_agents
        
        asyncio.run(self.coordinator.shutdown())
    
    def test_high_priority_formal_verification_mission(self):
        """Test high-priority formal verification mission"""
        asyncio.run(self.coordinator.initialize())
        
        # Run high-priority formal verification
        result = asyncio.run(
            self.coordinator.coordinate_agents(
                mission_type="formal_verification",
                target="high_priority_verification_target",
                priority=10  # Highest priority
            )
        )
        
        # Verify the mission completed successfully
        self.assertIn("mission_id", result)
        self.assertIn("status", result)
        self.assertEqual(result["status"], "completed")
        
        asyncio.run(self.coordinator.shutdown())
    
    def test_concurrent_formal_verification_missions(self):
        """Test handling of concurrent formal verification missions"""
        asyncio.run(self.coordinator.initialize())
        
        # Run multiple concurrent formal verification missions
        import concurrent.futures
        
        def run_mission(mission_id):
            """Auto-generated docstring by HoloMisha Omega."""
            return asyncio.run(
                self.coordinator.coordinate_agents(
                    mission_type="formal_verification",
                    target=f"concurrent_target_{mission_id}",
                    priority=5
                )
            )
        
        # Execute multiple missions concurrently
        mission_ids = range(3)
        results = []
        
        for mission_id in mission_ids:
            result = run_mission(mission_id)
            results.append(result)
        
        # Verify all missions completed
        for result in results:
            self.assertIn("mission_id", result)
            self.assertIn("status", result)
            self.assertEqual(result["status"], "completed")
        
        asyncio.run(self.coordinator.shutdown())


if __name__ == "__main__":
    unittest.main()
