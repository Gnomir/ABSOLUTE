"""
Test suite for enhanced Linear Mathematics coordinator with centralized verification
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock
import numpy as np

from server.core.linear_math_coordinator import LinearMathCoordinator
from server.core.dual_core_engine import DualCoreEngine, PythonFallbackEngine


@pytest.fixture
def python_fallback():
    """Create a PythonFallbackEngine instance for testing."""
    return PythonFallbackEngine()


@pytest.fixture
def dual_core_engine():
    """Create a DualCoreEngine instance for testing."""
    engine = DualCoreEngine()
    # Initialize the engine for tests
    asyncio.run(engine.initialize())
    return engine


@pytest.fixture
def coordinator(dual_core_engine):
    """Create a LinearMathCoordinator instance for testing."""
    coordinator = LinearMathCoordinator(dual_core_engine=dual_core_engine)
    asyncio.run(coordinator.initialize())
    return coordinator


@pytest.mark.asyncio
async def test_coordinator_initialization(coordinator):
    """Test that coordinator initializes properly with enhanced features."""
    assert coordinator.initialized is True
    assert coordinator.coordinator_id is not None
    assert len(coordinator.agents) > 0
    assert len(coordinator.synergy_matrix) > 0
    assert coordinator.centralized_verification_active is True
    assert len(coordinator.verification_methods) > 0
    assert len(coordinator.verification_registry) > 0


@pytest.mark.asyncio
async def test_register_verification_method(coordinator):
    """Test registering a verification method with the centralized system."""
    async def mock_verification_method(data):
        return {
            "result": "verified",
            "linear_mathematics_applied": True,
            "mathematical_certainty": 1.0
        }
    
    result = await coordinator.register_verification_method(
        "test_method",
        mock_verification_method,
        "Test verification method"
    )
    
    assert result["status"] == "registered"
    assert result["method_name"] == "test_method"
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert result["mathematical_certainty"] is True
    
    # Verify method is registered
    assert "test_method" in coordinator.verification_methods
    assert "test_method" in coordinator.verification_registry


@pytest.mark.asyncio
async def test_execute_centralized_verification(coordinator):
    """Test executing a registered verification method."""
    async def mock_verification_method(data):
        return {
            "result": "verified",
            "linear_mathematics_applied": True,
            "mathematical_certainty": 1.0
        }
    
    # Register the method
    await coordinator.register_verification_method(
        "test_method",
        mock_verification_method,
        "Test verification method"
    )
    
    # Execute the method
    result = await coordinator.execute_centralized_verification("test_method", "test_data")
    
    assert result["method_name"] == "test_method"
    assert result["status"] == "completed"
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert result["centralized_verification"] is True
    assert result["mathematical_certainty"] == 1.0


@pytest.mark.asyncio
async def test_centralized_verification_with_error(coordinator):
    """Test centralized verification with error handling."""
    async def failing_verification_method(data):
        raise ValueError("Test error")
    
    # Register the method
    await coordinator.register_verification_method(
        "failing_method",
        failing_verification_method,
        "Failing verification method"
    )
    
    # Execute the method and expect failure
    result = await coordinator.execute_centralized_verification("failing_method", "test_data")
    
    assert result["method_name"] == "failing_method"
    assert result["status"] == "failed"
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is False
    assert result["mathematical_certainty"] == 0.0
    assert "error" in result


@pytest.mark.asyncio
async def test_centralized_verification_activation(coordinator):
    """Test that centralized verification gets activated properly."""
    assert coordinator.centralized_verification_active is True
    assert len(coordinator.verification_methods) >= 4  # Should have at least the four foundations methods
    assert "verify_zero_state_integrity" in coordinator.verification_methods
    assert "verify_memory_safety" in coordinator.verification_methods
    assert "verify_logical_invariance" in coordinator.verification_methods
    assert "verify_infinite_loop_immunity" in coordinator.verification_methods


@pytest.mark.asyncio
async def test_four_foundations_methods_registered(coordinator):
    """Test that all four foundations verification methods are registered."""
    # Verify that the four foundations methods are registered
    assert "verify_zero_state_integrity" in coordinator.verification_registry
    assert "verify_memory_safety" in coordinator.verification_registry
    assert "verify_logical_invariance" in coordinator.verification_registry
    assert "verify_infinite_loop_immunity" in coordinator.verification_registry
    
    # Test each method can be executed
    initial_state = {"test": "initial"}
    current_state = {"test": "current"}
    
    result = await coordinator.execute_centralized_verification(
        "verify_zero_state_integrity", 
        initial_state, 
        current_state
    )
    assert result["status"] == "completed"
    assert result["linear_mathematics_applied"] is True
    
    memory_ops = [{"address": 100, "size": 10, "type": "read"}]
    result = await coordinator.execute_centralized_verification(
        "verify_memory_safety", 
        memory_ops
    )
    assert result["status"] == "completed"
    assert result["linear_mathematics_applied"] is True
    
    logic_model = {"invariants": [{"name": "test", "condition": "valid"}]}
    execution_trace = [{"operation": "test", "result": "success"}]
    result = await coordinator.execute_centralized_verification(
        "verify_logical_invariance", 
        logic_model, 
        execution_trace
    )
    assert result["status"] == "completed"
    assert result["linear_mathematics_applied"] is True
    
    algo_traces = [{"name": "test", "steps": [{"op": "test"}], "termination_conditions": ["done"]}]
    result = await coordinator.execute_centralized_verification(
        "verify_infinite_loop_immunity", 
        algo_traces
    )
    assert result["status"] == "completed"
    assert result["linear_mathematics_applied"] is True


@pytest.mark.asyncio
async def test_linear_transformation_with_centralized_verification(coordinator):
    """Test linear transformation using the coordinator's centralized system."""
    # Register the linear transformation method from dual core engine
    await coordinator.register_verification_method(
        "execute_linear_transformation",
        coordinator.dual_core_engine.python_fallback.execute_legacy_verification,
        "Execute linear transformation with verification"
    )
    
    # Test with a simple vector
    input_vector = [1.0, 2.0, 3.0]
    
    result = await coordinator.execute_linear_transformation(input_vector)
    
    assert "linear_math_metadata" in result
    assert result["linear_math_metadata"]["linear_transformation_applied"] is True
    assert result["linear_math_metadata"]["theoretical_complexity"] == "O(√N)"
    assert result["linear_math_metadata"]["mathematical_certainty"] > 0.9


