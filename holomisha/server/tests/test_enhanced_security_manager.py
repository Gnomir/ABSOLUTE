"""
Test suite for enhanced security manager with Linear Mathematics verification
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock
import numpy as np
import jwt
import time

from server.core.security_manager import EnhancedSecurityManager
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
def security_manager(dual_core_engine):
    """Create an EnhancedSecurityManager instance for testing."""
    manager = EnhancedSecurityManager(dual_core_engine=dual_core_engine)
    manager.initialize()
    return manager


@pytest.mark.asyncio
async def test_enhanced_formal_logic_proof_verification(security_manager):
    """Test enhanced formal logic proof verification."""
    proposition = "A AND B IMPLIES A"
    proof = "Basic logical implication proof"
    
    result = await security_manager.verify_enhanced_formal_logic_proof(proposition, proof)
    
    assert "verification_result" in result
    assert "linear_mathematics_applied" in result
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_certainty"] is True
    assert "complexity_analysis" in result
    assert result["complexity_analysis"]["theoretical_complexity"] == "O(√N)"
    assert "verification_details" in result


def test_validate_logical_structure(security_manager):
    """Test logical structure validation."""
    proposition = "A AND (B OR C)"
    result = security_manager._validate_logical_structure(proposition)
    
    assert "valid" in result
    assert "has_logical_operators" in result
    assert "parentheses_balanced" in result
    assert "syntactically_valid" in result


def test_apply_mathematical_transformation(security_manager):
    """Test mathematical transformation application."""
    proposition = "A IMPLIES B"
    result = security_manager._apply_mathematical_transformation(proposition)
    
    assert "valid" in result
    assert "mathematical_representation" in result
    assert "transformed_value" in result
    assert "trigonometric_value" in result
    assert result["linear_mathematical_transformation"] is True


def test_verify_consistency_with_linear_math(security_manager):
    """Test consistency verification with Linear Mathematics."""
    proposition = "A OR NOT A"
    result = security_manager._verify_consistency_with_linear_math(proposition)
    
    assert "valid" in result
    assert "consistency_metric" in result
    assert "linear_mathematical_consistency_check" is True


def test_validate_mathematical_certainty(security_manager):
    """Test mathematical certainty validation."""
    sqrt_complexity = 10.0
    result = security_manager._validate_mathematical_certainty(sqrt_complexity)
    
    assert isinstance(result, bool)


@pytest.mark.asyncio
async def test_enhanced_memory_safety_verification(security_manager):
    """Test enhanced memory safety verification."""
    code_snippet = """
    int *ptr = malloc(sizeof(int));
    *ptr = 42;
    free(ptr);
    ptr = NULL;
    """
    
    result = await security_manager.verify_enhanced_memory_safety(code_snippet)
    
    assert "memory_safety_analysis" in result
    assert "safety_properties" in result
    assert "issues_identified" in result
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert "quantum_safety_verified" in result


@pytest.mark.asyncio
async def test_enhanced_zero_state_integrity_verification(security_manager):
    """Test enhanced zero-state integrity verification."""
    system_state = {
        "state_properties": {
            "no_unauthorized_access": True,
            "no_compromised_modules": True,
            "no_backdoors_present": True
        }
    }
    
    result = await security_manager.verify_enhanced_zero_state_integrity(system_state)
    
    assert "integrity_status" in result
    assert "zero_state_properties" in result
    assert "current_state" in result
    assert "integrity_checks" in result
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert "quantum_integrity_verified" in result


@pytest.mark.asyncio
async def test_enhanced_infinite_loop_immunity_verification(security_manager):
    """Test enhanced infinite loop immunity verification."""
    algorithm = {
        "id": "test_algorithm",
        "loops": ["loop_1", "loop_2"],
        "termination_conditions": [
            {"condition": "counter > 10", "applies_to": ["loop_1"]},
            {"condition": "item_processed", "applies_to": ["loop_2"]}
        ]
    }
    
    result = await security_manager.verify_enhanced_infinite_loop_immunity(algorithm)
    
    assert "algorithm_id" in result
    assert "infinite_loop_immunity" in result
    assert "loop_analysis" in result
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert "quantum_termination_verified" in result


@pytest.mark.asyncio
async def test_perform_formal_verification_with_dual_core(security_manager):
    """Test formal verification using dual-core engine."""
    code_artifact = "test code for verification"
    
    result = await security_manager.perform_formal_verification(code_artifact)
    
    assert "verification_type" in result
    assert "linear_mathematics_applied" in result
    assert result["linear_mathematics_applied"] is True
    assert result["deterministic_verification"] is True
    assert "four_pillars_verification" in result
    assert "properties_checked" in result
    assert "property_results" in result


def test_security_profile_includes_enhanced_features(security_manager):
    """Test that security profile includes enhanced features."""
    profile = security_manager.get_security_profile()
    
    assert "zero_state_integrity_verified" in profile
    assert "memory_safety_proof_verified" in profile
    assert "logical_invariance_verified" in profile
    assert "infinite_loop_immunity_verified" in profile
    assert profile["zero_state_integrity_verified"] is True
    assert profile["memory_safety_proof_verified"] is True
    assert profile["logical_invariance_verified"] is True
    assert profile["infinite_loop_immunity_verified"] is True
    assert profile["eight_temper_levels_applied"] is True
    assert profile["mathematical_certainty_verified"] is True
    assert profile["o_sqrt_n_complexity_verified"] is True
    assert profile["deterministic_verification_active"] is True
    assert profile["linear_mathematics_engine_integrated"] is True


@pytest.mark.asyncio
async def test_token_validation_with_dual_core_verification(security_manager):
    """Test token validation with dual-core verification."""
    # Create a valid token
    secret_key = "test_secret_key"
    payload = {"sub": "test_user", "exp": time.time() + 3600}
    token = jwt.encode(payload, secret_key, algorithm="HS256")
    
    # Add the secret key to the manager
    security_manager.secret_key = secret_key
    
    # Test token validation
    is_valid = security_manager.validate_token(token)
    assert is_valid is True
    
    # Test with invalid token
    invalid_token = "invalid.token.here"
    is_valid = security_manager.validate_token(invalid_token)
    assert is_valid is False


@pytest.mark.asyncio
async def test_get_security_metrics_includes_enhanced_data(security_manager):
    """Test that security metrics include enhanced data."""
    metrics = security_manager.get_security_metrics()
    
    assert "quantum_verifications" in metrics
    assert "linear_mathematical_proofs" in metrics
    assert "dual_core_verifications" in metrics
    assert "nist_pqc_compliant" in metrics
    assert "fips_203_compliant" in metrics
    assert "fips_204_compliant" in metrics
    assert "fips_205_compliant" in metrics


if __name__ == "__main__":
    pytest.main([__file__])
