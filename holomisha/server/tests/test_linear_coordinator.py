"""
Tests for the Linear Mathematics Coordinator
"""

import pytest
import asyncio
from unittest.mock import Mock, patch
from server.core.linear_math_coordinator import LinearMathCoordinator
from server.core.dual_core_engine import DualCoreEngine


@pytest.fixture
async def dual_core_engine():
    """Fixture for DualCoreEngine"""
    engine = DualCoreEngine()
    await engine.initialize()
    yield engine
    await engine.shutdown()


@pytest.fixture
async def linear_coordinator(dual_core_engine):
    """Fixture for LinearMathCoordinator"""
    coordinator = LinearMathCoordinator(dual_core_engine)
    await coordinator.initialize()
    yield coordinator
    await coordinator.shutdown()


@pytest.mark.asyncio
async def test_linear_math_coordinator_initialization(dual_core_engine):
    """Test LinearMathCoordinator initialization"""
    coordinator = LinearMathCoordinator(dual_core_engine)
    
    await coordinator.initialize()
    
    assert coordinator.initialized is True
    assert coordinator.coordinator_id is not None
    assert coordinator.synergy_matrix is not None
    assert "verification_synergies" in coordinator.synergy_matrix
    assert "performance_synergies" in coordinator.synergy_matrix
    assert "security_synergies" in coordinator.synergy_matrix


@pytest.mark.asyncio
async def test_linear_transformation_execution(linear_coordinator):
    """Test executing linear transformation"""
    input_vector = [1.0, 2.0, 3.0]
    transformation_params = {"scale": 2.0, "shift": 1.0}
    
    result = await linear_coordinator.execute_linear_transformation(
        input_vector, transformation_params
    )
    
    assert "linear_math_metadata" in result
    assert result["linear_math_metadata"]["transformation_applied"] is True
    assert result["linear_math_metadata"]["theoretical_complexity"] == "O(√N)"
    assert result["linear_math_metadata"]["mathematical_certainty"] >= 0
    assert result["linear_math_metadata"]["input_size"] == len(input_vector)
    assert result["linear_math_metadata"]["operation_id"] is not None


@pytest.mark.asyncio
async def test_system_verification_execution(linear_coordinator):
    """Test executing system verification"""
    system_state = {
        "component_status": "operational",
        "verification_needed": True,
        "security_level": "high"
    }
    
    result = await linear_coordinator.execute_system_verification(
        system_state, verification_type="deterministic"
    )
    
    assert "verification_metadata" in result
    assert result["verification_metadata"]["theoretical_complexity"] == "O(√N)"
    assert result["verification_metadata"]["deterministic_verification"] is True
    assert result["verification_metadata"]["mathematical_certainty"] >= 0
    assert result["verification_metadata"]["operation_id"] is not None


@pytest.mark.asyncio
async def test_coordinator_status(linear_coordinator):
    """Test getting coordinator status"""
    status = await linear_coordinator.get_coordinator_status()
    
    assert "initialized" in status
    assert "coordinator_id" in status
    assert "dual_core_status" in status
    assert "synergy_matrix_available" in status
    assert "operation_statistics" in status
    assert status["initialized"] is True
    assert status["synergy_matrix_available"] is True
    assert "linear_mathematics_features" in status
    assert status["linear_mathematics_features"]["theoretical_complexity"] == "O(√N)"
    assert status["linear_mathematics_features"]["deterministic_verification"] is True


@pytest.mark.asyncio
async def test_operation_history_tracking(linear_coordinator):
    """Test that operations are tracked in history"""
    initial_count = len(linear_coordinator.operation_history)
    
    # Execute a transformation
    await linear_coordinator.execute_linear_transformation([1.0, 2.0])
    
    # Check that history was updated
    assert len(linear_coordinator.operation_history) == initial_count + 1
    
    # Check the latest operation record
    latest_op = linear_coordinator.operation_history[-1]
    assert "id" in latest_op
    assert "type" in latest_op
    assert "start_time" in latest_op
    assert "end_time" in latest_op
    assert "duration_ms" in latest_op
    assert latest_op["type"] == "linear_transformation"
    assert latest_op["success"] is True


@pytest.mark.asyncio
async def test_synergy_matrix_initialization(linear_coordinator):
    """Test that synergy matrix is properly initialized"""
    expected_keys = {"verification_synergies", "performance_synergies", "security_synergies"}
    actual_keys = set(linear_coordinator.synergy_matrix.keys())
    
    assert expected_keys.issubset(actual_keys)
    
    # Check specific synergy values are in valid range [0, 1]
    verification_synergies = linear_coordinator.synergy_matrix["verification_synergies"]
    for key, value in verification_synergies.items():
        assert 0.0 <= value <= 1.0, f"Synergy value for {key} is out of range: {value}"


@pytest.mark.asyncio
async def test_coordinator_shutdown(linear_coordinator):
    """Test coordinator shutdown"""
    assert linear_coordinator.initialized is True
    
    await linear_coordinator.shutdown()
    
    assert linear_coordinator.initialized is False
    # Dual core engine should also be affected if owned by coordinator
    # (In this case, we're sharing the engine, so we won't check its state)


if __name__ == "__main__":
    pytest.main([__file__])
