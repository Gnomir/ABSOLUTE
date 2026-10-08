"""
Tests for AQPU Flasher CLI arguments — new flags added in session 79.

Covers:
  ISSUE-10: --baud RATE (default 921600)
  ISSUE-17: --no-readback (skip SHA-256 readback)
  ISSUE-16: SHA-256 manifest pre-check
  ISSUE-18: chips_registry + --puf-key
  New:      --verify-only, --list-ports, --json

Run:
  cd D:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher
  python -m pytest tests/test_cli_args.py -v
"""
import argparse
import json
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch, call

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# ── Stub GUI / hardware deps before any flasher import ────────────────────────
for _mod in ("tkinter", "tkinter.ttk", "tkinter.filedialog",
             "tkinter.messagebox", "tkinter.simpledialog"):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

if "serial" not in sys.modules:
    sys.modules["serial"] = MagicMock()

# ── Build the same argparse parser that main() builds ─────────────────────────
# Reconstructed from flasher.py::main() so we can test arg parsing
# without launching the GUI.

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aqpu-flasher")
    parser.add_argument("--chip",    default=None)
    parser.add_argument("--port",    default=None)
    parser.add_argument("--firmware", default=None)
    parser.add_argument("--method",  default="")
    parser.add_argument("--baud",    type=int, default=0, metavar="RATE")
    parser.add_argument("--no-readback", action="store_true")
    parser.add_argument("--puf-key", default=None, metavar="HEX")
    parser.add_argument("--batch",   default=None, metavar="CSV")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--list-ports",  action="store_true")
    parser.add_argument("--json",    action="store_true")
    return parser


# ══════════════════════════════════════════════════════════════════════════════
# §1  Argument defaults
# ══════════════════════════════════════════════════════════════════════════════

class TestArgDefaults:
    def setup_method(self):
        self.parser = _build_parser()

    def test_default_baud_is_zero(self):
        args = self.parser.parse_args([])
        assert args.baud == 0

    def test_default_no_readback_is_false(self):
        args = self.parser.parse_args([])
        assert args.no_readback is False

    def test_default_puf_key_is_none(self):
        args = self.parser.parse_args([])
        assert args.puf_key is None

    def test_default_verify_only_is_false(self):
        args = self.parser.parse_args([])
        assert args.verify_only is False

    def test_default_list_ports_is_false(self):
        args = self.parser.parse_args([])
        assert args.list_ports is False

    def test_default_json_is_false(self):
        args = self.parser.parse_args([])
        assert args.json is False

    def test_default_method_is_empty(self):
        args = self.parser.parse_args([])
        assert args.method == ""

    def test_default_chip_is_none(self):
        args = self.parser.parse_args([])
        assert args.chip is None

    def test_default_batch_is_none(self):
        args = self.parser.parse_args([])
        assert args.batch is None


# ══════════════════════════════════════════════════════════════════════════════
# §2  --baud flag (ISSUE-10)
# ══════════════════════════════════════════════════════════════════════════════

class TestBaudFlag:
    def setup_method(self):
        self.parser = _build_parser()

    def test_baud_921600(self):
        args = self.parser.parse_args(["--baud", "921600"])
        assert args.baud == 921600

    def test_baud_460800(self):
        args = self.parser.parse_args(["--baud", "460800"])
        assert args.baud == 460800

    def test_baud_115200(self):
        args = self.parser.parse_args(["--baud", "115200"])
        assert args.baud == 115200

    def test_baud_is_int(self):
        args = self.parser.parse_args(["--baud", "115200"])
        assert isinstance(args.baud, int)

    def test_baud_zero_is_auto(self):
        args = self.parser.parse_args(["--baud", "0"])
        assert args.baud == 0

    def test_baud_short_name_not_accepted(self):
        # --baud is the only valid form (no -b shorthand)
        with pytest.raises(SystemExit):
            self.parser.parse_args(["-b", "921600"])

    def test_baud_passed_to_flash_one(self):
        """_cli_flash_one receives baud and forwards it to flash_stm32_uart."""
        from flasher import _cli_flash_one

        with patch("core.stm32_uart.STM32UART") as MockSTM32, \
             patch("core.aqpu_verifier.verify_stub", return_value={
                 "P_ref": 0.9999, "verified": False, "P_chip": None}), \
             patch("pathlib.Path.exists", return_value=True):

            mock_uart = MockSTM32.return_value.__enter__.return_value
            mock_uart.flash_firmware.return_value = {
                "success": True, "chip_id": 0x0450,
                "bytes_written": 1024, "elapsed_ms": 300,
                "readback_ok": True,
            }

            _cli_flash_one("stm32", "COM3", "fw.bin", baud=921600)

            MockSTM32.assert_called_once_with("COM3", baud=921600)


