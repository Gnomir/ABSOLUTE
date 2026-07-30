"""
test_holomisha_self_heal.py — 28 tests for /holomisha/certify/heal endpoint
============================================================================
Tests:
  TestHealResponseModel       (5) — Pydantic validation + field types
  TestViolationsToFindings    (6) — LEVEL_N_VIOLATED → findings converter
  TestHealEndpoint            (9) — POST /holomisha/certify/heal behaviour
  TestHealStubFallback        (4) — stub when self_heal unavailable
  TestHealDeterminism         (2) — same seed → same report
  TestBuildHealRoot           (2) — SHA-256 proof chain

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import os
os.environ.setdefault("TEST_MODE", "true")

from api.routes.holomisha_certify import (
    CertifyRequest,
    HealResponse,
    router,
)

from fastapi import FastAPI

_app = FastAPI()
_app.include_router(router, prefix="/api/v1")
_client = TestClient(_app, raise_server_exceptions=False)


# ─────────────────────────────────────────────────────────────────────────────
# TestHealResponseModel
# ─────────────────────────────────────────────────────────────────────────────

class TestHealResponseModel:
    def _make(self, **overrides) -> HealResponse:
        base = {
            "zakartovanist_level":    5,
            "level_name":             "FIRMA",
            "verdict":                "CONSTITUTIONAL",
            "is_certified":           True,
            "harmonic_score":         0.0,
            "certainty":              0.0,
            "proof_chain_root":       "ab" * 32,
            "precognition_depth":     0,
            "oracle_scenarios_count": 0,
            "deterministic":          True,
            "healing_needed":         False,
            "violations_found":       0,
            "patches_generated":      0,
            "patches_approved":       0,
            "patches_rejected":       0,
            "heal_approved":          False,
            "patch_plan":             [],
            "heal_report_root":       "cd" * 32,
            "healing_skipped":        False,
            "code_length":            10,
            "elapsed_ms":             1.0,
            "engine":                 "stub_fallback",
        }
        base.update(overrides)
        return HealResponse(**base)

    def test_required_fields_present(self):
        r = self._make()
        assert r.zakartovanist_level == 5
        assert r.level_name == "FIRMA"
        assert r.is_certified is True
        assert r.heal_approved is False

    def test_patch_plan_default_empty_list(self):
        r = self._make()
        assert r.patch_plan == []

    def test_violations_found_int(self):
        r = self._make(violations_found=3, zakartovanist_level=2,
                       level_name="CRITICAL", verdict="LEVEL_2_VIOLATED",
                       is_certified=False)
        assert isinstance(r.violations_found, int)
        assert r.violations_found == 3

    def test_heal_approved_true(self):
        r = self._make(
            healing_needed=True,
            violations_found=1,
            patches_generated=2,
            patches_approved=2,
            heal_approved=True,
        )
        assert r.heal_approved is True
        assert r.patches_approved == 2

    def test_healing_skipped_bool(self):
        r = self._make(healing_skipped=True)
        assert r.healing_skipped is True


# ─────────────────────────────────────────────────────────────────────────────
# TestViolationsToFindings
# ─────────────────────────────────────────────────────────────────────────────

class TestViolationsToFindings:
    def _get_fn(self):
        from holomisha.server.core.istini_self_heal import violations_to_findings
        return violations_to_findings

    def test_constitutional_returns_empty(self):
        fn = self._get_fn()
        assert fn("CONSTITUTIONAL", 5) == []

    def test_no_violated_returns_empty(self):
        fn = self._get_fn()
        assert fn("UNKNOWN_VERDICT", 5) == []

    def test_level1_imperil(self):
        fn = self._get_fn()
        findings = fn("LEVEL_1_VIOLATED", 1)
        assert len(findings) == 1
        f = findings[0]
        assert f["istini_level"] == 1
        assert f["severity"] == 1.0
        assert "zero_state_integrity_loss" in f["pattern"]

    def test_level2_critical(self):
        fn = self._get_fn()
        findings = fn("LEVEL_2_VIOLATED", 2)
        assert findings[0]["istini_level"] == 2
        assert findings[0]["severity"] == 0.9

    def test_level3_vigilant(self):
        fn = self._get_fn()
        findings = fn("LEVEL_3_VIOLATED", 3)
        assert findings[0]["istini_level"] == 3
        assert "logic_invariant" in findings[0]["pattern"]

    def test_level4_guarded(self):
        fn = self._get_fn()
        findings = fn("LEVEL_4_VIOLATED", 4)
        assert findings[0]["istini_level"] == 4
        assert "infinite_loop" in findings[0]["pattern"]


# ─────────────────────────────────────────────────────────────────────────────
# TestHealEndpoint
# ─────────────────────────────────────────────────────────────────────────────

class TestHealEndpoint:
    def test_post_heal_200(self):
        resp = _client.post("/api/v1/holomisha/certify/heal", json={"code_text": "def f(): pass"})
        assert resp.status_code == 200

    def test_response_has_required_fields(self):
        resp = _client.post("/api/v1/holomisha/certify/heal", json={"code_text": "x=1"})
        data = resp.json()
        required = (
            "zakartovanist_level", "level_name", "verdict", "is_certified",
            "harmonic_score", "certainty", "proof_chain_root",
            "healing_needed", "violations_found",
            "patches_generated", "patches_approved", "patches_rejected",
            "heal_approved", "patch_plan", "heal_report_root",
            "healing_skipped", "code_length", "elapsed_ms", "engine",
        )
        for field in required:
            assert field in data, f"missing field: {field}"

    def test_level_in_valid_range(self):
        resp = _client.post("/api/v1/holomisha/certify/heal", json={"code_text": "x=1"})
        level = resp.json()["zakartovanist_level"]
        assert 1 <= level <= 8

    def test_is_certified_invariant(self):
        resp = _client.post("/api/v1/holomisha/certify/heal", json={"code_text": "x=1"})
        data = resp.json()
        assert isinstance(data["is_certified"], bool)
        assert data["is_certified"] == (data["zakartovanist_level"] >= 5)

    def test_code_length_reflects_input(self):
        code = "def hello(): return 'world'"
        resp = _client.post("/api/v1/holomisha/certify/heal", json={"code_text": code})
        assert resp.json()["code_length"] == len(code)

    def test_empty_code_text_ok(self):
        resp = _client.post("/api/v1/holomisha/certify/heal", json={"code_text": ""})
        assert resp.status_code == 200
        assert resp.json()["code_length"] == 0

    def test_patch_plan_is_list(self):
        resp = _client.post("/api/v1/holomisha/certify/heal", json={"code_text": "x=1"})
        assert isinstance(resp.json()["patch_plan"], list)

    def test_elapsed_ms_positive(self):
        resp = _client.post("/api/v1/holomisha/certify/heal", json={"code_text": "x=1"})
        assert resp.json()["elapsed_ms"] >= 0.0

    def test_invalid_too_long_returns_422(self):
        resp = _client.post("/api/v1/holomisha/certify/heal", json={"code_text": "x" * 500_001})
        assert resp.status_code == 422


# ─────────────────────────────────────────────────────────────────────────────
# TestHealStubFallback
# ─────────────────────────────────────────────────────────────────────────────

class TestHealStubFallback:
    def _make_stub(self, code_text: str = "def f(): pass", seed: int = 0) -> dict:
        from holomisha.server.core.istini_self_heal import ISTINISelfHeal
        healer = ISTINISelfHeal(seed=seed)
        return healer._stub_report(code_text, __import__("time").perf_counter(), "test_stub")

    def test_stub_level_5(self):
        stub = self._make_stub()
        assert stub["zakartovanist_level"] == 5

    def test_stub_is_certified_true(self):
        stub = self._make_stub()
        assert stub["is_certified"] is True

    def test_stub_proof_root_64hex(self):
        stub = self._make_stub("test", seed=42)
        root = stub["proof_chain_root"]
        assert len(root) == 64
        int(root, 16)

    def test_stub_heal_root_64hex(self):
        stub = self._make_stub("test", seed=42)
        heal_root = stub["heal_report_root"]
        assert len(heal_root) == 64
        int(heal_root, 16)


# ─────────────────────────────────────────────────────────────────────────────
# TestHealDeterminism
# ─────────────────────────────────────────────────────────────────────────────

class TestHealDeterminism:
    def test_same_seed_same_proof_chain_root(self):
        # proof_chain_root (certifier output) is always deterministic
        a = _client.post("/api/v1/holomisha/certify/heal",
                         json={"code_text": "def f(): pass", "seed": 12345}).json()
        b = _client.post("/api/v1/holomisha/certify/heal",
                         json={"code_text": "def f(): pass", "seed": 12345}).json()
        assert a["proof_chain_root"] == b["proof_chain_root"]

    def test_different_code_different_proof_chain_root(self):
        # different code → different certifier signature
        a = _client.post("/api/v1/holomisha/certify/heal",
                         json={"code_text": "def f(): pass", "seed": 0}).json()
        b = _client.post("/api/v1/holomisha/certify/heal",
                         json={"code_text": "def g(): return 42 * 100", "seed": 0}).json()
        assert a["proof_chain_root"] != b["proof_chain_root"]


# ─────────────────────────────────────────────────────────────────────────────
# TestBuildHealRoot
# ─────────────────────────────────────────────────────────────────────────────

class TestBuildHealRoot:
    def _fn(self):
        from holomisha.server.core.istini_self_heal import _build_heal_root
        return _build_heal_root

    def test_output_is_64hex(self):
        fn = self._fn()
        root = fn("aa" * 32, "bb" * 32, "cc" * 32)
        assert len(root) == 64
        int(root, 16)

    def test_deterministic(self):
        fn = self._fn()
        a = fn("cert_root", "smith_hash", "exorcist_seal")
        b = fn("cert_root", "smith_hash", "exorcist_seal")
        assert a == b
