"""
Tests for core/avr_flash.py, core/esp_flash.py, core/rp2040_uf2.py.

All hardware calls are mocked — no physical device required.

Run:
  cd D:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher
  python -m pytest tests/test_avr_esp_rp2040.py -v
"""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch, call
import subprocess

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

for _mod in ("tkinter", "tkinter.ttk", "tkinter.filedialog",
             "tkinter.messagebox", "tkinter.simpledialog"):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()


# ══════════════════════════════════════════════════════════════════════════════
# §1  AVR Flash — avr_flash.py
# ══════════════════════════════════════════════════════════════════════════════

class TestAVRBoardPresets:

    def setup_method(self):
        from core.avr_flash import BOARD_PRESETS
        self.presets = BOARD_PRESETS

    def test_arduino_uno_present(self):
        assert "Arduino UNO" in self.presets

    def test_arduino_nano_new_present(self):
        assert "Arduino Nano (new bootloader)" in self.presets

    def test_arduino_mega_present(self):
        assert "Arduino Mega 2560" in self.presets

    def test_attiny85_usbasp_present(self):
        assert "ATtiny85 (USBasp)" in self.presets

    def test_preset_has_required_keys(self):
        for name, preset in self.presets.items():
            assert "part" in preset, f"{name} missing 'part'"
            assert "programmer" in preset, f"{name} missing 'programmer'"
            assert "baud" in preset, f"{name} missing 'baud'"

    def test_uno_part_is_m328p(self):
        assert self.presets["Arduino UNO"]["part"] == "m328p"

    def test_mega_part_is_m2560(self):
        assert self.presets["Arduino Mega 2560"]["part"] == "m2560"


class TestAVRParts:

    def setup_method(self):
        from core.avr_flash import AVR_PARTS
        self.parts = AVR_PARTS

    def test_m328p_is_atmega328p(self):
        assert self.parts["m328p"] == "ATmega328P"

    def test_m2560_is_atmega2560(self):
        assert self.parts["m2560"] == "ATmega2560"

    def test_t85_is_attiny85(self):
        assert self.parts["t85"] == "ATtiny85"

    def test_m32u4_is_atmega32u4(self):
        assert self.parts["m32u4"] == "ATmega32U4"


class TestAVRFlashErrors:

    def test_firmware_not_found_raises(self, tmp_path):
        from core.avr_flash import flash_avr, AVRFlashError
        with pytest.raises(AVRFlashError, match="not found"):
            flash_avr("COM3", str(tmp_path / "nonexistent.hex"),
                      avrdude_path="/fake/avrdude")

    def test_wrong_extension_raises(self, tmp_path):
        from core.avr_flash import flash_avr, AVRFlashError
        fw = tmp_path / "fw.txt"
        fw.write_bytes(b"\x00" * 32)
        with pytest.raises(AVRFlashError, match=r"\.hex or \.bin"):
            flash_avr("COM3", str(fw), avrdude_path="/fake/avrdude")

    def test_avrdude_not_found_raises(self, tmp_path):
        from core.avr_flash import flash_avr, AVRFlashError
        fw = tmp_path / "fw.hex"
        fw.write_bytes(b":00000001FF\n")
        with patch("core.avr_flash.find_avrdude", return_value=None):
            with pytest.raises(AVRFlashError, match="avrdude not found"):
                flash_avr("COM3", str(fw))

    def test_unknown_preset_raises(self, tmp_path):
        from core.avr_flash import flash_avr_from_preset, AVRFlashError
        fw = tmp_path / "fw.hex"
        fw.write_bytes(b":00000001FF\n")
        with pytest.raises(AVRFlashError, match="Unknown preset"):
            flash_avr_from_preset("Nonexistent Board", "COM3", str(fw))

    def test_avr_flash_error_is_exception(self):
        from core.avr_flash import AVRFlashError
        assert issubclass(AVRFlashError, Exception)


