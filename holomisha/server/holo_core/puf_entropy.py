"""
PUF Entropy Sources — Hardware & Software Device Fingerprinting
===============================================================

Two entropy sources:
  1. SRAMEntropySource  — reads STM32 SRAM at 0x20000000 via ctypes.string_at
                          (production path; falls back on non-embedded hardware)
  2. SoftwarePUFSource  — hostname + MAC address → SHA-256 chain
                          (deterministic, per-device unique for dev/server use)

DeviceFingerprint.derive() — selects best available source, returns Decimal(50).

Pure stdlib. No numpy. No external deps.
"""
from __future__ import annotations

import ctypes
import hashlib
import math
import platform
import socket
import struct
import uuid
from decimal import Decimal, getcontext
from typing import Any, Dict, Optional, Tuple

getcontext().prec = 50

# ── Constants ──────────────────────────────────────────────────────────────────

_SRAM_BASE_ADDR: int = 0x20000000   # STM32 SRAM start (Cortex-M target)
_SRAM_SAMPLE_BYTES: int = 256       # bytes to read at startup
_SRAM_AVAILABLE: bool = False       # updated at import time (see below)


def _probe_sram() -> bool:
    """Detect if SRAM base address is readable (embedded / memory-mapped env).

    On desktop OSes (Windows/Linux/macOS) address 0x20000000 is not mapped —
    ctypes.string_at causes a hardware SEH exception that Python's `except Exception`
    cannot catch, crashing the process. Skip the probe entirely on non-embedded platforms.
    """
    import sys
    # Only attempt on bare-metal targets — never on desktop / CI hosts
    if sys.platform in ("win32", "linux", "darwin"):
        return False
    try:
        raw = ctypes.string_at(_SRAM_BASE_ADDR, 4)
        return any(b != 0 for b in raw)
    except Exception:
        return False


_SRAM_AVAILABLE = _probe_sram()


# ── SRAM PUF source ────────────────────────────────────────────────────────────

class SRAMEntropySource:
    """
    Physically Unclonable Function via SRAM startup noise.

    On Cortex-M targets (STM32H7 / nRF52840 / RP2040) the SRAM cells
    power-on in a device-specific metastable state before the startup
    code zeroes BSS.  ctypes.string_at(0x20000000, 256) reads that raw
    entropy before it is erased.

    On non-embedded platforms this raises RuntimeError; use SoftwarePUFSource.
    """

    def __init__(
        self,
        base_addr: int = _SRAM_BASE_ADDR,
        sample_bytes: int = _SRAM_SAMPLE_BYTES,
    ) -> None:
        self._base_addr = base_addr
        self._sample_bytes = sample_bytes
        if not _SRAM_AVAILABLE:
            raise RuntimeError(
                "SRAM PUF not available on this platform — use SoftwarePUFSource"
            )

    def read_raw(self) -> bytes:
        """Read raw SRAM entropy bytes."""
        try:
            return bytes(ctypes.string_at(self._base_addr, self._sample_bytes))
        except Exception as exc:
            raise RuntimeError(f"SRAM read failed at 0x{self._base_addr:08X}: {exc}") from exc

    def fingerprint(self) -> str:
        """SHA-256 hex fingerprint of SRAM entropy sample."""
        raw = self.read_raw()
        return hashlib.sha256(raw).hexdigest()

    def hamming_weight(self) -> int:
        """Number of 1-bits — measures entropy density."""
        raw = self.read_raw()
        return sum(bin(b).count("1") for b in raw)

    def entropy_bits(self) -> float:
        """
        Shannon entropy estimate over byte distribution of SRAM sample.
        Perfect entropy = log2(256) = 8.0 bits/byte.
        """
        raw = self.read_raw()
        counts: Dict[int, int] = {}
        for b in raw:
            counts[b] = counts.get(b, 0) + 1
        n = len(raw)
        ent = 0.0
        for c in counts.values():
            p = c / n
            ent -= p * math.log2(p)
        return ent

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source":        "SRAM_PUF",
            "base_addr":     f"0x{self._base_addr:08X}",
            "sample_bytes":  self._sample_bytes,
            "fingerprint":   self.fingerprint(),
            "hamming_weight": self.hamming_weight(),
            "entropy_bits":  round(self.entropy_bits(), 4),
        }


# ── Software PUF source ────────────────────────────────────────────────────────

