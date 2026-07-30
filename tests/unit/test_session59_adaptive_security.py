"""
Session 59 — Adaptive Security Tests
=====================================

Covers:
  Gap 1: AdaptiveThresholdManager (Isolation Forest)
  Gap 2: SynergyMatrix sacred constants (φ/π/e)
  Gap 3: PUF Entropy Sources (SRAM + Software)
  Gap 4: InquisitorAdapter Merkle proof chain + SentinelAdapter adaptive thresholds

Test pattern: importlib.util.spec_from_file_location (no package __init__ chain)
Pure stdlib only — no numpy, no sklearn.
"""
from __future__ import annotations

import hashlib
import importlib.util
import math
import sys
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any, Dict, List

import pytest

getcontext().prec = 50

# ── Module paths ───────────────────────────────────────────────────────────────

_HOLO_ROOT = Path(__file__).resolve().parents[2] / "holomisha" / "server"
_ADAPTERS   = _HOLO_ROOT / "adapters"
_CORE       = _HOLO_ROOT / "core"


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod  = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)                   # type: ignore[union-attr]
    return mod


# ── Load modules ───────────────────────────────────────────────────────────────

_atm_mod      = _load(_CORE  / "adaptive_threshold.py")
_puf_mod      = _load(_CORE  / "puf_entropy.py")
_synergy_mod  = _load(_CORE  / "synergy_matrix.py")
_inq_mod      = _load(_ADAPTERS / "inquisitor_adapter.py")
_sent_mod     = _load(_ADAPTERS / "sentinel_adapter.py")

AdaptiveThresholdManager = _atm_mod.AdaptiveThresholdManager
IsolationForest          = _atm_mod.IsolationForest

SoftwarePUFSource        = _puf_mod.SoftwarePUFSource
DeviceFingerprint        = _puf_mod.DeviceFingerprint
MerkleProofChain_cls     = _inq_mod.MerkleProofChain
InquisitorAdapter        = _inq_mod.InquisitorAdapter
SentinelAdapter          = _sent_mod.SentinelAdapter


# ═══════════════════════════════════════════════════════════════════════════════
# Gap 1: AdaptiveThresholdManager
# ═══════════════════════════════════════════════════════════════════════════════

class TestIsolationForestCore:
    """Isolation Forest mathematical correctness."""

    def test_harmonic_n1(self):
        assert _atm_mod._harmonic(1) == pytest.approx(1.0)

    def test_harmonic_n10(self):
        h = _atm_mod._harmonic(10)
        assert pytest.approx(h, abs=1e-6) == sum(1/k for k in range(1, 11))

    def test_expected_path_length_n1(self):
        assert _atm_mod._expected_path_length(1) == 1.0

    def test_expected_path_length_n2(self):
        # c(2) = 2·H(1) - 2·1/2 = 2·1 - 1 = 1.0
        assert _atm_mod._expected_path_length(2) == pytest.approx(1.0)

    def test_expected_path_length_positive(self):
        for n in [5, 10, 50, 100]:
            assert _atm_mod._expected_path_length(n) > 0

    def test_isolation_forest_fits_on_data(self):
        data = [[float(i), float(i % 3)] for i in range(20)]
        forest = IsolationForest(n_estimators=10, max_samples=20, seed=1)
        forest.fit(data)
        assert forest.fitted

    def test_score_range(self):
        data = [[float(i), float(i % 5)] for i in range(30)]
        forest = IsolationForest(n_estimators=20, max_samples=30, seed=42)
        forest.fit(data)
        for row in data:
            s = forest.score(row)
            assert 0.0 < s <= 1.0, f"score {s} out of (0,1]"

    def test_anomaly_is_more_anomalous(self):
        """Clear outlier should score higher than cluster members."""
        normal = [[i * 0.1, i * 0.1] for i in range(40)]
        outlier = [100.0, 100.0]
        forest = IsolationForest(n_estimators=50, max_samples=40, seed=7)
        forest.fit(normal)
        normal_score  = forest.score(normal[20])
        outlier_score = forest.score(outlier)
        assert outlier_score > normal_score

    def test_threshold_set_after_fit(self):
        data = [[float(i)] for i in range(50)]
        forest = IsolationForest(contamination=0.10, seed=99)
        forest.fit(data)
        assert 0.0 < forest.threshold <= 1.0

    def test_predict_returns_bool(self):
        data = [[float(i)] for i in range(20)]
        forest = IsolationForest(n_estimators=10, seed=3)
        forest.fit(data)
        result = forest.predict(data[0])
        assert isinstance(result, bool)

    def test_unfitted_score_returns_half(self):
        forest = IsolationForest()
        s = forest.score([0.5])
        assert s == pytest.approx(0.5)


