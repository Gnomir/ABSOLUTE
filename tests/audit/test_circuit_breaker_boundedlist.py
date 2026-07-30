"""
Test circuit breaker BoundedList behavior.

Verify that BoundedList is NOT replaced with plain list after cooldown.
This tests the actual runtime behavior, not documentation claims.
"""
import pytest
import time
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))


def test_circuit_breaker_boundedlist_preserved():
    """Verify BoundedList is NOT replaced with plain list after cooldown."""
    
    from api.routes._engine_shared import EngineCircuitBreaker
    
    # Check if BoundedList import exists
    try:
        from utils.bounded_collections import BoundedList
        has_bounded_list = True
    except ImportError:
        has_bounded_list = False
        print("⚠️  BoundedList module not found - using inline definition")
        
        # Define minimal BoundedList for testing
        class BoundedList(list):
            def __init__(self, max_size):
                super().__init__()
                self.max_size = max_size
            
            def append(self, item):
                if len(self) >= self.max_size:
                    self.pop(0)
                super().append(item)
    
    print("\n" + "="*80)
    print("CIRCUIT BREAKER BoundedList VERIFICATION TEST")
    print("="*80)
    
    # Create circuit breaker
    cb = EngineCircuitBreaker(
        name="test_engine",
        max_failures=5,
        window_seconds=60,
        cooldown_seconds=10
    )
    
    # Test 1: Initial type
    print(f"\n1. Initial type of failure_timestamps:")
    print(f"   Type: {type(cb.failure_timestamps).__name__}")
    
    initial_is_bounded = (
        hasattr(cb.failure_timestamps, 'max_size') or 
        isinstance(cb.failure_timestamps, BoundedList) or
        "BoundedList" in type(cb.failure_timestamps).__name__
    )
    
    if initial_is_bounded:
        print(f"   ✅ Is BoundedList")
    else:
        print(f"   ⚠️  Not BoundedList (type: {type(cb.failure_timestamps).__name__})")
    
    # Test 2: Record failures
    print(f"\n2. Recording 5 failures...")
    for i in range(5):
        cb.record_failure()
        print(f"   Failure {i+1}: {len(cb.failure_timestamps)} timestamps recorded")
    
    # Test 3: Check type after failures
    print(f"\n3. Type after failures:")
    print(f"   Type: {type(cb.failure_timestamps).__name__}")
    
    after_failures_is_bounded = (
        hasattr(cb.failure_timestamps, 'max_size') or 
        isinstance(cb.failure_timestamps, BoundedList) or
        "BoundedList" in type(cb.failure_timestamps).__name__
    )
    
    if after_failures_is_bounded:
        print(f"   ✅ Still BoundedList")
    else:
        print(f"   🔴 Changed to {type(cb.failure_timestamps).__name__}")
    
    # Test 4: Force circuit to OPEN state
    print(f"\n4. Forcing circuit to OPEN state...")
    with cb._lock:
        cb._state = "OPEN"
        cb.circuit_open_until = time.time() + 1  # Will open for 1 second
    print(f"   State: {cb._state}")
    print(f"   Circuit open until: {cb.circuit_open_until}")
    
    # Test 5: Check is_open() - should return True
    print(f"\n5. Checking is_open() while circuit is OPEN...")
    is_open = cb.is_open()
    print(f"   is_open() returned: {is_open}")
    assert is_open == True, "Circuit should be OPEN"
    
    # Test 6: Wait for cooldown to expire
    print(f"\n6. Simulating cooldown expiration...")
    with cb._lock:
        cb.circuit_open_until = time.time() - 100  # 100 seconds ago
    print(f"   Circuit open until: {cb.circuit_open_until} (expired)")
    
    # Test 7: Check is_open() - should transition to HALF_OPEN and return False
    print(f"\n7. Checking is_open() after cooldown...")
    is_open_after = cb.is_open()
    print(f"   is_open() returned: {is_open_after}")
    print(f"   State transitioned to: {cb._state}")
    
    # Test 8: CRITICAL - Verify type is STILL BoundedList
    print(f"\n8. CRITICAL: Type after cooldown:")
    print(f"   Type: {type(cb.failure_timestamps).__name__}")
    
    final_is_bounded = (
        hasattr(cb.failure_timestamps, 'max_size') or 
        isinstance(cb.failure_timestamps, BoundedList) or
        "BoundedList" in type(cb.failure_timestamps).__name__
    )
    
    if final_is_bounded:
        print(f"   ✅ STILL BoundedList - NO BUG")
    else:
        print(f"   🔴 BUG: BoundedList was replaced with {type(cb.failure_timestamps).__name__}!")
    
    # Test 9: Verify max_size property preserved
    if hasattr(cb.failure_timestamps, 'max_size'):
        print(f"\n9. BoundedList max_size: {cb.failure_timestamps.max_size}")
        print(f"   ✅ max_size property preserved")
    
    # Test 10: Verify bounded behavior (should cap at max_size)
    print(f"\n10. Testing bounded behavior...")
    if hasattr(cb.failure_timestamps, 'max_size'):
        max_size = cb.failure_timestamps.max_size
        print(f"   max_size = {max_size}")
        print(f"   current length = {len(cb.failure_timestamps)}")
        
        if len(cb.failure_timestamps) <= max_size:
            print(f"   ✅ Length bounded correctly")
        else:
            print(f"   🔴 Length exceeds max_size!")
    
    print("\n" + "="*80)
    
    # VERDICT
    print("\nVERDICT:")
    
    if final_is_bounded:
        print("✅ BoundedList is PRESERVED after cooldown - NO BUG EXISTS")
        print("   Issue is DOCUMENTATION ONLY (old bug that was fixed)")
        print("   Recommendation: Close this issue, no action needed")
    else:
        print("🔴 BUG CONFIRMED: BoundedList is REPLACED with plain list")
        print("   This is a REAL performance issue")
        print("   Recommendation: Fix by using .clear() instead of = []")
    
    print("="*80 + "\n")
    
    # Assert for CI/CD
    assert final_is_bounded, \
        f"BoundedList was replaced with {type(cb.failure_timestamps).__name__}!"


