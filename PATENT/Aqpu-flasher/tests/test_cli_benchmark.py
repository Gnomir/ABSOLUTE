"""
Tests for _cli_benchmark_report (flasher.py).

Covers:
  - File creation and content structure
  - SHA-256 integrity hash
  - JSON output mode (all required keys)
  - Timing measurements present for all 5 N values
  - Conformance rows in report
  - Hardware table, competitive analysis, security features
  - Custom vs default output path

Run:
  cd E:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher
  python -m pytest tests/test_cli_benchmark.py -v
"""
import hashlib
import json
import os
import sys
import tempfile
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

def _run_benchmark(output_path: str = "", as_json: bool = False,
                   capture_stdout: bool = False):
    from flasher import _cli_benchmark_report
    if capture_stdout:
        buf = StringIO()
        with patch("sys.stdout", buf):
            _cli_benchmark_report(output_path, as_json)
        return buf.getvalue()
    _cli_benchmark_report(output_path, as_json)


# ══════════════════════════════════════════════════════════════════════════════
# §1  File creation
# ══════════════════════════════════════════════════════════════════════════════

class TestBenchmarkFileCreation:

    def test_creates_file_at_custom_path(self, tmp_path):
        out = str(tmp_path / "bench.md")
        _run_benchmark(out)
        assert Path(out).exists()

    def test_file_is_not_empty(self, tmp_path):
        out = str(tmp_path / "bench.md")
        _run_benchmark(out)
        assert Path(out).stat().st_size > 500

    def test_default_path_created_in_cwd(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        _run_benchmark()
        md_files = list(tmp_path.glob("aqpu_benchmark_*.md"))
        assert len(md_files) == 1

    def test_default_filename_starts_with_aqpu_benchmark(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        _run_benchmark()
        names = [f.name for f in tmp_path.glob("*.md")]
        assert any(n.startswith("aqpu_benchmark_") for n in names)


# ══════════════════════════════════════════════════════════════════════════════
# §2  Markdown content structure
# ══════════════════════════════════════════════════════════════════════════════

class TestBenchmarkMarkdownContent:

    @pytest.fixture(autouse=True)
    def _report(self, tmp_path):
        out = str(tmp_path / "r.md")
        _run_benchmark(out)
        self.content = Path(out).read_text(encoding="utf-8")

    def test_has_title(self):
        assert "# AQPU Benchmark Report" in self.content

    def test_has_core_formula_section(self):
        assert "## Core Formula" in self.content

    def test_formula_present(self):
        assert "P = cos" in self.content
        assert "2εθ" in self.content or "cos^2" in self.content or "cos²" in self.content

    def test_has_three_regime_section(self):
        assert "Three-Regime" in self.content or "Regime" in self.content

    def test_has_python_latency_section(self):
        assert "Python Reference Latency" in self.content

    def test_has_hardware_section(self):
        assert "Hardware Performance" in self.content

    def test_stm32_present_in_hardware(self):
        assert "STM32H743" in self.content

    def test_has_conformance_section(self):
        assert "Conformance" in self.content

    def test_has_competitive_analysis(self):
        assert "Competitive Analysis" in self.content or "IBM Quantum" in self.content

    def test_has_security_features(self):
        assert "Security Features" in self.content or "PUF" in self.content

    def test_timing_n4_present(self):
        assert "4" in self.content

    def test_timing_n1000000_present(self):
        assert "1,000,000" in self.content or "1000000" in self.content

    def test_has_integrity_sha256(self):
        assert "SHA-256:" in self.content


# ══════════════════════════════════════════════════════════════════════════════
# §3  SHA-256 integrity
# ══════════════════════════════════════════════════════════════════════════════

class TestBenchmarkIntegrity:

    def test_sha256_hash_is_64_hex_chars(self, tmp_path):
        out = str(tmp_path / "r.md")
        _run_benchmark(out)
        content = Path(out).read_text(encoding="utf-8")
        import re
        m = re.search(r"SHA-256: ([0-9a-f]{64})", content)
        assert m is not None, "SHA-256 hash not found in report"

    def test_sha256_is_valid_hex(self, tmp_path):
        out = str(tmp_path / "r.md")
        _run_benchmark(out)
        content = Path(out).read_text(encoding="utf-8")
        import re
        m = re.search(r"SHA-256: ([0-9a-f]+)", content)
        assert m and len(m.group(1)) == 64


# ══════════════════════════════════════════════════════════════════════════════
# §4  JSON output mode
# ══════════════════════════════════════════════════════════════════════════════

class TestBenchmarkJsonOutput:

    @pytest.fixture(autouse=True)
    def _json(self, tmp_path):
        out = str(tmp_path / "r.md")
        raw = _run_benchmark(out, as_json=True, capture_stdout=True)
        self.data = json.loads(raw)
        self.out_path = out

    def test_json_has_report_path(self):
        assert "report_path" in self.data

    def test_json_has_sha256(self):
        assert "sha256" in self.data
        assert len(self.data["sha256"]) == 64

    def test_json_sha256_is_lowercase_hex(self):
        h = self.data["sha256"]
        assert h == h.lower()
        int(h, 16)  # raises if not valid hex

    def test_json_has_all_conformance_pass(self):
        assert "all_conformance_pass" in self.data

    def test_json_conformance_is_true(self):
        assert self.data["all_conformance_pass"] is True

    def test_json_has_timings_ns(self):
        assert "timings_ns" in self.data

    def test_json_timings_has_five_entries(self):
        assert len(self.data["timings_ns"]) == 5

    def test_json_has_generated_at(self):
        assert "generated_at" in self.data

    def test_json_generated_at_is_iso_format(self):
        ts = self.data["generated_at"]
        assert "T" in ts and "Z" in ts

    def test_json_has_elapsed_ms(self):
        assert "elapsed_ms" in self.data

    def test_json_elapsed_ms_is_positive(self):
        assert self.data["elapsed_ms"] > 0

    def test_json_timings_all_positive(self):
        for k, v in self.data["timings_ns"].items():
            assert v > 0, f"N={k}: timing={v}"
