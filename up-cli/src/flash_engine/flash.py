"""
Flash Engine — SWD / JTAG / UART / USB DFU protocol abstraction
Real hardware: uses pyocd / stm32loader / dfu-util (optional imports).
Simulation mode: SIMULATION_MODE=true — all operations return success.
"""
from __future__ import annotations

import hashlib
import os
import struct
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class FlashProtocol(str, Enum):
    SWD      = "swd"
    JTAG     = "jtag"
    UART     = "uart"
    USB_DFU  = "usb_dfu"
    SIMULATION = "simulation"


@dataclass
class FlashResult:
    success: bool
    protocol: FlashProtocol
    chip: str
    bytes_written: int
    sha256: str        # SHA-256 of firmware blob
    elapsed_ms: float
    message: str
    verified: bool = False


class FlashEngine:
    """Abstract base — subclass or use SimulationFlashEngine."""

    def __init__(self, port: str, chip_id: str, protocol: FlashProtocol):
        self.port = port
        self.chip_id = chip_id
        self.protocol = protocol

    def flash(self, firmware: bytes, address: int = 0x0800_0000) -> FlashResult:
        raise NotImplementedError

    def verify(self, firmware: bytes, address: int = 0x0800_0000) -> bool:
        raise NotImplementedError

    def reset(self) -> None:
        raise NotImplementedError

    def read_back(self, address: int, length: int) -> bytes:
        raise NotImplementedError

    @staticmethod
    def _sha256(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def for_chip(port: str, chip_id: str, simulation: bool = False) -> "FlashEngine":
        """Factory — returns SimulationFlashEngine if simulation=True or no hardware."""
        sim = simulation or os.environ.get("SIMULATION_MODE", "").lower() == "true"
        if sim:
            return SimulationFlashEngine(port, chip_id)
        return _RealFlashEngine(port, chip_id)


class SimulationFlashEngine(FlashEngine):
    """
    Software-only simulation. No hardware required.
    Stores firmware in memory and simulates verify/read.
    """

    def __init__(self, port: str, chip_id: str):
        super().__init__(port, chip_id, FlashProtocol.SIMULATION)
        self._memory: bytes = b""

    def flash(self, firmware: bytes, address: int = 0x0800_0000) -> FlashResult:
        t0 = time.perf_counter()
        self._memory = firmware
        elapsed = (time.perf_counter() - t0) * 1000

        return FlashResult(
            success=True,
            protocol=FlashProtocol.SIMULATION,
            chip=self.chip_id,
            bytes_written=len(firmware),
            sha256=self._sha256(firmware),
            elapsed_ms=elapsed,
            message=f"[SIM] Flashed {len(firmware)} bytes to {self.chip_id} @ 0x{address:08X}",
            verified=True,
        )

    def verify(self, firmware: bytes, address: int = 0x0800_0000) -> bool:
        return self._memory == firmware

    def reset(self) -> None:
        pass  # no-op in simulation

    def read_back(self, address: int, length: int) -> bytes:
        offset = max(0, min(address - 0x0800_0000, len(self._memory)))
        return self._memory[offset: offset + length]


class _RealFlashEngine(FlashEngine):
    """
    Hardware flash engine using pyocd.
    Raises ImportError if pyocd not installed.
    """

    def __init__(self, port: str, chip_id: str):
        super().__init__(port, chip_id, FlashProtocol.SWD)

    def flash(self, firmware: bytes, address: int = 0x0800_0000) -> FlashResult:
        try:
            from pyocd.core.helpers import ConnectHelper  # type: ignore
        except ImportError:
            raise ImportError("pyocd not installed. Run: pip install pyocd")

        t0 = time.perf_counter()
        with ConnectHelper.session_with_chosen_probe(unique_id=self.port) as session:
            target = session.board.target
            target.halt()
            target.flash.flash_block(address, bytearray(firmware), smart_flash=True)
            # Readback verify before reset — detect silent write failures
            readback = bytes(target.read_memory_block8(address, len(firmware)))
            verified = readback == firmware
            target.reset()
        elapsed = (time.perf_counter() - t0) * 1000

        if not verified:
            return FlashResult(
                success=False,
                protocol=FlashProtocol.SWD,
                chip=self.chip_id,
                bytes_written=len(firmware),
                sha256=self._sha256(firmware),
                elapsed_ms=elapsed,
                message="FLASH VERIFY FAILED — readback mismatch. Chip may be bricked.",
                verified=False,
            )

        return FlashResult(
            success=True,
            protocol=FlashProtocol.SWD,
            chip=self.chip_id,
            bytes_written=len(firmware),
            sha256=self._sha256(firmware),
            elapsed_ms=elapsed,
            message=f"Flashed {len(firmware)} bytes via SWD — readback verified",
            verified=True,
        )

    def verify(self, firmware: bytes, address: int = 0x0800_0000) -> bool:
        readback = self.read_back(address, len(firmware))
        return readback == firmware

    def reset(self) -> None:
        try:
            from pyocd.core.helpers import ConnectHelper  # type: ignore
            with ConnectHelper.session_with_chosen_probe(unique_id=self.port) as session:
                session.board.target.reset()
        except ImportError:
            pass

    def read_back(self, address: int, length: int) -> bytes:
        try:
            from pyocd.core.helpers import ConnectHelper  # type: ignore
        except ImportError:
            raise ImportError("pyocd not installed. Run: pip install pyocd")
        with ConnectHelper.session_with_chosen_probe(unique_id=self.port) as session:
            return bytes(session.board.target.read_memory_block8(address, length))


def generate_aqpu_firmware(chip_id: str, c_code: str) -> bytes:
    """
    Generate a minimal AQPU firmware blob from compiled C code.
    In production: invokes arm-none-eabi-gcc.
    In simulation: returns a deterministic pseudo-binary.

    The real build toolchain integration is a Phase 2.2 task.
    For now, produces a marker blob that the verifier can recognize.
    """
    header = b"AQPU\x01\x00"                    # magic + version
    chip_bytes = chip_id.encode("ascii")[:8].ljust(8, b"\x00")
    code_hash = hashlib.sha256(c_code.encode()).digest()[:16]
    payload = header + chip_bytes + code_hash

    # Pad to 256 bytes (simulates minimal firmware section)
    padding = b"\xff" * (256 - len(payload))
    return payload + padding
