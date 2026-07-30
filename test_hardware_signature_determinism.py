from core.omega_university import OmegaUniversity
import time

# Test hardware signature determinism with identical inputs
def test_hardware_signature_determinism():
    print("=== HARDWARE SIGNATURE DETERMINISM TEST (IDENTICAL INPUTS) ===")
    
    # Initialize university
    university = OmegaUniversity()
    
    # Test with identical inputs (same student, same lesson, same qubits)
    student_name = "test_student"
    lesson_id = "math_foundation"
    n_qubits = 1023
    
    print(f"Testing with identical inputs:")
    print(f"  Student: {student_name}")
    print(f"  Lesson: {lesson_id}")
    print(f"  Qubits: {n_qubits}")
    
    signatures = []
    for i in range(10):
        try:
            diploma = university.teach(student_name, lesson_id, n_qubits)
            signatures.append(diploma.hardware_signature)
            print(f"  Run {i+1}: signature={diploma.hardware_signature}")
        except Exception as e:
            print(f"  Run {i+1}: ERROR - {e}")
    
    # Check uniqueness
    unique_signatures = set(signatures)
    is_deterministic = len(unique_signatures) == 1
    
    print(f"\nResults:")
    print(f"  Total runs: {len(signatures)}")
    print(f"  Unique signatures: {len(unique_signatures)}")
    print(f"  Deterministic: {is_deterministic}")
    
    if is_deterministic:
        print(f"  ✓ All signatures identical: {list(unique_signatures)[0]}")
    else:
        print(f"  ✗ Signatures vary: {list(unique_signatures)}")
    
    return is_deterministic

if __name__ == "__main__":
    print("Starting hardware signature determinism verification...\n")
    
    result = test_hardware_signature_determinism()
    
    print(f"\n=== FINAL RESULT ===")
    print(f"Hardware Signature Determinism: {'PASS' if result else 'FAIL'}")
    
    if result:
        print("✓ Hardware signature generation is deterministic!")
    else:
        print("✗ Hardware signature generation is non-deterministic - please review implementation")
