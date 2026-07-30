"""
AVR Flash — programs ATmega / ATtiny chips via avrdude.

Requires: avrdude installed on system.
  Windows: bundled with Arduino IDE, or standalone install
           https://github.com/avrdudes/avrdude/releases
           or: choco install avrdude
  Linux:   sudo apt install avrdude
  macOS:   brew install avrdude

Supported chips (non-exhaustive):
  ATmega328P  — Arduino UNO / Nano / Pro Mini
  ATmega2560  — Arduino Mega 2560
  ATmega32U4  — Arduino Leonardo / Micro / Pro Micro / Feather 32U4
  ATmega168   — Old Arduino Diecimila / Duemilanove
  ATmega8     — Very old Arduinos
  ATtiny85    — Digispark, standalone tiny projects
  ATtiny44    — Small sensor nodes
  ATtiny2313  — Classic AVR tiny
  ATmega4809  — Arduino Nano Every
  AVR128DA48  — AVR-DA family (modern AVR)

Supported programmers:
  arduino     — Arduino bootloader (UART, standard for UNO/Nano/Mega)
  avrisp2     — AVRISP mkII (USB)
  usbasp      — USBasp (cheap USB programmer, very common)
  usbtiny     — USBtinyISP
  avr109      — Caterina bootloader (Leonardo / Pro Micro)
  wiring      — Wiring-compatible (Arduino Mega bootloader)
  dragon_isp  — AVR Dragon via ISP
  jtag2updi   — UPDI programmer (modern AVR via serial adapter)
  serialupdi  — pyupdi-compatible UPDI via UART adapter
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional


# ── Board presets ───────────────────────────────────────────────────────────────

BOARD_PRESETS: dict[str, dict] = {
    "Arduino UNO": {
        "part":       "m328p",
        "programmer": "arduino",
        "baud":       115200,
        "desc":       "ATmega328P, 32 KB flash, 2 KB SRAM",
    },
    "Arduino Nano (new bootloader)": {
        "part":       "m328p",
        "programmer": "arduino",
        "baud":       115200,
        "desc":       "ATmega328P, optiboot, CH340 or FT232",
    },
    "Arduino Nano (old bootloader)": {
        "part":       "m328p",
        "programmer": "arduino",
        "baud":       57600,
        "desc":       "ATmega328P, old bootloader (2018 and earlier)",
    },
    "Arduino Mega 2560": {
        "part":       "m2560",
        "programmer": "wiring",
        "baud":       115200,
        "desc":       "ATmega2560, 256 KB flash, 8 KB SRAM",
    },
    "Arduino Leonardo / Micro": {
        "part":       "m32u4",
        "programmer": "avr109",
        "baud":       57600,
        "desc":       "ATmega32U4, native USB (Caterina bootloader)",
    },
    "Arduino Pro Mini 3.3V": {
        "part":       "m328p",
        "programmer": "arduino",
        "baud":       57600,
        "desc":       "ATmega328P @ 8 MHz, no USB chip",
    },
    "Arduino Pro Mini 5V": {
        "part":       "m328p",
        "programmer": "arduino",
        "baud":       57600,
        "desc":       "ATmega328P @ 16 MHz, no USB chip",
    },
    "Arduino Nano Every": {
        "part":       "m4809",
        "programmer": "jtag2updi",
        "baud":       115200,
        "desc":       "ATmega4809, 48 KB flash (UPDI)",
    },
    "ATtiny85 (USBasp)": {
        "part":       "t85",
        "programmer": "usbasp",
        "baud":       0,
        "desc":       "ATtiny85, 8 KB flash, Digispark / custom boards",
    },
    "ATtiny85 (USBtiny)": {
        "part":       "t85",
        "programmer": "usbtiny",
        "baud":       0,
        "desc":       "ATtiny85 via USBtinyISP programmer",
    },
    "ATtiny44 (USBasp)": {
        "part":       "t44",
        "programmer": "usbasp",
        "baud":       0,
        "desc":       "ATtiny44, 4 KB flash",
    },
    "ATtiny2313 (USBasp)": {
        "part":       "t2313",
        "programmer": "usbasp",
        "baud":       0,
        "desc":       "ATtiny2313, 2 KB flash",
    },
    "ATmega168 (arduino)": {
        "part":       "m168",
        "programmer": "arduino",
        "baud":       19200,
        "desc":       "ATmega168, old Diecimila / Duemilanove boards",
    },
    "Custom…": {
        "part":       "",
        "programmer": "arduino",
        "baud":       115200,
        "desc":       "Specify part and programmer manually",
    },
}

# ── Part IDs ────────────────────────────────────────────────────────────────────

AVR_PARTS: dict[str, str] = {
    "m328p":  "ATmega328P",
    "m2560":  "ATmega2560",
    "m32u4":  "ATmega32U4",
    "m168":   "ATmega168",
    "m8":     "ATmega8",
    "m4809":  "ATmega4809",
    "t85":    "ATtiny85",
    "t84":    "ATtiny84",
    "t44":    "ATtiny44",
    "t45":    "ATtiny45",
    "t25":    "ATtiny25",
    "t2313":  "ATtiny2313",
    "t4313":  "ATtiny4313",
    "m1280":  "ATmega1280",
    "m1284p": "ATmega1284P",
    "m644p":  "ATmega644P",
    "m16":    "ATmega16",
    "m32":    "ATmega32",
}


class AVRFlashError(Exception):
    pass


# ── avrdude location ────────────────────────────────────────────────────────────

def find_avrdude() -> Optional[str]:
    """
    Search for avrdude executable.
    Returns full path or just 'avrdude' if found in PATH.
    """
    # 1 — try PATH
    for name in ("avrdude", "avrdude.exe"):
        try:
            result = subprocess.run([name, "-?"],
                                    capture_output=True, timeout=3)
            # avrdude returns non-zero on -? but still prints version
            return name
        except (FileNotFoundError, OSError):
            pass

    # 2 — common Windows locations (Arduino IDE bundled)
    win_candidates = [
        r"C:\Program Files (x86)\Arduino\hardware\tools\avr\bin\avrdude.exe",
        r"C:\Program Files\Arduino\hardware\tools\avr\bin\avrdude.exe",
        os.path.expanduser(
            r"~\AppData\Local\Arduino15\packages\arduino\tools\avrdude"
        ),  # Arduino IDE 2.x (version-dependent sub-folder)
    ]
    for path in win_candidates:
        p = Path(path)
        if p.is_file():
            return str(p)
        # Arduino IDE 2.x has version sub-folders
        if p.is_dir():
            matches = list(p.rglob("avrdude.exe"))
            if matches:
                return str(sorted(matches)[-1])  # newest version

    return None


# ── Public API ──────────────────────────────────────────────────────────────────

def flash_avr(
    port: str,
    firmware_path: str | Path,
    part: str = "m328p",
    programmer: str = "arduino",
    baud: int = 115200,
    verify: bool = True,
    fuse_low:  Optional[str] = None,
    fuse_high: Optional[str] = None,
    fuse_ext:  Optional[str] = None,
    avrdude_path: Optional[str] = None,
    progress_cb: Optional[Callable[[float], None]] = None,
    log_cb: Optional[Callable[[str], None]] = None,
) -> dict:
    """
    Flash firmware (.hex or .bin) to AVR chip via avrdude.

    Parameters
    ----------
    port          : Serial port (e.g. 'COM11') or 'usb' for USB programmers
    firmware_path : Path to .hex or .bin file
    part          : avrdude part ID ('m328p', 'm2560', 't85', …)
    programmer    : avrdude programmer ID ('arduino', 'usbasp', 'avrisp2', …)
    baud          : Baud rate (0 = omit flag, for USB-only programmers)
    verify        : Run read-back verification after write
    fuse_low/high/ext : Optional fuse bytes to write (hex string, e.g. '0xE2')
    avrdude_path  : Override avrdude binary path
    progress_cb   : Called with float 0.0–100.0
    log_cb        : Called with each log line

    Returns
    -------
    dict with keys: success, part, programmer, bytes_written, verified
    """
    fw = Path(firmware_path)
    if not fw.exists():
        raise AVRFlashError(f"Firmware not found: {fw}")

    ext = fw.suffix.lower()
    if ext == ".hex":
        fmt = "i"   # Intel HEX
    elif ext == ".bin":
        fmt = "r"   # raw binary
    else:
        raise AVRFlashError(f"AVR expects .hex or .bin, got: {ext}")

    def _log(msg: str):
        if log_cb:
            log_cb(msg)

    avrdude = avrdude_path or find_avrdude()
    if not avrdude:
        raise AVRFlashError(
            "avrdude not found.\n"
            "Install: choco install avrdude  (Windows)\n"
            "         sudo apt install avrdude  (Ubuntu)\n"
            "         brew install avrdude  (macOS)\n"
            "Or install Arduino IDE which bundles avrdude."
        )

    # Build command
    cmd = [avrdude, "-p", part, "-c", programmer, "-v"]
    if port and port.lower() != "usb":
        cmd += ["-P", port]
    if baud > 0:
        cmd += ["-b", str(baud)]

    # Flash write (+ optional verify)
    write_mode = f"flash:w:{fw}:{fmt}"
    if verify:
        write_mode = f"flash:W:{fw}:{fmt}"  # uppercase W = write+verify
    cmd += ["-U", write_mode]

    # Fuses (write AFTER flash — avrdude applies them in order)
    if fuse_low:
        cmd += ["-U", f"lfuse:w:{fuse_low}:m"]
    if fuse_high:
        cmd += ["-U", f"hfuse:w:{fuse_high}:m"]
    if fuse_ext:
        cmd += ["-U", f"efuse:w:{fuse_ext}:m"]

    _log(f"avrdude: {' '.join(cmd)}")

    bytes_written = 0
    verified      = False
    success       = False
    hash_count    = 0  # '#' progress characters

    def _parse(line: str):
        nonlocal bytes_written, verified, hash_count

        _log(line)

        # Progress bar: "Writing | ########## (50%)" or count '#' chars
        hashes = line.count("#")
        if hashes:
            hash_count += hashes
            # avrdude progress bar is 50 '#' = 100%
            pct = min(99.0, hash_count / 50.0 * 100.0)
            if progress_cb:
                progress_cb(pct)

        # Bytes written: "avrdude: 32256 bytes of flash written"
        m = re.search(r"(\d+) bytes of flash written", line)
        if m:
            bytes_written = int(m.group(1))

        # Verification success
        if "bytes of flash verified" in line or "flash verified" in line:
            verified = True

    success = _run_avrdude(cmd, _parse)

    if progress_cb:
        progress_cb(100.0)

    return {
        "success":       success,
        "part":          AVR_PARTS.get(part, part),
        "programmer":    programmer,
        "bytes_written": bytes_written,
        "verified":      verified,
    }


def flash_avr_from_preset(
    preset_name: str,
    port: str,
    firmware_path: str | Path,
    progress_cb: Optional[Callable[[float], None]] = None,
    log_cb: Optional[Callable[[str], None]] = None,
) -> dict:
    """
    Flash using a named board preset.
    e.g. preset_name='Arduino UNO'
    """
    preset = BOARD_PRESETS.get(preset_name)
    if not preset:
        raise AVRFlashError(f"Unknown preset: {preset_name!r}. "
                            f"Valid: {list(BOARD_PRESETS)}")
    return flash_avr(
        port=port,
        firmware_path=firmware_path,
        part=preset["part"],
        programmer=preset["programmer"],
        baud=preset["baud"],
        progress_cb=progress_cb,
        log_cb=log_cb,
    )


def check_avrdude_version(avrdude_path: Optional[str] = None) -> Optional[str]:
    """Return avrdude version string or None if not found."""
    avrdude = avrdude_path or find_avrdude()
    if not avrdude:
        return None
    try:
        result = subprocess.run([avrdude, "-?"],
                                capture_output=True, text=True, timeout=5)
        out = result.stdout + result.stderr
        m = re.search(r"avrdude version ([\d.]+)", out, re.IGNORECASE)
        if m:
            return m.group(1)
        return "found (version unknown)"
    except Exception:
        return None


# ── Internal helpers ────────────────────────────────────────────────────────────

def _run_avrdude(
    cmd: list[str],
    line_cb: Callable[[str], None],
) -> bool:
    """Run avrdude, stream both stdout+stderr to line_cb. Returns True on success."""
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
        proc.wait(timeout=120)
        return proc.returncode == 0
    except subprocess.TimeoutExpired:
        proc.kill()
        line_cb("avrdude timed out (>120 s)")
        return False
    except Exception as exc:
        line_cb(f"Process error: {exc}")
        return False
