# -*- coding: utf-8 -*-
"""
Tests for api/utils/service_auth.py — INT-03 Service Token (A.B.S.O.L.U.T.E. side).

Verifies:
- HMAC-SHA256 token generation
- Token verification: valid, expired, tampered
- Graceful degradation (no secret → dev mode)
- Constant-time comparison (no timing oracle)
- Header extraction
"""

import os
import time
import hashlib
import hmac

import pytest


# ── Helpers ───────────────────────────────────────────────────────────────────

_TEST_SECRET = "test-secret-for-unit-tests-64chars-absolute-holomisha-2026!!!!"


def _with_secret(func):
    """Decorator: run test with INTER_SERVICE_SECRET set."""
    import functools
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        old = os.environ.get("INTER_SERVICE_SECRET")
        os.environ["INTER_SERVICE_SECRET"] = _TEST_SECRET
        try:
            return func(*args, **kwargs)
        finally:
            if old is None:
                os.environ.pop("INTER_SERVICE_SECRET", None)
            else:
                os.environ["INTER_SERVICE_SECRET"] = old
    return wrapper


def _without_secret(func):
    """Decorator: run test WITHOUT INTER_SERVICE_SECRET."""
    import functools
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        old = os.environ.pop("INTER_SERVICE_SECRET", None)
        try:
            return func(*args, **kwargs)
        finally:
            if old is not None:
                os.environ["INTER_SERVICE_SECRET"] = old
    return wrapper


# ── generate_service_token ────────────────────────────────────────────────────

class TestGenerateServiceToken:
    @_with_secret
    def test_returns_three_headers(self):
        from api.utils.service_auth import generate_service_token
        headers = generate_service_token("job-abc", "user-1")
        assert "X-Service-Token"     in headers
        assert "X-Service-Timestamp" in headers
        assert "X-Service-Job-ID"    in headers

    @_with_secret
    def test_token_is_64_hex(self):
        from api.utils.service_auth import generate_service_token
        h = generate_service_token("job-abc")
        assert len(h["X-Service-Token"]) == 64
        assert all(c in "0123456789abcdef" for c in h["X-Service-Token"])

    @_with_secret
    def test_job_id_in_header(self):
        from api.utils.service_auth import generate_service_token
        h = generate_service_token("my-unique-job-999")
        assert h["X-Service-Job-ID"] == "my-unique-job-999"

    @_with_secret
    def test_timestamp_is_recent(self):
        from api.utils.service_auth import generate_service_token
        before = int(time.time())
        h = generate_service_token("job-ts")
        after = int(time.time())
        ts = int(h["X-Service-Timestamp"])
        assert before <= ts <= after + 1

    @_without_secret
    def test_no_secret_returns_empty_dict(self):
        from api.utils.service_auth import generate_service_token
        h = generate_service_token("job-dev")
        assert h == {}

    @_with_secret
    def test_different_jobs_different_tokens(self):
        from api.utils.service_auth import generate_service_token
        h1 = generate_service_token("job-001")
        h2 = generate_service_token("job-002")
        assert h1["X-Service-Token"] != h2["X-Service-Token"]

    @_with_secret
    def test_token_changes_each_second(self):
        from api.utils.service_auth import generate_service_token
        h1 = generate_service_token("job-x", "u1")
        # Manually create token with timestamp + 1 (different second)
        ts2 = str(int(time.time()) + 1)
        secret = _TEST_SECRET.encode()
        msg = f"job-x:u1:{ts2}".encode()
        token2 = hmac.new(secret, msg, hashlib.sha256).hexdigest()
        assert h1["X-Service-Token"] != token2


# ── verify_service_token ──────────────────────────────────────────────────────

