"""
AQPU Verifier & UP CLI test suite
Tests: ISA verification (collapse, fma_cplx, bitrev, log_reduce, dac_out, puf, morton)
       + CLI entry point commands
"""
import sys
import json
from pathlib import Path
from io import StringIO

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from flash_engine import SimulationFlashEngine
from verifier import AQPUVerifier, VerificationResult


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_verifier(chip="stm32h743") -> AQPUVerifier:
    eng = SimulationFlashEngine(port="SIM", chip_id=chip)
    return AQPUVerifier(eng)


def _run(chip="stm32h743") -> VerificationResult:
    return _make_verifier(chip).run(chip)


# ── VerificationResult scoring ────────────────────────────────────────────────

class TestVerificationResult:

    def test_all_pass_verdict_verified(self):
        vr = VerificationResult(
            chip="stm32h743", protocol="simulation",
            collapse_ok=True, fma_cplx_ok=True, bitrev_ok=True,
            log_reduce_ok=True, dac_out_ok=True, puf_ok=True, morton_ok=True,
        )
        assert vr.verdict == "VERIFIED"
        assert vr.score == pytest.approx(1.0)

    def test_partial_verdict(self):
        vr = VerificationResult(
            chip="stm32h743", protocol="simulation",
            collapse_ok=True, fma_cplx_ok=True, bitrev_ok=True,
            log_reduce_ok=True, dac_out_ok=False, puf_ok=False, morton_ok=False,
        )
        assert vr.verdict == "PARTIAL"
        assert vr.score == pytest.approx(4/7)

    def test_all_fail_verdict_failed(self):
        vr = VerificationResult(chip="test", protocol="sim")
        assert vr.verdict == "FAILED"
        assert vr.score == pytest.approx(0.0)


# ── Individual instruction verification ───────────────────────────────────────

class TestAQPUVerifierInstructions:

    def test_collapse_ok(self):
        vr = _run()
        assert vr.collapse_ok is True
        assert "n=10" in vr.details["collapse"]
        assert "n=1000000" in vr.details["collapse"]

    def test_fma_cplx_ok(self):
        vr = _run()
        assert vr.fma_cplx_ok is True

    def test_bitrev_ok(self):
        vr = _run()
        assert vr.bitrev_ok is True
        assert vr.details["bitrev"]["bitrev(1,4)"]["expected"] == 8

    def test_log_reduce_ok(self):
        vr = _run()
        assert vr.log_reduce_ok is True

    def test_dac_out_ok(self):
        vr = _run()
        assert vr.dac_out_ok is True

    def test_puf_ok(self):
        vr = _run()
        assert vr.puf_ok is True

    def test_morton_ok(self):
        vr = _run()
        assert vr.morton_ok is True
        assert vr.details["morton"]["morton(1,1)"]["expected"] == 3

    def test_full_run_verified(self):
        vr = _run()
        assert vr.verdict == "VERIFIED"
        assert vr.score == pytest.approx(1.0)

    def test_chip_name_in_result(self):
        vr = _make_verifier("nrf52840").run("nrf52840")
        assert vr.chip == "nrf52840"

    def test_protocol_simulation(self):
        vr = _run()
        assert vr.protocol == "simulation"

    def test_aqpu_version_set(self):
        vr = _run()
        assert vr.aqpu_version == "1.0"

    def test_details_all_keys_present(self):
        vr = _run()
        for key in ["collapse", "fma_cplx", "bitrev", "log_reduce", "dac_out", "puf", "morton"]:
            assert key in vr.details, f"Missing details key: {key}"


# ── Mathematical correctness checks ───────────────────────────────────────────

class TestMathematicalCorrectness:

    def test_collapse_dominant_in_range(self):
        import math
        for n in [10, 100, 1000, 1_000_000]:
            theta = math.asin(1.0 / math.sqrt(2 ** min(n, 53)))
            k = round(math.pi / (4 * theta) - 0.5)
            angle = (2 * k + 1) * theta
            dominant = max(abs(math.cos(angle)), abs(math.sin(angle)))
            assert 0 < dominant <= 1.0001, f"n={n}: dominant={dominant}"

    def test_morton_z_curve_properties(self):
        def morton(d1, d2):
            def il(v):
                v = (v | (v << 8)) & 0x00FF00FF
                v = (v | (v << 4)) & 0x0F0F0F0F
                v = (v | (v << 2)) & 0x33333333
                v = (v | (v << 1)) & 0x55555555
                return v
            return il(d1) | (il(d2) << 1)

        assert morton(0, 0) == 0
        assert morton(1, 0) == 1
        assert morton(0, 1) == 2
        assert morton(1, 1) == 3
        # Z-curve: (2,2) should be 12
        assert morton(2, 2) == 12

    def test_puf_produces_different_results_per_seed(self):
        def puf(logical, seed):
            s = (logical * 0x9E3779B1) & 0xFFFFFFFF
            s ^= seed
            s = ((s << 13) | (s >> 19)) & 0xFFFFFFFF
            return s & 0x1FFFF

        for logical in [0, 1, 100, 65535]:
            assert puf(logical, 0xDEADBEEF) != puf(logical, 0xCAFEBABE) or logical == 0


# ── UP CLI commands ───────────────────────────────────────────────────────────

class TestUPCLI:

    def _run_cli(self, args):
        from up import main
        return main(args)

    def test_chips_command(self):
        rc = self._run_cli(["chips"])
        assert rc == 0

    def test_profile_simulation(self):
        rc = self._run_cli(["profile", "--port", "SIM", "--simulate"])
        assert rc == 0

    def test_profile_json(self, capsys):
        self._run_cli(["profile", "--port", "SIM", "--simulate", "--json"])
        captured = capsys.readouterr()
        # Extract JSON block: from first '{' to last '}'
        text = captured.out
        start = text.find("{")
        end = text.rfind("}") + 1
        assert start != -1, "No JSON block in output"
        data = json.loads(text[start:end])
        assert "chip_id" in data

    def test_flash_simulation(self):
        rc = self._run_cli(["flash", "--chip", "stm32h743", "--port", "SIM", "--simulate"])
        assert rc == 0

    def test_flash_nrf52840(self):
        rc = self._run_cli(["flash", "--chip", "nrf52840", "--port", "SIM", "--simulate"])
        assert rc == 0

    def test_verify_simulation(self):
        rc = self._run_cli(["verify", "--port", "SIM", "--simulate"])
        assert rc == 0

    def test_flash_unknown_chip_returns_error(self):
        rc = self._run_cli(["flash", "--chip", "unknown_chip_xyz", "--port", "SIM", "--simulate"])
        assert rc != 0
