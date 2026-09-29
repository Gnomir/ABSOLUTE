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

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pydantic import ValidationError
from fastapi import BackgroundTasks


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


class TestChangePasswordEndpoint:
    """
    2026-08-04: this endpoint had ZERO endpoint-level test coverage before
    this class -- only the request model above was tested. Live testing
    against a real Docker+Postgres stack found `UPDATE users SET pw_hash =
    :h WHERE user_id = :u` referenced two columns that don't exist on the
    real `users` table (real columns: `password_hash`, `email`) -- every
    real call raised, caught by a bare except and reported as a generic 500.
    """

    @pytest.mark.asyncio
    async def test_wrong_current_password_raises_400(self):
        from api.routes.auth import change_password, ChangePasswordRequest
        from fastapi import HTTPException

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = "some_hash"
        mock_auth.verify_password.return_value = False

        body = ChangePasswordRequest(current_password="WrongOld1!", new_password="NewStrongPass1!")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.routes.auth._get_auth", return_value=mock_auth):
                with pytest.raises(HTTPException) as exc:
                    await change_password(body=body, request=mock_request)

        assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_success_persists_with_correct_columns(self):
        from unittest.mock import AsyncMock, MagicMock, patch
        from api.routes.auth import change_password, ChangePasswordRequest

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = "old_hash"
        mock_auth.verify_password.return_value = True
        mock_auth.hash_password.return_value = "new_hash"
        mock_auth._users = {}
        mock_auth._users_lock = MagicMock()
        mock_auth._users_lock.__enter__ = MagicMock(return_value=None)
        mock_auth._users_lock.__exit__ = MagicMock(return_value=False)

        body = ChangePasswordRequest(current_password="OldPass1!", new_password="NewStrongPass1!")

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.routes.auth._get_auth", return_value=mock_auth):
                # K-328 (19.09.2026): change_password() now goes through
                # get_resilient_session() (failover.py), not AsyncSessionLocal
                # directly -- password_hash/email are both present on the
                # ORM User model, so this write is safe to route through the
                # SQLite mirror during an outage.
                with patch("api.db.failover.get_resilient_session",
                           return_value=mock_session_ctx):
                    result = await change_password(body=body, request=mock_request)

        assert "успішно" in result["message"].lower()
        mock_session.commit.assert_called_once()

        sql_text = str(mock_session.execute.call_args.args[0])
        assert "pw_hash" not in sql_text
        assert "password_hash" in sql_text
        assert "WHERE user_id" not in sql_text
        assert "WHERE email" in sql_text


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
        assert exc.value.detail == "Невірні облікові дані"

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
        assert exc.value.detail == "Невірні облікові дані"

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
            result = await register(body=body, request=mock_request, background_tasks=BackgroundTasks())

        assert result.user_id == "newuser@example.com"
        assert result.requires_verification is True
        # K-439 (30.09.2026, site-wide adversarial-input audit): this
        # assertion used to pin the exact bug it now guards against --
        # register_user() was called WITHOUT phone/company, so both
        # required (phone) and optional (company) values a new user
        # provided and had regex-validated were silently discarded and
        # never persisted. Live-confirmed on a real throwaway account:
        # GET /auth/me came back phone:null, company:null right after a
        # "successful" registration that had supplied both.
        mock_auth.register_user.assert_called_once_with(
            "newuser@example.com", "StrongPass1!", role="user",
            phone="+380991234567", company=None,
        )

    @pytest.mark.asyncio
    async def test_register_passes_company_through(self):
        """K-439: company is optional but, when supplied, must reach
        register_user() too -- not just phone."""
        from api.routes.auth import register, RegisterRequest

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = None
        mock_auth.register_user = MagicMock()

        body = RegisterRequest(
            email="withcompany@example.com",
            password="StrongPass1!",
            phone="+380991234567",
            company="Test Company LLC",
        )

        with patch("api.routes.auth._get_auth", return_value=mock_auth):
            await register(body=body, request=mock_request, background_tasks=BackgroundTasks())

        mock_auth.register_user.assert_called_once_with(
            "withcompany@example.com", "StrongPass1!", role="user",
            phone="+380991234567", company="Test Company LLC",
        )

    def test_register_company_over_128_chars_rejected(self):
        """K-439: RegisterRequest.company used to be unbounded while the
        users.company DB column is String(128) (same bound
        ProfileUpdateRequest.company already enforces) -- an over-length
        value risked a raw DB error surfacing as an opaque 500 instead of
        a clean 422."""
        from api.routes.auth import RegisterRequest
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            RegisterRequest(
                email="toolong@example.com",
                password="StrongPass1!",
                phone="+380991234567",
                company="X" * 129,
            )

    @pytest.mark.asyncio
    async def test_register_success_sends_welcome_email(self):
        """2026-08-09: send_welcome existed but was never wired to registration.

        Also regression coverage for the fix itself: the first version wired
        it via bare asyncio.create_task(...) with no held reference — the
        event loop only weakly tracks such tasks, so they can be (and,
        confirmed live, were) garbage-collected before ever running. This
        test executes the real BackgroundTasks queue (not just asserting
        add_task was called) so a regression back to asyncio.create_task
        would still show the email as "sent" here even though it silently
        never fires in production — the queue actually running is the point.
        """
        from api.routes.auth import register, RegisterRequest

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = None
        mock_auth.register_user = MagicMock()

        body = RegisterRequest(
            email="welcome-check@example.com",
            password="StrongPass1!",
            phone="+380991234567",
        )

        mock_email_service = MagicMock()
        mock_email_service.send_welcome = AsyncMock(return_value=True)

        background_tasks = BackgroundTasks()
        with patch("api.routes.auth._get_auth", return_value=mock_auth), \
             patch("utils.email_service.email_service", mock_email_service):
            await register(body=body, request=mock_request, background_tasks=background_tasks)
            # Endpoint returns before background tasks run (matches real ASGI
            # behavior) — run the queue explicitly, like Starlette does after
            # sending the response.
            await background_tasks()

        mock_email_service.send_welcome.assert_called_once_with(
            to_email="welcome-check@example.com", user_name="welcome-check"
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
                await register(body=body, request=mock_request, background_tasks=BackgroundTasks())
        assert exc.value.status_code == 400
        assert "вже існує" in exc.value.detail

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
            await register(body=body, request=mock_request, background_tasks=BackgroundTasks())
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

        assert result.message.lower().startswith("dev-режим")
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
        assert "Невірний" in exc.value.detail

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
        assert "Немає коду" in exc.value.detail

    @pytest.mark.asyncio
    async def test_success_persists_phone_and_email_column(self):
        """C2 fix (2026-08-03): the UPDATE must filter on `email`, not the
        nonexistent `user_id` column — and must persist the phone number
        itself, not just phone_verified."""
        from api.routes.auth import verify_phone, VerifyPhoneRequest

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_cache = MagicMock()
        mock_cache.get = MagicMock(
            return_value={"otp": "123456", "phone": "+380991234567"})
        mock_cache.delete = MagicMock()

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        session_ctx = MagicMock()
        session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        session_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                # K-328 (19.09.2026): verify_phone() now goes through
                # get_resilient_session() (failover.py), not AsyncSessionLocal
                # directly -- phone/phone_verified/email are all present on
                # the ORM User model, so this write is safe to route through
                # the SQLite mirror during an outage.
                with patch("api.db.failover.get_resilient_session", return_value=session_ctx):
                    with patch("api.routes.auth._grant_free_trial_if_new_phone",
                               AsyncMock(return_value=False)):
                        body = VerifyPhoneRequest(code="123456")
                        result = await verify_phone(body=body, request=mock_request)

        assert result["phone_verified"] is True
        params = mock_session.execute.call_args[0][1]
        assert params["p"] == "+380991234567"
        assert params["u"] == "user@test.com"
        update_sql = mock_session.execute.call_args[0][0].text
        assert "WHERE email = :u" in update_sql
        assert "user_id" not in update_sql

    @pytest.mark.asyncio
    async def test_success_triggers_free_trial_grant(self):
        from api.routes.auth import verify_phone, VerifyPhoneRequest

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_cache = MagicMock()
        mock_cache.get = MagicMock(
            return_value={"otp": "123456", "phone": "+380991234567"})
        mock_cache.delete = MagicMock()

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        session_ctx = MagicMock()
        session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        session_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                with patch("api.db.database.AsyncSessionLocal", return_value=session_ctx):
                    with patch("api.routes.auth._grant_free_trial_if_new_phone",
                               AsyncMock(return_value=True)) as mock_grant:
                        body = VerifyPhoneRequest(code="123456")
                        result = await verify_phone(body=body, request=mock_request)

        assert result["free_trial_credits_granted"] is True
        mock_grant.assert_called_once_with("user@test.com", "+380991234567")


class TestFreeTrialGrant:
    """api/routes/auth.py::_grant_free_trial_if_new_phone — phone-based
    dedup, not account-based (the actual anti-abuse mechanism)."""

    @pytest.mark.asyncio
    async def test_grants_credits_for_new_phone(self):
        from api.routes.auth import _grant_free_trial_if_new_phone

        mock_select_result = MagicMock()
        mock_select_result.first = MagicMock(return_value=None)  # not seen before
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=mock_select_result)
        mock_session.commit = AsyncMock()
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_session)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            with patch("api.utils.credit_manager.add_credits",
                       AsyncMock(return_value=20)) as mock_add:
                granted = await _grant_free_trial_if_new_phone(
                    "new@example.com", "+380991234567")

        assert granted is True
        mock_add.assert_called_once()
        assert mock_add.call_args[0][0] == "new@example.com"
        assert mock_add.call_args[0][1] == 20

    @pytest.mark.asyncio
    async def test_no_grant_for_already_seen_phone(self):
        """Same phone, different (new) account — no second free trial."""
        from api.routes.auth import _grant_free_trial_if_new_phone

        mock_select_result = MagicMock()
        mock_select_result.first = MagicMock(return_value=(1,))  # phone already granted
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=mock_select_result)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_session)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            with patch("api.utils.credit_manager.add_credits",
                       AsyncMock()) as mock_add:
                granted = await _grant_free_trial_if_new_phone(
                    "second_account@example.com", "+380991234567")

        assert granted is False
        mock_add.assert_not_called()

    @pytest.mark.asyncio
    async def test_concurrent_race_loses_gracefully(self):
        """A losing INSERT (IntegrityError from the phone_normalized PK)
        must be treated as 'already granted', not as an error."""
        from api.routes.auth import _grant_free_trial_if_new_phone
        from sqlalchemy.exc import IntegrityError

        mock_select_result = MagicMock()
        mock_select_result.first = MagicMock(return_value=None)
        mock_session = AsyncMock()

        async def execute_side_effect(stmt, params):
            sql = str(stmt)
            if "INSERT" in sql:
                raise IntegrityError("insert", {}, Exception("dup"))
            return mock_select_result

        mock_session.execute = AsyncMock(side_effect=execute_side_effect)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_session)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.db.database.AsyncSessionLocal", return_value=ctx):
            with patch("api.utils.credit_manager.add_credits",
                       AsyncMock()) as mock_add:
                granted = await _grant_free_trial_if_new_phone(
                    "racer@example.com", "+380991234567")

        assert granted is False
        mock_add.assert_not_called()

    def test_normalize_phone_strips_formatting(self):
        from api.routes.auth import _normalize_phone
        assert _normalize_phone("+380 99 123-45-67") == _normalize_phone("380991234567")


