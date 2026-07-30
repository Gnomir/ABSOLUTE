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

# ── ISSUE-10 FIX: configurable baud — AN3155 auto-detects from 0x7F sync byte.
# 921600 gives ~8× speed-up over 115200 on reliable adapters (FTDI FT232, CP2102).
# CH340 chips can be unreliable above 460800 — fall back to 460800 or 115200.
FLASH_BAUD      = 921600  # high-speed flashing (FTDI / CP2102 recommended)
FLASH_BAUD_SAFE = 460800  # safe mid-speed for CH340 adapters
SYNC_BAUD       = 115200  # conservative fallback / verification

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

    def __init__(self, port: str, baud: int = FLASH_BAUD, timeout: float = 5.0):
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

    def read_memory(self, address: int, length: int) -> bytes:
        """
        CMD_READ_MEM: read flash starting at address.
        AN3155 §3.5 — up to 256 bytes per transaction.
        """
        data = bytearray()
        offset = 0
        while offset < length:
            chunk_size = min(256, length - offset)

            self._send_cmd(CMD_READ_MEM)

            addr_bytes = struct.pack(">I", address + offset)
            xor = 0
            for b in addr_bytes:
                xor ^= b
            self._write(addr_bytes + bytes([xor]))
            self._ack()

            n = chunk_size - 1
            self._write(bytes([n, n ^ 0xFF]))
            self._ack()

            data.extend(self._read(chunk_size))
            offset += chunk_size

        return bytes(data)

    def verify_flash(
        self,
        firmware: bytes,
        address: int = FLASH_BASE,
        progress_cb=None,
    ) -> bool:
        """
        Read back flash and compare SHA-256 digest with source firmware.
        Returns True if flash contents match exactly.
        """
        import hashlib as _hl

        # Same padding that write_memory applied
        padded = firmware
        if len(padded) % 4 != 0:
            padded = padded + b"\xFF" * (4 - len(padded) % 4)

        read_back = bytearray()
        total = len(padded)
        chunk = 256
        for off in range(0, total, chunk):
            size = min(chunk, total - off)
            read_back.extend(self.read_memory(address + off, size))
            if progress_cb:
                progress_cb(min(off + size, total), total)

        return _hl.sha256(padded).digest() == _hl.sha256(bytes(read_back)).digest()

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
        verify: bool = True,
    ) -> dict:
        """
        Complete flashing sequence:
        sync → GET → GET_ID → erase → write → [readback verify] → GO

        verify=True (default): reads back flash after write and compares
        SHA-256 against source.  Set verify=False for speed-critical use.

        Returns dict with chip_id, bytes_written, elapsed_ms, readback_ok.
        """
        import hashlib as _hl

        firmware_raw = Path(firmware_path).read_bytes()
        src_sha256   = _hl.sha256(firmware_raw).hexdigest()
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

            self.write_memory(FLASH_BASE, firmware_raw, progress_cb)

            readback_ok: Optional[bool] = None
            if verify and CMD_READ_MEM in cmds:
                readback_ok = self.verify_flash(firmware_raw, FLASH_BASE)
                if not readback_ok:
                    raise STM32UARTError(
                        "Post-flash readback SHA-256 mismatch — flash write failed. "
                        "Check UART connection and retry."
                    )

            self.go(FLASH_BASE)

            elapsed = (time.perf_counter() - t0) * 1000
            return {
                "success": True,
                "chip_id": chip_id,
                "bootloader_version": version,
                "bytes_written": len(firmware_raw),
                "src_sha256": src_sha256,
                "readback_ok": readback_ok,
                "elapsed_ms": round(elapsed, 1),
            }
        finally:
            self.close()


def flash_stm32_uart(
    port: str,
    firmware_path: str,
    log_cb=None,
    progress_cb=None,
    baud: int = FLASH_BAUD,
    verify: bool = True,
) -> dict:
    """
    Standalone wrapper for CLI / batch mode.
    Equivalent to STM32UART(port, baud).flash_firmware(firmware_path).

    verify=True (default): SHA-256 readback after write.
    verify=False: skip readback (faster; use --no-readback in CLI).
    """
    def _progress(done: int, total: int):
        if progress_cb:
            progress_cb(int(done / max(total, 1) * 100))

    if log_cb:
        log_cb(f"STM32 UART: connecting {port} @ {baud}…")

    with STM32UART(port, baud=baud) as f:
        if log_cb:
            log_cb("Synchronising bootloader…")
        result = f.flash_firmware(firmware_path, progress_cb=_progress, verify=verify)
        if log_cb:
            cid = result.get("chip_id", 0)
            b   = result.get("bytes_written", 0)
            e   = result.get("elapsed_ms", 0)
            rbk = result.get("readback_ok")
            rbk_str = "" if rbk is None else (" readback=✓" if rbk else " readback=✗")
            log_cb(f"✓ Done  chip_id=0x{cid:04X}  {b:,} bytes  {e:.0f} ms" + rbk_str)
        return result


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
