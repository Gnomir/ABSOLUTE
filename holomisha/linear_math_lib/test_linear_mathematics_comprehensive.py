import unittest
from decimal import Decimal
import os
import sys

# Ensure library is in path
lib_path = os.path.join(os.getcwd(), "linear_math_lib")
if lib_path not in sys.path:
    sys.path.insert(0, lib_path)

from linear_algebra import LinearVector, LinearMatrix, DeterministicVerifier
from linear_solver import LinearSystemSolver, LinearOptimizationSolver, LinearMathOperations, LinearPerformanceAnalyzer
from linear_verification import LinearProofSystem, LinearCertaintyChecker, LinearVerificationProtocol, LinearConsistencyValidator

class TestLinearMathematicsComprehensive(unittest.TestCase):
    """Comprehensive tests to achieve 100% coverage."""

    def test_complex_numbers_in_vector(self):
        """Test LinearVector with complex numbers."""
        v1 = LinearVector([complex(1, 2), complex(3, 4)])
        v2 = LinearVector([complex(5, 6), complex(7, 8)])
        dot = v1.dot_product(v2)
        self.assertEqual(dot, complex(-18, 68))
        norm = v1.norm()
        self.assertAlmostEqual(float(norm), 30**0.5, places=10)

    def test_vector_precision_conversion(self):
        """Test _to_precision with different types."""
        v = LinearVector([1.0])
        self.assertEqual(v._to_precision(Decimal('5.5')), Decimal('5.5'))
        comp = v._to_precision(complex(1, 1))
        self.assertIsInstance(comp, complex)
        self.assertEqual(v._to_precision(5), Decimal('5'))

    def test_vector_norm_zero(self):
        """Test norm of zero vector."""
        v = LinearVector([0, 0])
        self.assertEqual(v.norm(), Decimal('0'))

    def test_vector_dot_product_complex_mix(self):
        """Test dot product with mix of real and complex."""
        v1 = LinearVector([complex(1, 1)])
        v2 = LinearVector([Decimal('2.0')])
        self.assertEqual(v1.dot_product(v2), complex(2, 2))
        
        v3 = LinearVector([Decimal('3.0')])
        v4 = LinearVector([complex(0, 1)])
        self.assertEqual(v3.dot_product(v4), complex(0, 3))

    def test_vector_repr(self):
        """Test vector string representation."""
        v = LinearVector([1, 2])
        self.assertIn("LinearVector", str(v))
        self.assertIn("LinearVector", repr(v))

    def test_matrix_creation_errors(self):
        """Test matrix creation with invalid data."""
        with self.assertRaises(ValueError):
            LinearMatrix([])
        with self.assertRaises(ValueError):
            LinearMatrix([[1, 2], [1]])

    def test_matrix_repr(self):
        """Test matrix representation."""
        matrix = LinearMatrix([[1, 2], [3, 4]])
        self.assertIn("LinearMatrix", str(matrix))
        self.assertIn("LinearMatrix", repr(matrix))

    def test_matrix_vector_multiply_complex(self):
        """Test matrix-vector multiplication with complex numbers."""
        matrix = LinearMatrix([[complex(0, 1), 1], [1, complex(0, 1)]])
        vector = LinearVector([complex(1, 0), complex(0, 1)])
        # [i*1 + 1*i, 1*1 + i*i] = [2i, 1 - 1] = [2i, 0]
        result = matrix.multiply_vector(vector)
        self.assertEqual(result.values[0], complex(0, 2))
        self.assertEqual(result.values[1], complex(0, 0))

    def test_gaussian_elimination_singular_and_pivot(self):
        """Test Gaussian elimination with various matrices."""
        # Singular matrix
        matrix = LinearMatrix([[1, 1], [1, 1]])
        constants = LinearVector([1, 1])
        self.assertIsIsNone(LinearSystemSolver.solve_gaussian_elimination(matrix, constants))
        
        # Matrix requiring pivot swap
        matrix = LinearMatrix([[0, 1], [1, 1]])
        constants = LinearVector([1, 2]) # 0x + y = 1, x + y = 2 -> x=1, y=1
        solution = LinearSystemSolver.solve_gaussian_elimination(matrix, constants)
        self.assertAlmostEqual(float(solution.values[0]), 1.0)
        self.assertAlmostEqual(float(solution.values[1]), 1.0)

    def test_jacobi_non_convergent_and_size_error(self):
        """Test Jacobi method edge cases."""
        matrix = LinearMatrix([[1, 10], [10, 1]])
        constants = LinearVector([11, 11])
        solution = LinearSystemSolver.solve_iterative_jacobi(matrix, constants, max_iterations=2)
        
        with self.assertRaises(ValueError):
            LinearSystemSolver.solve_iterative_jacobi(LinearMatrix([[1]]), LinearVector([1, 2]))

    def test_least_squares_singular(self):
        """Test least squares with singular matrix."""
        matrix = LinearMatrix([[1, 1], [1, 1], [1, 1]])
        target = LinearVector([1, 2, 3])
        with self.assertRaises(ValueError):
            LinearOptimizationSolver.solve_least_squares(matrix, target)

    def test_matrix_determinant_complex_cases(self):
        """Test determinant calculation paths."""
        # Row swap determinant sign change
        matrix = LinearMatrix([[0, 1], [1, 0]])
        self.assertEqual(LinearMathOperations.matrix_determinant(matrix), Decimal('-1'))
        
        # Zero pivot / Singular
        matrix = LinearMatrix([[0, 0], [0, 0]])
        self.assertEqual(LinearMathOperations.matrix_determinant(matrix), Decimal('0'))

    def test_eigenvalues_2x2_all_branches(self):
        """Test all branches of eigenvalues_2x2."""
        # Real eigenvalues
        matrix = LinearMatrix([[2, 0], [0, 1]])
        eigenvals = LinearMathOperations.eigenvalues_2x2(matrix)
        self.assertTrue(any(abs(x - 2) < 1e-9 for x in eigenvals))
        
        # Complex eigenvalues
        matrix = LinearMatrix([[0, -1], [1, 0]])
        eigenvals = LinearMathOperations.eigenvalues_2x2(matrix)
        self.assertIsInstance(eigenvals[0], complex)
        
        # Error path
        with self.assertRaises(ValueError):
            LinearMathOperations.eigenvalues_2x2(LinearMatrix([[1]]))

    def test_performance_analyzer(self):
        """Test performance analyzer code paths."""
        def dummy_op(m, v):
            """Auto-generated docstring by HoloMisha Omega."""
            return m.multiply_vector(v)
        results = LinearPerformanceAnalyzer.analyze_complexity_growth(dummy_op, [2])
        self.assertEqual(len(results), 1)

    def test_certainty_checker_errors(self):
        """Test certainty checker error paths."""
        checker = LinearCertaintyChecker()
        matrix = LinearMatrix([[1]])
        vector = LinearVector([1, 2]) # Size mismatch
        result = LinearVector([1])
        with self.assertRaises(ValueError):
            checker.check_equation_satisfaction(matrix, vector, result)
            
        # Vector properties
        self.assertTrue(checker.check_vector_properties(LinearVector([3, 4]), Decimal('5')))

    def test_consistency_validator_full_coverage(self):
        """Test all paths of LinearConsistencyValidator."""
        validator = LinearConsistencyValidator()
        # Zero norm matrix
        matrix = LinearMatrix([[0]])
        self.assertEqual(validator._estimate_condition_number(matrix), Decimal('inf'))
        
        # Consistent square matrix
        matrix = LinearMatrix([[1, 0], [0, 1]])
        vector = LinearVector([1, 1])
        info = validator.validate_system_consistency(matrix, vector)
        self.assertTrue(info['determinant_nonzero'])

    def test_verification_protocol_comprehensive(self):
        """Test all statement types and error handling in protocol."""
        protocol = LinearVerificationProtocol()
        matrix = LinearMatrix([[1, 0], [0, 1]])
        vector = LinearVector([1, 1])
        result = LinearVector([1, 1])
        
        # Proof verification
        proof = protocol.proof_system.create_linear_proof("test", vector)
        is_valid, _ = protocol.verify_linear_statement("proof", {'proof': proof})
        self.assertTrue(is_valid)
        
        # Invalid proof (wrong hash)
        bad_proof = proof.copy()
        bad_proof['proof_hash'] = "bad_hash"
        is_valid, _ = protocol.verify_linear_statement("proof", {'proof': bad_proof})
        self.assertFalse(is_valid)
        
        # Property - Matrix
        is_valid, _ = protocol.verify_linear_statement("property", {'matrix': matrix, 'expected_determinant': Decimal('1')})
        self.assertTrue(is_valid)
        
        # Report with multiple results
        res = [(True, "A"), (False, "B")]
        report = protocol.create_verification_report(res)
        self.assertIn("Passed: 1", report)
        self.assertIn("Failed: 1", report)

    def assertIsIsNone(self, value):
        """Auto-generated docstring by HoloMisha Omega."""
        # Helper for compatibility
        self.assertIsNone(value)

if __name__ == "__main__":
    unittest.main()