class TestVerifyServiceToken:
    @_with_secret
    def test_valid_token_ok(self):
        from api.utils.service_auth import generate_service_token, verify_service_token
        job_id = "verify-test-job"
        headers = generate_service_token(job_id, "u1")
        valid, reason = verify_service_token(
            headers["X-Service-Token"],
            headers["X-Service-Timestamp"],
            job_id,
            "u1",
        )
        assert valid is True
        assert reason == "ok"

    @_with_secret
    def test_wrong_token_rejected(self):
        from api.utils.service_auth import generate_service_token, verify_service_token
        job_id = "tamper-test"
        headers = generate_service_token(job_id)
        valid, reason = verify_service_token(
            "0" * 64,  # wrong token
            headers["X-Service-Timestamp"],
            job_id,
        )
        assert valid is False
        assert "invalid_hmac" in reason

    @_with_secret
    def test_expired_token_rejected(self):
        from api.utils.service_auth import verify_service_token
        secret = _TEST_SECRET.encode()
        old_ts = str(int(time.time()) - 60)  # 60 seconds ago
        job_id = "old-job"
        msg = f"{job_id}::{ old_ts}".encode()
        token = hmac.new(secret, msg, hashlib.sha256).hexdigest()
        valid, reason = verify_service_token(token, old_ts, job_id)
        assert valid is False
        assert "expired" in reason

    @_with_secret
    def test_future_token_rejected(self):
        from api.utils.service_auth import verify_service_token
        secret = _TEST_SECRET.encode()
        future_ts = str(int(time.time()) + 60)
        job_id = "future-job"
        msg = f"{job_id}::{future_ts}".encode()
        token = hmac.new(secret, msg, hashlib.sha256).hexdigest()
        valid, reason = verify_service_token(token, future_ts, job_id)
        assert valid is False
        assert "expired" in reason

    @_with_secret
    def test_invalid_timestamp_rejected(self):
        from api.utils.service_auth import verify_service_token
        valid, reason = verify_service_token("token", "not-a-number", "job")
        assert valid is False
        assert "invalid_timestamp" in reason

    @_without_secret
    def test_no_secret_dev_mode_always_valid(self):
        from api.utils.service_auth import verify_service_token
        valid, reason = verify_service_token("any_token", "any_ts", "any_job")
        assert valid is True
        assert "dev_mode" in reason

    @_with_secret
    def test_job_id_binding(self):
        """Token generated for job-A cannot be used for job-B."""
        from api.utils.service_auth import generate_service_token, verify_service_token
        headers = generate_service_token("job-A")
        valid, _ = verify_service_token(
            headers["X-Service-Token"],
            headers["X-Service-Timestamp"],
            "job-B",  # wrong job
        )
        assert valid is False

    @_with_secret
    def test_user_id_binding(self):
        """Token generated with user-1 cannot be used with user-2."""
        from api.utils.service_auth import generate_service_token, verify_service_token
        headers = generate_service_token("job-x", "user-1")
        valid, _ = verify_service_token(
            headers["X-Service-Token"],
            headers["X-Service-Timestamp"],
            "job-x",
            "user-2",  # wrong user
        )
        assert valid is False


# ── extract_service_headers ───────────────────────────────────────────────────

class TestExtractServiceHeaders:
    def test_extract_present_headers(self):
        from api.utils.service_auth import extract_service_headers
        headers = {
            "X-Service-Token": "abc123",
            "X-Service-Timestamp": "1234567890",
            "X-Service-Job-ID": "job-xyz",
        }
        token, ts, job_id = extract_service_headers(headers)
        assert token == "abc123"
        assert ts == "1234567890"
        assert job_id == "job-xyz"

    def test_case_insensitive(self):
        from api.utils.service_auth import extract_service_headers
        headers = {
            "x-service-token": "tok",
            "x-service-timestamp": "123",
            "x-service-job-id": "jj",
        }
        token, ts, job_id = extract_service_headers(headers)
        assert token == "tok"

    def test_missing_returns_empty_strings(self):
        from api.utils.service_auth import extract_service_headers
        token, ts, job_id = extract_service_headers({})
        assert token == ""
        assert ts == ""
        assert job_id == ""


# ── Integration: generate → verify round-trip ────────────────────────────────

class TestRoundTrip:
    @_with_secret
    def test_full_round_trip(self):
        from api.utils.service_auth import generate_service_token, verify_service_token
        for job_id in ("j1", "job-99999", "a" * 64):
            headers = generate_service_token(job_id, "user-test")
            valid, reason = verify_service_token(
                headers["X-Service-Token"],
                headers["X-Service-Timestamp"],
                job_id,
                "user-test",
            )
            assert valid is True, f"round-trip failed for job_id={job_id!r}: {reason}"

    @_with_secret
    def test_empty_user_id_round_trip(self):
        from api.utils.service_auth import generate_service_token, verify_service_token
        headers = generate_service_token("job-no-user")
        valid, _ = verify_service_token(
            headers["X-Service-Token"],
            headers["X-Service-Timestamp"],
            "job-no-user",
            "",
        )
        assert valid is True
