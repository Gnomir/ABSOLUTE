"""
TestOracleAgent — OracleSyntheticAgent Phase 0 (Session 178)

Tests for:
  - AttackScenario         — to_finding(), required keys, flags
  - OracleSyntheticAgent   — determinism, severity bounds, Bayesian confidence,
                             FxHash state machine, φ-witness, pipeline integration
  - SelfHealingPipeline    — Phase 0 integration via code_text parameter

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""

import importlib.util
import os
import unittest
from decimal import Decimal

# ---------------------------------------------------------------------------
# Load oracle_agent and precognition from core/
# ---------------------------------------------------------------------------

_SERVER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CORE_DIR   = os.path.join(_SERVER_DIR, "core")


def _load(name: str):
    path = os.path.join(_CORE_DIR, f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    mod  = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
    spec.loader.exec_module(mod)                    # type: ignore[union-attr]
    return mod


_oracle_mod = _load("oracle_agent")
_precog_mod = _load("precognition")

OracleSyntheticAgent = _oracle_mod.OracleSyntheticAgent
AttackScenario       = _oracle_mod.AttackScenario
_ATTACK_TYPES        = _oracle_mod._ATTACK_TYPES
fractal_depth        = _precog_mod.fractal_depth

# ---------------------------------------------------------------------------
# Test code fixture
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
""" * 10   # ~750 chars — enough for fractal_depth(750)=6+


# ════════════════════════════════════════════════════════════════════════════
# TestAttackScenario (3 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestAttackScenario(unittest.TestCase):

    def _make_scenario(self):
        return AttackScenario(
            scenario_id         = "deadbeef12345678",
            attack_type         = "logic_invariant_violation",
            target_position     = 42,
            severity            = 0.75,
            bayesian_confidence = 0.85,
            phi_witness         = 0.618,
            proof_hash          = "a" * 64,
        )

    def test_to_finding_has_required_keys(self):
        """to_finding() must contain all required adapter_result keys."""
        finding = self._make_scenario().to_finding()
        required = {
            "source", "finding_type", "severity", "confidence",
            "position", "phi_witness", "proof_hash", "deterministic", "synthetic",
        }
        self.assertTrue(required.issubset(finding.keys()), f"Missing keys: {required - finding.keys()}")

    def test_to_finding_synthetic_flag_true(self):
        """synthetic flag must be True for Oracle-generated findings."""
        finding = self._make_scenario().to_finding()
        self.assertTrue(finding["synthetic"])
        self.assertEqual(finding["source"], "OracleSyntheticAgent")

    def test_deterministic_flag_true(self):
        """AttackScenario.deterministic must be True."""
        self.assertTrue(self._make_scenario().deterministic)