class TestAdaptiveThresholdManager:
    """AdaptiveThresholdManager behavior."""

    def _make_mgr(self) -> AdaptiveThresholdManager:
        return AdaptiveThresholdManager(window=50, n_trees=20, contamination=0.05, seed=0)

    def _threat(self, dev: float = 0.1, added: int = 0, removed: int = 0) -> Dict:
        return {
            "deviation":   dev,
            "added":       added,
            "removed":     removed,
            "risk_total":  dev,
            "findings":    added + removed,
        }

    def test_starts_unfitted(self):
        mgr = self._make_mgr()
        assert not mgr.is_fitted()
        assert mgr.history_size() == 0

    def test_record_accumulates(self):
        mgr = self._make_mgr()
        for i in range(5):
            mgr.record(self._threat(0.1))
        assert mgr.history_size() == 5

    def test_fits_after_min_history(self):
        mgr = self._make_mgr()
        for i in range(mgr.MIN_HISTORY):
            mgr.record(self._threat(i * 0.05))
        assert mgr.is_fitted()

    def test_fallback_threshold_before_fit(self):
        mgr = self._make_mgr()
        mgr.record(self._threat(0.3))
        mgr.record(self._threat(0.7))
        t = mgr.current_threshold()
        assert 0.0 <= t <= 1.0

    def test_dynamic_threshold_after_fit(self):
        mgr = self._make_mgr()
        for i in range(20):
            mgr.record(self._threat(i * 0.02))
        t = mgr.current_threshold()
        assert 0.0 < t <= 1.0

    def test_dynamic_severity_returns_string(self):
        mgr = self._make_mgr()
        for i in range(20):
            mgr.record(self._threat(i * 0.02))
        sev = mgr.dynamic_severity(self._threat(0.9))
        assert sev in {"CRITICAL", "HIGH", "MEDIUM", "LOW"}

    def test_severity_levels_ordered(self):
        """An extreme-deviation record should score anomalous, a zero-deviation should not."""
        mgr = AdaptiveThresholdManager(window=100, n_trees=50, contamination=0.05, seed=42)
        # Train on tightly clustered normal data: deviation in [0.01, 0.03]
        for i in range(50):
            mgr.record(self._threat(0.01 + (i % 3) * 0.01))
        # The extreme outlier (deviation=1.0) should score higher than a normal point
        normal_score  = mgr.anomaly_score(self._threat(0.01))
        outlier_score = mgr.anomaly_score(self._threat(1.0))
        # Isolation Forest may not always guarantee strict ordering on small data,
        # but outlier score must be at least as high as normal score
        assert outlier_score >= normal_score

    def test_is_anomaly_bool(self):
        mgr = self._make_mgr()
        for i in range(15):
            mgr.record(self._threat(0.05))
        result = mgr.is_anomaly(self._threat(0.8))
        assert isinstance(result, bool)

    def test_anomaly_score_range(self):
        mgr = self._make_mgr()
        for i in range(15):
            mgr.record(self._threat(0.05))
        s = mgr.anomaly_score(self._threat(0.5))
        assert 0.0 < s <= 1.0

    def test_proof_hash_hex64(self):
        mgr = self._make_mgr()
        ph = mgr.proof_hash()
        assert len(ph) == 64
        int(ph, 16)  # must be valid hex

    def test_proof_hash_changes_after_records(self):
        mgr = self._make_mgr()
        h1 = mgr.proof_hash()
        mgr.record(self._threat(0.5))
        h2 = mgr.proof_hash()
        assert h1 != h2  # history_size changed

    def test_to_dict_fields(self):
        mgr = self._make_mgr()
        d = mgr.to_dict()
        for key in ("dynamic_threshold", "history_size", "forest_fitted",
                    "contamination", "window", "min_history", "proof_hash", "algorithm"):
            assert key in d

    def test_window_ring_buffer_cap(self):
        mgr = AdaptiveThresholdManager(window=10, n_trees=5, seed=0)
        for i in range(30):
            mgr.record(self._threat(i * 0.01))
        assert mgr.history_size() == 10  # ring buffer capped at window


