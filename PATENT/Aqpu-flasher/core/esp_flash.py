"""
ESP Flash — programs ESP8266 / ESP32 / ESP32-S2 / S3 / C3 / C6 / H2 chips.

Requires: pip install esptool   (Espressif official Python package)

Protocol: proprietary UART bootloader via RTS/DTR auto-reset.
Baud: 115200 (connect) → 460800 (transfer, auto-negotiated).
No external wiring needed — just a USB cable to the board's USB-UART chip.

Supported boards (non-exhaustive):
  ESP8266:   NodeMCU, Wemos D1 Mini, AI-Thinker ESP-01
  ESP32:     DevKitC, WROOM-32, WROVER, LILYGO T-Display, Adafruit HUZZAH32
  ESP32-S3:  DevKitC-1, LILYGO T-Display-S3, Seeed XIAO ESP32S3
  ESP32-C3:  SuperMini, XIAO ESP32C3, Stamp-C3
  ESP32-C6:  DevKitC-1, Stamp-C6
  ESP32-H2:  DevKitC-1
  ESP32-S2:  Saola-1, Feather ESP32-S2
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional


# ── Chip catalogue ──────────────────────────────────────────────────────────────

ESP_CHIP_NAMES: dict[str, str] = {
    "esp8266":  "ESP8266  (80 MHz, 1 MB flash typical)",
    "esp32":    "ESP32    (Xtensa LX6 dual-core, 240 MHz)",
    "esp32s2":  "ESP32-S2 (Xtensa LX7 single-core, 240 MHz)",
    "esp32s3":  "ESP32-S3 (Xtensa LX7 dual-core, 240 MHz, USB-OTG)",
    "esp32c3":  "ESP32-C3 (RISC-V 160 MHz, Wi-Fi + BLE 5)",
    "esp32c2":  "ESP32-C2 / ESP8685 (RISC-V 120 MHz, low-cost)",
    "esp32c6":  "ESP32-C6 (RISC-V 160 MHz, Wi-Fi 6 + BLE 5 + Zigbee)",
    "esp32h2":  "ESP32-H2 (RISC-V 96 MHz, BLE 5 + Zigbee + Thread)",
}

# Default flash addresses for ESP-IDF merged single-binary
_DEFAULT_FLASH_ADDR = 0x0


class ESPFlashError(Exception):
    pass


# ── esptool location ────────────────────────────────────────────────────────────

def _esptool_cmd() -> list[str]:
    """
    Return the command prefix to invoke esptool.
    Prefers `python -m esptool` (works regardless of PATH).
    Falls back to `esptool` / `esptool.py` in PATH.
    """
    try:
        import esptool  # noqa: F401 — just checking it's installed
        return [sys.executable, "-m", "esptool"]
    except ImportError:
        pass
    # Try bare executable
    for name in ("esptool", "esptool.py"):
        try:
            subprocess.run([name, "version"],
                           capture_output=True, timeout=3, check=True)
            return [name]
        except (FileNotFoundError, subprocess.CalledProcessError, OSError):
            continue
    raise ESPFlashError(
        "esptool not found.\n"
        "Install with: pip install esptool\n"
        "Then restart AQPU Flasher."
    )


# ── Public API ──────────────────────────────────────────────────────────────────

def detect_esp_chip(port: str) -> Optional[str]:
    """
    Connect to ESP chip on port and return detected chip key (e.g. 'esp32s3').
    Returns None on failure.

    Runs esptool flash_id which also resets the chip into normal mode afterwards.
    """
    try:
        cmd = _esptool_cmd() + ["--port", port, "--chip", "auto", "flash_id"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        output = result.stdout + result.stderr

        # esptool prints: "Chip is ESP32-S3 (revision v0.2)"
        m = re.search(r"Chip is (ESP\S+)", output, re.IGNORECASE)
        if m:
            raw = m.group(1).lower().replace("-", "")
            # Normalise e.g. "esp32s3" → key lookup
            for key in ESP_CHIP_NAMES:
                if key in raw or raw in key:
                    return key
            return raw  # return raw if not in our table
    except Exception:
        pass
    return None


def flash_esp(
    port: str,
    firmware_path: str | Path,
    chip: str = "auto",
    baud: int = 460800,
    flash_mode: str = "keep",
    flash_freq: str = "keep",
    flash_size: str = "detect",
    flash_address: int = _DEFAULT_FLASH_ADDR,
    erase_all: bool = False,
    no_stub: bool = False,
    progress_cb: Optional[Callable[[float], None]] = None,
    log_cb: Optional[Callable[[str], None]] = None,
) -> dict:
    """
    Flash a firmware .bin file to an ESP chip.

    Parameters
    ----------
    port          : Serial port (e.g. 'COM11', '/dev/ttyUSB0')
    firmware_path : Path to .bin file
    chip          : 'auto' (default) or explicit ('esp32', 'esp32s3', …)
    baud          : Transfer baud rate (115200–921600, default 460800)
    flash_mode    : 'keep' / 'dio' / 'qio' / 'dout'
    flash_freq    : 'keep' / '80m' / '40m' / '26m' / '20m'
    flash_size    : 'detect' / '1MB' / '2MB' / '4MB' / '8MB' / '16MB'
    flash_address : Where to write the binary (0x0 for merged image)
    erase_all     : Full chip erase before programming
    no_stub       : Disable stub loader (use for chips without it)
    progress_cb   : Called with float 0.0–100.0
    log_cb        : Called with each log line string

    Returns
    -------
    dict with keys: chip, bytes_written, elapsed_s, success
    """
    fw = Path(firmware_path)
    if not fw.exists():
        raise ESPFlashError(f"Firmware not found: {fw}")
    if fw.suffix.lower() not in (".bin",):
        raise ESPFlashError(f"ESP expects a .bin file, got: {fw.suffix}")

    def _log(msg: str):
        if log_cb:
            log_cb(msg)

    cmd = _esptool_cmd()
    cmd += ["--port", port, "--chip", chip, "--baud", str(baud)]
    if no_stub:
        cmd += ["--no-stub"]

    if erase_all:
        cmd += ["erase_flash"]
        _log("Erasing flash…")
        _run_and_log(cmd, _log, None)
        cmd = _esptool_cmd() + ["--port", port, "--chip", chip, "--baud", str(baud)]

    cmd += [
        "write_flash",
        "--flash_mode", flash_mode,
        "--flash_freq", flash_freq,
        "--flash_size", flash_size,
        hex(flash_address),
        str(fw),
    ]

    _log(f"esptool: {' '.join(cmd)}")
    _log("Connecting…")

    detected_chip = "unknown"
    bytes_written  = 0
    elapsed_s      = 0.0

    def _parse(line: str):
        nonlocal detected_chip, bytes_written, elapsed_s

        _log(line)

        # Chip detection
        m = re.search(r"Chip is (ESP\S+)", line, re.IGNORECASE)
        if m:
            detected_chip = m.group(1)

        # Progress: "Writing at 0x00010000... (12 %)"
        m = re.search(r"\((\d+)\s*%\)", line)
        if m and progress_cb:
            progress_cb(float(m.group(1)))

        # Final: "Wrote 1234 bytes … in 5.2 seconds"
        m = re.search(r"Wrote (\d+) bytes.+?in ([\d.]+) second", line)
        if m:
            bytes_written = int(m.group(1))
            elapsed_s     = float(m.group(2))

    success = _run_and_log(cmd, _parse, None)

    if progress_cb:
        progress_cb(100.0)

    return {
        "success":       success,
        "chip":          detected_chip,
        "bytes_written": bytes_written,
        "elapsed_s":     elapsed_s,
    }


def flash_esp_idf_parts(
    port: str,
    bootloader: str | Path,
    partition_table: str | Path,
    app: str | Path,
    chip: str = "auto",
    baud: int = 460800,
    progress_cb: Optional[Callable[[float], None]] = None,
    log_cb: Optional[Callable[[str], None]] = None,
) -> dict:
    """
    Flash standard ESP-IDF three-part layout:
      0x1000  — bootloader.bin
      0x8000  — partition_table.bin
      0x10000 — app.bin

    (Address 0x1000 is for ESP32; ESP32-S3/C3/S2 use 0x0 for bootloader.)
    """
    # ESP32-S3/C3/S2/C6/H2 bootloader starts at 0x0
    s3_family = ("esp32s3", "esp32c3", "esp32s2", "esp32c6", "esp32h2", "esp32c2")
    boot_addr  = 0x0 if chip.lower().replace("-", "") in s3_family else 0x1000
    part_addr  = 0x8000
    app_addr   = 0x10000

    def _log(msg: str):
        if log_cb:
            log_cb(msg)

    cmd = _esptool_cmd() + [
        "--port", port, "--chip", chip, "--baud", str(baud),
        "write_flash",
        "--flash_mode", "keep", "--flash_freq", "keep", "--flash_size", "detect",
        hex(boot_addr),  str(bootloader),
        hex(part_addr),  str(partition_table),
        hex(app_addr),   str(app),
    ]

    _log(f"ESP-IDF 3-part flash: boot@{hex(boot_addr)} part@{hex(part_addr)} app@{hex(app_addr)}")
    _log(f"esptool: {' '.join(cmd)}")

    detected_chip  = "unknown"
    bytes_written  = 0
    elapsed_s      = 0.0

    def _parse(line: str):
        nonlocal detected_chip, bytes_written, elapsed_s
        _log(line)
        m = re.search(r"Chip is (ESP\S+)", line, re.IGNORECASE)
        if m:
            detected_chip = m.group(1)
        m = re.search(r"\((\d+)\s*%\)", line)
        if m and progress_cb:
            progress_cb(float(m.group(1)))
        m = re.search(r"Wrote (\d+) bytes.+?in ([\d.]+) second", line)
        if m:
            bytes_written = int(m.group(1))
            elapsed_s     = float(m.group(2))

    success = _run_and_log(cmd, _parse, None)
    if progress_cb:
        progress_cb(100.0)
    return {"success": success, "chip": detected_chip,
            "bytes_written": bytes_written, "elapsed_s": elapsed_s}


# ── Internal helpers ────────────────────────────────────────────────────────────

def _run_and_log(
    cmd: list[str],
    line_cb: Callable[[str], None],
    timeout: Optional[float],
) -> bool:
    """Run subprocess, call line_cb for every output line. Returns True on success."""
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        for line in proc.stdout:
            line_cb(line.rstrip())
        proc.wait(timeout=timeout)
        return proc.returncode == 0
    except subprocess.TimeoutExpired:
        proc.kill()
        line_cb("esptool timed out")
        return False
    except Exception as exc:
        line_cb(f"Process error: {exc}")
        return False
