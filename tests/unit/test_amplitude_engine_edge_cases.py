"""
Edge case tests for Amplitude Engine.
Tests boundary conditions and error handling.
"""

import pytest


class TestAmplitudeEngineEdgeCases:
    """Edge cases for AmplitudeEngine."""

    def test_import(self):
        """Test that amplitude_engine can be imported."""
        from core.amplitude_engine import AmplitudeEngine
        assert AmplitudeEngine is not None

    def test_instantiation(self):
        """Test basic instantiation."""
        from core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine()
        assert engine is not None

    def test_zero_qubits_raises(self):
        """Test that zero qubits raises ValueError (N must be >= 1)."""
        from core.amplitude_engine import AmplitudeEngine
        with pytest.raises(ValueError, match="qubit_count must be >= 1"):
            AmplitudeEngine(qubit_count=0)

    def test_negative_qubits_raises(self):
        """Test that negative qubits raises ValueError (N must be >= 1)."""
        from core.amplitude_engine import AmplitudeEngine
        with pytest.raises(ValueError, match="qubit_count must be >= 1"):
            AmplitudeEngine(qubit_count=-1)

    def test_large_qubits(self):
        """Test with large number of qubits."""
        from core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine(qubit_count=1000)
        result = engine.run()
        assert result is not None

    def test_verify_determinism(self):
        """Test verify_determinism returns consistent results."""
        from core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine(qubit_count=100)
        result = engine.verify_determinism(runs=5)
        assert result["is_deterministic"] is True
        assert result["variance"] == 0.0
        assert len(result["results"]) == 5

    def test_determinism(self):
        """Test that engine is deterministic."""
        from core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine()
        result1 = engine.run()
        result2 = engine.run()
        assert result1 == result2


class TestAmplitudeEngineGradients:
    """Edge cases for gradient computation."""

    def test_zero_epsilon_gradient(self):
        """Test gradient at epsilon = 0."""
        from core.amplitude_engine import AmplitudeEngine
        grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(
            n=10, eps=0.0, p_fail=0.5
        )
        assert grad_eps == 0.0

    def test_small_epsilon_gradient(self):
        """Test gradient at small epsilon."""
        from core.amplitude_engine import AmplitudeEngine
        grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(
            n=10, eps=1e-8, p_fail=0.5
        )
        assert not (grad_eps != grad_eps)  # Check for NaN

    def test_large_epsilon_gradient(self):
        """Test gradient at large epsilon."""
        from core.amplitude_engine import AmplitudeEngine
        grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(
            n=10, eps=0.5, p_fail=0.5
        )
        assert not (grad_eps != grad_eps)  # Check for NaN

    def test_zero_n_gradient(self):
        """Test gradient at n = 0."""
        from core.amplitude_engine import AmplitudeEngine
        grad_eps, grad_n = AmplitudeEngine.get_analytical_gradients(
            n=0, eps=0.1, p_fail=0.5
        )
        assert not (grad_eps != grad_eps)  # Check for NaN
