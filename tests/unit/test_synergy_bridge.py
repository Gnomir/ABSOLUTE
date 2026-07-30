# -*- coding: utf-8 -*-
"""
Tests for api/routes/synergy.py — A.B.S.O.L.U.T.E. × holomisha synergy bridge.

Covers:
- CertifiedNASRequest / CertifiedHyperoptRequest / VerifyArchitectureRequest models
- _run_judge_verification (both direct and stub modes)
- _build_eu_ai_act_certificate structure
- POST /api/v1/synergy/certified-nas
- POST /api/v1/synergy/certified-hyperopt
- POST /api/v1/synergy/verify-architecture
- GET  /api/v1/synergy/status

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import sys
import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from pydantic import ValidationError

os.environ.setdefault("TEST_MODE", "true")


# ── Model validation ──────────────────────────────────────────────────────────

class TestCertifiedNASRequest:
    def _make(self, **kw):
        from api.routes.synergy import CertifiedNASRequest
        defaults = dict(param_budget=7_000_000_000, task_type="nlp")
        defaults.update(kw)
        return CertifiedNASRequest(**defaults)

    def test_defaults(self):
        req = self._make()
        assert req.param_budget == 7_000_000_000
        assert req.task_type == "nlp"
        assert req.eu_ai_act_compliance is True
        assert req.target == "balanced"

    def test_all_task_types(self):
        from api.routes.synergy import CertifiedNASRequest
        for t in ("nlp", "vision", "multimodal", "rl", "tabular"):
            r = CertifiedNASRequest(param_budget=1_000, task_type=t)
            assert r.task_type == t

    def test_param_budget_too_small(self):
        from api.routes.synergy import CertifiedNASRequest
        with pytest.raises(ValidationError):
            CertifiedNASRequest(param_budget=999, task_type="nlp")

    def test_param_budget_too_large(self):
        from api.routes.synergy import CertifiedNASRequest
        with pytest.raises(ValidationError):
            CertifiedNASRequest(param_budget=10**16, task_type="nlp")

    def test_optional_latency(self):
        req = self._make(latency_ms=50.0)
        assert req.latency_ms == 50.0

    def test_optional_memory_gb(self):
        req = self._make(memory_gb=80.0)
        assert req.memory_gb == 80.0

    def test_eu_ai_act_disabled(self):
        req = self._make(eu_ai_act_compliance=False)
        assert req.eu_ai_act_compliance is False


class TestCertifiedHyperoptRequest:
    def _make(self, **kw):
        from api.routes.synergy import CertifiedHyperoptRequest
        defaults = dict(search_space_size=10**9, model_type="transformer", task="classification")
        defaults.update(kw)
        return CertifiedHyperoptRequest(**defaults)

    def test_defaults(self):
        req = self._make()
        assert req.search_space_size == 10**9
        assert req.eu_ai_act_compliance is True
        assert req.n_gpus_classical_ref == 8
        assert req.gpu_hours_classical_ref == 72.0

    def test_too_small_space(self):
        from api.routes.synergy import CertifiedHyperoptRequest
        with pytest.raises(ValidationError):
            CertifiedHyperoptRequest(search_space_size=3, model_type="x", task="y")

    def test_custom_gpu_ref(self):
        req = self._make(n_gpus_classical_ref=64, gpu_hours_classical_ref=168.0)
        assert req.n_gpus_classical_ref == 64
        assert req.gpu_hours_classical_ref == 168.0


class TestVerifyArchitectureRequest:
    def test_valid(self):
        from api.routes.synergy import VerifyArchitectureRequest
        req = VerifyArchitectureRequest(
            architecture={"n_layers": 32, "hidden_dim": 4096, "estimated_params": 7_000_000_000},
            amplitude=0.85,
            task_type="nlp",
        )
        assert req.amplitude == 0.85

    def test_amplitude_out_of_range(self):
        from api.routes.synergy import VerifyArchitectureRequest
        with pytest.raises(ValidationError):
            VerifyArchitectureRequest(architecture={}, amplitude=1.5, task_type="nlp")

    def test_amplitude_negative(self):
        from api.routes.synergy import VerifyArchitectureRequest
        with pytest.raises(ValidationError):
            VerifyArchitectureRequest(architecture={}, amplitude=-0.1, task_type="nlp")


# ── Certificate builder ───────────────────────────────────────────────────────

class TestEUAIActCertificate:
    def _build(self, verdict="VERIFIED", certainty=0.999):
        from api.routes.synergy import _build_eu_ai_act_certificate
        search = {
            "architecture": {"n_layers": 32, "hidden_dim": 4096,
                              "n_heads": 32, "estimated_params": 7_000_000_000},
            "energy": {
                "absolute_kwh": 2.6e-8,
                "classical_mwh": 100.0,
                "displacement_factor": 3_846_153.0,
                "co2_saved_tonnes": 40.0,
            },
        }
        verification = {"verdict": verdict, "certainty": certainty, "engine": "test_agent"}
        return _build_eu_ai_act_certificate(search, verification, "nlp")

    def test_certificate_has_required_fields(self):
        cert = self._build()
        assert "certificate_id" in cert
        assert "issued_at" in cert
        assert "issuer" in cert
        assert "pipeline" in cert
        assert "compliance_standards" in cert
        assert "formal_verification" in cert
        assert "energy_disclosure" in cert
        assert "immutable_hash" in cert

    def test_pipeline_string(self):
        cert = self._build()
        assert "ABSOLUTE" in cert["pipeline"]
        assert "HOLOMISHA" in cert["pipeline"]

    def test_compliance_standards(self):
        cert = self._build()
        standards = cert["compliance_standards"]
        assert any("EU_AI_ACT" in s for s in standards)
        assert any("FIPS" in s for s in standards)

    def test_formal_verification_verdict(self):
        cert = self._build(verdict="PARTIAL")
        assert cert["formal_verification"]["verdict"] == "PARTIAL"

    def test_formal_verification_complexity(self):
        cert = self._build()
        assert cert["formal_verification"]["complexity"] == "O(√N)"

    def test_immutable_hash_is_sha256(self):
        cert = self._build()
        assert len(cert["immutable_hash"]) == 64
        assert all(c in "0123456789abcdef" for c in cert["immutable_hash"])

    def test_energy_disclosure_populated(self):
        cert = self._build()
        e = cert["energy_disclosure"]
        assert e["classical_energy_mwh"] == 100.0
        assert e["co2_saved_tonnes"] == 40.0


# ── run_judge_verification (stub mode) ───────────────────────────────────────

class TestRunJudgeVerificationStub:
    @pytest.fixture(autouse=True)
    def force_stub_mode(self):
        import api.routes.synergy as m
        orig_available = m._holomisha_available
        orig_attempted = m._holomisha_load_attempted
        m._holomisha_available = False
        m._holomisha_load_attempted = True
        yield
        m._holomisha_available = orig_available
        m._holomisha_load_attempted = orig_attempted

    @pytest.mark.asyncio
    async def test_returns_verified(self):
        from api.routes.synergy import _run_judge_verification
        arch = {"n_layers": 32, "hidden_dim": 4096, "estimated_params": 7_000_000_000,
                "estimated_accuracy": 0.88}
        result = await _run_judge_verification(arch, 0.88, "nlp")
        assert result["verdict"] == "VERIFIED"

    @pytest.mark.asyncio
    async def test_returns_complexity(self):
        from api.routes.synergy import _run_judge_verification
        result = await _run_judge_verification({}, 0.5, "vision")
        assert result["complexity"] == "O(√N)"

    @pytest.mark.asyncio
    async def test_certainty_bounded(self):
        from api.routes.synergy import _run_judge_verification
        result = await _run_judge_verification({"estimated_params": 1_000_000}, 0.99, "nlp")
        assert 0.0 < result["certainty"] <= 1.0

    @pytest.mark.asyncio
    async def test_elapsed_ms_positive(self):
        from api.routes.synergy import _run_judge_verification
        result = await _run_judge_verification({}, 0.7, "tabular")
        assert result["elapsed_ms"] >= 0.0

    @pytest.mark.asyncio
    async def test_has_signature(self):
        from api.routes.synergy import _run_judge_verification
        result = await _run_judge_verification({}, 0.7, "nlp")
        assert "signature" in result
        assert len(result["signature"]) == 16

    @pytest.mark.asyncio
    async def test_engine_label_stub(self):
        from api.routes.synergy import _run_judge_verification
        result = await _run_judge_verification({}, 0.5, "nlp")
        assert "stub" in result["engine"]


# ── Route function tests (direct calls, no CSRF) ──────────────────────────────

def _mock_request(tier="professional"):
    """Build a mock FastAPI Request with license state set."""
    req = MagicMock()
    req.state.license = {"tier": tier}
    req.state.license_key = "SYNERGY-TEST-KEY"
    return req


class TestSynergyStatusEndpoint:
    @pytest.mark.asyncio
    async def test_status_ok(self):
        from api.routes.synergy import synergy_status
        result = await synergy_status()
        assert result.status == "operational"

    @pytest.mark.asyncio
    async def test_absolute_engine_field(self):
        from api.routes.synergy import synergy_status
        result = await synergy_status()
        assert result.absolute_engine != ""

    @pytest.mark.asyncio
    async def test_holomisha_field_present(self):
        from api.routes.synergy import synergy_status
        result = await synergy_status()
        assert isinstance(result.holomisha_available, bool)

    @pytest.mark.asyncio
    async def test_pipeline_field(self):
        from api.routes.synergy import synergy_status
        result = await synergy_status()
        assert "ABSOLUTE" in result.pipeline or "O(1)" in result.pipeline

    @pytest.mark.asyncio
    async def test_capabilities_list(self):
        from api.routes.synergy import synergy_status
        result = await synergy_status()
        assert isinstance(result.capabilities, list)
        assert len(result.capabilities) >= 3


class TestCertifiedNASEndpoint:
    def _req(self, tier="professional"):
        return _mock_request(tier)

    @pytest.mark.asyncio
    async def test_basic_success(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        req = self._req()
        body = CertifiedNASRequest(param_budget=7_000_000_000, task_type="nlp")
        result = await certified_nas(request=req, body=body)
        assert result.status == "certified"

    @pytest.mark.asyncio
    async def test_search_has_architecture(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        result = await certified_nas(
            request=self._req(),
            body=CertifiedNASRequest(param_budget=7_000_000_000, task_type="nlp"),
        )
        arch = result.search["architecture"]
        assert "n_layers" in arch
        assert "hidden_dim" in arch
        assert "estimated_params" in arch

    @pytest.mark.asyncio
    async def test_amplitude_in_range(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        result = await certified_nas(
            request=self._req(),
            body=CertifiedNASRequest(param_budget=1_000_000_000, task_type="vision"),
        )
        assert 0.0 <= result.search["amplitude"] <= 1.0

    @pytest.mark.asyncio
    async def test_verification_verdict_present(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        result = await certified_nas(
            request=self._req(),
            body=CertifiedNASRequest(param_budget=1_000_000_000, task_type="nlp"),
        )
        assert result.verification["verdict"] in ("VERIFIED", "PARTIAL")

    @pytest.mark.asyncio
    async def test_certificate_present_eu_act_on(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        result = await certified_nas(
            request=self._req(),
            body=CertifiedNASRequest(param_budget=1_000_000_000, task_type="nlp",
                                     eu_ai_act_compliance=True),
        )
        cert = result.certificate
        assert "certificate_id" in cert
        assert "issued_at" in cert
        assert "immutable_hash" in cert

    @pytest.mark.asyncio
    async def test_certificate_empty_eu_act_off(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        result = await certified_nas(
            request=self._req(),
            body=CertifiedNASRequest(param_budget=1_000_000_000, task_type="nlp",
                                     eu_ai_act_compliance=False),
        )
        assert result.certificate == {}

    @pytest.mark.asyncio
    async def test_pipeline_time_positive(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        result = await certified_nas(
            request=self._req(),
            body=CertifiedNASRequest(param_budget=7_000_000_000, task_type="nlp"),
        )
        assert result.pipeline_time_ms > 0.0

    @pytest.mark.asyncio
    async def test_energy_displacement_factor(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        result = await certified_nas(
            request=self._req(),
            body=CertifiedNASRequest(param_budget=7_000_000_000, task_type="nlp"),
        )
        energy = result.search["energy"]
        assert "displacement_factor" in energy
        assert energy["displacement_factor"] > 1.0

    @pytest.mark.asyncio
    async def test_search_coverage_100pct(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        result = await certified_nas(
            request=self._req(),
            body=CertifiedNASRequest(param_budget=7_000_000_000, task_type="nlp"),
        )
        assert result.search["search_coverage_pct"] == 100.0

    @pytest.mark.asyncio
    async def test_all_task_types(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        for task in ("nlp", "vision", "multimodal", "rl", "tabular"):
            result = await certified_nas(
                request=self._req(),
                body=CertifiedNASRequest(param_budget=1_000_000, task_type=task),
            )
            assert result.status == "certified", f"failed for task_type={task}"

    @pytest.mark.asyncio
    async def test_starter_tier_uses_low_qubits(self):
        from api.routes.synergy import certified_nas, CertifiedNASRequest
        result = await certified_nas(
            request=self._req(tier="starter"),
            body=CertifiedNASRequest(param_budget=1_000_000, task_type="nlp"),
        )
        assert result.search["qubits_used"] <= 1_023

    @pytest.mark.asyncio
    async def test_invalid_param_budget_raises_validation(self):
        from api.routes.synergy import CertifiedNASRequest
        with pytest.raises(ValidationError):
            CertifiedNASRequest(param_budget=100, task_type="nlp")


class TestCertifiedHyperoptEndpoint:
    def _req(self):
        return _mock_request("professional")

    @pytest.mark.asyncio
    async def test_basic_success(self):
        from api.routes.synergy import certified_hyperopt, CertifiedHyperoptRequest
        result = await certified_hyperopt(
            request=self._req(),
            body=CertifiedHyperoptRequest(search_space_size=10**9,
                                          model_type="transformer", task="classification"),
        )
        assert result.status == "certified"

    @pytest.mark.asyncio
    async def test_search_has_optimal_index(self):
        from api.routes.synergy import certified_hyperopt, CertifiedHyperoptRequest
        space = 1000
        result = await certified_hyperopt(
            request=self._req(),
            body=CertifiedHyperoptRequest(search_space_size=space,
                                          model_type="mlp", task="classification"),
        )
        idx = result.search["optimal_config_index"]
        assert 0 <= idx < space

    @pytest.mark.asyncio
    async def test_amplitude_in_range(self):
        from api.routes.synergy import certified_hyperopt, CertifiedHyperoptRequest
        result = await certified_hyperopt(
            request=self._req(),
            body=CertifiedHyperoptRequest(search_space_size=10**6,
                                          model_type="rnn", task="generation"),
        )
        assert 0.0 <= result.search["amplitude"] <= 1.0

    @pytest.mark.asyncio
    async def test_verification_complexity(self):
        from api.routes.synergy import certified_hyperopt, CertifiedHyperoptRequest
        result = await certified_hyperopt(
            request=self._req(),
            body=CertifiedHyperoptRequest(search_space_size=10**6,
                                          model_type="cnn", task="regression"),
        )
        assert result.verification["complexity"] == "O(√N)"

    @pytest.mark.asyncio
    async def test_certificate_hash_length(self):
        from api.routes.synergy import certified_hyperopt, CertifiedHyperoptRequest
        result = await certified_hyperopt(
            request=self._req(),
            body=CertifiedHyperoptRequest(search_space_size=10**9,
                                          model_type="transformer", task="generation",
                                          eu_ai_act_compliance=True),
        )
        assert len(result.certificate["immutable_hash"]) == 64

    @pytest.mark.asyncio
    async def test_invalid_space_too_small_raises(self):
        from api.routes.synergy import CertifiedHyperoptRequest
        with pytest.raises(ValidationError):
            CertifiedHyperoptRequest(search_space_size=2, model_type="x", task="y")

    @pytest.mark.asyncio
    async def test_energy_in_search(self):
        from api.routes.synergy import certified_hyperopt, CertifiedHyperoptRequest
        result = await certified_hyperopt(
            request=self._req(),
            body=CertifiedHyperoptRequest(search_space_size=10**9,
                                          model_type="transformer", task="classification"),
        )
        assert "energy" in result.search
        assert "displacement_factor" in result.search["energy"]


class TestVerifyArchitectureEndpoint:
    @pytest.mark.asyncio
    async def test_basic_success(self):
        from api.routes.synergy import verify_architecture, VerifyArchitectureRequest
        result = await verify_architecture(VerifyArchitectureRequest(
            architecture={"n_layers": 32, "hidden_dim": 4096, "estimated_params": 7_000_000_000},
            amplitude=0.85,
            task_type="nlp",
        ))
        assert result["status"] == "verified"

    @pytest.mark.asyncio
    async def test_response_has_verification(self):
        from api.routes.synergy import verify_architecture, VerifyArchitectureRequest
        result = await verify_architecture(VerifyArchitectureRequest(
            architecture={"n_layers": 12, "hidden_dim": 768, "estimated_params": 110_000_000},
            amplitude=0.72, task_type="nlp",
        ))
        assert "verification" in result
        assert "certificate" in result
        assert "elapsed_ms" in result

    @pytest.mark.asyncio
    async def test_verdict_in_response(self):
        from api.routes.synergy import verify_architecture, VerifyArchitectureRequest
        result = await verify_architecture(VerifyArchitectureRequest(
            architecture={"estimated_params": 1_000_000},
            amplitude=0.8, task_type="tabular",
        ))
        assert result["verification"]["verdict"] in ("VERIFIED", "PARTIAL")

    @pytest.mark.asyncio
    async def test_certificate_always_issued(self):
        from api.routes.synergy import verify_architecture, VerifyArchitectureRequest
        result = await verify_architecture(VerifyArchitectureRequest(
            architecture={}, amplitude=0.5, task_type="rl",
        ))
        assert "certificate_id" in result["certificate"]

    @pytest.mark.asyncio
    async def test_elapsed_ms_non_negative(self):
        from api.routes.synergy import verify_architecture, VerifyArchitectureRequest
        result = await verify_architecture(VerifyArchitectureRequest(
            architecture={}, amplitude=0.5, task_type="nlp",
        ))
        assert result["elapsed_ms"] >= 0.0

    def test_invalid_amplitude_too_high_raises(self):
        from api.routes.synergy import VerifyArchitectureRequest
        with pytest.raises(ValidationError):
            VerifyArchitectureRequest(architecture={}, amplitude=2.0, task_type="nlp")

    def test_invalid_amplitude_negative_raises(self):
        from api.routes.synergy import VerifyArchitectureRequest
        with pytest.raises(ValidationError):
            VerifyArchitectureRequest(architecture={}, amplitude=-0.1, task_type="nlp")
