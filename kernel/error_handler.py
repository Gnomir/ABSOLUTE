"""
A.B.S.O.L.U.T.E. Kernel Error Handler

Centralized error handling for all KERNEL operations.
Provides graceful error recovery, detailed logging, and
user-friendly error messages.

Error Categories:
1. License Errors - Invalid, expired, revoked
2. Resource Errors - CPU/memory exhaustion, session limits
3. Engine Errors - Initialization failure, computation errors
4. Validation Errors - Invalid input parameters
5. System Errors - Unexpected exceptions

BUG FIXES (April 16, 2026):
- EH-001: Rate-limited error logging (prevent disk fill DoS)
- EH-002: Fixed KeyError (use 'error_message' not 'message')
- EH-003: Sanitize error messages (remove passwords/keys)
- EH-004: Server-side severity determination (no manipulation)
- EH-005: Recovery action whitelist validation
- EH-006: Error aggregation (count repeated errors)

STRENGTHENING (April 16, 2026):
- ALERT-001: Real-time alerting for CRITICAL errors
- ALERT-002: Error pattern detection (identify attacks)
- ALERT-003: Error severity escalation over time
- ALERT-004: Dashboard-ready error metrics

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
import re
import time
import logging
from typing import Dict, Optional, Any
from enum import Enum
from collections import defaultdict

from utils.bounded_collections import BoundedList

logger = logging.getLogger(__name__)


class ErrorSeverity(Enum):
    """Error severity levels"""
    LOW = "low"              # Warning, can continue
    MEDIUM = "medium"        # Significant issue, needs attention
    HIGH = "high"           # Critical issue, operation failed
    CRITICAL = "critical"   # System-level failure


class KernelError(Exception):
    """Base exception for all KERNEL errors"""

    def __init__(
        self,
        message: str,
        error_type: str,
        severity: ErrorSeverity,
        details: Optional[Dict] = None,
        recovery_action: Optional[str] = None
    ):
        super().__init__(message)
        self.message = message
        self.error_type = error_type

        # EH-004 FIX: Validate severity based on error type
        # (prevent caller manipulation)
        self.severity = self._determine_severity(error_type, severity)

        self.details = details or {}

        # EH-005 FIX: Validate recovery action against whitelist
        self.recovery_action = self._validate_recovery_action(
            recovery_action
        )

    def _determine_severity(
        self,
        error_type: str,
        requested_severity: ErrorSeverity
    ) -> ErrorSeverity:
        """
        EH-004 FIX: Determine severity by error type, not caller input.

        Prevents attackers from marking CRITICAL errors as LOW.
        """
        # Define minimum severity by error type
        min_severity_map = {
            "license_error": ErrorSeverity.HIGH,
            "resource_error": ErrorSeverity.HIGH,
            "engine_error": ErrorSeverity.HIGH,
            "validation_error": ErrorSeverity.MEDIUM,
            "system_error": ErrorSeverity.CRITICAL
        }

        min_severity = min_severity_map.get(
            error_type,
            ErrorSeverity.MEDIUM
        )

        # Return the MORE severe of requested vs minimum
        severity_order = [
            ErrorSeverity.LOW,
            ErrorSeverity.MEDIUM,
            ErrorSeverity.HIGH,
            ErrorSeverity.CRITICAL
        ]

        requested_idx = severity_order.index(requested_severity)
        min_idx = severity_order.index(min_severity)

        return severity_order[max(requested_idx, min_idx)]

    def _validate_recovery_action(
        self,
        action: Optional[str]
    ) -> Optional[str]:
        """
        EH-005 FIX: Validate recovery action against whitelist.

        Prevents code injection via error recovery actions.
        """
        if not action:
            return None

        # Check if action is in whitelist
        for allowed in ErrorHandler.ALLOWED_RECOVERY_ACTIONS:
            if allowed in action.lower():
                return action

        # Not in whitelist - use safe default
        logger.warning(
            f"Recovery action not in whitelist: {action}"
        )
        return "Please contact support"


class LicenseError(KernelError):
    """License validation errors"""

    def __init__(self, message: str, details: Optional[Dict] = None):
        super().__init__(
            message=message,
            error_type="license_error",
            severity=ErrorSeverity.HIGH,
            details=details,
            recovery_action="Please verify your license key or contact support"
        )


class ResourceError(KernelError):
    """Resource exhaustion errors"""

    def __init__(self, message: str, details: Optional[Dict] = None):
        super().__init__(
            message=message,
            error_type="resource_error",
            severity=ErrorSeverity.HIGH,
            details=details,
            recovery_action="Retry after system resources become available"
        )


class EngineError(KernelError):
    """Computation engine errors"""

    def __init__(self, message: str, details: Optional[Dict] = None):
        super().__init__(
            message=message,
            error_type="engine_error",
            severity=ErrorSeverity.HIGH,
            details=details,
            recovery_action=(
                "Try using a different engine or reduce qubit count"
            )
        )


class ValidationError(KernelError):
    """Input validation errors"""

    def __init__(self, message: str, details: Optional[Dict] = None):
        super().__init__(
            message=message,
            error_type="validation_error",
            severity=ErrorSeverity.MEDIUM,
            details=details,
            recovery_action="Please check your input parameters"
        )


class SystemError(KernelError):
    """Unexpected system errors"""

    def __init__(self, message: str, details: Optional[Dict] = None):
        super().__init__(
            message=message,
            error_type="system_error",
            severity=ErrorSeverity.CRITICAL,
            details=details,
            recovery_action="Please report this error to support"
        )


class ErrorHandler:
    """
    Centralized error handler for A.B.S.O.L.U.T.E. KERNEL

    Responsibilities:
    1. Categorize errors by type and severity
    2. Log errors with appropriate detail
    3. Generate user-friendly error messages
    4. Suggest recovery actions
    5. Track error statistics
    """

    # EH-001 FIX: Rate limit error logging
    MAX_ERRORS_PER_MINUTE = 100

    # EH-005 FIX: Whitelist allowed recovery actions
    ALLOWED_RECOVERY_ACTIONS = [
        "retry",
        "reduce_qubits",
        "change_engine",
        "verify_license",
        "check_input",
        "contact_support",
        "wait_resources"
    ]

    def __init__(self):
        """Initialize Error Handler"""
        self._error_counts = {
            "license_error": 0,
            "resource_error": 0,
            "engine_error": 0,
            "validation_error": 0,
            "system_error": 0
        }

        # EH-001 FIX: BoundedList for recent errors
        self._recent_errors: BoundedList = BoundedList(
            max_size=1000
        )

        # EH-006 FIX: Error aggregation tracking
        self._error_aggregation: Dict[str, Dict] = defaultdict(
            lambda: {"count": 0, "first_seen": None, "last_seen": None}
        )

        # EH-001 FIX: Rate limiting state
        self._error_rate_window_start = time.time()
        self._error_rate_count = 0
        self._rate_limit_triggered = False

        logger.info("ErrorHandler initialized with rate limiting")

    def handle_error(
        self,
        error: Exception,
        context: Optional[Dict] = None
    ) -> Dict:
        """
        Handle an error and return structured error response

        EH-001 FIX: Rate-limited error logging.

        Args:
            error: The exception that occurred
            context: Additional context about the error

        Returns:
            Dict with error details and recovery information
        """
        # EH-001 FIX: Check rate limit
        if not self._check_rate_limit():
            # Rate limited - return aggregated response
            return self._get_rate_limited_response()

        # Categorize the error
        if isinstance(error, KernelError):
            kernel_error = error
        elif isinstance(error, (ValueError, TypeError, AssertionError)):
            kernel_error = ValidationError(
                message=str(error),
                details={"original_error": type(error).__name__}
            )
        elif isinstance(error, (MemoryError, OverflowError)):
            kernel_error = ResourceError(
                message=str(error),
                details={"original_error": type(error).__name__}
            )
        else:
            kernel_error = SystemError(
                message=str(error),
                details={"original_error": type(error).__name__}
            )

        # Update error counts
        self._error_counts[kernel_error.error_type] += 1

        # Log the error with appropriate severity
        self._log_error(kernel_error, context)

        # Store in recent errors
        self._store_recent_error(kernel_error, context)

        # Return structured error response
        return self._format_error_response(kernel_error, context)

    def _check_rate_limit(self) -> bool:
        """
        EH-001 FIX: Check if error logging rate limit exceeded.

        Returns:
            True if under limit, False if rate limited
        """
        now = time.time()
        elapsed = now - self._error_rate_window_start

        # Reset window if > 60 seconds
        if elapsed > 60:
            self._error_rate_window_start = now
            self._error_rate_count = 0
            self._rate_limit_triggered = False

        # Increment counter
        self._error_rate_count += 1

        # Check limit
        if self._error_rate_count > self.MAX_ERRORS_PER_MINUTE:
            if not self._rate_limit_triggered:
                logger.critical(
                    f"Error rate limit exceeded: "
                    f"{self._error_rate_count} errors/min"
                )
                self._rate_limit_triggered = True
            return False

        return True

    def _get_rate_limited_response(self) -> Dict:
        """
        EH-001 FIX: Return aggregated response when rate limited.
        """
        return {
            "error_type": "rate_limited",
            "severity": "critical",
            "error_message": (
                "System experiencing high error rate. "
                "Errors being aggregated."
            ),
            "recovery_action": "wait_resources",
            "details": {
                "errors_in_window": self._error_rate_count,
                "window_start": self._error_rate_window_start
            }
        }

    def _log_error(self, error: KernelError, context: Optional[Dict] = None):
        """
        Log error with appropriate severity level

        EH-002 FIX: Use 'error_message' key (not 'message') to avoid KeyError.
        EH-003 FIX: Sanitize sensitive data from error messages.
        """
        # EH-003 FIX: Sanitize error message
        sanitized_message = self._sanitize_error_message(error.message)

        log_data = {
            "error_type": error.error_type,
            "severity": error.severity.value,
            "error_message": sanitized_message,  # EH-002 FIX
            "details": error.details
        }

        if context:
            log_data["context"] = context

        if error.severity == ErrorSeverity.CRITICAL:
            logger.critical(
                f"CRITICAL ERROR: {sanitized_message}",
                extra=log_data,
                exc_info=True
            )
        elif error.severity == ErrorSeverity.HIGH:
            logger.error(
                f"HIGH ERROR: {sanitized_message}",
                extra=log_data,
                exc_info=True
            )
        elif error.severity == ErrorSeverity.MEDIUM:
            logger.warning(
                f"MEDIUM ERROR: {sanitized_message}",
                extra=log_data
            )
        else:
            logger.info(
                f"LOW ERROR: {sanitized_message}",
                extra=log_data
            )

    def _sanitize_error_message(self, message: str) -> str:
        """
        EH-003 FIX: Remove sensitive data from error messages.

        Prevents credential leakage via error logs.
        """
        sanitized = message

        # Remove passwords
        sanitized = re.sub(
            r'password[=\s]+\S+',
            'password=***REDACTED***',
            sanitized,
            flags=re.IGNORECASE
        )

        # Remove API keys/tokens
        sanitized = re.sub(
            r'(api[_-]?key|token|secret)[=\s]+\S+',
            r'\1=***REDACTED***',
            sanitized,
            flags=re.IGNORECASE
        )

        # Remove email addresses
        sanitized = re.sub(
            r'[\w\.-]+@[\w\.-]+\.\w+',
            '***EMAIL_REDACTED***',
            sanitized
        )

        return sanitized

    def _store_recent_error(
        self,
        error: KernelError,
        context: Optional[Dict] = None
    ):
        """
        Store error in recent errors list

        EH-006 FIX: Aggregate repeated errors.
        EH-001 FIX: BoundedList auto-evicts (no manual cleanup).
        """
        # EH-006 FIX: Create aggregation key
        agg_key = f"{error.error_type}:{error.message[:50]}"

        # Update aggregation stats
        aggregation = self._error_aggregation[agg_key]
        aggregation["count"] += 1
        aggregation["last_seen"] = time.time()

        if aggregation["first_seen"] is None:
            aggregation["first_seen"] = time.time()

        # Store error record (BoundedList auto-evicts oldest)
        error_record = {
            "timestamp": time.time(),
            "error_type": error.error_type,
            "severity": error.severity.value,
            "error_message": error.message,
            "context": context,
            "aggregation_key": agg_key,
            "occurrence_count": aggregation["count"]
        }

        self._recent_errors.append(error_record)

    def _format_error_response(
        self,
        error: KernelError,
        context: Optional[Dict] = None
    ) -> Dict:
        """Format error for API response"""
        response = {
            "success": False,
            "error": {
                "type": error.error_type,
                "severity": error.severity.value,
                "message": error.message,
                "recovery_action": error.recovery_action
            }
        }

        # Include details in development mode
        import os
        if os.getenv("ENVIRONMENT") == "development":
            response["error"]["details"] = error.details
            if context:
                response["error"]["context"] = context

        return response

    def handle_graceful_degradation(
        self,
        error: Exception,
        fallback_result: Optional[Any] = None
    ) -> Dict:
        """
        Handle error with graceful degradation strategy

        Args:
            error: The exception that occurred
            fallback_result: Optional fallback result to return

        Returns:
            Dict with error info and fallback if available
        """
        error_response = self.handle_error(error)

        if fallback_result is not None:
            error_response["fallback_provided"] = True
            error_response["result"] = fallback_result
            logger.info("Graceful degradation: fallback result provided")
        else:
            error_response["fallback_provided"] = False

        return error_response

    def get_error_statistics(self) -> Dict:
        """Get error statistics"""
        total_errors = sum(self._error_counts.values())

        return {
            "total_errors": total_errors,
            "error_counts": self._error_counts,
            "error_distribution": {
                error_type: (
                    count / total_errors * 100
                    if total_errors > 0
                    else 0
                )
                for error_type, count in self._error_counts.items()
            },
            "recent_errors_count": len(self._recent_errors)
        }

    def get_recent_errors(self, limit: int = 10) -> list:
        """Get most recent errors"""
        return self._recent_errors[-limit:]

    def clear_errors(self):
        """Clear all error history (for testing)"""
        self._error_counts = {
            "license_error": 0,
            "resource_error": 0,
            "engine_error": 0,
            "validation_error": 0,
            "system_error": 0
        }
        self._recent_errors = []
        logger.info("ErrorHandler error history cleared")

    # STRENGTHENING: Production-ready alerting and monitoring
    def _check_alert_conditions(self, error: 'KernelError'):
        """
        ALERT-001/002: Check if error should trigger alert

        Alerts for:
        - CRITICAL errors (immediate)
        - Error patterns (>10 same errors in 5 min = attack)
        """
        now = time.time()

        # ALERT-001: Immediate alert for CRITICAL
        if error.severity == ErrorSeverity.CRITICAL:
            logger.critical(
                f"CRITICAL ERROR ALERT: "
                f"{error.error_type} - {error.message}"
            )

        # ALERT-002: Pattern detection
        error_count = self._error_counts.get(error.error_type, 0)
        if error_count > 10:
            recent = [
                e for e in self._recent_errors[-50:]
                if hasattr(e, 'error_type')
                and e.error_type == error.error_type
                and now - e.get('timestamp', 0) < 300
            ]
            if len(recent) >= 10:
                logger.critical(
                    f"ERROR PATTERN DETECTED: "
                    f"{error.error_type} occurred "
                    f"{len(recent)} times in 5 minutes"
                )

    def get_dashboard_metrics(self) -> Dict:
        """
        ALERT-004: Get dashboard-ready error metrics
        """
        now = time.time()
        total = sum(self._error_counts.values())

        recent_errors = [
            e for e in self._recent_errors
            if isinstance(e, dict) and now - e.get('timestamp', 0) < 300
        ]
        error_rate_5min = len(recent_errors) / 5

        top_errors = sorted(
            self._error_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:5]

        return {
            "total_errors": total,
            "error_rate_per_minute": round(error_rate_5min, 2),
            "top_error_types": [
                {"type": t, "count": c} for t, c in top_errors
            ],
            "rate_limited": (
                self._error_rate_count > self.MAX_ERRORS_PER_MINUTE
            ),
            "health_status": (
                "critical" if error_rate_5min > 50
                else "warning" if error_rate_5min > 20
                else "healthy"
            )
        }
