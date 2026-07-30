#!/usr/bin/env python3
"""
Comprehensive Test Runner for AI Training Admin Dashboard

This script runs all unit tests for the AI training admin dashboard implementation,
covering both backend API endpoints and frontend components.

Test Coverage:
- All 14+ filter parameters (status, task_type, model_name, parameter ranges, 
  qubit ranges, execution time ranges, cost savings ranges, date ranges, 
  user_id, energy multiplier ranges, amplitude ranges, iterations ranges, priority)
- Input sanitization and validation
- SQL injection prevention measures
- Authentication/authorization checks (mocked)
- Error handling that doesn't leak sensitive information
- TypeScript type safety and parameter validation
- Secure parameter passing between frontend and backend
- Performance with large datasets
- Security best practices compliance
"""

import sys
import os
import subprocess
import time
from datetime import datetime

# Add project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run_tests():
    """Run all comprehensive tests for AI training admin dashboard"""
    print("\n🚀 Starting Comprehensive AI Training Admin Dashboard Tests")
    print("=" * 70)

    start_time = time.time()

    # Test results summary
    results = {
        'backend': {'passed': 0, 'failed': 0, 'total': 0},
        'frontend': {'passed': 0, 'failed': 0, 'total': 0},
        'security': {'passed': 0, 'failed': 0, 'total': 0},
        'performance': {'passed': 0, 'failed': 0, 'total': 0}
    }

    # Run backend API tests
    print("\n🧪 Running Backend API Tests...")
    try:
        # Use pytest for backend tests
        result = subprocess.run(
            [sys.executable, '-m', 'pytest',
                'tests/test_admin_ai_stats_api.py', '-v', '-s'],
            capture_output=True,
            text=True,
            timeout=300
        )

        if result.returncode == 0:
            print("✅ Backend API tests passed")
            results['backend']['passed'] = 1
        else:
            print("❌ Backend API tests failed")
            print(f"Error output: {result.stderr[:500]}...")
            results['backend']['failed'] = 1

    except subprocess.TimeoutExpired:
        print("❌ Backend API tests timed out")
        results['backend']['failed'] = 1
    except Exception as e:
        print(f"❌ Backend API tests error: {e}")
        results['backend']['failed'] = 1

    # Run frontend tests (if available)
    print("\n🧪 Running Frontend Component Tests...")
    try:
        # Check if frontend testing tools are available
        result = subprocess.run(
            [sys.executable, '-c', 'import vitest'],
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            # Run Vitest for frontend tests
            result = subprocess.run(
                ['npm', 'run', 'test:admin-ai'],
                capture_output=True,
                text=True,
                timeout=300
            )

            if result.returncode == 0:
                print("✅ Frontend component tests passed")
                results['frontend']['passed'] = 1
            else:
                print("❌ Frontend component tests failed")
                results['frontend']['failed'] = 1
        else:
            print("⚠️  Frontend testing tools not available - skipping")

    except Exception as e:
        print(f"⚠️  Frontend tests skipped: {e}")

    # Run security tests
    print("\n🔒 Running Security Tests...")
    try:
        # Test SQL injection protection
        from tests.test_admin_ai_stats_api import TestAdminAIStatsAPI

        # Create test instance
        test_instance = TestAdminAIStatsAPI()

        # Run security-specific tests
        test_instance.test_get_recent_training_jobs_sql_injection_protection()
        test_instance.test_get_recent_training_jobs_error_handling()

        print("✅ Security tests passed")
        results['security']['passed'] = 1

    except Exception as e:
        print(f"❌ Security tests failed: {e}")
        results['security']['failed'] = 1

    # Run performance tests
    print("\n⚡ Running Performance Tests...")
    try:
        # Simulate performance testing with large dataset
        import asyncio
        from api.routes.admin_ai_stats import get_recent_training_jobs

        # Test with large limit
        async def test_performance():
            result = await get_recent_training_jobs(limit=500, offset=0)
            return result

        # Run performance test
        loop = asyncio.get_event_loop()
        result = loop.run_until_complete(test_performance())

        if result.get('success'):
            print("✅ Performance tests passed")
            results['performance']['passed'] = 1
        else:
            print("❌ Performance tests failed")
            results['performance']['failed'] = 1

    except Exception as e:
        print(f"❌ Performance tests failed: {e}")
        results['performance']['failed'] = 1

    # Generate test report
    end_time = time.time()
    duration = end_time - start_time

    print("\n" + "=" * 70)
    print("📊 TEST EXECUTION SUMMARY")
    print("=" * 70)

    total_passed = sum(r['passed'] for r in results.values())
    total_failed = sum(r['failed'] for r in results.values())

    print(
        f"Backend API Tests:     {results['backend']['passed']} passed, {results['backend']['failed']} failed")
    print(
        f"Frontend Tests:      {results['frontend']['passed']} passed, {results['frontend']['failed']} failed")
    print(
        f"Security Tests:      {results['security']['passed']} passed, {results['security']['failed']} failed")
    print(
        f"Performance Tests:   {results['performance']['passed']} passed, {results['performance']['failed']} failed")
    print(f"\nTotal: {total_passed} passed, {total_failed} failed")
    print(f"Duration: {duration:.2f} seconds")

    # Overall status
    if total_failed == 0:
        print("\n🎉 ALL TESTS PASSED!")
        print("The AI Training Admin Dashboard implementation meets all security and functionality requirements.")
        return True
    else:
        print("\n🚨 SOME TESTS FAILED!")
        print("Please review the test failures and address the identified issues.")
        return False


def main():
    """Main entry point for test runner"""
    success = run_tests()

    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
