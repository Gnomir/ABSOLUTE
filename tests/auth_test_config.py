import os
from typing import Dict, Any

# Authentication test configuration
TEST_AUTH_CONFIG = {
    "SECRET_KEY": "test_secret_key_for_testing",
    "ALGORITHM": "HS256",
    "ACCESS_TOKEN_EXPIRE_MINUTES": 15,
    "REFRESH_TOKEN_EXPIRE_DAYS": 7,
    "TEST_ADMIN_USERNAME": "admin",
    "TEST_ADMIN_PASSWORD": "admin123",
    "TEST_SUPERADMIN_USERNAME": "superadmin",
    "TEST_SUPERADMIN_PASSWORD": "superadmin123"
}

# Database test configuration
TEST_DB_CONFIG = {
    "DATABASE_URL": "sqlite+aiosqlite:///./test.db",
    "TESTING": True,
    "ECHO": False
}

# Security test configuration
SECURITY_TEST_CONFIG = {
    "MAX_LOGIN_ATTEMPTS": 5,
    "LOCKOUT_DURATION_MINUTES": 15,
    "PASSWORD_MIN_LENGTH": 8,
    "PASSWORD_REQUIRE_UPPERCASE": True,
    "PASSWORD_REQUIRE_LOWERCASE": True,
    "PASSWORD_REQUIRE_DIGITS": True,
    "PASSWORD_REQUIRE_SPECIAL_CHARS": True
}

# JWT test configuration
JWT_TEST_CONFIG = {
    "VALID_TOKEN_PAYLOAD": {
        "sub": "testuser",
        "role": "admin",
        "exp": 1640995200  # Fixed expiration timestamp for testing
    },
    "EXPIRED_TOKEN_PAYLOAD": {
        "sub": "testuser",
        "role": "admin",
        "exp": 1  # Very old timestamp
    },
    "INVALID_SIGNATURE_TOKEN": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ0ZXN0dXNlciIsInJvbGUiOiJhZG1pbiJ9.invalid_signature"
}