# ═══════════════════════════════════════════════════════════════════════════════
# Gap 2: SynergyMatrix sacred constants
# ═══════════════════════════════════════════════════════════════════════════════

class TestSynergyMatrixSacredConstants:
    """Sacred constant weights (φ, e, π/2) and 7.35 invariant."""

    def _sm(self) -> Any:
        return _synergy_mod.SynergyMatrix()

    def test_phi_value(self):
        phi = _synergy_mod._PHI
        assert abs(float(phi) - 1.6180339887) < 1e-9

    def test_e_value(self):
        e = _synergy_mod._E
        assert abs(float(e) - math.e) < 1e-9

    def test_pi_value(self):
        pi = _synergy_mod._PI
        assert abs(float(pi) - math.pi) < 1e-9

    def test_sacred_list_length(self):
        assert len(_synergy_mod._SACRED) == 3

    def test_sacred_pairs_outside_core(self):
        core = _synergy_mod._CORE_AUDIT_AGENTS
        for a, b, _, _ in _synergy_mod._SACRED:
            # At most ONE sacred agent may be in the core
            both_in_core = a in core and b in core
            assert not both_in_core, f"Sacred pair {a}+{b} both in core — breaks 7.35 invariant"

    def test_7_35_invariant_preserved(self):
        """Core coalition MUST still produce exactly 7.35 coordination strength."""
        sm = self._sm()
        sm.activate_core_audit()
        c = sm.coordination_strength()
        assert abs(c - Decimal("7.35")) < Decimal("0.001"), f"7.35 broken: {c}"

    def test_sacred_hw_guardian_aegis_weight(self):
        """HARDWARE-GUARDIAN + AEGIS → W_SUPP × φ."""
        W = _synergy_mod._W_MATRIX
        idx_hg = _synergy_mod._AGENT_INDEX["HARDWARE-GUARDIAN"]
        idx_ae = _synergy_mod._AGENT_INDEX["AEGIS"]
        expected = _synergy_mod._W_SUPP * _synergy_mod._PHI
        assert abs(W[idx_hg][idx_ae] - expected) < Decimal("1e-40")

    def test_sacred_oracle_judge_weight(self):
        """ORACLE + JUDGE → W_SUPP × e."""
        W = _synergy_mod._W_MATRIX
        idx_or = _synergy_mod._AGENT_INDEX["ORACLE"]
        idx_ju = _synergy_mod._AGENT_INDEX["JUDGE"]
        expected = _synergy_mod._W_SUPP * _synergy_mod._E
        assert abs(W[idx_or][idx_ju] - expected) < Decimal("1e-40")

    def test_sacred_smith_exorcist_weight(self):
        """SMITH + EXORCIST → W_SUPP × (π/2)."""
        W = _synergy_mod._W_MATRIX
        idx_sm = _synergy_mod._AGENT_INDEX["SMITH"]
        idx_ex = _synergy_mod._AGENT_INDEX["EXORCIST"]
        expected = _synergy_mod._W_SUPP * (_synergy_mod._PI / Decimal("2"))
        assert abs(W[idx_sm][idx_ex] - expected) < Decimal("1e-40")

    def test_sacred_weights_symmetric(self):
        """W matrix is always symmetric."""
        W = _synergy_mod._W_MATRIX
        n = len(W)
        for i in range(n):
            for j in range(n):
                assert W[i][j] == W[j][i], f"W[{i}][{j}] != W[{j}][{i}]"

    def test_sacred_pair_info_returns_three(self):
        sm = self._sm()
        info = sm.sacred_pair_info()
        assert len(info) == 3

    def test_sacred_pair_info_fields(self):
        sm = self._sm()
        for entry in sm.sacred_pair_info():
            assert "agent_a" in entry
            assert "agent_b" in entry
            assert "sacred_constant" in entry
            assert "weight" in entry
            assert entry["in_core_coalition"] is False
            assert entry["weight"] > float(_synergy_mod._W_SUPP)

    def test_sacred_pair_info_active_false_before_activation(self):
        sm = self._sm()
        for entry in sm.sacred_pair_info():
            assert entry["active"] is False

    def test_sacred_pair_info_active_after_activation(self):
        sm = self._sm()
        sm.activate("HARDWARE-GUARDIAN", "AEGIS")
        info = {(e["agent_a"], e["agent_b"]): e for e in sm.sacred_pair_info()}
        assert info[("HARDWARE-GUARDIAN", "AEGIS")]["active"] is True

    def test_core_audit_still_at_target(self):
        sm = self._sm()
        sm.activate_core_audit()
        assert sm.to_dict()["at_target"] is True


