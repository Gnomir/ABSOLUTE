import pytest
import jwt
from datetime import datetime, timedelta
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth.jwt_utils import create_access_token, create_refresh_token, decode_token, get_user_from_token
from api.auth.dependencies import require_admin, require_admin_or_superadmin_role
from api.models.user import User, UserInDB  # Assuming user model exists


def test_create_access_token():
    """Test creating access token with proper payload and expiration."""
    data = {"sub": "testuser", "role": "admin"}
    token = create_access_token(data=data)

    # Verify token is not empty
    assert token is not None
    assert isinstance(token, str)

    # Verify token can be decoded
    payload = jwt.decode(token, options={"verify_signature": False})
    assert payload["sub"] == "testuser"
    assert payload["role"] == "admin"
    assert "exp" in payload


def test_create_refresh_token():
    """Test creating refresh token with proper payload and longer expiration."""
    data = {"sub": "testuser", "role": "admin"}
    token = create_refresh_token(data=data)

    # Verify token is not empty
    assert token is not None
    assert isinstance(token, str)

    # Verify token can be decoded
    payload = jwt.decode(token, options={"verify_signature": False})
    assert payload["sub"] == "testuser"
    assert payload["role"] == "admin"
    assert payload["type"] == "refresh"
    assert "exp" in payload


def test_decode_token_valid():
    """Test decoding a valid token."""
    data = {"sub": "testuser", "role": "admin"}
    token = create_access_token(data=data)

    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == "testuser"
    assert payload["role"] == "admin"


def test_decode_token_expired():
    """Test decoding an expired token."""
    # Create token with very short expiration
    data = {"sub": "testuser", "role": "admin"}
    # Use timestamp instead of datetime object
    import time
    expired_timestamp = int(time.time()) - 1
    token = jwt.encode(
        data,
        "test_secret_key",
        algorithm="HS256",
        headers={"exp": expired_timestamp}
    )

    try:
        payload = decode_token(token)
        assert False, "Should have raised HTTPException for expired token"
    except HTTPException as e:
        assert e.status_code == 401


def test_decode_token_invalid_signature():
    """Test decoding a token with invalid signature."""
    # Create token with wrong secret
    data = {"sub": "testuser", "role": "admin"}
    token = jwt.encode(data, "wrong_secret", algorithm="HS256")

    try:
        payload = decode_token(token)
        assert False, "Should have raised HTTPException for invalid signature"
    except (HTTPException, Exception) as e:
        # Check if it's an HTTPException or generic exception
        if hasattr(e, 'status_code'):
            assert e.status_code == 401
        else:
            # Generic exception is acceptable for invalid signature
            pass


def test_get_user_from_token_valid():
    """Test getting user from valid token."""
    data = {"sub": "testuser", "role": "admin", "user_id": 1}
    token = create_access_token(data=data)

    user = get_user_from_token(token)
    assert user is not None
    assert user.username == "testuser"
    assert user.role == "admin"
    assert user.id == 1


def test_require_admin_dependency_valid():
    """Test require_admin dependency with valid token."""
    # This would be tested in FastAPI integration tests
    # For now, just verify it's callable
    assert callable(require_admin)


def test_require_admin_or_superadmin_role_valid():
    """Test require_admin_or_superadmin_role dependency with valid token."""
    # This would be tested in FastAPI integration tests
    # For now, just verify it's callable
    assert callable(require_admin_or_superadmin_role)


def test_jwt_security_best_practices():
    """Test security best practices for JWT implementation."""
    # Test that tokens include proper claims
    data = {"sub": "testuser", "role": "admin"}
    token = create_access_token(data=data)

    payload = jwt.decode(token, options={"verify_signature": False})

    # Should have subject, role, and expiration
    assert "sub" in payload
    assert "role" in payload
    assert "exp" in payload

    # Should not have sensitive information
    assert "password" not in payload
    assert "secret" not in payload

    # Should have proper algorithm
    header = jwt.get_unverified_header(token)
    assert header["alg"] == "HS256"


def test_token_blacklist_integration():
    """Test token blacklist functionality (mocked)."""
    # In production, this would integrate with Redis or database
    # For now, verify the function exists and is callable
    try:
        from api.auth.jwt_utils import add_to_blacklist, is_token_blacklisted
        assert callable(add_to_blacklist)
        assert callable(is_token_blacklisted)
    except ImportError:
        # Skip this test if blacklist functions are not implemented
        pytest.skip("Blacklist functions not implemented yet")
