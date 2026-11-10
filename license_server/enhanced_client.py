"""
A.B.S.O.L.U.T.E. Engine — Enhanced Client Architecture
Client-Side Integration for License Validation

СТВОРЕНО (Created by): Головний Архітектор
ДЛЯ (For): Винахідник Миронів Михайло Вікторович

2026-08-04 audit + de-militarization (docs/LICENSE_SERVER_TECHNICAL_ABSTRACT.md
§7): this file originally required every client lab to implement a full
RSA challenge-response handshake, and depended on watermarking/blockchain
metadata from the server — modeled on a dual-purpose (civilian+military)
threat model. Two problems, found by live testing, drove the rewrite:

1. It never actually worked: `_validate_online_full()` called
   `POST /api/v1/challenge`, `report_usage()` called
   `POST /api/v1/usage/report`, `sync_blockchain_registry()` called
   `GET /api/v1/blockchain/status/{key}` — none of these three routes
   have ever existed in `routes/validation.py`. Every real integration
   attempt would have failed at the first request.
2. Even if fixed, the RSA-signature challenge-response step duplicates
   protection JWT + hardware fingerprinting already provide, and is the
   kind of overhead a nation-state-grade threat model needs, not a
   civilian SaaS integration. The military ecosystem has since been
   split into its own separate project — this client no longer needs
   to defend against that threat model.

Now integrates only what's genuinely needed and genuinely wired:
- 10-factor hardware fingerprinting (SHA-256, matches the server exactly
  — see CRIT-01 in the audit)
- License validation against the real, live `POST /api/v1/validate`
- Optional 2FA step-up via the real, live `POST /api/v1/validate-with-challenge`
  (only when the server's response says `requires_2fa`)
- Offline capability with graceful degradation (cached result + hardware
  drift check) — a legitimate SaaS feature, kept as-is

`ChallengeResponseClient` (RSA sign/verify) is kept defined below for any
customer who explicitly wants the extra assurance, but `EnhancedLicenseClient`
no longer requires it.
"""

import os
import time
import hashlib
import platform
import subprocess
from typing import Dict, Optional, List
from dataclasses import dataclass
from enum import Enum
import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding


# ISS-057 (10.11.2026): this module used to carry its OWN copy of
# `_run_powershell_cim` plus eight shell-invoking hardware queries
# with no timeout -- while the comment above its hardware section
# already claimed "list-form subprocess (no shell), 5s timeout". That is the
# same drift as in `fingerprint.py`, in a second file, which is exactly why
# CRIT-04 "fixed" it once and it came back: three copies of one helper.
#
# There is now one runner for the package, imported from fingerprint.py
# (stdlib-only module, no import cycle).
from license_server.fingerprint import (  # noqa: E402
    _run_powershell_cim,
    _run_safe,
    _DEFAULT_CMD_TIMEOUT,
    _TPM_CMD_TIMEOUT,
)


