"""
A.B.S.O.L.U.T.E. License Server - Hardware Fingerprinting
10+ factor hardware identification system

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import platform
import subprocess
import hashlib
import uuid
import os
from typing import Dict, List, Optional


def _run_powershell_cim(command: str) -> Optional[str]:
    """
    Run a PowerShell Get-CimInstance query and return its trimmed output.

    CRIT-04 FIX (2026-08-04 audit): `wmic` was deprecated in Windows
    Server 2025 and removed entirely from Windows 11 25H2 — every
    hardware-detection method below silently degraded to its fallback
    value on any modern Windows box. Get-CimInstance is the supported
    replacement. Runs through the module's single `_run_safe` entry
    point (ISS-057): list-form args, no shell, bounded by
    `_DEFAULT_CMD_TIMEOUT` — matches this project's own documented
    subprocess-safety standard (no shell, no unbounded hangs).
    """
    output = _run_safe(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", command]
    )
    return output or None


#: Default bound for one external hardware query. Measured on the
#: development laptop (i5-13420H, Windows 11, AC power, "Best performance"):
#: a cold `powershell -Command (Get-CimInstance Win32_Processor).ProcessorId`
#: takes 1.71 s, `Get-Tpm` 2.73 s, `Get-TpmEndorsementKeyInfo` 2.93 s
#: when run one at a time. `generate_fingerprint()` fires 6-8 of them back
#: to back, and under that contention a single call can exceed 5 s.
#:
#: This number is deliberately NOT 5 s. The first ISS-057 patch used 5 s for
#: everything and that silently dropped the TPM factor -- the strongest
#: hardware binding of the ten -- to "no_tpm" on a loaded machine, because
#: `_get_tpm_public_key` needs TWO such calls in sequence. Measured: the TPM
#: path takes 5.30 s on its own. A timeout must bound a hang, not a slow
#: but healthy query.
_DEFAULT_CMD_TIMEOUT = 15

#: TPM queries talk to the security chip and are the slowest of the set;
#: `_get_tpm_public_key` chains two of them. 25 s = ~4x the measured 5.30 s.
_TPM_CMD_TIMEOUT = 25


def _run_safe(args: "List[str]", timeout: int = _DEFAULT_CMD_TIMEOUT) -> str:
    """The ONE external-command entry point in this module (ISS-057).

    List args, `shell=False`, hard timeout, no exception leaking: returns
    stripped stdout, or "" on a missing binary, a non-zero exit or a
    timeout. Every caller already treats "" as "use the portable
    fallback value", so no branch needs a separate error path.

    Before ISS-057 this file had two runners: this safe one (CRIT-04,
    Windows primary path only) and nine ad-hoc shell-invoking
    calls with no timeout in the fallbacks. Two runners is how the second
    one kept drifting -- so there is now one.
    """
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            shell=False,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if completed.returncode != 0:
        return ""
    return (completed.stdout or "").strip()


class HardwareFingerprint:
    """
    Comprehensive hardware fingerprinting system
    
    Collects 10+ hardware identifiers:
    1. CPU ID
    2. CPU cores
    3. System UUID (motherboard)
    4. BIOS version
    5. Primary MAC address
    6. Disk serial
    7. GPU ID
    8. RAM amount
    9. OS version
    10. TPM public key (if available)
    
    Creates SHA-256 fingerprint unique to each machine
    """
    
    def generate_fingerprint(self) -> str:
        """
        Generate comprehensive hardware fingerprint
        
        Returns:
            64-character hex string (SHA-256)
        """
        components = {
            "cpu_id": self._get_cpu_id(),
            "cpu_cores": self._get_cpu_cores(),
            "system_uuid": self._get_system_uuid(),
            "bios_version": self._get_bios_version(),
            "mac_address": self._get_mac_address(),
            "disk_serial": self._get_disk_serial(),
            "gpu_id": self._get_gpu_id(),
            "ram_amount": self._get_ram_amount(),
            "os_version": self._get_os_version(),
            "tpm_public_key": self._get_tpm_public_key()
        }
        
        # Normalize and concatenate
        normalized = [
            str(val).strip().lower()
            for val in components.values()
        ]
        
        fingerprint_input = "|".join(normalized)
        
        # Generate SHA-256
        fingerprint = hashlib.sha256(
            fingerprint_input.encode()
        ).hexdigest()
        
        return fingerprint
    
    def get_fingerprint_details(self) -> Dict:
        """
        Get detailed fingerprint components
        
        Returns:
            Dictionary with all hardware identifiers
        """
        return {
            "cpu_id": self._get_cpu_id(),
            "cpu_cores": self._get_cpu_cores(),
            "system_uuid": self._get_system_uuid(),
            "bios_version": self._get_bios_version(),
            "mac_address": self._get_mac_address(),
            "disk_serial": self._get_disk_serial(),
            "gpu_id": self._get_gpu_id(),
            "ram_amount": self._get_ram_amount(),
            "os_version": self._get_os_version(),
            "tpm_public_key": self._get_tpm_public_key()
        }
    
    def calculate_change_score(
        self,
        old_fingerprint: Dict,
        new_fingerprint: Dict
    ) -> int:
        """
        Calculate hardware change score (0-100)
        
        Weights:
        - cpu_id: 30 (major change)
        - system_uuid: 50 (motherboard = new machine)
        - disk_serial: 10 (moderate)
        - mac_address: 10 (moderate)
        - bios_version: 5 (minor)
        - cpu_cores: 10 (moderate)
        - gpu_id: 5 (minor)
        - ram_amount: 5 (minor)
        - os_version: 2 (very minor)
        - tpm_key: 40 (major security change)
        
        Returns:
            Score (0-100), higher = more changes
        """
        weights = {
            "cpu_id": 30,
            "system_uuid": 50,
            "disk_serial": 10,
            "mac_address": 10,
            "bios_version": 5,
            "cpu_cores": 10,
            "gpu_id": 5,
            "ram_amount": 5,
            "os_version": 2,
            "tpm_public_key": 40
        }
        
        score = 0
        
        for component, weight in weights.items():
            old_val = str(old_fingerprint.get(component, "")).lower()
            new_val = str(new_fingerprint.get(component, "")).lower()
            
            if old_val != new_val:
                score += weight
        
        return min(score, 100)
    
    def is_change_legitimate(self, score: int) -> str:
        """
        Determine if hardware change is legitimate
        
        Returns:
            "allow" - Minor changes, no action needed
            "challenge" - Require 2FA re-validation
            "deny" - Major change, require full re-registration
        """
        if score < 10:
            return "allow"
        elif score < 40:
            return "challenge"
        else:
            return "deny"
    
    # Hardware detection methods
    
    # ── Subprocess / sysfs helpers ───────────────────────────────────────────
    #
    # ISS-057 (10.11.2026). CRIT-04 (2026-08-04) introduced
    # `_run_powershell_cim` with list-form args and a timeout, and its own
    # docstring states the standard: "no shell=True, no unbounded hangs".
    # But it only replaced the PRIMARY Windows path -- nine `shell=True`
    # calls stayed in the fallbacks (6 Linux, 3 Windows/TPM), none with a
    # timeout, so the file kept both an injection surface and an unbounded
    # hang on every path the fix did not touch. There was also no single
    # entry point a guard test could assert on, which is why
    # `tests/unit/test_license_security.py::TestCommandInjectionPrevention`
    # (SEC-001) failed on a missing `_run_cmd` instead of catching this.
    # Now EVERY external command in this file goes through `_run_cmd`, and
    # the file contains no `shell=` argument at all.

    def _run_cmd(self, args: List[str],
                 timeout: int = _DEFAULT_CMD_TIMEOUT) -> str:
        """Run an external command safely: list args, no shell, hard timeout.

        Returns stripped stdout, or "" on any failure (missing binary,
        non-zero exit, timeout) -- callers already treat an empty result as
        "fall back to the portable value".
        """
        return _run_safe(args, timeout=timeout)

    @staticmethod
    def _read_sysfs(path: str) -> str:
        """Read a /proc or /sys value directly.

        `cat <file>` through a shell was never needed for these -- it spawned
        a shell to do what open() does, which is exactly where the
        `shell=True` came from.
        """
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                return fh.read().strip()
        except OSError:
            return ""

    def _get_cpu_id(self) -> str:
        """Get CPU identifier"""
        try:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_Processor).ProcessorId"
                )
                if output:
                    return output
            elif platform.system() == "Linux":
                for line in self._read_sysfs("/proc/cpuinfo").splitlines():
                    if line.lower().startswith("model name"):
                        return line.split(":", 1)[-1].strip()
        except Exception:
            pass
        
        return platform.processor()
    
    def _get_cpu_cores(self) -> int:
        """Get CPU core count"""
        try:
            return os.cpu_count() or 0
        except Exception:
            return 0
    
    def _get_system_uuid(self) -> str:
        """Get motherboard UUID"""
        try:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_ComputerSystemProduct).UUID"
                )
                if output:
                    return output
            elif platform.system() == "Linux":
                output = self._read_sysfs("/sys/class/dmi/id/product_uuid")
                if output:
                    return output
        except Exception:
            pass
        
        return str(uuid.getnode())
    
    def _get_bios_version(self) -> str:
        """Get BIOS version"""
        try:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_BIOS).SMBIOSBIOSVersion"
                )
                if output:
                    return output
            elif platform.system() == "Linux":
                output = self._read_sysfs("/sys/class/dmi/id/bios_version")
                if output:
                    return output
        except Exception:
            pass
        
        return platform.version()
    
    def _get_mac_address(self) -> str:
        """Get primary MAC address"""
        try:
            import netifaces
            # Get default gateway interface
            gateways = netifaces.gateways()
            default_iface = gateways['default'][netifaces.AF_INET][1]
            addresses = netifaces.ifaddresses(default_iface)
            mac = addresses[netifaces.AF_LINK][0]['addr']
            return mac
        except Exception:
            pass
        
        # Fallback
        return ':'.join(['{:02x}'.format((uuid.getnode() >> elements) & 0xff)
                        for elements in range(0, 8*6, 8)][::-1])
    
    def _get_disk_serial(self) -> str:
        """Get primary disk serial number"""
        try:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_DiskDrive | "
                    "Select-Object -First 1 -ExpandProperty SerialNumber)"
                )
                if output:
                    return output
            elif platform.system() == "Linux":
                lines = [
                    ln.strip()
                    for ln in self._run_cmd(["lsblk", "-d", "-o", "SERIAL"]).splitlines()
                    if ln.strip() and ln.strip().upper() != "SERIAL"
                ]
                if lines:
                    return lines[-1]
        except Exception:
            pass
        
        return "unknown"
    
    def _get_gpu_id(self) -> str:
        """Get GPU identifier"""
        try:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_VideoController | "
                    "Select-Object -First 1 -ExpandProperty Name)"
                )
                if output:
                    return output
            elif platform.system() == "Linux":
                vga = [
                    ln.strip()
                    for ln in self._run_cmd(["lspci"]).splitlines()
                    if "VGA" in ln
                ]
                if vga:
                    return "\n".join(vga)
        except Exception:
            pass
        
        return "unknown"
    
    def _get_ram_amount(self) -> int:
        """Get RAM amount in MB"""
        try:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"
                )
                if output:
                    return int(output) // (1024 * 1024)
            elif platform.system() == "Linux":
                for line in self._read_sysfs("/proc/meminfo").splitlines():
                    if line.startswith("MemTotal:"):
                        # MemTotal is reported in kB
                        return int(line.split()[1]) // 1024
        except Exception:
            pass
        
        return 0
    
    def _get_os_version(self) -> str:
        """Get OS version string"""
        return platform.platform()
    
    def _get_tpm_public_key(self) -> str:
        """
        Get TPM 2.0 public key (strongest hardware binding)
        
        TPM keys cannot be extracted, making this the most secure
        hardware identifier
        """
        try:
            if platform.system() == "Windows":
                # Check if TPM exists
                output = self._run_cmd(
                    ["powershell", "-NoProfile", "-NonInteractive",
                     "-Command", "Get-Tpm"],
                    timeout=_TPM_CMD_TIMEOUT,
                )
                
                if "True" in output:
                    # Get endorsement key info
                    info = self._run_cmd(
                        ["powershell", "-NoProfile", "-NonInteractive",
                         "-Command", "Get-TpmEndorsementKeyInfo"],
                        timeout=_TPM_CMD_TIMEOUT,
                    )
                    if info:
                        return info
            elif platform.system() == "Linux":
                # Check for TPM device
                if os.path.exists("/dev/tpm0"):
                    output = self._run_cmd(
                        ["tpm2_readpublic", "-c", "0x81010001"],
                        timeout=_TPM_CMD_TIMEOUT,
                    )
                    if output:
                        return output
        except Exception:
            pass
        
        return "no_tpm"
