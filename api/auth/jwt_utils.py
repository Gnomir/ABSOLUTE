import logging
import os
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

import jwt
from fastapi import HTTPException, status
from passlib.context import CryptContext

# Import UserInDB for type annotations
try:
    from api.models.user import UserInDB
except ImportError:
    # Fallback for testing
    class UserInDB:
        pass

logger = logging.getLogger(__name__)

# Security configuration
SECRET_KEY = os.getenv(
    'JWT_SECRET_KEY', 'your-secret-key-change-in-production')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain password against a hashed password.
    """
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception as e:
        logger.error(f"Password verification failed: {e}")
        return False


def get_password_hash(password: str) -> str:
    """
    Hash a password using bcrypt.
    """
    try:
        return pwd_context.hash(password)
    except Exception as e:
        logger.error(f"Password hashing failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не вдалося хешувати пароль"
        )


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a new access token with JWT.
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})

    try:
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt
    except Exception as e:
        logger.error(f"Failed to create access token: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не вдалося створити access-токен"
        )


def create_refresh_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a new refresh token with JWT.
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update(
        {"exp": expire, "iat": datetime.utcnow(), "type": "refresh"})

    try:
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt
    except Exception as e:
        logger.error(f"Failed to create refresh token: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не вдалося створити refresh-токен"
        )


def decode_token(token: str) -> Dict[str, Any]:
    """
    Decode and validate a JWT token.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Token has expired")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Термін дії токена сплив",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except (jwt.InvalidTokenError, jwt.DecodeError, jwt.ExpiredSignatureError) as e:
        logger.warning(f"Invalid token: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Недійсний токен",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        logger.error(f"Token decoding failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Не вдалося перевірити токен",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user_id(token: str) -> int:
    """
    Extract user ID from JWT token.
    """
    payload = decode_token(token)
    user_id: int = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="ID користувача не знайдено в токені",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_id


def get_current_user_role(token: str) -> str:
    """
    Extract user role from JWT token.
    """
    payload = decode_token(token)
    role: str = payload.get("role")
    if not role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Роль не знайдено в токені",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return role


def require_admin_role(token: str) -> Dict[str, Any]:
    """
    Require admin role for protected endpoints.
    """
    payload = decode_token(token)
    role: str = payload.get("role")
    if not role or role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Потрібні права адміністратора",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def require_admin_or_superadmin_role(token: str) -> Dict[str, Any]:
    """
    Require admin or superadmin role for protected endpoints.
    """
    payload = decode_token(token)
    role: str = payload.get("role")
    if not role or role not in ["admin", "superadmin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Потрібні права адміністратора або суперадміністратора",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def get_user_from_token(token: str) -> UserInDB:
    """
    Get user object from JWT token.
    """
    payload = decode_token(token)

    # Extract user information from token
    user_id: int = payload.get("user_id")
    username: str = payload.get("sub")
    role: str = payload.get("role", "user")

    if not user_id or not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Інформацію про користувача не знайдено в токені",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Create UserInDB object
    try:
        from api.models.user import UserInDB
        return UserInDB(
            id=user_id,
            username=username,
            email=f"{username}@example.com",
            role=role,
            password_hash="",
            created_at=datetime.utcnow(),
            is_active=True
        )
    except ImportError:
        # Fallback for testing
        class MockUserInDB:
            def __init__(self, **kwargs):
                self.__dict__.update(kwargs)
        return MockUserInDB(
            id=user_id,
            username=username,
            email=f"{username}@example.com",
            role=role,
            password_hash="",
            created_at=datetime.utcnow(),
            is_active=True
        )
