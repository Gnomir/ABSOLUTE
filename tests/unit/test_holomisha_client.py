# -*- coding: utf-8 -*-
"""
Tests for api/utils/holomisha_client.py — INT-06 transport abstraction.

Verifies:
- Direct import mode (no HOLOMISHA_URL)
- HTTP mode mock
- Stub fallback
- Service token headers generated for each call (INT-03)
- Transport status report
"""

import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")


# ── Helpers ───────────────────────────────────────────────────────────────────

_SAMPLE_PAYLOAD = {
    "amplitude_str":       repr(0.75),
    "amplitude_ieee754":   "3fe8000000000000",
    "n_qubits":            200,
    "engine_label":        "rust_native",
    "job_id":              "test-job-001",
    "n_elements":          100,
    "recommended_tolerance": 1e-9,
    "has_rounding_risk":   False,
    "absolute_proof":      "a" * 64,
}

_SAMPLE_HOLOMISHA_RESP = {
    "verified":            True,
    "certainty":           0.975,
    "verification_proof":  "b" * 64,
    "amplitude_decimal":   "0.75",
    "complexity":          "O(√N)",
    "timestamp":           "2026-04-26T12:00:00Z",
    "predicate_results": [
        {"id": "probability_bounds",    "verified": True,  "certainty": 1.0, "detail": ""},
        {"id": "proof_chain_integrity", "verified": True,  "certainty": 1.0, "detail": ""},
        {"id": "qubits_positive",       "verified": True,  "certainty": 1.0, "detail": ""},
        {"id": "non_trivial_amplitude", "verified": True,  "certainty": 0.99,"detail": ""},
    ],
}


# ── _get_holomisha_url ────────────────────────────────────────────────────────

