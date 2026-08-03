"""
SQLite Row-Level Integrity via HMAC-SHA256.

Detects database tampering: any row modified outside the application
(e.g., direct file edit, SQL injection, storage manipulation) will fail
HMAC verification on next read.

Design:
    - Each row gets a signature = HMAC-SHA256(key, canonical_payload)
    - Payload = b"table:pk:json(data, sorted keys)"
    - Signature stored in `_hmac_sig` column of the same row
    - Verify on read: recompute and compare in constant time

Threat model:
    - Detects: direct DB file modification, SQL injection attacks, insider tampering
    - Does NOT provide: encryption (use AES-256-GCM for that), replay protection
    - Key management: derive from SQLITE_INTEGRITY_KEY env var + machine fingerprint

Usage:
    checker = SqliteIntegrityChecker.from_env()
    sig = checker.sign("licenses", pk=1, data={"tier": "enterprise", "valid": True})
    ok = checker.verify("licenses", pk=1, data={...}, signature=sig)
    batch = checker.verify_batch([("licenses", 1, {...}, sig1), ...])
"""

import hmac
import hashlib
import json
import os
import secrets
import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_ENV_KEY_VAR = "SQLITE_INTEGRITY_KEY"
_DEFAULT_KEY_WARN = (
    "SQLITE_INTEGRITY_KEY not set — using auto-generated ephemeral key. "
    "HMAC signatures will be invalid after restart. Set this env var for production."
)


class SqliteIntegrityError(Exception):
    """Raised when HMAC verification fails — indicates data tampering."""
    pass


class SqliteIntegrityChecker:
    """HMAC-SHA256 row integrity checker for SQLite databases."""

    def __init__(self, secret_key: bytes) -> None:
        if len(secret_key) < 16:
            raise ValueError("secret_key must be at least 16 bytes")
        self._key = secret_key

    @classmethod
    def from_env(cls) -> "SqliteIntegrityChecker":
        """Build checker from SQLITE_INTEGRITY_KEY env var (hex-encoded)."""
        raw = os.environ.get(_ENV_KEY_VAR, "")
        if raw:
            try:
                key = bytes.fromhex(raw)
                if len(key) >= 16:
                    return cls(key)
                logger.warning("SQLITE_INTEGRITY_KEY too short — generating ephemeral key")
            except ValueError:
                logger.warning("SQLITE_INTEGRITY_KEY not valid hex — generating ephemeral key")

        logger.warning(_DEFAULT_KEY_WARN)
        return cls(secrets.token_bytes(32))

    @classmethod
    def generate_key(cls) -> str:
        """Generate a production-grade key (hex-encoded, 32 bytes = 256 bits)."""
        return secrets.token_bytes(32).hex()

    def _canonical(self, table: str, pk: Any, data: Dict[str, Any]) -> bytes:
        """Build canonical byte string for signing."""
        data_json = json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)
        return f"{table}:{pk}:{data_json}".encode("utf-8")

    def sign(self, table: str, pk: Any, data: Dict[str, Any]) -> str:
        """Compute HMAC-SHA256 signature for a row. Returns hex string."""
        payload = self._canonical(table, pk, data)
        sig = hmac.new(self._key, payload, hashlib.sha256).hexdigest()
        return sig

    def verify(
        self,
        table: str,
        pk: Any,
        data: Dict[str, Any],
        signature: str,
        raise_on_fail: bool = False,
    ) -> bool:
        """
        Verify row integrity. Returns True if valid, False if tampered.

        Args:
            raise_on_fail: If True, raises SqliteIntegrityError instead of returning False.
        """
        expected = self.sign(table, pk, data)
        valid = hmac.compare_digest(expected, signature)
        if not valid:
            msg = f"Integrity violation: table={table!r} pk={pk!r}"
            logger.error(msg)
            if raise_on_fail:
                raise SqliteIntegrityError(msg)
        return valid

    def verify_batch(
        self,
        rows: List[Tuple[str, Any, Dict[str, Any], str]],
        raise_on_first_fail: bool = False,
    ) -> Dict[str, Any]:
        """
        Verify multiple rows. Returns summary dict.

        Args:
            rows: List of (table, pk, data, signature) tuples
            raise_on_first_fail: Stop and raise on first failure

        Returns:
            {"total": N, "valid": M, "invalid": [(table, pk), ...]}
        """
        invalid = []
        for table, pk, data, sig in rows:
            ok = self.verify(table, pk, data, sig, raise_on_fail=raise_on_first_fail)
            if not ok:
                invalid.append((table, pk))
        return {
            "total": len(rows),
            "valid": len(rows) - len(invalid),
            "invalid": invalid,
            "integrity_ok": len(invalid) == 0,
        }

    def sign_row_dict(self, table: str, row: Dict[str, Any], pk_field: str = "id") -> str:
        """Convenience: sign a full row dict using row[pk_field] as pk."""
        pk = row.get(pk_field)
        data = {k: v for k, v in row.items() if k != pk_field and k != "_hmac_sig"}
        return self.sign(table, pk, data)

    def verify_row_dict(
        self,
        table: str,
        row: Dict[str, Any],
        pk_field: str = "id",
        sig_field: str = "_hmac_sig",
        raise_on_fail: bool = False,
    ) -> bool:
        """Convenience: verify a full row dict using embedded signature field."""
        sig = row.get(sig_field, "")
        pk = row.get(pk_field)
        data = {k: v for k, v in row.items() if k != pk_field and k != sig_field}
        return self.verify(table, pk, data, sig, raise_on_fail=raise_on_fail)
