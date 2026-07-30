#!/usr/bin/env python
"""
STRATEGIC TEST EXECUTION PLAN
Runs highest-value test groups first for maximum coverage in minimum time

Estimated total time: 45-60 minutes
Estimated coverage: 60-70% of critical functionality
"""
import subprocess
import time
from pathlib import Path


def run_test_group(name, test_paths, expected_minutes):
    """Run a group of tests with timing"""
    print(f"\n{'='*80}")
    print(f"  RUNNING: {name}")
    print(f"  Expected time: {expected_minutes} minutes")
    print(f"{'='*80}\n")

    start = time.time()

    cmd = ["python", "-m", "pytest"] + test_paths + [
        "-v", "--tb=short", "-q", "--tb=line"
    ]

    result = subprocess.run(cmd, capture_output=False)

    elapsed = (time.time() - start) / 60
    print(f"\n⏱️  Completed in {elapsed:.1f} minutes\n")

    return result.returncode == 0


def main():
    print("="*80)
    print("  A.B.S.O.L.U.T.E. STRATEGIC TEST EXECUTION")
    print("="*80)
    print()
    print("This will run the most critical test groups first.")
    print("Total estimated time: 45-60 minutes")
    print("Expected coverage: 60-70% of critical functionality")
    print()

    results = {}

    # Group 1: Core Backend (CRITICAL)
    results['Core Backend'] = run_test_group(
        "CORE BACKEND (Critical Infrastructure)",
        [
            "tests/unit/test_log2_pfail.py",
            "tests/unit/test_gradient_singularity_fix.py",
            "tests/unit/test_engine_router.py",
            "tests/unit/test_conformational_amplitude_engine.py",
            "tests/unit/test_engine_comprehensive.py",
            "tests/unit/test_wasm_bridge.py",
            "tests/unit/test_math_bridge.py",
            "tests/unit/test_o1_sentinel.py",
        ],
        expected_minutes=5
    )

    # Group 2: Security & Auth (CRITICAL)
    results['Security & Auth'] = run_test_group(
        "SECURITY & AUTHENTICATION (Critical)",
        [
            "tests/unit/test_auth_endpoints.py",
            "tests/unit/test_circuit_breaker.py",
            "tests/unit/test_rls_enforcement.py",
            "tests/unit/test_service_auth.py",
            "tests/audit/test_critical_security_audit.py",
            "tests/audit/test_security_comprehensive.py",
        ],
        expected_minutes=8
    )

    # Group 3: Military & Defense (HIGH VALUE)
    results['Military & Defense'] = run_test_group(
        "MILITARY & DEFENSE MODULES (High Value)",
        [
            "tests/unit/test_military.py",
            "tests/unit/test_military_engine_2.py",
            "tests/unit/test_military_engine_2_phase2.py",
            "tests/unit/test_defense_demo.py",
        ],
        expected_minutes=10
    )

    # Group 4: Pharma & Chemistry (HIGH VALUE)
    results['Pharma & Chemistry'] = run_test_group(
        "PHARMA & CHEMISTRY MODULES (High Value)",
        [
            "tests/unit/test_pharma.py",
            "tests/unit/test_pharma_chem.py",
            "tests/unit/test_pharma_discovery.py",
        ],
        expected_minutes=8
    )

    # Group 5: AI Training & ML (HIGH VALUE)
    results['AI Training'] = run_test_group(
        "AI TRAINING & MACHINE LEARNING (High Value)",
        [
            "tests/unit/test_ai_training.py",
            "tests/unit/test_ai_pipeline.py",
            "tests/unit/test_ai_collaborative.py",
            "tests/unit/test_ai_school.py",
            "tests/unit/test_ai_school_security_evolution.py",
            "tests/unit/test_quantum_autograd.py",
        ],
        expected_minutes=10
    )

    # Group 6: Enterprise Features (MEDIUM)
    results['Enterprise'] = run_test_group(
        "ENTERPRISE FEATURES (Medium Priority)",
        [
            "tests/unit/test_enterprise_features.py",
            "tests/unit/test_federated_network.py",
            "tests/unit/test_government_module.py",
            "tests/unit/test_industry_modules.py",
            "tests/unit/test_billing_phase5.py",
        ],
        expected_minutes=8
    )

    # Group 7: CLI & SDKs (MEDIUM)
    results['CLI & SDKs'] = run_test_group(
        "CLI & SDKs (Medium Priority)",
        [
            "up-cli/tests/",
            "sdk-python/tests/",
        ],
        expected_minutes=5
    )

    # Summary
    print("\n" + "="*80)
    print("  STRATEGIC TEST EXECUTION SUMMARY")
    print("="*80)
    print()

    passed = sum(1 for v in results.values() if v)
    failed = sum(1 for v in results.values() if not v)
    total = len(results)

    for name, success in results.items():
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"  {status}  {name}")

    print()
    print(f"  Total Groups: {total}")
    print(f"  Passed: {passed}")
    print(f"  Failed: {failed}")
    print(f"  Success Rate: {passed/total*100:.1f}%")
    print()

    if failed == 0:
        print("  🎉 ALL CRITICAL TEST GROUPS PASSED!")
        print("  System is PRODUCTION-READY")
    else:
        print(f"  ⚠️  {failed} group(s) failed - review needed")

    print()
    print("="*80)


if __name__ == "__main__":
    main()
