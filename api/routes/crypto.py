"""
A.B.S.O.L.U.T.E. Cryptography API Routes
==========================================

Post-quantum cryptographic operations integrated with O(1) amplitude computation:

Endpoints:
  POST /crypto/nist-fips      — NIST FIPS 203/204/205 analysis
  POST /crypto/cert-verify     — SHA-256 certificate chain verification
  POST /crypto/puf             — Physical Unclonable Function generation
  POST /crypto/fingerprint     — Sentinel SHA-256 fingerprint
  POST /crypto/key-exchange    — Post-quantum key exchange simulation
  POST /crypto/signature       — Digital signature generation/verification
  GET  /crypto/status          — Cryptography capabilities and status

Author: Inventor Mironov Mykhailo Viktorovych
Date: 2026-07-18
Classification: ULTRA-SECRET
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from core.crypto_nist import NISTAnalyzer
from core.crypto_cert import CertificateChainVerifier
from core.crypto_primitives import (
    PUFGenerator,
    SentinelFingerprint,
    KeyExchange,
    DigitalSignature,
)

router = APIRouter()

# ── Singleton instances ───────────────────────────────────────────────────────
_nist_analyzer = NISTAnalyzer()
_cert_verifier = CertificateChainVerifier()
_puf_generator = PUFGenerator()
_sentinel_fp = SentinelFingerprint()
_key_exchange = KeyExchange()
_digital_sig = DigitalSignature()


# ── Pydantic Request Models ───────────────────────────────────────────────────

class NISTFIPSRequest(BaseModel):
    """Request for NIST FIPS analysis."""
    standard: str = Field("all", description="Standard: 'all', 'FIPS 203', 'FIPS 204', 'FIPS 205'")
    qubits: int = Field(256, ge=1, le=100000, description="Dimensionality parameter N")


class CertVerifyRequest(BaseModel):
    """Request for certificate chain verification."""
    cert_type: str = Field("quality", description="Cert type: 'quality', 'sentinel', 'firmware'")


class PUFRequest(BaseModel):
    """Request for PUF generation."""
    seed: str = Field("DEADBEEF", description="Seed value (hex or string)")
    chip_id: str = Field("stm32h743", description="Chip identifier")
    count: int = Field(8, ge=1, le=10000, description="Number of PUF entries")


class FingerprintRequest(BaseModel):
    """Request for sentinel fingerprint computation."""
    sentinel: str = Field(
        "math-invariant",
        description="Sentinel type: 'math-invariant', 'temperature', 'horner', 'poincare', 'shor'",
    )
    action: str = Field("compute", description="Action: 'compute'")


class KeyExchangeRequest(BaseModel):
    """Request for post-quantum key exchange."""
    algorithm: str = Field("ml-kem", description="Algorithm: 'ml-kem' or 'x25519'")
    security_level: int = Field(3, description="Security level: 1, 3, or 5")
    qubits: int = Field(256, ge=1, le=100000, description="Dimensionality parameter N")


class SignatureRequest(BaseModel):
    """Request for digital signature."""
    algorithm: str = Field("ml-dsa", description="Algorithm: 'ml-dsa' or 'slh-dsa'")
    action: str = Field("sign", description="Action: 'sign' or 'verify'")
    message: str = Field("A.B.S.O.L.U.T.E. integrity check", description="Message to sign/verify")
    qubits: int = Field(256, ge=1, le=100000, description="Dimensionality parameter N")
    level: int = Field(3, description="Security level")
    signature: Optional[str] = Field(None, description="Signature to verify (for action='verify')")
    timestamp: Optional[str] = Field(None, description="Timestamp used during signing")


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/nist-fips")
async def nist_fips_analysis(body: NISTFIPSRequest) -> Dict[str, Any]:
    """
    Analyze NIST FIPS 203/204/205 post-quantum cryptography standards.

    Returns standards info, O(1) amplitude context, and comparison table
    with classical algorithms (RSA-2048, ECDSA-P256).
    """
    try:
        result = _nist_analyzer.analyze(standard=body.standard, qubits=body.qubits)
        return result.to_dict()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/cert-verify")
async def cert_verify(body: CertVerifyRequest) -> Dict[str, Any]:
    """
    Verify SHA-256 certificate chain integrity.

    Builds deterministic hash chain and verifies integrity by recomputation.
    Supports quality, sentinel, and firmware certificate types.
    """
    try:
        result = _cert_verifier.verify(cert_type=body.cert_type)
        return result.to_dict()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/puf")
async def puf_generate(body: PUFRequest) -> Dict[str, Any]:
    """
    Generate Physical Unclonable Function (PUF) chip fingerprint.

    Uses golden ratio (0x9E3779B1) rotate-left offset function.
    Matches up-cli verifier PUF binding for hardware authentication.
    """
    try:
        result = _puf_generator.generate(
            seed=body.seed,
            chip_id=body.chip_id,
            count=body.count,
        )
        return result.to_dict()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/fingerprint")
async def fingerprint_compute(body: FingerprintRequest) -> Dict[str, Any]:
    """
    Compute Sentinel SHA-256 fingerprint.

    Generates deterministic fingerprint from sentinel probe results
    (Papers #14-#21) for integrity verification.
    """
    try:
        result = _sentinel_fp.compute(sentinel=body.sentinel, action=body.action)
        return result.to_dict()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/key-exchange")
async def key_exchange(body: KeyExchangeRequest) -> Dict[str, Any]:
    """
    Simulate post-quantum key exchange (ML-KEM / X25519).

    Uses O(1) amplitude computation for keypair derivation with
    SHA-256 shared secret.
    """
    try:
        result = _key_exchange.exchange(
            algorithm=body.algorithm,
            security_level=body.security_level,
            qubits=body.qubits,
        )
        return result.to_dict()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/signature")
async def signature(body: SignatureRequest) -> Dict[str, Any]:
    """
    Digital signature generation and verification.

    Uses ML-DSA / SLH-DSA algorithms with SHA-256 message binding
    and O(1) amplitude computation.
    """
    if body.action == "sign":
        result = _digital_sig.sign(
            message=body.message,
            algorithm=body.algorithm,
            qubits=body.qubits,
            level=body.level,
        )
    elif body.action == "verify":
        if not body.signature:
            raise HTTPException(
                status_code=400,
                detail="'signature' field required for verify action",
            )
        result = _digital_sig.verify(
            message=body.message,
            signature=body.signature,
            algorithm=body.algorithm,
            qubits=body.qubits,
            level=body.level,
            timestamp=body.timestamp,
        )
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown action: {body.action}. Valid: 'sign', 'verify'",
        )
    return result.to_dict()


@router.get("/status")
async def crypto_status() -> Dict[str, Any]:
    """
    Return cryptography capabilities and status.

    Lists available algorithms, standards, and sentinel types.
    """
    return {
        "module": "A.B.S.O.L.U.T.E. Cryptography",
        "version": "1.0.0",
        "capabilities": {
            "nist_fips": {
                "standards": _nist_analyzer.get_standards_list(),
                "description": "NIST FIPS 203/204/205 post-quantum standards analysis",
            },
            "cert_verify": {
                "types": _cert_verifier.get_chain_types(),
                "description": "SHA-256 certificate chain verification",
            },
            "puf": {
                "algorithm": PUFGenerator.ALGORITHM,
                "golden_ratio": f"0x{PUFGenerator.GOLDEN:08X}",
                "description": "Physical Unclonable Function chip fingerprinting",
            },
            "fingerprint": {
                "sentinels": _sentinel_fp.get_sentinels(),
                "description": "Sentinel SHA-256 fingerprint computation",
            },
            "key_exchange": {
                "algorithms": ["ml-kem", "x25519"],
                "security_levels": [1, 3, 5],
                "description": "Post-quantum key exchange simulation",
            },
            "signature": {
                "algorithms": ["ml-dsa", "slh-dsa"],
                "actions": ["sign", "verify"],
                "description": "Digital signature generation and verification",
            },
        },
        "quantum_resistant": True,
        "hash_algorithm": "SHA-256",
        "amplitude_formula": "P = cos²(2εθ), θ = arcsin(√(M/2^N))",
    }
