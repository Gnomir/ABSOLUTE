"""
Test to verify if LICENSE_LIMITS duplication is a REAL issue or just outdated docs.

This test checks if different modules actually use DIFFERENT license limits,
which would be a security vulnerability, or if they just have local copies
that happen to be identical (documentation issue only).
"""
import pytest


def test_license_limits_actual_values():
    """Check actual values of LICENSE_LIMITS across all modules."""

    # Import from all locations
    from kernel.types import LICENSE_LIMITS as KERNEL_LIMITS
    from kernel.types import LICENSE_QUBIT_LIMITS as KERNEL_QUBIT_LIMITS

    # Try to import from optimize.py (may not exist if already fixed)
    try:
        from api.routes.optimize import LICENSE_QUBIT_LIMITS as OPTIMIZE_LIMITS
        has_optimize = True
    except ImportError:
        has_optimize = False
        OPTIMIZE_LIMITS = None

    # Try to import from batch.py (may not exist if already fixed)
    try:
        from api.routes.batch import LICENSE_QUBIT_LIMITS as BATCH_LIMITS
        has_batch = True
    except ImportError:
        has_batch = False
        BATCH_LIMITS = None

    # Try to import from _engine_shared.py
    try:
        from api.routes._engine_shared import DOMAIN_LICENSE_LIMITS as ENGINE_SHARED_LIMITS
        has_engine_shared = True
    except ImportError:
        has_engine_shared = False
        ENGINE_SHARED_LIMITS = None

    # Print all values for manual inspection
    print("\n" + "="*80)
    print("LICENSE_LIMITS VERIFICATION TEST")
    print("="*80)

    print(f"\n1. kernel/types.py - LICENSE_LIMITS:")
    print(f"   {KERNEL_LIMITS}")

    print(f"\n2. kernel/types.py - LICENSE_QUBIT_LIMITS:")
    print(f"   {KERNEL_QUBIT_LIMITS}")

    if has_optimize:
        print(f"\n3. api/routes/optimize.py - LICENSE_QUBIT_LIMITS:")
        print(f"   {OPTIMIZE_LIMITS}")

        # Check if values are IDENTICAL
        if OPTIMIZE_LIMITS == KERNEL_LIMITS:
            print(f"   ✅ IDENTICAL to kernel/types.py (no security risk)")
        else:
            print(f"   🔴 DIFFERENT from kernel/types.py (SECURITY RISK!)")
            print(f"   Differences:")
            for key in set(list(OPTIMIZE_LIMITS.keys()) + list(KERNEL_LIMITS.keys())):
                opt_val = OPTIMIZE_LIMITS.get(key, "MISSING")
                kern_val = KERNEL_LIMITS.get(key, "MISSING")
                if opt_val != kern_val:
                    print(
                        f"     - {key}: optimize={opt_val}, kernel={kern_val}")
    else:
        print(f"\n3. api/routes/optimize.py - Does NOT define LICENSE_QUBIT_LIMITS")
        print(f"   ✅ Already imports from kernel/types.py (FIXED)")

    if has_batch:
        print(f"\n4. api/routes/batch.py - LICENSE_QUBIT_LIMITS:")
        print(f"   {BATCH_LIMITS}")

        if BATCH_LIMITS == KERNEL_LIMITS:
            print(f"   ✅ IDENTICAL to kernel/types.py (no security risk)")
        else:
            print(f"   🔴 DIFFERENT from kernel/types.py (SECURITY RISK!)")
            print(f"   Differences:")
            for key in set(list(BATCH_LIMITS.keys()) + list(KERNEL_LIMITS.keys())):
                batch_val = BATCH_LIMITS.get(key, "MISSING")
                kern_val = KERNEL_LIMITS.get(key, "MISSING")
                if batch_val != kern_val:
                    print(
                        f"     - {key}: batch={batch_val}, kernel={kern_val}")
    else:
        print(f"\n4. api/routes/batch.py - Does NOT define LICENSE_QUBIT_LIMITS")
        print(f"   ✅ Already imports from kernel/types.py (FIXED)")

    if has_engine_shared:
        print(f"\n5. api/routes/_engine_shared.py - DOMAIN_LICENSE_LIMITS:")
        print(f"   {ENGINE_SHARED_LIMITS}")

        if ENGINE_SHARED_LIMITS == KERNEL_LIMITS:
            print(f"   ✅ IDENTICAL to kernel/types.py (no security risk)")
        else:
            print(f"   ⚠️  DIFFERENT (may be intentional for domain-specific APIs)")
    else:
        print(f"\n5. api/routes/_engine_shared.py - Does NOT define limits")
        print(f"   ✅ Already imports from kernel/types.py (FIXED)")

    print("\n" + "="*80)

    # VERDICT
    print("\nVERDICT:")

    issues_found = []

    if has_optimize and OPTIMIZE_LIMITS != KERNEL_LIMITS:
        issues_found.append("optimize.py has DIFFERENT values - SECURITY RISK")

    if has_batch and BATCH_LIMITS != KERNEL_LIMITS:
        issues_found.append("batch.py has DIFFERENT values - SECURITY RISK")

    if not issues_found:
        if has_optimize or has_batch:
            print("✅ All LICENSE_LIMITS are IDENTICAL - No security risk")
            print("   Issue is DOCUMENTATION ONLY (code duplication, but same values)")
            print("   Recommendation: Refactor for DRY, but NOT a security vulnerability")
        else:
            print("✅ All modules import from kernel/types.py - ALREADY FIXED")
            print("   No issue exists")
    else:
        print("🔴 REAL SECURITY ISSUES FOUND:")
        for issue in issues_found:
            print(f"   - {issue}")

    print("="*80 + "\n")

    # Assert for CI/CD
    if has_optimize:
        assert OPTIMIZE_LIMITS == KERNEL_LIMITS, \
            f"optimize.py LICENSE_LIMITS differs from kernel/types.py!"

    if has_batch:
        assert BATCH_LIMITS == KERNEL_LIMITS, \
            f"batch.py LICENSE_LIMITS differs from kernel/types.py!"