class SoftwarePUFSource:
    """
    Deterministic per-device fingerprint via hostname + MAC address.

    Deterministic: same device → same fingerprint (across reboots).
    Unique: different MAC → different fingerprint (collision probability ≈ 2^-128).
    Not physically unclonable — but acceptable for dev/server environments.
    """

    def __init__(self, salt: str = "ABSOLUTE_AQOE_PUF_v1") -> None:
        self._salt = salt
        self._hostname = socket.gethostname()
        self._mac = uuid.getnode()   # 48-bit MAC (or random if unavailable)

    def _raw_material(self) -> bytes:
        """Concatenate entropy sources before hashing."""
        mac_bytes = struct.pack(">Q", self._mac)          # 8 bytes, big-endian
        hostname_bytes = self._hostname.encode("utf-8")
        salt_bytes = self._salt.encode("utf-8")
        platform_bytes = platform.node().encode("utf-8")
        return mac_bytes + hostname_bytes + salt_bytes + platform_bytes

    def fingerprint(self) -> str:
        """SHA-256 hex fingerprint — deterministic per device."""
        return hashlib.sha256(self._raw_material()).hexdigest()

    def double_hash(self) -> str:
        """SHA-256(SHA-256(material)) — extra collision resistance."""
        h1 = hashlib.sha256(self._raw_material()).digest()
        return hashlib.sha256(h1).hexdigest()

    def mac_address(self) -> str:
        """Human-readable MAC (colon notation)."""
        mac = self._mac
        parts = []
        for _ in range(6):
            parts.append(f"{mac & 0xFF:02x}")
            mac >>= 8
        return ":".join(reversed(parts))

    def is_random_mac(self) -> bool:
        """True if uuid.getnode() returned a random MAC (no real NIC found)."""
        return bool(self._mac >> 40 & 1)   # multicast bit = locally administered

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source":      "SOFTWARE_PUF",
            "hostname":    self._hostname,
            "mac_address": self.mac_address(),
            "is_random_mac": self.is_random_mac(),
            "fingerprint": self.fingerprint(),
            "salt":        self._salt,
        }


# ── Device Fingerprint facade ──────────────────────────────────────────────────

class DeviceFingerprint:
    """
    Unified device identity — picks best available entropy source.

    Priority: SRAMEntropySource (hardware) → SoftwarePUFSource (software)

    derive() → Decimal(50) in [0.0, 1.0]
    """

    def __init__(self, salt: str = "ABSOLUTE_AQOE_PUF_v1") -> None:
        self._salt = salt
        self._source_name: str = "unknown"
        self._fingerprint: Optional[str] = None

    def _get_fingerprint(self) -> Tuple[str, str]:
        """(fingerprint_hex, source_name)"""
        if _SRAM_AVAILABLE:
            try:
                src = SRAMEntropySource()
                return src.fingerprint(), "SRAM_PUF"
            except RuntimeError:
                pass
        src = SoftwarePUFSource(salt=self._salt)
        return src.fingerprint(), "SOFTWARE_PUF"

    def derive(self) -> Decimal:
        """
        Derive Decimal(50) device identity score in [0.0, 1.0].

        Maps first 16 hex chars of fingerprint to a normalised Decimal.
        Deterministic per device.
        """
        fp, src = self._get_fingerprint()
        self._fingerprint = fp
        self._source_name = src
        # Use first 64 bits of SHA-256 for stable numeric mapping
        value = int(fp[:16], 16)
        max_val = 0xFFFFFFFFFFFFFFFF
        return Decimal(str(value)) / Decimal(str(max_val))

    def fingerprint_hex(self) -> str:
        """Full SHA-256 fingerprint (64 hex chars)."""
        if self._fingerprint is None:
            self.derive()
        return self._fingerprint  # type: ignore[return-value]

    def proof_hash(self) -> str:
        """SHA-256 of fingerprint + salt — for audit trail embedding."""
        fp = self.fingerprint_hex()
        chain = f"{fp}|salt={self._salt}|source={self._source_name}"
        return hashlib.sha256(chain.encode()).hexdigest()

    def source_name(self) -> str:
        """'SRAM_PUF' or 'SOFTWARE_PUF'."""
        if self._fingerprint is None:
            self.derive()
        return self._source_name

    def to_dict(self) -> Dict[str, Any]:
        score = self.derive()
        return {
            "source":       self._source_name,
            "fingerprint":  self._fingerprint,
            "score":        float(score),
            "proof_hash":   self.proof_hash(),
            "sram_available": _SRAM_AVAILABLE,
            "complexity":   "O(1)",
        }


# ── Module helpers ─────────────────────────────────────────────────────────────

def get_device_fingerprint(salt: str = "ABSOLUTE_AQOE_PUF_v1") -> DeviceFingerprint:
    """Convenience factory."""
    return DeviceFingerprint(salt=salt)


def puf_available() -> bool:
    """True if hardware SRAM PUF is accessible."""
    return _SRAM_AVAILABLE