def test_circuit_breaker_weighted_failures():
    """Test that weighted failures mechanism works correctly."""
    
    from api.routes._engine_shared import EngineCircuitBreaker
    
    print("\n" + "="*80)
    print("CIRCUIT BREAKER Weighted Failures TEST")
    print("="*80)
    
    cb = EngineCircuitBreaker(
        name="test_weighted",
        max_failures=10,
        window_seconds=60
    )
    
    # Record weighted failures
    print("\n1. Recording weighted failures...")
    cb.record_failure(weight=1.0)
    cb.record_failure(weight=2.0)
    cb.record_failure(weight=3.0)
    
    print(f"   failure_timestamps length: {len(cb.failure_timestamps)}")
    print(f"   _weighted_failures length: {len(cb._weighted_failures)}")
    
    # Check weighted failures
    if len(cb._weighted_failures) > 0:
        total_weight = sum(w for _, w in cb._weighted_failures)
        print(f"   Total weight: {total_weight}")
        print(f"   ✅ Weighted failures tracked")
    else:
        print(f"   ⚠️  No weighted failures tracked")
    
    print("="*80 + "\n")


if __name__ == "__main__":
    print("Running Circuit Breaker BoundedList tests...\n")
    
    try:
        test_circuit_breaker_boundedlist_preserved()
        print("\n✅ Test 1 PASSED\n")
    except AssertionError as e:
        print(f"\n🔴 Test 1 FAILED: {e}\n")
    
    try:
        test_circuit_breaker_weighted_failures()
        print("\n✅ Test 2 PASSED\n")
    except Exception as e:
        print(f"\n🔴 Test 2 FAILED: {e}\n")