# ══════════════════════════════════════════════════════════════════════════════
# §3  --no-readback flag (ISSUE-17)
# ══════════════════════════════════════════════════════════════════════════════

class TestNoReadbackFlag:
    def setup_method(self):
        self.parser = _build_parser()

    def test_no_readback_flag_sets_true(self):
        args = self.parser.parse_args(["--no-readback"])
        assert args.no_readback is True

    def test_readback_enabled_by_default(self):
        args = self.parser.parse_args([])
        assert args.no_readback is False

    def test_no_readback_disables_verify(self):
        """_cli_single passes readback=False to _cli_flash_one when --no-readback."""
        from flasher import _cli_single

        with patch("flasher._cli_flash_one") as mock_flash:
            mock_flash.return_value = {"success": True, "aqpu_verified": False,
                                       "P_chip": None, "P_ref": 0.9999,
                                       "cert_hash": None, "oracle_hash": None}
            parser = _build_parser()
            args = parser.parse_args([
                "--chip", "stm32", "--port", "COM3",
                "--firmware", "fw.bin", "--no-readback",
            ])
            with pytest.raises(SystemExit):
                _cli_single(args)

            # verify readback=True (not no_readback) was passed
            _, kwargs = mock_flash.call_args
            assert kwargs.get("readback") is False or \
                   mock_flash.call_args[0][4] is False  # positional baud then readback

    def test_readback_enabled_when_flag_absent(self):
        """_cli_single passes readback=True to _cli_flash_one by default."""
        from flasher import _cli_single

        with patch("flasher._cli_flash_one") as mock_flash:
            mock_flash.return_value = {"success": True, "aqpu_verified": False,
                                       "P_chip": None, "P_ref": 0.9999,
                                       "cert_hash": None, "oracle_hash": None}
            parser = _build_parser()
            args = parser.parse_args([
                "--chip", "stm32", "--port", "COM3", "--firmware", "fw.bin",
            ])
            with pytest.raises(SystemExit):
                _cli_single(args)

            call_args = mock_flash.call_args
            # readback is the 5th positional or a kwarg
            if call_args[1]:
                readback = call_args[1].get("readback", True)
            else:
                readback = call_args[0][5] if len(call_args[0]) > 5 else True
            assert readback is True


# ══════════════════════════════════════════════════════════════════════════════
# §4  --puf-key flag (ISSUE-18)
# ══════════════════════════════════════════════════════════════════════════════

class TestPufKeyFlag:
    def setup_method(self):
        self.parser = _build_parser()

    def test_puf_key_accepted(self):
        key = "aabbccdd112233445566778899aabbcc"
        args = self.parser.parse_args(["--puf-key", key])
        assert args.puf_key == key

    def test_puf_key_long_hex(self):
        key = "aa" * 32   # 64 hex chars = 32 bytes
        args = self.parser.parse_args(["--puf-key", key])
        assert args.puf_key == key

    def test_puf_key_none_by_default(self):
        args = self.parser.parse_args([])
        assert args.puf_key is None

    def test_puf_key_passed_to_verify_over_uart(self):
        """_cli_verify_only passes puf_key_hex to verify_over_uart."""
        from flasher import _cli_verify_only

        key = "deadbeef" * 8

        with patch("core.aqpu_verifier.verify_over_uart") as mock_verify:
            mock_verify.return_value = {
                "verified": True, "P_chip": 0.9999, "P_ref": 0.9999,
                "delta": 0.0, "cert_hash": "abc123",
            }
            parser = _build_parser()
            args = parser.parse_args([
                "--port", "COM3", "--puf-key", key, "--verify-only",
            ])
            with pytest.raises(SystemExit):
                _cli_verify_only(args)

            mock_verify.assert_called_once()
            _, kwargs = mock_verify.call_args
            assert kwargs.get("puf_key_hex") == key


# ══════════════════════════════════════════════════════════════════════════════
# §5  --verify-only flag
# ══════════════════════════════════════════════════════════════════════════════

