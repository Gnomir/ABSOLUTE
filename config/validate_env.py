"""
Environment Variable Validation

Validates that all required environment variables are set before
application startup. Prevents silent misconfiguration in production.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Security: CRITICAL - Must run before any service initialization
"""
import os
import sys
from typing import List


# Required environment variables for production
REQUIRED_VARS: List[str] = [
    'JWT_SECRET_KEY',
    'LICENSE_SECRET_KEY',
    'CREDENTIAL_ENCRYPTION_KEY',
]

# Optional but recommended variables
RECOMMENDED_VARS: List[str] = [
    'DATABASE_URL',
    'REDIS_HOST',
    'ALLOWED_ORIGINS',
    'CSRF_SECRET_KEY',
]


def validate_environment(strict: bool = True) -> None:
    """
    Validate that required environment variables are set

    Args:
        strict: If True, exit on missing vars. If False, just warn.

    Raises:
        RuntimeError: If strict=True and required vars are missing
    """
    missing_required = [
        var for var in REQUIRED_VARS if not os.getenv(var)
    ]

    missing_recommended = [
        var for var in RECOMMENDED_VARS if not os.getenv(var)
    ]

    if missing_required:
        error_msg = (
            "CRITICAL: Missing required environment variables:\n"
            f"  {', '.join(missing_required)}\n\n"
            "These MUST be set before starting the application.\n"
            "See .env.example for configuration.\n\n"
            "Quick setup:\n"
            "  python -c 'import secrets; "
            "print(\"JWT_SECRET=\" + secrets.token_hex(32))' >> .env\n"
            "  python -c 'import secrets; "
            "print(\"LICENSE_SECRET_KEY=\" + secrets.token_hex(32))' >> .env"
        )

        if strict:
            raise RuntimeError(error_msg)
        else:
            print(f"WARNING: {error_msg}", file=sys.stderr)

    if missing_recommended:
        print(
            f"RECOMMENDED: Consider setting: {', '.join(missing_recommended)}",
            file=sys.stderr
        )

    # Validate specific variable formats
    _validate_variable_formats()


def _validate_variable_formats() -> None:
    """Validate that environment variables have correct formats"""

    # JWT_SECRET_KEY should be at least 64 characters (token_hex(64))
    jwt_secret = os.getenv('JWT_SECRET_KEY')
    if jwt_secret and len(jwt_secret) < 32:
        print(
            "WARNING: JWT_SECRET_KEY should be at least "
            "64 characters for security",
            file=sys.stderr
        )

    # LICENSE_SECRET_KEY should be at least 32 characters
    license_key = os.getenv('LICENSE_SECRET_KEY')
    if license_key and len(license_key) < 32:
        print(
            "WARNING: LICENSE_SECRET_KEY should be at least 32 characters",
            file=sys.stderr
        )

    # CREDENTIAL_ENCRYPTION_KEY must decode to exactly 32 bytes (AES-256) --
    # api/utils/credential_vault.py raises at first use if this is wrong,
    # but a startup warning surfaces the misconfiguration before a client
    # ever tries to save a BYOK key.
    cred_key = os.getenv('CREDENTIAL_ENCRYPTION_KEY')
    if cred_key:
        try:
            if len(bytes.fromhex(cred_key)) != 32:
                print(
                    "WARNING: CREDENTIAL_ENCRYPTION_KEY must decode to "
                    "exactly 32 bytes (64 hex characters) for AES-256",
                    file=sys.stderr
                )
        except ValueError:
            print(
                "WARNING: CREDENTIAL_ENCRYPTION_KEY must be a hex-encoded "
                "string",
                file=sys.stderr
            )

    # CA-003 FIX: DATABASE_URL must not contain placeholder passwords
    # This prevents accidental deployment with default credentials
    db_url = os.getenv('DATABASE_URL', '')
    if db_url:
        # Check for known placeholder passwords
        _placeholders = [
            'CHANGE_ME_IN_PRODUCTION',
            'your_password_here',
            'password123',
            'example_password',
        ]
        for placeholder in _placeholders:
            if placeholder in db_url:
                raise ValueError(
                    f"DATABASE_URL contains placeholder password '{placeholder}'. "
                    f"Please set a secure password before deployment."
                )

    # DATABASE_URL should not contain known-weak passwords.
    # Check for the password *field* (:pwd@) to avoid false positives when
    # a real password happens to contain the word "password" (e.g. dev defaults).
    _known_weak = [':password@', ':changeme@',
                   ':secret@', ':admin@', ':12345@']
    if db_url and any(w in db_url.lower() for w in _known_weak):
        is_production = os.getenv('ABSOLUTE_ENV', '').lower() == 'production'
        level = "CRITICAL" if is_production else "WARNING"
        print(
            f"{level}: DATABASE_URL contains a known weak/default password!",
            file=sys.stderr
        )


if __name__ == "__main__":
    # Run validation when executed directly
    try:
        validate_environment(strict=True)
        print("✅ Environment validation passed")
    except RuntimeError as e:
        print(f"❌ Environment validation failed:\n{e}", file=sys.stderr)
        sys.exit(1)
