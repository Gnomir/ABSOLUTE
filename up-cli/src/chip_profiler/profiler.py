"""
Chip Profiler — Auto-detect chip via SWD/JTAG IDCODE
Real hardware: uses pyocd (optional import).
Simulation mode: SIMULATION_MODE=true (default in tests/dev).

IDCODE format (ARM Debug Interface v5):
  [0]      = 1  (required)
  [11:1]   = designer (JEP106)
  [27:12]  = part number
  [31:28]  = version
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, List
import tomllib


_PROFILES_DIR = Path(__file__).parent.parent.parent / "chip_profiles"

# ARM/STM32/Nordic known SWD-DP IDCODEs
_IDCODE_TABLE: Dict[int, str] = {
    # STM32H7 series
    0x10016450: "stm32h743",
    0x10016480: "stm32h7b0",
    # STM32F7 series
    0x10016452: "stm32f767",
    # STM32F4 series
    0x10016419: "stm32f429",
    0x10016413: "stm32f403",
    0x10016441: "stm32f412",
    # STM32F1 series
    0x10016410: "stm32f103",
    0x20016410: "stm32f103",
    # STM32L4 series
    0x10016435: "stm32l476",
    # Nordic nRF52
    0x0000_0000: "nrf52840",   # nRF: uses different detection (FICR)
    0xD0000000: "nrf52840",
    # RP2040 — detected via USB PID or ROM lookup table
    0x10000001: "rp2040",
    # STM32F407 (dev profile)
    0x10016414: "stm32f407",
}

# Chip name aliases for user-friendly lookup
_NAME_ALIASES: Dict[str, str] = {
    "stm32h743vi": "stm32h743",
    "stm32h743":   "stm32h743",
    "stm32h7b0":   "stm32h7b0",
    "stm32f767ig": "stm32f767",
    "stm32f767":   "stm32f767",
    "stm32f429zi": "stm32f429",
    "stm32f429":   "stm32f429",
    "stm32f103c8": "stm32f103",
    "stm32f103":   "stm32f103",
    "nrf52840":    "nrf52840",
    "nrf52840-xxaa": "nrf52840",
    "rp2040":      "rp2040",
    "esp32-s3":    "esp32s3",
    "esp32s3":     "esp32s3",
    "stm32f407":   "stm32f407",
    "stm32f407vg": "stm32f407",
}


@dataclass
class ChipDetectionResult:
    chip_id: str          # e.g. "stm32h743"
    chip_name: str        # e.g. "STM32H743VI"
    idcode: int           # raw IDCODE from SWD/JTAG
    port: str             # e.g. "/dev/ttyUSB0" or "SWD"
    protocol: str         # "swd" | "jtag" | "usb" | "simulation"
    tier: str             # "A" | "B" | "C"
    sram_kb: int
    has_fpu: bool
    simulated: bool = False
    error: Optional[str] = None


def identify_from_idcode(idcode: int) -> Optional[str]:
    """Return chip_id for a raw SWD/JTAG IDCODE, or None if unknown."""
    return _IDCODE_TABLE.get(idcode)


def list_supported_chips() -> List[str]:
    """Return list of chip_ids for which profiles exist."""
    return sorted(p.stem for p in _PROFILES_DIR.glob("*.toml"))


def _load_chip_meta(chip_id: str) -> Dict:
    path = _PROFILES_DIR / f"{chip_id}.toml"
    if not path.exists():
        raise FileNotFoundError(f"No profile for chip: {chip_id}")
    with open(path, "rb") as f:
        return tomllib.load(f)


def probe_chip(port: str, simulation: bool = False) -> ChipDetectionResult:
    """
    Detect chip on port.

    Simulation mode (simulation=True or SIMULATION_MODE env var):
      Returns a mock result based on port string pattern.

    Real mode:
      Attempts pyocd probe. Falls back to simulation on ImportError.
    """
    sim = simulation or os.environ.get("SIMULATION_MODE", "").lower() == "true"

    if not sim:
        try:
            return _probe_real(port)
        except ImportError:
            sim = True  # pyocd not available — fall back

    return _probe_simulation(port)


def _probe_simulation(port: str) -> ChipDetectionResult:
    """
    Simulation probe: infer chip from port name pattern, default stm32h743.
    Used in tests and dev without hardware.
    """
    port_lower = port.lower()

    chip_id = "stm32h743"  # safe default Tier A
    for alias, cid in _NAME_ALIASES.items():
        if alias in port_lower:
            chip_id = cid
            break

    try:
        meta = _load_chip_meta(chip_id)
    except FileNotFoundError:
        return ChipDetectionResult(
            chip_id=chip_id,
            chip_name=chip_id.upper(),
            idcode=0,
            port=port,
            protocol="simulation",
            tier="A",
            sram_kb=256,
            has_fpu=True,
            simulated=True,
            error=f"Profile not found for {chip_id}",
        )

    c = meta["chip"]
    fake_idcode = next(
        (code for code, cid in _IDCODE_TABLE.items() if cid == chip_id), 0
    )

    return ChipDetectionResult(
        chip_id=chip_id,
        chip_name=c["name"],
        idcode=fake_idcode,
        port=port,
        protocol="simulation",
        tier=c["tier"],
        sram_kb=c["sram_kb"],
        has_fpu=c["has_fpu"],
        simulated=True,
    )


def _probe_real(port: str) -> ChipDetectionResult:
    """
    Real SWD probe via pyocd.
    Raises ImportError if pyocd not installed.
    """
    import pyocd.probe.pydapaccess as dap  # type: ignore
    from pyocd.core.helpers import ConnectHelper  # type: ignore

    with ConnectHelper.session_with_chosen_probe(unique_id=port) as session:
        board = session.board
        target = board.target
        idcode: int = target.dp.read_reg(0x00)  # DPIDR register

    chip_id = identify_from_idcode(idcode)
    if chip_id is None:
        raise ValueError(f"Unknown IDCODE: 0x{idcode:08X} on {port}")

    meta = _load_chip_meta(chip_id)
    c = meta["chip"]

    return ChipDetectionResult(
        chip_id=chip_id,
        chip_name=c["name"],
        idcode=idcode,
        port=port,
        protocol="swd",
        tier=c["tier"],
        sram_kb=c["sram_kb"],
        has_fpu=c["has_fpu"],
        simulated=False,
    )
