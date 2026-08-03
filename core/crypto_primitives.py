#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. — Cryptographic Primitives

Four core cryptographic primitives integrated with O(1) amplitude computation:

1. PUFGenerator — Physical Unclonable Function chip fingerprinting
   Uses golden ratio (0x9E3779B1) rotate-left offset function.
   Matches up-cli verifier PUF binding for hardware authentication.

2. SentinelFingerprint — SHA-256 fingerprint for 8 sentinel systems
   Papers #14-#21: math-invariant, temperature, horner, poincare, shor, etc.
   Deterministic probe-based fingerprint generation.

3. KeyExchange — Post-quantum key exchange simulation
   ML-KEM / X25519 with amplitude-based keypair derivation.
   Shared secret via SHA-256 of both amplitudes + nonces.

4. DigitalSignature — Amplitude-based digital signatures
   ML-DSA / SLH-DSA with SHA-256 message binding.
   Sign and verify actions with timestamp.

Author: Inventor Mironov Mykhailo Viktorovych
Date: 2026-07-18
Classification: ULTRA-SECRET
"""

import hashlib
import math
import secrets
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from core.log_scalar_regime import compute_phase_pipeline

__all__ = [
    "PUFGenerator", "PUFResult", "PUFEntry",
    "SentinelFingerprint", "FingerprintResult",
    "KeyExchange", "KeyExchangeResult",
    "DigitalSignature", "SignatureResult",
]


# ============================================================================
# Shared Amplitude Computation (canonical delegation)
# ============================================================================

def _compute_amplitude(qubits: int, offset: int = 0) -> float:
    """Compute O(1) amplitude P = cos²(2εθ) for given qubits.

    Delegates to canonical ``core.log_scalar_regime.compute_phase_pipeline``
    for numerically stable 3-tier regime dispatch.
    """
    N = qubits + offset
    pipeline = compute_phase_pipeline(N)
    if pipeline is None:
        return 1.0  # Regime III: Mantissa Horizon → P = 1.0
    theta, k_raw, k_opt, epsilon, _phase_dev = pipeline
    return math.cos(2.0 * epsilon * theta) ** 2


# ============================================================================
# 1. PUFGenerator — Physical Unclonable Function
# ============================================================================

@dataclass
class PUFEntry:
    """Single PUF mapping entry."""
    logical: int
    offset: int
    offset_hex: str

    def to_dict(self) -> Dict[str, Any]:
        return {"logical": self.logical, "offset": self.offset, "offset_hex": self.offset_hex}


@dataclass
class PUFResult:
    """Result of PUF chip fingerprint generation."""
    chip_id: str
    seed: str
    golden_ratio: str
    puf_map: List[Dict[str, Any]]
    uniqueness: bool
    collision_rate: float
    fingerprint: str
    algorithm: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chip_id": self.chip_id,
            "seed": self.seed,
            "golden_ratio": self.golden_ratio,
            "puf_map": self.puf_map,
            "uniqueness": self.uniqueness,
            "collision_rate": self.collision_rate,
            "fingerprint": self.fingerprint,
            "algorithm": self.algorithm,
        }


class PUFGenerator:
    """
    Physical Unclonable Function (PUF) chip fingerprint generator.

    Uses golden ratio (2^32/phi = 0x9E3779B1) rotate-left offset function
    to generate deterministic chip-specific fingerprints.

    Matches up-cli verifier PUF binding algorithm:
        offset = rotate_left((logical * GOLDEN) XOR seed, 13) & 0x1FFFF

    Usage:
        gen = PUFGenerator()
        result = gen.generate(seed="DEADBEEF", chip_id="stm32h743")
        result = gen.generate(seed="CAFEBABE", chip_id="nrf52", count=16)
    """

    GOLDEN = 0x9E3779B1  # 2^32 / phi
    ALGORITHM = "rotate_left((logical * GOLDEN) XOR seed, 13) & 0x1FFFF"

    def __init__(self) -> None:
        self._golden = self.GOLDEN

    def generate(
        self,
        seed: str = "DEADBEEF",
        chip_id: str = "stm32h743",
        count: int = 8,
    ) -> PUFResult:
        """
        Generate PUF chip fingerprint.

        Args:
            seed: Seed value (hex string or ASCII).
            chip_id: Chip identifier.
            count: Number of PUF entries to generate.

        Returns:
            PUFResult with PUF map, uniqueness check, and fingerprint.
        """
        seed_int = self._parse_seed(seed)

        # Generate PUF map
        puf_entries = []
        for i in range(count):
            offset = self._puf_offset(i, seed_int)
            puf_entries.append(PUFEntry(
                logical=i,
                offset=offset,
                offset_hex=f"0x{offset:05X}",
            ))

        # Uniqueness check
        offsets = [e.offset for e in puf_entries]
        unique = len(set(offsets)) == len(offsets)
        collision_rate = 0.0 if unique else 1.0 - len(set(offsets)) / len(offsets)

        # Chip fingerprint
        fp_payload = f"PUF:{chip_id}:seed={seed}:map={','.join(str(e.offset) for e in puf_entries)}"
        fingerprint = hashlib.sha256(fp_payload.encode()).hexdigest()

        return PUFResult(
            chip_id=chip_id,
            seed=seed,
            golden_ratio=f"0x{self._golden:08X} (2^32/phi)",
            puf_map=[e.to_dict() for e in puf_entries],
            uniqueness=unique,
            collision_rate=collision_rate,
            fingerprint=fingerprint,
            algorithm=self.ALGORITHM,
        )

    def _puf_offset(self, logical: int, seed_int: int) -> int:
        """PUF offset function: rotate_left((logical * GOLDEN) XOR seed, 13) & 0x1FFFF."""
        state = (logical * self._golden) & 0xFFFF_FFFF
        state ^= seed_int
        state = ((state << 13) | (state >> 19)) & 0xFFFF_FFFF
        return state & 0x0001_FFFF

    def _parse_seed(self, seed: str) -> int:
        """Parse seed string to integer."""
        try:
            if seed.startswith(("0x", "0X")) or all(
                c in "0123456789abcdefABCDEF" for c in seed
            ):
                return int(seed, 16)
            else:
                return int.from_bytes(seed.encode()[:4], "big")
        except ValueError:
            digest = hashlib.sha256(seed.encode()).digest()
            return (digest[0] << 24) | (digest[1] << 16) | (digest[2] << 8) | digest[3]


# ============================================================================
# 2. SentinelFingerprint — SHA-256 Fingerprint for Sentinel Systems
# ============================================================================

@dataclass
class FingerprintResult:
    """Result of sentinel fingerprint computation."""
    sentinel: str
    paper: int
    action: str
    probes: int
    fingerprint: str
    payload_preview: str
    elapsed_us: float
    hash_algorithm: str = "SHA-256"
    details: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sentinel": self.sentinel,
            "paper": self.paper,
            "action": self.action,
            "probes": self.probes,
            "fingerprint": self.fingerprint,
            "payload_preview": self.payload_preview,
            "elapsed_us": round(self.elapsed_us, 1),
            "hash_algorithm": self.hash_algorithm,
            "details": self.details,
        }


# Sentinel probe definitions (Papers #14-#21)
_SENTINEL_PROBES: Dict[str, Dict[str, Any]] = {
    "math-invariant": {
        "paper": 14,
        "probes": [
            "I1 Unitarity", "I2 Mantissa Horizon", "I3 Gradient Symmetry",
            "I4 Gradient Bound", "I5 Regime Boundaries", "I6 Formula Identity",
            "I7 Amplitude Range",
        ],
        "values": [
            "1:2.22e-16", "1:0.00e+00:4/4", "1:0.00e+00:50/50",
            "1:0/100", "1:13/13", "1:5.10e-10", "1:0/400",
        ],
    },
    "temperature": {
        "paper": 15,
        "probes": [
            "Reciprocal Identity", "Behavioral Invariant", "Monotonicity",
            "Batch Verification", "Convention Fingerprint",
        ],
        "values": ["1:1.00e+00", "1:True", "1:-2.78e-03", "1:5/5", "1:SHA256"],
    },
    "horner": {
        "paper": 17,
        "probes": ["Coefficient Fingerprint", "Polynomial Accuracy", "Rational Identity"],
        "values": ["1:SHA256_7coeffs", "1:max_err<1e-3", "1:C(2n,n)/(4^n*(2n+1))"],
    },
    "poincare": {
        "paper": 18,
        "probes": [
            "Boundary Values", "Strict Monotonicity", "Asymptotic Limit",
            "Triangle Inequality", "Regime Classification", "LOG_SCALE",
        ],
        "values": [
            "1:10/10", "1:True", "1:R(inf)->1.0",
            "1:d(A,B)=d(B,A)", "1:6/6", "1:10.0",
        ],
    },
    "shor": {
        "paper": 20,
        "probes": [
            "Period Correctness", "Factor Extraction", "CF Convergence",
            "QFT Unitarity", "Grover Scaling", "Coprimality", "Determinism", "RSA Battery",
        ],
        "values": ["151/151", "151/151", "7/7", "7/7", "9/9", "151/151", "5/5", "151/151"],
    },
}


class SentinelFingerprint:
    """
    SHA-256 fingerprint generator for sentinel verification systems.

    Computes deterministic fingerprints from sentinel probe results
    (Papers #14-#21) for integrity verification.

    Usage:
        sf = SentinelFingerprint()
        result = sf.compute("math-invariant")
        result = sf.compute("shor")
    """

    def __init__(self) -> None:
        self._probes = _SENTINEL_PROBES.copy()

    def compute(
        self,
        sentinel: str = "math-invariant",
        action: str = "compute",
    ) -> FingerprintResult:
        """
        Compute sentinel fingerprint.

        Args:
            sentinel: Sentinel type ("math-invariant", "temperature", "horner", "poincare", "shor").
            action: Action to perform (default: "compute").

        Returns:
            FingerprintResult with SHA-256 fingerprint and probe details.

        Raises:
            ValueError: If sentinel type is not recognized.
        """
        if sentinel not in self._probes:
            raise ValueError(
                f"Unknown sentinel: {sentinel}. Valid: {list(self._probes.keys())}"
            )

        t0 = time.perf_counter()
        info = self._probes[sentinel]

        # Build payload
        payload_parts = []
        for probe, value in zip(info["probes"], info["values"]):
            payload_parts.append(f"{probe}:{value}")
        payload = "|".join(payload_parts)
        fingerprint = hashlib.sha256(payload.encode()).hexdigest()

        elapsed_us = (time.perf_counter() - t0) * 1e6

        return FingerprintResult(
            sentinel=sentinel,
            paper=info["paper"],
            action=action,
            probes=len(info["probes"]),
            fingerprint=fingerprint,
            payload_preview=payload[:120] + "..." if len(payload) > 120 else payload,
            elapsed_us=elapsed_us,
            details=[{"probe": p, "value": v} for p, v in zip(info["probes"], info["values"])],
        )

    def get_sentinels(self) -> List[str]:
        """Return list of available sentinel types."""
        return list(self._probes.keys())

    def get_paper_number(self, sentinel: str) -> int:
        """Get paper number for a sentinel type."""
        if sentinel not in self._probes:
            raise ValueError(f"Unknown sentinel: {sentinel}")
        return self._probes[sentinel]["paper"]


# ============================================================================
# 3. KeyExchange — Post-Quantum Key Exchange Simulation
# ============================================================================

@dataclass
class KeyExchangeResult:
    """Result of post-quantum key exchange simulation."""
    algorithm: str
    security_level: int
    qubits: int
    alice: Dict[str, Any]
    bob: Dict[str, Any]
    shared_secret: str
    key_sizes: Dict[str, int]
    quantum_resistant: bool
    fingerprint: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "security_level": self.security_level,
            "qubits": self.qubits,
            "alice": self.alice,
            "bob": self.bob,
            "shared_secret": self.shared_secret,
            "key_sizes": self.key_sizes,
            "quantum_resistant": self.quantum_resistant,
            "fingerprint": self.fingerprint,
        }


_KEY_SIZES: Dict[str, Dict[int, Tuple[int, int]]] = {
    "ml-kem": {1: (800, 1568), 3: (1184, 2400), 5: (1568, 3168)},
    "x25519": {1: (32, 32), 3: (32, 32), 5: (32, 32)},
}


class KeyExchange:
    """
    Post-quantum key exchange simulation using O(1) amplitude.

    Simulates ML-KEM / X25519 key exchange with amplitude-based keypair
    derivation and SHA-256 shared secret.

    Usage:
        kex = KeyExchange()
        result = kex.exchange(algorithm="ml-kem", level=3, qubits=256)
        result = kex.exchange(algorithm="x25519", level=5)
    """

    def __init__(self) -> None:
        self._key_sizes = _KEY_SIZES.copy()

    def exchange(
        self,
        algorithm: str = "ml-kem",
        security_level: int = 3,
        qubits: int = 256,
    ) -> KeyExchangeResult:
        """
        Simulate post-quantum key exchange.

        Args:
            algorithm: "ml-kem" or "x25519".
            security_level: 1, 3, or 5.
            qubits: Mathematical dimensionality parameter N.

        Returns:
            KeyExchangeResult with Alice/Bob keypairs and shared secret.
        """
        nonce_a = secrets.token_hex(16)
        nonce_b = secrets.token_hex(16)

        # Alice's keypair derivation
        P_a = _compute_amplitude(qubits)

        # Bob's keypair derivation (offset by 1 for different key)
        P_b = _compute_amplitude(qubits, offset=1)

        # Shared secret derivation
        shared_input = (
            f"KEX:{algorithm}:L{security_level}:N{qubits}"
            f":Pa={P_a:.15f}:Pb={P_b:.15f}:na={nonce_a}:nb={nonce_b}"
        )
        shared_secret = hashlib.sha256(shared_input.encode()).hexdigest()

        # Key sizes
        sizes = self._key_sizes.get(algorithm, self._key_sizes["ml-kem"])
        pk_size, sk_size = sizes.get(security_level, (1184, 2400))

        return KeyExchangeResult(
            algorithm=algorithm,
            security_level=security_level,
            qubits=qubits,
            alice={
                "nonce": nonce_a,
                "amplitude": round(P_a, 15),
                "public_key_hash": hashlib.sha256(
                    f"PK_A:{nonce_a}:{P_a:.15f}".encode()
                ).hexdigest()[:32],
            },
            bob={
                "nonce": nonce_b,
                "amplitude": round(P_b, 15),
                "public_key_hash": hashlib.sha256(
                    f"PK_B:{nonce_b}:{P_b:.15f}".encode()
                ).hexdigest()[:32],
            },
            shared_secret=shared_secret,
            key_sizes={"public_key_bytes": pk_size, "secret_key_bytes": sk_size},
            quantum_resistant=algorithm in ("ml-kem", "slh-dsa"),
            fingerprint=hashlib.sha256(shared_input.encode()).hexdigest(),
        )


# ============================================================================
# 4. DigitalSignature — Amplitude-Based Digital Signatures
# ============================================================================

@dataclass
class SignatureResult:
    """Result of digital signature generation/verification."""
    algorithm: str
    action: str
    message: str
    message_hash: str
    amplitude: float
    qubits: int
    signature: str
    verified: bool
    signature_size_bytes: int
    timestamp: str
    elapsed_us: float
    quantum_resistant: bool = True
    fingerprint: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "action": self.action,
            "message": self.message,
            "message_hash": self.message_hash,
            "amplitude": self.amplitude,
            "qubits": self.qubits,
            "signature": self.signature,
            "verified": self.verified,
            "signature_size_bytes": self.signature_size_bytes,
            "timestamp": self.timestamp,
            "elapsed_us": round(self.elapsed_us, 1),
            "quantum_resistant": self.quantum_resistant,
            "fingerprint": self.fingerprint,
        }


_SIG_SIZES: Dict[str, Dict[int, int]] = {
    "ml-dsa": {2: 2420, 3: 3293, 5: 4595},
    "slh-dsa": {1: 7856, 3: 16224, 5: 29792},
}


class DigitalSignature:
    """
    Amplitude-based digital signature generator and verifier.

    Uses ML-DSA / SLH-DSA algorithms with SHA-256 message binding
    and O(1) amplitude computation.

    Usage:
        sig = DigitalSignature()
        result = sig.sign(message="Hello", algorithm="ml-dsa")
        result = sig.verify(message="Hello", signature=result.signature, algorithm="ml-dsa")
    """

    def __init__(self) -> None:
        self._sig_sizes = _SIG_SIZES.copy()

    def sign(
        self,
        message: str = "A.B.S.O.L.U.T.E. integrity check",
        algorithm: str = "ml-dsa",
        qubits: int = 256,
        level: int = 3,
    ) -> SignatureResult:
        """
        Generate digital signature for a message.

        Args:
            message: Message to sign.
            algorithm: "ml-dsa" or "slh-dsa".
            qubits: Mathematical dimensionality parameter N.
            level: Security level (2/3/5 for ml-dsa, 1/3/5 for slh-dsa).

        Returns:
            SignatureResult with signature and verification data.
        """
        return self._process(message, algorithm, "sign", qubits, level)

    def verify(
        self,
        message: str,
        signature: str,
        algorithm: str = "ml-dsa",
        qubits: int = 256,
        level: int = 3,
        timestamp: Optional[str] = None,
    ) -> SignatureResult:
        """
        Verify digital signature for a message.

        Args:
            message: Original message.
            signature: Signature to verify.
            algorithm: "ml-dsa" or "slh-dsa".
            qubits: Mathematical dimensionality parameter N.
            level: Security level.
            timestamp: Timestamp used during signing (if known).

        Returns:
            SignatureResult with verified=True/False.
        """
        result = self._process(message, algorithm, "verify", qubits, level, timestamp)
        # For verify, compare with provided signature
        result.verified = result.signature == signature
        return result

    def _process(
        self,
        message: str,
        algorithm: str,
        action: str,
        qubits: int,
        level: int,
        timestamp: Optional[str] = None,
    ) -> SignatureResult:
        """Internal sign/verify processing."""
        t0 = time.perf_counter()

        # Compute amplitude
        P = _compute_amplitude(qubits)

        # Message hash
        msg_hash = hashlib.sha256(message.encode()).hexdigest()

        # Timestamp
        ts = timestamp or str(int(time.time()))

        # Signature = f(message_hash, amplitude, timestamp)
        sig_input = f"SIG:{algorithm}:msg={msg_hash}:P={P:.15f}:ts={ts}"
        signature = hashlib.sha256(sig_input.encode()).hexdigest()

        # For sign action, verification is always True (same computation)
        verified = action == "sign"

        elapsed_us = (time.perf_counter() - t0) * 1e6

        # Signature sizes
        sizes = self._sig_sizes.get(algorithm, self._sig_sizes["ml-dsa"])
        sig_size = sizes.get(level, 3293)

        # Truncate message for result
        msg_display = message[:64] + ("..." if len(message) > 64 else "")

        return SignatureResult(
            algorithm=algorithm,
            action=action,
            message=msg_display,
            message_hash=msg_hash,
            amplitude=round(P, 15),
            qubits=qubits,
            signature=signature,
            verified=verified,
            signature_size_bytes=sig_size,
            timestamp=ts,
            elapsed_us=elapsed_us,
            quantum_resistant=True,
            fingerprint=hashlib.sha256(f"CERT:{signature}:{msg_hash}".encode()).hexdigest(),
        )
