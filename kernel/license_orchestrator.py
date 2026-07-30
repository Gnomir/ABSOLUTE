"""
A.B.S.O.L.U.T.E. License Orchestrator

Centralized license validation and management for KERNEL.
Integrates with license_server.validation_client for comprehensive
license verification with caching and offline support.

Features:
- 24-hour validation caching
- Hardware fingerprint verification
- Qubit limit enforcement per tier
- Usage tracking and reporting
- Offline mode with graceful degradation

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
import os
import time
import logging
from typing import Dict, Optional
from .types import LicenseTier, ValidationResult
from utils.bounded_collections import BoundedDict

logger = logging.getLogger(__name__)


class LicenseOrchestrator:
    """
    Central license validation orchestrator for A.B.S.O.L.U.T.E.

    Responsibilities:
    1. Validate license keys against license server
    2. Cache validation results (24-hour TTL)
    3. Enforce qubit limits per license tier
    4. Track license usage statistics
    5. Support offline validation mode

    Usage:
        orchestrator = LicenseOrchestrator()
        result = await orchestrator.validate("ABS-ENT-2026-XXXX")
        if result.is_valid:
            # Proceed with computation
            pass
    """

    def __init__(
        self,
        validation_server_url: Optional[str] = None,
        cache_ttl_hours: int = 24,
        offline_mode: bool = False
    ):
        """
        Initialize License Orchestrator

        Args:
            validation_server_url: License server URL
            cache_ttl_hours: Cache validity period (default 24h)
            offline_mode: Enable offline validation
        """
        self.validation_server = validation_server_url or os.getenv(
            "ABSOLUTE_LICENSE_SERVER",
            "https://license.absolute-quantum.com"
        )
        self.cache_ttl_seconds = cache_ttl_hours * 3600
        self.offline_mode = offline_mode

        # M-020 FIX: BoundedDict prevents unbounded growth.
        # Previously plain dict() — each validated license added an entry
        # that was never evicted, growing to 100K+ entries over time.
        # Max 10,000 licenses, LRU eviction, TTL matches cache_ttl_seconds.
        self._validation_cache: BoundedDict = BoundedDict(
            max_size=10_000,
            eviction_policy="lru",
            ttl_seconds=self.cache_ttl_seconds
        )

        # Usage tracking (bounded; unlimited licenses can't exhaust RAM)
        self._usage_stats: BoundedDict = BoundedDict(
            max_size=10_000,
            eviction_policy="lru"
        )

        logger.info(
            f"LicenseOrchestrator initialized: "
            f"server={self.validation_server}, "
            f"cache_ttl={cache_ttl_hours}h, "
            f"offline={offline_mode}"
        )

    async def validate(
        self,
        license_key: str,
        hardware_id: Optional[str] = None
    ) -> ValidationResult:
        """
        Validate license key with caching

        Args:
            license_key: Customer's license key
            hardware_id: Hardware fingerprint (auto-generated if None)

        Returns:
            ValidationResult with license details
        """
        # Check cache first
        cached = self._check_cache(license_key)
        if cached:
            logger.debug(f"License cache HIT: {license_key[:8]}...")

            # C-006 FIX: Verify the session has not expired even when cached.
            # The cache TTL protects against stale data but session_expires_at
            # can be shorter than cache_ttl — e.g., a 1-hour session cached
            # for 24 hours would be accepted long after it expired.
            if cached.session_expires_at is not None:
                if time.time() > cached.session_expires_at:
                    logger.warning(
                        "Cached license session expired for %s..., "
                        "invalidating cache entry",
                        license_key[:8]
                    )
                    try:
                        del self._validation_cache[license_key]
                    except KeyError:
                        pass
                    # Fall through to re-validate with server
                    cached = None

            # H-015 FIX: Enforce hardware ID binding when hardware_id is
            # supplied by the caller. A license validated on hardware A must
            # NOT be accepted on hardware B (prevents license sharing).
            if cached and hardware_id and cached.hardware_id:
                if cached.hardware_id != hardware_id:
                    logger.warning(
                        "Hardware ID mismatch for %s...: "
                        "expected=%s, got=%s",
                        license_key[:8],
                        cached.hardware_id[:8],
                        hardware_id[:8]
                    )
                    return ValidationResult(
                        is_valid=False,
                        tier=LicenseTier.STARTER,
                        max_qubits=0,
                        session_token=None,
                        session_expires_at=None,
                        hardware_id=hardware_id,
                        error="Hardware ID mismatch — license bound to different machine"
                    )

            if cached:
                return cached

        # Cache miss - perform validation
        logger.info(f"License cache MISS: {license_key[:8]}..., validating...")

        try:
            result = await self._validate_with_server(
                license_key,
                hardware_id
            )

            # Cache valid results
            if result.is_valid:
                self._update_cache(license_key, result)
                logger.info(
                    f"License VALID: {license_key[:8]}..., "
                    f"tier={result.tier.value}"
                )
            else:
                logger.warning(
                    f"License INVALID: {license_key[:8]}..., "
                    f"error={result.error}"
                )

            return result

        except Exception as e:
            logger.critical(
                f"License validation CRITICAL failure: {e}",
                exc_info=True
            )

            # FAIL CLOSED: Deny access on validation error
            return ValidationResult(
                is_valid=False,
                tier=LicenseTier.STARTER,
                max_qubits=0,
                session_token=None,
                session_expires_at=None,
                hardware_id=hardware_id,
                error=f"Validation service unavailable: {str(e)}"
            )

    def _check_cache(self, license_key: str) -> Optional[ValidationResult]:
        """
        Check if license validation is cached and not expired.

        M-020 FIX: BoundedDict handles TTL and size limits automatically.
        No manual timestamp tracking needed - BoundedDict manages expiration.
        """
        if license_key not in self._validation_cache:
            return None

        # BoundedDict.get() checks TTL automatically
        result = self._validation_cache.get(license_key)
        if result is None:
            return None

        return result

    def invalidate(self, license_key: str) -> None:
        """
        Immediately remove a license from the kernel validation cache.

        The kernel uses a 24-hour TTL. Without explicit invalidation, a
        revoked license would remain valid in kernel computations for up to
        24 hours after suspension — creating a zombie-license window.
        Call this alongside LicenseValidator.invalidate_license() to close
        both cache layers simultaneously.
        """
        try:
            del self._validation_cache[license_key]
            logger.info(
                "Kernel license cache invalidated: %s...", license_key[:8]
            )
        except KeyError:
            pass

    def _update_cache(
        self,
        license_key: str,
        result: ValidationResult
    ):
        """
        Update validation cache with new result.

        M-020 FIX: BoundedDict handles max_size and LRU eviction.
        No manual timestamp tracking - BoundedDict manages expiration.
        """
        # Store only the result, BoundedDict tracks insertion time
        self._validation_cache[license_key] = result

    async def _validate_with_server(
        self,
        license_key: str,
        hardware_id: Optional[str] = None
    ) -> ValidationResult:
        """
        Validate license against license server

        Args:
            license_key: License key to validate
            hardware_id: Hardware fingerprint

        Returns:
            ValidationResult with license details
        """
        try:
            from license_server.validation_client import (
                LicenseValidationClient
            )

            # Create validation client
            client = LicenseValidationClient(
                license_key=license_key,
                validation_server=self.validation_server,
                hardware_id=hardware_id,
                offline_mode=self.offline_mode
            )

            # Perform validation
            validation_result = client.validate()

            # Convert to our ValidationResult type
            if validation_result.is_valid:
                # Parse tier from string
                tier = LicenseTier(validation_result.tier.lower())

                return ValidationResult(
                    is_valid=True,
                    tier=tier,
                    max_qubits=validation_result.max_qubits,
                    session_token=validation_result.session_token,
                    session_expires_at=validation_result.session_expires_at,
                    hardware_id=validation_result.hardware_id
                )
            else:
                return ValidationResult(
                    is_valid=False,
                    tier=LicenseTier.STARTER,
                    max_qubits=0,
                    session_token=None,
                    session_expires_at=None,
                    hardware_id=validation_result.hardware_id,
                    error=validation_result.error
                )

        except ImportError:
            # CRITICAL FIX: License server is MANDATORY
            # REMOVED: Development mode bypass (allowed ALL licenses!)
            logger.critical(
                "LicenseValidationClient not available. "
                "License validation DENIED. "
                "Install license_server package."
            )

            # FAIL CLOSED: Deny access
            return ValidationResult(
                is_valid=False,
                tier=LicenseTier.STARTER,
                max_qubits=0,
                session_token=None,
                session_expires_at=None,
                hardware_id=None,
                error="License validation service unavailable"
            )

        except Exception as e:
            logger.error(f"License server validation failed: {e}")
            raise

    def check_qubit_limit(
        self,
        license_key: str,
        requested_qubits: int
    ) -> Dict:
        """
        Check if requested qubits are within license limits

        Args:
            license_key: License key
            requested_qubits: Number of qubits requested

        Returns:
            Dict with allowed status and details
        """
        cached = self._check_cache(license_key)

        if not cached:
            return {
                "allowed": False,
                "error": "License not validated",
                "requires_validation": True
            }

        if not cached.is_valid:
            return {
                "allowed": False,
                "error": f"Invalid license: {cached.error}"
            }

        # Check qubit limit
        if requested_qubits > cached.max_qubits:
            return {
                "allowed": False,
                "error": (
                    f"Requested {requested_qubits:,} qubits exceeds "
                    f"license limit of {cached.max_qubits:,}"
                ),
                "license_valid": True,
                "qubit_limit_exceeded": True,
                "current_tier": cached.tier.value,
                "upgrade_required": True
            }

        return {
            "allowed": True,
            "license_valid": True,
            "tier": cached.tier.value,
            "max_qubits": cached.max_qubits,
            "requested_qubits": requested_qubits
        }

    def record_usage(self, license_key: str, computation: Dict):
        """
        Record license usage statistics

        Args:
            license_key: License key
            computation: Computation details dict
        """
        if license_key not in self._usage_stats:
            self._usage_stats[license_key] = {
                "total_computations": 0,
                "total_qubits_processed": 0,
                "total_execution_time_ms": 0.0,
                "engines_used": {},
                "last_computation": None
            }

        stats = self._usage_stats[license_key]
        stats["total_computations"] += 1
        stats["total_qubits_processed"] += computation.get(
            "qubits_processed", 0
        )
        stats["total_execution_time_ms"] += computation.get(
            "execution_time_ms", 0
        )

        engine = computation.get("engine_used", "unknown")
        if engine not in stats["engines_used"]:
            stats["engines_used"][engine] = 0
        stats["engines_used"][engine] += 1

        stats["last_computation"] = time.time()

    def get_usage_stats(self, license_key: str) -> Dict:
        """Get usage statistics for a license"""
        return self._usage_stats.get(license_key, {
            "total_computations": 0,
            "total_qubits_processed": 0,
            "total_execution_time_ms": 0.0,
            "engines_used": {},
            "last_computation": None
        })

    def clear_cache(self):
        """Clear all cached validations"""
        self._validation_cache.clear()
        logger.info("License validation cache cleared")

    def get_cache_stats(self) -> Dict:
        """Get cache statistics"""
        return {
            "cached_licenses": len(self._validation_cache),
            "cache_ttl_hours": self.cache_ttl_seconds // 3600,
            "tracked_licenses": len(self._usage_stats)
        }
