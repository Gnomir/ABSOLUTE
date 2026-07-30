"""
Security Headers Middleware

Adds industry-standard security headers to all responses
to protect against common web vulnerabilities.

Security headers include:
- X-Content-Type-Options: Prevent MIME sniffing
- X-Frame-Options: Prevent clickjacking
- Strict-Transport-Security: Enforce HTTPS
- Content-Security-Policy: Control resource loading
- X-XSS-Protection: XSS filter
- Referrer-Policy: Control referrer information
- Permissions-Policy: Control browser features
"""

from fastapi import Request, Response
from starlette.middleware.base import (
    BaseHTTPMiddleware, RequestResponseEndpoint
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Adds security headers to all HTTP responses.

    These headers protect against:
    - MIME type sniffing attacks
    - Clickjacking
    - XSS attacks
    - Protocol downgrade attacks
    - Information leakage via referrer
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint
    ) -> Response:
        """Add security headers to response"""
        response = await call_next(request)

        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"

        # Enable XSS filter
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Control referrer information
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Restrict browser features
        response.headers["Permissions-Policy"] = (
            "geolocation=(), microphone=(), camera=()"
        )

        # Only add HSTS for HTTPS (check via header or scheme)
        if (
            request.headers.get("x-forwarded-proto") == "https"
            or request.url.scheme == "https"
        ):
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        # Content Security Policy
        # - /docs and /redoc need cdn.jsdelivr.net for Swagger/ReDoc UI assets
        # - API endpoints only need 'self' for connect-src
        path = request.url.path
        if path.startswith("/docs") or path.startswith("/redoc"):
            csp = (
                "default-src 'none'; "
                "script-src 'unsafe-inline' cdn.jsdelivr.net; "
                "style-src 'unsafe-inline' cdn.jsdelivr.net; "
                "img-src 'self' data: https://fastapi.tiangolo.com; "
                "connect-src 'self'; "
                "frame-ancestors 'none'"
            )
        else:
            csp = (
                "default-src 'none'; "
                "script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; "
                "connect-src 'self'; "
                "font-src 'self'; "
                "frame-ancestors 'none'"
            )
        response.headers["Content-Security-Policy"] = csp

        # Remove server information
        if "server" in response.headers:
            del response.headers["server"]

        return response