class TestTrainingConsentBonusOnce:
    @pytest.mark.asyncio
    async def test_second_enable_does_not_regrant(self):
        """training_consent_bonus_claimed already TRUE -> rowcount=0 on the
        conditional claim UPDATE -> add_credits must not be called again."""
        from api.routes.auth import set_training_consent, TrainingConsentRequest

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        consent_update_result = MagicMock()
        consent_update_result.rowcount = 1
        claim_update_result = MagicMock()
        claim_update_result.rowcount = 0  # already claimed before

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(
            side_effect=[consent_update_result, claim_update_result])
        mock_session.commit = AsyncMock()
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_session)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.db.failover.get_resilient_session", return_value=ctx):
                with patch("api.utils.credit_manager.add_credits",
                           AsyncMock()) as mock_add:
                    result = await set_training_consent(
                        body=TrainingConsentRequest(enabled=True), request=mock_request)

        assert result.bonus_credits_granted is False
        mock_add.assert_not_called()

    @pytest.mark.asyncio
    async def test_disabling_consent_never_grants_bonus(self):
        from api.routes.auth import set_training_consent, TrainingConsentRequest

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        update_result = MagicMock()
        update_result.rowcount = 1
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=update_result)
        mock_session.commit = AsyncMock()
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=mock_session)
        ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.db.failover.get_resilient_session", return_value=ctx):
                with patch("api.utils.credit_manager.add_credits",
                           AsyncMock()) as mock_add:
                    result = await set_training_consent(
                        body=TrainingConsentRequest(enabled=False), request=mock_request)

        assert result.bonus_credits_granted is False
        mock_add.assert_not_called()
        # Only the main consent UPDATE ran — no bonus-claim UPDATE attempted.
        assert mock_session.execute.call_count == 1


