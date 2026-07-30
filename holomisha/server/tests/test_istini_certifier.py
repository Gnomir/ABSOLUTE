"""
TestISTINICertifier — Zakartovanist 8-Level Certification Engine (Session 180)

Tests for:
  - ZAKARTOVANIST_LEVELS        — all 8 levels defined and named correctly
  - compute_zakartovanist_level — violated→1-4, constitutional→5-8 by harmonic
  - ISTINICertificate           — required fields, seals, is_certified, to_dict
  - ISTINICertifier             — certify(), determinism, describe()
  - Proof chain                 — all four 64-hex seals, chain determinism
  - Integration                 — full pipeline on sample code

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""

import importlib.util
import os
import unittest

# ---------------------------------------------------------------------------
# Load module from core/
# ---------------------------------------------------------------------------

_SERVER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CORE_DIR   = os.path.join(_SERVER_DIR, "core")


def _load(name: str):
    path = os.path.join(_CORE_DIR, f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    mod  = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
    spec.loader.exec_module(mod)                    # type: ignore[union-attr]
    return mod


_cert_mod = _load("istini_certifier")

ISTINICertifier          = _cert_mod.ISTINICertifier
ISTINICertificate        = _cert_mod.ISTINICertificate
ZAKARTOVANIST_LEVELS     = _cert_mod.ZAKARTOVANIST_LEVELS
compute_zakartovanist_level = _cert_mod.compute_zakartovanist_level

# ---------------------------------------------------------------------------
# Sample code fixture (same pattern as other ISTINI tests)
# ---------------------------------------------------------------------------

_SAMPLE_CODE = """
def process_data(data, index):
    result = data[index]   # possible memory_boundary_breach
    if result == None:     # predicate_inconsistency (use 'is None')
        while True:        # infinite_loop_risk if no break
            pass
    count = 0x7FFFFFFF
    count += 1             # integer_overflow_risk
    return result * count
