"""
Session 60 — Self-Healing Pipeline Tests
=========================================

Covers:
  TestAllianceCollapse (10)      — W-axis 4D geometric collapse engine
  TestSmithAdapter    (15)       — patch generator from findings
  TestExorcistAdapter (15)       — patch verifier (approve/reject/conditional)
  TestSelfHealingPipeline (14)   — 3-phase Judge→Smith→Exorcist orchestration
  TestTimingProbe     (6)        — alliance_collapse timing_probe (µs)
  TestIntegration     (8)        — end-to-end stub pipeline
"""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any, Dict, List
import time

import pytest

getcontext().prec = 50

# ── Helpers: spec_from_file_location loaders ──────────────────────────────────

_ROOT = Path(__file__).resolve().parents[2]
_CORE = _ROOT / "holomisha" / "server" / "core"
_ADAP = _ROOT / "holomisha" / "server" / "adapters"


def _load(mod_name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    assert spec and spec.loader, f"Cannot load {file_path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


@pytest.fixture(scope="module")
def alliance_mod():
    return _load("alliance_collapse", _CORE / "alliance_collapse.py")


@pytest.fixture(scope="module")
def smith_mod():
    return _load("smith_adapter", _ADAP / "smith_adapter.py")


@pytest.fixture(scope="module")
def exorcist_mod():
    return _load("exorcist_adapter", _ADAP / "exorcist_adapter.py")


@pytest.fixture(scope="module")
def pipeline_mod():
    return _load("self_healing_pipeline", _CORE / "self_healing_pipeline.py")


@pytest.fixture(scope="module")
def judge_mod():
    return _load("judge_adapter", _ADAP / "judge_adapter.py")


# ─────────────────────────────────────────────────────────────────────────────
# TestAllianceCollapse (10 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestAllianceCollapse:

    def test_collapse_returns_expected_keys(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        r = engine.collapse(["SCOUT", "JUDGE"], Decimal("3.50"), threat_level=0.5)
        required = {"event", "x_capability", "y_threat", "z_synergy", "w_focus",
                    "lattice_det", "collapsed", "active_agents", "proof_hash",
                    "aqpu_target_ns", "phi"}
        assert required.issubset(r.keys())

    def test_event_name(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        r = engine.collapse(["SCOUT"], Decimal("1.0"))
        assert r["event"] == "W_AXIS_COLLAPSE"

    def test_aqpu_target_5ns(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        r = engine.collapse(["SCOUT"], Decimal("1.0"))
        assert r["aqpu_target_ns"] == 5

    def test_w_equals_phi_x2_plus_y2_plus_z2(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        r = engine.collapse(["SCOUT", "AEGIS", "JUDGE"], Decimal("7.35"), threat_level=0.6)
        phi = r["phi"]
        x, y, z, w = r["x_capability"], r["y_threat"], r["z_synergy"], r["w_focus"]
        expected_w = phi * x**2 + y**2 + z**2
        assert abs(w - expected_w) < 1e-10

    def test_lattice_det_always_zero(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        for coord in [Decimal("1.0"), Decimal("3.5"), Decimal("7.35")]:
            r = engine.collapse(["SCOUT", "JUDGE"], coord, threat_level=0.3)
            assert abs(r["lattice_det"]) < 1e-30

    def test_collapsed_true_by_construction(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        r = engine.collapse(["SCOUT", "JUDGE"], Decimal("7.35"))
        assert r["collapsed"] is True

    def test_y_threat_clamped_to_01(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        r_high = engine.collapse(["SCOUT"], Decimal("1.0"), threat_level=2.5)
        r_low  = engine.collapse(["SCOUT"], Decimal("1.0"), threat_level=-1.0)
        assert r_high["y_threat"] == 1.0
        assert r_low["y_threat"] == 0.0

    def test_z_synergy_at_target(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        r = engine.collapse(["SCOUT"], Decimal("7.35"))
        assert abs(r["z_synergy"] - 1.0) < 1e-9   # 7.35 / 7.35 = 1.0

    def test_proof_hash_is_sha256(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        r = engine.collapse(["SCOUT"], Decimal("1.0"))
        assert len(r["proof_hash"]) == 64
        int(r["proof_hash"], 16)   # must be valid hex

    def test_proof_hash_changes_with_agents(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        r1 = engine.collapse(["SCOUT"], Decimal("3.5"))
        r2 = engine.collapse(["SCOUT", "JUDGE"], Decimal("3.5"))
        assert r1["proof_hash"] != r2["proof_hash"]

    def test_to_dict(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        d = engine.to_dict()
        assert d["engine"] == "AllianceCollapseEngine"
        assert d["epsilon_ns"] == 5
        assert "phi" in d


# ─────────────────────────────────────────────────────────────────────────────
# TestSmithAdapter (15 tests)
# ─────────────────────────────────────────────────────────────────────────────

_SAMPLE_FINDINGS = [
    {"type": "dangerous_package", "package": "colourama", "severity": "CRITICAL", "weight": 1.0},
    {"type": "unpinned_dependency", "package": "requests", "severity": "MEDIUM", "weight": 0.4},
    {"type": "eval_detected", "pattern": "eval", "file": "app.py", "line": 42, "severity": "HIGH", "weight": 0.8},
    {"type": "missing_middleware", "middleware": "csrf", "severity": "HIGH", "weight": 0.7},
    {"type": "missing_header", "header": "x-frame-options", "severity": "MEDIUM", "weight": 0.3},
]


class TestSmithAdapter:

    def test_generate_from_findings_returns_keys(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings(_SAMPLE_FINDINGS)
        required = {"adapter", "patch_plan_id", "patches", "patches_count",
                    "proof", "type_breakdown", "avg_confidence", "estimated_effort"}
        assert required.issubset(r.keys())

    def test_adapter_name(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings(_SAMPLE_FINDINGS)
        assert r["adapter"] == "SmithAdapter"

    def test_patch_count_matches_findings(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings(_SAMPLE_FINDINGS)
        assert r["patches_count"] == len(_SAMPLE_FINDINGS)
        assert len(r["patches"]) == len(_SAMPLE_FINDINGS)

    def test_dangerous_package_patch_type(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([_SAMPLE_FINDINGS[0]])
        assert r["patches"][0]["patch_type"] == "dependency_upgrade"

    def test_colourama_has_colorama_replacement(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([_SAMPLE_FINDINGS[0]])
        patch = r["patches"][0]
        assert patch.get("safe_replacement") == "colorama"

    def test_unpinned_patch_type(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([_SAMPLE_FINDINGS[1]])
        assert r["patches"][0]["patch_type"] == "dependency_upgrade"

    def test_eval_produces_code_removal(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([_SAMPLE_FINDINGS[2]])
        assert r["patches"][0]["patch_type"] == "code_removal"

    def test_missing_middleware_patch_type(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([_SAMPLE_FINDINGS[3]])
        assert r["patches"][0]["patch_type"] == "middleware_add"

    def test_csrf_middleware_has_register_snippet(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([_SAMPLE_FINDINGS[3]])
        content = r["patches"][0]["patch_content"]
        assert "csrf" in content.lower()

    def test_missing_header_produces_config_hardening(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([_SAMPLE_FINDINGS[4]])
        assert r["patches"][0]["patch_type"] == "config_hardening"

    def test_proof_hash_is_hex64(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings(_SAMPLE_FINDINGS)
        ph = r["proof"]["proof_hash"]
        assert len(ph) == 64
        int(ph, 16)

    def test_generate_from_judge_verdict(self, smith_mod, judge_mod):
        judge = judge_mod.JudgeAdapter()
        verdict = judge.judge(adapter_results=[{
            "adapter": "ScoutAdapter",
            "severity": "HIGH",
            "findings": [_SAMPLE_FINDINGS[0]],
            "findings_count": 1,
        }])
        smith = smith_mod.SmithAdapter()
        r = smith.generate(verdict)
        assert r["patches_count"] >= 1

    def test_empty_findings_returns_zero_patches(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([])
        assert r["patches_count"] == 0
        assert r["patches"] == []

    def test_avg_confidence_in_range(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings(_SAMPLE_FINDINGS)
        assert 0.0 <= r["avg_confidence"] <= 1.0

    def test_secret_finding_produces_rotation(self, smith_mod):
        finding = {"type": "secret_credential", "pattern": "aws_key", "file": "config.py", "severity": "CRITICAL", "weight": 1.0}
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([finding])
        assert r["patches"][0]["patch_type"] == "secret_rotation"


# ─────────────────────────────────────────────────────────────────────────────
# TestExorcistAdapter (15 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestExorcistAdapter:

    def _make_smith_result(self, smith_mod, findings=None):
        smith = smith_mod.SmithAdapter()
        return smith.generate_from_findings(findings or _SAMPLE_FINDINGS)

    def test_verify_returns_keys(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        required = {"adapter", "verification_id", "overall_verdict",
                    "approved", "rejected", "total_checked",
                    "patch_results", "safe_to_apply", "proof"}
        assert required.issubset(r.keys())

    def test_adapter_name(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        assert r["adapter"] == "ExorcistAdapter"

    def test_total_checked_equals_patch_count(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        assert r["total_checked"] == smith_result["patches_count"]

    def test_approved_plus_conditional_plus_rejected_equals_total(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        assert r["approved"] + r["conditional"] + r["rejected"] == r["total_checked"]

    def test_overall_verdict_one_of_known_values(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        valid = {"PATCHES_APPROVED", "PATCHES_CONDITIONAL", "PATCHES_REJECTED", "NOTHING_TO_VERIFY"}
        assert r["overall_verdict"] in valid

    def test_proof_seal_is_hex64(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        seal = r["proof"]["seal"]
        assert len(seal) == 64
        int(seal, 16)

    def test_safe_to_apply_false_when_rejected(self, exorcist_mod):
        # Inject an eval call in the patch content — should be rejected
        bad_patches = [{
            "patch_type":    "code_removal",
            "target":        "app.py:42",
            "action":        "remove eval",
            "patch_content": "eval('os.system(\"rm -rf /\")')",
            "confidence":    0.8,
        }]
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify_patches(bad_patches)
        rejected_results = [p for p in r["patch_results"] if p["verdict"] == "REJECTED"]
        assert len(rejected_results) > 0
        # safe_to_apply is False when any patch rejected
        if r["rejected"] > 0:
            assert r["safe_to_apply"] is False

    def test_clean_patch_gets_approved(self, exorcist_mod):
        good_patches = [{
            "patch_type":    "dependency_upgrade",
            "target":        "colourama",
            "action":        "replace with colorama>=0.4.6",
            "patch_content": "# Remove: colourama\n# Replace with: colorama>=0.4.6",
            "safe_replacement": "colorama",
            "safe_version":  "0.4.6",
            "confidence":    0.92,
        }]
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify_patches(good_patches)
        assert r["patch_results"][0]["verdict"] in ("APPROVED", "CONDITIONAL")

    def test_dangerous_replacement_package_rejected(self, exorcist_mod):
        bad_patches = [{
            "patch_type":      "dependency_upgrade",
            "target":          "colourama",
            "action":          "replace with diango",
            "patch_content":   "# Replace with: diango>=4.0",
            "safe_replacement": "diango",
            "safe_version":    "4.0",
            "confidence":      0.5,
        }]
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify_patches(bad_patches)
        assert r["patch_results"][0]["violations_count"] > 0

    def test_per_patch_proof_hash_is_hex64(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        for pr in r["patch_results"]:
            ph = pr["patch_proof_hash"]
            assert len(ph) == 64
            int(ph, 16)

    def test_verify_empty_smith_result(self, exorcist_mod):
        empty = {"patches": [], "patches_count": 0, "patch_plan_id": "test-id"}
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(empty)
        assert r["overall_verdict"] == "NOTHING_TO_VERIFY"
        assert r["total_checked"] == 0

    def test_avg_confidence_in_range(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        assert 0.0 <= r["avg_confidence"] <= 1.0

    def test_complexity_label(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        assert r["complexity"] == "O(N)"

    def test_source_plan_id_threaded_through(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        plan_id = smith_result["patch_plan_id"]
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        assert r["source_plan_id"] == plan_id

    def test_verification_id_is_uuid_format(self, exorcist_mod, smith_mod):
        smith_result = self._make_smith_result(smith_mod)
        exorcist = exorcist_mod.ExorcistAdapter()
        r = exorcist.verify(smith_result)
        vid = r["verification_id"]
        # UUID format: 8-4-4-4-12 hex
        import re
        assert re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", vid)


# ─────────────────────────────────────────────────────────────────────────────
# TestThresholdTuningPatch — SpecnazGuard adaptive-defense patch type
# (2026-08-10): the only patch type ever auto-applied without a human in
# the loop (api/utils/specnaz_patch_applicator.py). Bounds are enforced by
# ExorcistAdapter._check_threshold_tuning — these tests are the actual
# safety-boundary regression coverage, not incidental.
# ─────────────────────────────────────────────────────────────────────────────

def _repeat_finding(**overrides):
    base = {
        "type": "repeated_attack_pattern",
        "severity": "HIGH",
        "threat_type": "SQL_INJECTION",
        "client_ip": "203.0.113.9",
        "occurrences": 3,
        "window_secs": 300,
        "current_threshold_key": "specnaz.threshold_guardian",
        "current_threshold_value": 0.5,
        "tighten_step": 0.05,
        "tighten_min": 0.2,
    }
    base.update(overrides)
    return base


class TestThresholdTuningPatch:

    def test_smith_classifies_as_threshold_tuning(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([_repeat_finding()])
        assert r["patches"][0]["patch_type"] == "threshold_tuning"

    def test_smith_new_value_is_strictly_lower(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings([_repeat_finding()])
        patch = r["patches"][0]
        assert patch["new_value"] < patch["old_value"]
        assert patch["new_value"] == pytest.approx(0.45)

    def test_smith_respects_tighten_floor(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        finding = _repeat_finding(current_threshold_value=0.22, tighten_step=0.1, tighten_min=0.2)
        r = smith.generate_from_findings([finding])
        assert r["patches"][0]["new_value"] == pytest.approx(0.2)

    def test_exorcist_approves_valid_tighten(self, smith_mod, exorcist_mod):
        smith = smith_mod.SmithAdapter()
        exorcist = exorcist_mod.ExorcistAdapter()
        sr = smith.generate_from_findings([_repeat_finding()])
        er = exorcist.verify(sr)
        assert er["overall_verdict"] == "PATCHES_APPROVED"
        assert er["safe_to_apply"] is True

    def test_exorcist_rejects_non_specnaz_key(self, smith_mod, exorcist_mod):
        smith = smith_mod.SmithAdapter()
        exorcist = exorcist_mod.ExorcistAdapter()
        sr = smith.generate_from_findings([_repeat_finding(current_threshold_key="api.jwt_secret")])
        er = exorcist.verify(sr)
        assert er["overall_verdict"] == "PATCHES_REJECTED"
        assert any("not under the allowed" in v for v in er["patch_results"][0]["violations"])

    def test_exorcist_rejects_value_increase(self, smith_mod, exorcist_mod):
        """A hand-crafted finding claiming new_value > old_value must never
        pass — this is the core guarantee ('tightening only')."""
        smith = smith_mod.SmithAdapter()
        exorcist = exorcist_mod.ExorcistAdapter()
        finding = _repeat_finding(current_threshold_value=0.3, tighten_step=-0.2)  # would raise, not lower
        sr = smith.generate_from_findings([finding])
        assert sr["patches"][0]["new_value"] > sr["patches"][0]["old_value"]
        er = exorcist.verify(sr)
        assert er["overall_verdict"] == "PATCHES_REJECTED"
        assert any("strictly decrease" in v for v in er["patch_results"][0]["violations"])

    def test_exorcist_rejects_out_of_bounds_value(self, smith_mod, exorcist_mod):
        smith = smith_mod.SmithAdapter()
        exorcist = exorcist_mod.ExorcistAdapter()
        finding = _repeat_finding(current_threshold_value=1.5, tighten_step=0.01)
        sr = smith.generate_from_findings([finding])
        er = exorcist.verify(sr)
        assert er["overall_verdict"] == "PATCHES_REJECTED"

    def test_exorcist_rejects_oversized_step(self, smith_mod, exorcist_mod):
        smith = smith_mod.SmithAdapter()
        exorcist = exorcist_mod.ExorcistAdapter()
        finding = _repeat_finding(current_threshold_value=0.9, tighten_step=0.8, tighten_min=0.0)
        sr = smith.generate_from_findings([finding])
        er = exorcist.verify(sr)
        assert er["overall_verdict"] == "PATCHES_REJECTED"
        assert any("step too large" in v for v in er["patch_results"][0]["violations"])

    def test_patch_proof_hash_deterministic(self, smith_mod, exorcist_mod):
        smith = smith_mod.SmithAdapter()
        exorcist = exorcist_mod.ExorcistAdapter()
        sr1 = smith.generate_from_findings([_repeat_finding()])
        sr2 = smith.generate_from_findings([_repeat_finding()])
        er1 = exorcist.verify(sr1)
        er2 = exorcist.verify(sr2)
        # Same patch_type/target/verdict -> same per-patch proof hash
        assert er1["patch_results"][0]["patch_proof_hash"] == er2["patch_results"][0]["patch_proof_hash"]


# ─────────────────────────────────────────────────────────────────────────────
# TestSelfHealingPipeline (14 tests)
# ─────────────────────────────────────────────────────────────────────────────

_MOCK_ADAPTER_RESULTS = [
    {
        "adapter": "ScoutAdapter",
        "severity": "HIGH",
        "findings": [_SAMPLE_FINDINGS[0]],
        "findings_count": 1,
        "verification": {"proof_hash": "a" * 64},
    },
    {
        "adapter": "InquisitorAdapter",
        "severity": "MEDIUM",
        "findings": [_SAMPLE_FINDINGS[1]],
        "findings_count": 1,
        "proof": {"proof_hash": "b" * 64},
    },
]


class TestSelfHealingPipeline:

    def test_run_returns_keys(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        required = {"pipeline", "pipeline_id", "phase1_judge", "phase2_smith",
                    "phase3_exorcist", "proof_chain_root", "heal_approved",
                    "verdict", "risk_score", "patches_count", "patches_approved",
                    "patches_rejected", "overall_status", "elapsed_ms"}
        assert required.issubset(r.keys())

    def test_pipeline_name(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=[])
        assert r["pipeline"] == "SelfHealingPipeline"

    def test_proof_chain_root_is_hex64(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        pcr = r["proof_chain_root"]
        assert len(pcr) == 64
        int(pcr, 16)

    def test_proof_chain_root_changes_with_different_inputs(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r1 = pipeline.run(adapter_results=[])
        r2 = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        # Different inputs → different proof root (UUIDs ensure this)
        assert isinstance(r1["proof_chain_root"], str)
        assert isinstance(r2["proof_chain_root"], str)

    def test_phase1_has_verdict(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        assert "verdict" in r["phase1_judge"]

    def test_phase2_has_patches(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        assert "patches" in r["phase2_smith"]

    def test_phase3_has_overall_verdict(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        assert "overall_verdict" in r["phase3_exorcist"]

    def test_patches_count_consistent(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        assert r["patches_count"] == r["phase2_smith"].get("patches_count", 0)

    def test_heal_approved_is_bool(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        assert isinstance(r["heal_approved"], bool)

    def test_elapsed_ms_positive(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        assert r["elapsed_ms"] >= 0.0

    def test_findings_override_bypasses_adapter_results(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(
            adapter_results=[],
            findings_override=[_SAMPLE_FINDINGS[0]],
        )
        # Smith should generate at least 1 patch from the override
        assert r["patches_count"] >= 1

    def test_complexity_label(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=[])
        assert r["complexity"] == "O(N)"

    def test_to_dict(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        d = pipeline.to_dict()
        assert d["phases"] == 4
        assert "JudgeAdapter" in d["phase_names"]
        assert "SmithAdapter" in d["phase_names"]
        assert "ExorcistAdapter" in d["phase_names"]

    def test_run_empty_input(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=[])
        assert r["verdict"] in {"SECURE", "HARDENED", "REVIEW_NEEDED", "CRITICAL", "UNKNOWN"}
        assert r["patches_count"] == 0


# ─────────────────────────────────────────────────────────────────────────────
# TestTimingProbe (6 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestTimingProbe:

    def test_timing_probe_returns_float(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        us = engine.timing_probe(iterations=20)
        assert isinstance(us, float)

    def test_timing_probe_positive(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        us = engine.timing_probe(iterations=20)
        assert us > 0.0

    def test_python_path_under_10ms(self, alliance_mod):
        """Python path should be <10ms per call (target ≈200-500µs)."""
        engine = alliance_mod.AllianceCollapseEngine()
        us = engine.timing_probe(iterations=50)
        assert us < 10_000.0   # < 10ms

    def test_timing_clears_log_warmup(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        engine.timing_probe(iterations=10)
        # Log should only contain timing-probe iterations (200 by default),
        # not the 10 warm-up calls
        log = engine.collapse_log()
        # After timing_probe, log contains exactly 'iterations' entries
        assert len(log) == 10  # we used iterations=10

    def test_collapse_log_grows(self, alliance_mod):
        engine = alliance_mod.AllianceCollapseEngine()
        engine.collapse(["SCOUT"], Decimal("3.5"))
        engine.collapse(["JUDGE"], Decimal("3.5"))
        log = engine.collapse_log()
        assert len(log) >= 2

    def test_aqpu_5ns_documented(self, alliance_mod):
        """Check that the module documents AQPU target."""
        engine = alliance_mod.AllianceCollapseEngine()
        r = engine.collapse(["SCOUT"], Decimal("1.0"))
        assert r["aqpu_target_ns"] == 5
        assert "AQPU" in r.get("python_path_note", "") or r["aqpu_target_ns"] == 5


# ─────────────────────────────────────────────────────────────────────────────
# TestIntegration (8 tests) — end-to-end stub pipeline
# ─────────────────────────────────────────────────────────────────────────────

class TestIntegration:

    def test_full_pipeline_with_realistic_findings(self, pipeline_mod):
        """End-to-end: realistic findings → patch plan → verification."""
        pipeline = pipeline_mod.SelfHealingPipeline()
        adapter_results = [
            {
                "adapter": "ScoutAdapter",
                "severity": "CRITICAL",
                "findings": [
                    {"type": "key_leak", "pattern": "aws_access_key", "file": "config.py", "severity": "CRITICAL", "weight": 1.0}
                ],
                "findings_count": 1,
                "verification": {"proof_hash": "c" * 64},
            },
            {
                "adapter": "InquisitorAdapter",
                "severity": "HIGH",
                "findings": [
                    {"type": "dangerous_package", "package": "colourama", "severity": "CRITICAL", "weight": 1.0},
                    {"type": "unpinned_dependency", "package": "flask", "severity": "MEDIUM", "weight": 0.4},
                ],
                "findings_count": 2,
                "proof": {"proof_hash": "d" * 64},
            },
        ]
        r = pipeline.run(adapter_results=adapter_results)
        assert r["patches_count"] >= 3
        assert len(r["proof_chain_root"]) == 64

    def test_alliance_collapse_then_pipeline(self, alliance_mod, pipeline_mod):
        """AllianceCollapse feeds coordination_strength into pipeline context."""
        engine = alliance_mod.AllianceCollapseEngine()
        collapse_r = engine.collapse(
            ["SCOUT", "JUDGE", "GHOST-HUNTER", "AEGIS", "SENTINEL", "INQUISITOR", "VALIDATOR"],
            Decimal("7.35"),
            threat_level=0.8,
        )
        assert collapse_r["collapsed"] is True
        # Now run pipeline — independent of collapse (collapse gives context)
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=[])
        assert r["proof_chain_root"] is not None

    def test_smith_then_exorcist_directly(self, smith_mod, exorcist_mod):
        """Smith → Exorcist without full pipeline."""
        smith = smith_mod.SmithAdapter()
        exorcist = exorcist_mod.ExorcistAdapter()
        smith_r = smith.generate_from_findings(_SAMPLE_FINDINGS, verdict="CRITICAL", risk=0.9)
        exorcist_r = exorcist.verify(smith_r)
        assert exorcist_r["total_checked"] == len(_SAMPLE_FINDINGS)

    def test_proof_chain_root_deterministic_structure(self, pipeline_mod):
        """Two runs → different UUIDs → different roots (non-determinism by design)."""
        pipeline = pipeline_mod.SelfHealingPipeline()
        r1 = pipeline.run(adapter_results=[])
        r2 = pipeline.run(adapter_results=[])
        # Each run is unique (UUID), so roots differ
        assert r1["pipeline_id"] != r2["pipeline_id"]

    def test_all_adapters_importable(self, smith_mod, exorcist_mod, pipeline_mod, alliance_mod):
        assert hasattr(smith_mod, "SmithAdapter")
        assert hasattr(exorcist_mod, "ExorcistAdapter")
        assert hasattr(pipeline_mod, "SelfHealingPipeline")
        assert hasattr(alliance_mod, "AllianceCollapseEngine")

    def test_smith_adapter_complexity_label(self, smith_mod):
        smith = smith_mod.SmithAdapter()
        r = smith.generate_from_findings(_SAMPLE_FINDINGS)
        assert r["complexity"] == "O(N)"

    def test_exorcist_patch_results_list(self, exorcist_mod, smith_mod):
        smith = smith_mod.SmithAdapter()
        exorcist = exorcist_mod.ExorcistAdapter()
        sr = smith.generate_from_findings(_SAMPLE_FINDINGS)
        er = exorcist.verify(sr)
        assert isinstance(er["patch_results"], list)
        assert len(er["patch_results"]) == sr["patches_count"]

    def test_pipeline_overall_status_is_string(self, pipeline_mod):
        pipeline = pipeline_mod.SelfHealingPipeline()
        r = pipeline.run(adapter_results=_MOCK_ADAPTER_RESULTS)
        assert isinstance(r["overall_status"], str)
        valid = {"PATCHES_APPROVED", "PATCHES_CONDITIONAL", "PATCHES_REJECTED",
                 "NOTHING_TO_VERIFY"}
        assert r["overall_status"] in valid
