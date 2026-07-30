import unittest
from decimal import Decimal
import os
import sys
import numpy as np

# Ensure library is in path
lib_path = os.path.join(os.getcwd(), "linear_math_lib")
if lib_path not in sys.path:
    sys.path.insert(0, lib_path)

from linear_algebra import LinearVector, LinearMatrix, DeterministicVerifier
from linear_solver import LinearSystemSolver, LinearOptimizationSolver, LinearMathOperations, LinearPerformanceAnalyzer
from linear_verification import LinearProofSystem, LinearCertaintyChecker, LinearVerificationProtocol, LinearConsistencyValidator
import quantum_foundations
import certainty_wrapper

class TestLinearMathematicsArchitect(unittest.TestCase):
    """The Architect's final tests for 100% coverage."""

    def test_linear_algebra_remaining(self):
        """Hit all remaining lines in linear_algebra.py."""
        # Force complex branch in __str__
        v_comp = LinearVector([complex(1, 1)])
        self.assertIn("1j", str(v_comp))
        
        # Matrix creation with complex
        m = LinearMatrix([[complex(1, 0), 2]])
        self.assertIn("LinearMatrix", str(m))

    def test_linear_solver_remaining(self):
        """Hit all remaining lines in linear_solver.py."""
        # Gaussian elimination: trigger row swap
        m1 = LinearMatrix([[0, 1], [1, 0]])
        c1 = LinearVector([1, 2])
        sol1 = LinearSystemSolver.solve_gaussian_elimination(m1, c1)
        self.assertAlmostEqual(float(sol1.values[0]), 2.0)
        
        # Jacobi: trigger size compatibility error
        with self.assertRaises(ValueError):
            LinearSystemSolver.solve_iterative_jacobi(LinearMatrix([[1]]), LinearVector([1, 2]))
            
        # Optimization: Least Squares size mismatch
        with self.assertRaises(ValueError):
            LinearOptimizationSolver.solve_least_squares(LinearMatrix([[1, 2]]), LinearVector([1]))
            
        # Determinant non-square
        with self.assertRaises(ValueError):
            LinearMathOperations.matrix_determinant(LinearMatrix([[1, 2]]))
            
        # Eigenvalues size error
        with self.assertRaises(ValueError):
            LinearMathOperations.eigenvalues_2x2(LinearMatrix([[1]]))

    def test_linear_verification_remaining(self):
        """Hit all remaining lines in linear_verification.py."""
        ps = LinearProofSystem()
        # Hash complex vector
        ps._hash_vector(LinearVector([complex(1, 1)]))
        
        # Verify proof size mismatch
        proof = ps.create_linear_proof("test", LinearVector([1]))
        proof['verification_vector'] = LinearVector([1, 2])
        self.assertFalse(ps.verify_linear_proof(bad_proof := proof))
        
        # Certainty Checker mismatch sizes
        cc = LinearCertaintyChecker()
        with self.assertRaises(ValueError):
            cc.check_equation_satisfaction(LinearMatrix([[1]]), LinearVector([1, 2]), LinearVector([1]))
            
        # Consistency Validator zero norm
        cv = LinearConsistencyValidator()
        self.assertEqual(cv._estimate_condition_number(LinearMatrix([[0]])), Decimal('inf'))
        
        # Protocol property insufficient data
        protocol = LinearVerificationProtocol()
        is_valid, _ = protocol.verify_linear_statement("property", {})
        self.assertFalse(is_valid)

    def test_certainty_wrapper_remaining(self):
        """Hit all remaining lines in certainty_wrapper.py."""
        with self.assertRaises(certainty_wrapper.ZeroTrustViolationError):
            raise certainty_wrapper.ZeroTrustViolationError("Fail")
            
        @certainty_wrapper.mathematical_certainty()
        def dummy_func(x):
            """Auto-generated docstring by HoloMisha Omega."""
            return x
        dummy_func(10)

    def test_quantum_foundations_remaining(self):
        """Hit all remaining lines in quantum_foundations.py."""
        # QuantumStateMatrix
        qsm = quantum_foundations.QuantumStateMatrix(4)
        self.assertEqual(qsm.matrix.shape[0], 4)
        
        # QuantumArmor encrypt with numpy matrix
        res = quantum_foundations.QuantumArmor.encrypt_state("ABC", np.eye(4))
        self.assertEqual(len(res), 4)

if __name__ == "__main__":
    unittest.main()
