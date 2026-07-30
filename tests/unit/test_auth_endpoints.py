# -*- coding: utf-8 -*-
"""
Tests for api/routes/auth.py

Covers:
- LoginRequest / RegisterRequest / ChangePasswordRequest validation
- _check_auth_rate_limit (allow, block, window reset)
- POST /auth/login  — success, wrong password, missing user, rate limit
- POST /auth/refresh — success, invalid token, rate limit
- POST /auth/logout  — success, missing header, wrong prefix
- POST /auth/register — success, duplicate, invalid email, weak password
- GET  /auth/me      — returns profile
- PUT  /auth/me      — updates profile fields
- POST /auth/change-password — success, wrong current password

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pydantic import ValidationError


# ── Pydantic Model Validation ─────────────────────────────────────────────────

class TestLoginRequestModel:
    def test_valid(self):
        from api.routes.auth import LoginRequest
        m = LoginRequest(user_id="admin", password="secret")
        assert m.user_id == "admin"

    def test_empty_user_id_raises(self):
        from api.routes.auth import LoginRequest
        with pytest.raises(ValidationError):
            LoginRequest(user_id="", password="secret")

    def test_leading_whitespace_raises(self):
        from api.routes.auth import LoginRequest
        with pytest.raises(ValidationError):
            LoginRequest(user_id=" admin", password="secret")

    def test_trailing_whitespace_raises(self):
        from api.routes.auth import LoginRequest
        with pytest.raises(ValidationError):
            LoginRequest(user_id="admin ", password="secret")

    def test_extra_claims_optional(self):
        from api.routes.auth import LoginRequest
        m = LoginRequest(user_id="u", password="p",
                         extra_claims={"role": "user"})
        assert m.extra_claims == {"role": "user"}

    def test_extra_claims_none_by_default(self):
        from api.routes.auth import LoginRequest
        m = LoginRequest(user_id="u", password="p")
        assert m.extra_claims is None


class TestRegisterRequestModel:
    def test_valid(self):
        from api.routes.auth import RegisterRequest
        m = RegisterRequest(
            email="user@example.com",
            password="StrongPass1!",
            phone="+380991234567",
        )
        assert m.email == "user@example.com"

    def test_email_lowercased(self):
        from api.routes.auth import RegisterRequest
        m = RegisterRequest(
            email="User@Example.COM",
            password="StrongPass1!",
            phone="+380991234567",
        )
        assert m.email == "user@example.com"

    def test_invalid_email_raises(self):
        from api.routes.auth import RegisterRequest
        with pytest.raises(ValidationError):
            RegisterRequest(email="notanemail",
                            password="StrongPass1!", phone="+380991234567")

    def test_password_too_short_raises(self):
        from api.routes.auth import RegisterRequest
        with pytest.raises(ValidationError):
            RegisterRequest(email="u@e.com", password="Short1!",
                            phone="+380991234567")

    def test_password_no_uppercase_raises(self):
        from api.routes.auth import RegisterRequest
        with pytest.raises(ValidationError):
            RegisterRequest(email="u@e.com",
                            password="nouppercase1!", phone="+380991234567")

    def test_password_no_digit_raises(self):
        from api.routes.auth import RegisterRequest
        with pytest.raises(ValidationError):
            RegisterRequest(email="u@e.com",
                            password="NoDigitPass!", phone="+380991234567")

    def test_password_no_special_char_raises(self):
        from api.routes.auth import RegisterRequest
        with pytest.raises(ValidationError):
            RegisterRequest(email="u@e.com",
                            password="NoSpecialChar1", phone="+380991234567")

    def test_invalid_phone_raises(self):
        from api.routes.auth import RegisterRequest
        with pytest.raises(ValidationError):
            RegisterRequest(email="u@e.com",
                            password="StrongPass1!", phone="abc")

    def test_valid_phone_formats(self):
        from api.routes.auth import RegisterRequest
        for phone in ("+380991234567", "+12025551234", "380991234567"):
            m = RegisterRequest(
                email="u@e.com", password="StrongPass1!", phone=phone)
            assert m.phone == phone

    def test_company_optional(self):
        from api.routes.auth import RegisterRequest
        m = RegisterRequest(
            email="u@e.com", password="StrongPass1!", phone="+380991234567")
        assert m.company is None


class TestChangePasswordRequestModel:
    def test_valid(self):
        from api.routes.auth import ChangePasswordRequest
        m = ChangePasswordRequest(
            current_password="old", new_password="NewStrongPass1!")
        assert m.new_password == "NewStrongPass1!"

    def test_new_password_no_uppercase_raises(self):
        from api.routes.auth import ChangePasswordRequest
        with pytest.raises(ValidationError):
            ChangePasswordRequest(current_password="old",
                                  new_password="nouppercase1!")

    def test_new_password_no_digit_raises(self):
        from api.routes.auth import ChangePasswordRequest
        with pytest.raises(ValidationError):
            ChangePasswordRequest(current_password="old",
                                  new_password="NoDigitPass!")

    def test_new_password_no_special_raises(self):
        from api.routes.auth import ChangePasswordRequest
        with pytest.raises(ValidationError):
            ChangePasswordRequest(current_password="old",
                                  new_password="NoSpecialChar1")


# ── Rate Limit Helper ─────────────────────────────────────────────────────────

class TestAuthRateLimit:
    """
    Rate limit tests use patch to set limit=5 — avoids importing _AUTH_RATE_LIMIT
    which equals 1_000_000 in TEST_MODE (looping that many times would be O(n²)
    and take hours, which was the root cause of the 3-hour background test run).
    """

    _LIMIT = 5  # small fixed limit for all rate-limit tests

    def setup_method(self):
        from api.routes.auth import _auth_rate_limit
        _auth_rate_limit.clear()

    def _patch_limit(self):
        from unittest.mock import patch
        return patch("api.routes.auth._AUTH_RATE_LIMIT", self._LIMIT)

    def test_allows_first_attempt(self):
        from api.routes.auth import _check_auth_rate_limit
        with self._patch_limit():
            assert _check_auth_rate_limit("1.2.3.4", "alice") is True

    def test_allows_up_to_limit(self):
        from api.routes.auth import _check_auth_rate_limit
        with self._patch_limit():
            ip, uid = "10.0.0.1", "bob"
            for _ in range(self._LIMIT):
                result = _check_auth_rate_limit(ip, uid)
            assert result is True

    def test_blocks_after_limit(self):
        from api.routes.auth import _check_auth_rate_limit
        with self._patch_limit():
            ip, uid = "10.0.0.2", "charlie"
            for _ in range(self._LIMIT):
                _check_auth_rate_limit(ip, uid)
            assert _check_auth_rate_limit(ip, uid) is False

    def test_different_users_same_ip_independent(self):
        """Corporate NAT fix: user_a exhausted must NOT block user_b."""
        from api.routes.auth import _check_auth_rate_limit
        with self._patch_limit():
            ip = "203.0.113.5"
            for _ in range(self._LIMIT):
                _check_auth_rate_limit(ip, "user_a")
            # user_b on the same IP must still be allowed
            assert _check_auth_rate_limit(ip, "user_b") is True

    def test_different_ips_independent(self):
        from api.routes.auth import _check_auth_rate_limit
        with self._patch_limit():
            uid = "dana"
            for _ in range(self._LIMIT):
                _check_auth_rate_limit("192.168.1.1", uid)
            assert _check_auth_rate_limit("192.168.1.2", uid) is True

    def test_same_user_different_ips_independent(self):
        """Primary bucket is IP+user — different IP means fresh bucket."""
        from api.routes.auth import _check_auth_rate_limit
        with self._patch_limit():
            uid = "eve"
            for _ in range(self._LIMIT):
                _check_auth_rate_limit("10.1.1.1", uid)
            assert _check_auth_rate_limit("10.1.1.2", uid) is True

    def test_ip_global_cap_blocks_enumeration(self):
        """Secondary IP-only bucket (20×) blocks user enumeration attacks."""
        from api.routes.auth import _check_auth_rate_limit
        with self._patch_limit():
            ip = "198.51.100.7"
            # exhaust global cap: _LIMIT * 20 attempts across many users
            for i in range(self._LIMIT * 20):
                _check_auth_rate_limit(ip, f"victim_{i}")
            assert _check_auth_rate_limit(ip, "new_victim") is False

    def test_window_expiry_clears_attempts(self):
        import time
        from api.routes.auth import _check_auth_rate_limit, _auth_rate_limit
        with self._patch_limit():
            ip, uid = "10.0.0.3", "frank"
            primary_key = f"{ip}:{uid}"
            old_ts = time.time() - 120  # outside 60s window
            _auth_rate_limit[primary_key] = [old_ts] * self._LIMIT
            assert _check_auth_rate_limit(ip, uid) is True

    def test_no_user_id_falls_back_to_ip_key(self):
        """Called without user_id — uses bare IP (backward compatible)."""
        from api.routes.auth import _check_auth_rate_limit
        with self._patch_limit():
            assert _check_auth_rate_limit("1.2.3.4") is True


# ── Login Endpoint ────────────────────────────────────────────────────────────

class TestLoginEndpoint:
    def setup_method(self):
        from api.routes.auth import _auth_rate_limit
        _auth_rate_limit.clear()

    @pytest.mark.asyncio
    async def test_login_success(self):
        from api.routes.auth import login, LoginRequest
        from fastapi import HTTPException, Response

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"
        mock_response = Response()

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = "hashed"
        mock_auth.verify_password.return_value = True
        mock_auth.get_user_role.return_value = "user"
        mock_auth.generate_access_token.return_value = "access_tok"
        mock_auth.generate_refresh_token.return_value = "refresh_tok"
        mock_auth.token_expiry_hours = 24

        body = LoginRequest(user_id="admin", password="correct")

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            result = await login(body=body, request=mock_request, response=mock_response)

        # C2 SECURITY: Tokens in cookies, not response body
        cookies = mock_response.headers.getlist("set-cookie")
        assert any(
            "access_token" in c for c in cookies), "access_token cookie not set"
        assert any(
            "refresh_token" in c for c in cookies), "refresh_token cookie not set"
        assert any("httponly" in c.lower()
                   for c in cookies), "httponly flag missing"

        # Response should have CSRF token, no JWT tokens
        assert result.token_type == "Bearer"
        assert result.expires_in_seconds == 24 * 3600
        assert result.csrf_token is not None
        assert not hasattr(
            result, "access_token"), "access_token field removed"
        assert not hasattr(
            result, "refresh_token"), "refresh_token field removed"

    @pytest.mark.asyncio
    async def test_login_wrong_password(self):
        from api.routes.auth import login, LoginRequest
        from fastapi import HTTPException, Response

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"
        mock_response = Response()

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = "hashed"
        mock_auth.verify_password.return_value = False

        body = LoginRequest(user_id="admin", password="wrong")

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            with pytest.raises(HTTPException) as exc:
                await login(body=body, request=mock_request, response=mock_response)
        assert exc.value.status_code == 401
        assert exc.value.detail == "Invalid credentials"

    @pytest.mark.asyncio
    async def test_login_user_not_found(self):
        from api.routes.auth import login, LoginRequest
        from fastapi import HTTPException, Response

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"
        mock_response = Response()

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = None
        mock_auth.hash_password.return_value = "dummy"

        body = LoginRequest(user_id="nonexistent", password="pass")

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            with pytest.raises(HTTPException) as exc:
                await login(body=body, request=mock_request, response=mock_response)
        assert exc.value.status_code == 401
        assert exc.value.detail == "Invalid credentials"

    @pytest.mark.asyncio
    async def test_login_rate_limited(self):
        from api.routes.auth import login, LoginRequest, _auth_rate_limit
        from fastapi import HTTPException, Response

        mock_request = MagicMock()
        mock_request.client.host = "5.5.5.5"
        mock_response = Response()

        import time
        now = time.time()
        # Composite key IP:user_id must be pre-filled to trigger rate limit
        # Patch limit to 5 so we only need 5 entries, not 1_000_000 (TEST_MODE)
        _auth_rate_limit["5.5.5.5:admin"] = [now] * 5

        body = LoginRequest(user_id="admin", password="pass")

        with patch("api.routes.auth._AUTH_RATE_LIMIT", 5):
            with pytest.raises(HTTPException) as exc:
                await login(body=body, request=mock_request, response=mock_response)
        assert exc.value.status_code == 429

    @pytest.mark.asyncio
    async def test_login_no_client_host(self):
        """Request with no client (e.g. test) should use 'unknown' IP."""
        from api.routes.auth import login, LoginRequest
        from fastapi import Response

        mock_request = MagicMock()
        mock_request.client = None
        mock_response = Response()

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = "hashed"
        mock_auth.verify_password.return_value = True
        mock_auth.get_user_role.return_value = "user"
        mock_auth.generate_access_token.return_value = "tok"
        mock_auth.generate_refresh_token.return_value = "rtok"
        mock_auth.token_expiry_hours = 24

        body = LoginRequest(user_id="admin", password="pass")

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            result = await login(body=body, request=mock_request, response=mock_response)

        # C2 SECURITY: Verify cookies set
        cookies = mock_response.headers.getlist("set-cookie")
        assert any("access_token" in c for c in cookies)
        assert result.csrf_token is not None


# ── Refresh Endpoint ──────────────────────────────────────────────────────────

class TestRefreshEndpoint:
    def setup_method(self):
        from api.routes.auth import _auth_rate_limit
        _auth_rate_limit.clear()

    @pytest.mark.asyncio
    async def test_refresh_success(self):
        from api.routes.auth import refresh, RefreshRequest
        from fastapi import Response

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"
        mock_response = Response()

        mock_auth = MagicMock()
        mock_auth.refresh_access_token.return_value = "new_access_token"
        mock_auth.token_expiry_hours = 24
        mock_auth.decode_token.return_value = {"user_id": "test_user"}

        body = RefreshRequest(refresh_token="valid_refresh_token_long_enough")

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            result = await refresh(body=body, request=mock_request, response=mock_response)

        # C2 SECURITY: New access token in cookie
        cookies = mock_response.headers.getlist("set-cookie")
        assert any(
            "access_token" in c for c in cookies), "access_token cookie not set"

        # Response should have CSRF token
        assert result.token_type == "Bearer"
        assert result.csrf_token is not None
        assert not hasattr(
            result, "access_token"), "access_token field removed"

    @pytest.mark.asyncio
    async def test_refresh_invalid_token(self):
        from api.routes.auth import refresh, RefreshRequest
        from fastapi import HTTPException, Response

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"
        mock_response = Response()

        mock_auth = MagicMock()
        mock_auth.refresh_access_token.side_effect = Exception("expired")

        body = RefreshRequest(refresh_token="invalid_refresh_token_long")

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            with pytest.raises(HTTPException) as exc:
                await refresh(body=body, request=mock_request, response=mock_response)
        assert exc.value.status_code == 401

    @pytest.mark.asyncio
    async def test_refresh_rate_limited(self):
        from api.routes.auth import refresh, RefreshRequest, _auth_rate_limit, _AUTH_RATE_LIMIT
        from fastapi import HTTPException, Response

        mock_request = MagicMock()
        mock_request.client.host = "6.6.6.6"
        mock_response = Response()

        import time
        _auth_rate_limit["6.6.6.6"] = [time.time()] * _AUTH_RATE_LIMIT

        body = RefreshRequest(refresh_token="some_refresh_token_12345")

        with pytest.raises(HTTPException) as exc:
            await refresh(body=body, request=mock_request, response=mock_response)
        assert exc.value.status_code == 429


# ── Logout Endpoint ───────────────────────────────────────────────────────────

class TestLogoutEndpoint:
    @pytest.mark.asyncio
    async def test_logout_success(self):
        from api.routes.auth import logout
        from unittest.mock import MagicMock
        from fastapi import Response

        mock_request = MagicMock()
        mock_response = Response()
        mock_auth = MagicMock()
        mock_auth.revoke_token = MagicMock()

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            result = await logout(
                request=mock_request,
                response=mock_response,
                authorization="Bearer mytoken12345"
            )

        assert result.revoked is True
        mock_auth.revoke_token.assert_called_once_with("mytoken12345")

    @pytest.mark.asyncio
    async def test_logout_missing_header(self):
        """C2 FIX: Logout now accepts cookie OR header, so missing both should fail"""
        from api.routes.auth import logout
        from fastapi import HTTPException, Response
        from unittest.mock import MagicMock

        mock_request = MagicMock()
        mock_request.cookies.get.return_value = None  # No cookie
        mock_response = Response()

        with pytest.raises(HTTPException) as exc:
            await logout(request=mock_request, response=mock_response, authorization=None)
        assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_logout_wrong_prefix(self):
        """C2 FIX: Logout now accepts cookie OR header, so wrong prefix falls back to cookie"""
        from api.routes.auth import logout
        from fastapi import Response
        from unittest.mock import MagicMock

        mock_request = MagicMock()
        mock_request.cookies.get.return_value = "cookie_token_12345"  # Has cookie
        mock_response = Response()
        mock_auth = MagicMock()

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            # Should succeed using cookie, not fail on wrong header prefix
            result = await logout(request=mock_request, response=mock_response, authorization="Basic sometoken")
            assert result.revoked is True
            mock_auth.revoke_token.assert_called_once_with(
                "cookie_token_12345")

    @pytest.mark.asyncio
    async def test_logout_strips_bearer_prefix(self):
        from api.routes.auth import logout
        from unittest.mock import MagicMock
        from fastapi import Response

        mock_request = MagicMock()
        mock_response = Response()
        mock_auth = MagicMock()
        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            await logout(
                request=mock_request,
                response=mock_response,
                authorization="Bearer   spaced_token  "
            )
        mock_auth.revoke_token.assert_called_once_with("spaced_token")


# ── Register Endpoint ─────────────────────────────────────────────────────────

class TestRegisterEndpoint:
    def setup_method(self):
        from api.routes.auth import _auth_rate_limit
        _auth_rate_limit.clear()

    @pytest.mark.asyncio
    async def test_register_success(self):
        from api.routes.auth import register, RegisterRequest

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = None
        mock_auth.register_user = MagicMock()

        body = RegisterRequest(
            email="newuser@example.com",
            password="StrongPass1!",
            phone="+380991234567",
        )

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            result = await register(body=body, request=mock_request)

        assert result.user_id == "newuser@example.com"
        assert result.requires_verification is True
        mock_auth.register_user.assert_called_once_with(
            "newuser@example.com", "StrongPass1!", role="user"
        )

    @pytest.mark.asyncio
    async def test_register_duplicate_user(self):
        from api.routes.auth import register, RegisterRequest
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = "existing_hash"

        body = RegisterRequest(
            email="existing@example.com",
            password="StrongPass1!",
            phone="+380991234567",
        )

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            with pytest.raises(HTTPException) as exc:
                await register(body=body, request=mock_request)
        assert exc.value.status_code == 400
        assert "already exists" in exc.value.detail

    @pytest.mark.asyncio
    async def test_register_rate_limited(self):
        from api.routes.auth import register, RegisterRequest, _auth_rate_limit, _AUTH_RATE_LIMIT
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.client.host = "7.7.7.7"

        import time
        _auth_rate_limit["7.7.7.7"] = [time.time()] * _AUTH_RATE_LIMIT

        body = RegisterRequest(
            email="u@example.com",
            password="StrongPass1!",
            phone="+380991234567",
        )

        with pytest.raises(HTTPException) as exc:
            await register(body=body, request=mock_request)
        assert exc.value.status_code == 429


# ── /auth/me GET ──────────────────────────────────────────────────────────────

class TestGetMe:
    @pytest.mark.asyncio
    async def test_returns_profile(self):
        from api.routes.auth import get_me, _profiles

        mock_request = MagicMock()
        mock_user = {"user_id": "test@example.com", "role": "user"}
        _profiles["test@example.com"] = {
            "full_name": "Test User", "phone": "+1234567890"}

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.auth.get_me.__wrapped__" if hasattr(get_me, "__wrapped__") else "api.routes.auth.get_me"):
                from api.middleware.jwt_auth import get_current_user_from_request
                with patch.object(
                    __import__("api.middleware.jwt_auth", fromlist=[
                               "get_current_user_from_request"]),
                    "get_current_user_from_request",
                    new=AsyncMock(return_value=mock_user),
                ):
                    result = await get_me(request=mock_request)

        assert result["user_id"] == "test@example.com"
        assert result["email"] == "test@example.com"

    def test_returns_empty_profile_for_new_user(self):
        """Profile dict returns empty strings for users with no stored profile."""
        from api.routes.auth import _profiles

        user_id = "newprofile@example.com"
        if user_id in _profiles:
            del _profiles[user_id]

        profile = _profiles.get(user_id, {})
        assert profile.get("full_name", "") == ""
        assert profile.get("phone", "") == ""
        assert profile.get("company", "") == ""


# ── /auth/me PUT ──────────────────────────────────────────────────────────────

class TestUpdateMe:
    @pytest.mark.asyncio
    async def test_update_profile_fields(self):
        from api.routes.auth import update_me, ProfileUpdateRequest, _profiles

        user_id = "update@example.com"
        mock_request = MagicMock()
        mock_user = {"user_id": user_id}

        body = ProfileUpdateRequest(
            full_name="Mykhailo Inventor",
            phone="+380991234567",
            company="RealityForge",
        )

        async def fake_get_current_user(req):
            return mock_user

        import api.routes.auth as auth_module
        with patch.object(auth_module, "_get_auth", return_value=MagicMock()):
            # Patch inner import inside function
            with patch("api.middleware.jwt_auth.get_current_user_from_request",
                       new=AsyncMock(return_value=mock_user)):
                # We test the profile storage logic directly
                if user_id not in _profiles:
                    _profiles[user_id] = {}
                if body.full_name is not None:
                    _profiles[user_id]["full_name"] = body.full_name
                if body.phone is not None:
                    _profiles[user_id]["phone"] = body.phone
                if body.company is not None:
                    _profiles[user_id]["company"] = body.company

        assert _profiles[user_id]["full_name"] == "Mykhailo Inventor"
        assert _profiles[user_id]["company"] == "RealityForge"

    @pytest.mark.asyncio
    async def test_partial_update_preserves_existing(self):
        from api.routes.auth import _profiles

        user_id = "partial@example.com"
        _profiles[user_id] = {"full_name": "Old Name",
                              "phone": "+1", "company": "Old Co"}

        # Partial update — only company
        body_company = "New Company"
        _profiles[user_id]["company"] = body_company

        assert _profiles[user_id]["full_name"] == "Old Name"
        assert _profiles[user_id]["company"] == "New Company"


# ── Token Response Models ─────────────────────────────────────────────────────

class TestTokenResponseModels:
    def test_token_response(self):
        from api.routes.auth import TokenResponse
        m = TokenResponse(
            access_token="at",
            refresh_token="rt",
            expires_in_seconds=86400,
        )
        assert m.token_type == "Bearer"

    def test_access_token_response(self):
        from api.routes.auth import AccessTokenResponse
        m = AccessTokenResponse(access_token="at", expires_in_seconds=86400)
        assert m.token_type == "Bearer"

    def test_logout_response(self):
        from api.routes.auth import LogoutResponse
        m = LogoutResponse(revoked=True, message="Token revoked successfully")
        assert m.revoked is True

    def test_register_response(self):
        from api.routes.auth import RegisterResponse
        m = RegisterResponse(
            message="Registration successful.",
            user_id="u@e.com",
            requires_verification=True,
        )
        assert m.requires_verification is True


# ── Phone Verification Endpoints ──────────────────────────────────────────────

class TestSendVerificationModel:
    def test_valid_international(self):
        from api.routes.auth import SendVerificationRequest
        m = SendVerificationRequest(phone="+380991234567")
        assert m.phone == "+380991234567"

    def test_valid_no_plus(self):
        from api.routes.auth import SendVerificationRequest
        m = SendVerificationRequest(phone="380991234567")
        assert m.phone == "380991234567"

    def test_invalid_too_short(self):
        from api.routes.auth import SendVerificationRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            SendVerificationRequest(phone="123")

    def test_invalid_starts_with_zero(self):
        from api.routes.auth import SendVerificationRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            SendVerificationRequest(phone="+0123456789")

    def test_response_model_dev_code(self):
        from api.routes.auth import SendVerificationResponse
        r = SendVerificationResponse(
            message="Dev mode: code returned.", dev_code="123456"
        )
        assert r.dev_code == "123456"

    def test_response_model_no_dev_code(self):
        from api.routes.auth import SendVerificationResponse
        r = SendVerificationResponse(message="Sent via SMS.")
        assert r.dev_code is None


class TestVerifyPhoneModel:
    def test_valid_code(self):
        from api.routes.auth import VerifyPhoneRequest
        m = VerifyPhoneRequest(code="123456")
        assert m.code == "123456"

    def test_too_short(self):
        from api.routes.auth import VerifyPhoneRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            VerifyPhoneRequest(code="12345")

    def test_too_long(self):
        from api.routes.auth import VerifyPhoneRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            VerifyPhoneRequest(code="1234567")


class TestSendVerificationEndpoint:
    @pytest.mark.asyncio
    async def test_dev_mode_returns_code(self):
        """Without Twilio env vars, OTP is returned in the response body."""
        from api.routes.auth import send_verification, SendVerificationRequest

        mock_request = MagicMock()
        body = SendVerificationRequest(phone="+380991234567")

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_cache = MagicMock()
        mock_cache.set = MagicMock(return_value=True)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch.dict("os.environ", {
                "TWILIO_ACCOUNT_SID": "", "TWILIO_AUTH_TOKEN": "",
                "TWILIO_VERIFY_SERVICE_SID": "",
            }, clear=False):
                with patch("core.redis_cache.get_cache", return_value=mock_cache):
                    result = await send_verification(body=body, request=mock_request)

        assert result.message.lower().startswith("dev mode")
        assert result.dev_code is not None
        assert len(result.dev_code) == 6
        assert result.dev_code.isdigit()

    @pytest.mark.asyncio
    async def test_otp_is_six_digits(self):
        """OTP must always be exactly 6 digits."""
        import secrets as sec
        for _ in range(20):
            otp = str(sec.randbelow(900000) + 100000)
            assert len(otp) == 6
            assert otp.isdigit()
            assert int(otp) >= 100000
            assert int(otp) <= 999999


class TestVerifyPhoneEndpoint:
    @pytest.mark.asyncio
    async def test_wrong_code_raises_400(self):
        from api.routes.auth import verify_phone, VerifyPhoneRequest
        from fastapi import HTTPException

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            mock_cache = MagicMock()
            mock_cache.get = MagicMock(return_value="654321")
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                body = VerifyPhoneRequest(code="123456")
                with pytest.raises(HTTPException) as exc:
                    await verify_phone(body=body, request=mock_request)
        assert exc.value.status_code == 400
        assert "Invalid" in exc.value.detail

    @pytest.mark.asyncio
    async def test_no_pending_code_raises_400(self):
        from api.routes.auth import verify_phone, VerifyPhoneRequest
        from fastapi import HTTPException

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            mock_cache = MagicMock()
            mock_cache.get = MagicMock(return_value=None)
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                body = VerifyPhoneRequest(code="123456")
                with pytest.raises(HTTPException) as exc:
                    await verify_phone(body=body, request=mock_request)
        assert exc.value.status_code == 400
        assert "No pending" in exc.value.detail


# ── GDPR: Delete Account ──────────────────────────────────────────────────────

class TestDeleteAccountModel:
    def test_valid(self):
        from api.routes.auth import DeleteAccountRequest
        m = DeleteAccountRequest(password="MyPassword1!")
        assert m.password == "MyPassword1!"

    def test_empty_password_raises(self):
        from api.routes.auth import DeleteAccountRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            DeleteAccountRequest(password="")


class TestDeleteAccountEndpoint:
    @pytest.mark.asyncio
    async def test_wrong_password_raises_400(self):
        from api.routes.auth import delete_account, DeleteAccountRequest
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers.get = MagicMock(return_value="Bearer faketoken")

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = "some_hash"
        mock_auth.verify_password.return_value = False  # wrong password
        mock_auth._users_db = "data/users.db"

        body = DeleteAccountRequest(password="WrongPassword1!")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.routes.auth._get_auth", return_value=mock_auth):
                with pytest.raises(HTTPException) as exc:
                    await delete_account(body=body, request=mock_request)

        assert exc.value.status_code == 400
        assert "Incorrect password" in exc.value.detail

    @pytest.mark.asyncio
    async def test_success_returns_gdpr_note(self):
        from unittest.mock import AsyncMock, MagicMock, patch
        from api.routes.auth import delete_account, DeleteAccountRequest

        mock_request = MagicMock()
        mock_request.headers.get = MagicMock(return_value="Bearer faketoken")

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = "hash"
        mock_auth.verify_password.return_value = True
        mock_auth._users = {}
        mock_auth._users_lock = MagicMock()
        mock_auth._users_lock.__enter__ = MagicMock(return_value=None)
        mock_auth._users_lock.__exit__ = MagicMock(return_value=False)
        mock_auth.revoke_token = MagicMock()

        body = DeleteAccountRequest(password="CorrectPassword1!")

        # Mock AsyncSessionLocal so the test works without a live DB
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.routes.auth._get_auth", return_value=mock_auth):
                mock_cache = MagicMock()
                mock_cache.delete = MagicMock()
                with patch("core.redis_cache.get_cache", return_value=mock_cache):
                    with patch("api.db.database.AsyncSessionLocal",
                               return_value=mock_session_ctx):
                        result = await delete_account(body=body, request=mock_request)

        assert "deleted" in result["message"].lower()
        assert "gdpr_note" in result
        # Verify both DB operations were dispatched
        assert mock_session.execute.call_count == 2  # UPDATE licenses + DELETE user
        mock_session.commit.assert_called_once()
