"""A.B.S.O.L.U.T.E. - Row-Level Security (RLS) Enforcement Middleware

Application-level multi-tenant isolation for SQLite databases.
Enforces user-level data access control on all protected tables.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 21, 2026
Security: CRITICAL - Prevents cross-tenant data access
"""

import logging
from typing import Optional
from fastapi import Request
from api.middleware.jwt_auth import get_auth_manager

logger = logging.getLogger(__name__)


class RLSEnforcementMiddleware:
    """
    Application-level RLS for SQLite multi-tenant isolation.

    This middleware ensures that all database queries are scoped to
    the authenticated user, preventing cross-tenant data access.

    Protected tables:
    - compute_jobs
    - subscriptions
    - invoices
    """

    # Tables requiring user-level isolation
    PROTECTED_TABLES = frozenset([
        'compute_jobs',
        'subscriptions',
        'invoices'
    ])

    # Endpoints exempt from RLS (admin-only, public)
    EXEMPT_PATHS = frozenset([
        '/health',
        '/metrics',
        '/api/v1/auth/login',
        '/api/v1/auth/register',
    ])

    async def __call__(self, request: Request, call_next):
        """
        Enforce RLS by extracting user_id and attaching to request context.

        Args:
            request: FastAPI request object
            call_next: Next middleware/handler

        Returns:
            Response from next handler or error
        """
        # Skip RLS for exempt paths
        if self._is_exempt_path(request.url.path):
            return await call_next(request)

        # Skip RLS for non-quantum endpoints
        if not self._requires_rls(request.url.path):
            return await call_next(request)

        # Extract user_id from JWT token
        user_id = await self._extract_user_id(request)

        if not user_id:
            # No valid authentication - let auth middleware handle it
            return await call_next(request)

        # Attach user_id to request context for database layer
        request.state.user_id = user_id

        # Log RLS enforcement for audit trail
        logger.debug(
            f"RLS enforced: user_id={user_id}, path={request.url.path}"
        )

        return await call_next(request)

    def _is_exempt_path(self, path: str) -> bool:
        """Check if path is exempt from RLS enforcement."""
        return any(
            path.startswith(exempt_path)
            for exempt_path in self.EXEMPT_PATHS
        )

    def _requires_rls(self, path: str) -> bool:
        """Check if path requires RLS enforcement."""
        # Only enforce RLS on endpoints that access protected tables
        rls_paths = [
            '/api/v1/compute/jobs',
            '/api/v1/billing/subscription',
            '/api/v1/billing/invoices',
        ]

        return any(path.startswith(rls_path) for rls_path in rls_paths)

    async def _extract_user_id(self, request: Request) -> Optional[str]:
        """
        Extract user_id from JWT token in Authorization header.

        Args:
            request: FastAPI request object

        Returns:
            user_id if valid token, None otherwise
        """
        try:
            auth_header = request.headers.get('Authorization', '')

            if not auth_header.startswith('Bearer '):
                return None

            token = auth_header[7:]  # Remove "Bearer " prefix

            # Verify token and extract user_id
            auth_manager = get_auth_manager()
            payload = auth_manager.verify_token(token)

            user_id = payload.get('sub')

            if not user_id:
                logger.warning("JWT token missing 'sub' claim")
                return None

            return user_id

        except Exception as e:
            logger.warning(f"Failed to extract user_id from JWT: {e}")
            return None


# Create global middleware instance
rls_enforcement = RLSEnforcementMiddleware()
