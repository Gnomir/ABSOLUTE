"""
Tests for 5 new AQPU Flasher CLI commands added in session 80.

Covers:
  --generate-manifest   SHA-256 supply-chain manifest creation
  --verify-manifest     Pre-flash integrity check
  --registry            chips_registry.json management
  --conformance-test    Software-only canonical challenge self-test
  --sdk-version         SDK module map + reference table

Run:
  cd D:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher
  python -m pytest tests/test_cli_new.py -v
"""
import hashlib
import json
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ── Stub GUI / serial deps before import ──────────────────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

for _mod in ("tkinter", "tkinter.ttk", "tkinter.filedialog",
             "tkinter.messagebox", "tkinter.simpledialog"):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

if "serial" not in sys.modules:
    sys.modules["serial"] = MagicMock()


# ══════════════════════════════════════════════════════════════════════════════
# §1  _aqpu_p_reference — Python O(1) reference
# ══════════════════════════════════════════════════════════════════════════════

class TestAqpuPReference:
    def setup_method(self):
        from flasher import _aqpu_p_reference
        self.ref = _aqpu_p_reference

    def test_n_zero_returns_zero(self):
        assert self.ref(0) == 0.0

    def test_n4_matches_core_doc(self):
        P = self.ref(4)
        assert abs(P - 0.96822834) < 1e-4, f"N=4: got {P}"

    def test_underflow_regime_exact_one(self):
        assert self.ref(1024) == 1.0
        assert self.ref(4096) == 1.0
        assert self.ref(1_000_000) == 1.0

    def test_n1023_close_to_one(self):
        P = self.ref(1023)
        assert P > 0.999

    def test_result_in_unit_interval(self):
        for N in [1, 4, 10, 53, 54, 100, 512, 1023, 1024, 9999]:
            P = self.ref(N)
            assert 0.0 <= P <= 1.0, f"N={N}: P={P}"

    def test_n53_and_n54_boundary(self):
        # N=53: Regime I (last exact), N=54: Regime II (first logscale)
        # Both should be very close to 1.0
        P53 = self.ref(53)
        P54 = self.ref(54)
        assert P53 > 0.999
        assert P54 > 0.999

    def test_consistent_with_evaluate_probability(self):
        import math
        def _theta(N):
            return math.ldexp(1.0, -(N // 2)) * (0.70710678118654752 if N & 1 else 1.0)

        def direct(N):
            if N == 0: return 0.0
            if N > 1023: return 1.0
            theta = _theta(N)
            k_raw = math.pi / (4.0 * theta) - 0.5
            eps = round(k_raw) - k_raw
            return math.cos(2.0 * eps * theta) ** 2

        for N in [4, 16, 53, 64, 512, 1022, 1023]:
            assert abs(self.ref(N) - direct(N)) < 1e-12, f"N={N}"


# ══════════════════════════════════════════════════════════════════════════════
# §2  _cli_conformance_test — software-only canonical self-test
# ══════════════════════════════════════════════════════════════════════════════

class TestConformanceTestCLI:
    def test_all_5_challenges_pass(self, capsys):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit) as exc:
            _cli_conformance_test(as_json=False)

        assert exc.value.code == 0   # all pass → exit 0
        out = capsys.readouterr().out
        assert "ALL PASS" in out or "PASS" in out

    def test_json_output_structure(self, capsys):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit):
            _cli_conformance_test(as_json=True)

        out = capsys.readouterr().out
        data = json.loads(out)
        assert "conformance_passed" in data
        assert "challenges_tested" in data
        assert "results" in data
        assert isinstance(data["results"], list)

    def test_json_challenges_tested_is_5(self, capsys):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit):
            _cli_conformance_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["challenges_tested"] == 20

    def test_json_all_results_have_required_keys(self, capsys):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit):
            _cli_conformance_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        required = {"N", "P_ref", "P_computed", "delta", "tolerance", "regime", "passed"}
        for r in data["results"]:
            assert required.issubset(r.keys()), f"Missing keys: {required - r.keys()}"

    def test_json_all_passed_true(self, capsys):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit):
            _cli_conformance_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["conformance_passed"] is True
        assert all(r["passed"] for r in data["results"])

    def test_json_sdk_version_field(self, capsys):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit):
            _cli_conformance_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert "sdk_version" in data
        assert data["sdk_version"] == "1.0.0"

    def test_result_p_computed_in_unit_interval(self, capsys):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit):
            _cli_conformance_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        for r in data["results"]:
            assert 0.0 <= r["P_computed"] <= 1.0, f"N={r['N']}: P={r['P_computed']}"

    def test_result_delta_nonnegative(self, capsys):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit):
            _cli_conformance_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        for r in data["results"]:
            assert r["delta"] >= 0.0, f"N={r['N']}: delta={r['delta']}"

    def test_regime_labels_valid(self, capsys):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit):
            _cli_conformance_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        valid_regimes = {"exact", "logscale", "underflow"}
        for r in data["results"]:
            assert r["regime"] in valid_regimes, f"Unknown regime: {r['regime']}"

    def test_exit_zero_on_all_pass(self):
        from flasher import _cli_conformance_test

        with pytest.raises(SystemExit) as exc:
            _cli_conformance_test(as_json=True)

        assert exc.value.code == 0


