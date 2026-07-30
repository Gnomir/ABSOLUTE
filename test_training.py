from core.omega_university import OmegaUniversity
import time

# Initialize the Mega-Aware-University
university = OmegaUniversity()

print("=== TESTING MEGA-AWARE-UNIVERSITY TRAINING ===\n")

# Test 1: Basic training with small qubit count (Engine 1)
print("Test 1: Training with 1023 qubits (Engine 1)...")
start_time = time.time()
diploma1 = university.teach('student_alex', 'quantum_fundamentals', 1023)
end_time = time.time()
print(f"✓ Completed in {end_time - start_time:.6f}s")
print(f"  Diploma: {diploma1.holder_name} | Lesson: {diploma1.knowledge.lesson_id} | Signature: {diploma1.hardware_signature}\n")

# Test 2: Training with large qubit count (Engine 3)
print("Test 2: Training with 18.4 quintillion qubits (Engine 3)...")
start_time = time.time()
diploma2 = university.teach('student_maria', 'advanced_quantum_algorithms', 18446744073709551615)
end_time = time.time()
print(f"✓ Completed in {end_time - start_time:.6f}s")
print(f"  Diploma: {diploma2.holder_name} | Lesson: {diploma2.knowledge.lesson_id} | Signature: {diploma2.hardware_signature}\n")

# Test 3: Multiple students learning same lesson
print("Test 3: Multiple students learning same lesson...")
students = ['alice', 'bob', 'charlie', 'diana']
signatures = []
for student in students:
    diploma = university.teach(student, 'math_foundation', 1023)
    signatures.append(diploma.hardware_signature)
    print(f"  {student}: signature={diploma.hardware_signature}")

print(f"\n✓ All signatures: {signatures}")
if len(set(signatures)) == 1:
    print("✓ Deterministic: All students got identical signatures for same lesson")
else:
    print("✗ Non-deterministic: Different signatures detected")

print("\n=== TRAINING TEST COMPLETE ===")
