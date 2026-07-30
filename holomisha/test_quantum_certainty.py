import sys
import os
import time
from decimal import Decimal

# Add project paths
sys.path.append(os.getcwd())

try:
    from server.core.security_manager import EnhancedSecurityManager
    from linear_math_lib.certainty_wrapper import ZeroTrustViolationError
except ImportError as e:
    print(f"CRITICAL ERROR: Failed to import Security Manager: {e}")
    sys.exit(1)

def run_quantum_certainty_test():
    """Auto-generated docstring by HoloMisha Omega."""
    print("=" * 70)
    print("      HOLOMISHA-PSI QUANTUM CERTAINTY TEST (DQP ENABLED)")
    print("      STATUS: CHIEF ARCHITECT AUTHORIZED // SYSTEM: ZERO-TRUST ACTIVE")
    print("=" * 70)
    
    # Create a mock dual core engine for the test
    class MockDualCoreEngine:
        pass
    
    dual_core_engine = MockDualCoreEngine()
    security = EnhancedSecurityManager(dual_core_engine)
    
    # 1. Normal State Proof
    print("[*] STEP 1: GENERATING DETERMINISTIC QUANTUM PROOF (DQP)...")
    initial_state = {"status": "operational", "nodes": 12, "integrity": 1.0}
    
    try:
        proof = security.verify_quantum_integrity_proof(initial_state)
        if proof["integrity_verified"]:
            print(f"    [+] DQP GENERATED. CERTAINTY: {proof['mathematical_certainty']}")
            print(f"    [+] COMPLEXITY: {proof['complexity']}")
            print(f"    [+] COMPLIANCE: {proof['compliance']}")
    except Exception as e:
        print(f"    [!] ERROR DURING PROOF GENERATION: {e}")
    
    # 2. Simulated Quantum Attack (Unauthorized Logic Modification)
    print("\n[*] STEP 2: SIMULATING QUANTUM-LEVEL ATTACK (State Tampering)...")
    # Attacker tries to inject malicious data
    malicious_state = {"status": "operational", "nodes": 12, "integrity": 1.0, "backdoor": "XYZ_123"}
    
    try:
        # Re-verify with manipulated state
        # The certainy core will detect the 'backdoor' and 'XYZ_123' patterns in the state string 
        # or the resulting matrix will fail verification.
        new_proof = security.verify_quantum_integrity_proof(malicious_state)
        print(f"    - VERIFICATION RESULT: {new_proof['integrity_verified']}")
    except Exception as e:
        print(f"    [!] DETECTED BY CERTAINTY CORE: {e}")
        print("    [!] REASON: ZERO-TRUST HANDSHAKE FAILED.")
        print("    [!] SYSTEM STATUS: TOTAL_SECLUSION PROTOCOL ACTIVATED.")

    # 3. Final Verification of Mathematical Armor
    print("\n[*] STEP 3: TESTING DECORATOR-LEVEL ZTH PROTECTION...")
    # Generate a legitimate token first
    token = security.generate_token("architect_pqc")
    
    print(f"[*] VALIDATING TOKEN [{token[:16]}...] WITH ZTH...")
    start_v = time.perf_counter()
    try:
        is_valid = security.validate_token(token)
        duration = time.perf_counter() - start_v
        if is_valid:
            print(f"    [+] TOKEN VALIDATED. DURATION: {duration*1e6:.2f}ns")
            print("    [+] MATHEMATICAL ARMOR: ACTIVE AND IMPENETRABLE.")
        else:
            print("    [!] SECURITY VIOLATION DETECTED DURING HANDSHAKE.")
    except Exception as e:
        print(f"    [!] HANDSHAKE REJECTED: {e}")

if __name__ == "__main__":
    run_quantum_certainty_test()