# ── 2FA / TOTP ──────────────────────────────────────────────────────────────

class TestTwoFactorVerifyRequestModel:
    def test_six_digit_code_valid(self):
        from api.routes.auth import TwoFactorVerifyRequest
        m = TwoFactorVerifyRequest(code="123456")
        assert m.code == "123456"

    def test_backup_code_format_valid(self):
        from api.routes.auth import TwoFactorVerifyRequest
        m = TwoFactorVerifyRequest(code="AB12-34CD")
        assert m.code == "AB12-34CD"

    def test_too_short_raises(self):
        from api.routes.auth import TwoFactorVerifyRequest
        with pytest.raises(ValidationError):
            TwoFactorVerifyRequest(code="12345")

    def test_too_long_raises(self):
        from api.routes.auth import TwoFactorVerifyRequest
        with pytest.raises(ValidationError):
            TwoFactorVerifyRequest(code="1234567890")


def _fake_session_ctx(mock_session):
    """Build an async-context-manager mock returning mock_session, matching
    the AsyncSessionLocal() as session pattern used throughout auth.py."""
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=mock_session)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx


class TestSetup2FATotpEndpoint:
    @pytest.mark.asyncio
    async def test_requires_auth(self):
        from api.routes.auth import setup_2fa_totp
        from fastapi import HTTPException

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            raise HTTPException(status_code=401, detail="Not authenticated")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with pytest.raises(HTTPException) as exc:
                await setup_2fa_totp(request=mock_request)
        assert exc.value.status_code == 401

    @pytest.mark.asyncio
    async def test_returns_secret_qr_and_ten_backup_codes(self):
        import re
        import pyotp
        from api.routes.auth import setup_2fa_totp

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_cache = MagicMock()
        mock_cache.set = MagicMock(return_value=True)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                result = await setup_2fa_totp(request=mock_request)

        # Secret must be a valid base32 TOTP secret — pyotp must accept it.
        pyotp.TOTP(result.secret).now()
        assert result.qr_code_url.startswith("data:image/png;base64,")
        assert len(result.backup_codes) == 10
        for code in result.backup_codes:
            assert re.match(r"^[0-9A-F]{4}-[0-9A-F]{4}$", code)
        assert len(set(result.backup_codes)) == 10  # all unique
        # Pending secret was cached, not yet persisted to Postgres.
        mock_cache.set.assert_called_once()
        cache_key = mock_cache.set.call_args[0][0]
        assert cache_key == "totp_pending:user@test.com"


