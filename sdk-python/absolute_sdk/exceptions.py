"""
A.B.S.O.L.U.T.E. SDK — Exception hierarchy
"""


class AbsoluteError(Exception):
    """Base exception for all A.B.S.O.L.U.T.E. SDK errors."""

    def __init__(self, message: str, status_code: int | None = None, detail: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self!s}, status_code={self.status_code})"


class ConnectionError(AbsoluteError):
    """Cannot reach the A.B.S.O.L.U.T.E. API server."""


class AuthenticationError(AbsoluteError):
    """Invalid or missing authentication credentials (HTTP 401)."""


class LicenseError(AbsoluteError):
    """License key missing, invalid, or tier quota exceeded (HTTP 401/403)."""


class RateLimitError(AbsoluteError):
    """Request rate limit exceeded (HTTP 429)."""

    def __init__(self, message: str, retry_after: int | None = None):
        super().__init__(message, status_code=429)
        self.retry_after = retry_after


class ServerError(AbsoluteError):
    """Unexpected server-side error (HTTP 5xx)."""


# Alias so users can import without shadowing the builtin
AbsoluteConnectionError = ConnectionError