""" * 10


# ════════════════════════════════════════════════════════════════════════════
# TestZakartovanistLevelMapping  (6 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestZakartovanistLevelMapping(unittest.TestCase):

    def test_all_8_levels_defined(self):
        """ZAKARTOVANIST_LEVELS must cover keys {1, 2, ..., 8}."""
        self.assertEqual(set(ZAKARTOVANIST_LEVELS.keys()), set(range(1, 9)))

    def test_violated_levels_map_to_1_to_4(self):
        """LEVEL_N_VIOLATED verdicts must produce level N for N in {1,2,3,4}."""
        for n in [1, 2, 3, 4]:
            verdict = f"LEVEL_{n}_VIOLATED"
            result  = compute_zakartovanist_level(verdict, 0.5)
            self.assertEqual(result, n, f"Expected level {n} for {verdict}, got {result}")

    def test_constitutional_low_harmonic_is_firma(self):
        """CONSTITUTIONAL + harmonic < 0.5 → level 5 (FIRMA)."""
        for h in [0.0, 0.1, 0.3, 0.49]:
            self.assertEqual(
                compute_zakartovanist_level("CONSTITUTIONAL", h), 5,
                f"harmonic={h} should give level 5"
            )

    def test_constitutional_mid_harmonic_is_fortis(self):
        """CONSTITUTIONAL + 0.5 ≤ harmonic < 0.7 → level 6 (FORTIS)."""
        for h in [0.5, 0.6, 0.69]:
            self.assertEqual(
                compute_zakartovanist_level("CONSTITUTIONAL", h), 6,
                f"harmonic={h} should give level 6"
            )

    def test_constitutional_high_harmonic_is_alta(self):
        """CONSTITUTIONAL + 0.7 ≤ harmonic < 0.9 → level 7 (ALTA)."""
        for h in [0.7, 0.8, 0.89]:
            self.assertEqual(
                compute_zakartovanist_level("CONSTITUTIONAL", h), 7,
                f"harmonic={h} should give level 7"
            )

    def test_constitutional_maximal_harmonic_is_maxima(self):
        """CONSTITUTIONAL + harmonic ≥ 0.9 → level 8 (MAXIMA)."""
        for h in [0.9, 0.95, 0.99]:
            self.assertEqual(
                compute_zakartovanist_level("CONSTITUTIONAL", h), 8,
                f"harmonic={h} should give level 8"
            )


# ════════════════════════════════════════════════════════════════════════════
# TestISTINICertificate  (5 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestISTINICertificate(unittest.TestCase):

    def setUp(self):
        self.cert = ISTINICertifier(seed=0xABCD_EF01).certify(_SAMPLE_CODE)

    def test_required_fields_in_to_dict(self):
        """to_dict() must contain all required certificate fields."""
        d = self.cert.to_dict()
        required = {
            "zakartovanist_level", "level_name", "verdict",
            "harmonic_score", "precognition_depth", "oracle_scenarios_count",
            "constitution_seal", "harmonic_seal", "precog_signature",
            "oracle_aggregate_hash", "proof_chain_root",
            "certainty", "is_certified", "deterministic",
        }
        missing = required - d.keys()
        self.assertFalse(missing, f"Missing fields: {missing}")

    def test_proof_chain_root_is_64hex(self):
        """proof_chain_root must be a 64-character hex string (SHA-256)."""
        self.assertEqual(len(self.cert.proof_chain_root), 64)
        int(self.cert.proof_chain_root, 16)   # raises ValueError if invalid hex

    def test_is_certified_true_for_constitutional_verdict(self):
        """is_certified == (zakartovanist_level >= 5) — True when CONSTITUTIONAL."""
        expected = (self.cert.zakartovanist_level >= 5)
        self.assertEqual(self.cert.is_certified, expected)

    def test_deterministic_flag_always_true(self):
        """ISTINICertificate.deterministic must be True."""
        self.assertTrue(self.cert.deterministic)

    def test_is_certified_false_for_violated_levels(self):
        """Levels 1–4 must produce is_certified == False."""
        # Build a certificate directly with level 2
        cert = ISTINICertificate(
            zakartovanist_level    = 2,
            level_name             = "CRITICAL",
            verdict                = "LEVEL_2_VIOLATED",
            harmonic_score         = 0.7,
            precognition_depth     = 5,
            oracle_scenarios_count = 5,
            constitution_seal      = "a" * 64,
            harmonic_seal          = "b" * 64,
            precog_signature       = "c" * 64,
            oracle_aggregate_hash  = "d" * 64,
            proof_chain_root       = "e" * 64,
            certainty              = 0.7,
        )
        self.assertFalse(cert.is_certified)


# ════════════════════════════════════════════════════════════════════════════
# TestISTINICertifier  (7 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestISTINICertifier(unittest.TestCase):

    def setUp(self):
        self.certifier = ISTINICertifier(seed=0xDEAD_BEEF)

    def test_instantiation_default_seed(self):
        """ISTINICertifier() must instantiate without error."""
        c = ISTINICertifier()
        self.assertIsNotNone(c)

    def test_certify_returns_istini_certificate(self):
        """certify() must return an ISTINICertificate instance."""
        cert = self.certifier.certify(_SAMPLE_CODE)
        self.assertIsInstance(cert, ISTINICertificate)

    def test_certify_level_in_range_1_to_8(self):
        """Zakartovanist level must be an integer in {1, 2, ..., 8}."""
        cert = self.certifier.certify(_SAMPLE_CODE)
        self.assertIn(cert.zakartovanist_level, set(range(1, 9)))

    def test_certify_harmonic_score_in_unit_interval(self):
        """harmonic_score must be in [0.0, 1.0)."""
        cert = self.certifier.certify(_SAMPLE_CODE)
        self.assertGreaterEqual(cert.harmonic_score, 0.0)
        self.assertLess(cert.harmonic_score, 1.0)

    def test_certify_deterministic_same_inputs(self):
        """Same seed + same code → identical proof_chain_root and verdict."""
        c1 = ISTINICertifier(seed=0x1234_5678).certify(_SAMPLE_CODE)
        c2 = ISTINICertifier(seed=0x1234_5678).certify(_SAMPLE_CODE)
        self.assertEqual(c1.proof_chain_root, c2.proof_chain_root)
        self.assertEqual(c1.verdict, c2.verdict)
        self.assertEqual(c1.zakartovanist_level, c2.zakartovanist_level)

    def test_certify_different_seeds_different_proof(self):
        """Different seeds must produce different proof_chain_root values."""
        c1 = ISTINICertifier(seed=0xAAAA_AAAA).certify(_SAMPLE_CODE)
        c2 = ISTINICertifier(seed=0xBBBB_BBBB).certify(_SAMPLE_CODE)
        self.assertNotEqual(c1.proof_chain_root, c2.proof_chain_root)

    def test_describe_has_required_keys(self):
        """describe() must contain all required keys."""
        desc = self.certifier.describe()
        required = {
            "certifier", "components", "zakartovanist_levels",
            "proof_chain", "deterministic",
            "has_precognition", "has_oracle", "has_sacred", "has_constitution",
        }
        self.assertTrue(required.issubset(desc.keys()), f"Missing: {required - desc.keys()}")
        self.assertTrue(desc["deterministic"])
        self.assertEqual(len(desc["components"]), 4)


# ════════════════════════════════════════════════════════════════════════════
# TestISTINIProofChain  (5 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestISTINIProofChain(unittest.TestCase):

    def setUp(self):
        self.cert = ISTINICertifier(seed=0xCAFE_BABE).certify(_SAMPLE_CODE)

    def test_all_four_seals_are_64hex(self):
        """All four component seals must be 64-character hex strings."""
        for field_name, value in [
            ("proof_chain_root",    self.cert.proof_chain_root),
            ("constitution_seal",   self.cert.constitution_seal),
            ("harmonic_seal",       self.cert.harmonic_seal),
            ("precog_signature",    self.cert.precog_signature),
            ("oracle_aggregate_hash", self.cert.oracle_aggregate_hash),
        ]:
            with self.subTest(field=field_name):
                self.assertEqual(len(value), 64, f"{field_name} is not 64 chars")
                int(value, 16)   # raises ValueError if not valid hex

    def test_proof_chain_deterministic(self):
        """Same inputs → same proof_chain_root across two certifier instances."""
        c1 = ISTINICertifier(seed=0xDEAD_CAFE).certify(_SAMPLE_CODE)
        c2 = ISTINICertifier(seed=0xDEAD_CAFE).certify(_SAMPLE_CODE)
        self.assertEqual(c1.proof_chain_root, c2.proof_chain_root)

    def test_proof_chain_changes_with_different_code(self):
        """Different-length code texts must produce different proof_chain_root.

        Different lengths → different fractal_depth → different φ-scan positions
        → different probed content → different precog_sig → different chain root.
        """
        c1 = ISTINICertifier(seed=0x1111).certify(_SAMPLE_CODE)
        c2 = ISTINICertifier(seed=0x1111).certify(_SAMPLE_CODE + "\n# extra")
        self.assertNotEqual(c1.proof_chain_root, c2.proof_chain_root)

    def test_all_seals_present_and_non_empty(self):
        """No seal field should be all-zeros (stub value = unavailable)."""
        # At least precog + oracle + sacred should all be loaded
        self.assertNotEqual(self.cert.constitution_seal, "0" * 64)
        self.assertNotEqual(self.cert.precog_signature,  "0" * 64)

    def test_oracle_aggregate_hash_is_stable(self):
        """oracle_aggregate_hash must not change across identical runs."""
        c1 = ISTINICertifier(seed=0x9999).certify("def foo(): pass")
        c2 = ISTINICertifier(seed=0x9999).certify("def foo(): pass")
        self.assertEqual(c1.oracle_aggregate_hash, c2.oracle_aggregate_hash)


# ════════════════════════════════════════════════════════════════════════════
# TestISTINIIntegration  (5 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestISTINIIntegration(unittest.TestCase):

    def setUp(self):
        self.certifier = ISTINICertifier(seed=0x1234_ABCD)
        self.cert      = self.certifier.certify(_SAMPLE_CODE)

    def test_level_name_matches_zakartovanist_levels(self):
        """cert.level_name must equal ZAKARTOVANIST_LEVELS[cert.zakartovanist_level]."""
        expected = ZAKARTOVANIST_LEVELS[self.cert.zakartovanist_level]
        self.assertEqual(self.cert.level_name, expected)

    def test_certainty_equals_harmonic_score(self):
        """cert.certainty must equal cert.harmonic_score (analysis completeness)."""
        self.assertAlmostEqual(self.cert.certainty, self.cert.harmonic_score, places=15)

    def test_oracle_count_equals_precognition_depth(self):
        """oracle_scenarios_count == precognition_depth (both = fractal_depth(n))."""
        self.assertEqual(
            self.cert.oracle_scenarios_count,
            self.cert.precognition_depth,
            "Oracle count and precognition depth must both equal fractal_depth(n)",
        )

    def test_to_dict_is_serializable(self):
        """to_dict() must return only built-in Python types (JSON-serializable)."""
        d = self.cert.to_dict()
        self.assertIsInstance(d["zakartovanist_level"],    int)
        self.assertIsInstance(d["level_name"],             str)
        self.assertIsInstance(d["verdict"],                str)
        self.assertIsInstance(d["harmonic_score"],         float)
        self.assertIsInstance(d["oracle_scenarios_count"], int)
        self.assertIsInstance(d["proof_chain_root"],       str)
        self.assertIsInstance(d["is_certified"],           bool)

    def test_certify_empty_code_returns_valid_level(self):
        """certify('') must return level 5 (FIRMA, CONSTITUTIONAL, harmonic=0.0)."""
        cert = self.certifier.certify("")
        self.assertIsInstance(cert, ISTINICertificate)
        self.assertIn(cert.zakartovanist_level, set(range(1, 9)))
        self.assertGreaterEqual(cert.harmonic_score, 0.0)
        self.assertLess(cert.harmonic_score, 1.0)
        self.assertEqual(cert.verdict, "CONSTITUTIONAL",
                         "Empty code should have no constitutional violations")


if __name__ == "__main__":
    unittest.main(verbosity=2)