# ════════════════════════════════════════════════════════════════════════════
# TestOracleSyntheticAgent (17 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestOracleSyntheticAgent(unittest.TestCase):

    def setUp(self):
        self.oracle = OracleSyntheticAgent(seed=0xCAFEBABE_DEADBEEF)

    def test_instantiation_default_seed(self):
        """OracleSyntheticAgent() instantiates without error."""
        agent = OracleSyntheticAgent()
        self.assertIsNotNone(agent)

    def test_generate_scenarios_empty_code_returns_empty(self):
        """Empty code_text → empty scenario list."""
        self.assertEqual(self.oracle.generate_scenarios(""), [])

    def test_generate_scenarios_returns_list_of_attack_scenarios(self):
        """generate_scenarios returns list of AttackScenario instances."""
        scenarios = self.oracle.generate_scenarios(_SAMPLE_CODE)
        self.assertIsInstance(scenarios, list)
        self.assertGreater(len(scenarios), 0)
        for s in scenarios:
            self.assertIsInstance(s, AttackScenario)

    def test_scenarios_count_equals_fractal_depth(self):
        """Number of scenarios == fractal_depth(len(code)) when no max."""
        scenarios = self.oracle.generate_scenarios(_SAMPLE_CODE)
        expected_depth = fractal_depth(len(_SAMPLE_CODE))
        self.assertEqual(len(scenarios), expected_depth)

    def test_generate_scenarios_deterministic_same_seed(self):
        """Same seed + same code → identical scenario list."""
        oracle1 = OracleSyntheticAgent(seed=0x1234)
        oracle2 = OracleSyntheticAgent(seed=0x1234)
        s1 = oracle1.generate_scenarios(_SAMPLE_CODE)
        s2 = oracle2.generate_scenarios(_SAMPLE_CODE)
        ids1 = [s.scenario_id for s in s1]
        ids2 = [s.scenario_id for s in s2]
        self.assertEqual(ids1, ids2, "Different oracle instances with same seed must produce identical scenarios")

    def test_generate_scenarios_different_seed_different_results(self):
        """Different seeds → different scenario sets."""
        oracle_a = OracleSyntheticAgent(seed=0xAAAA)
        oracle_b = OracleSyntheticAgent(seed=0xBBBB)
        sa = oracle_a.generate_scenarios(_SAMPLE_CODE)
        sb = oracle_b.generate_scenarios(_SAMPLE_CODE)
        attack_types_a = [s.attack_type for s in sa]
        attack_types_b = [s.attack_type for s in sb]
        # With different seeds the sequences MUST diverge
        self.assertNotEqual(attack_types_a, attack_types_b)

    def test_scenarios_sorted_by_severity_descending(self):
        """Scenarios must be sorted highest severity first."""
        scenarios = self.oracle.generate_scenarios(_SAMPLE_CODE)
        for i in range(len(scenarios) - 1):
            self.assertGreaterEqual(
                scenarios[i].severity, scenarios[i + 1].severity,
                f"Scenario {i} severity {scenarios[i].severity} < scenario {i+1} {scenarios[i+1].severity}"
            )

    def test_scenario_severity_in_unit_range(self):
        """All severity values in [0.0, 1.0]."""
        for s in self.oracle.generate_scenarios(_SAMPLE_CODE):
            self.assertGreaterEqual(s.severity, 0.0)
            self.assertLessEqual(s.severity, 1.0)

    def test_scenario_attack_type_is_valid(self):
        """All attack_type values from the defined set."""
        valid_types = set(_ATTACK_TYPES)
        for s in self.oracle.generate_scenarios(_SAMPLE_CODE):
            self.assertIn(s.attack_type, valid_types)

    def test_scenario_phi_witness_in_unit_interval(self):
        """All phi_witness values in (0, 1)."""
        for s in self.oracle.generate_scenarios(_SAMPLE_CODE):
            self.assertGreater(s.phi_witness, 0.0)
            self.assertLess(s.phi_witness, 1.0)

    def test_scenario_target_position_within_code_bounds(self):
        """All target_position values in [0, len(code)-1]."""
        n = len(_SAMPLE_CODE)
        for s in self.oracle.generate_scenarios(_SAMPLE_CODE):
            self.assertGreaterEqual(s.target_position, 0)
            self.assertLess(s.target_position, n)

    def test_bayesian_confidence_in_range(self):
        """All bayesian_confidence values in [1e-12, 1-1e-12]."""
        eps = 1e-12
        for s in self.oracle.generate_scenarios(_SAMPLE_CODE):
            self.assertGreaterEqual(s.bayesian_confidence, eps)
            self.assertLessEqual(s.bayesian_confidence, 1.0 - eps)

    def test_proof_hash_is_64_char_hex(self):
        """proof_hash must be a 64-character hex string (SHA-256)."""
        for s in self.oracle.generate_scenarios(_SAMPLE_CODE):
            self.assertEqual(len(s.proof_hash), 64)
            int(s.proof_hash, 16)   # raises ValueError if not hex

    def test_generate_findings_compatible_format(self):
        """generate_findings() returns JudgeAdapter-compatible dicts."""
        findings = self.oracle.generate_findings(_SAMPLE_CODE)
        required = {"source", "finding_type", "severity", "confidence", "position"}
        for f in findings:
            self.assertTrue(required.issubset(f.keys()))

    def test_max_scenarios_respected(self):
        """max_scenarios=2 returns at most 2 scenarios."""
        scenarios = self.oracle.generate_scenarios(_SAMPLE_CODE, max_scenarios=2)
        self.assertLessEqual(len(scenarios), 2)

    def test_reset_resets_prior(self):
        """After reset(), Bayesian prior returns to 0.5."""
        # Run scan to shift prior
        self.oracle.generate_scenarios(_SAMPLE_CODE)
        # Reset
        self.oracle.reset()
        self.assertEqual(self.oracle._prior, Decimal("0.5"))

    def test_describe_contains_required_keys(self):
        """describe() returns dict with required diagnostic keys."""
        desc = self.oracle.describe()
        required = {"agent", "role", "algorithm", "deterministic", "complexity", "precision"}
        self.assertTrue(required.issubset(desc.keys()))
        self.assertTrue(desc["deterministic"])
        self.assertEqual(desc["complexity"], "O(√N)")


# ════════════════════════════════════════════════════════════════════════════
# TestOraclePipelineIntegration (1 test)
# ════════════════════════════════════════════════════════════════════════════

class TestOraclePipelineIntegration(unittest.TestCase):

    def test_pipeline_phase0_activated_with_code_text(self):
        """
        SelfHealingPipeline.run(code_text=...) must activate Phase 0 Oracle
        and return phase0_oracle key + complexity="O(√N)".
        """
        pipeline_path = os.path.join(_CORE_DIR, "self_healing_pipeline.py")
        spec = importlib.util.spec_from_file_location("self_healing_pipeline", pipeline_path)
        pipeline_mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        spec.loader.exec_module(pipeline_mod)                   # type: ignore[union-attr]

        SHP = pipeline_mod.SelfHealingPipeline

        pipeline = SHP()
        result = pipeline.run(code_text=_SAMPLE_CODE)

        # When Oracle is available, phase0_oracle key must be present
        if pipeline_mod._HAS_ORACLE:
            self.assertIn("phase0_oracle", result,
                          "phase0_oracle key missing when code_text provided")
            self.assertEqual(result["complexity"], "O(√N)")
            phase0 = result["phase0_oracle"]
            self.assertEqual(phase0["phase"], "OracleSyntheticAgent")
            self.assertGreater(phase0["scenarios_count"], 0)
        else:
            # Oracle unavailable → no phase0_oracle, complexity stays O(N)
            self.assertNotIn("phase0_oracle", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