class TestAVRFindAvrdude:

    def test_returns_none_when_not_in_path(self):
        from core.avr_flash import find_avrdude
        with patch("subprocess.run", side_effect=FileNotFoundError):
            with patch("pathlib.Path.is_file", return_value=False):
                with patch("pathlib.Path.is_dir", return_value=False):
                    result = find_avrdude()
        assert result is None

    def test_check_version_returns_none_when_missing(self):
        from core.avr_flash import check_avrdude_version
        with patch("core.avr_flash.find_avrdude", return_value=None):
            result = check_avrdude_version()
        assert result is None


class TestAVRRunAvrdude:

    def test_returns_false_on_nonzero_exit(self, tmp_path):
        from core.avr_flash import _run_avrdude
        mock_proc = MagicMock()
        mock_proc.stdout = iter([])
        mock_proc.returncode = 1
        mock_proc.wait.return_value = 1
        with patch("subprocess.Popen", return_value=mock_proc):
            result = _run_avrdude(["avrdude", "-p", "m328p"], lambda x: None)
        assert result is False

    def test_returns_true_on_zero_exit(self, tmp_path):
        from core.avr_flash import _run_avrdude
        mock_proc = MagicMock()
        mock_proc.stdout = iter(["avrdude: 100 bytes of flash written\n"])
        mock_proc.returncode = 0
        mock_proc.wait.return_value = 0
        with patch("subprocess.Popen", return_value=mock_proc):
            result = _run_avrdude(["avrdude", "-p", "m328p"], lambda x: None)
        assert result is True


# ══════════════════════════════════════════════════════════════════════════════
# §2  ESP Flash — esp_flash.py
# ══════════════════════════════════════════════════════════════════════════════

class TestESPChipNames:

    def setup_method(self):
        from core.esp_flash import ESP_CHIP_NAMES
        self.chips = ESP_CHIP_NAMES

    def test_esp32_present(self):
        assert "esp32" in self.chips

    def test_esp32s3_present(self):
        assert "esp32s3" in self.chips

    def test_esp32c3_present(self):
        assert "esp32c3" in self.chips

    def test_esp8266_present(self):
        assert "esp8266" in self.chips

    def test_all_chips_have_description(self):
        for key, desc in self.chips.items():
            assert isinstance(desc, str) and len(desc) > 5, \
                f"{key} has empty description"


class TestESPFlashErrors:

    def test_firmware_not_found_raises(self, tmp_path):
        from core.esp_flash import flash_esp, ESPFlashError
        with pytest.raises(ESPFlashError, match="not found"):
            flash_esp("COM3", str(tmp_path / "nonexistent.bin"))

    def test_wrong_extension_raises(self, tmp_path):
        from core.esp_flash import flash_esp, ESPFlashError
        fw = tmp_path / "fw.hex"
        fw.write_bytes(b"\x00" * 32)
        with pytest.raises(ESPFlashError, match=r"\.bin"):
            flash_esp("COM3", str(fw))

    def test_esp_flash_error_is_exception(self):
        from core.esp_flash import ESPFlashError
        assert issubclass(ESPFlashError, Exception)


class TestESPDetectChip:

    def test_detect_returns_none_on_failure(self):
        from core.esp_flash import detect_esp_chip
        with patch("core.esp_flash._esptool_cmd",
                   side_effect=Exception("no esptool")):
            result = detect_esp_chip("COM3")
        assert result is None

    def test_detect_returns_none_on_subprocess_error(self):
        from core.esp_flash import detect_esp_chip
        with patch("core.esp_flash._esptool_cmd", return_value=["esptool"]):
            with patch("subprocess.run",
                       side_effect=subprocess.TimeoutExpired("esptool", 10)):
                result = detect_esp_chip("COM3")
        assert result is None


