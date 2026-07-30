"""
STM32 UART Bootloader Protocol — AN3155
Pure Python, no external tools required.
Only dependency: pyserial.

Usage:
    f = STM32UART("COM3", baud=115200)
    f.flash_firmware("aqpu.bin")
"""
from __future__ import annotations

import struct
import time
from pathlib import Path
from typing import Callable, Optional

import serial  # pip install pyserial

ACK  = 0x79
NACK = 0x1F

CMD_GET       = 0x00
CMD_GET_ID    = 0x02
CMD_READ_MEM  = 0x11
CMD_GO        = 0x21
CMD_WRITE_MEM = 0x31
CMD_ERASE     = 0x43
CMD_EXT_ERASE = 0x44

FLASH_BASE = 0x0800_0000


class STM32UARTError(Exception):
    pass


class STM32UART:
    """
    Implements STM32 UART bootloader handshake, erase, write, and go.

    Hardware setup:
        USB-UART adapter  →  STM32
        TX   ──────────────  PA10 (USART1 RX)
        RX   ──────────────  PA9  (USART1 TX)
        GND  ──────────────  GND
        BOOT0 pin ──────── 3.3V  (put HIGH before reset)
    """

    def __init__(self, port: str, baud: int = 115200, timeout: float = 5.0):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self._ser: Optional[serial.Serial] = None
        self.bootloader_version: Optional[int] = None
        self.supported_commands: list[int] = []
        self.chip_id: Optional[int] = None

    # ── Low-level I/O ──────────────────────────────────────────────────────────

    def open(self):
        self._ser = serial.Serial(
            self.port, self.baud,
            bytesize=8,
            parity=serial.PARITY_EVEN,
            stopbits=1,
            timeout=self.timeout,
        )

    def close(self):
        if self._ser and self._ser.is_open:
            self._ser.close()

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()

    def _write(self, data: bytes):
        self._ser.write(data)
        self._ser.flush()

    def _read(self, n: int) -> bytes:
        buf = self._ser.read(n)
        if len(buf) < n:
            raise STM32UARTError(
                f"Timeout: wanted {n} bytes, got {len(buf)}. "
                "Check BOOT0 pin and connections."
            )
        return buf

    def _ack(self):
        b = self._read(1)[0]
        if b == ACK:
            return
        if b == NACK:
            raise STM32UARTError("NACK received from chip")
        raise STM32UARTError(f"Expected ACK/NACK, got 0x{b:02X}")

    def _send_cmd(self, cmd: int):
        self._write(bytes([cmd, cmd ^ 0xFF]))
        self._ack()

    # ── Bootloader commands ─────────────────────────────────────────────────────

    def synchronize(self) -> bool:
        """
        Send 0x7F sync byte. STM32 must have BOOT0=HIGH and be freshly reset.
        Returns True on ACK.
        """
        self._ser.reset_input_buffer()
        self._write(b"\x7F")
        data = self._ser.read(1)
        return bool(data) and data[0] == ACK

    def get(self) -> tuple[int, list[int]]:
        """CMD_GET: bootloader version + supported command list."""
        self._send_cmd(CMD_GET)
        n = self._read(1)[0]
        version = self._read(1)[0]
        cmds = list(self._read(n))
        self._ack()
        self.bootloader_version = version
        self.supported_commands = cmds
        return version, cmds

    def get_id(self) -> int:
        """CMD_GET_ID: 2-byte STM32 product ID (e.g. 0x0450 = H743)."""
        self._send_cmd(CMD_GET_ID)
        n = self._read(1)[0]
        data = self._read(n + 1)
        self._ack()
        self.chip_id = int.from_bytes(data, "big")
        return self.chip_id

    def extended_erase(self, pages: Optional[list[int]] = None, timeout: float = 30.0):
        """
        CMD_EXT_ERASE: erase flash.
        pages=None → global mass erase (recommended, ~10-15 s for H743).
        """
        self._send_cmd(CMD_EXT_ERASE)

        if pages is None:
            # Global mass erase: special code 0xFFFF
            payload = struct.pack(">H", 0xFFFF)
            checksum = 0xFF ^ 0xFF
            self._write(payload + bytes([checksum]))
        else:
            n = len(pages) - 1
            payload = struct.pack(">H", n)
            for p in pages:
                payload += struct.pack(">H", p)
            checksum = 0
            for b in payload:
                checksum ^= b
            self._write(payload + bytes([checksum]))

        # Mass erase can take up to 30 s — use extended timeout
        old_timeout = self._ser.timeout
        self._ser.timeout = timeout
        try:
            self._ack()
        finally:
            self._ser.timeout = old_timeout

    def write_memory(
        self,
        address: int,
        data: bytes,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ):
        """
        CMD_WRITE_MEM: write firmware bytes starting at address.
        Sends 256 bytes per transaction.
        """
        # Pad to multiple of 4
        if len(data) % 4 != 0:
            data += b"\xFF" * (4 - len(data) % 4)

        total = len(data)
        offset = 0

        while offset < total:
            chunk = data[offset: offset + 256]
            if len(chunk) < 256:
                chunk += b"\xFF" * (256 - len(chunk))

            self._send_cmd(CMD_WRITE_MEM)

            # Send 4-byte address + XOR checksum
            addr_bytes = struct.pack(">I", address + offset)
            xor = 0
            for b in addr_bytes:
                xor ^= b
            self._write(addr_bytes + bytes([xor]))
            self._ack()

            # Send length (n = bytes-1) + data + XOR
            n = len(chunk) - 1
            xor = n
            for b in chunk:
                xor ^= b
            self._write(bytes([n]) + chunk + bytes([xor]))
            self._ack()

            offset += 256
            if progress_cb:
                progress_cb(min(offset, total), total)

    def go(self, address: int = FLASH_BASE):
        """CMD_GO: jump to application entry point."""
        self._send_cmd(CMD_GO)
        addr_bytes = struct.pack(">I", address)
        xor = 0
        for b in addr_bytes:
            xor ^= b
        self._write(addr_bytes + bytes([xor]))
        self._ack()

    # ── High-level API ──────────────────────────────────────────────────────────

    def flash_firmware(
        self,
        firmware_path: str | Path,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> dict:
        """
        Complete flashing sequence:
        sync → GET → GET_ID → erase → write → GO

        Returns dict with chip_id, bytes_written, elapsed_ms.
        """
        firmware = Path(firmware_path).read_bytes()
        t0 = time.perf_counter()

        self.open()
        try:
            if not self.synchronize():
                raise STM32UARTError(
                    "No response from STM32 bootloader.\n"
                    "Make sure: BOOT0 pin = HIGH, chip is reset, TX/RX wired correctly."
                )

            version, cmds = self.get()
            chip_id = self.get_id()

            if CMD_EXT_ERASE in cmds:
                self.extended_erase()
            else:
                self._send_cmd(CMD_ERASE)
                self._write(bytes([0xFF, 0x00]))
                self._ack()

            self.write_memory(FLASH_BASE, firmware, progress_cb)
            self.go(FLASH_BASE)

            elapsed = (time.perf_counter() - t0) * 1000
            return {
                "success": True,
                "chip_id": chip_id,
                "bootloader_version": version,
                "bytes_written": len(firmware),
                "elapsed_ms": round(elapsed, 1),
            }
        finally:
            self.close()


# Known STM32 product IDs (from RM/DS)
STM32_CHIP_NAMES: dict[int, str] = {
    0x0450: "STM32H743/753  (Cortex-M7 @ 480 MHz)",
    0x0480: "STM32H7B0/H7A3 (Cortex-M7 @ 280 MHz)",
    0x0451: "STM32F767/769  (Cortex-M7 @ 216 MHz)",
    0x0419: "STM32F429/439  (Cortex-M4 @ 168 MHz)",
    0x0414: "STM32F407/417  (Cortex-M4 @ 168 MHz)",
    0x0410: "STM32F103       (Cortex-M3 @ 72 MHz)",
    0x0412: "STM32F103 Low  (Cortex-M3 @ 72 MHz)",
    0x0435: "STM32L476/486  (Cortex-M4 @ 80 MHz)",
    0x0461: "STM32L496/4A6  (Cortex-M4 @ 80 MHz)",
    0x0415: "STM32L152/162  (Cortex-M3 @ 32 MHz)",
}