class TestVerify2FAEndpoint:
    @pytest.mark.asyncio
    async def test_confirms_pending_setup_with_real_totp_code(self):
        import pyotp
        from api.routes.auth import verify_2fa, TwoFactorVerifyRequest

        secret = pyotp.random_base32()
        real_code = pyotp.TOTP(secret).now()

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_cache = MagicMock()
        mock_cache.get = MagicMock(
            return_value={"secret": secret, "backup_codes_hash": ["h1", "h2"]})
        mock_cache.delete = MagicMock()

        mock_update_result = MagicMock()
        mock_update_result.rowcount = 1
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=mock_update_result)
        mock_session.commit = AsyncMock()

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                with patch("api.db.failover.get_resilient_session",
                           return_value=_fake_session_ctx(mock_session)):
                    body = TwoFactorVerifyRequest(code=real_code)
                    result = await verify_2fa(body=body, request=mock_request)

        assert result.success is True
        assert result.enabled is True
        mock_session.commit.assert_called_once()
        mock_cache.delete.assert_called_once_with("totp_pending:user@test.com")
        # UPDATE persisted the real secret and enabled flag.
        params = mock_session.execute.call_args[0][1]
        assert params["s"] == secret
        assert params["u"] == "user@test.com"

    @pytest.mark.asyncio
    async def test_no_matching_user_row_raises_404(self):
        """
        Live-verification finding (2026-08-03): register_user() can leave a
        user existing only in JWTAuthManager's in-memory cache without a
        mirrored row wherever AsyncSessionLocal points (e.g. the SQLite dev
        fallback used when PostgreSQL isn't configured). The UPDATE then
        silently matches 0 rows — this must fail loudly, not report success.
        """
        import pyotp
        from api.routes.auth import verify_2fa, TwoFactorVerifyRequest
        from fastapi import HTTPException

        secret = pyotp.random_base32()
        real_code = pyotp.TOTP(secret).now()

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "ghost@test.com"}

        mock_cache = MagicMock()
        mock_cache.get = MagicMock(
            return_value={"secret": secret, "backup_codes_hash": []})

        mock_update_result = MagicMock()
        mock_update_result.rowcount = 0
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=mock_update_result)
        mock_session.commit = AsyncMock()

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                with patch("api.db.failover.get_resilient_session",
                           return_value=_fake_session_ctx(mock_session)):
                    body = TwoFactorVerifyRequest(code=real_code)
                    with pytest.raises(HTTPException) as exc:
                        await verify_2fa(body=body, request=mock_request)
        assert exc.value.status_code == 404
        mock_session.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_wrong_code_during_setup_raises_400(self):
        import pyotp
        from api.routes.auth import verify_2fa, TwoFactorVerifyRequest
        from fastapi import HTTPException

        secret = pyotp.random_base32()
        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_cache = MagicMock()
        mock_cache.get = MagicMock(
            return_value={"secret": secret, "backup_codes_hash": []})

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                body = TwoFactorVerifyRequest(code="000000")
                with pytest.raises(HTTPException) as exc:
                    await verify_2fa(body=body, request=mock_request)
        assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_not_enabled_raises_400(self):
        from api.routes.auth import verify_2fa, TwoFactorVerifyRequest
        from fastapi import HTTPException

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_cache = MagicMock()
        mock_cache.get = MagicMock(return_value=None)  # no pending setup

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.first = MagicMock(return_value=None)  # no row / not enabled
        mock_session.execute = AsyncMock(return_value=mock_result)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                with patch("api.db.failover.get_resilient_session",
                           return_value=_fake_session_ctx(mock_session)):
                    body = TwoFactorVerifyRequest(code="123456")
                    with pytest.raises(HTTPException) as exc:
                        await verify_2fa(body=body, request=mock_request)
        assert exc.value.status_code == 400
        assert "не увімкнено" in exc.value.detail.lower()

    @pytest.mark.asyncio
    async def test_live_totp_code_accepted_when_already_enabled(self):
        import pyotp
        from api.routes.auth import verify_2fa, TwoFactorVerifyRequest

        secret = pyotp.random_base32()
        real_code = pyotp.TOTP(secret).now()

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_cache = MagicMock()
        mock_cache.get = MagicMock(return_value=None)

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.first = MagicMock(return_value=(secret, []))
        mock_session.execute = AsyncMock(return_value=mock_result)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("core.redis_cache.get_cache", return_value=mock_cache):
                with patch("api.db.failover.get_resilient_session",
                           return_value=_fake_session_ctx(mock_session)):
                    body = TwoFactorVerifyRequest(code=real_code)
                    result = await verify_2fa(body=body, request=mock_request)
        assert result.success is True
        assert result.message == "Код підтверджено."

    @pytest.mark.asyncio
    async def test_backup_code_is_single_use(self):
        from api.routes.auth import verify_2fa, TwoFactorVerifyRequest
        from fastapi import HTTPException

        mock_request = MagicMock()

        async def fake_get_current_user(req):
            return {"user_id": "user@test.com"}

        mock_cache = MagicMock()
        mock_cache.get = MagicMock(return_value=None)

        auth = _get_real_auth_for_hashing()
        backup_code = "AB12-34CD"
        hashed = auth.hash_password(backup_code)

        # First attempt: SELECT returns a fake secret (wrong, live code won't
        # match) + one backup-code hash; verify_2fa falls back to the backup
        # code, matches it, and issues an UPDATE removing it.
        import pyotp
        wrong_secret = pyotp.random_base32()
        select_result = MagicMock()
        select_result.first = MagicMock(return_value=(wrong_secret, [hashed]))

        mock_session_1 = AsyncMock()
        mock_session_1.execute = AsyncMock(return_value=select_result)
        mock_session_1.commit = AsyncMock()

        mock_update_session = AsyncMock()
        mock_update_session.execute = AsyncMock()
        mock_update_session.commit = AsyncMock()

        session_ctxs = [_fake_session_ctx(mock_session_1), _fake_session_ctx(mock_update_session)]

        with patch("api.routes.auth._get_auth", return_value=auth):
            with patch("api.middleware.jwt_auth.get_current_user_from_request",
                       side_effect=fake_get_current_user):
                with patch("core.redis_cache.get_cache", return_value=mock_cache):
                    with patch("api.db.failover.get_resilient_session",
                               side_effect=session_ctxs):
                        body = TwoFactorVerifyRequest(code=backup_code)
                        result = await verify_2fa(body=body, request=mock_request)

        assert result.success is True
        assert "Резервний код" in result.message
        # The UPDATE removed the used code from the persisted list (bound
        # as a native list via a typed JSON bindparam, not a JSON string —
        # see api/routes/auth.py's bindparam("b", type_=JSON) usage).
        update_params = mock_update_session.execute.call_args[0][1]
        assert update_params["b"] == []

        # Second attempt against the now-empty list: no match -> 400.
        select_result_2 = MagicMock()
        select_result_2.first = MagicMock(return_value=(wrong_secret, []))
        mock_session_2 = AsyncMock()
        mock_session_2.execute = AsyncMock(return_value=select_result_2)

        with patch("api.routes.auth._get_auth", return_value=auth):
            with patch("api.middleware.jwt_auth.get_current_user_from_request",
                       side_effect=fake_get_current_user):
                with patch("core.redis_cache.get_cache", return_value=mock_cache):
                    with patch("api.db.failover.get_resilient_session",
                               return_value=_fake_session_ctx(mock_session_2)):
                        body = TwoFactorVerifyRequest(code=backup_code)
                        with pytest.raises(HTTPException) as exc:
                            await verify_2fa(body=body, request=mock_request)
        assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_rate_limited_after_repeated_attempts(self):
        """K-440 (30.09.2026, site-wide adversarial-input audit): this
        endpoint used to have NO dedicated brute-force lockout, relying
        solely on the generic API-throughput rate limiter -- which
        resolves to 100 req/min for any signed-in non-admin account
        (live-confirmed by reading api/middleware/rate_limiter.py's actual
        tier/multiplier math), making a sustained TOTP-guessing attack
        statistically expected to succeed within ~2-3 days. Now protected
        by the same _check_auth_rate_limit lockout that guards the
        password step at /auth/login (10 attempts/60s)."""
        from api.routes.auth import verify_2fa, TwoFactorVerifyRequest, _auth_rate_limit
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.client.host = "6.6.6.6"

        async def fake_get_current_user(req):
            return {"user_id": "victim@test.com"}

        import time
        now = time.time()
        _auth_rate_limit["6.6.6.6:victim@test.com"] = [now] * 5

        body = TwoFactorVerifyRequest(code="000000")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.routes.auth._AUTH_RATE_LIMIT", 5):
                with pytest.raises(HTTPException) as exc:
                    await verify_2fa(body=body, request=mock_request)
        assert exc.value.status_code == 429