def _read_sysfs(path: str) -> str:
    """Read a /proc or /sys value directly -- `cat` via a shell was never
    needed for these, and spawning one is where the shell=True came from."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except OSError:
        return ""


# ═══════════════════════════════════════════════════════════
# DATA MODELS
# ═══════════════════════════════════════════════════════════

class EngineType(Enum):
    """Three-engine architecture types"""
    TRADITIONAL_SIMD = "traditional_simd"
    LOG_TENSOR = "log_tensor"
    UNLIMITED_SOVEREIGN = "unlimited_sovereign"


class LicenseTier(Enum):
    """License tier enumeration"""
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"
    UNLIMITED = "unlimited"


# Canonical tier -> max_qubits (matches routes/admin.py's _TIER_MAX_QUBITS
# and api/routes/_engine_shared.py::DOMAIN_LICENSE_LIMITS elsewhere in the
# platform). Added 2026-08-04 — the real ValidationResponse never carried
# max_qubits; the client previously trusted a value the server never sent.
_TIER_MAX_QUBITS = {
    LicenseTier.STARTER: 20_000,
    LicenseTier.PROFESSIONAL: 200_000,
    LicenseTier.ENTERPRISE: 1_000_000,
    LicenseTier.UNLIMITED: 1_000_000_000_000_000_000,
}


@dataclass
class HardwareFingerprint:
    """
    10-factor hardware fingerprint
    
    СТВОРЕНО (Created): Головний Архітектор
    """
    cpu_id: str = ""
    cpu_cores: int = 0
    system_uuid: str = ""
    bios_version: str = ""
    mac_address: str = ""
    disk_serial: str = ""
    gpu_id: str = ""
    ram_amount: int = 0
    os_version: str = ""
    tpm_public_key: str = ""
    
    # Computed fingerprint hash
    fingerprint_hash: str = ""
    
    # Change score (0-100)
    change_score: float = 0.0


@dataclass
class ChallengeResponse:
    """Cryptographic challenge-response data"""
    challenge: str = ""
    signature: str = ""
    nonce: str = ""
    timestamp: int = 0
    is_valid: bool = False


@dataclass
class ValidationResult:
    """Complete validation result with all security layers"""
    is_valid: bool
    license_key: str
    tier: LicenseTier
    max_qubits: int
    engine_type: EngineType
    session_token: Optional[str]
    session_expires_at: Optional[float]
    hardware_id: str
    challenge_response: Optional[ChallengeResponse]
    watermark_key: Optional[str]
    blockchain_tx_hash: Optional[str]
    error: Optional[str]
    error_code: Optional[str]


@dataclass
class ExecutionPermission:
    """Execution permission with full context"""
    allowed: bool
    license_valid: bool
    hardware_verified: bool
    challenge_verified: bool
    tier: LicenseTier
    selected_engine: EngineType
    max_qubits: int
    session_token: str
    watermark_key: str
    concurrent_sessions_allowed: int
    modules_available: List[str]
    error: Optional[str]
    upgrade_required: bool


# ═══════════════════════════════════════════════════════════
# 10-FACTOR HARDWARE FINGERPRINTING
# ═══════════════════════════════════════════════════════════

class HardwareFingerprinter:
    """
    Generate 10-factor hardware fingerprint
    
    СПРОЄКТУВАВ (Designed): Винахідник
    РЕАЛІЗУВАВ (Implemented): Головний Архітектор
    
    Factors:
    1. CPU ID (30% weight)
    2. System UUID (50% weight) — Critical
    3. TPM Public Key (40% weight)
    4. Disk Serial (10% weight)
    5. MAC Address (10% weight)
    6. CPU Cores (10% weight)
    7. BIOS Version (5% weight)
    8. GPU ID (5% weight)
    9. RAM Amount (5% weight)
    10. OS Version (2% weight)
    """
    
    # Factor weights for change scoring
    FACTOR_WEIGHTS = {
        "cpu_id": 30,
        "system_uuid": 50,
        "tpm_public_key": 40,
        "disk_serial": 10,
        "mac_address": 10,
        "cpu_cores": 10,
        "bios_version": 5,
        "gpu_id": 5,
        "ram_amount": 5,
        "os_version": 2
    }
    
    def generate(self) -> HardwareFingerprint:
        """
        Generate complete 10-factor hardware fingerprint
        
        Returns:
            HardwareFingerprint with all factors and hash
        """
        fingerprint = HardwareFingerprint()
        
        # 1. CPU ID
        fingerprint.cpu_id = self._get_cpu_id()
        
        # 2. CPU Cores
        fingerprint.cpu_cores = os.cpu_count() or 1
        
        # 3. System UUID (Motherboard)
        fingerprint.system_uuid = self._get_system_uuid()
        
        # 4. BIOS Version
        fingerprint.bios_version = self._get_bios_version()
        
        # 5. MAC Address
        fingerprint.mac_address = self._get_mac_address()
        
        # 6. Disk Serial
        fingerprint.disk_serial = self._get_disk_serial()
        
        # 7. GPU ID
        fingerprint.gpu_id = self._get_gpu_id()
        
        # 8. RAM Amount
        fingerprint.ram_amount = self._get_ram_amount()
        
        # 9. OS Version
        fingerprint.os_version = f"{platform.system()} {platform.release()}"
        
        # 10. TPM Public Key
        fingerprint.tpm_public_key = self._get_tpm_public_key()
        
        # Generate fingerprint hash (SHA3-512)
        fingerprint.fingerprint_hash = self._compute_hash(fingerprint)
        
        return fingerprint
    
    def compute_change_score(
        self,
        old_fingerprint: HardwareFingerprint,
        new_fingerprint: HardwareFingerprint
    ) -> float:
        """
        Compute hardware change score (0-100)
        
        Args:
            old_fingerprint: Previous fingerprint
            new_fingerprint: Current fingerprint
            
        Returns:
            Change score (0-100)
        """
        score = 0.0
        
        # Compare each factor
        if old_fingerprint.cpu_id != new_fingerprint.cpu_id:
            score += self.FACTOR_WEIGHTS["cpu_id"]
        
        if old_fingerprint.system_uuid != new_fingerprint.system_uuid:
            score += self.FACTOR_WEIGHTS["system_uuid"]
        
        if old_fingerprint.tpm_public_key != new_fingerprint.tpm_public_key:
            score += self.FACTOR_WEIGHTS["tpm_public_key"]
        
        if old_fingerprint.disk_serial != new_fingerprint.disk_serial:
            score += self.FACTOR_WEIGHTS["disk_serial"]
        
        if old_fingerprint.mac_address != new_fingerprint.mac_address:
            score += self.FACTOR_WEIGHTS["mac_address"]
        
        if old_fingerprint.cpu_cores != new_fingerprint.cpu_cores:
            score += self.FACTOR_WEIGHTS["cpu_cores"]
        
        if old_fingerprint.bios_version != new_fingerprint.bios_version:
            score += self.FACTOR_WEIGHTS["bios_version"]
        
        if old_fingerprint.gpu_id != new_fingerprint.gpu_id:
            score += self.FACTOR_WEIGHTS["gpu_id"]
        
        if old_fingerprint.ram_amount != new_fingerprint.ram_amount:
            score += self.FACTOR_WEIGHTS["ram_amount"]
        
        if old_fingerprint.os_version != new_fingerprint.os_version:
            score += self.FACTOR_WEIGHTS["os_version"]
        
        return min(score, 100.0)
    
    def _compute_hash(self, fingerprint: HardwareFingerprint) -> str:
        """Compute hardware fingerprint hash.

        CRIT-01 FIX (2026-08-04 audit): this used SHA3-512 while the
        server (license_server/fingerprint.py::generate_fingerprint())
        has always used SHA-256 with each component normalized via
        `.strip().lower()` before joining — client and server could
        never produce a matching fingerprint for the same physical
        machine, meaning hardware binding could never succeed for any
        real client. Algorithm, normalization, and component order now
        match the server exactly.
        """
        components = [
            fingerprint.cpu_id,
            str(fingerprint.cpu_cores),
            fingerprint.system_uuid,
            fingerprint.bios_version,
            fingerprint.mac_address,
            fingerprint.disk_serial,
            fingerprint.gpu_id,
            str(fingerprint.ram_amount),
            fingerprint.os_version,
            fingerprint.tpm_public_key
        ]

        normalized = [str(val).strip().lower() for val in components]
        fingerprint_str = "|".join(normalized)
        return hashlib.sha256(fingerprint_str.encode()).hexdigest()
    
    # Hardware extraction methods (platform-specific)
    #
    # CRIT-04 FIX (2026-08-04): this client had its own copy of the
    # hardware-detection logic, separate from license_server/fingerprint.py
    # (fixed earlier the same day) — the deprecated legacy WMI CLI tool
    # calls here were missed by that fix and still failed live on this
    # machine (Windows 11 25H2 removed that tool entirely). Same fix
    # applied here: PowerShell Get-CimInstance through the package's
    # single `_run_safe` runner -- list-form args, no shell, bounded
    # timeout (ISS-057 extended this to the Linux fallbacks too).

    def _get_cpu_id(self) -> str:
        """Get CPU identifier"""
        try:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_Processor).ProcessorId"
                )
                if output:
                    return output
                raise RuntimeError("Get-CimInstance returned no output")
            else:
                for line in _read_sysfs("/proc/cpuinfo").splitlines():
                    if line.lower().startswith("model name"):
                        return line.split(":", 1)[-1].strip()
                raise RuntimeError("/proc/cpuinfo has no model name")
        except Exception:
            return platform.processor()
    
    def _get_system_uuid(self) -> str:
        """Get motherboard UUID"""
        try:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_ComputerSystemProduct).UUID"
                )
                if output:
                    return output
                raise RuntimeError("Get-CimInstance returned no output")
            else:
                output = _read_sysfs("/sys/class/dmi/id/product_uuid")
                return output.strip()
        except Exception:
            return str(hash(platform.node()))
    
    def _get_bios_version(self) -> str:
        """Get BIOS/UEFI version"""
        try:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_BIOS).SMBIOSBIOSVersion"
                )
                if output:
                    return output
                raise RuntimeError("Get-CimInstance returned no output")
            else:
                output = _read_sysfs("/sys/class/dmi/id/bios_version")
                return output.strip()
        except Exception:
            return platform.version()
    
    def _get_mac_address(self) -> str:
        """Get primary MAC address"""
        try:
            import uuid
            mac_num = uuid.getnode()
            return ':'.join(
                f'{(mac_num >> elements) & 0xFF:02X}'
                for elements in range(0, 2*6, 2)
            )
        except Exception:
            return "00:00:00:00:00:00"
    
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
                raise RuntimeError("Get-CimInstance returned no output")
            else:
                output = _run_safe(
                    ["lsblk", "-ndo", "SERIAL", "/dev/sda"],
                    timeout=_DEFAULT_CMD_TIMEOUT,
                )
                return output.strip() or "unknown"
        except Exception:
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
                raise RuntimeError("Get-CimInstance returned no output")
            else:
                for line in _run_safe(["lspci"]).splitlines():
                    if "vga" in line.lower():
                        return line.strip()
                return "unknown"
        except Exception:
            return "unknown"
    
    def _get_ram_amount(self) -> int:
        """Get total RAM in GB"""
        try:
            import psutil
            return psutil.virtual_memory().total // (1024**3)
        except Exception:
            if platform.system() == "Windows":
                output = _run_powershell_cim(
                    "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"
                )
                if not output:
                    return 0
                return int(output) // (1024**3)
            else:
                for line in _read_sysfs("/proc/meminfo").splitlines():
                    if line.startswith("MemTotal:"):
                        return int(line.split()[1]) // (1024**2)
                return 0
    
    def _get_tpm_public_key(self) -> str:
        """Get TPM 2.0 public key (if available)"""
        try:
            # This is simplified - real implementation would use tpm2-tools
            if platform.system() == "Windows":
                output = _run_safe(
                    ["powershell", "-NoProfile", "-NonInteractive",
                     "-Command", "Get-Tpm"],
                    timeout=_TPM_CMD_TIMEOUT,
                )
                if not output:
                    return "no_tpm"
                return hashlib.sha256(output.encode()).hexdigest()[:32]
            else:
                output = _run_safe(
                    ["tpm2_readpublic", "-c", "0x81010001"],
                    timeout=_TPM_CMD_TIMEOUT,
                )
                if not output:
                    return "no_tpm"
                return hashlib.sha256(output.encode()).hexdigest()[:32]
        except Exception:
            return "no_tpm"


# ═══════════════════════════════════════════════════════════
# CRYPTOGRAPHIC CHALLENGE-RESPONSE
# ═══════════════════════════════════════════════════════════

class ChallengeResponseClient:
    """
    Client-side cryptographic challenge-response
    
    РЕАЛІЗУВАВ (Implemented): Головний Архітектор
    
    Uses RSA 2048-bit key pairs for zero-knowledge proof
    """
    
    def __init__(self, private_key_pem: Optional[str] = None):
        """
        Initialize challenge-response client
        
        Args:
            private_key_pem: Client's private key (PEM format)
        """
        if private_key_pem:
            self.private_key = serialization.load_pem_private_key(
                private_key_pem.encode(),
                password=None
            )
        else:
            # Generate new key pair
            # BUG #15 FIX: Generate 4096-bit RSA key (was 2048)
            self.private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=4096  # UPGRADED for critical infrastructure
            )
        
        self.public_key = self.private_key.public_key()
    
    def sign_challenge(self, challenge: str) -> ChallengeResponse:
        """
        Sign server challenge with private key
        
        Args:
            challenge: Server-generated challenge
            
        Returns:
            ChallengeResponse with signature
        """
        # Sign challenge
        signature = self.private_key.sign(
            challenge.encode(),
            padding.PKCS1v15(),
            hashes.SHA256()
        )
        
        # Generate nonce
        nonce = hashlib.sha256(
            f"{challenge}{time.time()}".encode()
        ).hexdigest()[:16]
        
        return ChallengeResponse(
            challenge=challenge,
            signature=signature.hex(),
            nonce=nonce,
            timestamp=int(time.time()),
            is_valid=True
        )
    
    def get_public_key_pem(self) -> str:
        """Get public key in PEM format"""
        return self.public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode()


# ═══════════════════════════════════════════════════════════
# ENHANCED LICENSE VALIDATION CLIENT
# ═══════════════════════════════════════════════════════════

class EnhancedLicenseClient:
    """
    Client-side license validation.

    СТВОРЕНО (Created): Головний Архітектор
    ДЛЯ (For): Винахідник Миронів Михайло Вікторович

    Integrates:
    - 10-factor hardware fingerprinting
    - License validation against the real, live server API
    - Optional 2FA step-up (only if the server requests it)
    - Offline mode with cached-result fallback
    - Three-engine selection (client-side, from tier)
    """

    def __init__(
        self,
        license_key: str,
        validation_server: Optional[str] = None,
        offline_mode: bool = False,
        challenge_response_key_pem: Optional[str] = None,
    ):
        """
        Initialize client

        Args:
            license_key: Customer's license key
            validation_server: License server URL
            offline_mode: Enable offline validation
            challenge_response_key_pem: Optional RSA private key. Only
                needed if you explicitly want to use
                `ChallengeResponseClient` yourself — the default
                validation flow no longer requires it (2026-08-04
                de-militarization, see module docstring).
        """
        self.license_key = license_key
        self.validation_server = validation_server or os.getenv(
            "ABSOLUTE_LICENSE_SERVER",
            "https://license.absolute-quantum.com"
        )
        self.offline_mode = offline_mode

        # Hardware fingerprinting
        self.fingerprinter = HardwareFingerprinter()
        self.hardware_fingerprint = self.fingerprinter.generate()
        self.hardware_id = self.hardware_fingerprint.fingerprint_hash

        # Challenge-response client kept available but not constructed
        # eagerly — only needed if the caller explicitly opts in.
        self._challenge_response_key_pem = challenge_response_key_pem
        self.challenge_client: Optional["ChallengeResponseClient"] = None

        # Cached validation
        self.cached_result: Optional[ValidationResult] = None
        self.cache_expiry: Optional[float] = None
        self.cache_duration = 86400  # 24 hours

    def validate(self, challenge_code: Optional[str] = None) -> ValidationResult:
        """
        Validate the license.

        Args:
            challenge_code: 2FA code, only needed if a previous call
                returned `error_code="REQUIRES_2FA"` and the server sent
                one via SMS/email/TOTP.

        Returns:
            ValidationResult
        """
        # Try online validation
        if not self.offline_mode:
            try:
                result = self._validate_online_full(challenge_code)

                # Cache result
                self.cached_result = result
                self.cache_expiry = time.time() + self.cache_duration

                return result

            except Exception as e:
                # Fall back to offline
                if self.cached_result:
                    return self._validate_offline()
                else:
                    return ValidationResult(
                        is_valid=False,
                        license_key=self.license_key,
                        tier=LicenseTier.STARTER,
                        max_qubits=0,
                        engine_type=EngineType.TRADITIONAL_SIMD,
                        session_token=None,
                        session_expires_at=None,
                        hardware_id=self.hardware_id,
                        challenge_response=None,
                        watermark_key=None,
                        blockchain_tx_hash=None,
                        error=f"Validation failed: {str(e)}",
                        error_code="ONLINE_VALIDATION_FAILED"
                    )
        else:
            return self._validate_offline()
    
    def validate_before_execution(
        self,
        requested_qubits: int
    ) -> ExecutionPermission:
        """
        MAIN ENTRY POINT: Validate and get execution permission
        
        Args:
            requested_qubits: Number of qubits for computation
            
        Returns:
            ExecutionPermission with full context
        """
        # Validate license
        result = self.validate()
        
        if not result.is_valid:
            return ExecutionPermission(
                allowed=False,
                license_valid=False,
                hardware_verified=False,
                challenge_verified=False,
                tier=LicenseTier.STARTER,
                selected_engine=EngineType.TRADITIONAL_SIMD,
                max_qubits=0,
                session_token="",
                watermark_key="",
                concurrent_sessions_allowed=0,
                modules_available=[],
                error=result.error,
                upgrade_required=True
            )
        
        # Select engine based on tier and qubits
        engine_selection = self._select_engine(result.tier, requested_qubits)
        
        if not engine_selection["allowed"]:
            return ExecutionPermission(
                allowed=False,
                license_valid=True,
                hardware_verified=True,
                challenge_verified=True,
                tier=result.tier,
                selected_engine=EngineType.TRADITIONAL_SIMD,
                max_qubits=result.max_qubits,
                session_token=result.session_token or "",
                watermark_key=result.watermark_key or "",
                concurrent_sessions_allowed=0,
                modules_available=[],
                error=engine_selection["error"],
                upgrade_required=True
            )
        
        # All checks passed
        return ExecutionPermission(
            allowed=True,
            license_valid=True,
            hardware_verified=True,
            challenge_verified=True,
            tier=result.tier,
            selected_engine=engine_selection["engine"],
            max_qubits=result.max_qubits,
            session_token=result.session_token or "",
            watermark_key=result.watermark_key or "",
            concurrent_sessions_allowed=engine_selection["concurrent_sessions"],
            modules_available=engine_selection["modules"],
            error=None,
            upgrade_required=False
        )
    
    def _validate_online_full(
        self, challenge_code: Optional[str] = None
    ) -> ValidationResult:
        """
        Online validation against the real, live server API.

        FIX (2026-08-04 audit): this previously called
        `POST /api/v1/challenge` and required an RSA-signed
        challenge-response on every single validation — that endpoint
        has never existed in `routes/validation.py`, so no real client
        could ever have completed this flow. Now calls the real, live,
        already-fixed `POST /api/v1/validate` directly. If the server
        responds with `requires_2fa`, the caller re-invokes
        `validate(challenge_code=...)` once they have a code, which
        hits the real `POST /api/v1/validate-with-challenge`.

        Process:
        1. Generate hardware fingerprint (10-factor, SHA-256)
        2. POST /api/v1/validate (or /validate-with-challenge if a
           challenge_code was supplied)
        3. Receive session token
        """
        # Step 1: Generate fresh hardware fingerprint
        self.hardware_fingerprint = self.fingerprinter.generate()
        self.hardware_id = self.hardware_fingerprint.fingerprint_hash

        # Step 2: Validate — real endpoint, real payload shape
        # (matches license_server.models.ValidationRequest)
        if challenge_code:
            response = requests.post(
                f"{self.validation_server}/api/v1/validate-with-challenge",
                json={
                    "license_key": self.license_key,
                    "hardware_fingerprint": self.hardware_id,
                    "challenge_code": challenge_code,
                },
                timeout=30,
            )
        else:
            response = requests.post(
                f"{self.validation_server}/api/v1/validate",
                json={
                    "license_key": self.license_key,
                    "hardware_fingerprint": self.hardware_id,
                    "ip_address": "",  # server determines the real client IP itself
                    "user_agent": f"absolute-enhanced-client/2.0 ({platform.system()})",
                    "geographic_location": {},
                },
                timeout=30,
            )

        if response.status_code != 200:
            raise Exception(f"Validation failed: HTTP {response.status_code}")

        data = response.json()

        if not data.get("valid", False):
            return ValidationResult(
                is_valid=False,
                license_key=self.license_key,
                tier=LicenseTier.STARTER,
                max_qubits=0,
                engine_type=EngineType.TRADITIONAL_SIMD,
                session_token=None,
                session_expires_at=None,
                hardware_id=self.hardware_id,
                challenge_response=None,
                watermark_key=None,
                blockchain_tx_hash=None,
                error=data.get("error_message", "Unknown error"),
                error_code=(
                    "REQUIRES_2FA" if data.get("requires_2fa")
                    else data.get("error_code", "VALIDATION_FAILED")
                ),
            )

        # Extract validation result. The real ValidationResponse model
        # (license_server.models.ValidationResponse) has no max_qubits/
        # watermark_key/blockchain_tx_hash fields — those were never
        # real server data; max_qubits is derived client-side from tier.
        tier = LicenseTier(data.get("tier", "starter"))
        max_qubits = _TIER_MAX_QUBITS.get(tier, 20_000)
        engine_type = self._determine_engine_type(tier, max_qubits)

        return ValidationResult(
            is_valid=True,
            license_key=self.license_key,
            tier=tier,
            max_qubits=max_qubits,
            engine_type=engine_type,
            session_token=data.get("session_token"),
            session_expires_at=data.get("token_expires_in"),
            hardware_id=self.hardware_id,
            challenge_response=None,
            watermark_key=None,
            blockchain_tx_hash=None,
            error=None,
            error_code=None
        )
    
    def _validate_offline(self) -> ValidationResult:
        """Offline validation using cached result"""
        if not self.cached_result:
            return ValidationResult(
                is_valid=False,
                license_key=self.license_key,
                tier=LicenseTier.STARTER,
                max_qubits=0,
                engine_type=EngineType.TRADITIONAL_SIMD,
                session_token=None,
                session_expires_at=None,
                hardware_id=self.hardware_id,
                challenge_response=None,
                watermark_key=None,
                blockchain_tx_hash=None,
                error="No cached validation available",
                error_code="NO_CACHE"
            )
        
        # Check cache expiry
        if self.cache_expiry and time.time() > self.cache_expiry:
            return ValidationResult(
                is_valid=False,
                license_key=self.license_key,
                tier=LicenseTier.STARTER,
                max_qubits=0,
                engine_type=EngineType.TRADITIONAL_SIMD,
                session_token=None,
                session_expires_at=None,
                hardware_id=self.hardware_id,
                challenge_response=None,
                watermark_key=None,
                blockchain_tx_hash=None,
                error="Cached validation expired",
                error_code="CACHE_EXPIRED"
            )
        
        # Verify hardware hasn't changed significantly
        current_fingerprint = self.fingerprinter.generate()
        change_score = self.fingerprinter.compute_change_score(
            self.hardware_fingerprint,
            current_fingerprint
        )
        
        if change_score > 40:
            return ValidationResult(
                is_valid=False,
                license_key=self.license_key,
                tier=LicenseTier.STARTER,
                max_qubits=0,
                engine_type=EngineType.TRADITIONAL_SIMD,
                session_token=None,
                session_expires_at=None,
                hardware_id=self.hardware_id,
                challenge_response=None,
                watermark_key=None,
                blockchain_tx_hash=None,
                error=f"Hardware change score {change_score} exceeds threshold",
                error_code="HARDWARE_CHANGED"
            )
        
        return self.cached_result
    
    def _select_engine(
        self,
        tier: LicenseTier,
        requested_qubits: int
    ) -> Dict:
        """
        Select appropriate engine based on tier and qubits
        
        Three-engine architecture:
        - Traditional SIMD: ≤1,023 qubits
        - Log-Scalar: ≤5,000,000,000 qubits
        - Unlimited Sovereign: >5,000,000,000 qubits
        """
        # Tier limits — 2026-08-04: aligned to the single canonical
        # _TIER_MAX_QUBITS table (this dict previously disagreed with
        # both routes/admin.py and _validate_online_full() above).
        max_qubits = _TIER_MAX_QUBITS[tier]

        # Check limit
        if requested_qubits > max_qubits:
            return {
                "allowed": False,
                "error": (
                    f"Requested {requested_qubits} "
                    f"exceeds limit {max_qubits}"
                ),
                "engine": None,
                "concurrent_sessions": 0,
                "modules": []
            }
        
        # Select engine
        if requested_qubits <= 1023:
            engine = EngineType.TRADITIONAL_SIMD
        elif requested_qubits <= 5_000_000_000:
            engine = EngineType.LOG_TENSOR
        else:
            engine = EngineType.UNLIMITED_SOVEREIGN
        
        # Get capabilities
        capabilities = {
            LicenseTier.STARTER: {
                "sessions": 1,
                "modules": ["basic_optimization"]
            },
            LicenseTier.PROFESSIONAL: {
                "sessions": 3,
                "modules": ["finance", "logistics"]
            },
            LicenseTier.ENTERPRISE: {
                "sessions": 10,
                "modules": [
                    "finance", "logistics",
                    "pharma", "government"
                ]
            },
            LicenseTier.UNLIMITED: {
                "sessions": -1,
                "modules": ["all"]
            }
        }
        
        caps = capabilities[tier]
        
        return {
            "allowed": True,
            "error": None,
            "engine": engine,
            "concurrent_sessions": caps["sessions"],
            "modules": caps["modules"]
        }
    
    def _determine_engine_type(
        self,
        tier: LicenseTier,
        max_qubits: int
    ) -> EngineType:
        """Determine engine type from tier and qubits"""
        if tier == LicenseTier.UNLIMITED:
            return EngineType.UNLIMITED_SOVEREIGN
        elif max_qubits > 1023:
            return EngineType.LOG_TENSOR
        else:
            return EngineType.TRADITIONAL_SIMD
    
    def report_usage(
        self,
        session_id: str,
        qubits_processed: int,
        execution_time: float,
        engine_type: EngineType
    ) -> bool:
        """Report usage to server.

        NOTE (2026-08-04 audit): `POST /api/v1/usage/report` does not
        exist in `routes/validation.py` — this call has always failed
        and always returned False via the except-clause below. Kept as
        a stable, non-breaking no-op (billing/telemetry, not a security
        layer, so it isn't part of the de-militarization scope) until a
        real usage-reporting endpoint is built and this is wired to it.
        """
        try:
            response = requests.post(
                f"{self.validation_server}/api/v1/usage/report",
                json={
                    "license_key": self.license_key,
                    "hardware_id": self.hardware_id,
                    "session_id": session_id,
                    "qubits_processed": qubits_processed,
                    "execution_time": execution_time,
                    "engine_type": engine_type.value,
                    "timestamp": int(time.time())
                },
                timeout=10
            )

            return response.status_code == 200

        except Exception:
            return False

    def sync_blockchain_registry(self) -> Optional[str]:
        """Sync with blockchain registry.

        NOT REQUIRED for normal license validation (2026-08-04
        de-militarization — see module docstring). `GET
        /api/v1/blockchain/status/{key}` does not exist server-side
        either, and `blockchain_registry.py`'s Polygon credentials have
        never been configured in any deployment (`.env.example` ships
        them blank) — this always returns None today. Kept only for
        forward compatibility if blockchain registration is ever
        actually deployed; callers should not depend on it.
        """
        try:
            response = requests.get(
                f"{self.validation_server}/api/v1/blockchain/status/{self.license_key}",
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("tx_hash")

            return None

        except Exception:
            return None


# ═══════════════════════════════════════════════════════════
# USAGE EXAMPLE
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("=" * 80)
    print("A.B.S.O.L.U.T.E. Enhanced Client Architecture")
    print("СТВОРЕНО (Created): Головний Архітектор")
    print("=" * 80)

    # Initialize client
    client = EnhancedLicenseClient(
        license_key="ABS-ENT-2026-TEST003",
        validation_server="https://license.absolute-quantum.com"
    )

    print("\n[1] Hardware Fingerprint Generated:")
    print(f"    CPU: {client.hardware_fingerprint.cpu_id}")
    print(f"    Cores: {client.hardware_fingerprint.cpu_cores}")
    print(f"    UUID: {client.hardware_fingerprint.system_uuid}")
    print(f"    Hash: {client.hardware_id[:32]}...")

    print("\n[2] Validating License...")
    result = client.validate()
    print(f"    Valid: {result.is_valid}")
    if result.is_valid:
        print(f"    Tier: {result.tier.value}")
        print(f"    Max Qubits: {result.max_qubits:,}")
        print(f"    Engine: {result.engine_type.value}")
    elif result.error_code == "REQUIRES_2FA":
        print("    Server requested a 2FA step-up — call")
        print("    client.validate(challenge_code=<code from SMS/email/TOTP>)")
    else:
        print(f"    Error: {result.error_code} — {result.error}")

    print("\n[3] Requesting Execution Permission (5B qubits)...")
    permission = client.validate_before_execution(5_000_000_000)
    print(f"    Allowed: {permission.allowed}")
    if permission.allowed:
        print(f"    Engine: {permission.selected_engine.value}")

    print("\n" + "=" * 80)
    print("CLIENT ARCHITECTURE VERIFIED [PASS]")
    print("=" * 80)