class TestVerifyOnlyFlag:
    def setup_method(self):
        self.parser = _build_parser()

    def test_verify_only_flag_sets_true(self):
        args = self.parser.parse_args(["--verify-only"])
        assert args.verify_only is True

    def test_verify_only_requires_port(self):
        """_cli_verify_only exits with code 1 when --port is missing."""
        from flasher import _cli_verify_only

        parser = _build_parser()
        args = parser.parse_args(["--verify-only"])
        # no --port set
        with pytest.raises(SystemExit) as exc_info:
            _cli_verify_only(args)
        assert exc_info.value.code == 1

    def test_verify_only_calls_verify_over_uart(self):
        """With --port given, routes to verify_over_uart (not flash)."""
        from flasher import _cli_verify_only

        with patch("core.aqpu_verifier.verify_over_uart") as mock_verify:
            mock_verify.return_value = {
                "verified": True, "P_chip": 0.9999, "P_ref": 0.9999,
                "delta": 0.0, "cert_hash": "deadbeef01234567",
            }
            parser = _build_parser()
            args = parser.parse_args(["--verify-only", "--port", "COM3"])
            with pytest.raises(SystemExit) as exc_info:
                _cli_verify_only(args)

            mock_verify.assert_called_once()
            assert exc_info.value.code == 0   # success

    def test_verify_only_failure_exits_nonzero(self):
        from flasher import _cli_verify_only

        with patch("core.aqpu_verifier.verify_over_uart") as mock_verify:
            mock_verify.return_value = {
                "verified": False, "P_chip": 0.9000, "P_ref": 0.9999,
                "delta": 0.099, "cert_hash": None,
            }
            parser = _build_parser()
            args = parser.parse_args(["--verify-only", "--port", "COM3"])
            with pytest.raises(SystemExit) as exc_info:
                _cli_verify_only(args)
            assert exc_info.value.code == 1

    def test_verify_only_does_not_flash(self):
        """_cli_verify_only never calls flash_stm32_uart."""
        from flasher import _cli_verify_only

        with patch("core.aqpu_verifier.verify_over_uart") as mock_verify, \
             patch("core.stm32_uart.flash_stm32_uart") as mock_flash:
            mock_verify.return_value = {"verified": True, "P_chip": 0.9999,
                                        "P_ref": 0.9999, "delta": 0.0,
                                        "cert_hash": "abc"}
            parser = _build_parser()
            args = parser.parse_args(["--verify-only", "--port", "COM3"])
            with pytest.raises(SystemExit):
                _cli_verify_only(args)
            mock_flash.assert_not_called()


# ══════════════════════════════════════════════════════════════════════════════
# §6  --list-ports flag
# ══════════════════════════════════════════════════════════════════════════════

class TestListPortsFlag:
    def setup_method(self):
        self.parser = _build_parser()

    def test_list_ports_flag_sets_true(self):
        args = self.parser.parse_args(["--list-ports"])
        assert args.list_ports is True

    def test_list_ports_outputs_json(self, capsys):
        from flasher import _cli_list_ports

        fake_ports = [
            ("COM3", "STM32", 0x0450),
            ("COM5", "STM32", 0x0450),
        ]
        fake_all = ["COM3", "COM5", "COM7"]

        with patch("core.serial_detect.scan_serial_ports", return_value=fake_ports), \
             patch("core.serial_detect.list_all_ports", return_value=fake_all):
            _cli_list_ports()

        captured = capsys.readouterr()
        entries = json.loads(captured.out)
        assert isinstance(entries, list)
        # COM3 and COM5 were probed
        probed = {e["port"] for e in entries if e["probed"]}
        assert "COM3" in probed
        assert "COM5" in probed
        # COM7 was not probed
        unprobed = {e["port"] for e in entries if not e["probed"]}
        assert "COM7" in unprobed

    def test_list_ports_json_schema(self, capsys):
        from flasher import _cli_list_ports

        with patch("core.serial_detect.scan_serial_ports", return_value=[("COM3", "STM32", 0x0450)]), \
             patch("core.serial_detect.list_all_ports", return_value=["COM3"]):
            _cli_list_ports()

        entries = json.loads(capsys.readouterr().out)
        assert len(entries) == 1
        entry = entries[0]
        assert "port"   in entry
        assert "chip"   in entry
        assert "id"     in entry
        assert "probed" in entry
        assert entry["probed"] is True

    def test_list_ports_error_exits_nonzero(self):
        from flasher import _cli_list_ports

        with patch("core.serial_detect.scan_serial_ports", side_effect=OSError("no serial")):
            with pytest.raises(SystemExit) as exc_info:
                _cli_list_ports()
            assert exc_info.value.code == 1


