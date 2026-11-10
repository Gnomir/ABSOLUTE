"""
A.B.S.O.L.U.T.E. License Server - Input Validation

Strict input validation to prevent:
- SQL injection
- XSS attacks
- Buffer overflow
- Parameter tampering

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
import re
import hmac
import hashlib
import os
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class InputValidator:
    """
    Strict input validation for all API inputs
    
    Security-first approach:
    - Whitelist validation (not blacklist)
    - Type enforcement
    - Length limits
    - Character restrictions
    """
    
    # License key format: XXXX-XXXX-XXXX-XXXX (old) or XXXX-XXXX-XXXX-XXXX-SIG (new with HMAC)
    LICENSE_KEY_PATTERN_OLD = re.compile(
        r'^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$'
    )
    LICENSE_KEY_PATTERN_NEW = re.compile(
        r'^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{8}$'
    )
    
    # HMAC secret key (MUST be set via environment variable in production)
    # SECURITY: No default value - signing/verifying raises if not configured.
    #
    # ISS-063 (10.11.2026): this check used to run in the CLASS BODY, so a
    # missing env var turned `import license_server.security.input_validator`
    # itself into a RuntimeError. The import chain
    # `license_server.main` -> `routes.admin` -> here, combined with
    # `app = create_app()` at module scope in main.py, made the whole
    # package unimportable without the secret -- even to read a constant off
    # it. That is what kept the four SecurityHeaders/CSRF tests red after
    # the middleware existed, and why
    # `tests/unit/test_license_server_deep_audit.py:32` carries an
    # `os.environ.setdefault(...)` workaround at the top of the file.
    #
    # The guarantee is unchanged: no default key, and nothing can sign or
    # verify a license key without a configured secret. Only the MOMENT of
    # the failure moved -- from "importing the module" to "actually using
    # the secret".
    LICENSE_SECRET_KEY = os.environ.get('LICENSE_SECRET_KEY')

    @classmethod
    def _secret(cls) -> str:
        """Return the HMAC secret, or raise if it is not configured.

        Reads the class attribute first so an operator (or a test) that sets
        `InputValidator.LICENSE_SECRET_KEY` directly keeps working, then the
        environment -- which also means a secret added to the environment
        after import is picked up instead of being frozen at import time.
        """
        secret = cls.LICENSE_SECRET_KEY or os.environ.get('LICENSE_SECRET_KEY')
        if not secret:
            raise RuntimeError(
                "LICENSE_SECRET_KEY environment variable not set.\n"
                "Generate a secure key with:\n"
                "  python -c 'import secrets; print(secrets.token_hex(32))'\n\n"
                "Add to your .env file:\n"
                "  LICENSE_SECRET_KEY=your_generated_key_here"
            )
        return secret

    # Email validation
    EMAIL_PATTERN = re.compile(
        r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    )
    
    # UUID format
    UUID_PATTERN = re.compile(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
    )
    
    # Allowed tier values
    VALID_TIERS = {'starter', 'professional', 'enterprise', 'unlimited'}
    
    # Maximum lengths - CVE-2026-012
    MAX_EMAIL_LENGTH = 254
    MAX_NAME_LENGTH = 200
    MAX_COMPANY_LENGTH = 300
    MAX_LICENSE_KEY_LENGTH = 100  # CVE-2026-012: Explicit limit
    MAX_HARDWARE_ID_LENGTH = 64  # SHA-256 hex
    
    @classmethod
    def generate_license_key(cls, license_data: Dict) -> str:
        """
        Generate cryptographically signed license key
        
        Format: XXXX-XXXX-XXXX-XXXX-HMACSIG
        Where HMACSIG is first 8 chars of HMAC-SHA256 signature
        
        This prevents:
        - License key forgery (computationally infeasible without secret)
        - Brute-force attacks (HMAC adds cryptographic barrier)
        - Tier manipulation (signature includes tier in calculation)
        """
        import secrets
        
        # Generate random base key (16 chars in 4 groups)
        def generate_random_segment():
            return ''.join(secrets.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') for _ in range(4))
        
        base_key = f"{generate_random_segment()}-{generate_random_segment()}-{generate_random_segment()}-{generate_random_segment()}"
        
        # Create HMAC-SHA256 signature
        tier = license_data.get('tier', 'starter')
        secret = cls._secret()  # ISS-063: raises here if unconfigured
        signature_input = f"{base_key}:{tier}:{secret}"
        signature = hmac.new(
            secret.encode('utf-8'),
            signature_input.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()[:8].upper()
        
        signed_key = f"{base_key}-{signature}"
        
        logger.info(f"Generated signed license key for tier: {tier}")
        return signed_key
    
    @classmethod
    def verify_license_signature(cls, key: str, tier: str) -> Dict[str, Any]:
        """
        Verify HMAC-SHA256 signature on license key
        
        Returns:
            Dict with 'valid', 'error', and 'is_legacy' fields
            - valid: True if signature is correct
            - is_legacy: True if old format (no signature)
        """
        if not isinstance(key, str):
            return {
                "valid": False,
                "error": "License key must be a string",
                "is_legacy": False
            }
        
        parts = key.split('-')
        
        # New format: XXXX-XXXX-XXXX-XXXX-SIG (5 parts)
        if len(parts) == 5:
            base_key = '-'.join(parts[:4])
            provided_signature = parts[4]
            
            # Recalculate signature
            secret = cls._secret()  # ISS-063: raises here if unconfigured
            signature_input = f"{base_key}:{tier}:{secret}"
            expected_signature = hmac.new(
                secret.encode('utf-8'),
                signature_input.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()[:8].upper()
            
            # Constant-time comparison to prevent timing attacks
            if hmac.compare_digest(provided_signature, expected_signature):
                return {
                    "valid": True,
                    "error": None,
                    "is_legacy": False
                }
            else:
                logger.warning(f"Invalid license signature detected: {key[:19]}...")
                return {
                    "valid": False,
                    "error": "Invalid license signature - possible forgery attempt",
                    "is_legacy": False
                }
        
        # Old format: XXXX-XXXX-XXXX-XXXX (4 parts) - LEGACY SUPPORT
        elif len(parts) == 4:
            logger.warning(f"Legacy license key format detected (no signature): {key}")
            return {
                "valid": True,
                "error": None,
                "is_legacy": True,
                "warning": "Legacy format - recommend migration to signed keys"
            }
        
        else:
            return {
                "valid": False,
                "error": "Invalid license key format. Expected: XXXX-XXXX-XXXX-XXXX or XXXX-XXXX-XXXX-XXXX-SIG",
                "is_legacy": False
            }
    
    @classmethod
    def validate_license_key(cls, key: str) -> Dict[str, Any]:
        """Validate license key format (both old and new)"""
        if not isinstance(key, str):
            return {
                "valid": False,
                "error": "License key must be a string"
            }
        
        if len(key) > 100:
            return {
                "valid": False,
                "error": "License key too long"
            }
        
        # Check new format first (with signature)
        if cls.LICENSE_KEY_PATTERN_NEW.match(key):
            return {
                "valid": True,
                "sanitized_key": key.upper().strip(),
                "has_signature": True
            }
        
        # Check old format (legacy support)
        if cls.LICENSE_KEY_PATTERN_OLD.match(key):
            return {
                "valid": True,
                "sanitized_key": key.upper().strip(),
                "has_signature": False,
                "warning": "Legacy format without cryptographic signature"
            }
        
        return {
            "valid": False,
            "error": "Invalid license key format. Expected: XXXX-XXXX-XXXX-XXXX or XXXX-XXXX-XXXX-XXXX-SIG"
        }
    
    @classmethod
    def validate_email(cls, email: str) -> Dict[str, Any]:
        """Validate email address"""
        if not isinstance(email, str):
            return {
                "valid": False,
                "error": "Email must be a string"
            }
        
        if len(email) > cls.MAX_EMAIL_LENGTH:
            return {
                "valid": False,
                "error": f"Email too long (max {cls.MAX_EMAIL_LENGTH})"
            }
        
        if not cls.EMAIL_PATTERN.match(email):
            return {
                "valid": False,
                "error": "Invalid email format"
            }
        
        return {
            "valid": True,
            "sanitized_email": email.lower().strip()
        }
    
    @classmethod
    def validate_tier(cls, tier: str) -> Dict[str, Any]:
        """Validate subscription tier"""
        if not isinstance(tier, str):
            return {
                "valid": False,
                "error": "Tier must be a string"
            }
        
        tier_lower = tier.lower().strip()
        
        if tier_lower not in cls.VALID_TIERS:
            return {
                "valid": False,
                "error": f"Invalid tier. Must be one of: {', '.join(cls.VALID_TIERS)}"
            }
        
        return {
            "valid": True,
            "sanitized_tier": tier_lower
        }
    
    @classmethod
    def validate_uuid(cls, uuid_str: str) -> Dict[str, Any]:
        """Validate UUID format"""
        if not isinstance(uuid_str, str):
            return {
                "valid": False,
                "error": "UUID must be a string"
            }
        
        if not cls.UUID_PATTERN.match(uuid_str):
            return {
                "valid": False,
                "error": "Invalid UUID format"
            }
        
        return {
            "valid": True,
            "sanitized_uuid": uuid_str.lower()
        }
    
    @classmethod
    def validate_name(cls, name: str, field_name: str = "name") -> Dict[str, Any]:
        """Validate customer/company name"""
        if not isinstance(name, str):
            return {
                "valid": False,
                "error": f"{field_name} must be a string"
            }
        
        max_length = cls.MAX_COMPANY_LENGTH if 'company' in field_name.lower() \
            else cls.MAX_NAME_LENGTH
        
        if len(name) > max_length:
            return {
                "valid": False,
                "error": f"{field_name} too long (max {max_length})"
            }
        
        # Use allowlist of permitted characters for names
        # Supports Latin, Cyrillic (Ukrainian/Russian), numbers, and common punctuation
        allowed_pattern = re.compile(
            r'^[a-zA-Zа-яА-ЯіїєґІЇЄҐ0-9\s\-\'.]+$'
        )
        
        if not allowed_pattern.match(name):
            return {
                "valid": False,
                "error": (
                    f"{field_name} contains invalid characters. "
                    "Only letters, numbers, spaces, hyphens, "
                    "and apostrophes are allowed."
                )
            }
        
        return {
            "valid": True,
            "sanitized_name": name.strip()
        }
    
    @classmethod
    def validate_integer(cls, value: Any, min_val: int = 0,
                         max_val: int = 999999999) -> Dict[str, Any]:
        """Validate integer value with range"""
        try:
            int_val = int(value)
        except (ValueError, TypeError):
            return {
                "valid": False,
                "error": "Value must be an integer"
            }
        
        if int_val < min_val or int_val > max_val:
            return {
                "valid": False,
                "error": f"Value must be between {min_val} and {max_val}"
            }
        
        return {
            "valid": True,
            "sanitized_value": int_val
        }
    
    @classmethod
    def validate_hardware_fingerprint(cls, fingerprint: str) -> Dict[str, Any]:
        """Validate hardware fingerprint (SHA-256 hex)"""
        if not isinstance(fingerprint, str):
            return {
                "valid": False,
                "error": "Fingerprint must be a string"
            }
        
        # SHA-256 is 64 hex characters
        if len(fingerprint) != 64:
            return {
                "valid": False,
                "error": "Fingerprint must be 64 characters (SHA-256)"
            }
        
        if not re.match(r'^[0-9a-fA-F]{64}$', fingerprint):
            return {
                "valid": False,
                "error": "Fingerprint must be valid hex"
            }
        
        return {
            "valid": True,
            "sanitized_fingerprint": fingerprint.lower()
        }


# Global validator instance
validator = InputValidator()
