"""
test_holomisha_certify.py — 28 tests for /holomisha/certify endpoints
=======================================================================
Tests:
  TestCertifyRequestModel     (5) — Pydantic validation
  TestCertifyResponseModel    (4) — field types + Optional seals
  TestCertifyEndpoint         (9) — POST /holomisha/certify behaviour
  TestCertifyCapabilities     (4) — GET /holomisha/certify/capabilities
  TestCertifyStubFallback     (4) — stub when certifier unavailable
  TestCertifyDeterminism      (2) — same seed → same result

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import importlib
import os
import sys
import types as py_types
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

# ── Ensure test runs with A.B.S.O.L.U.T.E. at sys.path root ─────────────────
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

os.environ.setdefault("TEST_MODE", "true")

from api.routes.holomisha_certify import (
    CertifyRequest,
    CertifyResponse,
    _stub_cert,
    router,
)


# ── Minimal FastAPI app for endpoint tests ────────────────────────────────────
from fastapi import FastAPI

_app = FastAPI()
_app.include_router(router, prefix="/api/v1")
_client = TestClient(_app, raise_server_exceptions=False)


# ─────────────────────────────────────────────────────────────────────────────
# TestCertifyRequestModel
# ─────────────────────────────────────────────────────────────────────────────

class TestCertifyRequestModel:
    def test_minimal_valid(self):
        r = CertifyRequest(code_text="def f(): pass")
        assert r.code_text == "def f(): pass"
        assert r.seed == 0xDEADBEEF_CAFEBABE
        assert r.include_component_seals is False

    def test_empty_code_text_allowed(self):
        r = CertifyRequest(code_text="")
        assert r.code_text == ""

    def test_custom_seed(self):
        r = CertifyRequest(code_text="x=1", seed=42)
        assert r.seed == 42

    def test_include_seals_flag(self):
        r = CertifyRequest(code_text="x=1", include_component_seals=True)
        assert r.include_component_seals is True

    def test_too_long_rejected(self):
        with pytest.raises(ValidationError):
            CertifyRequest(code_text="x" * 500_001)


# ─────────────────────────────────────────────────────────────────────────────
# TestCertifyResponseModel
# ─────────────────────────────────────────────────────────────────────────────

class TestCertifyResponseModel:
    def _make(self, **overrides) -> CertifyResponse:
        base = {
            "zakartovanist_level": 5,
            "level_name": "FIRMA",
            "verdict": "CONSTITUTIONAL",
            "harmonic_score": 0.0,
            "is_certified": True,
            "certainty": 0.0,
            "precognition_depth": 0,
            "oracle_scenarios_count": 0,
            "proof_chain_root": "ab" * 32,
            "deterministic": True,
            "code_length": 10,
            "elapsed_ms": 1.0,
            "engine": "stub_fallback",
        }
        base.update(overrides)
        return CertifyResponse(**base)

    def test_required_fields_present(self):
        r = self._make()
        assert r.zakartovanist_level == 5
        assert r.level_name == "FIRMA"
        assert r.is_certified is True

    def test_optional_seals_default_none(self):
        r = self._make()
        assert r.constitution_seal is None
        assert r.harmonic_seal is None
        assert r.precog_signature is None
        assert r.oracle_aggregate_hash is None

    def test_optional_seals_populated(self):
        r = self._make(
            constitution_seal="aa" * 32,
            harmonic_seal="bb" * 32,
            precog_signature="cc" * 32,
            oracle_aggregate_hash="dd" * 32,
        )
        assert r.constitution_seal is not None
        assert r.oracle_aggregate_hash is not None

    def test_is_certified_false_for_low_level(self):
        r = self._make(
            zakartovanist_level=3,
            level_name="VIGILANT",
            verdict="LEVEL_3_VIOLATED",
            is_certified=False,
        )
        assert r.is_certified is False
        assert r.zakartovanist_level == 3


# ─────────────────────────────────────────────────────────────────────────────
# TestCertifyEndpoint  (stub path — certifier unavailable in test env)
# ─────────────────────────────────────────────────────────────────────────────

class TestCertifyEndpoint:
    def test_post_certify_200(self):
        resp = _client.post("/api/v1/holomisha/certify", json={"code_text": "def f(): pass"})
        assert resp.status_code == 200

    def test_response_has_required_fields(self):
        resp = _client.post("/api/v1/holomisha/certify", json={"code_text": "x=1"})
        data = resp.json()
        for field in ("zakartovanist_level", "level_name", "verdict",
                      "harmonic_score", "is_certified", "certainty",
                      "proof_chain_root", "deterministic", "engine",
                      "code_length", "elapsed_ms"):
            assert field in data, f"missing field: {field}"

    def test_level_in_valid_range(self):
        resp = _client.post("/api/v1/holomisha/certify", json={"code_text": "x=1"})
        level = resp.json()["zakartovanist_level"]
        assert 1 <= level <= 8

    def test_is_certified_is_bool(self):
        resp = _client.post("/api/v1/holomisha/certify", json={"code_text": "x=1"})
        data = resp.json()
        assert isinstance(data["is_certified"], bool)
        # is_certified iff level >= 5
        assert data["is_certified"] == (data["zakartovanist_level"] >= 5)

    def test_code_length_reflects_input(self):
        code = "def hello(): return 'world'"
        resp = _client.post("/api/v1/holomisha/certify", json={"code_text": code})
        assert resp.json()["code_length"] == len(code)

    def test_empty_code_text_ok(self):
        resp = _client.post("/api/v1/holomisha/certify", json={"code_text": ""})
        assert resp.status_code == 200
        assert resp.json()["code_length"] == 0

    def test_no_seals_without_flag(self):
        resp = _client.post("/api/v1/holomisha/certify", json={"code_text": "x=1"})
        data = resp.json()
        for seal in ("constitution_seal", "harmonic_seal", "precog_signature", "oracle_aggregate_hash"):
            assert data.get(seal) is None

    def test_elapsed_ms_positive(self):
        resp = _client.post("/api/v1/holomisha/certify", json={"code_text": "x=1"})
        assert resp.json()["elapsed_ms"] >= 0.0

    def test_invalid_too_long_returns_422(self):
        resp = _client.post("/api/v1/holomisha/certify", json={"code_text": "x" * 500_001})
        assert resp.status_code == 422


# ─────────────────────────────────────────────────────────────────────────────
# TestCertifyCapabilities
# ─────────────────────────────────────────────────────────────────────────────

class TestCertifyCapabilities:
    def test_capabilities_200(self):
        resp = _client.get("/api/v1/holomisha/certify/capabilities")
        assert resp.status_code == 200

    def test_capabilities_has_available_key(self):
        data = _client.get("/api/v1/holomisha/certify/capabilities").json()
        assert "available" in data

    def test_unavailable_has_reason(self):
        data = _client.get("/api/v1/holomisha/certify/capabilities").json()
        if not data.get("available"):
            assert "reason" in data

    def test_available_has_levels(self):
        data = _client.get("/api/v1/holomisha/certify/capabilities").json()
        if data.get("available"):
            assert "zakartovanist_levels" in data
            assert "levels" in data


# ─────────────────────────────────────────────────────────────────────────────
# TestCertifyStubFallback
# ─────────────────────────────────────────────────────────────────────────────

class TestCertifyStubFallback:
    def test_stub_level_5(self):
        result = _stub_cert("def f(): pass", seed=0)
        assert result["zakartovanist_level"] == 5

    def test_stub_level_name_firma(self):
        result = _stub_cert("x=1", seed=0)
        assert result["level_name"] == "FIRMA"

    def test_stub_is_certified_true(self):
        result = _stub_cert("", seed=0)
        assert result["is_certified"] is True

    def test_stub_proof_chain_64hex(self):
        result = _stub_cert("test", seed=42)
        root = result["proof_chain_root"]
        assert len(root) == 64
        int(root, 16)  # must be valid hex


# ─────────────────────────────────────────────────────────────────────────────
# TestCertifyDeterminism
# ─────────────────────────────────────────────────────────────────────────────

class TestCertifyDeterminism:
    def test_same_seed_same_proof(self):
        a = _stub_cert("def f(): pass", seed=12345)
        b = _stub_cert("def f(): pass", seed=12345)
        assert a["proof_chain_root"] == b["proof_chain_root"]

    def test_different_code_different_proof(self):
        a = _stub_cert("def f(): pass", seed=0)
        b = _stub_cert("def g(): return 42", seed=0)
        assert a["proof_chain_root"] != b["proof_chain_root"]
