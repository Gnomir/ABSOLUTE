"""
A.B.S.O.L.U.T.E. Unified Exception Handling Middleware

Centralized exception handling for ALL API routes.
Automatically catches, sanitizes, logs, and responds to errors.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Zero silent failures in production
"""

import time
import logging
from typing import Optional
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from kernel.error_handler import ErrorHandler, ErrorSeverity

logger = logging.getLogger(__name__)


class UnifiedExceptionMiddleware(BaseHTTPMiddleware):
    """
    Unified exception handling middleware

    Features:
    1. Catches ALL unhandled exceptions
    2. Sanitizes error messages (no secrets leakage)
    3. Logs to central ErrorHandler
    4. Returns user-friendly responses
    5. Tracks error patterns for alerts
    6. Performance monitoring
    """

    def __init__(self, app, error_handler: Optional[ErrorHandler] = None):
        super().__init__(app)
        self.error_handler = error_handler or ErrorHandler()

    async def dispatch(self, request: Request, call_next) -> Response:
        """
        Process request with unified error handling
        """
        start_time = time.perf_counter()

        try:
            # Process request
            response = await call_next(request)

            # Track successful request
            elapsed_ms = (time.perf_counter() - start_time) * 1000

            # Add performance header
            response.headers["X-Response-Time"] = f"{elapsed_ms:.2f}ms"

            return response

        except Exception as exc:
            # Calculate elapsed time
            elapsed_ms = (time.perf_counter() - start_time) * 1000

            # Log error with context
            await self._handle_exception(request, exc, elapsed_ms)

            # Return user-friendly error response
            return self._create_error_response(request, exc, elapsed_ms)

    async def _handle_exception(
        self,
        request: Request,
        exception: Exception,
        elapsed_ms: float
    ):
        """
        Handle exception with central ErrorHandler
        """
        # Extract context
        client_host = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "unknown")
        path = request.url.path
        method = request.method

        # Determine error severity
        severity = self._determine_severity(exception)

        # Log to central ErrorHandler
        error_context = {
            "method": method,
            "path": path,
            "client_ip": client_host,
            "user_agent": user_agent,
            "elapsed_ms": round(elapsed_ms, 2)
        }

        try:
            # Sanitize exception message
            sanitized_message = self._sanitize_message(str(exception))

            # Create sanitized exception for logging
            sanitized_exc = type(exception)(sanitized_message)

            # Log error
            self.error_handler.handle_error(
                sanitized_exc,
                context=error_context
            )
        except Exception as logging_error:
            # Fallback logging if ErrorHandler fails
            logger.error(
                f"Error handling failed: {logging_error}",
                exc_info=True
            )

        # Log with appropriate level
        if severity == ErrorSeverity.CRITICAL:
            logger.critical(
                f"CRITICAL ERROR in {method} {path}: "
                f"{exception.__class__.__name__} - {exception}",
                extra=error_context
            )
        elif severity == ErrorSeverity.HIGH:
            logger.error(
                f"HIGH ERROR in {method} {path}: "
                f"{exception.__class__.__name__} - {exception}",
                extra=error_context
            )
        else:
            logger.warning(
                f"Error in {method} {path}: "
                f"{exception.__class__.__name__} - {exception}",
                extra=error_context
            )

    def _create_error_response(
        self,
        request: Request,
        exception: Exception,
        elapsed_ms: float
    ) -> JSONResponse:
        """
        Create user-friendly error response

        NEVER expose internal details to client.
        """
        # Determine HTTP status code
        status_code = self._get_status_code(exception)

        # Create sanitized response
        error_response = {
            "status": "error",
            "error": self._get_user_message(exception),
            "path": request.url.path,
            "method": request.method,
            "timestamp": time.time(),
            "response_time_ms": round(elapsed_ms, 2)
        }

        # Add request ID for tracking (if available)
        request_id = request.headers.get("X-Request-ID")
        if request_id:
            error_response["request_id"] = request_id

        return JSONResponse(
            status_code=status_code,
            content=error_response
        )

    def _determine_severity(self, exception: Exception) -> ErrorSeverity:
        """
        Determine error severity based on exception type
        """
        exc_name = exception.__class__.__name__

        # Critical: System-level failures
        if exc_name in [
            "DatabaseError", "ConnectionError", "OutOfMemoryError"
        ]:
            return ErrorSeverity.CRITICAL

        # High: Security or data integrity
        if exc_name in [
            "AuthenticationError", "AuthorizationError",
            "ValidationError", "IntegrityError"
        ]:
            return ErrorSeverity.HIGH

        # Medium: Business logic errors
        if exc_name in [
            "RuntimeError", "ValueError", "TypeError"
        ]:
            return ErrorSeverity.MEDIUM

        # Low: Everything else
        return ErrorSeverity.LOW

    def _get_status_code(self, exception: Exception) -> int:
        """
        Map exception to HTTP status code
        """
        exc_name = exception.__class__.__name__

        # Authentication/Authorization
        if exc_name in ["AuthenticationError", "AuthorizationError"]:
            return 401

        # Validation errors
        if exc_name in ["ValidationError", "ValueError"]:
            return 400

        # Not found
        if exc_name == "NotFoundError":
            return 404

        # Rate limiting
        if exc_name == "RateLimitExceeded":
            return 429

        # Server errors
        return 500

    def _get_user_message(self, exception: Exception) -> str:
        """
        Get user-friendly error message

        NEVER expose internal details, stack traces, or paths.
        """
        exc_name = exception.__class__.__name__

        # Map to user-friendly messages
        user_messages = {
            "AuthenticationError": "Authentication failed",
            "AuthorizationError": "Access denied",
            "ValidationError": "Invalid input data",
            "ValueError": "Invalid request parameters",
            "TypeError": "Invalid request format",
            "NotFoundError": "Resource not found",
            "RateLimitExceeded": "Too many requests. Please try again later",
            "ConnectionError": "Service temporarily unavailable",
            "DatabaseError": "Database error. Please try again later",
            "OutOfMemoryError": "System overloaded. Please try again later"
        }

        # Return mapped message or generic
        return user_messages.get(
            exc_name,
            "An unexpected error occurred. Please try again later"
        )

    def _sanitize_message(self, message: str) -> str:
        """
        Sanitize error message for logging

        Remove sensitive information.
        """
        import re

        # Remove passwords
        sanitized = re.sub(
            r'password[=\s]+\S+',
            'password=***REDACTED***',
            message,
            flags=re.IGNORECASE
        )

        # Remove API keys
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

        # Remove file paths (potential info disclosure)
        sanitized = re.sub(
            r'(/[a-zA-Z0-9_./\\-]+){3,}',
            '***PATH_REDACTED***',
            sanitized
        )

        return sanitized


def create_exception_middleware(
    app,
    error_handler: Optional[ErrorHandler] = None
) -> UnifiedExceptionMiddleware:
    """
    Factory function to create exception middleware
    """
    return UnifiedExceptionMiddleware(app, error_handler)
