#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REALITYFORGE Omega-6 MAXIMA - REGRESSION TESTS

Mission ID: O6-REGRESSION-001
Date: March 31, 2026
Purpose: Запобігання регресії при майбутніх змінах
"""

import sys
import os
import time
import numpy as np
from typing import List, Dict
import io

# Force UTF-8 output
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from engines.wasm_bridge import WASMBridgeEngine


class RegressionResult:
    """Container for regression test results"""
    
    def __init__(self, test_name: str):
        self.test_name = test_name
        self.passed = False
        self.message = ""
        self.metrics: Dict[str, float] = {}
        self.baseline = None
        self.current = None
    
    def success(self, message: str, baseline=None, current=None, **metrics):
        self.passed = True
        self.message = message
        self.baseline = baseline
        self.current = current
        self.metrics = metrics
        return self
    
    def fail(self, message: str, baseline=None, current=None):
        self.passed = False
        self.message = message
        self.baseline = baseline
        self.current = current
        return self
    
    def __str__(self):
        status = "[PASS] PASS" if self.passed else "[FAIL] FAIL"
        result = f"{status}: {self.test_name}\n"
        result += f"  {self.message}\n"
        if self.baseline is not None and self.current is not None:
            result += f"  Baseline: {self.baseline}\n"
            result += f"  Current:  {self.current}\n"
        if self.metrics:
            result += f"  Metrics: {self.metrics}\n"
        return result


class RealityForgeRegressionTests:
    """
    REGRESSION TESTS - ЗАПОБІГАННЯ РЕГРЕСІЇ
    
    Перевіряє що нові зміни не ламають існуючу функціональність
    """
    
    def __init__(self):
        print("=" * 80)
        print("REALITYFORGE Omega-6 MAXIMA - REGRESSION TESTS")
        print("=" * 80)
        print()
        
        self.bridge = WASMBridgeEngine()
        self.results: List[RegressionResult] = []
        
        # Known-good baselines (зафіксовані правильні результати)
        self.baselines = {
            'simple_case': {
                'qubits': 64,
                'targets': [10.0, 20.0, 30.0],
                'expected_probs': [1.0, 1.0, 1.0],
                'tolerance': 1e-15
            },
            'unitarity_case': {
                'qubits': 100,
                'targets': [100.0],
                'expected_unitarity_error': 0.0,
                'tolerance': 1e-12
            }
        }
    
    # ========================================================================
    # TEST 1: SIMPLE CASE REGRESSION
    # ========================================================================
    
    def test_simple_case_regression(self) -> RegressionResult:
        """
        Регресія простого випадку (базовий сценарій)
        """
        result = RegressionResult("SIMPLE CASE REGRESSION")
        
        try:
            baseline = self.baselines['simple_case']
            
            probs, xs, ys = self.bridge.run(
                baseline['qubits'],
                baseline['targets']
            )
            
            # Compare with baseline
            max_diff = np.max(np.abs(probs - baseline['expected_probs']))
            
            if max_diff <= baseline['tolerance']:
                result.success(
                    "No regression detected!",
                    baseline=baseline['expected_probs'],
                    current=probs.tolist(),
                    max_difference=max_diff,
                    tolerance=baseline['tolerance']
                )
            else:
                result.fail(
                    f"Regression! Max diff: {max_diff:.2e}",
                    baseline=baseline['expected_probs'],
                    current=probs.tolist()
                )
        
        except Exception as e:
            result.fail(f"Exception: {str(e)}")
        
        return result
    
    # ========================================================================
    # TEST 2: UNITARITY REGRESSION
    # ========================================================================
    
    def test_unitarity_regression(self) -> RegressionResult:
        """
        Регресія унітарності (X² + Y² = 1)
        """
        result = RegressionResult("UNITARITY REGRESSION")
        
        try:
            baseline = self.baselines['unitarity_case']
            
            _, xs, ys = self.bridge.run(
                baseline['qubits'],
                baseline['targets']
            )
            
            # Calculate unitarity error
            sum_squares = xs*xs + ys*ys
            unitarity_error = np.max(np.abs(sum_squares - 1.0))
            
            if unitarity_error <= baseline['tolerance']:
                result.success(
                    "Unitarity preserved!",
                    baseline=baseline['expected_unitarity_error'],
                    current=unitarity_error,
                    tolerance=baseline['tolerance']
                )
            else:
                result.fail(
                    f"Unitarity regression! Error: {unitarity_error:.2e}",
                    baseline=baseline['expected_unitarity_error'],
                    current=unitarity_error
                )
        
        except Exception as e:
            result.fail(f"Exception: {str(e)}")
        
        return result
    
    # ========================================================================
    # TEST 3: DETERMINISM REGRESSION
    # ========================================================================
    
    def test_determinism_regression(self) -> RegressionResult:
        """
        Регресія детермінованості (повинно бути 100% відтворювано)
        """
        result = RegressionResult("DETERMINISM REGRESSION")
        
        try:
            qubits = 64
            targets = [10.0, 20.0, 30.0, 40.0, 50.0]
            
            # Run multiple times
            runs = 5
            all_results = []
            
            for _ in range(runs):
                probs, _, _ = self.bridge.run(qubits, targets)
                all_results.append(probs.copy())
            
            # Check all identical
            max_drift = 0.0
            for i in range(1, len(all_results)):
                drift = np.max(np.abs(all_results[i] - all_results[0]))
                max_drift = max(max_drift, drift)
            
            tolerance = 1e-15
            
            if max_drift <= tolerance:
                result.success(
                    "Determinism preserved!",
                    baseline=0.0,
                    current=max_drift,
                    runs=runs,
                    tolerance=tolerance
                )
            else:
                result.fail(
                    f"Determinism regression! Drift: {max_drift:.2e}",
                    baseline=0.0,
                    current=max_drift
                )
        
        except Exception as e:
            result.fail(f"Exception: {str(e)}")
        
        return result
    
    # ========================================================================
    # TEST 4: API COMPATIBILITY
    # ========================================================================
    
    def test_api_compatibility(self) -> RegressionResult:
        """
        Сумісність API (чи не зламано інтерфейс)
        """
        result = RegressionResult("API COMPATIBILITY")
        
        try:
            # Test various input formats
            test_cases = [
                ("list", [1.0, 2.0, 3.0]),
                ("numpy", np.array([1.0, 2.0, 3.0])),
                ("single", [5.0]),
                ("empty", []),
            ]
            
            api_works = True
            failed_cases = []
            
            for name, targets in test_cases:
                try:
                    probs, xs, ys = self.bridge.run(64, targets)
                    
                    # Check output format
                    if not (isinstance(probs, np.ndarray) and
                            isinstance(xs, np.ndarray) and
                            isinstance(ys, np.ndarray)):
                        api_works = False
                        failed_cases.append(name)
                
                except Exception:
                    api_works = False
                    failed_cases.append(name)
            
            if api_works:
                result.success(
                    "API compatibility maintained!",
                    test_cases_passed=len(test_cases),
                    test_cases_failed=0
                )
            else:
                result.fail(
                    f"API broken for: {', '.join(failed_cases)}",
                    baseline="all cases work",
                    current=f"failed: {failed_cases}"
                )
        
        except Exception as e:
            result.fail(f"Exception: {str(e)}")
        
        return result
    
    # ========================================================================
    # TEST 5: PERFORMANCE REGRESSION
    # ========================================================================
    
    def test_performance_regression(self) -> RegressionResult:
        """
        Регресія продуктивності (чи не сповільнилося)
        """
        result = RegressionResult("PERFORMANCE REGRESSION")
        
        try:
            batch_size = 10000
            targets = list(range(1, batch_size + 1))
            qubits = 64
            
            # Warm up
            self.bridge.run(qubits, targets)
            
            # Measure
            iterations = 10
            start = time.perf_counter()
            for _ in range(iterations):
                self.bridge.run(qubits, targets)
            elapsed = time.perf_counter() - start
            
            ops_per_sec = (iterations * batch_size) / elapsed
            
            # Baseline: should be at least 100K ops/sec
            min_acceptable = 100_000
            
            if ops_per_sec >= min_acceptable:
                result.success(
                    f"Performance acceptable: {ops_per_sec/1e6:.2f}M ops/sec",
                    baseline=min_acceptable,
                    current=ops_per_sec,
                    throughput_m_ops=ops_per_sec/1e6
                )
            else:
                result.fail(
                    f"Performance regression! Only {ops_per_sec:.0f} ops/sec",
                    baseline=min_acceptable,
                    current=ops_per_sec
                )
        
        except Exception as e:
            result.fail(f"Exception: {str(e)}")
        
        return result
    
    # ========================================================================
    # RUN ALL TESTS
    # ========================================================================
    
    def run_all_tests(self):
        """Запустити всі regression тести"""
        
        print("\n🔬 ЗАПУСК REGRESSION ТЕСТІВ...\n")
        
        import time
        
        # Test 1: Simple case
        print("Test 1: Simple Case Regression...")
        self.results.append(self.test_simple_case_regression())
        
        # Test 2: Unitarity
        print("Test 2: Unitarity Regression...")
        self.results.append(self.test_unitarity_regression())
        
        # Test 3: Determinism
        print("Test 3: Determinism Regression...")
        self.results.append(self.test_determinism_regression())
        
        # Test 4: API compatibility
        print("Test 4: API Compatibility...")
        self.results.append(self.test_api_compatibility())
        
        # Test 5: Performance
        print("Test 5: Performance Regression...")
        self.results.append(self.test_performance_regression())
        
        # Print results
        self._print_summary()
    
    def _print_summary(self):
        """Вивести підсумки regression тестів"""
        
        print("\n" + "=" * 80)
        print("ПІДСУМКИ REGRESSION ТЕСТІВ")
        print("=" * 80)
        
        passed = sum(1 for r in self.results if r.passed)
        total = len(self.results)
        
        print(f"\nПройдено тестів: {passed}/{total}\n")
        
        for result in self.results:
            print(result)
            print()
        
        if passed == total:
            print("[PASS] НЕМАЄ РЕГРЕСІЇ!")
            print("СИСТЕМА СТАБІЛЬНА!")
        else:
            print(f"[WARN]  {total - passed} тестів не пройдено - МОЖЛИВА РЕГРЕСІЯ!")
        
        print("\n" + "=" * 80)


def main():
    """Main entry point"""
    regression = RealityForgeRegressionTests()
    regression.run_all_tests()


if __name__ == "__main__":
    main()
