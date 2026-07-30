"""
Flash Engine test suite
Tests: simulation flash, verify, firmware generation, protocol enum,
       real engine safety (GAP-3 auto-verify, GAP-4 no silent fail)
"""
import sys
import hashlib
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from flash_engine import FlashEngine, FlashResult, FlashProtocol, SimulationFlashEngine
from flash_engine.flash import generate_aqpu_firmware


SAMPLE_FIRMWARE = b"\x41\x51\x50\x55" + b"\xde\xad\xbe\xef" * 32  # AQPU magic + padding


class TestSimulationFlashEngine:

    def _engine(self, chip="stm32h743") -> SimulationFlashEngine:
        return SimulationFlashEngine(port="SIM", chip_id=chip)

    def test_flash_returns_success(self):
        result = self._engine().flash(SAMPLE_FIRMWARE)
        assert result.success is True

    def test_flash_bytes_written(self):
        fw = b"\xff" * 512
        result = self._engine().flash(fw)
        assert result.bytes_written == 512

    def test_flash_sha256_matches(self):
        fw = b"test_firmware" * 10
        result = self._engine().flash(fw)
        expected = hashlib.sha256(fw).hexdigest()
        assert result.sha256 == expected

    def test_flash_protocol_simulation(self):
        result = self._engine().flash(SAMPLE_FIRMWARE)
        assert result.protocol == FlashProtocol.SIMULATION

    def test_flash_verified_flag(self):
        result = self._engine().flash(SAMPLE_FIRMWARE)
        assert result.verified is True

    def test_verify_after_flash(self):
        eng = self._engine()
        fw = b"aqpu_kernel_v1" * 20
        eng.flash(fw)
        assert eng.verify(fw) is True

    def test_verify_wrong_data_fails(self):
        eng = self._engine()
        eng.flash(b"\xaa" * 100)
        assert eng.verify(b"\xbb" * 100) is False

    def test_read_back_returns_flash_content(self):
        eng = self._engine()
        fw = b"READBACK_TEST" + b"\x00" * 243
        eng.flash(fw)
        back = eng.read_back(0x0800_0000, len(fw))
        assert back == fw

    def test_reset_no_exception(self):
        eng = self._engine()
        eng.reset()  # must not raise

    def test_chip_id_in_result_message(self):
        eng = self._engine("nrf52840")
        result = eng.flash(SAMPLE_FIRMWARE)
        assert "nrf52840" in result.message

    def test_elapsed_ms_positive(self):
        result = self._engine().flash(SAMPLE_FIRMWARE)
        assert result.elapsed_ms >= 0.0


class TestFlashEngineFactory:

    def test_factory_simulation_mode(self):
        engine = FlashEngine.for_chip("SIM", "stm32h743", simulation=True)
        assert isinstance(engine, SimulationFlashEngine)

    def test_factory_simulation_env(self, monkeypatch):
        monkeypatch.setenv("SIMULATION_MODE", "true")
        engine = FlashEngine.for_chip("SIM", "stm32h743")
        assert isinstance(engine, SimulationFlashEngine)


class TestGenerateAqpuFirmware:

    def test_firmware_starts_with_magic(self):
        fw = generate_aqpu_firmware("stm32h743", "// c_code")
        assert fw[:4] == b"AQPU"

    def test_firmware_length_256(self):
        fw = generate_aqpu_firmware("stm32h743", "void main() {}")
        assert len(fw) == 256

    def test_different_code_different_firmware(self):
        fw1 = generate_aqpu_firmware("stm32h743", "code_a")
        fw2 = generate_aqpu_firmware("stm32h743", "code_b")
        assert fw1 != fw2

    def test_chip_id_embedded_in_firmware(self):
        fw = generate_aqpu_firmware("stm32h743", "void foo() {}")
        assert b"stm32h74" in fw  # truncated to 8 bytes


def _make_pyocd_mock(firmware: bytes, readback_ok: bool):
    """Inject pyocd into sys.modules as a MagicMock + build session mock."""
    import sys

    target = MagicMock()
    if readback_ok:
        target.read_memory_block8.return_value = list(firmware)
    else:
        bad = bytearray(firmware)
        bad[0] ^= 0xFF
        target.read_memory_block8.return_value = list(bad)
    board = MagicMock()
    board.target = target
    session = MagicMock()
    session.__enter__ = lambda s, *a: s
    session.__exit__ = MagicMock(return_value=False)
    session.board = board

    # Build fake pyocd module tree — force-replace to avoid stale state between tests
    pyocd_mod = MagicMock()
    pyocd_mod.core.helpers.ConnectHelper.session_with_chosen_probe.return_value = session

    sys.modules["pyocd"] = pyocd_mod
    sys.modules["pyocd.core"] = pyocd_mod.core
    sys.modules["pyocd.core.helpers"] = pyocd_mod.core.helpers

    return pyocd_mod, session


class TestRealFlashEngineAutoVerify:
    """GAP-3: real SWD flash must auto-verify readback before reset."""

    def test_flash_verified_true_on_matching_readback(self):
        from flash_engine.flash import _RealFlashEngine
        fw = b"\xAA" * 256
        _make_pyocd_mock(fw, readback_ok=True)
        eng = _RealFlashEngine("COM7", "stm32h743")
        result = eng.flash(fw)
        assert result.verified is True
        assert result.success is True

    def test_flash_fails_on_readback_mismatch(self):
        """Corrupt readback → success=False, not silently verified=False."""
        from flash_engine.flash import _RealFlashEngine
        fw = b"\xBB" * 256
        _make_pyocd_mock(fw, readback_ok=False)
        eng = _RealFlashEngine("COM7", "stm32h743")
        result = eng.flash(fw)
        assert result.verified is False
        assert result.success is False
        assert "VERIFY FAILED" in result.message

    def test_flash_verified_flag_guards_drone_safety(self):
        """Caller can use result.verified to gate drone arming."""
        from flash_engine.flash import _RealFlashEngine
        fw = b"\xCC" * 128
        _make_pyocd_mock(fw, readback_ok=True)
        eng = _RealFlashEngine("SWD_PROBE", "rp2040")
        result = eng.flash(fw)
        drone_may_arm = result.success and result.verified
        assert drone_may_arm is True


class TestRealFlashEngineReadBack:
    """GAP-4: read_back must raise ImportError when pyocd absent, not return 0xFF."""

    def test_read_back_raises_on_missing_pyocd(self):
        from flash_engine.flash import _RealFlashEngine
        import builtins
        real_import = builtins.__import__

        def block_pyocd(name, *args, **kwargs):
            if name == "pyocd.core.helpers":
                raise ImportError("pyocd not installed")
            return real_import(name, *args, **kwargs)

        eng = _RealFlashEngine("COM7", "stm32h743")
        with patch("builtins.__import__", side_effect=block_pyocd):
            with pytest.raises(ImportError, match="pyocd not installed"):
                eng.read_back(0x0800_0000, 256)

    def test_verify_raises_on_missing_pyocd(self):
        """verify() calls read_back() — must propagate ImportError, not silently fail."""
        from flash_engine.flash import _RealFlashEngine
        import builtins
        real_import = builtins.__import__

        def block_pyocd(name, *args, **kwargs):
            if name == "pyocd.core.helpers":
                raise ImportError("pyocd not installed")
            return real_import(name, *args, **kwargs)

        eng = _RealFlashEngine("COM7", "stm32h743")
        with patch("builtins.__import__", side_effect=block_pyocd):
            with pytest.raises(ImportError):
                eng.verify(b"\xff" * 256)
