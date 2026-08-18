# -*- coding: utf-8 -*-
"""
Tests for holomisha /api/v1/verify-amplitude endpoint.

Runs in holomisha's .venv_new (Decimal-native environment).
Tests the full boundary contract: receives str, all arithmetic Decimal(50),
outputs str/float — NEVER numpy, NEVER Python float inside computation.

Run with:
    source D:/A.B.S.O.L.U.T.E/holomisha/.venv_new/Scripts/activate
    cd D:/A.B.S.O.L.U.T.E/holomisha/server
    python -m pytest tests/test_verify_amplitude.py -v
"""

import hashlib
import os
from unittest.mock import MagicMock

import pytest

from server.api.v1.verify_amplitude import (
    AmplitudeVerifyRequest,
    AmplitudeVerifyResponse,
    _verify_proof_chain,
    _run_decimal_predicates,
    _compute_certainty,
    verify_amplitude,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_proof(amplitude_str: str, n_qubits: int, engine: str, job_id: str) -> str:
    payload = f"{amplitude_str}|{n_qubits}|{engine}|{job_id}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _mock_fastapi_request(headers: dict = None) -> MagicMock:
    """Create a mock FastAPI Request with empty service headers (dev mode)."""
    req = MagicMock()
    req.headers = headers or {}
    return req


def _make_request(**kw) -> AmplitudeVerifyRequest:
    defaults = {
        "amplitude_str": repr(0.75),
        "amplitude_ieee754": "3fe8000000000000",
        "n_qubits": 200,
        "engine_label": "rust_native",
        "job_id": "test-job-001",
        "n_elements": 1000,
        "recommended_tolerance": "1e-9",
        "has_rounding_risk": False,
    }
    defaults.update(kw)
    # Auto-compute proof unless caller provides it
    if "absolute_proof" not in kw:
        defaults["absolute_proof"] = _make_proof(
            defaults["amplitude_str"],
            defaults["n_qubits"],
            defaults["engine_label"],
            defaults["job_id"],
        )
    return AmplitudeVerifyRequest(**defaults)


# ── _verify_proof_chain ───────────────────────────────────────────────────────

class TestVerifyProofChain:
    def test_valid_proof(self):
        req = _make_request()
        assert _verify_proof_chain(req) is True

    def test_tampered_amplitude(self):
        req = _make_request(amplitude_str=repr(0.76))  # changed, proof stale
        # proof was computed for 0.75 so it should fail
        req2 = AmplitudeVerifyRequest(
            amplitude_str=repr(0.76),
            amplitude_ieee754="x",
            n_qubits=200,
            engine_label="rust_native",
            job_id="test-job-001",
            n_elements=1000,
            recommended_tolerance="1e-9",
            has_rounding_risk=False,
            absolute_proof=_make_proof(repr(0.75), 200, "rust_native", "test-job-001"),
        )
        assert _verify_proof_chain(req2) is False

    def test_tampered_n_qubits(self):
        req = AmplitudeVerifyRequest(
            amplitude_str=repr(0.75),
            amplitude_ieee754="x",
            n_qubits=201,  # changed
            engine_label="rust_native",
            job_id="test-job-001",
            n_elements=1000,
            recommended_tolerance="1e-9",
            has_rounding_risk=False,
            absolute_proof=_make_proof(repr(0.75), 200, "rust_native", "test-job-001"),
        )
        assert _verify_proof_chain(req) is False

    def test_empty_proof_fails(self):
        req = AmplitudeVerifyRequest(
            amplitude_str=repr(0.75),
            amplitude_ieee754="x",
            n_qubits=200,
            engine_label="rust_native",
            job_id="",
            n_elements=1,
            recommended_tolerance="1e-9",
            has_rounding_risk=False,
            absolute_proof="",
        )
        assert _verify_proof_chain(req) is False


# ── _run_decimal_predicates ───────────────────────────────────────────────────

class TestRunDecimalPredicates:
    def test_all_pass_normal(self):
        from decimal import Decimal
        req = _make_request()
        results = _run_decimal_predicates(Decimal("0.75"), req, True)
        assert all(r["verified"] for r in results)
        assert len(results) == 4

    def test_out_of_bounds_fails(self):
        from decimal import Decimal
        req = _make_request()
        results = _run_decimal_predicates(Decimal("1.5"), req, True)
        bounds_result = next(r for r in results if r["id"] == "probability_bounds")
        assert bounds_result["verified"] is False

    def test_proof_failure_propagates(self):
        from decimal import Decimal
        req = _make_request()
        results = _run_decimal_predicates(Decimal("0.75"), req, False)
        proof_result = next(r for r in results if r["id"] == "proof_chain_integrity")
        assert proof_result["verified"] is False

    def test_rounding_risk_flag(self):
        from decimal import Decimal
        req = _make_request(has_rounding_risk=True)
        results = _run_decimal_predicates(Decimal("0.9999999"), req, True)
        non_trivial = next(r for r in results if r["id"] == "non_trivial_amplitude")
        assert non_trivial["certainty"] == 0.95

    def test_near_zero_amplitude_non_trivial_fails(self):
        from decimal import Decimal
        req = _make_request()
        results = _run_decimal_predicates(Decimal("1e-15"), req, True)
        non_trivial = next(r for r in results if r["id"] == "non_trivial_amplitude")
        assert non_trivial["verified"] is False  # 1e-15 < 1e-9 tolerance

    def test_no_numpy_in_predicates(self):
        from decimal import Decimal
        req = _make_request()
        results = _run_decimal_predicates(Decimal("0.5"), req, True)
        try:
            import numpy as np
            for r in results:
                for v in r.values():
                    assert not isinstance(v, np.ndarray)
        except ImportError:
            pass


# ── _compute_certainty ────────────────────────────────────────────────────────

class TestComputeCertainty:
    def test_all_pass_gives_near_one(self):
        from decimal import Decimal
        predicates = [
            {"id": "probability_bounds",    "verified": True,  "certainty": 1.0},
            {"id": "proof_chain_integrity", "verified": True,  "certainty": 1.0},
            {"id": "qubits_positive",       "verified": True,  "certainty": 1.0},
            {"id": "non_trivial_amplitude", "verified": True,  "certainty": 0.99},
        ]
        cert = _compute_certainty(predicates)
        assert isinstance(cert, Decimal)
        assert cert > Decimal("0.95")

    def test_all_fail_gives_zero(self):
        from decimal import Decimal
        predicates = [
            {"id": "probability_bounds",    "verified": False, "certainty": 1.0},
            {"id": "proof_chain_integrity", "verified": False, "certainty": 1.0},
            {"id": "qubits_positive",       "verified": False, "certainty": 1.0},
            {"id": "non_trivial_amplitude", "verified": False, "certainty": 0.99},
        ]
        cert = _compute_certainty(predicates)
        assert cert == Decimal("0")

    def test_proof_failure_reduces_certainty_significantly(self):
        from decimal import Decimal
        predicates = [
            {"id": "probability_bounds",    "verified": True,  "certainty": 1.0},
            {"id": "proof_chain_integrity", "verified": False, "certainty": 1.0},  # weight=0.40
            {"id": "qubits_positive",       "verified": True,  "certainty": 1.0},
            {"id": "non_trivial_amplitude", "verified": True,  "certainty": 0.99},
        ]
        cert = _compute_certainty(predicates)
        # Should be < 0.70 (lost 0.40 weight)
        assert cert < Decimal("0.70")

    def test_returns_decimal_type(self):
        from decimal import Decimal
        predicates = [
            {"id": "probability_bounds",    "verified": True, "certainty": 1.0},
            {"id": "proof_chain_integrity", "verified": True, "certainty": 1.0},
            {"id": "qubits_positive",       "verified": True, "certainty": 1.0},
            {"id": "non_trivial_amplitude", "verified": True, "certainty": 0.99},
        ]
        cert = _compute_certainty(predicates)
        assert isinstance(cert, Decimal), f"Expected Decimal, got {type(cert)}"


# ── verify_amplitude (full endpoint) ─────────────────────────────────────────

class TestVerifyAmplitudeEndpoint:
    """All tests use _mock_fastapi_request() — no INTER_SERVICE_SECRET set → dev mode."""

    @pytest.mark.asyncio
    async def test_valid_request_returns_verified(self):
        http_req = _mock_fastapi_request()
        resp = await verify_amplitude(http_req, _make_request())
        assert resp.verified is True
        assert resp.certainty > 0.9
        assert len(resp.verification_proof) == 64
        assert resp.complexity == "O(√N)"

    @pytest.mark.asyncio
    async def test_invalid_amplitude_str_returns_unverified(self):
        body = AmplitudeVerifyRequest(
            amplitude_str="not_a_number",
            amplitude_ieee754="0000",
            n_qubits=100,
            engine_label="rust_native",
            job_id="x",
            n_elements=1,
            recommended_tolerance="1e-9",
            has_rounding_risk=False,
            absolute_proof="x" * 64,
        )
        resp = await verify_amplitude(_mock_fastapi_request(), body)
        assert resp.verified is False
        assert resp.amplitude_decimal == "invalid"

    @pytest.mark.asyncio
    async def test_tampered_proof_returns_unverified(self):
        body = AmplitudeVerifyRequest(
            amplitude_str=repr(0.75),
            amplitude_ieee754="x",
            n_qubits=200,
            engine_label="rust_native",
            job_id="test-job-001",
            n_elements=1,
            recommended_tolerance="1e-9",
            has_rounding_risk=False,
            absolute_proof="0" * 64,
        )
        resp = await verify_amplitude(_mock_fastapi_request(), body)
        assert resp.verified is False

    @pytest.mark.asyncio
    async def test_amplitude_one_verified(self):
        body = _make_request(amplitude_str=repr(1.0), amplitude_ieee754="3ff0000000000000")
        resp = await verify_amplitude(_mock_fastapi_request(), body)
        assert resp.verified is True

    @pytest.mark.asyncio
    async def test_amplitude_zero_non_trivial_fails(self):
        body = _make_request(amplitude_str=repr(0.0), amplitude_ieee754="0000000000000000")
        resp = await verify_amplitude(_mock_fastapi_request(), body)
        assert resp.verified is False

    @pytest.mark.asyncio
    async def test_large_n_rounding_risk(self):
        amp = 0.9999999998
        body = _make_request(amplitude_str=repr(amp), has_rounding_risk=True)
        resp = await verify_amplitude(_mock_fastapi_request(), body)
        assert resp.verified is True
        assert resp.certainty > 0.8

    @pytest.mark.asyncio
    async def test_response_amplitude_decimal_is_string(self):
        resp = await verify_amplitude(_mock_fastapi_request(), _make_request())
        assert isinstance(resp.amplitude_decimal, str)

    @pytest.mark.asyncio
    async def test_timestamp_present(self):
        resp = await verify_amplitude(_mock_fastapi_request(), _make_request())
        assert resp.timestamp.endswith("Z")

    @pytest.mark.asyncio
    async def test_four_predicates(self):
        resp = await verify_amplitude(_mock_fastapi_request(), _make_request())
        assert len(resp.predicate_results) == 4

    @pytest.mark.asyncio
    async def test_verification_proof_changes_with_amplitude(self):
        r1 = await verify_amplitude(_mock_fastapi_request(), _make_request(amplitude_str=repr(0.7)))
        r2 = await verify_amplitude(_mock_fastapi_request(), _make_request(amplitude_str=repr(0.8)))
        assert r1.verification_proof != r2.verification_proof

    @pytest.mark.asyncio
    async def test_no_decimal_in_output(self):
        from decimal import Decimal
        resp = await verify_amplitude(_mock_fastapi_request(), _make_request())
        assert isinstance(resp.certainty, float)
        assert not isinstance(resp.certainty, Decimal)

    @pytest.mark.asyncio
    async def test_recommended_tolerance_large(self):
        body = _make_request(recommended_tolerance="1e-6")
        resp = await verify_amplitude(_mock_fastapi_request(), body)
        assert resp.verified is True

    @pytest.mark.asyncio
    async def test_predicate_ids(self):
        resp = await verify_amplitude(_mock_fastapi_request(), _make_request())
        ids = {p.id for p in resp.predicate_results}
        assert ids == {
            "probability_bounds",
            "proof_chain_integrity",
            "qubits_positive",
            "non_trivial_amplitude",
        }