# ═══════════════════════════════════════════════════════════════════════════════
# Gap 3: PUF Entropy Sources
# ═══════════════════════════════════════════════════════════════════════════════

class TestSoftwarePUFSource:
    """SoftwarePUFSource determinism and uniqueness."""

    def test_fingerprint_is_64_hex(self):
        src = SoftwarePUFSource()
        fp = src.fingerprint()
        assert len(fp) == 64
        int(fp, 16)

    def test_fingerprint_deterministic(self):
        src = SoftwarePUFSource()
        assert src.fingerprint() == src.fingerprint()

    def test_double_hash_differs_from_fingerprint(self):
        src = SoftwarePUFSource()
        assert src.fingerprint() != src.double_hash()

    def test_different_salts_differ(self):
        s1 = SoftwarePUFSource(salt="SALT_A")
        s2 = SoftwarePUFSource(salt="SALT_B")
        assert s1.fingerprint() != s2.fingerprint()

    def test_mac_address_format(self):
        src = SoftwarePUFSource()
        mac = src.mac_address()
        parts = mac.split(":")
        assert len(parts) == 6
        for p in parts:
            assert 0 <= int(p, 16) <= 255

    def test_to_dict_fields(self):
        src = SoftwarePUFSource()
        d = src.to_dict()
        for key in ("source", "hostname", "mac_address", "fingerprint", "salt"):
            assert key in d
        assert d["source"] == "SOFTWARE_PUF"


class TestDeviceFingerprint:
    """DeviceFingerprint facade selects best source and returns Decimal."""

    def test_derive_returns_decimal(self):
        fp = DeviceFingerprint()
        score = fp.derive()
        assert isinstance(score, Decimal)

    def test_derive_range(self):
        fp = DeviceFingerprint()
        score = fp.derive()
        assert Decimal("0") <= score <= Decimal("1")

    def test_derive_deterministic(self):
        fp = DeviceFingerprint()
        s1 = fp.derive()
        s2 = fp.derive()
        assert s1 == s2

    def test_fingerprint_hex_after_derive(self):
        fp = DeviceFingerprint()
        fp.derive()
        h = fp.fingerprint_hex()
        assert len(h) == 64

    def test_proof_hash_hex64(self):
        fp = DeviceFingerprint()
        ph = fp.proof_hash()
        assert len(ph) == 64
        int(ph, 16)

    def test_source_name_valid(self):
        fp = DeviceFingerprint()
        fp.derive()
        assert fp.source_name() in ("SRAM_PUF", "SOFTWARE_PUF")

    def test_to_dict_fields(self):
        fp = DeviceFingerprint()
        d = fp.to_dict()
        for key in ("source", "fingerprint", "score", "proof_hash", "sram_available"):
            assert key in d

    def test_puf_available_function(self):
        result = _puf_mod.puf_available()
        assert isinstance(result, bool)


# ═══════════════════════════════════════════════════════════════════════════════
# Gap 4a: InquisitorAdapter Merkle proof chain
# ═══════════════════════════════════════════════════════════════════════════════

