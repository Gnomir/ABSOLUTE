from core.omega_university import OmegaUniversity, QuantumKnowledge
import time

# Initialize the Mega-Aware-University
university = OmegaUniversity()

print("=== TESTING ALPHABET STUDENT CREATION ===\n")

# Create alphabet knowledge
print("Creating alphabet knowledge...")
alphabet_knowledge = QuantumKnowledge(
    lesson_id="ukrainian_alphabet",
    n_qubits=1023
)
print(f"✓ Alphabet knowledge created: {alphabet_knowledge.lesson_id}")

# Test student creation with alphabet knowledge
print("\nCreating student with alphabet knowledge...")
start_time = time.time()
student_diploma = university.teach(
    student_name="alphabet_learner",
    lesson_id="ukrainian_alphabet",
    n_qubits=1023
)
end_time = time.time()

print(f"✓ Student created in {end_time - start_time:.6f}s")
print(f"  Student: {student_diploma.holder_name}")
print(f"  Lesson ID: {student_diploma.knowledge.lesson_id}")
print(f"  Signature: {student_diploma.hardware_signature}")

# Test multiple alphabet students for determinism
print("\nTesting determinism with multiple alphabet students...")
signatures = []
for i in range(3):
    diploma = university.teach(
        student_name="alphabet_learner",
        lesson_id="ukrainian_alphabet",
        n_qubits=1023
    )
    signatures.append(diploma.hardware_signature)
    print(f"  Run {i+1}: signature={diploma.hardware_signature}")

print(f"\n✓ All signatures: {signatures}")
if len(set(signatures)) == 1:
    print("✓ PERFECTLY DETERMINISTIC: All alphabet students have identical signatures")
else:
    print(
        f"✗ Non-deterministic: {len(set(signatures))} unique signatures detected")

print("\n=== ALPHABET STUDENT TEST COMPLETE ===")