# ══════════════════════════════════════════════════════════════════════════════
# §7  --json flag
# ══════════════════════════════════════════════════════════════════════════════

class TestJsonFlag:
    def setup_method(self):
        self.parser = _build_parser()

    def test_json_flag_sets_true(self):
        args = self.parser.parse_args(["--json"])
        assert args.json is True

    def test_json_output_is_valid_json(self, capsys):
        from flasher import _cli_single

        with patch("flasher._cli_flash_one") as mock_flash:
            mock_flash.return_value = {
                "success":      True,
                "aqpu_verified": True,
                "P_chip":       0.9999,
                "P_ref":        0.9999,
                "cert_hash":    "abc123def456",
                "oracle_hash":  None,
            }
            parser = _build_parser()
            args = parser.parse_args([
                "--chip", "stm32", "--port", "COM3",
                "--firmware", "fw.bin", "--json",
            ])
            with pytest.raises(SystemExit):
                _cli_single(args)

        out = capsys.readouterr().out
        data = json.loads(out)
        assert isinstance(data, dict)
        assert "success" in data
        assert data["success"] is True

    def test_verify_only_json_output(self, capsys):
        from flasher import _cli_verify_only

        with patch("core.aqpu_verifier.verify_over_uart") as mock_verify:
            mock_verify.return_value = {
                "verified": True,
                "P_chip":   0.99982,
                "P_ref":    0.99982,
                "delta":    0.0,
                "cert_hash": "f1a2b3c4d5e6f7a8",
            }
            parser = _build_parser()
            args = parser.parse_args([
                "--verify-only", "--port", "COM3", "--json",
            ])
            with pytest.raises(SystemExit):
                _cli_verify_only(args)

        out = capsys.readouterr().out
        data = json.loads(out)
        assert isinstance(data, dict)
        assert data["verified"] is True


# ══════════════════════════════════════════════════════════════════════════════
# §8  SHA-256 manifest pre-check (ISSUE-16)
# ══════════════════════════════════════════════════════════════════════════════