@pytest.mark.asyncio
async def test_system_verification_with_centralized_verification(coordinator):
    """Test system verification using the coordinator's centralized system."""
    system_state = {
        "components": ["engine", "agents", "security"],
        "status": "operational",
        "metrics": {"uptime": 99.9, "load": 0.7}
    }
    
    result = await coordinator.execute_system_verification(system_state)
    
    assert "verification_metadata" in result
    assert result["verification_metadata"]["theoretical_complexity"] == "O(√N)"
    assert result["verification_metadata"]["deterministic_verification"] is True
    assert result["verification_metadata"]["mathematical_certainty"] > 0.9


@pytest.mark.asyncio
async def test_solve_linear_equation_system(coordinator):
    """Test solving linear equation system with mathematical certainty."""
    # Test with a simple 2x2 system: [[2, 1], [1, 2]] * x = [5, 4]
    coefficients = [[2.0, 1.0], [1.0, 2.0]]
    constants = [5.0, 4.0]
    
    result = await coordinator.solve_linear_equation_system(coefficients, constants)
    
    assert "solution" in result
    assert "verification" in result
    assert result["linear_mathematics_applied"] is True
    assert result["mathematical_certainty"] is True
    assert "complexity_analysis" in result
    assert result["complexity_analysis"]["theoretical_complexity"] == "O(√N)"
    
    # Check if the solution is approximately [2.0, 1.0]
    solution = result["solution"]
    assert abs(solution[0] - 2.0) < 0.1  # x в‰€ 2
    assert abs(solution[1] - 1.0) < 0.1  # y в‰€ 1


@pytest.mark.asyncio
async def test_verify_mathematical_result(coordinator):
    """Test mathematical result verification."""
    # Test matrix determinant verification
    inputs = {"matrix": [[2, 1], [1, 2]]}
    result = {"determinant": 3.0}
    
    verification = await coordinator.verify_mathematical_result("matrix_determinant", inputs, result)
    
    assert "verification_passed" in verification
    assert verification["linear_mathematics_applied"] is True
    assert verification["deterministic_verification"] is True
    assert verification["mathematical_certainty"] is True
    assert "synergy_factor" in verification


@pytest.mark.asyncio
async def test_coordinator_status_includes_enhanced_features(coordinator):
    """Test that coordinator status includes all enhanced features."""
    status = await coordinator.get_coordinator_status()
    
    assert status["initialized"] is True
    assert "dual_core_status" in status
    assert "synergy_matrix_available" in status
    assert "linear_mathematics_features" in status
    assert "agent_coordination" in status
    assert "resource_management" in status
    
    linear_features = status["linear_mathematics_features"]
    assert linear_features["theoretical_complexity"] == "O(√N)"
    assert linear_features["deterministic_verification"] is True
    assert linear_features["mathematical_certainty"] is True
    assert linear_features["linear_transformation_support"] is True
    
    agent_coord = status["agent_coordination"]
    assert "total_agents" in agent_coord
    assert "active_agents" in agent_coord
    assert "active_missions" in agent_coord
    assert "agent_synergies_available" in agent_coord


@pytest.mark.asyncio
async def test_agents_have_centralized_verification_access(coordinator):
    """Test that agents have access to centralized verification."""
    # Check that agents are properly initialized
    agents_status = await coordinator.get_agents_status()
    
    assert "total_agents" in agents_status
    assert "active_agents" in agents_status
    assert "agents" in agents_status
    assert agents_status["coordination_enabled"] is True
    
    # Verify that there are active agents
    assert agents_status["total_agents"] > 0
    assert agents_status["active_agents"] > 0


@pytest.mark.asyncio
async def test_synergy_matrix_has_enhanced_categories(coordinator):
    """Test that synergy matrix has all enhanced categories."""
    synergy_matrix = coordinator.synergy_matrix
    
    assert "verification_synergies" in synergy_matrix
    assert "performance_synergies" in synergy_matrix
    assert "security_synergies" in synergy_matrix
    assert "agent_synergies" in synergy_matrix
    assert "quantum_synergies" in synergy_matrix
    assert "complexity_synergies" in synergy_matrix
    
    # Check that key synergies are present
    security_synergies = synergy_matrix["security_synergies"]
    assert "zero_state_integrity" in security_synergies
    assert "memory_safety_proof" in security_synergies
    assert "logical_invariance" in security_synergies
    assert "infinite_loop_immunity" in security_synergies
    assert "formal_verification" in security_synergies
    assert "mathematical_proof" in security_synergies


if __name__ == "__main__":
    pytest.main([__file__])