def test_license_limits_usage_in_code():
    """Test if endpoints actually enforce different limits in practice."""

    # This test simulates what happens if a request goes through different endpoints
    # with the same license tier

    from kernel.types import LICENSE_LIMITS

    # Simulate enforcement logic from different files
    def check_limit_optimize(tier: str, qubits: int) -> bool:
        """Simulate optimize.py limit check."""
        try:
            from api.routes.optimize import LICENSE_QUBIT_LIMITS as LIMITS
        except ImportError:
            LIMITS = LICENSE_LIMITS

        limit = LIMITS.get(tier, 1_023)
        return qubits <= limit

    def check_limit_batch(tier: str, qubits: int) -> bool:
        """Simulate batch.py limit check."""
        try:
            from api.routes.batch import LICENSE_QUBIT_LIMITS as LIMITS
        except ImportError:
            LIMITS = LICENSE_LIMITS

        limit = LIMITS.get(tier, 1_023)
        return qubits <= limit

    # Test with various tiers and qubit counts
    test_cases = [
        ("starter", 15_000, True),    # Should pass (limit is 20K)
        ("starter", 25_000, False),   # Should fail (limit is 20K)
        ("professional", 150_000, True),  # Should pass (limit is 200K)
        ("professional", 250_000, False),  # Should fail (limit is 200K)
    ]

    print("\n" + "="*80)
    print("LICENSE ENFORCEMENT CONSISTENCY TEST")
    print("="*80)

    all_consistent = True

    for tier, qubits, expected in test_cases:
        optimize_result = check_limit_optimize(tier, qubits)
        batch_result = check_limit_batch(tier, qubits)

        consistent = (optimize_result == batch_result == expected)

        status = "✅" if consistent else "🔴"
        print(
            f"\n{status} Tier: {tier:15s} | Qubits: {qubits:>10,} | Expected: {expected}")
        print(f"   optimize.py: {optimize_result} | batch.py: {batch_result}")

        if not consistent:
            all_consistent = False
            print(f"   🔴 INCONSISTENT ENFORCEMENT - SECURITY RISK!")

    print("\n" + "="*80)

    if all_consistent:
        print("✅ All endpoints enforce limits CONSISTENTLY - No security risk")
    else:
        print("🔴 INCONSISTENT ENFORCEMENT - REAL SECURITY VULNERABILITY!")

    print("="*80 + "\n")

    assert all_consistent, "License limits are enforced inconsistently across endpoints!"


if __name__ == "__main__":
    # Run tests manually
    print("Running LICENSE_LIMITS verification tests...\n")

    try:
        test_license_limits_actual_values()
        print("\n✅ Test 1 PASSED\n")
    except AssertionError as e:
        print(f"\n🔴 Test 1 FAILED: {e}\n")

    try:
        test_license_limits_usage_in_code()
        print("\n✅ Test 2 PASSED\n")
    except AssertionError as e:
        print(f"\n🔴 Test 2 FAILED: {e}\n")
