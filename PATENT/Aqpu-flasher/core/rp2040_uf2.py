"""
RP2040 UF2 Flashing — copy .uf2 file to USB mass storage drive.

When RP2040 is in bootloader mode (hold BOOTSEL button while plugging USB),
it appears as a USB drive named "RPI-RP2". Simply copying a .uf2 file to it
triggers flashing and auto-reset.

No external tools needed.
"""
from __future__ import annotations

import os
import platform
import shutil
import string
import subprocess
import time
from pathlib import Path
from typing import Callable, Optional


def find_rp2040_drive() -> Optional[str]:
    """
    Scan mounted drives/volumes for the RP2040 bootloader disk ("RPI-RP2").
    Returns drive path (e.g. "D:\\" on Windows, "/media/user/RPI-RP2" on Linux).
    """
    sys_name = platform.system()

    if sys_name == "Windows":
        return _find_windows()
    elif sys_name == "Linux":
        return _find_linux()
    elif sys_name == "Darwin":
        return _find_macos()
    return None


def _find_windows() -> Optional[str]:
    for letter in string.ascii_uppercase:
        drive = f"{letter}:\\"
        if not os.path.exists(drive):
            continue
        info_file = os.path.join(drive, "INFO_UF2.TXT")
        if os.path.exists(info_file):
            return drive
        # Also check volume label via wmic (faster fallback)
        try:
            out = subprocess.check_output(
                f'vol {drive}', shell=True, stderr=subprocess.DEVNULL
            ).decode("utf-8", errors="ignore")
            if "RPI-RP2" in out or "RP2040" in out.upper():
                return drive
        except Exception:
            pass
    return None


def _find_linux() -> Optional[str]:
    for mount_base in ("/media", "/mnt", "/run/media"):
        base = Path(mount_base)
        if not base.exists():
            continue
        for entry in base.rglob("RPI-RP2"):
            if entry.is_dir():
                return str(entry)
        # Also check INFO_UF2.TXT
        for entry in base.rglob("INFO_UF2.TXT"):
            return str(entry.parent)
    return None


def _find_macos() -> Optional[str]:
    volumes = Path("/Volumes")
    for entry in volumes.iterdir():
        if "RPI-RP2" in entry.name.upper():
            return str(entry)
        info = entry / "INFO_UF2.TXT"
        if info.exists():
            return str(entry)
    return None


def copy_uf2(
    uf2_path: str | Path,
    drive: str,
    progress_cb: Optional[Callable[[float], None]] = None,
) -> bool:
    """
    Copy .uf2 file to RP2040 bootloader drive.
    The board auto-resets after the copy completes.

    Returns True on success.
    """
    src = Path(uf2_path)
    dst = Path(drive) / src.name
    size = src.stat().st_size

    if progress_cb:
        progress_cb(0.0)

    # Copy in chunks so we can report progress
    CHUNK = 65536  # 64 KB
    written = 0

    with open(src, "rb") as fin, open(dst, "wb") as fout:
        while True:
            chunk = fin.read(CHUNK)
            if not chunk:
                break
            fout.write(chunk)
            written += len(chunk)
            if progress_cb and size > 0:
                progress_cb(min(99.0, written / size * 100))

    if progress_cb:
        progress_cb(100.0)

    return True


def wait_for_rp2040(timeout: float = 30.0, poll: float = 0.5) -> Optional[str]:
    """
    Block until RP2040 bootloader drive appears.
    Useful for automated workflows.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        drive = find_rp2040_drive()
        if drive:
            return drive
        time.sleep(poll)
    return None
