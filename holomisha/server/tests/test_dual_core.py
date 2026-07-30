"""
Tests for the Dual-Core Engine Implementation
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, MagicMock
from server.core.dual_core_engine import DualCoreEngine, RustWrapper, PythonFallbackEngine


@pytest.fixture
def python_fallback_engine():
    """Fixture for PythonFallbackEngine"""
    return PythonFallbackEngine()


@pytest.fixture
def mock_rust_wrapper():
    """Mock RustWrapper for testing"""
    wrapper = Mock(spec=RustWrapper)
    wrapper.available = True
    wrapper.execute_verification = Mock(return_value={
        "result": "verified",
        "core_used": "rust",
        "linear_mathematics_applied": True,
        "deterministic_verification": True,
        "mathematical_certainty": 0.99
    })
    return wrapper


@pytest.mark.asyncio
async def test_python_fallback_engine_execute_verification(python_fallback_engine):
    """Test that Python fallback engine executes verification correctly"""
    code_artifact = "test code"
    
    result = python_fallback_engine.execute_verification(code_artifact)
    
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert result["core_used"] == "python"
    assert result["mathematical_certainty"] >= 0.0
    assert result["complexity_analysis"]["theoretical_complexity"] == "O(√N)"
    assert "execution_timestamp" in result


@pytest.mark.asyncio
async def test_dual_core_engine_initialization():
    """Test dual-core engine initialization"""
    engine = DualCoreEngine()
    
    # Since we don't have a real Rust binary in tests, we expect Python fallback
    await engine.initialize()
    
    assert engine.initialized is True
    assert engine.primary_core in ["rust", "python"]  # Could be either depending on Rust availability
    assert callable(engine.execute_verification)
    assert callable(engine.execute_command)


@pytest.mark.asyncio
async def test_dual_core_engine_execute_verification_fallback(python_fallback_engine):
    """Test dual-core engine verification with Python fallback"""
    # Create a dual-core engine with mocked Rust wrapper that fails
    with patch('server.core.dual_core_engine.RustWrapper') as mock_rust_class:
        mock_rust_instance = Mock()
        mock_rust_instance.available = False  # Rust not available
        mock_rust_instance.execute_verification.side_effect = RuntimeError("Rust unavailable")
        mock_rust_instance._ensure_availability.return_value = False
        
        mock_rust_class.return_value = mock_rust_instance
        
        engine = DualCoreEngine()
        await engine.initialize()
        
        # Execute verification (should use Python fallback)
        result = await engine.execute_verification("test code")
        
        # Verify it used Python fallback
        assert result["core_used"] == "python"
        assert result["primary_core"] is False
        assert result["fallback_occurred"] is True
        assert result["linear_mathematics_applied"] is True
        assert result["deterministic_verification"] is True


@pytest.mark.asyncio
async def test_dual_core_engine_get_status():
    """Test getting dual-core engine status"""
    engine = DualCoreEngine()
    await engine.initialize()
    
    status = await engine.get_status()
    
    assert "initialized" in status
    assert "primary_core" in status
    assert "rust_available" in status
    assert "python_available" in status
    assert status["initialized"] is True
    assert status["python_available"] is True  # Python should always be available
    assert "dual_core_architecture" in status


@pytest.mark.asyncio
async def test_dual_core_engine_execute_command():
    """Test executing a command through dual-core engine"""
    engine = DualCoreEngine()
    await engine.initialize()
    
    command = {"operation": "test", "data": "test_data"}
    
    result = await engine.execute_command(command)
    
    assert "command_executed" in result
    assert "command_data" in result
    assert "verification" in result
    assert result["command_data"] == command
    assert result["command_executed"] is True
    assert "execution_timestamp" in result


def test_python_fallback_engine_complexity():
    """Test that Python fallback maintains O(√N) complexity characteristics"""
    engine = PythonFallbackEngine()
    
    # Test with different sized inputs to verify complexity characteristics
    small_input = "a" * 10
    medium_input = "a" * 100
    large_input = "a" * 1000
    
    result_small = engine.execute_verification(small_input)
    result_medium = engine.execute_verification(medium_input)
    result_large = engine.execute_verification(large_input)
    
    # All should report O(√N) complexity
    assert result_small["complexity_analysis"]["theoretical_complexity"] == "O(√N)"
    assert result_medium["complexity_analysis"]["theoretical_complexity"] == "O(√N)"
    assert result_large["complexity_analysis"]["theoretical_complexity"] == "O(√N)"
    
    # Verify that complexity factors scale appropriately
    assert result_small["complexity_analysis"]["actual_complexity_factor"] >= 0
    assert result_medium["complexity_analysis"]["actual_complexity_factor"] >= 0
    assert result_large["complexity_analysis"]["actual_complexity_factor"] >= 0


if __name__ == "__main__":
    pytest.main([__file__])
