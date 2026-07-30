#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test Suite: HOLOMISHA-SHOR Core Algorithm

Tests Shor's factorization algorithm implementation.
"""

import sys
import os
import unittest

# Add parent directory to path
parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from shor.shor_core import ShorAlgorithm, FactorizationResult, gcd


class TestShorCore(unittest.TestCase):
    """Test Shor's algorithm implementation."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.shor = ShorAlgorithm(qubit_count=16, silent=True)
    
    def test_gcd_basic(self):
        """Test GCD function with basic cases."""
        self.assertEqual(gcd(12, 8), 4)
        self.assertEqual(gcd(17, 13), 1)
        self.assertEqual(gcd(100, 75), 25)
        self.assertEqual(gcd(7, 7), 7)
    
    def test_factorize_small_numbers(self):
        """Test factorization of small RSA-like numbers."""
        test_cases = [
            (15, 3, 5),
            (21, 3, 7),
            (35, 5, 7),
            (77, 7, 11),
        ]
        
        for N, expected_p, expected_q in test_cases:
            with self.subTest(N=N):
                result = self.shor.factorize(N)
                self.assertTrue(result.success, f"Failed to factorize {N}")
                self.assertIsNotNone(result.p)
                self.assertIsNotNone(result.q)
                self.assertEqual(result.p * result.q, N)
                
                # Check factors are correct (order may vary)
                factors = {result.p, result.q}
                self.assertEqual(factors, {expected_p, expected_q})
    
    def test_verify_factorization(self):
        """Test factorization verification."""
        self.assertTrue(self.shor.verify_factorization(15, 3, 5))
        self.assertTrue(self.shor.verify_factorization(77, 7, 11))
        self.assertFalse(self.shor.verify_factorization(15, 2, 7))  # Wrong factors
        self.assertFalse(self.shor.verify_factorization(15, 1, 15))  # Trivial
    
    def test_estimate_complexity(self):
        """Test complexity estimation."""
        N = 1000
        estimate = self.shor.estimate_complexity(N)
        
        self.assertEqual(estimate["N"], N)
        self.assertIn("classical_complexity", estimate)
        self.assertIn("quantum_complexity", estimate)
        self.assertIn("speedup_factor", estimate)
        self.assertIsInstance(estimate["quantum_iterations"], int)
    
    def test_determinism(self):
        """Test that factorization is deterministic."""
        N = 77
        
        result1 = self.shor.factorize(N)
        result2 = self.shor.factorize(N)
        
        # Both should succeed
        self.assertTrue(result1.success)
        self.assertTrue(result2.success)
        
        # Same factors (order may vary)
        factors1 = {result1.p, result1.q}
        factors2 = {result2.p, result2.q}
        self.assertEqual(factors1, factors2)


class TestInfrastructureScanner(unittest.TestCase):
    """Test infrastructure scanner."""
    
    def setUp(self):
        """Set up test fixtures."""
        from shor.infrastructure_scanner import InfrastructureScanner
        self.scanner = InfrastructureScanner()
    
    def test_scan_weak_key(self):
        """Test scanning weak RSA key."""
        # Simulate 512-bit key (small number for testing)
        modulus = 2**512 - 1  # Very large but factorizable
        
        report = self.scanner.scan_rsa_key(77, "test_key")
        
        self.assertEqual(report.target, "test_key")
        self.assertIn("RSA", report.vulnerability_type)
        self.assertIsNotNone(report.severity)
        self.assertTrue(report.factorization_possible)
    
    def test_priority_ranking(self):
        """Test vulnerability priority ranking."""
        # Add some vulnerabilities
        self.scanner.scan_rsa_key(77, "critical_key")
        self.scanner.scan_rsa_key(323, "medium_key")
        
        ranking = self.scanner.priority_ranking()
        
        # Should return sorted list
        self.assertIsInstance(ranking, list)
        self.assertEqual(len(ranking), 2)
    
    def test_generate_report(self):
        """Test report generation."""
        self.scanner.scan_rsa_key(77, "test_key")
        
        report_json = self.scanner.generate_report()
        
        self.assertIsInstance(report_json, str)
        self.assertIn("scan_summary", report_json)
        self.assertIn("vulnerabilities", report_json)


if __name__ == "__main__":
    unittest.main()
