"""
PQC Adapter — clean wrapper over kyber-py (FIPS 203 ML-KEM) and dilithium-py (FIPS 204 ML-DSA).

Capability flags are set at import time based on what is actually installed.
FIPS 205 (SLH-DSA / SPHINCS+) has no pure-Python Windows wheel; Ed25519 from
the `cryptography` package is provided as a labeled non-FIPS fallback.

API contract exposed to callers:
  ml_kem_keygen()       -> (pk: bytes, sk: bytes)
  ml_kem_encaps(pk)     -> (ct: bytes, ss: bytes)   # conventional order (ct first)
  ml_kem_decaps(sk, ct) -> ss: bytes
  ml_dsa_keygen()       -> (pk: bytes, sk: bytes)
  ml_dsa_sign(sk, msg)  -> sig: bytes
  ml_dsa_verify(pk, msg, sig) -> bool
  slh_dsa_keygen()      -> (pk: bytes, sk: bytes)   # Ed25519 fallback, NOT FIPS 205
  slh_dsa_sign(sk, msg) -> sig: bytes
  slh_dsa_verify(pk, msg, sig) -> bool
"""

from __future__ import annotations

import hashlib
import os
from typing import Tuple

# ── FIPS 203 ML-KEM via kyber-py ──────────────────────────────────────────────
try:
    from kyber_py.kyber import Kyber512, Kyber768, Kyber1024  # type: ignore
    FIPS_203_AVAILABLE = True
except ImportError:
    FIPS_203_AVAILABLE = False
    Kyber512 = Kyber768 = Kyber1024 = None  # type: ignore

# ── FIPS 204 ML-DSA via dilithium-py ─────────────────────────────────────────
try:
    from dilithium_py.dilithium import Dilithium2, Dilithium3, Dilithium5  # type: ignore
    FIPS_204_AVAILABLE = True
except ImportError:
    FIPS_204_AVAILABLE = False
    Dilithium2 = Dilithium3 = Dilithium5 = None  # type: ignore

# ── FIPS 205 SLH-DSA — no pure-Python Windows wheel; Ed25519 fallback ─────────
FIPS_205_AVAILABLE = False
FIPS_205_NATIVE = False
try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
        Ed25519PublicKey,
    )
    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        PublicFormat,
        PrivateFormat,
        NoEncryption,
    )
    _ED25519_AVAILABLE = True
except ImportError:
    _ED25519_AVAILABLE = False

# ── Key-size constants (Kyber768 / Dilithium3 — NIST security level 3) ───────
KYBER768_PK_BYTES = 1184
KYBER768_SK_BYTES = 2400
KYBER768_CT_BYTES = 1088
KYBER768_SS_BYTES = 32

DILITHIUM3_PK_BYTES = 1952
DILITHIUM3_SK_BYTES = 4000
DILITHIUM3_SIG_BYTES = 3293


# ── ML-KEM (FIPS 203) ────────────────────────────────────────────────────────

def ml_kem_keygen() -> Tuple[bytes, bytes]:
    """Return (public_key, secret_key) using Kyber768 (ML-KEM level 3)."""
    if not FIPS_203_AVAILABLE:
        raise RuntimeError("kyber-py not installed — FIPS 203 ML-KEM unavailable")
    pk, sk = Kyber768.keygen()
    return pk, sk


def ml_kem_encaps(public_key: bytes) -> Tuple[bytes, bytes]:
    """Return (ciphertext, shared_secret) — conventional (ct, ss) order.

    kyber_py.Kyber768.encaps returns (ss, ct) internally; we swap to (ct, ss).
    """
    if not FIPS_203_AVAILABLE:
        raise RuntimeError("kyber-py not installed — FIPS 203 ML-KEM unavailable")
    ss, ct = Kyber768.encaps(public_key)  # library returns (ss, ct)
    return ct, ss                          # expose as (ct, ss)


def ml_kem_decaps(secret_key: bytes, ciphertext: bytes) -> bytes:
    """Return shared_secret recovered from ciphertext using secret_key."""
    if not FIPS_203_AVAILABLE:
        raise RuntimeError("kyber-py not installed — FIPS 203 ML-KEM unavailable")
    ss = Kyber768.decaps(secret_key, ciphertext)
    return ss


# ── ML-DSA (FIPS 204) ────────────────────────────────────────────────────────

def ml_dsa_keygen() -> Tuple[bytes, bytes]:
    """Return (public_key, secret_key) using Dilithium3 (ML-DSA level 3)."""
    if not FIPS_204_AVAILABLE:
        raise RuntimeError("dilithium-py not installed — FIPS 204 ML-DSA unavailable")
    pk, sk = Dilithium3.keygen()
    return pk, sk


def ml_dsa_sign(secret_key: bytes, message: bytes) -> bytes:
    """Return lattice-based signature over message."""
    if not FIPS_204_AVAILABLE:
        raise RuntimeError("dilithium-py not installed — FIPS 204 ML-DSA unavailable")
    return Dilithium3.sign(secret_key, message)


def ml_dsa_verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """Return True iff signature is valid for message under public_key."""
    if not FIPS_204_AVAILABLE:
        raise RuntimeError("dilithium-py not installed — FIPS 204 ML-DSA unavailable")
    try:
        return bool(Dilithium3.verify(public_key, message, signature))
    except Exception:
        return False


# ── SLH-DSA fallback (Ed25519, NOT FIPS 205) ─────────────────────────────────

def slh_dsa_keygen() -> Tuple[bytes, bytes]:
    """Ed25519 keygen — classical fallback clearly labeled NOT FIPS 205."""
    if not _ED25519_AVAILABLE:
        raise RuntimeError("cryptography package not installed — Ed25519 unavailable")
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key()
    sk_bytes = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    pk_bytes = pub.public_bytes(Encoding.Raw, PublicFormat.Raw)
    return pk_bytes, sk_bytes


def slh_dsa_sign(secret_key: bytes, message: bytes) -> bytes:
    """Ed25519 sign — classical fallback, NOT FIPS 205."""
    if not _ED25519_AVAILABLE:
        raise RuntimeError("cryptography package not installed — Ed25519 unavailable")
    priv = Ed25519PrivateKey.from_private_bytes(secret_key)
    return priv.sign(message)


def slh_dsa_verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """Ed25519 verify — classical fallback, NOT FIPS 205."""
    if not _ED25519_AVAILABLE:
        return False
    try:
        from cryptography.exceptions import InvalidSignature
        pub = Ed25519PublicKey.from_public_bytes(public_key)
        pub.verify(signature, message)
        return True
    except Exception:
        return False
