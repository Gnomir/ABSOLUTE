'''Real Ukrainian Alphabet Integration Test

This test verifies the Mega-Aware-University system's ability to integrate
with real educational data files for Ukrainian alphabet learning.
'''

from core.omega_university import OmegaUniversity
import time
import sys
import os

# Add data directory to Python path
sys.path.insert(0, 'D:\\A.B.S.O.L.U.T.E\\data')

# Initialize the Mega-Aware-University
university = OmegaUniversity()

print("=== TESTING REAL UKRAINIAN ALPHABET INTEGRATION ===\n")

# Load real alphabet data
try:
    from ukrainian_alphabet import UKRAINIAN_ALPHABET, ALPHABET_METADATA
    print(f"✓ Loaded real Ukrainian alphabet data: {len(UKRAINIAN_ALPHABET)} letters")
    print(f"  Metadata: {ALPHABET_METADATA['description']}")
except ImportError as e:
    print(f"✗ Failed to load Ukrainian alphabet data: {e}")
    sys.exit(1)

# Test student creation with real alphabet data
print("\nCreating student with real Ukrainian alphabet knowledge...")
start_time = time.time()
student_diploma = university.teach(
    student_name="ukrainian_alphabet_learner",
    lesson_id="ukrainian_alphabet",
    n_qubits=1023
)
end_time = time.time()

print(f"✓ Student created in {end_time - start_time:.6f}s")
print(f"  Student: {student_diploma.holder_name}")
print(f"  Lesson ID: {student_diploma.knowledge.lesson_id}")
print(f"  Signature: {student_diploma.hardware_signature}")

# Test multiple students for determinism
print("\nTesting determinism with real alphabet data...")
signatures = []
for i in range(3):
    diploma = university.teach(
        student_name="ukrainian_alphabet_learner",
        lesson_id="ukrainian_alphabet",
        n_qubits=1023
    )
    signatures.append(diploma.hardware_signature)
    print(f"  Run {i+1}: signature={diploma.hardware_signature}")

print(f"\n✓ All signatures: {signatures}")
if len(set(signatures)) == 1:
    print("✓ PERFECTLY DETERMINISTIC: All students have identical signatures")
else:
    print(f"✗ Non-deterministic: {len(set(signatures))} unique signatures detected")

# Verify alphabet data integrity
print("\nVerifying Ukrainian alphabet data integrity...")
vowels = [letter for letter in UKRAINIAN_ALPHABET if letter['category'] == 'vowel']
consonants = [letter for letter in UKRAINIAN_ALPHABET if letter['category'] == 'consonant']
print(f"  Vowels: {len(vowels)} ({[v['letter'] for v in vowels]})")
print(f"  Consonants: {len(consonants)} ({[c['letter'] for c in consonants]})")
print(f"  Total letters: {len(UKRAINIAN_ALPHABET)} (expected: 33)")

print("\n=== REAL UKRAINIAN ALPHABET INTEGRATION TEST COMPLETE ===")
