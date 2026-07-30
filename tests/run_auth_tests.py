#!/usr/bin/env python3
"""
Authentication System Test Runner

This script runs all authentication-related tests.
"""

import pytest
import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run_auth_tests():
    """
    Run all authentication system tests.
    """
    print("\n🚀 Running Authentication System Tests...\n")

    # Run pytest with specific test file
    exit_code = pytest.main([
        "-v",
        "--tb=short",
        "--color=yes",
        "tests/test_auth_system.py",
        "-p", "no:warnings"
    ])

    if exit_code == 0:
        print("\n✅ All authentication tests passed!")
        print("   - JWT token creation and verification")
        print("   - Access and refresh token functionality")
        print("   - Security best practices validation")
        print("   - Token blacklist integration")
    else:
        print("\n❌ Some authentication tests failed!")

    return exit_code


if __name__ == "__main__":
    exit_code = run_auth_tests()
    sys.exit(exit_code)