# ══════════════════════════════════════════════════════════════════════════════
# §3  _cli_sdk_version — SDK module map printout
# ══════════════════════════════════════════════════════════════════════════════

class TestSdkVersionCLI:
    def test_outputs_flasher_version(self, capsys):
        from flasher import _cli_sdk_version
        _cli_sdk_version()
        out = capsys.readouterr().out
        assert "AQPU Flasher" in out

    def test_outputs_sdk_version(self, capsys):
        from flasher import _cli_sdk_version
        _cli_sdk_version()
        out = capsys.readouterr().out
        assert "AQPU C SDK" in out
        assert "1.1.0" in out

    def test_outputs_module_map(self, capsys):
        from flasher import _cli_sdk_version
        _cli_sdk_version()
        out = capsys.readouterr().out
        for module in ["aqpu_core.h", "aqpu_security.h", "aqpu_cluster.h",
                       "aqpu_anti_jam.h", "aqpu_verify.h", "aqpu_conformance.h",
                       "aqpu_link16.h", "aqpu_sdk.c"]:
            assert module in out, f"Missing: {module}"

    def test_outputs_canonical_table_header(self, capsys):
        from flasher import _cli_sdk_version
        _cli_sdk_version()
        out = capsys.readouterr().out
        assert "Canonical reference" in out or "AQPU_CONFORMANCE_VECTORS" in out

    def test_outputs_n4_reference(self, capsys):
        from flasher import _cli_sdk_version
        _cli_sdk_version()
        out = capsys.readouterr().out
        assert "N=4" in out or "N=         4" in out

    def test_outputs_pass_markers(self, capsys):
        from flasher import _cli_sdk_version
        _cli_sdk_version()
        out = capsys.readouterr().out
        assert "✓" in out   # at least one passing vector

    def test_no_exit_called(self):
        from flasher import _cli_sdk_version
        # _cli_sdk_version does not call sys.exit
        _cli_sdk_version()  # must not raise SystemExit


# ══════════════════════════════════════════════════════════════════════════════
# §4  _cli_generate_manifest — supply-chain SHA-256 manifest
# ══════════════════════════════════════════════════════════════════════════════