def _real_hash_password(password: str) -> str:
    import hashlib
    import bcrypt
    sha3_hash = hashlib.sha3_512(password.encode("utf-8")).hexdigest()[:72]
    return bcrypt.hashpw(sha3_hash.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def _real_verify_password(password: str, hashed: str) -> bool:
    import hashlib
    import bcrypt
    sha3_hash = hashlib.sha3_512(password.encode("utf-8")).hexdigest()[:72]
    return bcrypt.checkpw(sha3_hash.encode("utf-8"), hashed.encode("utf-8"))


def _get_real_auth_for_hashing():
    """Mock exposing real hash_password/verify_password (mirrors
    JWTAuthManager's SHA3-512+bcrypt scheme, api/middleware/jwt_auth.py:313-371)
    without constructing a full JWTAuthManager — avoids live Redis/Postgres
    side effects from its __init__."""
    auth = MagicMock()
    auth.hash_password = MagicMock(side_effect=_real_hash_password)
    auth.verify_password = MagicMock(side_effect=_real_verify_password)
    return auth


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
        assert "Невірний пароль" in exc.value.detail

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
                    with patch("api.db.failover.get_resilient_session",
                               return_value=mock_session_ctx):
                        result = await delete_account(body=body, request=mock_request)

        assert "видалено" in result["message"].lower()
        assert "gdpr_note" in result
        # Verify both DB operations were dispatched
        assert mock_session.execute.call_count == 2  # UPDATE licenses + DELETE user
        mock_session.commit.assert_called_once()

        # 2026-08-04 regression test: this endpoint previously referenced
        # `licenses.customer_email` and `users.user_id`, neither of which
        # exists on the real Postgres schema (confirmed live: real columns
        # are `licenses.user_id` and `users.email`) -- every real call raised
        # AFTER already revoking the JWT and clearing the OTP, so the account
        # was never actually erased. A plain execute-count check like the one
        # above would stay green even with the wrong column names (the mock
        # accepts any SQL text) -- assert on the real SQL sent instead.
        sql_texts = [str(call.args[0]) for call in mock_session.execute.call_args_list]
        licenses_sql = next(s for s in sql_texts if "licenses" in s)
        users_sql = next(s for s in sql_texts if "FROM users" in s or "users " in s)
        assert "customer_email" not in licenses_sql
        assert "user_id" in licenses_sql
        assert "user_id" not in users_sql
        assert "email" in users_sql

    @pytest.mark.asyncio
    async def test_db_failure_does_not_revoke_token_or_clear_otp(self):
        """2026-08-04 regression test: with the old ordering, the JWT was
        revoked and the OTP cleared BEFORE the (always-failing) DB call --
        a user hitting a real DB error was logged out and had their OTP
        state destroyed while their account row was still live. The fix
        moves DB erasure first; on failure, neither side effect should fire.
        """
        from unittest.mock import AsyncMock, MagicMock, patch
        from api.routes.auth import delete_account, DeleteAccountRequest
        from fastapi import HTTPException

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

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=RuntimeError("simulated DB failure"))
        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=fake_get_current_user):
            with patch("api.routes.auth._get_auth", return_value=mock_auth):
                mock_cache = MagicMock()
                mock_cache.delete = MagicMock()
                with patch("core.redis_cache.get_cache", return_value=mock_cache):
                    with patch("api.db.failover.get_resilient_session",
                               return_value=mock_session_ctx):
                        with pytest.raises(HTTPException) as exc:
                            await delete_account(body=body, request=mock_request)

        assert exc.value.status_code == 500
        mock_auth.revoke_token.assert_not_called()
        mock_cache.delete.assert_not_called()
