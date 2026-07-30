"""
Hardware Attestation — bind license/session to a specific machine fingerprint.

Generates a hardware fingerprint from:
    - CPU info (platform/processor)
    - Machine UUID (uuid.getnode MAC-based, or /etc/machine-id on Linux)
    - Python version
    - Hostname

The fingerprint is HMAC-SHA256(secret, canonical_hw_string).
Licenses bound to a fingerprint are rejected on different hardware.

Security properties:
    - Prevents license copying to different machines
    - Detects VM migration / hardware replacement
    - Not spoofable without the HMAC secret key
    - Works offline (no network required)

Usage:
    attestor = HardwareAttestor.from_env()
    fp = attestor.get_fingerprint()
    # Bind to license:
    bound_sig = attestor.bind_license(license_key="AQOE-XXX-YYY")
    # Verify on next startup:
    valid = attestor.verify_license_binding("AQOE-XXX-YYY", bound_sig)
"""

import hashlib
import hmac
import json
import os
import platform
import secrets
import socket
import uuid
import logging
from typing import Optional

logger = logging.getLogger(__name__)

_ENV_KEY_VAR = "HARDWARE_ATTESTATION_KEY"


class HardwareAttestationError(Exception):
    """Raised when hardware attestation fails (wrong machine or tampered binding)."""
    pass


class HardwareAttestor:
    """Binds cryptographic material to specific hardware."""

    def __init__(self, secret_key: bytes) -> None:
        if len(secret_key) < 16:
            raise ValueError("secret_key must be at least 16 bytes")
        self._key = secret_key
        self._cached_fp: Optional[str] = None

    @classmethod
    def from_env(cls) -> "HardwareAttestor":
        """Build from HARDWARE_ATTESTATION_KEY env var (hex-encoded)."""
        raw = os.environ.get(_ENV_KEY_VAR, "")
        if raw:
            try:
                key = bytes.fromhex(raw)
                if len(key) >= 16:
                    return cls(key)
            except ValueError:
                pass
        logger.warning(
            "HARDWARE_ATTESTATION_KEY not set — using ephemeral key. "
            "Hardware bindings will not persist across restarts."
        )
        return cls(secrets.token_bytes(32))

    @classmethod
    def generate_key(cls) -> str:
        """Generate a production-grade attestation key (hex, 32 bytes)."""
        return secrets.token_bytes(32).hex()

    def _collect_hw_info(self) -> dict:
        """Collect hardware identifiers."""
        hw = {
            "machine": platform.machine(),
            "processor": platform.processor(),
            "system": platform.system(),
            "python_version": platform.python_version(),
        }
        try:
            hw["hostname"] = socket.gethostname()
        except Exception:
            hw["hostname"] = "unknown"
        try:
            hw["mac_node"] = format(uuid.getnode(), "x")
        except Exception:
            hw["mac_node"] = "unknown"
        # Linux: machine-id
        for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            if os.path.exists(path):
                try:
                    with open(path) as f:
                        hw["machine_id"] = f.read().strip()
                    break
                except Exception:
                    pass
        return hw

    def get_fingerprint(self, force_refresh: bool = False) -> str:
        """
        Compute deterministic hardware fingerprint (hex string).
        Result is cached after first call.
        """
        if self._cached_fp is not None and not force_refresh:
            return self._cached_fp

        hw = self._collect_hw_info()
        canonical = json.dumps(hw, sort_keys=True, separators=(",", ":"))
        fp = hmac.new(self._key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
        self._cached_fp = fp
        return fp

    def get_hw_info(self) -> dict:
        """Return raw hardware info dict (no HMAC)."""
        return self._collect_hw_info()

    def bind_license(self, license_key: str) -> str:
        """
        Create a hardware-bound signature for a license key.
        The signature encodes: HMAC(secret, fingerprint + license_key)

        Store this alongside the license. Verify on startup.
        """
        fp = self.get_fingerprint()
        payload = f"{fp}:{license_key}".encode("utf-8")
        return hmac.new(self._key, payload, hashlib.sha256).hexdigest()

    def verify_license_binding(
        self,
        license_key: str,
        binding_signature: str,
        raise_on_fail: bool = False,
    ) -> bool:
        """
        Verify that license_key was bound to THIS hardware.

        Returns False (or raises HardwareAttestationError) if:
        - Hardware has changed since binding
        - Signature was tampered
        - License was copied from another machine
        """
        expected = self.bind_license(license_key)
        valid = hmac.compare_digest(expected, binding_signature)
        if not valid:
            msg = (
                f"Hardware attestation failed for license {license_key!r}. "
                "License may have been copied from another machine."
            )
            logger.error(msg)
            if raise_on_fail:
                raise HardwareAttestationError(msg)
        return valid

    def status(self) -> dict:
        """Return attestation status for health checks."""
        hw = self._collect_hw_info()
        fp = self.get_fingerprint()
        return {
            "fingerprint": fp[:16] + "...",  # truncated for logging safety
            "hardware": {
                "system": hw.get("system"),
                "machine": hw.get("machine"),
                "hostname": hw.get("hostname"),
                "has_machine_id": "machine_id" in hw,
            },
            "key_source": "env" if os.environ.get(_ENV_KEY_VAR) else "ephemeral",
        }