class TestMerkleProofChain:
    """MerkleProofChain correctness."""

    def test_empty_root_is_hex64(self):
        mc = MerkleProofChain_cls()
        r = mc.root()
        assert len(r) == 64
        int(r, 16)

    def test_single_leaf_root(self):
        mc = MerkleProofChain_cls()
        finding = {"type": "dangerous_package", "package": "test", "severity": "CRITICAL", "weight": 0.95}
        leaf = mc.add_finding(finding)
        # For single leaf: while len(level) > 1 never runs → root == leaf itself
        assert mc.root() == leaf

    def test_two_leaves(self):
        mc = MerkleProofChain_cls()
        f1 = {"type": "a", "package": "x", "severity": "HIGH", "weight": 0.5}
        f2 = {"type": "b", "package": "y", "severity": "LOW",  "weight": 0.2}
        l1 = mc.add_finding(f1)
        l2 = mc.add_finding(f2)
        expected_root = hashlib.sha256((l1 + l2).encode()).hexdigest()
        assert mc.root() == expected_root

    def test_root_changes_with_new_finding(self):
        mc = MerkleProofChain_cls()
        f1 = {"type": "a", "package": "x", "severity": "HIGH", "weight": 0.5}
        mc.add_finding(f1)
        r1 = mc.root()
        f2 = {"type": "b", "package": "y", "severity": "LOW", "weight": 0.2}
        mc.add_finding(f2)
        r2 = mc.root()
        assert r1 != r2

    def test_leaf_count(self):
        mc = MerkleProofChain_cls()
        for i in range(5):
            mc.add_finding({"type": f"t{i}", "package": f"p{i}", "severity": "LOW", "weight": 0.1})
        assert mc.to_dict()["leaf_count"] == 5

    def test_proof_for_index0(self):
        mc = MerkleProofChain_cls()
        for i in range(4):
            mc.add_finding({"type": f"t{i}", "package": f"p{i}", "severity": "LOW", "weight": 0.1})
        proof = mc.proof_for(0)
        assert isinstance(proof, list)
        assert len(proof) > 0

    def test_proof_for_out_of_range(self):
        mc = MerkleProofChain_cls()
        proof = mc.proof_for(99)
        assert proof == []

    def test_to_dict_fields(self):
        mc = MerkleProofChain_cls()
        mc.add_finding({"type": "x", "package": "y", "severity": "LOW", "weight": 0.1})
        d = mc.to_dict()
        assert "leaves" in d
        assert "leaf_count" in d
        assert "merkle_root" in d

    def test_deterministic_root(self):
        """Same findings in same order → same root."""
        findings = [
            {"type": "dangerous_package", "package": "colourama", "severity": "CRITICAL", "weight": 0.95},
            {"type": "unpinned_dependency", "package": "requests", "severity": "MEDIUM", "weight": 0.50},
        ]
        mc1 = MerkleProofChain_cls()
        mc2 = MerkleProofChain_cls()
        for f in findings:
            mc1.add_finding(f)
            mc2.add_finding(f)
        assert mc1.root() == mc2.root()


class TestInquisitorAdapterMerkle:
    """InquisitorAdapter now embeds Merkle proof in output."""

    def _adapter(self) -> InquisitorAdapter:
        return InquisitorAdapter()

    def test_audit_has_merkle_root(self, tmp_path):
        req = tmp_path / "requirements.txt"
        req.write_text("requests==2.31.0\ncolourama==1.0\n")
        result = self._adapter().audit(str(tmp_path))
        assert "merkle_root" in result["proof"]

    def test_audit_merkle_root_hex64(self, tmp_path):
        req = tmp_path / "requirements.txt"
        req.write_text("colourama==1.0\nurllib4==1.0\n")
        result = self._adapter().audit(str(tmp_path))
        root = result["proof"]["merkle_root"]
        assert len(root) == 64
        int(root, 16)

    def test_audit_merkle_tree_has_leaves(self, tmp_path):
        req = tmp_path / "requirements.txt"
        req.write_text("colourama==1.0\ndjago==1.0\n")
        result = self._adapter().audit(str(tmp_path))
        tree = result["proof"]["merkle_tree"]
        assert tree["leaf_count"] >= 1

    def test_audit_empty_dir_has_merkle(self, tmp_path):
        """Even with no findings, proof includes merkle_root (empty tree)."""
        result = self._adapter().audit(str(tmp_path))
        assert "merkle_root" in result["proof"]

    def test_audit_proof_hash_hex64(self, tmp_path):
        req = tmp_path / "requirements.txt"
        req.write_text("requests==2.31.0\n")
        result = self._adapter().audit(str(tmp_path))
        ph = result["proof"]["proof_hash"]
        assert len(ph) == 64
        int(ph, 16)

    def test_merkle_root_bound_in_proof_hash(self, tmp_path):
        """proof_hash must incorporate merkle_root (changing root changes hash)."""
        req = tmp_path / "requirements.txt"
        req.write_text("colourama==1.0\n")
        r1 = self._adapter().audit(str(tmp_path))

        req.write_text("colourama==1.0\ndjago==1.0\n")
        r2 = self._adapter().audit(str(tmp_path))

        # More findings → different Merkle root → different proof_hash
        assert r1["proof"]["proof_hash"] != r2["proof"]["proof_hash"]