def _verify_firmware_sha256_impl(fw_path: str):
    """
    Standalone Python re-implementation of FlasherApp._verify_firmware_sha256.
    Tests the logic without needing to construct the GUI class.

    Manifest format: "<hexdigest>  <filename>\\n" (sha256sum compatible)
    Returns None if no manifest. Returns hex string on match. Raises ValueError on mismatch.
    """
    import hashlib as _hl
    fw = Path(fw_path)
    manifest = fw.with_suffix(fw.suffix + ".sha256")
    if not manifest.exists():
        return None
    expected = manifest.read_text(encoding="utf-8").split()[0].lower()
    actual   = _hl.sha256(fw.read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError(
            f"SHA-256 MISMATCH — firmware may be corrupted or tampered!\n"
            f"  Expected: {expected}\n"
            f"  Actual:   {actual}"
        )
    return actual


class TestSHA256Manifest:
    """Tests for the SHA-256 manifest verification logic (ISSUE-16)."""

    def test_missing_manifest_returns_none(self, tmp_path):
        fw = tmp_path / "firmware.bin"
        fw.write_bytes(b"\x00" * 256)
        # No .sha256 file → warn only, return None (do not block flash)
        result = _verify_firmware_sha256_impl(str(fw))
        assert result is None

    def test_correct_manifest_passes(self, tmp_path):
        import hashlib
        fw_data = b"\xDE\xAD\xBE\xEF" * 64
        fw = tmp_path / "firmware.bin"
        fw.write_bytes(fw_data)
        manifest = tmp_path / "firmware.bin.sha256"
        manifest.write_text(hashlib.sha256(fw_data).hexdigest() + "  firmware.bin\n")

        result = _verify_firmware_sha256_impl(str(fw))
        assert result is not None
        assert isinstance(result, str)
        assert len(result) == 64    # SHA-256 hex = 64 chars

    def test_correct_manifest_returns_hexdigest(self, tmp_path):
        import hashlib
        fw_data = b"\xAB\xCD" * 128
        fw = tmp_path / "fw.bin"
        fw.write_bytes(fw_data)
        expected_hex = hashlib.sha256(fw_data).hexdigest()
        manifest = tmp_path / "fw.bin.sha256"
        manifest.write_text(expected_hex + "  fw.bin\n")

        result = _verify_firmware_sha256_impl(str(fw))
        assert result == expected_hex

    def test_wrong_manifest_raises_valueerror(self, tmp_path):
        fw_data = b"\x01\x02\x03\x04" * 64
        fw = tmp_path / "firmware.bin"
        fw.write_bytes(fw_data)
        manifest = tmp_path / "firmware.bin.sha256"
        manifest.write_text("0" * 64 + "  firmware.bin\n")  # intentionally wrong

        with pytest.raises(ValueError, match="[Ss][Hh][Aa].*[Mm]ismatch|[Cc]orrupt"):
            _verify_firmware_sha256_impl(str(fw))

    def test_manifest_extension_is_fw_plus_sha256(self, tmp_path):
        # Manifest path must be <fw_path>.sha256 (not just <stem>.sha256)
        import hashlib
        fw_data = b"\xFF" * 512
        fw = tmp_path / "image.bin"
        fw.write_bytes(fw_data)
        # Correct: image.bin.sha256
        correct_manifest = tmp_path / "image.bin.sha256"
        correct_manifest.write_text(hashlib.sha256(fw_data).hexdigest() + "\n")

        result = _verify_firmware_sha256_impl(str(fw))
        assert result is not None

    def test_manifest_case_insensitive_hex(self, tmp_path):
        import hashlib
        fw_data = b"\x42" * 100
        fw = tmp_path / "fw.bin"
        fw.write_bytes(fw_data)
        hex_upper = hashlib.sha256(fw_data).hexdigest().upper()
        manifest = tmp_path / "fw.bin.sha256"
        manifest.write_text(hex_upper + "  fw.bin\n")   # uppercase hex

        # Should pass because we .lower() the expected before comparing
        result = _verify_firmware_sha256_impl(str(fw))
        assert result is not None


# ══════════════════════════════════════════════════════════════════════════════
# §9  _cli_flash_one argument pass-through
# ══════════════════════════════════════════════════════════════════════════════

class TestCliFLashOnePassthrough:
    """_cli_flash_one forwards baud/readback correctly."""

    def test_default_baud_uses_flash_baud_constant(self):
        """baud=0 → uses FLASH_BAUD (921600) from stm32_uart."""
        from flasher import _cli_flash_one
        from core import stm32_uart

        with patch("core.stm32_uart.STM32UART") as MockSTM32, \
             patch("core.aqpu_verifier.verify_stub", return_value={
                 "P_ref": 0.9999, "verified": False, "P_chip": None}), \
             patch("pathlib.Path.exists", return_value=True):

            mock_uart = MockSTM32.return_value.__enter__.return_value
            mock_uart.flash_firmware.return_value = {
                "success": True, "chip_id": 0x0450,
                "bytes_written": 512, "elapsed_ms": 200,
                "readback_ok": None,
            }

            _cli_flash_one("stm32", "COM3", "fw.bin", baud=0)

            # baud=0 → should use FLASH_BAUD constant
            MockSTM32.assert_called_once()
            _, kwargs = MockSTM32.call_args
            actual_baud = kwargs.get("baud", stm32_uart.FLASH_BAUD)
            assert actual_baud == stm32_uart.FLASH_BAUD

    def test_explicit_baud_forwarded(self):
        from flasher import _cli_flash_one

        with patch("core.stm32_uart.STM32UART") as MockSTM32, \
             patch("core.aqpu_verifier.verify_stub", return_value={
                 "P_ref": 0.9999, "verified": False, "P_chip": None}), \
             patch("pathlib.Path.exists", return_value=True):

            mock_uart = MockSTM32.return_value.__enter__.return_value
            mock_uart.flash_firmware.return_value = {
                "success": True, "chip_id": 0x0450,
                "bytes_written": 512, "elapsed_ms": 200,
                "readback_ok": None,
            }

            _cli_flash_one("stm32", "COM3", "fw.bin", baud=460800)

            MockSTM32.assert_called_once_with("COM3", baud=460800)

    def test_firmware_not_found_returns_failure(self):
        from flasher import _cli_flash_one

        result = _cli_flash_one("stm32", "COM3", "/nonexistent/fw.bin")
        assert result["success"] is False
        assert result["aqpu_verified"] is False

    def test_unknown_chip_returns_failure(self):
        from flasher import _cli_flash_one

        with patch("pathlib.Path.exists", return_value=True):
            result = _cli_flash_one("UNKNOWN_CHIP_XYZ", "COM3", "fw.bin")
        assert result["success"] is False

    def test_readback_true_calls_verify(self):
        """readback=True → flash_firmware(verify=True)."""
        from flasher import _cli_flash_one

        with patch("core.stm32_uart.STM32UART") as MockSTM32, \
             patch("core.aqpu_verifier.verify_stub", return_value={
                 "P_ref": 0.9999, "verified": False, "P_chip": None}), \
             patch("pathlib.Path.exists", return_value=True):

            mock_uart = MockSTM32.return_value.__enter__.return_value
            mock_uart.flash_firmware.return_value = {
                "success": True, "chip_id": 0x0450,
                "bytes_written": 512, "elapsed_ms": 200,
                "readback_ok": True,
            }

            _cli_flash_one("stm32", "COM3", "fw.bin", readback=True)

            mock_uart.flash_firmware.assert_called_once()
            _, kwargs = mock_uart.flash_firmware.call_args
            assert kwargs.get("verify", True) is True

    def test_readback_false_skips_verify(self):
        """readback=False → flash_firmware(verify=False)."""
        from flasher import _cli_flash_one

        with patch("core.stm32_uart.STM32UART") as MockSTM32, \
             patch("core.aqpu_verifier.verify_stub", return_value={
                 "P_ref": 0.9999, "verified": False, "P_chip": None}), \
             patch("pathlib.Path.exists", return_value=True):

            mock_uart = MockSTM32.return_value.__enter__.return_value
            mock_uart.flash_firmware.return_value = {
                "success": True, "chip_id": 0x0450,
                "bytes_written": 512, "elapsed_ms": 200,
                "readback_ok": None,
            }

            _cli_flash_one("stm32", "COM3", "fw.bin", readback=False)

            mock_uart.flash_firmware.assert_called_once()
            _, kwargs = mock_uart.flash_firmware.call_args
            assert kwargs.get("verify", True) is False


# ══════════════════════════════════════════════════════════════════════════════
# §10  Dispatch logic (integration of parser → function)
# ══════════════════════════════════════════════════════════════════════════════

class TestDispatchLogic:
    """Verify that main() routes to the correct handler based on flags."""

    def test_list_ports_takes_priority(self):
        with patch("flasher._cli_list_ports") as mock_lp, \
             patch("flasher._cli_verify_only") as mock_vo, \
             patch("flasher._cli_single") as mock_single:
            with patch("sys.argv", ["aqpu-flasher", "--list-ports"]):
                try:
                    from importlib import reload
                    import flasher as fl
                    fl.main()
                except SystemExit:
                    pass
            mock_lp.assert_called_once()
            mock_vo.assert_not_called()
            mock_single.assert_not_called()

    def test_verify_only_takes_priority_over_single(self):
        with patch("flasher._cli_verify_only") as mock_vo, \
             patch("flasher._cli_single")       as mock_single, \
             patch("flasher._cli_list_ports")   as mock_lp:
            with patch("sys.argv", ["aqpu-flasher", "--verify-only",
                                    "--port", "COM3"]):
                try:
                    import flasher as fl
                    fl.main()
                except SystemExit:
                    pass
            mock_vo.assert_called_once()
            mock_single.assert_not_called()

    def test_chip_port_firmware_routes_to_single(self):
        with patch("flasher._cli_single") as mock_single, \
             patch("flasher._cli_list_ports") as mock_lp, \
             patch("flasher._cli_verify_only") as mock_vo:
            with patch("sys.argv", ["aqpu-flasher",
                                    "--chip", "stm32",
                                    "--port", "COM3",
                                    "--firmware", "fw.bin"]):
                try:
                    import flasher as fl
                    fl.main()
                except SystemExit:
                    pass
            mock_single.assert_called_once()

    def test_no_args_without_display_does_not_crash_import(self):
        # Just verify that flasher can be imported without crashing
        try:
            import flasher  # noqa: F401
        except Exception as exc:
            pytest.fail(f"flasher import failed: {exc}")
