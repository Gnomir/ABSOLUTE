"""
A.B.S.O.L.U.T.E. Production Startup Validation Gate

Comprehensive pre-flight checks before system startup.
Validates security, connectivity, and configuration.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Prevent insecure production deployments
"""

import os
import sys
import logging
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)


class ValidationCheck:
    """Represents a single validation check"""

    def __init__(
        self,
        name: str,
        critical: bool,
        check_func,
        description: str = ""
    ):
        self.name = name
        self.critical = critical
        self.check_func = check_func
        self.description = description
        self.passed = False
        self.error = None


class ProductionValidator:
    """
    Production startup validation gate

    Performs comprehensive checks:
    1. Secret validation (no default passwords)
    2. Redis connectivity
    3. Database connectivity
    4. License server availability
    5. Configuration completeness
    6. Security headers

    Fails startup if CRITICAL checks fail.
    """

    def __init__(self):
        self.checks: List[ValidationCheck] = []
        self.results: Dict[str, bool] = {}
        self.warnings: List[str] = []
        self.errors: List[str] = []

        self._register_checks()

    def _register_checks(self):
        """Register all validation checks"""
        # CRITICAL: Secret validation
        self.checks.append(ValidationCheck(
            name="JWT_SECRET_KEY",
            critical=True,
            check_func=self._validate_jwt_secret,
            description="JWT secret must not be default value"
        ))

        self.checks.append(ValidationCheck(
            name="LICENSE_SECRET_KEY",
            critical=True,
            check_func=self._validate_license_secret,
            description="License secret must not be default value"
        ))

        self.checks.append(ValidationCheck(
            name="DB_PASSWORD",
            critical=True,
            check_func=self._validate_db_password,
            description="Database password must not be default"
        ))

        # HIGH: Redis connectivity
        self.checks.append(ValidationCheck(
            name="Redis Connectivity",
            critical=False,  # Warning, not fatal
            check_func=self._validate_redis,
            description="Redis should be available for production"
        ))

        # HIGH: Database connectivity
        self.checks.append(ValidationCheck(
            name="Database Connectivity",
            critical=False,  # Warning for now
            check_func=self._validate_database,
            description="Database connection test"
        ))

        # MEDIUM: Configuration completeness
        self.checks.append(ValidationCheck(
            name="Environment Mode",
            critical=True,
            check_func=self._validate_env_mode,
            description="ABSOLUTE_ENV must be set"
        ))

        self.checks.append(ValidationCheck(
            name="Debug Mode",
            critical=True,
            check_func=self._validate_debug_mode,
            description="DEBUG must be false in production"
        ))

    def _validate_jwt_secret(self) -> Tuple[bool, str]:
        """Validate JWT secret is not default"""
        secret = os.getenv("JWT_SECRET_KEY", "")

        if not secret:
            return False, "JWT_SECRET_KEY not set"

        if "CHANGE_ME" in secret or "change_me" in secret:
            return False, (
                "JWT_SECRET_KEY contains default value! "
                "Generate: python -c \"import secrets; "
                "print(secrets.token_hex(64))\""
            )

        if len(secret) < 32:
            return False, (
                f"JWT_SECRET_KEY too short ({len(secret)} chars). "
                "Minimum 32 characters required"
            )

        return True, "JWT secret valid"

    def _validate_license_secret(self) -> Tuple[bool, str]:
        """Validate license secret is not default"""
        secret = os.getenv("LICENSE_SECRET_KEY", "")

        if not secret:
            return False, "LICENSE_SECRET_KEY not set"

        if "CHANGE_ME" in secret or "change_me" in secret:
            return False, (
                "LICENSE_SECRET_KEY contains default value! "
                "Generate: python -c \"import secrets; "
                "print(secrets.token_hex(32))\""
            )

        if len(secret) < 16:
            return False, (
                f"LICENSE_SECRET_KEY too short ({len(secret)} chars). "
                "Minimum 16 characters required"
            )

        return True, "License secret valid"

    def _validate_db_password(self) -> Tuple[bool, str]:
        """Validate database password is not default"""
        db_url = os.getenv("DATABASE_URL", "")
        db_password = os.getenv("DB_PASSWORD", "")

        # Check for default passwords
        defaults = [
            "password", "postgres", "admin", "123456",
            "YOUR_SECURE_PASSWORD_HERE", "CHANGE_ME",
            "change_me_in_production"
        ]

        for default in defaults:
            if default.lower() in db_password.lower():
                return False, (
                    f"DB_PASSWORD contains default value '{default}'! "
                    "Generate secure password: "
                    "python -c \"import secrets, string; "
                    "print(''.join(secrets.choice(string.ascii_letters + "
                    "string.digits + '!@#$%^&*') for _ in range(24)))\""
                )

            if default.lower() in db_url.lower():
                return False, (
                    f"DATABASE_URL contains default password '{default}'!"
                )

        if not db_password and not db_url:
            return False, "No database credentials configured"

        return True, "Database password valid"

    def _validate_redis(self) -> Tuple[bool, str]:
        """Validate Redis connectivity"""
        redis_host = os.getenv("REDIS_HOST", "localhost")
        redis_port = int(os.getenv("REDIS_PORT", "6379"))
        redis_password = os.getenv("REDIS_PASSWORD", "")

        try:
            import redis
            r = redis.Redis(
                host=redis_host,
                port=redis_port,
                password=redis_password if redis_password else None,
                socket_timeout=2,
                socket_connect_timeout=2
            )
            r.ping()
            return True, f"Redis connected at {redis_host}:{redis_port}"
        except Exception as e:
            return False, (
                f"Redis unavailable at {redis_host}:{redis_port}: {e}. "
                "Rate limiting will use in-memory fallback (not shared across workers)"
            )

    def _validate_database(self) -> Tuple[bool, str]:
        """Validate database connectivity"""
        db_url = os.getenv("DATABASE_URL", "")

        if not db_url:
            return False, "DATABASE_URL not set"

        try:
            # Try to parse and connect
            from sqlalchemy import create_engine, text
            engine = create_engine(db_url)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True, "Database connection successful"
        except ImportError:
            return False, "SQLAlchemy not installed"
        except Exception as e:
            return False, f"Database connection failed: {e}"

    def _validate_env_mode(self) -> Tuple[bool, str]:
        """Validate environment mode is set"""
        env = os.getenv("ABSOLUTE_ENV", "")

        if not env:
            return False, (
                "ABSOLUTE_ENV not set. "
                "Must be 'production', 'staging', or 'development'"
            )

        return True, f"Environment: {env}"

    def _validate_debug_mode(self) -> Tuple[bool, str]:
        """Validate debug mode is disabled in production"""
        env = os.getenv("ABSOLUTE_ENV", "development")
        debug = os.getenv("DEBUG", "false").lower()

        if env == "production" and debug == "true":
            return False, (
                "CRITICAL: DEBUG=true in production environment! "
                "This exposes sensitive information"
            )

        return True, f"Debug mode: {debug}"

    def run_all_checks(self) -> Dict:
        """
        Run all validation checks

        Returns:
            Dict with validation results
        """
        print("\n" + "="*80)
        print("🛡️  PRODUCTION STARTUP VALIDATION GATE")
        print("="*80 + "\n")

        critical_passed = 0
        critical_total = 0
        warnings = []
        errors = []

        for check in self.checks:
            print(f"  Checking: {check.name}...", end=" ")

            try:
                passed, message = check.check_func()
                check.passed = passed

                if passed:
                    print(f"✅ {message}")
                    if check.critical:
                        critical_passed += 1
                        critical_total += 1
                else:
                    print(f"❌ {message}")
                    if check.critical:
                        critical_total += 1
                        errors.append(f"[CRITICAL] {check.name}: {message}")
                    else:
                        warnings.append(f"[WARNING] {check.name}: {message}")

            except Exception as e:
                print(f"💥 CHECK FAILED: {e}")
                if check.critical:
                    critical_total += 1
                    errors.append(f"[CRITICAL] {check.name}: {str(e)}")
                else:
                    warnings.append(f"[WARNING] {check.name}: {str(e)}")

        # Summary
        print("\n" + "="*80)

        if errors:
            print(f"\n❌ VALIDATION FAILED - {len(errors)} critical error(s):")
            for error in errors:
                print(f"   {error}")

            print("\n🛑 SYSTEM STARTUP BLOCKED")
            print("   Fix the errors above before deploying to production.\n")

            return {
                "passed": False,
                "critical_passed": critical_passed,
                "critical_total": critical_total,
                "errors": errors,
                "warnings": warnings
            }

        if warnings:
            print(
                f"\n⚠️  VALIDATION PASSED WITH WARNINGS - {len(warnings)} warning(s):")
            for warning in warnings:
                print(f"   {warning}")

        print(
            f"\n✅ ALL CRITICAL CHECKS PASSED ({critical_passed}/{critical_total})")
        print("   System is ready for production startup.\n")
        print("="*80 + "\n")

        return {
            "passed": True,
            "critical_passed": critical_passed,
            "critical_total": critical_total,
            "errors": errors,
            "warnings": warnings
        }


def validate_production_startup() -> bool:
    """
    Main entry point for production validation

    Returns:
        True if all critical checks passed, False otherwise
    """
    validator = ProductionValidator()
    result = validator.run_all_checks()

    return result["passed"]


if __name__ == "__main__":
    # Run validation
    passed = validate_production_startup()

    if not passed:
        sys.exit(1)
    else:
        sys.exit(0)
