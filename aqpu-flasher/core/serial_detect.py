"""
Serial port scanner + STM32 bootloader probe.

Scans all available COM/tty ports and tries to identify which chip
is connected by probing the STM32 UART bootloader (0x7F sync).

Also detects RP2040 USB mass-storage drive.
"""
from __future__ import annotations

import time
from typing import Optional

# pyserial is a soft dependency — graceful fallback if missing
try:
    import serial
    import serial.tools.list_ports
    _SERIAL_OK = True
except ImportError:
    _SERIAL_OK = False

from .rp2040_uf2 import find_rp2040_drive
from .stm32_uart import STM32UART, STM32UARTError, STM32_CHIP_NAMES


def scan_serial_ports() -> list[tuple[str, str, int]]:
    """
    Scan available serial ports and probe each for STM32 bootloader.

    Returns list of (port_name, chip_friendly_name, chip_id) tuples.
    Only ports that respond with ACK are included.
    """
    if not _SERIAL_OK:
        return []

    results: list[tuple[str, str, int]] = []
    ports = serial.tools.list_ports.comports()

    for info in sorted(ports, key=lambda p: p.device):
        port = info.device

        # Skip Bluetooth and obviously wrong ports
        if _should_skip(port, info):
            continue

        result = _probe_port(port)
        if result:
            results.append(result)

    return results


def list_all_ports() -> list[str]:
    """Return all available port names (without probing)."""
    if not _SERIAL_OK:
        return []
    return [p.device for p in serial.tools.list_ports.comports()]


def detect_rp2040_drive() -> Optional[str]:
    """Return RP2040 bootloader drive path, or None."""
    return find_rp2040_drive()


# ── Internal ───────────────────────────────────────────────────────────────────

def _should_skip(port: str, info) -> bool:
    skip_keywords = ("bluetooth", "bthenum", "bth-modem")
    desc = (info.description or "").lower()
    hwid = (info.hwid or "").lower()
    return any(k in desc or k in hwid for k in skip_keywords)


def _probe_port(port: str) -> Optional[tuple[str, str, int]]:
    """
    Try to synchronize with STM32 bootloader on this port.
    Returns (port, chip_name, chip_id) on success, None on failure.

    Uses a short timeout to avoid blocking the UI.
    """
    try:
        import serial as _serial

        with _serial.Serial(
            port, 115200,
            bytesize=8,
            parity=_serial.PARITY_EVEN,
            stopbits=1,
            timeout=0.3,   # fast probe
        ) as ser:
            ser.reset_input_buffer()
            ser.write(b"\x7F")
            time.sleep(0.05)
            data = ser.read(1)

            if not data or data[0] != 0x79:  # 0x79 = ACK
                return None

            # Got ACK — now read chip ID
            # CMD_GET_ID = 0x02
            ser.write(bytes([0x02, 0x02 ^ 0xFF]))
            ack = ser.read(1)
            if not ack or ack[0] != 0x79:
                return _unknown_stm32(port)

            n = ser.read(1)
            if not n:
                return _unknown_stm32(port)

            id_bytes = ser.read(n[0] + 1)
            ser.read(1)  # trailing ACK

            chip_id = int.from_bytes(id_bytes, "big")
            chip_name = STM32_CHIP_NAMES.get(chip_id, f"STM32 (0x{chip_id:04X})")
            return (port, chip_name, chip_id)

    except Exception:
        return None


def _unknown_stm32(port: str) -> tuple[str, str, int]:
    return (port, "STM32 (невідомий)", 0)