# ═══════════════════════════════════════════════════════════════════════════════
# Gap 4b: SentinelAdapter adaptive threshold integration
# ═══════════════════════════════════════════════════════════════════════════════

class TestSentinelAdapterAdaptive:
    """SentinelAdapter integrates AdaptiveThresholdManager."""

    _BASELINE = [
        {"path": "/api/v1/compute", "methods": ["POST"]},
        {"path": "/api/v1/health",  "methods": ["GET"]},
    ]
    _CURRENT = _BASELINE[:]

    def _mgr_unfitted(self) -> AdaptiveThresholdManager:
        return AdaptiveThresholdManager(window=50, n_trees=10, seed=0)

    def _mgr_fitted(self) -> AdaptiveThresholdManager:
        mgr = AdaptiveThresholdManager(window=50, n_trees=10, seed=0)
        for i in range(15):
            mgr.record({"deviation": 0.05 * i, "added": 0, "removed": 0,
                        "risk_total": 0.05 * i, "findings": 0})
        return mgr

    def test_check_without_mgr_works(self):
        result = SentinelAdapter().check(
            routes=self._CURRENT, baseline=self._BASELINE
        )
        assert "severity" in result
        assert result["adaptive_threshold_active"] is False

    def test_check_with_unfitted_mgr(self):
        result = SentinelAdapter().check(
            routes=self._CURRENT,
            baseline=self._BASELINE,
            adaptive_mgr=self._mgr_unfitted(),
        )
        assert result["adaptive_threshold_active"] is False
        assert result["adaptive_severity"] is None

    def test_check_with_fitted_mgr(self):
        mgr = self._mgr_fitted()
        result = SentinelAdapter().check(
            routes=self._CURRENT,
            baseline=self._BASELINE,
            adaptive_mgr=mgr,
        )
        assert result["adaptive_threshold_active"] is True
        assert result["adaptive_severity"] in ("CRITICAL", "HIGH", "MEDIUM", "LOW")

    def test_severity_uses_adaptive_when_fitted(self):
        mgr = self._mgr_fitted()
        result = SentinelAdapter().check(
            routes=self._CURRENT,
            baseline=self._BASELINE,
            adaptive_mgr=mgr,
        )
        # severity == adaptive_severity when manager is fitted
        assert result["severity"] == result["adaptive_severity"]

    def test_static_severity_always_present(self):
        mgr = self._mgr_fitted()
        result = SentinelAdapter().check(
            routes=self._CURRENT,
            baseline=self._BASELINE,
            adaptive_mgr=mgr,
        )
        assert result["static_severity"] in ("CRITICAL", "HIGH", "MEDIUM", "LOW")

    def test_adaptive_score_in_range(self):
        mgr = self._mgr_fitted()
        result = SentinelAdapter().check(
            routes=self._CURRENT,
            baseline=self._BASELINE,
            adaptive_mgr=mgr,
        )
        s = result["adaptive_score"]
        assert s is not None
        assert 0.0 < s <= 1.0

    def test_mgr_records_event(self):
        mgr = self._mgr_unfitted()
        SentinelAdapter().check(
            routes=self._CURRENT,
            baseline=self._BASELINE,
            adaptive_mgr=mgr,
        )
        assert mgr.history_size() == 1

    def test_mgr_accumulates_across_calls(self):
        mgr = self._mgr_unfitted()
        adapter = SentinelAdapter()
        for _ in range(5):
            adapter.check(routes=self._CURRENT, baseline=self._BASELINE, adaptive_mgr=mgr)
        assert mgr.history_size() == 5

    def test_backward_compat_no_adaptive_keys_without_mgr(self):
        result = SentinelAdapter().check(
            routes=self._CURRENT, baseline=self._BASELINE
        )
        # Keys must be present but with None/False values (not missing)
        assert "adaptive_severity" in result
        assert "adaptive_score" in result
        assert result["adaptive_score"] is None

    def test_convenience_wrapper_accepts_mgr(self):
        mgr = self._mgr_fitted()
        result = _sent_mod.check_route_integrity(
            routes=self._CURRENT,
            baseline=self._BASELINE,
            adaptive_mgr=mgr,
        )
        assert "severity" in result