class TestGenerateManifestCLI:
    def test_creates_sha256_file(self, tmp_path, capsys):
        from flasher import _cli_generate_manifest

        fw = tmp_path / "firmware.bin"
        fw.write_bytes(b"\xDE\xAD\xBE\xEF" * 128)

        # Success path: no sys.exit called, function returns normally
        _cli_generate_manifest(str(fw), as_json=False)

        manifest = tmp_path / "firmware.bin.sha256"
        assert manifest.exists()

    def test_manifest_content_format(self, tmp_path):
        from flasher import _cli_generate_manifest

        data = b"\x01\x02\x03\x04" * 64
        fw = tmp_path / "fw.bin"
        fw.write_bytes(data)

        try:
            _cli_generate_manifest(str(fw), as_json=False)
        except SystemExit:
            pass

        manifest = tmp_path / "fw.bin.sha256"
        assert manifest.exists()
        content = manifest.read_text(encoding="utf-8")
        expected_hash = hashlib.sha256(data).hexdigest()
        assert content.startswith(expected_hash)
        assert "fw.bin" in content

    def test_json_output_has_required_keys(self, tmp_path, capsys):
        from flasher import _cli_generate_manifest

        fw = tmp_path / "fw.bin"
        fw.write_bytes(b"\xFF" * 256)

        try:
            _cli_generate_manifest(str(fw), as_json=True)
        except SystemExit:
            pass

        out = capsys.readouterr().out
        data = json.loads(out)
        for key in ("firmware", "sha256", "manifest", "size_bytes"):
            assert key in data, f"Missing key: {key}"

    def test_json_sha256_is_64_hex_chars(self, tmp_path, capsys):
        from flasher import _cli_generate_manifest

        fw = tmp_path / "fw.bin"
        fw.write_bytes(b"test firmware payload")

        try:
            _cli_generate_manifest(str(fw), as_json=True)
        except SystemExit:
            pass

        out = capsys.readouterr().out
        data = json.loads(out)
        assert len(data["sha256"]) == 64
        assert all(c in "0123456789abcdef" for c in data["sha256"])

    def test_json_size_bytes_correct(self, tmp_path, capsys):
        from flasher import _cli_generate_manifest

        fw_data = b"\xAB\xCD\xEF" * 100  # 300 bytes
        fw = tmp_path / "fw.bin"
        fw.write_bytes(fw_data)

        try:
            _cli_generate_manifest(str(fw), as_json=True)
        except SystemExit:
            pass

        out = capsys.readouterr().out
        data = json.loads(out)
        assert data["size_bytes"] == 300

    def test_missing_firmware_exits_nonzero(self, tmp_path):
        from flasher import _cli_generate_manifest

        with pytest.raises(SystemExit) as exc:
            _cli_generate_manifest(str(tmp_path / "nonexistent.bin"), as_json=False)
        assert exc.value.code == 1

    def test_sha256_value_correct(self, tmp_path, capsys):
        from flasher import _cli_generate_manifest

        fw_data = b"AQPU firmware content for manifest test"
        fw = tmp_path / "fw.bin"
        fw.write_bytes(fw_data)
        expected = hashlib.sha256(fw_data).hexdigest()

        try:
            _cli_generate_manifest(str(fw), as_json=True)
        except SystemExit:
            pass

        out = capsys.readouterr().out
        data = json.loads(out)
        assert data["sha256"] == expected


# ══════════════════════════════════════════════════════════════════════════════
# §5  _cli_verify_manifest — pre-flash integrity verification
# ══════════════════════════════════════════════════════════════════════════════

class TestVerifyManifestCLI:
    def _write_manifest(self, fw_path: Path, data: bytes) -> Path:
        h = hashlib.sha256(data).hexdigest()
        manifest = fw_path.with_suffix(fw_path.suffix + ".sha256")
        manifest.write_text(f"{h}  {fw_path.name}\n", encoding="utf-8")
        return manifest

    def test_correct_manifest_exits_zero(self, tmp_path, capsys):
        from flasher import _cli_verify_manifest

        data = b"\x11\x22\x33\x44" * 64
        fw = tmp_path / "fw.bin"
        fw.write_bytes(data)
        self._write_manifest(fw, data)

        with pytest.raises(SystemExit) as exc:
            _cli_verify_manifest(str(fw), as_json=False)
        assert exc.value.code == 0

    def test_tampered_firmware_exits_nonzero(self, tmp_path):
        from flasher import _cli_verify_manifest

        original = b"\xAB" * 256
        tampered = b"\xCD" * 256
        fw = tmp_path / "fw.bin"
        fw.write_bytes(tampered)          # write tampered version
        self._write_manifest(fw, original)  # but manifest for original

        # Overwrite with different data
        fw.write_bytes(tampered)

        with pytest.raises(SystemExit) as exc:
            _cli_verify_manifest(str(fw), as_json=False)
        assert exc.value.code == 1

    def test_missing_manifest_exits_nonzero(self, tmp_path):
        from flasher import _cli_verify_manifest

        fw = tmp_path / "fw.bin"
        fw.write_bytes(b"\x00" * 256)
        # No .sha256 file created

        with pytest.raises(SystemExit) as exc:
            _cli_verify_manifest(str(fw), as_json=False)
        assert exc.value.code in (1, 2)

    def test_missing_firmware_exits_nonzero(self, tmp_path):
        from flasher import _cli_verify_manifest

        with pytest.raises(SystemExit) as exc:
            _cli_verify_manifest(str(tmp_path / "ghost.bin"), as_json=False)
        assert exc.value.code == 1

    def test_json_output_match_true(self, tmp_path, capsys):
        from flasher import _cli_verify_manifest

        data = b"test payload for verify"
        fw = tmp_path / "fw.bin"
        fw.write_bytes(data)
        self._write_manifest(fw, data)

        with pytest.raises(SystemExit):
            _cli_verify_manifest(str(fw), as_json=True)

        out = capsys.readouterr().out
        result = json.loads(out)
        assert result["match"] is True
        assert "expected" in result
        assert "actual" in result
        assert result["expected"] == result["actual"]

    def test_json_output_match_false_on_tamper(self, tmp_path, capsys):
        from flasher import _cli_verify_manifest

        original = b"original firmware"
        tampered = b"tampered firmware"
        fw = tmp_path / "fw.bin"
        fw.write_bytes(original)
        self._write_manifest(fw, original)
        fw.write_bytes(tampered)   # overwrite after manifest created

        with pytest.raises(SystemExit):
            _cli_verify_manifest(str(fw), as_json=True)

        out = capsys.readouterr().out
        result = json.loads(out)
        assert result["match"] is False
        assert result["expected"] != result["actual"]

    def test_json_hashes_are_64_chars(self, tmp_path, capsys):
        from flasher import _cli_verify_manifest

        data = b"AQPU SDK conformance"
        fw = tmp_path / "fw.bin"
        fw.write_bytes(data)
        self._write_manifest(fw, data)

        with pytest.raises(SystemExit):
            _cli_verify_manifest(str(fw), as_json=True)

        out = capsys.readouterr().out
        result = json.loads(out)
        assert len(result["expected"]) == 64
        assert len(result["actual"]) == 64

    def test_uppercase_manifest_accepted(self, tmp_path):
        from flasher import _cli_verify_manifest

        data = b"case sensitivity test"
        fw = tmp_path / "fw.bin"
        fw.write_bytes(data)
        h_upper = hashlib.sha256(data).hexdigest().upper()
        manifest = fw.with_suffix(fw.suffix + ".sha256")
        manifest.write_text(f"{h_upper}  fw.bin\n", encoding="utf-8")

        with pytest.raises(SystemExit) as exc:
            _cli_verify_manifest(str(fw), as_json=False)
        assert exc.value.code == 0   # case-insensitive compare


