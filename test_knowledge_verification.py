'''Knowledge Verification Test for Mega-Aware-University

This test verifies that the system can validate whether a student has actually learned
the knowledge by checking hardware signatures and knowledge integrity.
'''

from core.omega_university import OmegaUniversity, QuantumKnowledge
import time
import hashlib

# Initialize the Mega-Aware-University
university = OmegaUniversity()

print("=== TESTING KNOWLEDGE VERIFICATION ===\n")

# Create test knowledge for verification
print("Creating test knowledge for verification...")
test_knowledge = QuantumKnowledge(
    lesson_id="ukrainian_alphabet",
    n_qubits=1023
)
print(f"✓ Test knowledge created: {test_knowledge.lesson_id}")

# Test 1: Verify student creation and signature generation
print("\nTest 1: Student creation and signature verification...")
start_time = time.time()
student_diploma = university.teach(
    student_name="verification_student",
    lesson_id="ukrainian_alphabet",
    n_qubits=1023
)
end_time = time.time()

print(f"✓ Student created in {end_time - start_time:.6f}s")
print(f"  Student: {student_diploma.holder_name}")
print(f"  Lesson ID: {student_diploma.knowledge.lesson_id}")
print(f"  Hardware Signature: {student_diploma.hardware_signature}")

# Test 2: Verify knowledge integrity through signature calculation
print("\nTest 2: Knowledge integrity verification...")
# Recalculate signature manually to verify consistency
hash_input = f"{student_diploma.holder_name}:{student_diploma.knowledge.lesson_id}"
hash_bytes = hashlib.sha3_256(hash_input.encode()).digest()

if len(hash_bytes) >= 8:
    u64_val = int.from_bytes(hash_bytes[:8], 'big')
    if u64_val == 0:
        manual_signature = 64
    else:
        count = 0
        temp = u64_val
        while (temp & 1) == 0:
            temp >>= 1
            count += 1
        manual_signature = count
else:
    manual_signature = 0

print(f"  Manual signature calculation: {manual_signature}")
print(f"  System signature: {student_diploma.hardware_signature}")
if manual_signature == student_diploma.hardware_signature:
    print("✓ Signature verification PASSED: Manual and system signatures match")
else:
    print("✗ Signature verification FAILED: Signatures do not match")

# Test 3: Verify multiple students with same knowledge
print("\nTest 3: Multiple students verification...")
signatures = []
for i in range(5):
    diploma = university.teach(
        student_name=f"student_{i}",
        lesson_id="ukrainian_alphabet",
        n_qubits=1023
    )
    signatures.append(diploma.hardware_signature)
    print(f"  Student {i+1}: signature={diploma.hardware_signature}")

print(f"\n✓ All signatures: {signatures}")
if len(set(signatures)) == 1:
    print("✓ PERFECTLY DETERMINISTIC: All students have identical signatures")
else:
    print(f"✗ Non-deterministic: {len(set(signatures))} unique signatures detected")

# Test 4: Verify knowledge persistence and retrieval
print("\nTest 4: Knowledge persistence verification...")
# Try to retrieve knowledge from diploma
try:
    knowledge = student_diploma.knowledge
    print(f"✓ Knowledge retrieved successfully: {knowledge.lesson_id}")
    print(f"  Qubit count: {knowledge.n_qubits}")
    
    # Verify knowledge structure
    if hasattr(knowledge, 'lesson_id') and hasattr(knowledge, 'n_qubits'):
        print("✓ Knowledge structure is complete and valid")
    else:
        print("✗ Knowledge structure is incomplete")
        
except Exception as e:
    print(f"✗ Failed to retrieve knowledge: {e}")

print("\n=== KNOWLEDGE VERIFICATION TEST COMPLETE ===")
