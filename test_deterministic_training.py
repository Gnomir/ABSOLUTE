from core.omega_university import OmegaUniversity
import time

# Initialize the Mega-Aware-University
university = OmegaUniversity()

print("=== TESTING DETERMINISTIC TRAINING ===\n")

# Test deterministic training with identical inputs
print("Test: Identical students learning same lesson...")
student_name = 'test_student'
lesson_id = 'math_foundation'
qubits = 1023

signatures = []
for i in range(5):
    diploma = university.teach(student_name, lesson_id, qubits)
    signatures.append(diploma.hardware_signature)
    print(f"  Run {i+1}: signature={diploma.hardware_signature}")

print(f"\n✓ All signatures: {signatures}")
if len(set(signatures)) == 1:
    print("✓ PERFECTLY DETERMINISTIC: All runs produced identical signatures")
else:
    print(f"✗ Non-deterministic: {len(set(signatures))} unique signatures detected")

print("\n=== DETERMINISTIC TRAINING TEST COMPLETE ===")