class TestESPIdfParts:

    def test_s3_family_uses_bootloader_addr_0(self, tmp_path):
        from core.esp_flash import flash_esp_idf_parts, ESPFlashError
        for fw_name in ("boot.bin", "part.bin", "app.bin"):
            (tmp_path / fw_name).write_bytes(b"\x00" * 32)
        captured_cmds = []
        def fake_run(cmd, *a, **kw):
            captured_cmds.append(cmd)
            return MagicMock(returncode=0)
        with patch("core.esp_flash._esptool_cmd", return_value=["esptool"]):
            with patch("core.esp_flash._run_and_log",
                       return_value=True) as mock_run:
                flash_esp_idf_parts(
                    "COM3",
                    str(tmp_path / "boot.bin"),
                    str(tmp_path / "part.bin"),
                    str(tmp_path / "app.bin"),
                    chip="esp32s3",
                )
                cmd_used = mock_run.call_args[0][0]
        assert "0x0" in cmd_used, "ESP32-S3 bootloader must start at 0x0"

    def test_esp32_uses_bootloader_addr_0x1000(self, tmp_path):
        for fw_name in ("boot.bin", "part.bin", "app.bin"):
            (tmp_path / fw_name).write_bytes(b"\x00" * 32)
        from core.esp_flash import flash_esp_idf_parts
        with patch("core.esp_flash._esptool_cmd", return_value=["esptool"]):
            with patch("core.esp_flash._run_and_log",
                       return_value=True) as mock_run:
                flash_esp_idf_parts(
                    "COM3",
                    str(tmp_path / "boot.bin"),
                    str(tmp_path / "part.bin"),
                    str(tmp_path / "app.bin"),
                    chip="esp32",
                )
                cmd_used = mock_run.call_args[0][0]
        assert "0x1000" in cmd_used, "ESP32 bootloader must start at 0x1000"


# ══════════════════════════════════════════════════════════════════════════════
# §3  RP2040 UF2 — rp2040_uf2.py
# ══════════════════════════════════════════════════════════════════════════════

class TestRP2040FindDrive:

    def test_returns_none_when_no_rp2040(self):
        from core.rp2040_uf2 import find_rp2040_drive
        with patch("platform.system", return_value="Windows"):
            with patch("os.path.exists", return_value=False):
                result = find_rp2040_drive()
        assert result is None

    def test_wait_returns_none_on_timeout(self):
        from core.rp2040_uf2 import wait_for_rp2040
        with patch("core.rp2040_uf2.find_rp2040_drive", return_value=None):
            result = wait_for_rp2040(timeout=0.1, poll=0.05)
        assert result is None

    def test_wait_returns_drive_when_found(self):
        from core.rp2040_uf2 import wait_for_rp2040
        with patch("core.rp2040_uf2.find_rp2040_drive",
                   side_effect=[None, None, "D:\\"]):
            result = wait_for_rp2040(timeout=2.0, poll=0.01)
        assert result == "D:\\"


class TestRP2040CopyUF2:

    def test_copy_returns_true_on_success(self, tmp_path):
        from core.rp2040_uf2 import copy_uf2
        src = tmp_path / "firmware.uf2"
        src.write_bytes(b"\xab\xcd\xef" * 1024)
        drive = tmp_path / "RPI-RP2"
        drive.mkdir()
        result = copy_uf2(str(src), str(drive))
        assert result is True

    def test_copy_creates_file_on_drive(self, tmp_path):
        from core.rp2040_uf2 import copy_uf2
        src = tmp_path / "fw.uf2"
        src.write_bytes(b"\x00" * 512)
        drive = tmp_path / "RPI-RP2"
        drive.mkdir()
        copy_uf2(str(src), str(drive))
        assert (drive / "fw.uf2").exists()

    def test_copy_progress_cb_called(self, tmp_path):
        from core.rp2040_uf2 import copy_uf2
        src = tmp_path / "fw.uf2"
        src.write_bytes(b"\x00" * 256)
        drive = tmp_path / "drive"
        drive.mkdir()
        calls = []
        copy_uf2(str(src), str(drive), progress_cb=calls.append)
        assert 0.0 in calls
        assert 100.0 in calls

    def test_copy_file_contents_match(self, tmp_path):
        from core.rp2040_uf2 import copy_uf2
        data = bytes(range(256)) * 4
        src = tmp_path / "fw.uf2"
        src.write_bytes(data)
        drive = tmp_path / "drive"
        drive.mkdir()
        copy_uf2(str(src), str(drive))
        assert (drive / "fw.uf2").read_bytes() == data
