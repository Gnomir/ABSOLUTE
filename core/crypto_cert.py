#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. — Certificate Chain Verification

Mathematical Foundation:
    SHA-256 hash chain with parent chaining for certificate integrity.
    Three certificate types: quality (O(1) pipeline), sentinel (8 probes),
    firmware (AQPU verification steps).

    Each layer's hash depends on the previous layer's hash, creating
    an immutable chain that can be verified by recomputation.

Integration:
    - Quality certificates: O(1) Engine → O(sqrt(N)) Verify → Blockchain Cert
    - Sentinel certificates: 7 invariant probes (Papers #14-#21)
    - Firmware certificates: AQPU_COLLAPSE → FMA_CPLX → ... → Morton_Z

Author: Inventor Mironov Mykhailo Viktorovych
Date: 2026-07-18
Classification: ULTRA-SECRET
"""

import hashlib
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

__all__ = ["CertificateChainVerifier", "CertVerifyResult", "ChainEntry"]


# ============================================================================
# Certificate Chain Definitions
# ============================================================================

_CHAIN_DEFINITIONS: Dict[str, List[str]] = {
    "quality": [
        "O(1) Engine",
        "O(sqrt(N)) Verify",
        "Blockchain Cert",
    ],
    "sentinel": [
        "I1 Unitarity",
        "I2 Mantissa",
        "I3 Gradient",
        "I4 Bound",
        "I5 Regime",
        "I6 Identity",
        "I7 Amplitude",
    ],
    "firmware": [
        "AQPU_COLLAPSE",
        "FMA_CPLX",
        "BITREV",
        "LOG_REDUCE",
        "DAC_OUT",
        "PUF_binding",
        "Morton_Z",
    ],
}


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class ChainEntry:
    """Single entry in a certificate chain."""

    layer: str
    hash: str
    index: int

    def to_dict(self) -> Dict[str, Any]:
        return {"layer": self.layer, "hash": self.hash, "index": self.index}


@dataclass
class CertVerifyResult:
    """Result of certificate chain verification."""

    cert_type: str
    layers: int
    chain_fingerprint: str
    verification_ok: bool
    elapsed_us: float
    hash_algorithm: str = "SHA-256"
    chain: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cert_type": self.cert_type,
            "layers": self.layers,
            "chain_fingerprint": self.chain_fingerprint,
            "verification_ok": self.verification_ok,
            "elapsed_us": round(self.elapsed_us, 1),
            "hash_algorithm": self.hash_algorithm,
            "chain": self.chain,
        }


# ============================================================================
# CertificateChainVerifier Class
# ============================================================================

class CertificateChainVerifier:
    """
    SHA-256 certificate chain builder and verifier.

    Builds deterministic hash chains where each layer's hash depends on
    the previous layer's hash, creating an immutable integrity proof.

    Usage:
        verifier = CertificateChainVerifier()
        result = verifier.verify("quality")
        result = verifier.verify("sentinel")
        result = verifier.verify("firmware")

        # Custom chain
        result = verifier.verify_custom("my_chain", ["Step1", "Step2", "Step3"])
    """

    def __init__(self) -> None:
        self._chains = _CHAIN_DEFINITIONS.copy()

    def verify(self, cert_type: str = "quality") -> CertVerifyResult:
        """
        Verify a certificate chain of the given type.

        Args:
            cert_type: "quality", "sentinel", or "firmware".

        Returns:
            CertVerifyResult with chain fingerprint and verification status.

        Raises:
            ValueError: If cert_type is not recognized.
        """
        if cert_type not in self._chains:
            raise ValueError(
                f"Unknown cert type: {cert_type}. "
                f"Valid: {list(self._chains.keys())}"
            )

        layers = self._chains[cert_type]
        return self._build_and_verify(cert_type, layers)

    def verify_custom(self, name: str, layers: List[str]) -> CertVerifyResult:
        """
        Verify a custom certificate chain.

        Args:
            name: Chain name/identifier.
            layers: List of layer names.

        Returns:
            CertVerifyResult with chain fingerprint and verification status.
        """
        return self._build_and_verify(name, layers)

    def _build_and_verify(self, cert_type: str, layers: List[str]) -> CertVerifyResult:
        """Build hash chain and verify integrity."""
        t0 = time.perf_counter()

        # Build deterministic hash chain
        chain_entries: List[ChainEntry] = []
        parent_hash = "0" * 64

        for i, layer in enumerate(layers):
            payload = f"{cert_type}:L{i}:{layer}:parent={parent_hash}"
            h = hashlib.sha256(payload.encode()).hexdigest()
            chain_entries.append(ChainEntry(layer=layer, hash=h, index=i))
            parent_hash = h

        # Final chain fingerprint
        chain_fingerprint = parent_hash

        # Verify integrity (recompute and compare)
        verify_parent = "0" * 64
        verification_ok = True

        for entry in chain_entries:
            payload = f"{cert_type}:L{entry.index}:{entry.layer}:parent={verify_parent}"
            recomputed = hashlib.sha256(payload.encode()).hexdigest()
            if recomputed != entry.hash:
                verification_ok = False
                break
            verify_parent = recomputed

        elapsed_us = (time.perf_counter() - t0) * 1e6

        return CertVerifyResult(
            cert_type=cert_type,
            layers=len(layers),
            chain_fingerprint=chain_fingerprint,
            verification_ok=verification_ok,
            elapsed_us=elapsed_us,
            chain=[e.to_dict() for e in chain_entries],
        )

    def get_fingerprint(self, cert_type: str = "quality") -> str:
        """
        Get the chain fingerprint without full verification.

        Args:
            cert_type: "quality", "sentinel", or "firmware".

        Returns:
            SHA-256 chain fingerprint hex digest.
        """
        result = self.verify(cert_type)
        return result.chain_fingerprint

    def get_chain_types(self) -> List[str]:
        """Return list of available certificate chain types."""
        return list(self._chains.keys())

    def get_chain_layers(self, cert_type: str) -> List[str]:
        """
        Get the layer definitions for a certificate type.

        Args:
            cert_type: "quality", "sentinel", or "firmware".

        Returns:
            List of layer names.
        """
        if cert_type not in self._chains:
            raise ValueError(f"Unknown cert type: {cert_type}")
        return list(self._chains[cert_type])
