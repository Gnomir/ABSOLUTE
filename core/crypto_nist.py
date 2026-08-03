#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. — NIST Post-Quantum Cryptography Standards Analyzer

Mathematical Foundation:
    NIST FIPS 203 (ML-KEM/Kyber) — Module-Lattice key encapsulation
    NIST FIPS 204 (ML-DSA/Dilithium) — Module-Lattice digital signature
    NIST FIPS 205 (SLH-DSA/SPHINCS+) — Stateless hash-based signature

    All three standards are integrated with A.B.S.O.L.U.T.E. O(1) amplitude
    computation for cryptographic context and fingerprint generation.

Integration:
    - ML-KEM for API gateway channel key exchange
    - ML-DSA for quality certificate signatures
    - SLH-DSA for firmware signing (up-cli flash)

Author: Inventor Mironov Mykhailo Viktorovych
Date: 2026-07-18
Classification: ULTRA-SECRET
"""

import hashlib
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.log_scalar_regime import compute_phase_pipeline

__all__ = ["NISTAnalyzer", "NISTAnalysisResult", "compute_amplitude"]


# ============================================================================
# NIST FIPS Standards Database
# ============================================================================

_NIST_STANDARDS: Dict[str, Dict[str, Any]] = {
    "FIPS 203": {
        "name": "ML-KEM (Module-Lattice Key Encapsulation)",
        "aka": "Kyber",
        "basis": "Module Learning With Errors (MLWE)",
        "security_levels": [1, 3, 5],
        "key_sizes_bytes": {1: 800, 3: 1184, 5: 1568},
        "status": "FINAL (August 2024)",
        "quantum_resistant": True,
        "absolute_integration": "Key exchange for API gateway channels",
    },
    "FIPS 204": {
        "name": "ML-DSA (Module-Lattice Digital Signature)",
        "aka": "Dilithium",
        "basis": "Module Learning With Errors (MLWE)",
        "security_levels": [2, 3, 5],
        "key_sizes_bytes": {2: 1312, 3: 1952, 5: 2592},
        "status": "FINAL (August 2024)",
        "quantum_resistant": True,
        "absolute_integration": "Signature for quality certificates",
    },
    "FIPS 205": {
        "name": "SLH-DSA (Stateless Hash-Based Signature)",
        "aka": "SPHINCS+",
        "basis": "Hash-based signatures (XMSS/LMS)",
        "security_levels": [1, 3, 5],
        "key_sizes_bytes": {1: 32, 3: 32, 5: 32},
        "status": "FINAL (August 2024)",
        "quantum_resistant": True,
        "absolute_integration": "Firmware signing for up-cli flash",
    },
}

_COMPARISON_TABLE: Dict[str, Dict[str, Any]] = {
    "RSA-2048": {"quantum_safe": False, "key_size_bits": 2048, "broken_by_shor": True},
    "ECDSA-P256": {"quantum_safe": False, "key_size_bits": 256, "broken_by_shor": True},
    "ML-KEM-768": {"quantum_safe": True, "key_size_bytes": 1184, "broken_by_shor": False},
    "A.B.S.O.L.U.T.E.": {
        "quantum_safe": True, "key_size_bytes": 0, "broken_by_shor": False,
        "note": "O(1) analytical — no key exchange needed for computation",
    },
}


# ============================================================================
# Amplitude Computation (shared with CLI)
# ============================================================================

def compute_amplitude(qubits: int) -> Dict[str, Any]:
    """
    Compute O(1) amplitude for given qubit count.

    Delegates to canonical ``core.log_scalar_regime.compute_phase_pipeline``
    for numerically stable 3-tier regime dispatch.

    Uses the canonical formula: P = cos²(2εθ)
    where θ = arcsin(√(M/2^N)), ε = k* - k_raw

    Args:
        qubits: Mathematical dimensionality parameter N.

    Returns:
        Dict with N, P, regime, and theta values.
    """
    N = qubits
    pipeline = compute_phase_pipeline(N)

    if pipeline is None:
        # theta collapsed to None: either true CERTAINTY (N>1023, theta
        # underflow) or the ASYMPTOTIC sub-range (107<=N<=1023, k_raw>2^53,
        # added when the canonical regime model was refined to Paper 09's
        # 4-tier version). From this function's public 3-tier API, the
        # ASYMPTOTIC sub-range is still reported as "II (log-scalar)" —
        # P=1.0 either way, this only affects which label is returned.
        regime = "III (certainty)" if N > 1023 else "II (log-scalar)"
        return {
            "N": N,
            "P": 1.0,
            "regime": regime,
            "theta": 0.0,
            "epsilon": 0.0,
            "k_opt": 1,
        }

    theta, k_raw, k_opt, epsilon, _phase_dev = pipeline
    P = math.cos(2.0 * epsilon * theta) ** 2

    regime = "I (exact)" if N <= 53 else "II (log-scalar)"

    return {
        "N": N,
        "P": round(P, 15),
        "regime": regime,
        "theta": theta,
        "epsilon": epsilon,
        "k_opt": k_opt,
    }


# ============================================================================
# NISTAnalyzer Class
# ============================================================================

@dataclass
class NISTAnalysisResult:
    """Result of NIST FIPS post-quantum standards analysis."""

    module: str = "NIST Post-Quantum Cryptography Standards"
    analysis_mode: str = "all"
    amplitude_context: Dict[str, Any] = field(default_factory=dict)
    standards: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    comparison: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    recommendation: str = (
        "Use ML-KEM for API channels + A.B.S.O.L.U.T.E. SHA-256 cert chain for math integrity"
    )
    fingerprint: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "module": self.module,
            "analysis_mode": self.analysis_mode,
            "amplitude_context": self.amplitude_context,
            "standards": self.standards,
            "comparison": self.comparison,
            "recommendation": self.recommendation,
            "fingerprint": self.fingerprint,
        }


class NISTAnalyzer:
    """
    NIST FIPS 203/204/205 post-quantum cryptography standards analyzer.

    Integrates NIST PQC standards with A.B.S.O.L.U.T.E. O(1) amplitude
    computation for cryptographic context and fingerprint generation.

    Usage:
        analyzer = NISTAnalyzer()
        result = analyzer.analyze(qubits=256)
        result = analyzer.analyze(standard="FIPS 203", qubits=512)
        comparison = analyzer.compare_algorithms()
    """

    def __init__(self) -> None:
        self._standards = _NIST_STANDARDS.copy()
        self._comparison = _COMPARISON_TABLE.copy()

    def analyze(
        self,
        standard: str = "all",
        qubits: int = 256,
    ) -> NISTAnalysisResult:
        """
        Analyze NIST FIPS post-quantum standards with O(1) amplitude context.

        Args:
            standard: "all" or specific standard ("FIPS 203", "FIPS 204", "FIPS 205").
            qubits: Mathematical dimensionality parameter N.

        Returns:
            NISTAnalysisResult with standards info, amplitude context, and comparison.
        """
        # Compute amplitude context
        amp = compute_amplitude(qubits)
        fingerprint = hashlib.sha256(
            f"NIST_PQC_ANALYSIS:N={qubits}:P={amp['P']:.15f}".encode()
        ).hexdigest()

        amp_context = {
            "N": amp["N"],
            "P": amp["P"],
            "regime": amp["regime"],
            "fingerprint": fingerprint,
        }

        # Select standards
        if standard != "all" and standard in self._standards:
            selected = {standard: self._standards[standard]}
        else:
            selected = dict(self._standards)

        return NISTAnalysisResult(
            analysis_mode=standard,
            amplitude_context=amp_context,
            standards=selected,
            comparison=dict(self._comparison),
            fingerprint=fingerprint,
        )

    def analyze_standard(self, standard: str, qubits: int = 256) -> Dict[str, Any]:
        """
        Analyze a specific NIST FIPS standard.

        Args:
            standard: "FIPS 203", "FIPS 204", or "FIPS 205".
            qubits: Mathematical dimensionality parameter N.

        Returns:
            Dict with standard info and amplitude context.

        Raises:
            ValueError: If standard is not recognized.
        """
        if standard not in self._standards:
            raise ValueError(
                f"Unknown standard: {standard}. "
                f"Valid: {list(self._standards.keys())}"
            )
        result = self.analyze(standard=standard, qubits=qubits)
        return result.to_dict()

    def compare_algorithms(self) -> Dict[str, Dict[str, Any]]:
        """
        Compare cryptographic algorithms (classical vs post-quantum).

        Returns:
            Dict mapping algorithm names to their properties.
        """
        return dict(self._comparison)

    def get_fingerprint(self, qubits: int = 256) -> str:
        """
        Get SHA-256 fingerprint for NIST PQC analysis at given qubit count.

        Args:
            qubits: Mathematical dimensionality parameter N.

        Returns:
            SHA-256 hex digest fingerprint.
        """
        amp = compute_amplitude(qubits)
        return hashlib.sha256(
            f"NIST_PQC_ANALYSIS:N={qubits}:P={amp['P']:.15f}".encode()
        ).hexdigest()

    def get_standards_list(self) -> List[str]:
        """Return list of available NIST FIPS standards."""
        return list(self._standards.keys())

    def get_key_sizes(self, standard: str) -> Dict[int, int]:
        """
        Get key sizes for a specific standard.

        Args:
            standard: "FIPS 203", "FIPS 204", or "FIPS 205".

        Returns:
            Dict mapping security level to key size in bytes.
        """
        if standard not in self._standards:
            raise ValueError(f"Unknown standard: {standard}")
        return dict(self._standards[standard]["key_sizes_bytes"])
