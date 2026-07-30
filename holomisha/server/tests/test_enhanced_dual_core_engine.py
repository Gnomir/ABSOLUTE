"""
Test suite for enhanced dual-core engine with Linear Mathematics verification
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock
import numpy as np

from server.core.dual_core_engine import DualCoreEngine, PythonFallbackEngine
from server.core.security_manager import EnhancedSecurityManager


@pytest.fixture
def python_fallback():
    """Create a PythonFallbackEngine instance for testing."""
    return PythonFallbackEngine()


@pytest.fixture
def dual_core_engine():
    """Create a DualCoreEngine instance for testing."""
    # Create a mock rust binary path to avoid file system dependency
    engine = DualCoreEngine(rust_binary_path="./mock_rust_binary")
    return engine


@pytest.mark.asyncio
async def test_execute_verification_with_different_types(python_fallback):
    """Test that execute_verification handles different verification types correctly."""
    code_artifact = "sample code for testing"
    
    # Test formal verification
    result = await python_fallback.execute_verification(code_artifact, "formal")
    assert result["status"] == "completed"
    assert result["result"]["verification_type"] == "enhanced_formal"
    
    # Test security verification
    result = await python_fallback.execute_verification(code_artifact, "security")
    assert result["status"] == "completed"
    assert result["result"]["verification_type"] == "enhanced_security"
    
    # Test logic verification
    result = await python_fallback.execute_verification(code_artifact, "logic")
    assert result["status"] == "completed"
    assert result["result"]["verification_type"] == "enhanced_logic"
    
    # Test enhanced verification
    result = await python_fallback.execute_verification(code_artifact, "enhanced")
    assert result["status"] == "completed"
    assert result["result"]["verification_type"] == "advanced_linear"
    
    # Test linear mathematics verification
    result = await python_fallback.execute_verification(code_artifact, "linear_mathematics")
    assert result["status"] == "completed"
    assert result["result"]["verification_type"] == "linear_mathematics"


@pytest.mark.asyncio
async def test_enhanced_formal_verification(python_fallback):
    """Test enhanced formal verification method."""
    code_artifact = "sample code for testing"
    result = await python_fallback._execute_enhanced_formal_verification(code_artifact)
    
    assert result["verification_type"] == "enhanced_formal"
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_certainty"] is True
    assert "mathematical_proof_available" in result


@pytest.mark.asyncio
async def test_enhanced_security_verification(python_fallback):
    """Test enhanced security verification method."""
    code_artifact = "sample code for testing"
    result = await python_fallback._execute_enhanced_security_verification(code_artifact)
    
    assert result["verification_type"] == "enhanced_security"
    assert result["linear_mathematics_applied"] is True
    assert "quantum_security_verified" in result


@pytest.mark.asyncio
async def test_enhanced_logic_verification(python_fallback):
    """Test enhanced logic verification method."""
    code_artifact = "sample code for testing"
    result = await python_fallback._execute_enhanced_logic_verification(code_artifact)
    
    assert result["verification_type"] == "enhanced_logic"
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_certainty"] is True


@pytest.mark.asyncio
async def test_advanced_linear_verification(python_fallback):
    """Test advanced linear verification method."""
    code_artifact = "sample code for testing"
    result = await python_fallback._execute_advanced_linear_verification(code_artifact)
    
    assert result["verification_type"] == "advanced_linear"
    assert result["linear_mathematics_applied"] is True
    assert "complexity_analysis" in result
    assert result["complexity_analysis"]["theoretical_complexity"] == "O(√N)"


@pytest.mark.asyncio
async def test_linear_mathematics_verification(python_fallback):
    """Test pure linear mathematics verification method."""
    code_artifact = "sample code for testing"
    result = await python_fallback._execute_linear_mathematics_verification(code_artifact)
    
    assert result["verification_type"] == "linear_mathematics"
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_certainty"] is True
    assert "complexity_analysis" in result


def test_mathematical_certainty_validation(python_fallback):
    """Test mathematical certainty validation methods."""
    problem_size = 100
    sqrt_n = 10.0  # sqrt(100)
    
    # Test primary validation method
    result = python_fallback._validate_mathematical_certainty(problem_size, sqrt_n)
    assert isinstance(result, bool)
    
    # Test enhanced precision validation
    result = python_fallback._perform_enhanced_precision_validation(sqrt_n, problem_size)
    assert isinstance(result, bool)
    
    # Test floating point precision validation
    result = python_fallback._validate_floating_point_precision(3.14159, problem_size)
    assert isinstance(result, bool)


@pytest.mark.asyncio
async def test_solve_linear_quantum_system(python_fallback):
    """Test solving linear quantum systems."""
    # Test with a simple 2x2 system: [[2, 1], [1, 2]] * x = [5, 4]
    coefficients = [[2.0, 1.0], [1.0, 2.0]]
    constants = [5.0, 4.0]
    
    result = await python_fallback.solve_linear_quantum_system(coefficients, constants)
    
    assert "solution" in result
    assert "verification_error" in result
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_solution"] is True
    
    # Check if the solution is approximately [2.0, 1.0]
    solution = result["solution"]
    assert abs(solution[0] - 2.0) < 0.1  # x в‰€ 2
    assert abs(solution[1] - 1.0) < 0.1  # y в‰€ 1


@pytest.mark.asyncio
async def test_legacy_verification_still_works(python_fallback):
    """Test that the legacy verification method still works."""
    code_artifact = "sample code for testing"
    result = python_fallback.execute_legacy_verification(code_artifact)
    
    assert "verification_type" in result
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert "complexity_analysis" in result
    assert result["complexity_analysis"]["theoretical_complexity"] == "O(√N)"


@pytest.mark.asyncio
async def test_four_foundations_methods_in_dual_core(dual_core_engine):
    """Test that the four foundations methods are available in the dual core engine."""
    # Initialize the engine first
    await dual_core_engine.initialize()
    
    # Test zero state integrity verification
    initial_state = {"test": "initial"}
    current_state = {"test": "current"}
    result = await dual_core_engine.verify_zero_state_integrity(initial_state, current_state)
    
    assert "verification_type" in result
    assert result["verification_type"] == "zero_state_integrity"
    assert result["linear_mathematics_applied"] is True
    
    # Test memory safety verification
    memory_ops = [{"address": 100, "size": 10, "type": "read"}]
    result = await dual_core_engine.verify_memory_safety(memory_ops)
    
    assert "verification_type" in result
    assert result["verification_type"] == "memory_safety"
    assert result["linear_mathematics_applied"] is True
    
    # Test logical invariance verification
    logic_model = {"invariants": [{"name": "test", "condition": "valid"}]}
    execution_trace = [{"operation": "test", "result": "success"}]
    result = await dual_core_engine.verify_logical_invariance(logic_model, execution_trace)
    
    assert "verification_type" in result
    assert result["verification_type"] == "logical_invariance"
    assert result["linear_mathematics_applied"] is True
    
    # Test infinite loop immunity verification
    algo_traces = [{"name": "test", "steps": [{"op": "test"}], "termination_conditions": ["done"]}]
    result = await dual_core_engine.verify_infinite_loop_immunity(algo_traces)
    
    assert "verification_type" in result
    assert result["verification_type"] == "infinite_loop_immunity"
    assert result["linear_mathematics_applied"] is True


@pytest.mark.asyncio
async def test_dual_core_status_includes_four_foundations(dual_core_engine):
    """Test that the dual core status includes four foundations status."""
    await dual_core_engine.initialize()
    
    status = await dual_core_engine.get_status()
    
    assert "four_foundations_status" in status
    foundations_status = status["four_foundations_status"]
    
    assert "zero_state_integrity_verified" in foundations_status
    assert "memory_safety_proof_verified" in foundations_status
    assert "logical_invariance_verified" in foundations_status
    assert "infinite_loop_immunity_verified" in foundations_status


if __name__ == "__main__":
    pytest.main([__file__])
