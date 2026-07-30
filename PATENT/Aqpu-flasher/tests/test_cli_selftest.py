"""
Tests for _cli_self_test (flasher.py).

Covers:
  - JSON output: all required keys present and correct types
  - All 5 checks pass (math, regimes, conformance, registry, SDK modules)
  - Text (non-JSON) output contains expected markers
  - failures list is empty on healthy system
  - elapsed_ms is measured

Run:
  cd E:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher
  python -m pytest tests/test_cli_selftest.py -v
"""
import json
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

for _mod in ("tkinter", "tkinter.ttk", "tkinter.filedialog",
             "tkinter.messagebox", "tkinter.simpledialog"):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

if "serial" not in sys.modules:
    sys.modules["serial"] = MagicMock()


# ── Helpers ──────────────────────────────────────────────────────────────────

def _run_selftest_json() -> dict:
    from flasher import _cli_self_test
    buf = StringIO()
    with patch("sys.stdout", buf), patch("sys.exit"):
        _cli_self_test(as_json=True)
    return json.loads(buf.getvalue())


def _run_selftest_text() -> str:
    from flasher import _cli_self_test
    buf = StringIO()
    with patch("sys.stdout", buf), patch("sys.exit"):
        _cli_self_test(as_json=False)
    return buf.getvalue()


# ══════════════════════════════════════════════════════════════════════════════
# §1  JSON structure — required keys
# ══════════════════════════════════════════════════════════════════════════════

class TestSelfTestJsonKeys:

    @pytest.fixture(autouse=True)
    def _data(self):
        self.data = _run_selftest_json()

    def test_has_tool_key(self):
        assert "tool" in self.data

    def test_tool_is_aqpu_flasher(self):
        assert self.data["tool"] == "AQPU Flasher"

    def test_has_version_key(self):
        assert "version" in self.data

    def test_version_is_correct(self):
        assert self.data["version"] == "2.2.0"

    def test_has_self_test_passed(self):
        assert "self_test_passed" in self.data

    def test_has_checks(self):
        assert "checks" in self.data

    def test_has_failures(self):
        assert "failures" in self.data

    def test_failures_is_list(self):
        assert isinstance(self.data["failures"], list)

    def test_has_elapsed_ms(self):
        assert "elapsed_ms" in self.data


# ══════════════════════════════════════════════════════════════════════════════
# §2  All checks pass
# ══════════════════════════════════════════════════════════════════════════════

class TestSelfTestChecks:

    @pytest.fixture(autouse=True)
    def _data(self):
        self.data = _run_selftest_json()
        self.checks = self.data["checks"]

    def test_overall_pass(self):
        assert self.data["self_test_passed"] is True

    def test_math_correctness(self):
        assert self.checks["math_correctness"] is True

    def test_regimes_covered_is_list(self):
        assert isinstance(self.checks["regimes_covered"], list)

    def test_all_three_regimes_present(self):
        regimes = set(self.checks["regimes_covered"])
        assert regimes == {"exact", "logscale", "underflow"}

    def test_conformance_fraction_format(self):
        conf = self.checks["conformance"]
        assert "/" in conf, f"Expected 'N/N' format, got: {conf}"

    def test_conformance_all_pass(self):
        conf = self.checks["conformance"]
        num, denom = conf.split("/")
        assert int(num) == int(denom)

    def test_registry_ok(self):
        assert self.checks["registry_ok"] is True

    def test_sdk_modules_count(self):
        assert self.checks["sdk_modules"] == 7

    def test_failures_empty_on_pass(self):
        assert self.data["failures"] == []


# ══════════════════════════════════════════════════════════════════════════════
# §3  Timing
# ══════════════════════════════════════════════════════════════════════════════

class TestSelfTestTiming:

    def test_elapsed_ms_positive(self):
        data = _run_selftest_json()
        assert data["elapsed_ms"] > 0

    def test_elapsed_ms_is_float(self):
        data = _run_selftest_json()
        assert isinstance(data["elapsed_ms"], float)

    def test_elapsed_ms_reasonable_range(self):
        data = _run_selftest_json()
        assert data["elapsed_ms"] < 10_000


# ══════════════════════════════════════════════════════════════════════════════
# §4  Text output mode
# ══════════════════════════════════════════════════════════════════════════════

class TestSelfTestTextOutput:

    @pytest.fixture(autouse=True)
    def _text(self):
        self.text = _run_selftest_text()

    def test_contains_pass_marker(self):
        assert "PASS" in self.text

    def test_contains_version(self):
        assert "2.2.0" in self.text

    def test_contains_math_label(self):
        assert "Math" in self.text or "math" in self.text.lower()

    def test_contains_regimes_label(self):
        assert "Regime" in self.text or "regime" in self.text.lower()

    def test_contains_conformance_label(self):
        assert "Conformance" in self.text or "conformance" in self.text.lower()

    def test_contains_separator_line(self):
        assert "=" * 10 in self.text
