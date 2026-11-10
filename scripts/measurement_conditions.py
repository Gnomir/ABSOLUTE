# -*- coding: utf-8 -*-
"""Read the real measurement conditions instead of asserting them.

RULES.md П6 requires every performance figure to carry its conditions
(power source, Windows power mode, pinned core, batch size, regime).
Benchmarks here used to satisfy that by *printing a hardcoded string* --
`benchmark_precognition_timing.py` and the session's own claim script both
printed "AC, Windows 'Best performance', pinned CPU 2" regardless of what
the machine was actually doing. On 10.11.2026 that line was printed while
the host was on the Balanced power mode, so the figure went into the
record with conditions that were never true (ISS-052).

The same class as ISS-040/046: a claim that describes itself instead of
being measured. So read it:

    from scripts.measurement_conditions import describe, snapshot
    print(describe())          # one line, safe to paste into a report

Windows note: "Best performance" on Windows 11 is a power-mode *overlay*
on top of the power plan, and `powercfg /getactivescheme` keeps reporting
"Balanced" while the overlay is active -- reading only the scheme makes a
correctly configured machine look misconfigured (that mistake was made in
the same session, in the opposite direction). The overlay GUID lives in
HKLM\\SYSTEM\\CurrentControlSet\\Control\\Power\\User\\PowerSchemes.
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
from typing import Any, Dict

# Windows 11 power-mode overlays (AC/DC), as set by the Settings slider.
_OVERLAYS = {
    "ded574b5-45a0-4f42-8737-46345c09c238": "Best performance",
    "961cc777-2547-4f9d-8174-7d86181b8a7a": "Best power efficiency",
    "00000000-0000-0000-0000-000000000000": "Balanced (no overlay)",
}


def _powershell(script: str) -> str:
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=20,
        )
        return (out.stdout or "").strip()
    except Exception:
        return ""


def _power_source() -> str:
    """'AC', 'battery (NN%)' or 'unknown' -- Win32_Battery.BatteryStatus."""
    raw = _powershell(
        "$b = Get-CimInstance Win32_Battery | Select-Object -First 1; "
        "if ($null -eq $b) { 'desktop' } else "
        "{ \"$($b.BatteryStatus)|$($b.EstimatedChargeRemaining)\" }")
    if raw == "desktop":
        return "AC (no battery)"
    if "|" not in raw:
        return "unknown"
    status, charge = raw.split("|", 1)
    # 2 = AC connected; 1 = discharging. Other codes are charging states.
    if status.strip() == "1":
        return f"battery ({charge.strip()}%)"
    if status.strip() == "2":
        return "AC"
    return f"AC/charging ({charge.strip()}%)"


def _power_mode() -> str:
    guid = _powershell(
        r"(Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\User"
        r"\PowerSchemes').ActiveOverlayAcPowerScheme").lower()
    if not guid:
        return "unknown"
    return _OVERLAYS.get(guid, f"overlay {guid[:8]}")


def _affinity() -> str:
    try:
        import psutil

        cpus = psutil.Process().cpu_affinity()
        total = psutil.cpu_count(logical=True)
        if cpus and len(cpus) < (total or 0):
            return f"pinned CPU {','.join(map(str, cpus))} of {total}"
        return f"unpinned ({total} logical CPUs)"
    except Exception:
        return "affinity unknown"


def snapshot() -> Dict[str, Any]:
    """Machine-read conditions. Every key is observed, none assumed."""
    return {
        "power_source": _power_source(),
        "power_mode": _power_mode(),
        "cpu_affinity": _affinity(),
        "platform": f"{platform.system()} {platform.release()}",
        "python": sys.version.split()[0],
        "pid": os.getpid(),
    }


def describe(extra: str = "") -> str:
    """One line for a report: measured conditions, never a hardcoded claim."""
    s = snapshot()
    line = (f"conditions: {s['power_source']} · {s['power_mode']} · "
            f"{s['cpu_affinity']} · {s['platform']} · py{s['python']}")
    return f"{line} · {extra}" if extra else line


def is_reference_setup() -> bool:
    """True only on the setup the documented reference figures came from."""
    s = snapshot()
    return s["power_source"].startswith("AC") and s["power_mode"] == "Best performance"


if __name__ == "__main__":
    print(describe())
    print(f"reference setup: {is_reference_setup()}")
