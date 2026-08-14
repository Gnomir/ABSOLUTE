"""Server-side encryption for client-supplied BYOK LLM API keys.

Same AES-256-GCM primitive as license_server/local_vault.py::_encrypt_data/
_decrypt_data (nonce + ciphertext, base64-encoded) -- that module is a
client-side TPM-bound vault for a different secret (the license private
key) and is not reused directly; this is a standalone module because a
client's LLM API key must be decrypted server-side, just-in-time, on every
Lab Assistant turn, which is a different threat model than local_vault's
"decrypt once at process start" use case.

CREDENTIAL_ENCRYPTION_KEY must be a 32-byte key, hex-encoded (64 hex chars)
in the environment -- generate with:
    python -c "import secrets; print(secrets.token_hex(32))"

Required in production (config/validate_env.py); the app raises rather than
falling back to a default key, since a default key would make every stored
BYOK credential trivially decryptable by anyone who reads this file.
"""
from __future__ import annotations

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_GCM_NONCE_SIZE = 12  # bytes -- standard AES-GCM nonce size


def _load_key() -> bytes:
    hex_key = os.environ.get("CREDENTIAL_ENCRYPTION_KEY", "")
    if not hex_key:
        raise RuntimeError(
            "CREDENTIAL_ENCRYPTION_KEY is not set. Generate one with: "
            "python -c \"import secrets; print(secrets.token_hex(32))\" "
            "and add it to your .env -- BYOK credential storage cannot "
            "operate without it."
        )
    try:
        key = bytes.fromhex(hex_key)
    except ValueError as exc:
        raise RuntimeError(
            "CREDENTIAL_ENCRYPTION_KEY must be a hex-encoded string "
            "(64 hex characters for a 32-byte AES-256 key)."
        ) from exc
    if len(key) != 32:
        raise RuntimeError(
            f"CREDENTIAL_ENCRYPTION_KEY must decode to exactly 32 bytes "
            f"for AES-256, got {len(key)}."
        )
    return key


def encrypt_credential(plaintext: str) -> str:
    """Encrypt a client's LLM API key. Returns base64(nonce || ciphertext)."""
    key = _load_key()
    aesgcm = AESGCM(key)
    nonce = os.urandom(_GCM_NONCE_SIZE)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("ascii")


def decrypt_credential(encrypted_b64: str) -> str:
    """Decrypt a value produced by encrypt_credential(). Raises on tamper/corruption."""
    key = _load_key()
    combined = base64.b64decode(encrypted_b64)
    nonce, ciphertext = combined[:_GCM_NONCE_SIZE], combined[_GCM_NONCE_SIZE:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")


def last4(plaintext_key: str) -> str:
    """Last 4 characters of a key, for display -- never enough to reconstruct it."""
    return plaintext_key[-4:] if len(plaintext_key) >= 4 else plaintext_key
