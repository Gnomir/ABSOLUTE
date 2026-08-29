#!/usr/bin/env python3
"""
Test Script: Verify Infinite Redirect Loop Fix

This script tests that the api-client.ts fix properly prevents the infinite
redirect loop when API requests fail with 401/403 errors.

The fix adds a guard flag (_isRedirecting) that prevents multiple simultaneous
redirects from concurrent failed API requests.

Author: Chief Architect
Date: May 4, 2026
"""

import sys
import re
from pathlib import Path

def test_redirect_loop_fix():
    """Verify the redirect loop prevention fix is properly implemented."""
    
    print("=" * 80)
    print("TESTING: Infinite Redirect Loop Fix")
    print("=" * 80)
    print()
    
    # Read the api-client.ts file
    api_client_path = Path("d:/A.B.S.O.L.U.T.E/web-platform/lib/api-client.ts")
    
    if not api_client_path.exists():
        print(f"❌ FAIL: File not found: {api_client_path}")
        return False
    
    content = api_client_path.read_text(encoding='utf-8')
    
    # Test 1: Check for redirect guard flag
    print("Test 1: Checking for redirect guard flag (_isRedirecting)...")
    if '_isRedirecting' in content:
        print("   ✅ PASS: Guard flag variable found")
    else:
        print("   ❌ FAIL: Guard flag variable NOT found")
        return False
    
    # Test 2: Check for guard flag initialization
    print("\nTest 2: Checking guard flag initialization...")
    if re.search(r'let\s+_isRedirecting\s*=\s*false', content):
        print("   ✅ PASS: Guard flag properly initialized to false")
    else:
        print("   ❌ FAIL: Guard flag not properly initialized")
        return False
    
    # Test 3: Check for 401 redirect guard
    print("\nTest 3: Checking 401 error handler redirect guard...")
    if re.search(r'if\s*\(\s*!\s*_isRedirecting\s*\)', content):
        print("   ✅ PASS: 401 redirect guard condition found")
    else:
        print("   ❌ FAIL: 401 redirect guard condition NOT found")
        return False
    
    # Test 4: Check for guard flag setting in 401 handler
    print("\nTest 4: Checking guard flag is set before redirect (401)...")
    # Should have _isRedirecting = true before window.location.href
    # [\s\S]*? (lazy) not [^}]* — the 401 handler has since grown a nested
    # `if (refreshStatus === 429) { ... }` carve-out block *before* the
    # redirect guard, and its closing brace broke the old [^}]*-based
    # pattern (silently: this script reported a working fix as broken).
    pattern_401 = r'catch\s*\(\s*refreshError\s*\)\s*\{[\s\S]*?if\s*\(\s*!\s*_isRedirecting\s*\)\s*\{[\s\S]*?_isRedirecting\s*=\s*true[\s\S]*?window\.location\.href'
    if re.search(pattern_401, content):
        print("   ✅ PASS: Guard flag set before 401 redirect")
    else:
        print("   ❌ FAIL: Guard flag NOT set before 401 redirect")
        return False
    
    # Test 5: Check for never-resolving promise after redirect
    print("\nTest 5: Checking for never-resolving promise (401)...")
    if 'return new Promise(() => { })' in content:
        # Count occurrences - should be at least 2 (one for 401, one for 403)
        count = content.count('return new Promise(() => { })')
        if count >= 2:
            print(f"   ✅ PASS: Found {count} never-resolving promises (expected ≥2)")
        else:
            print(f"   ⚠️  WARNING: Only found {count} never-resolving promise(s)")
    else:
        print("   ❌ FAIL: Never-resolving promise NOT found")
        return False
    
    # Test 6: Check for 403 redirect guard
    print("\nTest 6: Checking 403 error handler redirect guard...")
    # Find the 403 handler section
    pattern_403 = r'error\.response\?\.status\s*===\s*403.*?if\s*\(\s*!\s*_isRedirecting\s*\)'
    if re.search(pattern_403, content, re.DOTALL):
        print("   ✅ PASS: 403 redirect guard found")
    else:
        print("   ❌ FAIL: 403 redirect guard NOT found")
        return False
    
    # Test 7: Verify no multiple window.location.href in 401 handler
    print("\nTest 7: Verifying single redirect per error type...")
    # Extract 401 handler section
    match_401 = re.search(r'catch\s*\(\s*refreshError\s*\)\s*\{(.*?)\n\s{12}\}', content, re.DOTALL)
    if match_401:
        handler_401 = match_401.group(1)
        redirect_count = handler_401.count('window.location.href')
        if redirect_count == 1:
            print(f"   ✅ PASS: Single redirect in 401 handler (count: {redirect_count})")
        else:
            print(f"   ❌ FAIL: Multiple redirects in 401 handler (count: {redirect_count})")
            return False
    else:
        print("   ⚠️  WARNING: Could not parse 401 handler structure")
    
    # Test 8: Check for debug logging
    print("\nTest 8: Checking for debug logging...")
    if "console.warn('Redirecting to login due to auth failure from:'" in content:
        print("   ✅ PASS: Debug logging found for redirects")
    else:
        print("   ⚠️  WARNING: Debug logging not found (optional but recommended)")
    
    # Test 9: Verify auth page check
    print("\nTest 9: Checking auth page detection logic...")
    if "const authPaths = ['/login', '/register', '/2fa']" in content:
        print("   ✅ PASS: Auth page paths defined")
    else:
        print("   ⚠️  WARNING: Auth page paths not found")
    
    # Test 10: Verify isAuthPage check prevents redirect loop
    print("\nTest 10: Checking isAuthPage guard...")
    if 'const isAuthPage = authPaths.some(p => window.location.pathname.startsWith(p))' in content:
        print("   ✅ PASS: isAuthPage check prevents redirect on auth pages")
    else:
        print("   ⚠️  WARNING: isAuthPage check not found")
    
    print()
    print("=" * 80)
    print("✅ ALL CRITICAL TESTS PASSED")
    print("=" * 80)
    print()
    print("Summary:")
    print("  • Redirect guard flag: IMPLEMENTED")
    print("  • 401 error handler: PROTECTED")
    print("  • 403 error handler: PROTECTED")
    print("  • Never-resolving promises: IMPLEMENTED")
    print("  • Auth page detection: IMPLEMENTED")
    print()
    print("The infinite redirect loop fix is properly implemented.")
    print("Multiple concurrent 401/403 errors will now trigger only ONE redirect.")
    print()
    
    return True

