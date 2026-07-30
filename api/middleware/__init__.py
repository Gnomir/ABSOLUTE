"""API Middleware Package

Note: Imports are lazy to avoid circular dependencies.
Import specific middleware modules directly when needed.
"""

__all__ = ["auth", "rate_limit", "license_checker", "jwt_auth"]


# Lazy imports - only load when accessed
def __getattr__(name):
    if name == "auth":
        from . import auth as _auth
        return _auth
    elif name == "rate_limit":
        from . import rate_limit as _rate_limit
        return _rate_limit
    elif name == "license_checker":
        from . import license_checker as _license_checker
        return _license_checker
    elif name == "jwt_auth":
        from . import jwt_auth as _jwt_auth
        return _jwt_auth
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
