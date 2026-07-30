"""AQOE SDK exceptions."""


class AqoeError(Exception):
    """Base exception for all AQOE errors."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class AuthenticationError(AqoeError):
    """Invalid or missing API key."""


class RateLimitError(AqoeError):
    """Too many requests. Retry after `retry_after` seconds."""

    def __init__(self, message: str, retry_after: int = 60):
        super().__init__(message, status_code=429)
        self.retry_after = retry_after


class QuotaExceededError(AqoeError):
    """Monthly quota or credit balance exhausted."""


class AqoeConnectionError(AqoeError):
    """Network error connecting to the AQOE API."""


class InvalidInputError(AqoeError):
    """Invalid input data (bad SMILES, missing fields, etc.)."""
