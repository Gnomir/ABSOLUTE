# -*- coding: utf-8 -*-
"""
Tests for holomisha service_validator.py — INT-03 (holomisha side).

Run with:
    cd D:/A.B.S.O.L.U.T.E/holomisha/server
    source D:/A.B.S.O.L.U.T.E/holomisha/.venv_new/Scripts/activate
    python -m pytest tests/test_service_validator.py -v
"""

import hashlib
import hmac
import os
import time
from unittest.mock import MagicMock

import pytest


_TEST_SECRET = "test-secret-for-unit-tests-64chars-absolute-holomisha-2026!!!!"


def _with_secret(func):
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


def _make_token(job_id: str, user_id: str = "", ts: str = None) -> tuple:
    """Build a valid token using the test secret."""
    ts = ts or str(int(time.time()))
    secret = _TEST_SECRET.encode()
    msg = f"{job_id}:{user_id}:{ts}".encode()
    token = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    return token, ts


# ── validate_service_token ────────────────────────────────────────────────────

class TestValidateServiceToken:
    @_with_secret
    def test_valid_token(self):
        from server.core.service_validator import validate_service_token
        token, ts = _make_token("job-1")
        valid, reason = validate_service_token(token, ts, "job-1")
        assert valid is True
        assert reason == "ok"

    @_with_secret
    def test_wrong_token(self):
        from server.core.service_validator import validate_service_token
        _, ts = _make_token("job-2")
        valid, reason = validate_service_token("x" * 64, ts, "job-2")
        assert valid is False
        assert "invalid_hmac" in reason

    @_with_secret
    def test_expired_token(self):
        from server.core.service_validator import validate_service_token
        old_ts = str(int(time.time()) - 60)
        token, _ = _make_token("job-old", ts=old_ts)
        valid, reason = validate_service_token(token, old_ts, "job-old")
        assert valid is False
        assert "expired" in reason

    @_with_secret
    def test_future_token(self):
        from server.core.service_validator import validate_service_token
        future_ts = str(int(time.time()) + 60)
        token, _ = _make_token("job-future", ts=future_ts)
        valid, reason = validate_service_token(token, future_ts, "job-future")
        assert valid is False
        assert "expired" in reason

    @_with_secret
    def test_bad_timestamp(self):
        from server.core.service_validator import validate_service_token
        valid, reason = validate_service_token("token", "abc", "job")
        assert valid is False
        assert "timestamp" in reason

    @_without_secret
    def test_no_secret_dev_mode(self):
        from server.core.service_validator import validate_service_token
        valid, reason = validate_service_token("any", "any", "any")
        assert valid is True
        assert "dev_mode" in reason

    @_with_secret
    def test_job_id_mismatch(self):
        from server.core.service_validator import validate_service_token
        token, ts = _make_token("job-a")
        valid, _ = validate_service_token(token, ts, "job-b")
        assert valid is False

    @_with_secret
    def test_user_id_mismatch(self):
        from server.core.service_validator import validate_service_token
        token, ts = _make_token("job-u", "user-1")
        valid, _ = validate_service_token(token, ts, "job-u", "user-2")
        assert valid is False


# ── extract_service_token_from_request ───────────────────────────────────────

class TestExtractFromRequest:
    def _mock_request(self, headers: dict):
        req = MagicMock()
        req.headers = headers
        return req

    def test_extracts_all_headers(self):
        from server.core.service_validator import extract_service_token_from_request
        req = self._mock_request({
            "x-service-token": "tok123",
            "x-service-timestamp": "9999",
            "x-service-job-id": "job-z",
        })
        token, ts, job_id = extract_service_token_from_request(req)
        assert token == "tok123"
        assert ts == "9999"
        assert job_id == "job-z"

    def test_missing_headers_return_empty(self):
        from server.core.service_validator import extract_service_token_from_request
        req = self._mock_request({})
        token, ts, job_id = extract_service_token_from_request(req)
        assert token == ""
        assert ts == ""
        assert job_id == ""


# ── require_service_token ─────────────────────────────────────────────────────

class TestRequireServiceToken:
    def _mock_request(self, token="", ts="", job_id=""):
        req = MagicMock()
        req.headers = {
            "x-service-token": token,
            "x-service-timestamp": ts,
            "x-service-job-id": job_id,
        }
        return req

    @_with_secret
    def test_valid_request(self):
        from server.core.service_validator import require_service_token
        tok, ts = _make_token("job-req")
        req = self._mock_request(tok, ts, "job-req")
        valid, reason = require_service_token(req)
        assert valid is True

    @_with_secret
    def test_missing_headers_fails(self):
        from server.core.service_validator import require_service_token
        req = self._mock_request()  # empty headers
        valid, reason = require_service_token(req)
        assert valid is False
        assert "missing" in reason

    @_with_secret
    def test_partial_headers_fails(self):
        from server.core.service_validator import require_service_token
        req = self._mock_request(token="abc")  # only token, no ts/job_id
        valid, reason = require_service_token(req)
        assert valid is False

    @_without_secret
    def test_no_secret_dev_mode_passes(self):
        from server.core.service_validator import require_service_token
        req = self._mock_request()  # no headers needed in dev mode
        valid, reason = require_service_token(req)
        assert valid is True
        assert "dev_mode" in reason

    @_with_secret
    def test_tampered_token_fails(self):
        from server.core.service_validator import require_service_token
        _, ts = _make_token("job-t")
        req = self._mock_request("0" * 64, ts, "job-t")
        valid, reason = require_service_token(req)
        assert valid is False