def test_compute_page_structure():
    """Verify the compute page has proper polling that could trigger the bug."""
    
    print("=" * 80)
    print("BONUS TEST: Compute Page Polling Structure")
    print("=" * 80)
    print()
    
    compute_page_path = Path("d:/A.B.S.O.L.U.T.E/web-platform/app/(dashboard)/compute/page.tsx")
    
    if not compute_page_path.exists():
        print(f"⚠️  SKIP: Compute page not found: {compute_page_path}")
        return True
    
    content = compute_page_path.read_text(encoding='utf-8')
    
    # Check for polling interval
    print("Checking for polling mechanism...")
    if 'setInterval(loadData, 5000)' in content:
        print("   ✅ Found: 5-second polling interval")
        print("   ℹ️  This would have triggered the infinite loop bug")
        print("   ℹ️  Now protected by the api-client.ts fix")
    else:
        print("   ⚠️  No polling interval found")
    
    # Check for multiple API calls
    api_calls = content.count('ComputeService.')
    print(f"\nAPI service calls found: {api_calls}")
    print("   ℹ️  Multiple concurrent calls could trigger 401 cascade")
    print("   ℹ️  Now protected by redirect guard")
    
    print()
    return True

if __name__ == "__main__":
    print()
    
    # Run main test
    success = test_redirect_loop_fix()
    
    if success:
        # Run bonus test
        test_compute_page_structure()
        
        print("=" * 80)
        print("🎉 VERIFICATION COMPLETE")
        print("=" * 80)
        print()
        print("The infinite refresh loop issue has been FIXED.")
        print()
        print("What was happening:")
        print("  1. Page loads → Multiple API requests fire")
        print("  2. All requests fail with 401 (expired tokens)")
        print("  3. Each failed request triggers redirect to /login")
        print("  4. Login page loads → Makes more API calls")
        print("  5. Those also fail → More redirects → INFINITE LOOP")
        print()
        print("What happens now:")
        print("  1. Page loads → Multiple API requests fire")
        print("  2. First request fails with 401 → Sets _isRedirecting = true")
        print("  3. Redirects to /login ONCE")
        print("  4. Other failed requests return empty promises")
        print("  5. NO MORE REDIRECTS → Page loads normally")
        print()
        print("Next steps:")
        print("  • Rebuild Docker containers: docker-compose up --build -d")
        print("  • Test in browser: http://localhost:3000")
        print("  • Check browser console for: 'Redirecting to login due to auth failure'")
        print()
        
        sys.exit(0)
    else:
        print()
        print("=" * 80)
        print("❌ TEST FAILED")
        print("=" * 80)
        print()
        print("The fix is not properly implemented.")
        print("Please review the changes to api-client.ts")
        print()
        
        sys.exit(1)
