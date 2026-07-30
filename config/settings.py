"""
A.B.S.O.L.U.T.E. Settings

Purpose: Centralized configuration management
"""

import os
from typing import Optional
from dataclasses import dataclass


@dataclass
class Settings:
    """Application settings from environment variables"""

    # Application
    APP_NAME: str = os.getenv("APP_NAME", "A.B.S.O.L.U.T.E.")
    APP_ENV: str = os.getenv("APP_ENV", "development")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # API
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    API_RATE_LIMIT: str = os.getenv("API_RATE_LIMIT", "100/minute")

    # Engine
    DEFAULT_QUBITS: int = int(os.getenv("DEFAULT_QUBITS", "1000"))
    ENABLE_SIMD: bool = os.getenv("ENABLE_SIMD", "true").lower() == "true"
    PRECISION: int = int(os.getenv("PRECISION", "20"))

    # Database (for future use)
    DATABASE_URL: Optional[str] = os.getenv("DATABASE_URL")

    # SECURITY: Critical authentication keys
    # PRODUCTION: Must set these in .env file
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    LICENSE_SECRET_KEY: str = os.getenv("LICENSE_SECRET_KEY", "")
    # INT-03: Inter-service HMAC secret (A.B.S.O.L.U.T.E. ↔ holomisha)
    # Generate: python -c "import secrets; print(secrets.token_hex(64))"
    INTER_SERVICE_SECRET: str = os.getenv("INTER_SERVICE_SECRET", "")

    # Redis (for rate limiting)
    # PRODUCTION: Must set REDIS_URL in .env
    REDIS_URL: str = os.getenv("REDIS_URL", "")

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # Charity Allocation
    CHARITY_PERCENTAGE: float = 0.60  # 60% to "Come Back Alive"

    def is_production(self) -> bool:
        """Check if running in production mode"""
        return self.APP_ENV == "production"

    def is_development(self) -> bool:
        """Check if running in development mode"""
        return self.APP_ENV == "development"

    def validate_security_settings(self) -> list:
        """
        Validate that critical security settings are configured.

        Returns:
            List of missing settings (empty if all configured)
        """
        missing = []
        if not self.JWT_SECRET_KEY:
            missing.append("JWT_SECRET_KEY")
        if not self.LICENSE_SECRET_KEY:
            missing.append("LICENSE_SECRET_KEY")
        if not self.INTER_SERVICE_SECRET:
            missing.append("INTER_SERVICE_SECRET")  # INT-03
        if self.is_production() and not self.DATABASE_URL:
            missing.append("DATABASE_URL")
        return missing


# Global settings instance
settings = Settings()