# ══════════════════════════════════════════════════════════════════════════════
# §6  _CANONICAL_CHALLENGES — data integrity
# ══════════════════════════════════════════════════════════════════════════════

class TestCanonicalChallengesData:
    def setup_method(self):
        from flasher import _CANONICAL_CHALLENGES, _aqpu_p_reference
        self.challenges = _CANONICAL_CHALLENGES
        self.ref = _aqpu_p_reference

    def test_count_is_20(self):
        assert len(self.challenges) == 20

    def test_all_required_keys_present(self):
        for ch in self.challenges:
            for key in ("N", "P_ref", "regime", "tol"):
                assert key in ch, f"Missing key '{key}' in challenge N={ch.get('N')}"

    def test_all_n_positive(self):
        for ch in self.challenges:
            assert ch["N"] > 0

    def test_all_p_ref_in_unit_interval(self):
        for ch in self.challenges:
            assert 0.0 <= ch["P_ref"] <= 1.0, f"N={ch['N']}: P_ref={ch['P_ref']}"

    def test_all_tolerances_positive(self):
        for ch in self.challenges:
            assert ch["tol"] > 0.0

    def test_regime_labels_valid(self):
        valid = {"exact", "logscale", "underflow"}
        for ch in self.challenges:
            assert ch["regime"] in valid, f"N={ch['N']}: unknown regime {ch['regime']}"

    def test_all_challenges_pass_self_test(self):
        failures = []
        for ch in self.challenges:
            P = self.ref(ch["N"])
            delta = abs(P - ch["P_ref"])
            if delta > ch["tol"]:
                failures.append(
                    f"N={ch['N']}: |P({P:.8f}) - P_ref({ch['P_ref']:.8f})| "
                    f"= {delta:.2e} > tol={ch['tol']:.0e}"
                )
        assert failures == [], "\n".join(failures)

    def test_underflow_regime_has_p_ref_one(self):
        for ch in self.challenges:
            if ch["regime"] == "underflow":
                assert ch["P_ref"] == 1.0, f"N={ch['N']}: underflow must have P_ref=1.0"

    def test_n4_has_correct_p_ref(self):
        ch4 = next(ch for ch in self.challenges if ch["N"] == 4)
        assert abs(ch4["P_ref"] - 0.96822834) < 1e-6


# ══════════════════════════════════════════════════════════════════════════════
# §7  _cli_self_test — comprehensive flasher integrity check
# ══════════════════════════════════════════════════════════════════════════════

