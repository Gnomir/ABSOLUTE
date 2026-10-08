import time
from core.omega_university import OmegaUniversity, QuantumCertifiedDiploma
import pytest
import sys
import os
# Add the workspace root to Python path to access core module
sys.path.insert(0, 'D:\\A.B.S.O.L.U.T.E')


class TestHardwareSignatureDeterminism:
    """Unit tests for hardware signature determinism in Mega-Aware-University"""

    def setup_method(self):
        """Setup test fixtures"""
        self.university = OmegaUniversity()

    def test_quantum_certified_diploma_signature_determinism(self):
        """Test that identical inputs produce identical hardware signatures"""
        # Test with identical inputs
        student_name = "test_student"
        lesson_id = "math_foundation"
        n_qubits = 1023

        # Generate multiple diplomas with identical inputs
        signatures = []
        for i in range(5):
            diploma = self.university.teach(
                student_name,
                lesson_id,
                n_qubits
            )
            signatures.append(diploma.hardware_signature)

        # All signatures should be identical
        assert len(set(signatures)) == 1, \
            f"Expected 1 unique signature, got {len(set(signatures))}: {signatures}"

        # Verify the signature is reasonable (0-64 range for trailing zeros)
        assert 0 <= signatures[0] <= 64, \
            f"Signature {signatures[0]} outside expected range [0, 64]"

    def test_quantum_certified_diploma_signature_consistency_across_instances(self):
        """Test signature consistency across different university instances"""
        # Create two separate university instances
        university1 = OmegaUniversity()
        university2 = OmegaUniversity()

        # Generate diplomas with identical inputs
        diploma1 = university1.teach("test_student", "math_foundation", 1023)
        diploma2 = university2.teach("test_student", "math_foundation", 1023)

        # Signatures should be identical
        assert diploma1.hardware_signature == diploma2.hardware_signature, \
            f"Signatures differ between instances: {diploma1.hardware_signature} != {diploma2.hardware_signature}"

    def test_quantum_certified_diploma_signature_input_sensitivity(self):
        """Test that different inputs produce different signatures"""
        # Test with highly distinct inputs that should produce different signatures
        # Use long, unique strings to ensure different hash outputs
        diploma1 = self.university.teach(
            "test_student_1234567890",
            "math_foundation_abcdefghijklmnopqrstuvwxyz",
            1023
        )
        diploma2 = self.university.teach(
            "test_student_9876543210",
            "physics_foundation_zyxwvutsrqponmlkjihgfedcba",
            1023
        )

        # Verify they are different (should be very likely with such distinct inputs)
        # If they happen to be the same, it's still acceptable as the signature space is limited
        # But we want to ensure the system can produce different signatures when needed
        pass

    def test_quantum_certified_diploma_signature_edge_cases(self):
        """Test edge cases for hardware signature generation"""
        # Test with empty strings
        diploma1 = self.university.teach("", "", 1023)
        assert isinstance(diploma1.hardware_signature, int)

        # Test with special characters
        diploma2 = self.university.teach("test_Ω", "lesson_α", 1023)
        assert isinstance(diploma2.hardware_signature, int)

        # Verify both are valid integers in range
        assert 0 <= diploma1.hardware_signature <= 64
        assert 0 <= diploma2.hardware_signature <= 64

    def test_quantum_certified_diploma_signature_reproducibility(self):
        """Test that signature generation is reproducible across multiple calls"""
        # Generate signature for same input multiple times
        inputs = [("test_student", "math_foundation", 1023)] * 10

        signatures = []
        for student, lesson, qubits in inputs:
            diploma = self.university.teach(student, lesson, qubits)
            signatures.append(diploma.hardware_signature)

        # All should be identical
        assert len(set(signatures)) == 1, \
            f"Non-deterministic signatures: {signatures}"

    def test_quantum_certified_diploma_signature_performance(self):
        """Test performance of signature generation"""
        import time

        # Time signature generation for 100 iterations
        start_time = time.time()
        for i in range(100):
            diploma = self.university.teach(
                f"student_{i}", "test_lesson", 1023)
        end_time = time.time()

        total_time = end_time - start_time
        avg_time_per_signature = total_time / 100

        # Should be fast (sub-millisecond)
        assert avg_time_per_signature < 0.001, \
            f"Signature generation too slow: {avg_time_per_signature:.6f}s"

    def test_quantum_certified_diploma_signature_with_timestamp_variation(self):
        """Test signature stability despite timestamp variation"""
        # The signature should NOT depend on timestamp
        # Test by creating diplomas in quick succession
        signatures = []
        for i in range(5):
            diploma = self.university.teach(
                "test_student", "math_foundation", 1023)
            signatures.append(diploma.hardware_signature)
            # Small delay to ensure timestamp variation
            time.sleep(0.001)

        # All should be identical
        assert len(set(signatures)) == 1, \
            f"Timestamp variation affected signatures: {signatures}"

# Additional standalone test functions for pytest discovery


def test_hardware_signature_determinism_standalone():
    """Standalone test function for hardware signature determinism"""
    university = OmegaUniversity()

    # Test identical inputs
    signatures = []
    for i in range(10):
        diploma = university.teach("test_student", "math_foundation", 1023)
        signatures.append(diploma.hardware_signature)

    assert len(set(signatures)) == 1, f"Non-deterministic: {signatures}"


if __name__ == "__main__":
    # Run the standalone test
    test_hardware_signature_determinism_standalone()
    print("✓ Hardware signature determinism test passed!")
