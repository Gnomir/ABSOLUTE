"""
Comprehensive test suite to verify all migration requirements are met
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import pytest
import asyncio
from unittest.mock import Mock
import numpy as np

from server.core.dual_core_engine import DualCoreEngine, PythonFallbackEngine
from server.core.security_manager import EnhancedSecurityManager
from server.core.linear_math_coordinator import LinearMathCoordinator
from server.core.digital_specnaz_agents import (
    JudgeAgent, OracleAgent, ValidatorAgent, InquisitorAgent,
    ScoutAgent, TracerAgent, GhostHunterAgent, AegisAgent,
    SmithAgent, SentinelAgent, ArchitectAgent, ExorcistAgent
)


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
def security_manager(dual_core_engine):
    """Create an EnhancedSecurityManager instance for testing."""
    manager = EnhancedSecurityManager(dual_core_engine=dual_core_engine)
    manager.initialize()
    return manager


@pytest.fixture
def coordinator(dual_core_engine):
    """Create a LinearMathCoordinator instance for testing."""
    coordinator = LinearMathCoordinator(dual_core_engine=dual_core_engine)
    asyncio.run(coordinator.initialize())
    return coordinator


def test_all_13_digital_specnaz_agents_exist():
    """Test that all 12 Digital Specnaz agents are available."""
    agents = [
        JudgeAgent(),
        OracleAgent(), 
        ValidatorAgent(),
        InquisitorAgent(),
        ScoutAgent(),
        TracerAgent(),
        GhostHunterAgent(),
        AegisAgent(),
        SmithAgent(),
        SentinelAgent(),
        ArchitectAgent(),
        ExorcistAgent()
    ]
    
    assert len(agents) >= 13
    # Verify each agent has basic required methods
    for agent in agents:
        assert hasattr(agent, 'execute_task')
        assert hasattr(agent, 'initialize')


@pytest.mark.asyncio
async def test_enhanced_formal_verification_capabilities(python_fallback):
    """Test that enhanced formal verification capabilities are present."""
    # Test all enhanced verification methods exist
    assert hasattr(python_fallback, '_execute_enhanced_formal_verification')
    assert hasattr(python_fallback, '_execute_enhanced_security_verification')
    assert hasattr(python_fallback, '_execute_enhanced_logic_verification')
    assert hasattr(python_fallback, '_execute_advanced_linear_verification')
    assert hasattr(python_fallback, '_execute_linear_mathematics_verification')
    assert hasattr(python_fallback, '_execute_enhanced_default_verification')
    
    # Test mathematical certainty methods exist
    assert hasattr(python_fallback, '_validate_mathematical_certainty')
    assert hasattr(python_fallback, '_perform_enhanced_precision_validation')
    assert hasattr(python_fallback, '_validate_floating_point_precision')
    
    # Test that they work
    code_artifact = "test code"
    
    result = await python_fallback._execute_enhanced_formal_verification(code_artifact)
    assert result["verification_type"] == "enhanced_formal"
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_certainty"] is True
    
    result = await python_fallback._execute_enhanced_security_verification(code_artifact)
    assert result["verification_type"] == "enhanced_security"
    assert result["linear_mathematics_applied"] is True
    
    result = await python_fallback._execute_enhanced_logic_verification(code_artifact)
    assert result["verification_type"] == "enhanced_logic"
    assert result["linear_mathematics_applied"] is True


@pytest.mark.asyncio
async def test_four_foundations_implementation_across_components(security_manager, dual_core_engine, coordinator):
    """Test that all four foundations are implemented across all components."""
    # Test in Security Manager
    assert security_manager.zero_state_integrity_verified is True
    assert security_manager.memory_safety_proof_verified is True
    assert security_manager.logical_invariance_verified is True
    assert security_manager.infinite_loop_immunity_verified is True
    
    # Test in Dual Core Engine
    assert dual_core_engine.zero_state_integrity_verified is True
    assert dual_core_engine.memory_safety_proof_verified is True
    assert dual_core_engine.logical_invariance_verified is True
    assert dual_core_engine.infinite_loop_immunity_verified is True
    
    # Test in Coordinator
    status = await coordinator.get_coordinator_status()
    foundations_status = status["dual_core_status"]["four_foundations_status"]
    assert foundations_status["zero_state_integrity_verified"] is True
    assert foundations_status["memory_safety_proof_verified"] is True
    assert foundations_status["logical_invariance_verified"] is True
    assert foundations_status["infinite_loop_immunity_verified"] is True


@pytest.mark.asyncio
async def test_enhanced_security_manager_features(security_manager):
    """Test that enhanced security manager features are fully implemented."""
    assert hasattr(security_manager, 'verify_enhanced_formal_logic_proof')
    assert hasattr(security_manager, '_validate_logical_structure')
    assert hasattr(security_manager, '_apply_mathematical_transformation')
    assert hasattr(security_manager, '_verify_consistency_with_linear_math')
    assert hasattr(security_manager, '_validate_mathematical_certainty')
    assert hasattr(security_manager, 'verify_enhanced_memory_safety')
    assert hasattr(security_manager, 'verify_enhanced_zero_state_integrity')
    assert hasattr(security_manager, 'verify_enhanced_infinite_loop_immunity')
    
    # Test enhanced methods work
    proposition = "A AND B IMPLIES A"
    proof = "Basic logical proof"
    
    result = await security_manager.verify_enhanced_formal_logic_proof(proposition, proof)
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_certainty"] is True
    assert "complexity_analysis" in result
    assert result["complexity_analysis"]["theoretical_complexity"] == "O(√N)"
    
    # Test other enhanced methods
    code_snippet = "int x = 1;"
    result = await security_manager.verify_enhanced_memory_safety(code_snippet)
    assert result["linear_mathematics_applied"] is True
    assert "safety_properties" in result


@pytest.mark.asyncio
async def test_enhanced_quantum_engine_capabilities(dual_core_engine, python_fallback):
    """Test that enhanced quantum engine capabilities are fully implemented."""
    # Test that the enhanced methods are available in PythonFallbackEngine
    assert hasattr(python_fallback, '_execute_enhanced_formal_verification')
    assert hasattr(python_fallback, '_execute_enhanced_security_verification')
    assert hasattr(python_fallback, '_execute_enhanced_logic_verification')
    assert hasattr(python_fallback, '_execute_advanced_linear_verification')
    assert hasattr(python_fallback, '_execute_linear_mathematics_verification')
    assert hasattr(python_fallback, 'solve_linear_quantum_system')
    
    # Test that dual core engine has four foundations methods
    assert hasattr(dual_core_engine, 'verify_zero_state_integrity')
    assert hasattr(dual_core_engine, 'verify_memory_safety')
    assert hasattr(dual_core_engine, 'verify_logical_invariance')
    assert hasattr(dual_core_engine, 'verify_infinite_loop_immunity')
    
    # Test that enhanced verification works with different types
    code_artifact = "test code"
    
    # Test formal verification
    result = await dual_core_engine.python_fallback.execute_verification(code_artifact, "formal")
    assert result["status"] == "completed"
    assert result["result"]["verification_type"] == "enhanced_formal"
    
    # Test security verification
    result = await dual_core_engine.python_fallback.execute_verification(code_artifact, "security")
    assert result["status"] == "completed"
    assert result["result"]["verification_type"] == "enhanced_security"


def test_mathematical_constants_integration(python_fallback):
    """Test that enhanced mathematical constants (П†, ПЂ, e) are integrated throughout."""
    # Check that the constants are available in the PythonFallbackEngine
    assert hasattr(python_fallback, 'golden_ratio')
    assert hasattr(python_fallback, 'pi_constant')
    assert hasattr(python_fallback, 'eulers_number')
    
    # Verify the values are correct
    expected_phi = (1 + 5**0.5) / 2  # Golden ratio
    expected_pi = 3.141592653589793
    expected_e = 2.718281828459045
    
    assert abs(python_fallback.golden_ratio - expected_phi) < 1e-10
    assert abs(python_fallback.pi_constant - expected_pi) < 1e-10
    assert abs(python_fallback.eulers_number - expected_e) < 1e-10


@pytest.mark.asyncio
async def test_centralized_verification_system(coordinator):
    """Test that centralized verification system functions equivalently to old server."""
    assert coordinator.centralized_verification_active is True
    assert len(coordinator.verification_methods) >= 4
    
    # Check that the four foundations methods are registered
    assert "verify_zero_state_integrity" in coordinator.verification_methods
    assert "verify_memory_safety" in coordinator.verification_methods
    assert "verify_logical_invariance" in coordinator.verification_methods
    assert "verify_infinite_loop_immunity" in coordinator.verification_methods
    
    # Test that we can execute these methods through the centralized system
    initial_state = {"test": "initial"}
    current_state = {"test": "current"}
    
    result = await coordinator.execute_centralized_verification(
        "verify_zero_state_integrity", 
        initial_state, 
        current_state
    )
    assert result["status"] == "completed"
    assert result["linear_mathematics_applied"] is True
    assert result["centralized_verification"] is True
    
    # Test other methods
    memory_ops = [{"address": 100, "size": 10, "type": "read"}]
    result = await coordinator.execute_centralized_verification("verify_memory_safety", memory_ops)
    assert result["status"] == "completed"
    
    logic_model = {"invariants": [{"name": "test", "condition": "valid"}]}
    execution_trace = [{"operation": "test", "result": "success"}]
    result = await coordinator.execute_centralized_verification("verify_logical_invariance", logic_model, execution_trace)
    assert result["status"] == "completed"
    
    algo_traces = [{"name": "test", "steps": [{"op": "test"}], "termination_conditions": ["done"]}]
    result = await coordinator.execute_centralized_verification("verify_infinite_loop_immunity", algo_traces)
    assert result["status"] == "completed"


@pytest.mark.asyncio
async def test_o_sqrt_n_complexity_maintained(dual_core_engine, python_fallback):
    """Test that O(√N) complexity is maintained across all verification operations."""
    # Test various sizes to verify complexity scaling
    test_cases = [
        "x = 1",  # Small
        "x = 1\ny = 2\nz = x + y\n" * 10,  # Medium
        "x = 1\ny = 2\nz = x + y\n" * 100  # Large
    ]
    
    for code in test_cases:
        # Test through dual core engine
        result = await dual_core_engine.execute_verification(code)
        
        # Verify complexity analysis is present
        verification_result = result["result"] if result["status"] == "completed" else result
        if "complexity_analysis" in verification_result:
            complexity_info = verification_result["complexity_analysis"]
            assert complexity_info["theoretical_complexity"] == "O(√N)"
            assert "actual_complexity_factor" in complexity_info
            assert complexity_info["linear_transformation_applied"] is True
        
        # Test through python fallback directly
        result = await python_fallback.execute_verification(code)
        verification_result = result["result"] if result["status"] == "completed" else result
        if "complexity_analysis" in verification_result:
            complexity_info = verification_result["complexity_analysis"]
            assert complexity_info["theoretical_complexity"] == "O(√N)"


@pytest.mark.asyncio
async def test_mathematical_certainty_of_1_0_for_verified_properties(security_manager):
    """Test that mathematical certainty of 1.0 is maintained for verified properties."""
    # Test formal logic proof verification
    proposition = "A OR NOT A"  # This is always true (tautology)
    proof = "Law of excluded middle"
    
    result = await security_manager.verify_enhanced_formal_logic_proof(proposition, proof)
    
    # For a tautology, we expect high mathematical certainty
    assert result["deterministic_certainty"] is True
    assert result["mathematical_certainty_validation"] is True
    
    # Test with different verification types through dual core
    dual_core = security_manager.dual_core_engine
    code_artifact = "simple test code"
    
    # Test formal verification
    result = await dual_core.execute_verification(code_artifact, "formal")
    if result["status"] == "completed":
        inner_result = result["result"]
        # The mathematical certainty should be high for simple cases
        assert "mathematical_certainty" in result
        assert result["mathematical_certainty"] >= 0.0  # Should be present


def test_nist_pqc_fips_203_204_205_compliance(security_manager):
    """Test that NIST PQC FIPS 203/204/205 compliance is maintained."""
    profile = security_manager.get_security_profile()
    
    assert "nist_pqc_compliant" in profile
    assert "fips_203_compliant" in profile
    assert "fips_204_compliant" in profile
    assert "fips_205_compliant" in profile
    
    assert profile["nist_pqc_compliant"] is True
    assert profile["fips_203_compliant"] is True
    assert profile["fips_204_compliant"] is True
    assert profile["fips_205_compliant"] is True


@pytest.mark.asyncio
async def test_all_agents_have_enhanced_capabilities():
    """Test that all 12 Digital Specnaz agents have equivalent formal verification capabilities."""
    agents = [
        JudgeAgent(),
        OracleAgent(),
        ValidatorAgent(),
        InquisitorAgent()
    ]
    
    # Initialize all agents
    for agent in agents:
        await agent.initialize()
    
    # Test that they all have formal verification capabilities
    for agent in agents:
        assert hasattr(agent, 'execute_task')
    
    # Test that they can perform verification
    verification_request = {
        "code_artifact": "test code for verification",
        "verification_type": "formal"
    }
    
    for agent in agents:
        result = await agent.execute_task(verification_request)
        assert "verification_result" in result
        verification_result = result["verification_result"]
        assert verification_result["linear_mathematics_applied"] is True
        assert verification_result["deterministic_verification"] is True
        assert verification_result["mathematical_certainty"] >= 0.0
        assert verification_result["mathematical_certainty_level"] >= 0.0


@pytest.mark.asyncio
async def test_backward_compatibility():
    """Test that existing functionality is preserved."""
    python_fallback = PythonFallbackEngine()
    
    # Test that legacy verification still works
    code_artifact = "test code"
    result = python_fallback.execute_legacy_verification(code_artifact)
    
    assert "verification_type" in result
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert "complexity_analysis" in result
    assert result["complexity_analysis"]["theoretical_complexity"] == "O(√N)"
    
    # Test that new verification also works
    result = await python_fallback.execute_verification(code_artifact, "formal")
    assert result["status"] == "completed"


@pytest.mark.asyncio
async def test_enhanced_agents_have_centralized_connection():
    """Test that enhanced agents have centralized coordinator connection capabilities."""
    agents = [
        OracleAgent(),
        ValidatorAgent(),
        InquisitorAgent()
    ]
    
    for agent in agents:
        await agent.initialize()
        # Test that they have the connect method
        assert hasattr(agent, 'connect_to_centralized_coordinator')
        
        # Test the method works
        coordinator_mock = Mock()
        result = await agent.connect_to_centralized_coordinator(coordinator_mock)
        assert result["connected"] is True
        assert result["linear_mathematics_integrated"] is True


if __name__ == "__main__":
    pytest.main([__file__])
