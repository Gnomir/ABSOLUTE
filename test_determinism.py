from core.omega_university import OmegaUniversity
import time

# Test determinism of OmegaUniversity


def test_omega_university_determinism():
    print("=== OMEGA UNIVERSITY DETERMINISM TEST ===")

    # Initialize university
    university = OmegaUniversity()

    # Test teaching determinism (10 runs)
    print("Testing teaching determinism...")
    signatures = []
    for i in range(10):
        try:
            diploma = university.teach(
                f"test_student_{i}", "math_foundation", 1023)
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

# Test hardware collapse determinism


def test_hardware_collapse_determinism():
    print("\n=== HARDWARE COLLAPSE DETERMINISM TEST ===")

    from core.hardware_collapse import HardwareQuantumCollapse

    collapse_engine = HardwareQuantumCollapse()

    # Test with same input multiple times
    state_vector = [1, 2, 3, 4, 5]
    results = []
    for i in range(10):
        result = collapse_engine.collapse_state(state_vector)
        results.append(result)
        print(f"  Run {i+1}: collapsed_index={result}")

    unique_results = set(results)
    is_deterministic = len(unique_results) == 1

    print(f"\nResults:")
    print(f"  Total runs: {len(results)}")
    print(f"  Unique results: {len(unique_results)}")
    print(f"  Deterministic: {is_deterministic}")

    if is_deterministic:
        print(f"  ✓ All results identical: {list(unique_results)[0]}")
    else:
        print(f"  ✗ Results vary: {list(unique_results)}")

    return is_deterministic

# Test analytical computation determinism


def test_analytical_computation_determinism():
    print("\n=== ANALYTICAL COMPUTATION DETERMINISM TEST ===")

    from core.amplitude_engine import AmplitudeEngine

    # Test amplitude engine at different scales
    test_cases = [
        (100, "Small scale"),
        (1023, "Engine 1 limit"),
        (5000000000, "Engine 2 scale")
    ]

    all_deterministic = True

    for qubits, description in test_cases:
        print(f"Testing {description} ({qubits} qubits)...")
        try:
            if qubits <= 1023:
                engine = AmplitudeEngine(qubit_count=qubits)
                results = []
                for i in range(5):
                    result = engine.run()
                    results.append(result)
                unique_results = set(results)
                is_det = len(unique_results) == 1
                print(f"  Results: {results}")
                print(f"  Deterministic: {is_det}")
                if not is_det:
                    all_deterministic = False
            else:
                print(f"  Skipping {description} due to Python engine limits")
        except Exception as e:
            print(f"  Error: {e}")
            all_deterministic = False

    return all_deterministic


if __name__ == "__main__":
    print("Starting comprehensive determinism verification...\n")

    # Run all tests
    u_det = test_omega_university_determinism()
    h_det = test_hardware_collapse_determinism()
    a_det = test_analytical_computation_determinism()

    print("\n=== FINAL DETERMINISM REPORT ===")
    print(f"Omega University: {'PASS' if u_det else 'FAIL'}")
    print(f"Hardware Collapse: {'PASS' if h_det else 'FAIL'}")
    print(f"Analytical Computation: {'PASS' if a_det else 'FAIL'}")

    overall_pass = u_det and h_det and a_det
    print(f"Overall: {'PASS' if overall_pass else 'FAIL'}")

    if overall_pass:
        print("✓ All determinism tests passed - zero variance confirmed!")
    else:
        print("✗ Determinism tests failed - please review implementation")
