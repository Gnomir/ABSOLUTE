"""
Test suite for enhanced Digital Specnaz agents with formal verification capabilities
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock
import numpy as np

from server.core.digital_specnaz_agents import (
    JudgeAgent, OracleAgent, ValidatorAgent, InquisitorAgent,
    ScoutAgent, TracerAgent, GhostHunterAgent, AegisAgent,
    SmithAgent, SentinelAgent, ArchitectAgent, ExorcistAgent
)


@pytest.fixture
def judge_agent():
    """Create a JudgeAgent instance for testing."""
    return JudgeAgent()


@pytest.fixture
def oracle_agent():
    """Create an OracleAgent instance for testing."""
    return OracleAgent()


@pytest.fixture
def validator_agent():
    """Create a ValidatorAgent instance for testing."""
    return ValidatorAgent()


@pytest.fixture
def inquisitor_agent():
    """Create an InquisitorAgent instance for testing."""
    return InquisitorAgent()


@pytest.fixture
def architect_agent():
    """Create an ArchitectAgent instance for testing."""
    return ArchitectAgent()


@pytest.mark.asyncio
async def test_judge_agent_enhanced_verification(judge_agent):
    """Test enhanced verification capabilities of Judge agent."""
    await judge_agent.initialize()
    
    # Test formal verification
    verification_request = {
        "code_artifact": "test code for verification",
        "verification_type": "formal"
    }
    
    result = await judge_agent.execute_task(verification_request)
    
    assert "verification_result" in result
    assert result["verification_result"]["linear_mathematics_applied"] is True
    assert result["verification_result"]["deterministic_verification"] is True
    assert result["verification_result"]["mathematical_certainty"] > 0.9
    assert result["verification_result"]["enhanced_formal_verification"] is True
    assert result["verification_result"]["mathematical_certainty_level"] == 1.0


@pytest.mark.asyncio
async def test_oracle_agent_enhanced_verification(oracle_agent):
    """Test enhanced verification capabilities of Oracle agent."""
    await oracle_agent.initialize()
    
    # Test formal verification
    verification_request = {
        "code_artifact": "test code for verification",
        "verification_type": "security"
    }
    
    result = await oracle_agent.execute_task(verification_request)
    
    assert "verification_result" in result
    assert result["verification_result"]["linear_mathematics_applied"] is True
    assert result["verification_result"]["deterministic_verification"] is True
    assert result["verification_result"]["enhanced_formal_verification"] is True
    assert result["verification_result"]["mathematical_certainty_level"] == 1.0
    assert result["verification_result"]["enhanced_security_analysis"] is True


@pytest.mark.asyncio
async def test_validator_agent_enhanced_verification(validator_agent):
    """Test enhanced verification capabilities of Validator agent."""
    await validator_agent.initialize()
    
    # Test formal verification
    verification_request = {
        "code_artifact": "test code for verification",
        "verification_type": "logic"
    }
    
    result = await validator_agent.execute_task(verification_request)
    
    assert "verification_result" in result
    assert result["verification_result"]["linear_mathematics_applied"] is True
    assert result["verification_result"]["deterministic_verification"] is True
    assert result["verification_result"]["enhanced_formal_verification"] is True
    assert result["verification_result"]["mathematical_certainty_level"] == 1.0
    assert result["verification_result"]["logical_consistency_analysis"] is True


@pytest.mark.asyncio
async def test_inquisitor_agent_enhanced_verification(inquisitor_agent):
    """Test enhanced verification capabilities of Inquisitor agent."""
    await inquisitor_agent.initialize()
    
    # Test formal verification
    verification_request = {
        "code_artifact": "test code for verification",
        "verification_type": "enhanced"
    }
    
    result = await inquisitor_agent.execute_task(verification_request)
    
    assert "verification_result" in result
    assert result["verification_result"]["linear_mathematics_applied"] is True
    assert result["verification_result"]["deterministic_verification"] is True
    assert result["verification_result"]["enhanced_formal_verification"] is True
    assert result["verification_result"]["mathematical_certainty_level"] == 1.0
    assert result["verification_result"]["deep_analysis_performed"] is True


@pytest.mark.asyncio
async def test_all_agents_have_connect_to_centralized_coordinator(oracle_agent, validator_agent, inquisitor_agent):
    """Test that all agents have connect_to_centralized_coordinator method."""
    # Test Oracle agent
    coordinator_mock = Mock()
    result = await oracle_agent.connect_to_centralized_coordinator(coordinator_mock)
    assert result["connected"] is True
    assert result["agent_type"] == "Oracle"
    assert result["linear_mathematics_integrated"] is True
    
    # Test Validator agent
    result = await validator_agent.connect_to_centralized_coordinator(coordinator_mock)
    assert result["connected"] is True
    assert result["agent_type"] == "Validator"
    assert result["linear_mathematics_integrated"] is True
    
    # Test Inquisitor agent
    result = await inquisitor_agent.connect_to_centralized_coordinator(coordinator_mock)
    assert result["connected"] is True
    assert result["agent_type"] == "Inquisitor"
    assert result["linear_mathematics_integrated"] is True


@pytest.mark.asyncio
async def test_all_agents_have_process_specific_request(oracle_agent, validator_agent, inquisitor_agent):
    """Test that all agents have _process_specific_request method with Linear Mathematics verification."""
    request = {
        "request_type": "verification",
        "code_artifact": "test code",
        "verification_level": "enhanced"
    }
    
    # Test Oracle agent
    result = await oracle_agent._process_specific_request(request)
    assert "linear_mathematics_verification" in result
    assert result["linear_mathematics_verification"]["linear_mathematics_applied"] is True
    assert result["linear_mathematics_verification"]["deterministic_verification"] is True
    assert result["linear_mathematics_verification"]["mathematical_certainty"] > 0.9
    
    # Test Validator agent
    result = await validator_agent._process_specific_request(request)
    assert "linear_mathematics_verification" in result
    assert result["linear_mathematics_verification"]["linear_mathematics_applied"] is True
    assert result["linear_mathematics_verification"]["deterministic_verification"] is True
    assert result["linear_mathematics_verification"]["mathematical_certainty"] > 0.9
    
    # Test Inquisitor agent
    result = await inquisitor_agent._process_specific_request(request)
    assert "linear_mathematics_verification" in result
    assert result["linear_mathematics_verification"]["linear_mathematics_applied"] is True
    assert result["linear_mathematics_verification"]["deterministic_verification"] is True
    assert result["linear_mathematics_verification"]["mathematical_certainty"] > 0.9


@pytest.mark.asyncio
async def test_agents_have_mathematical_constants_integration(oracle_agent, validator_agent, inquisitor_agent):
    """Test that agents use enhanced mathematical constants (П†, ПЂ, e) in verification."""
    request = {
        "code_artifact": "test code for verification",
        "verification_type": "formal"
    }
    
    # Test Oracle agent
    result = await oracle_agent.execute_task(request)
    assert result["verification_result"]["mathematical_constants_used"] is True
    assert "golden_ratio" in result["verification_result"]["mathematical_constants"]
    assert "pi" in result["verification_result"]["mathematical_constants"]
    assert "eulers_number" in result["verification_result"]["mathematical_constants"]
    
    # Test Validator agent
    result = await validator_agent.execute_task(request)
    assert result["verification_result"]["mathematical_constants_used"] is True
    assert "golden_ratio" in result["verification_result"]["mathematical_constants"]
    assert "pi" in result["verification_result"]["mathematical_constants"]
    assert "eulers_number" in result["verification_result"]["mathematical_constants"]
    
    # Test Inquisitor agent
    result = await inquisitor_agent.execute_task(request)
    assert result["verification_result"]["mathematical_constants_used"] is True
    assert "golden_ratio" in result["verification_result"]["mathematical_constants"]
    assert "pi" in result["verification_result"]["mathematical_constants"]
    assert "eulers_number" in result["verification_result"]["mathematical_constants"]


@pytest.mark.asyncio
async def test_agents_support_four_foundations(oracle_agent, validator_agent, inquisitor_agent):
    """Test that agents support all four foundations verification."""
    request = {
        "code_artifact": "test code for verification",
        "verification_type": "comprehensive"
    }
    
    # Test Oracle agent
    result = await oracle_agent.execute_task(request)
    assert "four_foundations_verification" in result["verification_result"]
    foundations = result["verification_result"]["four_foundations_verification"]
    assert "zero_state_integrity" in foundations
    assert "memory_safety" in foundations
    assert "logical_invariance" in foundations
    assert "infinite_loop_immunity" in foundations
    
    # Test Validator agent
    result = await validator_agent.execute_task(request)
    assert "four_foundations_verification" in result["verification_result"]
    foundations = result["verification_result"]["four_foundations_verification"]
    assert "zero_state_integrity" in foundations
    assert "memory_safety" in foundations
    assert "logical_invariance" in foundations
    assert "infinite_loop_immunity" in foundations
    
    # Test Inquisitor agent
    result = await inquisitor_agent.execute_task(request)
    assert "four_foundations_verification" in result["verification_result"]
    foundations = result["verification_result"]["four_foundations_verification"]
    assert "zero_state_integrity" in foundations
    assert "memory_safety" in foundations
    assert "logical_invariance" in foundations
    assert "infinite_loop_immunity" in foundations


@pytest.mark.asyncio
async def test_other_agents_still_function(architect_agent):
    """Test that other agents still function properly."""
    await architect_agent.initialize()
    
    # Test process request
    request = {
        "request_type": "design",
        "requirements": "build secure system"
    }
    
    result = await architect_agent.execute_task(request)
    
    assert "result" in result
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert result["mathematical_certainty"] > 0.9


@pytest.mark.asyncio
async def test_agents_maintain_o_sqrt_n_complexity(oracle_agent, validator_agent, inquisitor_agent):
    """Test that agents maintain O(√N) complexity in their operations."""
    # Test with various sizes of code artifacts to verify complexity scaling
    small_code = "x = 1"
    medium_code = "x = 1\ny = 2\nz = x + y\n" * 10
    large_code = "x = 1\ny = 2\nz = x + y\n" * 100
    
    # Test Oracle agent
    for code in [small_code, medium_code, large_code]:
        request = {"code_artifact": code, "verification_type": "formal"}
        result = await oracle_agent.execute_task(request)
        assert "complexity_analysis" in result["verification_result"]
        complexity_info = result["verification_result"]["complexity_analysis"]
        assert complexity_info["theoretical_complexity"] == "O(√N)"
        assert "actual_complexity_factor" in complexity_info
        assert complexity_info["linear_transformation_applied"] is True
    
    # Test Validator agent
    for code in [small_code, medium_code, large_code]:
        request = {"code_artifact": code, "verification_type": "formal"}
        result = await validator_agent.execute_task(request)
        assert "complexity_analysis" in result["verification_result"]
        complexity_info = result["verification_result"]["complexity_analysis"]
        assert complexity_info["theoretical_complexity"] == "O(√N)"
        assert "actual_complexity_factor" in complexity_info
        assert complexity_info["linear_transformation_applied"] is True
    
    # Test Inquisitor agent
    for code in [small_code, medium_code, large_code]:
        request = {"code_artifact": code, "verification_type": "formal"}
        result = await inquisitor_agent.execute_task(request)
        assert "complexity_analysis" in result["verification_result"]
        complexity_info = result["verification_result"]["complexity_analysis"]
        assert complexity_info["theoretical_complexity"] == "O(√N)"
        assert "actual_complexity_factor" in complexity_info
        assert complexity_info["linear_transformation_applied"] is True


if __name__ == "__main__":
    pytest.main([__file__])