class TestGetHolomishaUrl:
    def test_none_when_not_set(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("HOLOMISHA_URL", None)
            from api.utils.holomisha_client import _get_holomisha_url
            assert _get_holomisha_url() is None

    def test_returns_url_when_set(self):
        with patch.dict(os.environ, {"HOLOMISHA_URL": "http://holomisha:8001"}):
            from api.utils.holomisha_client import _get_holomisha_url
            assert _get_holomisha_url() == "http://holomisha:8001"

    def test_empty_string_returns_none(self):
        with patch.dict(os.environ, {"HOLOMISHA_URL": "  "}):
            from api.utils.holomisha_client import _get_holomisha_url
            assert _get_holomisha_url() is None


# ── verify_amplitude (stub path — direct import unavailable) ──────────────────

class TestVerifyAmplitudeStub:
    @pytest.mark.asyncio
    async def test_stub_returns_unverified_when_all_fail(self):
        from api.utils.holomisha_client import verify_amplitude
        # Patch both transports to fail
        with patch("api.utils.holomisha_client._get_holomisha_url", return_value=None), \
             patch("api.utils.holomisha_client._ensure_direct_import", return_value=False):
            result = await verify_amplitude(_SAMPLE_PAYLOAD, "job-stub")

        assert result["_transport"] == "stub"
        assert result["verified"] is False
        assert result["certainty"] == 0.5
        assert "_stub_reason" in result

    @pytest.mark.asyncio
    async def test_stub_has_verification_proof(self):
        from api.utils.holomisha_client import verify_amplitude
        with patch("api.utils.holomisha_client._get_holomisha_url", return_value=None), \
             patch("api.utils.holomisha_client._ensure_direct_import", return_value=False):
            result = await verify_amplitude(_SAMPLE_PAYLOAD, "job-x")
        assert len(result["verification_proof"]) == 64


# ── verify_amplitude (direct path) ──────────────────────────────────────────

class TestVerifyAmplitudeDirect:
    @pytest.mark.asyncio
    async def test_direct_returns_verified_result(self):
        from api.utils.holomisha_client import verify_amplitude

        # Mock _verify_via_direct to return a valid response
        mock_resp = dict(_SAMPLE_HOLOMISHA_RESP)
        mock_resp["_transport"] = "direct"
        mock_resp["_elapsed_ms"] = 1.5

        with patch("api.utils.holomisha_client._get_holomisha_url", return_value=None), \
             patch("api.utils.holomisha_client._ensure_direct_import", return_value=True), \
             patch("api.utils.holomisha_client._verify_via_direct", new_callable=AsyncMock,
                   return_value=mock_resp):
            result = await verify_amplitude(_SAMPLE_PAYLOAD, "job-direct")

        assert result["verified"] is True
        assert result["certainty"] == 0.975
        assert result["_transport"] == "direct"

    @pytest.mark.asyncio
    async def test_direct_falls_back_to_stub_on_exception(self):
        from api.utils.holomisha_client import verify_amplitude

        with patch("api.utils.holomisha_client._get_holomisha_url", return_value=None), \
             patch("api.utils.holomisha_client._ensure_direct_import", return_value=True), \
             patch("api.utils.holomisha_client._verify_via_direct",
                   new_callable=AsyncMock, side_effect=RuntimeError("import error")):
            result = await verify_amplitude(_SAMPLE_PAYLOAD, "job-fail")

        assert result["_transport"] == "stub"

    @pytest.mark.asyncio
    async def test_service_token_generated_for_direct(self):
        """Verify generate_service_token is called even in direct mode."""
        from api.utils.holomisha_client import verify_amplitude
        mock_resp = dict(_SAMPLE_HOLOMISHA_RESP, _transport="direct", _elapsed_ms=1.0)

        with patch("api.utils.holomisha_client._get_holomisha_url", return_value=None), \
             patch("api.utils.holomisha_client._ensure_direct_import", return_value=True), \
             patch("api.utils.holomisha_client._verify_via_direct", new_callable=AsyncMock,
                   return_value=mock_resp), \
             patch("api.utils.holomisha_client.generate_service_token",
                   return_value={}) as mock_gen:
            await verify_amplitude(_SAMPLE_PAYLOAD, "job-svc-token")

        mock_gen.assert_called_once_with("job-svc-token", "")


# ── verify_amplitude (HTTP path) ─────────────────────────────────────────���───

class TestVerifyAmplitudeHTTP:
    @pytest.mark.asyncio
    async def test_http_used_when_url_set(self):
        from api.utils.holomisha_client import verify_amplitude
        mock_resp = dict(_SAMPLE_HOLOMISHA_RESP, _transport="http", _elapsed_ms=5.0)

        with patch("api.utils.holomisha_client._get_holomisha_url",
                   return_value="http://holomisha:8001"), \
             patch("api.utils.holomisha_client._verify_via_http",
                   new_callable=AsyncMock, return_value=mock_resp):
            result = await verify_amplitude(_SAMPLE_PAYLOAD, "job-http")

        assert result["_transport"] == "http"
        assert result["verified"] is True

    @pytest.mark.asyncio
    async def test_http_falls_back_to_direct_on_error(self):
        from api.utils.holomisha_client import verify_amplitude
        mock_direct = dict(_SAMPLE_HOLOMISHA_RESP, _transport="direct", _elapsed_ms=2.0)

        with patch("api.utils.holomisha_client._get_holomisha_url",
                   return_value="http://holomisha:8001"), \
             patch("api.utils.holomisha_client._verify_via_http",
                   new_callable=AsyncMock, side_effect=Exception("connection refused")), \
             patch("api.utils.holomisha_client._ensure_direct_import", return_value=True), \
             patch("api.utils.holomisha_client._verify_via_direct",
                   new_callable=AsyncMock, return_value=mock_direct):
            result = await verify_amplitude(_SAMPLE_PAYLOAD, "job-fallback")

        assert result["_transport"] == "direct"

    @pytest.mark.asyncio
    async def test_service_token_headers_passed_to_http(self):
        from api.utils.holomisha_client import verify_amplitude
        mock_resp = dict(_SAMPLE_HOLOMISHA_RESP, _transport="http", _elapsed_ms=3.0)
        captured_headers = {}

        async def mock_http(payload, headers):
            captured_headers.update(headers)
            return mock_resp

        with patch("api.utils.holomisha_client._get_holomisha_url",
                   return_value="http://holomisha:8001"), \
             patch("api.utils.holomisha_client._verify_via_http", side_effect=mock_http), \
             patch("api.utils.holomisha_client.generate_service_token",
                   return_value={"X-Service-Token": "abc", "X-Service-Timestamp": "123",
                                  "X-Service-Job-ID": "job-hdr"}):
            await verify_amplitude(_SAMPLE_PAYLOAD, "job-hdr")

        assert "X-Service-Token" in captured_headers


# ── get_transport_status ──────────────────────────────────────────────────────

class TestGetTransportStatus:
    def test_no_url_direct_available(self):
        from api.utils import holomisha_client
        # Reset state
        holomisha_client._direct_import_attempted = False
        holomisha_client._direct_verify_fn = None

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("HOLOMISHA_URL", None)
            with patch.object(holomisha_client, "_ensure_direct_import", return_value=True):
                status = holomisha_client.get_transport_status()

        assert status["http_enabled"] is False
        assert status["active_transport"] == "direct"

    def test_url_set_reports_http(self):
        from api.utils import holomisha_client
        with patch.dict(os.environ, {"HOLOMISHA_URL": "http://holomisha:8001"}):
            with patch.object(holomisha_client, "_ensure_direct_import", return_value=True):
                status = holomisha_client.get_transport_status()

        assert status["http_enabled"] is True
        assert status["active_transport"] == "http"
        assert status["http_url"] == "http://holomisha:8001"

    def test_no_url_no_direct_reports_stub(self):
        from api.utils import holomisha_client
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("HOLOMISHA_URL", None)
            with patch.object(holomisha_client, "_ensure_direct_import", return_value=False), \
                 patch.object(holomisha_client, "_direct_import_attempted", True), \
                 patch.object(holomisha_client, "_direct_verify_fn", None):
                status = holomisha_client.get_transport_status()

        assert status["active_transport"] == "stub"


# ── _run_amplitude_verification (integration with synergy.py) ─────────────────

class TestRunAmplitudeVerification:
    @pytest.mark.asyncio
    async def test_returns_verification_dict_shape(self):
        from api.routes.synergy import _run_amplitude_verification
        mock_resp = dict(_SAMPLE_HOLOMISHA_RESP, _transport="direct", _elapsed_ms=2.0)

        with patch("api.routes.synergy._holomisha_verify_amplitude",
                   new_callable=AsyncMock, return_value=mock_resp):
            result = await _run_amplitude_verification(0.75, 200, "rust_native", "job-v")

        for key in ("engine", "verdict", "certainty", "verification_proof",
                    "predicates_passed", "predicates_total", "complexity", "elapsed_ms"):
            assert key in result, f"missing key: {key}"

    @pytest.mark.asyncio
    async def test_verified_true_gives_verified_verdict(self):
        from api.routes.synergy import _run_amplitude_verification
        mock_resp = dict(_SAMPLE_HOLOMISHA_RESP, _transport="direct", _elapsed_ms=1.0)

        with patch("api.routes.synergy._holomisha_verify_amplitude",
                   new_callable=AsyncMock, return_value=mock_resp):
            result = await _run_amplitude_verification(0.75, 200, "rust_native", "job-v2")

        assert result["verdict"] == "VERIFIED"

    @pytest.mark.asyncio
    async def test_unverified_gives_unverified_verdict(self):
        from api.routes.synergy import _run_amplitude_verification
        mock_resp = dict(_SAMPLE_HOLOMISHA_RESP, verified=False, certainty=0.5,
                         _transport="stub", _elapsed_ms=0.0)

        # Patch at the usage point (synergy module's imported name)
        with patch("api.routes.synergy._holomisha_verify_amplitude",
                   new_callable=AsyncMock, return_value=mock_resp):
            result = await _run_amplitude_verification(0.75, 200, "rust_native", "job-unv")

        assert result["verdict"] == "UNVERIFIED"

    @pytest.mark.asyncio
    async def test_transport_label_in_engine_field(self):
        from api.routes.synergy import _run_amplitude_verification
        mock_resp = dict(_SAMPLE_HOLOMISHA_RESP, _transport="http", _elapsed_ms=5.0)

        with patch("api.routes.synergy._holomisha_verify_amplitude",
                   new_callable=AsyncMock, return_value=mock_resp):
            result = await _run_amplitude_verification(0.75, 200, "wasm_log_tensor", "job-http")

        assert "http" in result["engine"]