class TestSelfTestCLI:
    def test_exits_zero_on_pass(self):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit) as exc:
            _cli_self_test(as_json=True)
        assert exc.value.code == 0

    def test_json_structure_keys(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        for key in ("tool", "version", "self_test_passed", "checks", "failures", "elapsed_ms"):
            assert key in data, f"Missing top-level key: {key}"

    def test_json_checks_subkeys(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        checks = data["checks"]
        for key in ("math_correctness", "regimes_covered", "conformance",
                    "registry_ok", "registry_chips", "sdk_modules"):
            assert key in checks, f"Missing checks key: {key}"

    def test_json_self_test_passed_true(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["self_test_passed"] is True

    def test_json_math_correctness_true(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["checks"]["math_correctness"] is True

    def test_json_regimes_covered_all_three(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        regimes = set(data["checks"]["regimes_covered"])
        assert regimes == {"exact", "logscale", "underflow"}

    def test_json_conformance_5_of_5(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["checks"]["conformance"] == "20/20"

    def test_json_registry_ok_true(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["checks"]["registry_ok"] is True

    def test_json_sdk_modules_is_7(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["checks"]["sdk_modules"] == 7

    def test_json_failures_empty_on_pass(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["failures"] == []

    def test_json_elapsed_ms_positive(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["elapsed_ms"] >= 0.0

    def test_json_version_is_flasher_version(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["version"] == "2.2.0"

    def test_text_output_contains_pass(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=False)

        out = capsys.readouterr().out
        assert "PASS" in out

    def test_text_output_contains_math_ok(self, capsys):
        from flasher import _cli_self_test

        with pytest.raises(SystemExit):
            _cli_self_test(as_json=False)

        out = capsys.readouterr().out
        assert "OK" in out


# ══════════════════════════════════════════════════════════════════════════════
# §8  _cli_benchmark_report — markdown report with SHA-256 integrity
# ══════════════════════════════════════════════════════════════════════════════

class TestBenchmarkReportCLI:
    def test_creates_markdown_file(self, tmp_path):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=False)

        assert Path(out_path).exists()

    def test_markdown_contains_formula(self, tmp_path):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=False)

        content = Path(out_path).read_text(encoding="utf-8")
        assert "cos" in content
        assert "P =" in content

    def test_markdown_contains_three_regimes(self, tmp_path):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=False)

        content = Path(out_path).read_text(encoding="utf-8")
        assert "Regime I" in content or "Exact" in content
        assert "Log-scale" in content or "Regime II" in content
        assert "Underflow" in content or "Regime III" in content

    def test_markdown_contains_conformance_table(self, tmp_path):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=False)

        content = Path(out_path).read_text(encoding="utf-8")
        assert "Conformance" in content or "PASS" in content

    def test_markdown_contains_sha256_signature(self, tmp_path):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=False)

        content = Path(out_path).read_text(encoding="utf-8")
        assert "SHA-256" in content

    def test_json_output_keys(self, tmp_path, capsys):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=True)

        data = json.loads(capsys.readouterr().out)
        for key in ("report_path", "sha256", "all_conformance_pass", "timings_ns", "elapsed_ms"):
            assert key in data, f"Missing key: {key}"

    def test_json_sha256_is_64_hex(self, tmp_path, capsys):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert len(data["sha256"]) == 64
        assert all(c in "0123456789abcdef" for c in data["sha256"])

    def test_json_all_conformance_pass_true(self, tmp_path, capsys):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["all_conformance_pass"] is True

    def test_json_timings_has_five_n_values(self, tmp_path, capsys):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert len(data["timings_ns"]) == 5

    def test_json_timings_ns_all_positive(self, tmp_path, capsys):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=True)

        data = json.loads(capsys.readouterr().out)
        for n, ns in data["timings_ns"].items():
            assert ns > 0.0, f"N={n}: timing={ns}"

    def test_json_report_path_matches_arg(self, tmp_path, capsys):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "my_bench.md")
        _cli_benchmark_report(out_path, as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["report_path"] == out_path

    def test_no_sys_exit_called(self, tmp_path):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=False)  # must not raise SystemExit

    def test_elapsed_ms_positive(self, tmp_path, capsys):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=True)

        data = json.loads(capsys.readouterr().out)
        assert data["elapsed_ms"] >= 0.0

    def test_markdown_hardware_table_present(self, tmp_path):
        from flasher import _cli_benchmark_report

        out_path = str(tmp_path / "bench.md")
        _cli_benchmark_report(out_path, as_json=False)

        content = Path(out_path).read_text(encoding="utf-8")
        assert "STM32H743" in content
        assert "18 ns" in content
