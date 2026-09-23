import logging
from typing import Optional, Dict, Any

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth.jwt_utils import decode_token, require_admin_role, require_admin_or_superadmin_role, get_current_user_id, get_current_user_role
from api.db.database import get_db_context

logger = logging.getLogger(__name__)

# Security scheme for JWT Bearer tokens
security_scheme = HTTPBearer()


class AuthDependency:
    """
    Authentication dependency class for FastAPI route protection.
    """

    @staticmethod
    async def get_current_user(
        credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
        db: AsyncSession = Depends(get_db_context)
    ) -> Dict[str, Any]:
        """
        Get current authenticated user from JWT token.
        """
        if not credentials or not credentials.credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Не автентифіковано",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            payload = decode_token(credentials.credentials)
            return payload
        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Недійсні облікові дані автентифікації",
                headers={"WWW-Authenticate": "Bearer"},
            )

    @staticmethod
    async def get_current_user_id(
        credentials: HTTPAuthorizationCredentials = Depends(security_scheme)
    ) -> int:
        """
        Get current user ID from JWT token.
        """
        if not credentials or not credentials.credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Не автентифіковано",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            user_id = get_current_user_id(credentials.credentials)
            return user_id
        except Exception as e:
            logger.error(f"Failed to get user ID: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Недійсні облікові дані автентифікації",
                headers={"WWW-Authenticate": "Bearer"},
            )

    @staticmethod
    async def get_current_user_role(
        credentials: HTTPAuthorizationCredentials = Depends(security_scheme)
    ) -> str:
        """
        Get current user role from JWT token.
        """
        if not credentials or not credentials.credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Не автентифіковано",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            role = get_current_user_role(credentials.credentials)
            return role
        except Exception as e:
            logger.error(f"Failed to get user role: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Недійсні облікові дані автентифікації",
                headers={"WWW-Authenticate": "Bearer"},
            )

    @staticmethod
    async def require_admin(
        credentials: HTTPAuthorizationCredentials = Depends(security_scheme)
    ) -> Dict[str, Any]:
        """
        Require admin role for protected endpoints.
        """
        if not credentials or not credentials.credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Не автентифіковано",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            payload = require_admin_role(credentials.credentials)
            return payload
        except Exception as e:
            logger.error(f"Admin authorization failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Потрібні права адміністратора",
                headers={"WWW-Authenticate": "Bearer"},
            )

    @staticmethod
    async def require_admin_or_superadmin(
        credentials: HTTPAuthorizationCredentials = Depends(security_scheme)
    ) -> Dict[str, Any]:
        """
        Require admin or superadmin role for protected endpoints.
        """
        if not credentials or not credentials.credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Не автентифіковано",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            payload = require_admin_or_superadmin_role(credentials.credentials)
            return payload
        except Exception as e:
            logger.error(f"Admin/Superadmin authorization failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Потрібні права адміністратора або суперадміністратора",
                headers={"WWW-Authenticate": "Bearer"},
            )

    @staticmethod
    async def require_authenticated_user(
        request: Request,
        credentials: HTTPAuthorizationCredentials = Depends(security_scheme)
    ) -> Dict[str, Any]:
        """
        Require any authenticated user (not necessarily admin).
        """
        if not credentials or not credentials.credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Не автентифіковано",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            payload = decode_token(credentials.credentials)
            return payload
        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Недійсні облікові дані автентифікації",
                headers={"WWW-Authenticate": "Bearer"},
            )


# Convenience dependencies for route protection
def get_current_user():
    return AuthDependency.get_current_user


def get_current_user_id():
    return AuthDependency.get_current_user_id


def get_current_user_role():
    return AuthDependency.get_current_user_role


def require_admin():
    return AuthDependency.require_admin


def require_admin_or_superadmin():
    return AuthDependency.require_admin_or_superadmin


def require_authenticated_user():
    return AuthDependency.require_authenticated_user
