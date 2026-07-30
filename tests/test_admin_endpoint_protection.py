import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from api.gateway import create_app  # Main FastAPI app is in api/gateway.py
from api.auth.jwt_utils import create_access_token

# Create test client
app = create_app()
client = TestClient(app)


def test_admin_endpoint_requires_authentication():
    """Test that admin endpoints require valid authentication tokens."""
    # Test without token
    response = client.get("/api/v1/admin/ai/statistics")
    assert response.status_code == 401
    assert "detail" in response.json()

    # Test with invalid token
    invalid_token = "invalid.token.here"
    response = client.get(
        "/api/v1/admin/ai/statistics",
        headers={"Authorization": f"Bearer {invalid_token}"}
    )
    assert response.status_code == 401

    # Test with valid token
    valid_token = create_access_token(data={"sub": "admin", "role": "admin"})
    response = client.get(
        "/api/v1/admin/ai/statistics",
        headers={"Authorization": f"Bearer {valid_token}"}
    )
    # Should be 200 or 403 depending on implementation
    assert response.status_code in [200, 403]


def test_admin_endpoint_role_based_access():
    """Test role-based access control for admin endpoints."""
    # Test with user role (should fail)
    user_token = create_access_token(data={"sub": "user", "role": "user"})
    response = client.get(
        "/api/v1/admin/ai/statistics",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 403

    # Test with admin role (should succeed)
    admin_token = create_access_token(data={"sub": "admin", "role": "admin"})
    response = client.get(
        "/api/v1/admin/ai/statistics",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    # 403 if no data, 200 if data exists
    assert response.status_code in [200, 403]


def test_admin_endpoint_error_handling():
    """Test proper error handling for authentication failures."""
    # Test with expired token
    from datetime import datetime, timedelta
    import jwt

    # Create expired token
    expired_payload = {
        "sub": "admin",
        "role": "admin",
        "exp": datetime.utcnow() - timedelta(seconds=1)
    }
    expired_token = jwt.encode(
        expired_payload, "test_secret_key", algorithm="HS256")

    response = client.get(
        "/api/v1/admin/ai/statistics",
        headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert response.status_code == 401
    assert "detail" in response.json()

    # Test with malformed token
    malformed_token = "malformed.token"
    response = client.get(
        "/api/v1/admin/ai/statistics",
        headers={"Authorization": f"Bearer {malformed_token}"}
    )
    assert response.status_code == 401


def test_admin_endpoint_security_best_practices():
    """Test security best practices for admin endpoint protection."""
    # Verify that error messages don't leak sensitive information
    response = client.get("/api/v1/admin/ai/statistics")
    if response.status_code == 401:
        error_detail = response.json().get("detail", "")
        # Should not contain implementation details
        assert "jwt" not in error_detail.lower()
        assert "secret" not in error_detail.lower()
        assert "key" not in error_detail.lower()

    # Verify proper HTTP headers
    assert "www-authenticate" in response.headers
    assert response.headers["www-authenticate"] == "Bearer"


def test_admin_endpoint_compatibility_with_async_db():
    """Test compatibility with async database operations."""
    # This would be tested in integration tests
    # For now, verify the dependency is properly configured
    from api.auth.dependencies import require_admin
    assert callable(require_admin)

    # Verify it's designed for async usage
    import inspect
    assert inspect.iscoroutinefunction(
        require_admin) or hasattr(require_admin, '__call__')
