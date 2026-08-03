"""
ISS-002: BigDecimal Consistency Test

Перевіряє що всі 3 шляхи обчислення повертають однакову Grover probability P = cos²(2εθ):
1. AmplitudeEngine._fallback_high_precision() — Python еталон
2. omega_core_native_fallback.calculate_amplitude_precise() — Python fallback
3. Rust BigDecimal (якщо доступний) — native extension

Тест верифікує ISS-002 FIX: раніше fallback обчислював 1/√N замість P = cos²(2εθ).
"""

import sys
import os
import unittest
from decimal import Decimal

# Додаємо шлях до проєкту
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestBigDecimalConsistency(unittest.TestCase):
    """Тести консистентності BigDecimal обчислень (ISS-002)."""

    def test_fallback_high_precision_values(self):
        """Перевіряє що AmplitudeEngine._fallback_high_precision повертає правильні значення."""
        from core.amplitude_engine import AmplitudeEngine

        # N=4: P = cos²(2εθ) ≈ 0.9613 (NOT 1/√4 = 0.5)
        result = AmplitudeEngine._fallback_high_precision(4, 50)
        self.assertTrue(result.startswith('0.9613'), f"N=4: expected ~0.9613, got {result}")

        # N=100: P ≈ 0.999...993 (NOT 1/√100 = 0.1)
        result = AmplitudeEngine._fallback_high_precision(100, 50)
        self.assertTrue(result.startswith('0.999999999999999999999999999999'),
                        f"N=100: expected ~1.0, got {result}")

        # N=5B: Mantissa Horizon → P = 1.0
        result = AmplitudeEngine._fallback_high_precision(5_000_000_000, 50)
        self.assertEqual(result, '1', f"N=5B: expected 1.0 (Mantissa Horizon), got {result}")

    def test_omega_fallback_values(self):
        """Перевіряє що omega_core_native_fallback повертає правильні значення."""
        from core.omega_core_native_fallback import calculate_amplitude_precise

        # N=4: P = cos²(2εθ) ≈ 0.9613
        result = calculate_amplitude_precise(4, 50)
        self.assertTrue(result.startswith('0.9613'), f"N=4: expected ~0.9613, got {result}")

        # N=100: P ≈ 0.999...993
        result = calculate_amplitude_precise(100, 50)
        self.assertTrue(result.startswith('0.999999999999999999999999999999'),
                        f"N=100: expected ~1.0, got {result}")

        # N=5B: Mantissa Horizon → P = 1.0
        result = calculate_amplitude_precise(5_000_000_000, 50)
        self.assertEqual(result, '1', f"N=5B: expected 1.0, got {result}")

    def test_cross_path_consistency(self):
        """Перевіряє що всі Python шляхи повертають однаковий результат."""
        from core.amplitude_engine import AmplitudeEngine
        from core.omega_core_native_fallback import calculate_amplitude_precise

        test_cases = [
            (1, 50),
            (4, 50),
            (10, 50),
            (53, 50),
            (100, 50),
            (500, 50),
            (1023, 50),
            (5_000_000_000, 50),
        ]

        for N, precision in test_cases:
            with self.subTest(N=N):
                result_engine = AmplitudeEngine._fallback_high_precision(N, precision)
                result_fallback = calculate_amplitude_precise(N, precision)

                # Порівнюємо з точністю до precision
                self.assertEqual(
                    result_engine, result_fallback,
                    f"N={N}: engine={result_engine[:30]}... fallback={result_fallback[:30]}..."
                )

    def test_not_one_over_sqrt_n(self):
        """Перевіряє що результат НЕ дорівнює 1/√N (стара неправильна формула)."""
        import math
        from core.omega_core_native_fallback import calculate_amplitude_precise

        # Для N=4: 1/√4 = 0.5, але P = cos²(2εθ) ≈ 0.9613
        result = calculate_amplitude_precise(4, 50)
        wrong_value = str(1.0 / math.sqrt(4))  # "0.5"
        self.assertFalse(result.startswith('0.5'),
                         f"N=4: should NOT be 1/√N=0.5, got {result}")

        # Для N=100: 1/√100 = 0.1, але P ≈ 0.999...993
        result = calculate_amplitude_precise(100, 50)
        wrong_value = str(1.0 / math.sqrt(100))  # "0.1"
        self.assertFalse(result.startswith('0.1'),
                         f"N=100: should NOT be 1/√N=0.1, got {result}")

    def test_mantissa_horizon(self):
        """Перевіряє Mantissa Horizon Theorem: для N > 1023, P = 1.0."""
        from core.omega_core_native_fallback import calculate_amplitude_precise

        # N > 1023 → P = 1.0
        for N in [1024, 2000, 5_000_000_000, 1_000_000_000_000_000_000]:
            result = calculate_amplitude_precise(N, 50)
            self.assertEqual(result, '1', f"N={N}: Mantissa Horizon → P=1.0, got {result}")

    def test_probability_range(self):
        """Перевіряє що P ∈ [0, 1] для всіх N."""
        from core.omega_core_native_fallback import calculate_amplitude_precise

        for N in [1, 2, 4, 10, 53, 100, 500, 1023, 1024, 5_000_000_000]:
            result = calculate_amplitude_precise(N, 50)
            P = Decimal(result)
            self.assertGreaterEqual(P, Decimal(0), f"N={N}: P < 0")
            self.assertLessEqual(P, Decimal(1), f"N={N}: P > 1")


class TestRustBigDecimalConsistency(unittest.TestCase):
    """Тести Rust BigDecimal (якщо .pyd доступний)."""

    def test_rust_bigdecimal_available(self):
        """Перевіряє чи доступний Rust BigDecimal extension."""
        try:
            from core.native_extension import calculate_amplitude_precise
            rust_available = True
        except (ImportError, OSError) as e:
            rust_available = False
            print(f"\nRust BigDecimal not available: {e}")

        if not rust_available:
            self.skipTest("Rust BigDecimal extension not available")

    def test_rust_python_consistency(self):
        """Перевіряє що Rust і Python повертають однаковий результат."""
        try:
            from core.native_extension import calculate_amplitude_precise as rust_calc
            from core.omega_core_native_fallback import calculate_amplitude_precise as python_calc
        except (ImportError, OSError) as e:
            self.skipTest(f"Rust extension not available: {e}")

        # Тестуємо для кількох N
        for N in [4, 100, 1000]:
            rust_result = rust_calc(N, 50)
            python_result = python_calc(N, 50)

            # Порівнюємо з точністю до 10 знаків (Rust може мати іншу precision)
            rust_dec = Decimal(rust_result)
            python_dec = Decimal(python_result)
            diff = abs(rust_dec - python_dec)

            self.assertLess(diff, Decimal('1e-10'),
                            f"N={N}: Rust={rust_result[:30]}... Python={python_result[:30]}...")


if __name__ == '__main__':
    unittest.main(verbosity=2)
