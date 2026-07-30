"""
TestConstitutionVerifier — ІСТИНІ 4-Level Constitution Verifier (Session 179)

Tests for:
  - CONSTITUTION mapping       — all 8 attack types at correct levels
  - ConstitutionVerifier        — level_of(), verify(), describe()
  - ConstitutionReport          — verdict, proof_seal, harmonic_score, to_dict()
  - Level scores                — max severity per level, zero if unviolated
  - Integration                 — with OracleSyntheticAgent findings

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""

import importlib.util
import os
import unittest

# ---------------------------------------------------------------------------
# Load modules from core/
# ---------------------------------------------------------------------------

_SERVER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CORE_DIR   = os.path.join(_SERVER_DIR, "core")


def _load(name: str):
    path = os.path.join(_CORE_DIR, f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    mod  = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
    spec.loader.exec_module(mod)                    # type: ignore[union-attr]
    return mod


_cv_mod      = _load("constitution_verifier")
_oracle_mod  = _load("oracle_agent")

ConstitutionVerifier = _cv_mod.ConstitutionVerifier
ConstitutionReport   = _cv_mod.ConstitutionReport
CONSTITUTION         = _cv_mod.CONSTITUTION
LEVEL_NAMES          = _cv_mod.LEVEL_NAMES
OracleSyntheticAgent = _oracle_mod.OracleSyntheticAgent

# ---------------------------------------------------------------------------
# Sample code fixture (same as oracle tests)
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
# TestConstitutionLevelMapping (5 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestConstitutionLevelMapping(unittest.TestCase):

    def setUp(self):
        self.v = ConstitutionVerifier()

    def test_level1_attack_type(self):
        """zero_state_integrity_loss → Level 1."""
        self.assertEqual(self.v.level_of("zero_state_integrity_loss"), 1)

    def test_level2_attack_types(self):
        """null_pointer_dereference + memory_boundary_breach → Level 2."""
        self.assertEqual(self.v.level_of("null_pointer_dereference"), 2)
        self.assertEqual(self.v.level_of("memory_boundary_breach"), 2)

    def test_level3_attack_types(self):
        """logic_invariant_violation / predicate_inconsistency / integer_overflow_risk → Level 3."""
        self.assertEqual(self.v.level_of("logic_invariant_violation"), 3)
        self.assertEqual(self.v.level_of("predicate_inconsistency"), 3)
        self.assertEqual(self.v.level_of("integer_overflow_risk"), 3)

    def test_level4_attack_types(self):
        """infinite_loop_risk / race_condition_pattern → Level 4."""
        self.assertEqual(self.v.level_of("infinite_loop_risk"), 4)
        self.assertEqual(self.v.level_of("race_condition_pattern"), 4)

    def test_unknown_attack_type_returns_zero(self):
        """Unknown attack type must return 0."""
        self.assertEqual(self.v.level_of("completely_unknown_type"), 0)
        self.assertEqual(self.v.level_of(""), 0)


# ════════════════════════════════════════════════════════════════════════════
# TestConstitutionVerdict (5 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestConstitutionVerdict(unittest.TestCase):

    def setUp(self):
        self.v = ConstitutionVerifier()

    def _finding(self, ftype: str, severity: float = 0.5) -> dict:
        return {"finding_type": ftype, "severity": severity}

    def test_empty_findings_constitutional(self):
        """Empty findings list → CONSTITUTIONAL."""
        report = self.v.verify([])
        self.assertEqual(report.verdict, "CONSTITUTIONAL")
        self.assertEqual(report.primary_violation_level, 0)

    def test_only_l4_violation(self):
        """Only Level 4 violation → LEVEL_4_VIOLATED."""
        report = self.v.verify([self._finding("infinite_loop_risk")])
        self.assertEqual(report.verdict, "LEVEL_4_VIOLATED")
        self.assertEqual(report.primary_violation_level, 4)

    def test_only_l3_violation(self):
        """Only Level 3 violation → LEVEL_3_VIOLATED."""
        report = self.v.verify([self._finding("integer_overflow_risk")])
        self.assertEqual(report.verdict, "LEVEL_3_VIOLATED")

    def test_l2_overrides_l4(self):
        """Level 2 + Level 4 violations → LEVEL_2_VIOLATED (min level wins)."""
        findings = [
            self._finding("memory_boundary_breach", 0.6),
            self._finding("infinite_loop_risk", 0.9),
        ]
        report = self.v.verify(findings)
        self.assertEqual(report.verdict, "LEVEL_2_VIOLATED")
        self.assertEqual(report.primary_violation_level, 2)

    def test_l1_overrides_all(self):
        """Level 1 violation always takes precedence → LEVEL_1_VIOLATED."""
        findings = [
            self._finding("zero_state_integrity_loss", 0.3),
            self._finding("memory_boundary_breach", 0.9),
            self._finding("integer_overflow_risk", 0.8),
            self._finding("infinite_loop_risk", 0.95),
        ]
        report = self.v.verify(findings)
        self.assertEqual(report.verdict, "LEVEL_1_VIOLATED")
        self.assertEqual(report.primary_violation_level, 1)


# ════════════════════════════════════════════════════════════════════════════
# TestConstitutionReport (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestConstitutionReport(unittest.TestCase):

    def setUp(self):
        self.v = ConstitutionVerifier()
        self.report = self.v.verify([
            {"finding_type": "integer_overflow_risk", "severity": 0.7},
        ])

    def test_report_has_required_fields(self):
        """to_dict() must contain all required fields."""
        d = self.report.to_dict()
        required = {
            "verdict", "primary_violation_level", "level_scores",
            "violations_by_level", "total_findings", "harmonic_score",
            "proof_seal", "deterministic",
        }
        self.assertTrue(required.issubset(d.keys()), f"Missing: {required - d.keys()}")

    def test_proof_seal_is_64_char_hex(self):
        """proof_seal must be a 64-character hex string (SHA-256)."""
        seal = self.report.proof_seal
        self.assertEqual(len(seal), 64)
        int(seal, 16)   # raises ValueError if not valid hex

    def test_deterministic_flag_true(self):
        """ConstitutionReport.deterministic must be True."""
        self.assertTrue(self.report.deterministic)

    def test_harmonic_score_in_unit_interval(self):
        """harmonic_score must be in [0, 1)."""
        h = self.report.harmonic_score
        self.assertGreaterEqual(h, 0.0)
        self.assertLess(h, 1.0)


# ════════════════════════════════════════════════════════════════════════════
# TestConstitutionLevelScores (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestConstitutionLevelScores(unittest.TestCase):

    def setUp(self):
        self.v = ConstitutionVerifier()

    def test_level_scores_has_all_four_keys(self):
        """level_scores dict must have keys {1, 2, 3, 4}."""
        report = self.v.verify([])
        self.assertEqual(set(report.level_scores.keys()), {1, 2, 3, 4})

    def test_max_severity_used_per_level(self):
        """level_scores[level] == max severity among findings at that level."""
        findings = [
            {"finding_type": "integer_overflow_risk", "severity": 0.4},
            {"finding_type": "predicate_inconsistency", "severity": 0.9},  # also L3
            {"finding_type": "infinite_loop_risk", "severity": 0.6},
        ]
        report = self.v.verify(findings)
        self.assertAlmostEqual(report.level_scores[3], 0.9, places=9)
        self.assertAlmostEqual(report.level_scores[4], 0.6, places=9)

    def test_unviolated_levels_have_zero_score(self):
        """Levels with no violations must have score 0.0."""
        report = self.v.verify([
            {"finding_type": "integer_overflow_risk", "severity": 0.5},
        ])
        self.assertEqual(report.level_scores[1], 0.0)
        self.assertEqual(report.level_scores[2], 0.0)
        self.assertEqual(report.level_scores[4], 0.0)

    def test_all_level_scores_in_unit_range(self):
        """All level_scores values must be in [0.0, 1.0]."""
        oracle = OracleSyntheticAgent(seed=0xCAFEBABE)
        findings = oracle.generate_findings(_SAMPLE_CODE)
        report = self.v.verify(findings)
        for lvl, score in report.level_scores.items():
            self.assertGreaterEqual(score, 0.0, f"Negative score at level {lvl}")
            self.assertLessEqual(score, 1.0, f"Score > 1.0 at level {lvl}")


# ════════════════════════════════════════════════════════════════════════════
# TestConstitutionIntegration (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestConstitutionIntegration(unittest.TestCase):

    def setUp(self):
        self.v = ConstitutionVerifier()
        self.oracle = OracleSyntheticAgent(seed=0xDEAD_BEEF)

    def test_oracle_findings_yield_valid_report(self):
        """Verifying real Oracle findings must return a non-empty valid report."""
        findings = self.oracle.generate_findings(_SAMPLE_CODE)
        self.assertGreater(len(findings), 0)
        report = self.v.verify(findings)
        self.assertIn(report.verdict, {
            "CONSTITUTIONAL",
            "LEVEL_1_VIOLATED", "LEVEL_2_VIOLATED",
            "LEVEL_3_VIOLATED", "LEVEL_4_VIOLATED",
        })
        self.assertEqual(report.total_findings, len(findings))

    def test_empty_is_constitutional(self):
        """Empty findings → CONSTITUTIONAL with all level_scores == 0.0."""
        report = self.v.verify([])
        self.assertEqual(report.verdict, "CONSTITUTIONAL")
        for score in report.level_scores.values():
            self.assertEqual(score, 0.0)

    def test_describe_has_required_keys(self):
        """describe() must contain required diagnostic keys."""
        desc = self.v.describe()
        required = {"verifier", "levels", "constitution", "verdict_logic",
                    "proof_seal", "deterministic"}
        self.assertTrue(required.issubset(desc.keys()), f"Missing: {required - desc.keys()}")
        self.assertTrue(desc["deterministic"])

    def test_to_dict_is_serializable_structure(self):
        """to_dict() must return only built-in types (for JSON serialisation)."""
        findings = self.oracle.generate_findings(_SAMPLE_CODE)
        report = self.v.verify(findings)
        d = report.to_dict()
        self.assertIsInstance(d["verdict"], str)
        self.assertIsInstance(d["level_scores"], dict)
        self.assertIsInstance(d["total_findings"], int)
        self.assertIsInstance(d["harmonic_score"], float)
        self.assertIsInstance(d["proof_seal"], str)

    def test_proof_seal_deterministic(self):
        """Same findings → same proof_seal across two ConstitutionVerifier instances."""
        findings = self.oracle.generate_findings(_SAMPLE_CODE)
        v1 = ConstitutionVerifier()
        v2 = ConstitutionVerifier()
        r1 = v1.verify(findings)
        r2 = v2.verify(findings)
        self.assertEqual(r1.proof_seal, r2.proof_seal)
        self.assertEqual(r1.verdict, r2.verdict)

    def test_violations_by_level_contains_all_levels(self):
        """violations_by_level dict must always have keys {1, 2, 3, 4}."""
        report = self.v.verify([])
        self.assertEqual(set(report.violations_by_level.keys()), {1, 2, 3, 4})


if __name__ == "__main__":
    unittest.main(verbosity=2)
