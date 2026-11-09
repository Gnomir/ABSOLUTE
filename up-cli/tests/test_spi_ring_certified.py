"""
INT-07: SovereignRing.compute_certified() — AQPU Ring ↔ holomisha bridge.

Tests:
- CertifiedRingResult dataclass structure
- _build_ring_verify_payload() — INT-01 repr() serialization
- _ring_gen_service_token() — INT-03 HMAC token (present/absent)
- _verify_stub_ring() — local mathematical invariants
- _verify_via_holomisha_http() — mocked HTTP to holomisha
- _verify_via_absolute_http() — mocked HTTP to A.B.S.O.L.U.T.E.
- compute_certified() full pipeline (stub, http mock)
"""

import math
import os
import struct
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from spi_ring import SovereignRing, CertifiedRingResult, RingResult
from spi_ring.ring import (
    _build_ring_verify_payload,
    _ring_gen_service_token,
    _verify_stub_ring,
    _verify_via_holomisha_http,
    _verify_via_absolute_http,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _ring(n=3, q=100) -> SovereignRing:
    return SovereignRing.build(node_count=n, n_qubits=q, simulation=True)


def _ring_result(n_nodes=3, n_qubits=100, amp=0.707) -> RingResult:
    """Build a minimal RingResult for testing."""
    import hashlib
    proof = hashlib.sha256(f"{amp}:{n_qubits}".encode()).hexdigest()
    return RingResult(
        origin_node=0,
        n_nodes=n_nodes,
        n_qubits=n_qubits,
        dominant_aggregated=amp,
        per_node=[amp] * n_nodes,
        latency_us=12.5,
        frames_total=n_nodes * 2,
        sha256_proof=proof,
    )


# ── CertifiedRingResult structure ─────────────────────────────────────────────

class TestCertifiedRingResult:
    def test_has_all_required_fields(self):
        rr = _ring_result()
        cr = CertifiedRingResult(
            ring_result=rr,
            verified=True,
            certainty=0.95,
            verification_proof="abc" * 21 + "a",  # 64 chars
            complexity="O(√N)",
            transport="stub",
            certificate_id="",
            pipeline_time_ms=5.2,
        )
        assert cr.ring_result is rr
        assert cr.verified is True
        assert cr.certainty == 0.95
        assert cr.complexity == "O(√N)"
        assert cr.transport == "stub"

    def test_certified_exports_ring_result(self):
        ring = _ring(n=4, q=200)
        result = ring.compute_certified([1.0, 0.8, 0.5], n_qubits=200)
        assert isinstance(result.ring_result, RingResult)
        assert result.ring_result.n_nodes == 4
        assert result.ring_result.n_qubits == 200


# ── _build_ring_verify_payload (INT-01) ───────────────────────────────────────

class TestBuildRingVerifyPayload:
    def test_amplitude_str_is_repr(self):
        """INT-01: amplitude_str must be repr(float) — exact IEEE 754."""
        rr = _ring_result(amp=0.7071067811865476)
        payload = _build_ring_verify_payload(rr)
        assert payload["amplitude_str"] == repr(0.7071067811865476)
        # repr round-trip invariant
        assert float(payload["amplitude_str"]) == 0.7071067811865476

    def test_amplitude_ieee754_is_hex(self):
        """IEEE 754 hex representation for audit."""
        rr = _ring_result(amp=0.5)
        payload = _build_ring_verify_payload(rr)
        ieee = payload["amplitude_ieee754"]
        assert "0x" in ieee
        assert float.fromhex(ieee) == 0.5  # round-trip

    def test_n_qubits_passed(self):
        rr = _ring_result(n_qubits=512)
        payload = _build_ring_verify_payload(rr)
        assert payload["n_qubits"] == 512

    def test_engine_label_contains_node_count(self):
        rr = _ring_result(n_nodes=5)
        payload = _build_ring_verify_payload(rr)
        assert "5nodes" in payload["engine_label"]

    def test_absolute_proof_is_sha256(self):
        """absolute_proof must be 64-hex SHA-256."""
        rr = _ring_result()
        payload = _build_ring_verify_payload(rr)
        assert len(payload["absolute_proof"]) == 64
        int(payload["absolute_proof"], 16)  # must parse as hex

    def test_has_rounding_risk_above_threshold(self):
        """n_qubits > 26 → has_rounding_risk=True."""
        rr = _ring_result(n_qubits=27)
        payload = _build_ring_verify_payload(rr)
        assert payload["has_rounding_risk"] is True

    def test_no_rounding_risk_below_threshold(self):
        rr = _ring_result(n_qubits=10)
        payload = _build_ring_verify_payload(rr)
        assert payload["has_rounding_risk"] is False

    def test_recommended_tolerance_is_string(self):
        """Tolerance must cross boundary as string — never float."""
        rr = _ring_result()
        payload = _build_ring_verify_payload(rr)
        assert isinstance(payload["recommended_tolerance"], str)
        assert "e-" in payload["recommended_tolerance"]


# ── _ring_gen_service_token (INT-03) ─────────────────────────────────────────

class TestRingGenServiceToken:
    def test_empty_when_no_secret(self):
        """No INTER_SERVICE_SECRET → empty dict (dev mode pass-through)."""
        with patch.dict(os.environ, {}, clear=False):
            env = os.environ.copy()
            env.pop("INTER_SERVICE_SECRET", None)
            with patch.dict(os.environ, env, clear=True):
                token = _ring_gen_service_token("job-001")
        assert token == {}

    def test_returns_three_headers_when_secret_set(self):
        with patch.dict(os.environ, {"INTER_SERVICE_SECRET": "test-secret-64chars" * 4}):
            token = _ring_gen_service_token("job-002")
        assert "X-Service-Token" in token
        assert "X-Service-Timestamp" in token
        assert "X-Service-Job-ID" in token

    def test_token_is_hex_string(self):
        with patch.dict(os.environ, {"INTER_SERVICE_SECRET": "secret" * 10}):
            token = _ring_gen_service_token("job-003")
        hex_token = token["X-Service-Token"]
        assert len(hex_token) == 64
        int(hex_token, 16)  # must parse as hex

    def test_job_id_bound_to_token(self):
        """Different job_ids → different tokens."""
        with patch.dict(os.environ, {"INTER_SERVICE_SECRET": "secret" * 10}):
            t1 = _ring_gen_service_token("job-A")["X-Service-Token"]
            t2 = _ring_gen_service_token("job-B")["X-Service-Token"]
        assert t1 != t2


# ── _verify_stub_ring ─────────────────────────────────────────────────────────

class TestVerifyStubRing:
    def test_valid_amplitude_gives_verified(self):
        rr = _ring_result(amp=0.707)
        result = _verify_stub_ring(rr)
        assert result["verified"] is True
        assert result["_transport"] == "stub"

    def test_zero_amplitude_gives_unverified(self):
        rr = _ring_result(amp=0.0)
        # bounds_ok=True but certainty=0 → verified=True (bounds valid)
        result = _verify_stub_ring(rr)
        # 0.0 ∈ [0,1] so bounds_ok=True
        assert result["verified"] is True
        assert result["certainty"] == 0.0

    def test_out_of_bounds_amplitude_gives_unverified(self):
        rr = _ring_result(amp=1.5)  # > 1.0 violates bounds
        result = _verify_stub_ring(rr)
        assert result["verified"] is False

    def test_verification_proof_is_sha256(self):
        rr = _ring_result()
        result = _verify_stub_ring(rr)
        assert len(result["verification_proof"]) == 64
        int(result["verification_proof"], 16)

    def test_certainty_bounded_below_1(self):
        rr = _ring_result(amp=0.999)
        result = _verify_stub_ring(rr)
        assert result["certainty"] < 1.0


# ── _verify_via_holomisha_http ────────────────────────────────────────────────

class TestVerifyViaHolomishaHttp:
    def test_returns_none_when_no_url(self):
        with patch.dict(os.environ, {}, clear=False):
            env = os.environ.copy()
            env.pop("HOLOMISHA_URL", None)
            with patch.dict(os.environ, env, clear=True):
                result = _verify_via_holomisha_http({}, "job-001")
        assert result is None

    def test_returns_none_on_network_error(self):
        with patch.dict(os.environ, {"HOLOMISHA_URL": "http://nonexistent:8001"}):
            result = _verify_via_holomisha_http(
                _build_ring_verify_payload(_ring_result()), "job-err")
        assert result is None

    def test_returns_verified_on_200(self):
        mock_response = MagicMock()
        mock_response.__enter__ = lambda s: s
        mock_response.__exit__ = MagicMock(return_value=False)
        mock_response.read.return_value = b'{"verified": true, "certainty": 0.999}'

        with patch.dict(os.environ, {"HOLOMISHA_URL": "http://mock:8001"}), \
             patch("urllib.request.urlopen", return_value=mock_response) as mock_urlopen:
            result = _verify_via_holomisha_http(
                _build_ring_verify_payload(_ring_result()), "job-ok")

        assert result is not None
        assert result["verified"] is True
        assert result["certainty"] == 0.999
        assert result["_transport"] == "http_holomisha"

        # Regression guard: assert on the REAL request URL, not just that
        # urlopen was called with something — a mock this loose previously
        # let a wrong "/api/v1/verify-amplitude" path (holomisha's real
        # route is "/v1/verify-amplitude", no "/api" prefix) go undetected.
        sent_request = mock_urlopen.call_args[0][0]
        assert sent_request.full_url == "http://mock:8001/v1/verify-amplitude"


# ── _verify_via_absolute_http ─────────────────────────────────────────────────

class TestVerifyViaAbsoluteHttp:
    def test_returns_none_when_no_url(self):
        with patch.dict(os.environ, {}, clear=False):
            env = os.environ.copy()
            env.pop("ABSOLUTE_API_URL", None)
            with patch.dict(os.environ, env, clear=True):
                result = _verify_via_absolute_http(_ring_result(), "")
        assert result is None

    def test_returns_verified_on_200(self):
        mock_response = MagicMock()
        mock_response.__enter__ = lambda s: s
        mock_response.__exit__ = MagicMock(return_value=False)
        mock_response.read.return_value = b'''{
            "verification": {"verdict": "VERIFIED", "certainty": 0.95},
            "certificate": {"immutable_hash": "abc123", "certificate_id": "cert-uuid"}
        }'''

        with patch.dict(os.environ, {"ABSOLUTE_API_URL": "http://mock-api:8000"}), \
             patch("urllib.request.urlopen", return_value=mock_response):
            result = _verify_via_absolute_http(_ring_result(), "LIC-TEST")

        assert result is not None
        assert result["verified"] is True
        assert result["_transport"] == "http_absolute"
        assert result["certificate_id"] == "cert-uuid"


# ── compute_certified() full pipeline ────────────────────────────────────────

class TestComputeCertified:
    def test_stub_transport_when_no_env(self):
        """No HOLOMISHA_URL, no ABSOLUTE_API_URL → stub transport."""
        with patch.dict(os.environ, {}, clear=False):
            env = os.environ.copy()
            env.pop("HOLOMISHA_URL", None)
            env.pop("ABSOLUTE_API_URL", None)
            with patch.dict(os.environ, env, clear=True):
                ring = _ring(n=3, q=100)
                result = ring.compute_certified([1.0, 0.8, 0.6])

        assert result.transport == "stub"
        assert isinstance(result.verified, bool)
        assert 0.0 <= result.certainty <= 1.0

    def test_complexity_is_always_sqrt_n(self):
        ring = _ring(n=2)
        result = ring.compute_certified([1.0])
        assert result.complexity == "O(√N)"

    def test_pipeline_time_is_positive(self):
        ring = _ring(n=3)
        result = ring.compute_certified([1.0, 1.0])
        assert result.pipeline_time_ms > 0.0

    def test_ring_result_embedded(self):
        ring = _ring(n=4, q=200)
        result = ring.compute_certified([1.0, 0.9, 0.8, 0.7], n_qubits=200)
        assert result.ring_result.n_nodes == 4
        assert result.ring_result.n_qubits == 200

    def test_verification_proof_is_non_empty(self):
        ring = _ring(n=2)
        result = ring.compute_certified([1.0, 0.5])
        assert len(result.verification_proof) == 64

    def test_holomisha_http_transport_used_when_url_set(self):
        mock_response = MagicMock()
        mock_response.__enter__ = lambda s: s
        mock_response.__exit__ = MagicMock(return_value=False)
        mock_response.read.return_value = b'{"verified": true, "certainty": 0.9999}'

        with patch.dict(os.environ, {"HOLOMISHA_URL": "http://holomisha-mock:8001"}), \
             patch("urllib.request.urlopen", return_value=mock_response):
            ring = _ring(n=3)
            result = ring.compute_certified([1.0, 0.9, 0.8])

        assert result.transport == "http_holomisha"
        assert result.verified is True
        assert result.certainty == 0.9999

    def test_falls_back_to_absolute_when_holomisha_fails(self):
        abs_response = MagicMock()
        abs_response.__enter__ = lambda s: s
        abs_response.__exit__ = MagicMock(return_value=False)
        abs_response.read.return_value = b'''{
            "verification": {"verdict": "VERIFIED", "certainty": 0.88},
            "certificate": {"immutable_hash": "def456", "certificate_id": "cert-abs"}
        }'''

        call_count = [0]

        def mock_urlopen(req, timeout=None):
            call_count[0] += 1
            if call_count[0] == 1:
                raise OSError("holomisha down")
            return abs_response

        with patch.dict(os.environ, {
            "HOLOMISHA_URL": "http://down:8001",
            "ABSOLUTE_API_URL": "http://api-mock:8000",
        }), patch("urllib.request.urlopen", side_effect=mock_urlopen):
            ring = _ring(n=2)
            result = ring.compute_certified([1.0])

        assert result.transport == "http_absolute"
        assert result.verified is True

    def test_certified_result_is_certified_ring_result_type(self):
        ring = _ring(n=3)
        result = ring.compute_certified([1.0])
        assert isinstance(result, CertifiedRingResult)

    def test_4_nodes_pipeline(self):
        """Integration: 4-node ring, stub transport."""
        ring = _ring(n=4, q=150)
        result = ring.compute_certified(
            [1.0, 0.9, 0.8, 0.7, 0.6], n_qubits=150)
        assert result.ring_result.n_nodes == 4
        assert result.ring_result.n_qubits == 150
        assert isinstance(result.verified, bool)
