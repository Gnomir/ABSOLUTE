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
from typing import Dict, Optional


def _run_powershell_cim(command: str) -> Optional[str]:
    """
    Run a PowerShell Get-CimInstance query and return its trimmed output.

    CRIT-04 FIX (2026-08-04 audit): `wmic` was deprecated in Windows
    Server 2025 and removed entirely from Windows 11 25H2 — every
    hardware-detection method below silently degraded to its fallback
    value on any modern Windows box. Get-CimInstance is the supported
    replacement. List-form subprocess args (shell=False, the default)
    and a 5s timeout — matches this project's own documented
    subprocess-safety standard (no shell=True, no unbounded hangs).
    """
    try:
        output = subprocess.check_output(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            timeout=5,
        ).decode(errors="ignore").strip()
        return output or None
    except Exception:
        return None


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
                output = subprocess.check_output(
                    "cat /proc/cpuinfo | grep 'model name' | head -1",
                    shell=True
                ).decode().strip()
                return output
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
                output = subprocess.check_output(
                    "cat /sys/class/dmi/id/product_uuid",
                    shell=True
                ).decode().strip()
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
                output = subprocess.check_output(
                    "cat /sys/class/dmi/id/bios_version",
                    shell=True
                ).decode().strip()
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
                output = subprocess.check_output(
                    "lsblk -d -o SERIAL | tail -1",
                    shell=True
                ).decode().strip()
                return output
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
                output = subprocess.check_output(
                    "lspci | grep VGA",
                    shell=True
                ).decode().strip()
                return output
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
                output = subprocess.check_output(
                    "free -m | awk '/^Mem:/{print $2}'",
                    shell=True
                ).decode().strip()
                return int(output)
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
                output = subprocess.check_output(
                    "powershell Get-Tpm",
                    shell=True
                ).decode()
                
                if "True" in output:
                    # Get endorsement key info
                    output = subprocess.check_output(
                        "powershell Get-TpmEndorsementKeyInfo",
                        shell=True
                    ).decode()
                    return output
            elif platform.system() == "Linux":
                # Check for TPM device
                if os.path.exists("/dev/tpm0"):
                    output = subprocess.check_output(
                        "tpm2_readpublic -c 0x81010001",
                        shell=True
                    ).decode()
                    return output
        except Exception:
            pass
        
        return "no_tpm"
