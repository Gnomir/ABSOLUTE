"""
TestPrecognition — φ-Fractal Depth Prediction Engine (Session 178)

Tests for:
  - fractal_depth()        — ⌊ln(N)/ln(1+φ)⌋ formula
  - phi_witness_sequence() — φ-decay Weyl-equidistributed sequence
  - phi_scan_indices()     — integer positions in [0, n)
  - PrecognitionEngine     — predict_scan_order, fractal_signature, coverage_ratio

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""

import importlib.util
import math
import os
import sys
import unittest

# ---------------------------------------------------------------------------
# Load precognition from core/
# ---------------------------------------------------------------------------

_SERVER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CORE_DIR   = os.path.join(_SERVER_DIR, "core")

spec = importlib.util.spec_from_file_location(
    "precognition", os.path.join(_CORE_DIR, "precognition.py")
)
_mod = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
spec.loader.exec_module(_mod)                   # type: ignore[union-attr]

fractal_depth        = _mod.fractal_depth
phi_witness_sequence = _mod.phi_witness_sequence
phi_scan_indices     = _mod.phi_scan_indices
PrecognitionEngine   = _mod.PrecognitionEngine
_PHI                 = _mod._PHI
_PSI                 = _mod._PSI


# ════════════════════════════════════════════════════════════════════════════
# TestFractalDepth (6 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestFractalDepth(unittest.TestCase):

    def test_fractal_depth_n1_returns_1(self):
        """fractal_depth(1) must return 1 (minimum)."""
        self.assertEqual(fractal_depth(1), 1)

    def test_fractal_depth_n10(self):
        """fractal_depth(10) == 2."""
        # ln(10)/ln(2.618) = 2.303/0.9624 ≈ 2.39 → floor=2
        self.assertEqual(fractal_depth(10), 2)

    def test_fractal_depth_n100(self):
        """fractal_depth(100) == 4."""
        # ln(100)/ln(2.618) = 4.605/0.9624 ≈ 4.79 → floor=4
        self.assertEqual(fractal_depth(100), 4)

    def test_fractal_depth_n1000(self):
        """fractal_depth(1000) == 7."""
        # ln(1000)/ln(2.618) = 6.908/0.9624 ≈ 7.18 → floor=7
        self.assertEqual(fractal_depth(1000), 7)

    def test_fractal_depth_monotone_increases(self):
        """fractal_depth must be non-decreasing as N grows."""
        sizes = [2, 5, 10, 50, 100, 500, 1000, 10000]
        depths = [fractal_depth(n) for n in sizes]
        for i in range(len(depths) - 1):
            self.assertLessEqual(
                depths[i], depths[i + 1],
                f"depth({sizes[i]})={depths[i]} > depth({sizes[i+1]})={depths[i+1]}"
            )

    def test_fractal_depth_always_positive(self):
        """fractal_depth(n) >= 1 for all tested n."""
        for n in [1, 2, 3, 5, 10, 100, 1000, 100_000]:
            self.assertGreaterEqual(fractal_depth(n), 1, f"depth({n}) < 1")


# ════════════════════════════════════════════════════════════════════════════
# TestPhiWitnessSequence (5 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestPhiWitnessSequence(unittest.TestCase):

    def test_phi_witness_length_matches_fractal_depth(self):
        """len(phi_witness_sequence(n)) == fractal_depth(n)."""
        for n in [10, 100, 1000]:
            self.assertEqual(
                len(phi_witness_sequence(n)), fractal_depth(n),
                f"length mismatch for n={n}"
            )

    def test_phi_witness_all_in_open_unit_interval(self):
        """All witnesses in (0, 1) — no out-of-range indices when multiplied by n."""
        for w in phi_witness_sequence(1000):
            self.assertGreater(w, 0.0, "witness must be > 0")
            self.assertLess(w, 1.0, "witness must be < 1")

    def test_phi_witness_first_element_approx_psi(self):
        """First witness ≈ ψ = 1/φ ≈ 0.618."""
        seq = phi_witness_sequence(100)
        self.assertAlmostEqual(seq[0], _PSI, places=12)

    def test_phi_witness_strictly_decreasing(self):
        """Sequence is strictly decreasing (geometric decay by ψ < 1)."""
        seq = phi_witness_sequence(1000)
        for i in range(len(seq) - 1):
            self.assertGreater(
                seq[i], seq[i + 1],
                f"seq[{i}]={seq[i]} <= seq[{i+1}]={seq[i+1]}"
            )

    def test_phi_witness_deterministic(self):
        """Same n → identical sequence on repeated calls."""
        seq1 = phi_witness_sequence(500)
        seq2 = phi_witness_sequence(500)
        self.assertEqual(seq1, seq2)


# ════════════════════════════════════════════════════════════════════════════
# TestPhiScanIndices (3 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestPhiScanIndices(unittest.TestCase):

    def test_scan_indices_all_within_bounds(self):
        """All scan indices in [0, n-1] for various n."""
        for n in [1, 5, 10, 100, 1000]:
            indices = phi_scan_indices(n)
            for idx in indices:
                self.assertGreaterEqual(idx, 0, f"idx={idx} < 0 for n={n}")
                self.assertLess(idx, n, f"idx={idx} >= n={n}")

    def test_scan_indices_length_equals_fractal_depth(self):
        """len(phi_scan_indices(n)) == fractal_depth(n)."""
        for n in [10, 100, 500]:
            self.assertEqual(len(phi_scan_indices(n)), fractal_depth(n))

    def test_scan_indices_empty_for_zero(self):
        """phi_scan_indices(0) returns empty list."""
        self.assertEqual(phi_scan_indices(0), [])


# ════════════════════════════════════════════════════════════════════════════
# TestPrecognitionEngine (6 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestPrecognitionEngine(unittest.TestCase):

    def setUp(self):
        self.engine = PrecognitionEngine()

    def test_predict_scan_order_empty_string(self):
        """predict_scan_order('') returns []."""
        self.assertEqual(self.engine.predict_scan_order(""), [])

    def test_predict_scan_order_within_bounds(self):
        """All scan indices within [0, len(code)-1]."""
        code = "def foo():\n    return 42\n"
        n = len(code)
        for idx in self.engine.predict_scan_order(code):
            self.assertGreaterEqual(idx, 0)
            self.assertLess(idx, n)

    def test_predict_scan_order_deterministic(self):
        """Same code → same scan order every call."""
        code = "x = 1 + 2\n" * 50
        order1 = self.engine.predict_scan_order(code)
        order2 = self.engine.predict_scan_order(code)
        self.assertEqual(order1, order2)

    def test_fractal_signature_deterministic(self):
        """Same text → identical SHA-256 fractal_signature."""
        text = "hello world " * 100
        sig1 = self.engine.fractal_signature(text)
        sig2 = self.engine.fractal_signature(text)
        self.assertEqual(sig1, sig2)
        self.assertEqual(len(sig1), 64)   # SHA-256 hex = 64 chars

    def test_fractal_signature_different_texts_differ(self):
        """Different texts → different signatures."""
        sig1 = self.engine.fractal_signature("abc" * 100)
        sig2 = self.engine.fractal_signature("xyz" * 100)
        self.assertNotEqual(sig1, sig2)

    def test_coverage_ratio_between_zero_and_one(self):
        """coverage_ratio(n) in (0, 1) for all tested n."""
        for n in [10, 100, 1000, 100_000]:
            ratio = self.engine.coverage_ratio(n)
            self.assertGreater(ratio, 0.0, f"coverage({n}) <= 0")
            self.assertLess(ratio, 1.0, f"coverage({n}) >= 1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
