"""
A.B.S.O.L.U.T.E. License Server - Token Validator
===================================================
Local license token validation with offline capability.

This module provides offline-first validation that can work without
server contact. It verifies:
1. Token signature (RSA-4096)
2. Hardware fingerprint binding
3. Local revocation cache
4. Token expiration

For critical infrastructure clients (medical, finance, government),
offline validation ensures continuous operation even when the
central server is unavailable.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: CRITICAL SECURITY
"""

import json
import time
import hashlib
import base64
import logging
from typing import Dict, Optional, List, Any
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# Cryptographic imports
try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.backends import default_backend
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False


@dataclass
class ValidationResult:
    """Result of license token validation."""
    
    valid: bool
    license_key: Optional[str] = None
    error: Optional[str] = None
    
    # Validation details
    offline_capable: bool = False
    token_age_seconds: int = 0
    fingerprint_match: bool = False
    signature_valid: bool = False
    not_revoked: bool = True
    
    # Server sync info
    last_server_sync: Optional[int] = None
    server_sync_required: bool = False
    days_until_sync_required: int = 0
    
    # Metadata
    validation_method: str = "unknown"  # "offline", "online", "hybrid"
    timestamp: int = field(default_factory=lambda: int(time.time()))
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API responses."""
        return {
            "valid": self.valid,
            "license_key": self.license_key,
            "error": self.error,
            "offline_capable": self.offline_capable,
            "token_age_seconds": self.token_age_seconds,
            "fingerprint_match": self.fingerprint_match,
            "signature_valid": self.signature_valid,
            "not_revoked": self.not_revoked,
            "last_server_sync": self.last_server_sync,
            "server_sync_required": self.server_sync_required,
            "days_until_sync_required": self.days_until_sync_required,
            "validation_method": self.validation_method,
            "timestamp": self.timestamp
        }


class TokenValidator:
    """
    Local-first license token validator.
    
    Validation hierarchy:
    1. Local vault verification (offline capable)
    2. Server verification (if online)
    3. Hybrid mode (local + periodic server sync)
    
    For critical infrastructure, the validator defaults to
    "allow" mode when server is unavailable but local
    verification passes.
    """
    
    # Configuration
    MAX_TOKEN_AGE_SECONDS = 30 * 24 * 3600  # 30 days
    SERVER_SYNC_INTERVAL = 7 * 24 * 3600    # 7 days
    GRACE_PERIOD_SECONDS = 3 * 24 * 3600    # 3 days after sync due
    
    def __init__(self, vault=None):
        """
        Initialize token validator.
        
        Args:
            vault: LocalVault instance (created if not provided)
        """
        if not CRYPTO_AVAILABLE:
            raise RuntimeError("cryptography package required for TokenValidator")
        
        if vault is None:
            from license_server.local_vault import get_vault
            self.vault = get_vault()
        else:
            self.vault = vault
        
        self._last_server_sync: Optional[int] = None
        self._revocation_list: List[str] = []
    
    def validate(
        self,
        require_server_sync: bool = False,
        allow_offline: bool = True
    ) -> ValidationResult:
        """
        Validate license token.
        
        Args:
            require_server_sync: If True, fail if server sync is overdue
            allow_offline: If True, allow validation without server
            
        Returns:
            ValidationResult with validation details
        """
        result = ValidationResult(
            valid=False,
            validation_method="offline" if allow_offline else "online"
        )
        
        # Step 1: Check vault initialization
        status = self.vault.get_status()
        if not status.get("initialized"):
            result.error = "Vault not initialized - license activation required"
            return result
        
        # Step 2: Verify hardware fingerprint
        fingerprint_result = self._verify_fingerprint()
        result.fingerprint_match = fingerprint_result.get("match", False)
        
        if not result.fingerprint_match:
            result.error = fingerprint_result.get("error", "Hardware fingerprint mismatch")
            result.offline_capable = False
            return result
        
        # Step 3: Verify token signature
        signature_result = self._verify_token_signature()
        result.signature_valid = signature_result.get("valid", False)
        result.license_key = signature_result.get("license_key")
        result.token_age_seconds = signature_result.get("age_seconds", 0)
        
        if not result.signature_valid:
            result.error = signature_result.get("error", "Invalid token signature")
            return result
        
        # Step 4: Check token age
        if result.token_age_seconds > self.MAX_TOKEN_AGE_SECONDS:
            result.error = f"Token expired (age: {result.token_age_seconds // 86400} days)"
            result.server_sync_required = True
            return result
        
        # Step 5: Check local revocation cache
        if result.license_key:
            result.not_revoked = not self.vault._is_revoked(result.license_key)
        else:
            result.not_revoked = False
        
        if not result.not_revoked:
            result.error = "License has been revoked"
            return result
        
        # Step 6: Check server sync status
        sync_status = self._check_sync_status()
        result.last_server_sync = sync_status.get("last_sync")
        result.server_sync_required = sync_status.get("sync_required", False)
        result.days_until_sync_required = sync_status.get("days_until_required", 0)
        
        # Step 7: Determine final validity
        if require_server_sync and result.server_sync_required:
            if result.days_until_sync_required < -self.GRACE_PERIOD_SECONDS // 86400:
                result.error = "Server sync overdue - online verification required"
                return result
        
        # All checks passed
        result.valid = True
        result.offline_capable = allow_offline
        
        return result
    
    def _verify_fingerprint(self) -> Dict[str, Any]:
        """Verify hardware fingerprint matches current machine."""
        from license_server.fingerprint import HardwareFingerprint
        
        # Load stored fingerprint
        stored = self.vault._load_file(self.vault.FINGERPRINT_FILE)
        if not stored:
            return {"match": False, "error": "No stored fingerprint"}
        
        # Generate current fingerprint
        fp_gen = HardwareFingerprint()
        current = fp_gen.generate_fingerprint()
        
        if current == stored.strip():
            return {"match": True}
        
        # Check for minor hardware changes
        stored_details = self.vault._load_file("fingerprint_details.json")
        if stored_details:
            try:
                old_details = json.loads(stored_details)
                current_details = fp_gen.get_fingerprint_details()
                change_score = fp_gen.calculate_change_score(old_details, current_details)
                decision = fp_gen.is_change_legitimate(change_score)
                
                if decision == "allow":
                    # Update fingerprint for minor changes
                    self.vault._store_file(self.vault.FINGERPRINT_FILE, current)
                    self.vault._store_file(
                        "fingerprint_details.json",
                        json.dumps(current_details, indent=2)
                    )
                    return {"match": True, "updated": True}
                else:
                    return {
                        "match": False,
                        "error": f"Hardware change detected (score={change_score})",
                        "change_score": change_score
                    }
            except Exception as e:
                logger.error(f"Error checking hardware change: {e}")
        
        return {"match": False, "error": "Fingerprint mismatch"}
    
    def _verify_token_signature(self) -> Dict[str, Any]:
        """Verify license token signature."""
        token_data = self.vault._load_file(self.vault.TOKEN_FILE)
        if not token_data:
            return {"valid": False, "error": "No token found"}
        
        try:
            token = json.loads(token_data)
            
            # Extract components
            public_key_pem = token.get("public_key")
            signature_b64 = token.get("signature")
            license_key = token.get("license_key")
            created_at = token.get("created_at", 0)
            
            if not all([public_key_pem, signature_b64, license_key]):
                return {"valid": False, "error": "Token missing required fields"}
            
            # Reconstruct signed payload
            payload = {k: v for k, v in token.items() if k != "signature"}
            canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'))
            
            # Verify signature (CRYPTO_AVAILABLE checked at class init)
            if not CRYPTO_AVAILABLE:
                return {"valid": False, "error": "Cryptography not available"}
            
            public_key = serialization.load_pem_public_key(
                public_key_pem.encode(),
                backend=default_backend()
            )
            
            signature = base64.b64decode(signature_b64)
            public_key.verify(
                signature,
                canonical.encode(),
                padding.PKCS1v15(),
                hashes.SHA256()
            )
            
            # Calculate age
            age_seconds = int(time.time()) - created_at
            
            return {
                "valid": True,
                "license_key": license_key,
                "age_seconds": age_seconds,
                "created_at": created_at
            }
            
        except Exception as e:
            return {"valid": False, "error": f"Signature verification failed: {str(e)}"}
    
    def _check_sync_status(self) -> Dict[str, Any]:
        """Check if server sync is required."""
        # Load last sync timestamp from revocation cache
        cache_data = self.vault._load_file(self.vault.REVOCATION_FILE)
        
        if cache_data:
            try:
                cache = json.loads(cache_data)
                last_sync = cache.get("timestamp", 0)
                self._last_server_sync = last_sync
                
                age_seconds = int(time.time()) - last_sync
                sync_required = age_seconds > self.SERVER_SYNC_INTERVAL
                days_until_required = max(0, (self.SERVER_SYNC_INTERVAL - age_seconds) // 86400)
                
                return {
                    "last_sync": last_sync,
                    "sync_required": sync_required,
                    "days_until_required": days_until_required,
                    "sync_overdue_days": max(0, (age_seconds - self.SERVER_SYNC_INTERVAL) // 86400)
                }
            except Exception as e:
                logger.error(f"Error checking sync status: {e}")
        
        # No sync record - sync required immediately
        return {
            "last_sync": None,
            "sync_required": True,
            "days_until_required": 0,
            "sync_overdue_days": -1
        }
    
    def update_from_server(
        self,
        revocation_list: List[str],
        server_signature: str,
        timestamp: int
    ) -> bool:
        """
        Update validator state from server response.
        
        Called after successful server sync to update:
        - Revocation list
        - Last sync timestamp
        
        Args:
            revocation_list: List of revoked license keys
            server_signature: Server's signature over the data
            timestamp: Server timestamp
            
        Returns:
            bool: True if update successful
        """
        self._revocation_list = revocation_list
        self._last_server_sync = timestamp
        
        return self.vault.update_revocation_cache(
            revoked_keys=revocation_list,
            server_signature=server_signature,
            timestamp=timestamp
        )
    
    def get_validation_summary(self) -> Dict[str, Any]:
        """
        Get comprehensive validation summary for diagnostics.
        
        Returns:
            Dict with full validation status
        """
        result = self.validate(allow_offline=True)
        
        return {
            "validation": result.to_dict(),
            "vault_status": self.vault.get_status(),
            "configuration": {
                "max_token_age_days": self.MAX_TOKEN_AGE_SECONDS // 86400,
                "sync_interval_days": self.SERVER_SYNC_INTERVAL // 86400,
                "grace_period_days": self.GRACE_PERIOD_SECONDS // 86400
            }
        }


# =============================================================================
# Module-level convenience functions
# =============================================================================

_validator_instance: Optional[TokenValidator] = None


def get_validator(vault=None) -> TokenValidator:
    """Get or create the singleton TokenValidator instance."""
    global _validator_instance
    if _validator_instance is None:
        _validator_instance = TokenValidator(vault)
    return _validator_instance


def validate_license_offline() -> Dict[str, Any]:
    """
    Quick offline license validation.
    
    Returns:
        Dict with validation result
    """
    validator = get_validator()
    result = validator.validate(allow_offline=True)
    return result.to_dict()


def validate_license_online(
    server_revocation_list: Optional[List[str]] = None,
    server_signature: Optional[str] = None,
    server_timestamp: Optional[int] = None
) -> Dict[str, Any]:
    """
    Validate with optional server sync.
    
    Args:
        server_revocation_list: Latest revocation list from server
        server_signature: Server's signature
        server_timestamp: Server timestamp
        
    Returns:
        Dict with validation result
    """
    validator = get_validator()
    
    # Update from server if provided
    if server_revocation_list is not None:
        validator.update_from_server(
            revocation_list=server_revocation_list,
            server_signature=server_signature or "",
            timestamp=server_timestamp or int(time.time())
        )
    
    result = validator.validate(require_server_sync=False, allow_offline=True)
    return result.to_dict()
