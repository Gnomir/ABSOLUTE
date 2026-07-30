"""
TestSacredGeometry — SacredGeometryOperator (Session 179)

Tests for:
  - sacred_constants()         — precision, normalization, completeness
  - harmonic_score()           — bounds, monotonicity, determinism
  - golden_partition()         — sum, φ-ratio for large n, edge cases
  - SacredGeometryOperator     — describe keys, sacred_seal 64-hex

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""

import importlib.util
import math
import os
import unittest

# ---------------------------------------------------------------------------
# Load sacred_geometry from core/
# ---------------------------------------------------------------------------

_SERVER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CORE_DIR   = os.path.join(_SERVER_DIR, "core")


def _load(name: str):
    path = os.path.join(_CORE_DIR, f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    mod  = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
    spec.loader.exec_module(mod)                    # type: ignore[union-attr]
    return mod


_sg = _load("sacred_geometry")

sacred_constants      = _sg.sacred_constants
harmonic_score        = _sg.harmonic_score
golden_partition      = _sg.golden_partition
SacredGeometryOperator = _sg.SacredGeometryOperator

_PHI = (1.0 + math.sqrt(5.0)) / 2.0
_PSI = _PHI - 1.0


# ════════════════════════════════════════════════════════════════════════════
# TestSacredConstants (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestSacredConstants(unittest.TestCase):

    def setUp(self):
        self.c = sacred_constants()

    def test_phi_precision(self):
        """φ must match golden ratio to 1e-9."""
        self.assertAlmostEqual(self.c["phi"], (1.0 + math.sqrt(5.0)) / 2.0, places=9)

    def test_psi_equals_inverse_phi(self):
        """ψ = 1/φ within 1e-12."""
        self.assertAlmostEqual(self.c["psi"], 1.0 / self.c["phi"], places=12)

    def test_weights_sum_to_one(self):
        """w_φ + w_π + w_e must equal 1.0 within 1e-12."""
        total = self.c["w_phi"] + self.c["w_pi"] + self.c["w_e"]
        self.assertAlmostEqual(total, 1.0, places=12)

    def test_sacred_sum_is_phi_plus_pi_plus_e(self):
        """sacred_sum == φ + π + e within 1e-12."""
        expected = self.c["phi"] + self.c["pi"] + self.c["e"]
        self.assertAlmostEqual(self.c["sacred_sum"], expected, places=12)


# ════════════════════════════════════════════════════════════════════════════
# TestHarmonicScore (5 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestHarmonicScore(unittest.TestCase):

    def test_zero_returns_zero(self):
        """harmonic_score(0) == 0.0."""
        self.assertEqual(harmonic_score(0), 0.0)

    def test_negative_returns_zero(self):
        """harmonic_score(-5) == 0.0."""
        self.assertEqual(harmonic_score(-5), 0.0)

    def test_positive_n_returns_positive(self):
        """harmonic_score(n) > 0 for any n ≥ 1."""
        for n in [1, 2, 5, 10, 100, 1000]:
            self.assertGreater(harmonic_score(n), 0.0, f"Failed for n={n}")

    def test_bounded_below_one(self):
        """harmonic_score(n) < 1.0 for all finite n."""
        for n in [1, 10, 100, 1_000, 1_000_000]:
            s = harmonic_score(n)
            self.assertLess(s, 1.0, f"Score {s} ≥ 1.0 for n={n}")

    def test_monotone_increasing(self):
        """Larger n must have strictly higher harmonic score."""
        ns = [1, 10, 100, 1000, 10_000]
        scores = [harmonic_score(n) for n in ns]
        for i in range(len(scores) - 1):
            self.assertGreater(
                scores[i + 1], scores[i],
                f"harmonic_score({ns[i+1]})={scores[i+1]} ≤ harmonic_score({ns[i]})={scores[i]}"
            )

    def test_deterministic(self):
        """Same n must return identical score across multiple calls."""
        for n in [7, 42, 999]:
            s1 = harmonic_score(n)
            s2 = harmonic_score(n)
            self.assertEqual(s1, s2, f"Non-deterministic at n={n}")


# ════════════════════════════════════════════════════════════════════════════
# TestGoldenPartition (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestGoldenPartition(unittest.TestCase):

    def test_zero_returns_zero_pair(self):
        """golden_partition(0) == (0, 0)."""
        self.assertEqual(golden_partition(0), (0, 0))

    def test_sums_to_n(self):
        """major + minor == n for all tested values."""
        for n in [1, 2, 5, 10, 100, 999, 1000]:
            major, minor = golden_partition(n)
            self.assertEqual(major + minor, n, f"Sum mismatch at n={n}")

    def test_large_n_major_greater_than_minor(self):
        """For n ≥ 5: major > minor (golden section property)."""
        for n in [5, 10, 100, 1000, 10_000]:
            major, minor = golden_partition(n)
            self.assertGreater(major, minor, f"major <= minor at n={n}")

    def test_large_n_ratio_near_phi(self):
        """For n=1000: minor/major ≈ ψ within 2%."""
        major, minor = golden_partition(1000)
        ratio = minor / major
        self.assertAlmostEqual(ratio, _PSI, delta=0.02,
                               msg=f"minor/major={ratio} not near ψ={_PSI}")


# ════════════════════════════════════════════════════════════════════════════
# TestSacredGeometryOperator (2 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestSacredGeometryOperator(unittest.TestCase):

    def setUp(self):
        self.op = SacredGeometryOperator()

    def test_describe_has_required_keys(self):
        """describe() must contain all required diagnostic keys."""
        desc = self.op.describe()
        required = {"operator", "constants", "formula", "deterministic", "stdlib_only"}
        self.assertTrue(required.issubset(desc.keys()), f"Missing: {required - desc.keys()}")
        self.assertTrue(desc["deterministic"])
        self.assertTrue(desc["stdlib_only"])

    def test_sacred_seal_is_64_char_hex(self):
        """sacred_seal() must return a 64-character hex string (SHA-256)."""
        seal = self.op.sacred_seal(0.75, 100)
        self.assertEqual(len(seal), 64)
        int(seal, 16)   # raises ValueError if not valid hex

    def test_sacred_seal_deterministic(self):
        """Same (value, n) inputs must produce identical seal."""
        seal1 = self.op.sacred_seal(0.42, 500)
        seal2 = self.op.sacred_seal(0.42, 500)
        self.assertEqual(seal1, seal2)

    def test_sacred_seal_different_inputs(self):
        """Different (value, n) must produce different seals."""
        seal1 = self.op.sacred_seal(0.42, 500)
        seal2 = self.op.sacred_seal(0.43, 500)
        self.assertNotEqual(seal1, seal2)

    def test_transcendental_weights_sum_to_one(self):
        """w_φ + w_π + w_e == 1.0."""
        w_phi, w_pi, w_e = self.op.transcendental_weights()
        self.assertAlmostEqual(w_phi + w_pi + w_e, 1.0, places=12)

    def test_operator_delegates_to_module_harmonic(self):
        """SacredGeometryOperator.harmonic_score(n) matches module-level harmonic_score(n)."""
        for n in [1, 10, 100, 1000]:
            self.assertEqual(self.op.harmonic_score(n), harmonic_score(n))

    def test_operator_delegates_to_module_partition(self):
        """SacredGeometryOperator.golden_partition(n) matches module-level golden_partition(n)."""
        for n in [0, 1, 10, 100]:
            self.assertEqual(self.op.golden_partition(n), golden_partition(n))


if __name__ == "__main__":
    unittest.main(verbosity=2)
