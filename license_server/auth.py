"""
A.B.S.O.L.U.T.E. License Server - Authentication System
JWT token generation, validation, and cryptographic security

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import time
import hashlib
import secrets
import logging
from typing import Dict, Optional
from datetime import datetime, timedelta

import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import base64

from license_server.models import (
    LicenseKey, LicenseTier, LicenseStatus, ValidationResponse
)

# BUG #2/#3 FIX: Import BoundedDict for memory safety
from utils.bounded_collections import BoundedDict

logger = logging.getLogger(__name__)


class LicenseAuthenticator:
    """
    Core authentication system for license validation
    
    Features:
    - JWT token generation & validation
    - AES-256-GCM encryption
    - Hardware binding verification
    - Session management
    - Anti-replay protection
    """
    
    def __init__(self, jwt_secret: str, token_expiry_hours: int = 24):
        """
        Initialize authentication system
        
        Args:
            jwt_secret: 256-bit secret key
            token_expiry_hours: Token validity period
        """
        self.jwt_secret = jwt_secret
        self.token_expiry_hours = token_expiry_hours
        self.encryption_key = self._derive_encryption_key(jwt_secret)
        
        # BUG #2/#3 FIX: BoundedDict prevents memory exhaustion
        # Anti-replay cache with max 100,000 nonces, 5-minute TTL
        self.nonce_ttl = 300  # 5 minutes — used by validate_session_token/cleanup
        self.used_nonces: BoundedDict = BoundedDict(
            max_size=100_000,
            eviction_policy="lru",
            ttl_seconds=self.nonce_ttl
        )
    
    def generate_session_token(self, license: LicenseKey) -> Dict:
        """
        Generate encrypted session token for validated license
        
        Returns:
            {
                "token": str,
                "expires_in": int (seconds)
            }
        """
        # Token payload
        payload = {
            "license_key": license.license_key,
            "tier": license.tier.value,
            "hardware_id": license.hardware_id,
            "modules": license.modules,
            "issued_at": datetime.utcnow().isoformat(),
            "expires_at": (
                datetime.utcnow() +
                timedelta(hours=self.token_expiry_hours)
            ).isoformat(),
            "nonce": secrets.token_hex(16),  # Anti-replay
            "jti": secrets.token_hex(32)  # Unique token ID
        }
        
        # Sign JWT
        token = jwt.encode(
            payload,
            self.jwt_secret,
            algorithm="HS256"
        )
        
        # Encrypt with AES-256-GCM
        encrypted_token = self._encrypt_token(token)
        
        # Cache nonce (anti-replay)
        self.used_nonces[payload["nonce"]] = time.time()
        
        return {
            "token": encrypted_token,
            "expires_in": self.token_expiry_hours * 3600
        }
    
    def validate_session_token(self, encrypted_token: str) -> Optional[Dict]:
        """
        Validate and decrypt session token
        
        Returns:
            Decoded payload or None if invalid
        """
        try:
            # Decrypt token
            token = self._decrypt_token(encrypted_token)
            
            # Verify JWT
            payload = jwt.decode(
                token,
                self.jwt_secret,
                algorithms=["HS256"]
            )
            
            # Check nonce (anti-replay)
            nonce = payload.get("nonce")
            if nonce in self.used_nonces:
                nonce_time = self.used_nonces[nonce]
                if time.time() - nonce_time > self.nonce_ttl:
                    # Nonce expired, remove from cache
                    del self.used_nonces[nonce]
                else:
                    # Nonce reused = REPLAY ATTACK
                    return None
            
            # Check expiry
            expires_at = datetime.fromisoformat(payload["expires_at"])
            if datetime.utcnow() > expires_at:
                return None
            
            return payload
            
        except Exception:
            return None
    
    def validate_license_against_hardware(
        self,
        license: LicenseKey,
        hardware_fingerprint: str
    ) -> bool:
        """
        Validate license is bound to this hardware
        
        Returns:
            True if hardware matches or within tolerance
        """
        # No hardware bound yet (first validation)
        if license.hardware_id is None:
            return True
        
        # Check if hardware matches
        if license.hardware_id == hardware_fingerprint:
            return True
        
        # MAJ-03 FIX (2026-08-04 audit): hardware mismatch is always denied,
        # regardless of fraud_score. Previously any license with
        # fraud_score < 0.5 could silently re-bind to different hardware —
        # a stolen license just needed a low enough fraud score to defeat
        # the entire point of hardware binding. Re-binding now requires
        # explicit admin action (see routes/admin.py activate/update flow).
        return False
    
    def _encrypt_token(self, token: str) -> str:
        """
        Encrypt token with AES-256-GCM
        
        Returns:
            Base64 encoded (nonce + ciphertext + tag)
        """
        aesgcm = AESGCM(self.encryption_key)
        nonce = os.urandom(12)
        
        # Encrypt
        ciphertext = aesgcm.encrypt(nonce, token.encode(), None)
        
        # Combine nonce + ciphertext
        encrypted = nonce + ciphertext
        
        return base64.b64encode(encrypted).decode()
    
    def _decrypt_token(self, encrypted_token: str) -> str:
        """
        Decrypt token with AES-256-GCM
        
        Returns:
            Original JWT token string
        """
        aesgcm = AESGCM(self.encryption_key)
        
        # Decode base64
        encrypted = base64.b64decode(encrypted_token)
        
        # Extract nonce (first 12 bytes)
        nonce = encrypted[:12]
        ciphertext = encrypted[12:]
        
        # Decrypt
        token_bytes = aesgcm.decrypt(nonce, ciphertext, None)
        
        return token_bytes.decode()
    
    def _derive_encryption_key(self, secret: str) -> bytes:
        """
        Derive 256-bit encryption key from secret
        
        Returns:
            32-byte key
        """
        # SHA-256 hash
        key = hashlib.sha256(secret.encode()).digest()
        
        return key
    
    def cleanup_expired_nonces(self):
        """Remove expired nonces from cache"""
        now = time.time()
        expired = [
            nonce for nonce, timestamp in self.used_nonces.items()
            if now - timestamp > self.nonce_ttl
        ]
        
        for nonce in expired:
            del self.used_nonces[nonce]


async def validate_license_key(
    license_key: str,
    hardware_fingerprint: str,
    db_pool
) -> ValidationResponse:
    """
    Validate license key against database

    This is the CORE validation function called by clients

    Args:
        license_key: Customer's license key
        hardware_fingerprint: Client's hardware ID
        db_pool: unified `Database` abstraction (license_server.db.Database) —
            CRIT-02 FIX (2026-08-04 audit): previously typed/used as a raw
            asyncpg.Pool (acquiring a raw connection before every query), but
            main.py's get_db() has always injected the `Database` wrapper,
            which has no `.acquire()` method — every real call to this
            function raised AttributeError. Kept the parameter name
            `db_pool` for backward compatibility with existing callers.

    Returns:
        ValidationResponse with token or error
    """
    # Query database
    row = await db_pool.fetchrow(
        """
        SELECT * FROM licenses
        WHERE license_key = $1
        """,
        license_key
    )
    
    # License not found
    if not row:
        return ValidationResponse(
            valid=False,
            error_code="LICENSE_NOT_FOUND",
            error_message="Invalid license key"
        )
    
    # Reconstruct license object
    license = LicenseKey(
        license_key=row["license_key"],
        tier=LicenseTier(row["tier"]),
        status=LicenseStatus(row["status"]),
        customer_email=row["customer_email"],
        customer_name=row["customer_name"],
        company_name=row.get("company_name"),
        hardware_id=row.get("hardware_id"),
        hardware_tolerance_score=row.get("hardware_tolerance_score", 0),
        created_at=row["created_at"],
        expires_at=row["expires_at"],
        last_validated_at=row.get("last_validated_at"),
        validation_count=row.get("validation_count", 0),
        max_validations_per_month=row.get("max_validations_per_month"),
        modules=row.get("modules", []),
        blockchain_tx_hash=row.get("blockchain_tx_hash"),
        blockchain_registered=row.get("blockchain_registered", False),
        fraud_score=float(row.get("fraud_score", 0.0)),
        suspension_reason=row.get("suspension_reason")
    )
    
    # Check if license is valid
    if not license.is_valid():
        error_code = "LICENSE_EXPIRED"
        if license.status == LicenseStatus.SUSPENDED:
            error_code = "LICENSE_SUSPENDED"
        elif license.status == LicenseStatus.FRAUD_DETECTED:
            error_code = "FRAUD_DETECTED"
        elif license.status == LicenseStatus.CANCELLED:
            error_code = "LICENSE_CANCELLED"
        
        return ValidationResponse(
            valid=False,
            error_code=error_code,
            error_message=f"License is not active: {license.status.value}"
        )
    
    # Validate hardware binding
    # Use JWT_SECRET_KEY (canonical name); fall back to JWT_SECRET for compat.
    # Never use a hardcoded default — fail loudly if neither is set.
    _jwt_secret = os.getenv("JWT_SECRET_KEY") or os.getenv("JWT_SECRET")
    if not _jwt_secret:
        raise RuntimeError(
            "JWT_SECRET_KEY environment variable not set. "
            "Cannot generate license session tokens without a secret."
        )
    authenticator = LicenseAuthenticator(
        jwt_secret=_jwt_secret,
        token_expiry_hours=int(os.getenv("JWT_EXPIRY_HOURS", "24"))
    )
    
    if not authenticator.validate_license_against_hardware(
        license, hardware_fingerprint
    ):
        return ValidationResponse(
            valid=False,
            error_code="HARDWARE_MISMATCH",
            error_message="License is bound to different hardware"
        )
    
    # Update validation count
    await _increment_validation_count(db_pool, license.license_key)
    
    # Generate session token
    token_data = authenticator.generate_session_token(license)
    
    return ValidationResponse(
        valid=True,
        license_key=license.license_key,
        tier=license.tier,
        expires_at=license.expires_at,
        modules=license.modules,
        session_token=token_data["token"],
        token_expires_in=token_data["expires_in"],
        requires_2fa=license.requires_2fa(hardware_fingerprint)
    )


async def _increment_validation_count(db_pool, license_key: str):
    """Increment validation count and update last_validated_at"""
    await db_pool.execute(
        """
        UPDATE licenses
        SET validation_count = validation_count + 1,
            last_validated_at = NOW()
        WHERE license_key = $1
        """,
        license_key
    )


def generate_session_token(*args, **kwargs):
    """Wrapper for backward compatibility"""
    return validate_license_key(*args, **kwargs)
