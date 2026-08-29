# -*- coding: utf-8 -*-
"""
Unit tests — EU AI Act Article 9 Compliance Engine
Tests: risk assessment, certificate generation, API endpoints

Run:
  TEST_MODE=true PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_compliance.py -v
"""
import os
import sys
import json
import hashlib
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from fastapi.testclient import TestClient


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def app():
    with patch.dict(os.environ, {
        "TEST_MODE": "true",
        "ALLOWED_ORIGINS": "http://localhost",
        "ENABLE_LICENSE_VALIDATION": "false",
    }):
        from api.gateway import create_app
        return create_app()


@pytest.fixture(scope="module")
def client(app):
    # Disable license validation for unit tests (singleton must be patched directly)
    from api.middleware.license_checker import license_validator
    original_enabled = license_validator.enabled
    license_validator.enabled = False
    try:
        yield TestClient(
            app,
            raise_server_exceptions=True,
            headers={"Origin": "http://localhost"},
        )
    finally:
        license_validator.enabled = original_enabled


# ── eu_ai_act module unit tests ───────────────────────────────────────────────

class TestRiskClassification:
    def test_finance_is_high_risk(self):
        from api.utils.eu_ai_act import AISystemDomain, _HIGH_RISK_DOMAINS
        assert AISystemDomain.FINANCE in _HIGH_RISK_DOMAINS

    def test_defense_is_high_risk(self):
        from api.utils.eu_ai_act import AISystemDomain, _HIGH_RISK_DOMAINS
        assert AISystemDomain.DEFENSE in _HIGH_RISK_DOMAINS

    def test_pharma_is_high_risk(self):
        from api.utils.eu_ai_act import AISystemDomain, _HIGH_RISK_DOMAINS
        assert AISystemDomain.PHARMA in _HIGH_RISK_DOMAINS

    def test_government_is_high_risk(self):
        from api.utils.eu_ai_act import AISystemDomain, _HIGH_RISK_DOMAINS
        assert AISystemDomain.GOVERNMENT in _HIGH_RISK_DOMAINS

    def test_logistics_is_limited_risk(self):
        from api.utils.eu_ai_act import AISystemDomain, _LIMITED_RISK_DOMAINS
        assert AISystemDomain.LOGISTICS in _LIMITED_RISK_DOMAINS

    def test_invalid_domain_falls_back_to_generic(self):
        from api.utils.eu_ai_act import assess_article9
        assessment = assess_article9("sys-x", "unknown_domain_xyz")
        from api.utils.eu_ai_act import AISystemDomain
        assert assessment.domain == AISystemDomain.GENERIC


class TestArticle9Requirements:
    def test_base_requirements_count(self):
        from api.utils.eu_ai_act import _get_article9_requirements, AISystemDomain
        reqs = _get_article9_requirements(AISystemDomain.LOGISTICS)
        assert len(reqs) == 12  # 12 base requirements

    def test_finance_has_extra_requirement(self):
        from api.utils.eu_ai_act import _get_article9_requirements, AISystemDomain
        reqs = _get_article9_requirements(AISystemDomain.FINANCE)
        ids = [r["id"] for r in reqs]
        assert "ART9-F1" in ids

    def test_defense_has_oversight_requirement(self):
        from api.utils.eu_ai_act import _get_article9_requirements, AISystemDomain
        reqs = _get_article9_requirements(AISystemDomain.DEFENSE)
        ids = [r["id"] for r in reqs]
        assert "ART9-D1" in ids

    def test_pharma_has_mdr_requirement(self):
        from api.utils.eu_ai_act import _get_article9_requirements, AISystemDomain
        reqs = _get_article9_requirements(AISystemDomain.PHARMA)
        ids = [r["id"] for r in reqs]
        assert "ART9-P1" in ids

    def test_all_requirements_have_article_field(self):
        from api.utils.eu_ai_act import _get_article9_requirements, AISystemDomain
        for domain in AISystemDomain:
            for req in _get_article9_requirements(domain):
                assert "article" in req
                # Most are EU AI Act articles; FIPS 203 is an external standard
                assert len(req["article"]) >= 4, f"Article field too short: {req['article']}"


class TestAssessArticle9:
    def test_assess_finance_returns_high_risk(self):
        from api.utils.eu_ai_act import assess_article9, RiskLevel
        a = assess_article9("fin-001", "finance")
        assert a.risk_level == RiskLevel.HIGH

    def test_assess_logistics_returns_limited(self):
        from api.utils.eu_ai_act import assess_article9, RiskLevel
        a = assess_article9("log-001", "logistics")
        assert a.risk_level == RiskLevel.LIMITED

    def test_assess_finance_is_compliant_default_params(self):
        from api.utils.eu_ai_act import assess_article9
        a = assess_article9("fin-002", "finance", holomisha_certainty=0.999)
        assert a.compliant is True
        assert a.overall_score >= 0.9

    def test_assess_returns_all_checks(self):
        from api.utils.eu_ai_act import assess_article9
        a = assess_article9("def-001", "defense")
        assert len(a.checks) == 13  # 12 base + ART9-D1

    def test_checks_have_required_fields(self):
        from api.utils.eu_ai_act import assess_article9
        a = assess_article9("gov-001", "government")
        for check in a.checks:
            assert hasattr(check, "requirement_id")
            assert hasattr(check, "article")
            assert hasattr(check, "passed")
            assert hasattr(check, "evidence")
            assert len(check.evidence) > 10

    def test_assess_has_risk_lists(self):
        from api.utils.eu_ai_act import assess_article9
        a = assess_article9("test-001", "finance")
        assert len(a.known_risks) > 0
        assert len(a.residual_risks) > 0
        assert len(a.mitigation_measures) > 0

    def test_assess_system_id_preserved(self):
        from api.utils.eu_ai_act import assess_article9
        a = assess_article9("my-unique-system-id", "pharma")
        assert a.system_id == "my-unique-system-id"

    def test_no_logging_fails_art9_7(self):
        from api.utils.eu_ai_act import assess_article9
        a = assess_article9(
            "nolog-001", "finance",
            system_params={"has_logging": False, "test_count": 200}
        )
        art9_7 = next((c for c in a.checks if c.requirement_id == "ART9-7"), None)
        assert art9_7 is not None
        assert art9_7.passed is False

    def test_energy_kwh_high_fails_art72(self):
        from api.utils.eu_ai_act import assess_article9
        a = assess_article9(
            "energy-001", "finance",
            system_params={"energy_kwh": 5.0}  # > 1.0 threshold
        )
        art72 = next((c for c in a.checks if c.requirement_id == "ART72"), None)
        assert art72 is not None
        assert art72.passed is False


class TestIssueCertificate:
    def _get_compliant_assessment(self):
        from api.utils.eu_ai_act import assess_article9
        return assess_article9(
            "cert-test-001", "finance",
            amplitude_proof="abc123" * 10,
            holomisha_certainty=0.999,
        )

    def test_issues_certificate_for_compliant_system(self):
        from api.utils.eu_ai_act import issue_certificate
        a = self._get_compliant_assessment()
        cert = issue_certificate(a, "proof-abc", 0.999)
        assert cert.certificate_id is not None
        assert len(cert.certificate_id) == 32  # 16 bytes hex = 32 chars

    def test_certificate_has_immutable_hash(self):
        from api.utils.eu_ai_act import issue_certificate
        a = self._get_compliant_assessment()
        cert = issue_certificate(a, "proof-abc", 0.999)
        assert len(cert.immutable_hash) == 64  # SHA-256 hex

    def test_immutable_hash_is_deterministic(self):
        from api.utils.eu_ai_act import issue_certificate, assess_article9
        # Same inputs → different certificate_id (random) but hash covers all fields
        a = assess_article9("hash-test", "finance", holomisha_certainty=0.999)
        cert = issue_certificate(a, "fixed-proof", 0.999)
        # Verify hash manually
        body = {
            "certificate_id": cert.certificate_id,
            "system_id": cert.system_id,
            "domain": cert.domain,
            "risk_level": cert.risk_level,
            "compliance_standards": cert.compliance_standards,
            "overall_score": round(cert.overall_score, 6),
            "compliant": cert.compliant,
            "issued_at": cert.issued_at,
            "valid_until": cert.valid_until,
            "issuer": cert.issuer,
            "amplitude_proof": cert.amplitude_proof,
            "holomisha_certainty": cert.holomisha_certainty,
            "energy_report": cert.energy_report,
            "checks_passed": cert.checks_passed,
            "checks_total": cert.checks_total,
        }
        expected = hashlib.sha256(
            json.dumps(body, sort_keys=True, ensure_ascii=True).encode()
        ).hexdigest()
        assert cert.immutable_hash == expected

    def test_certificate_includes_eu_ai_act_standards(self):
        from api.utils.eu_ai_act import issue_certificate
        a = self._get_compliant_assessment()
        cert = issue_certificate(a, "proof", 0.999)
        assert "EU_AI_ACT_2026_ART_9" in cert.compliance_standards
        assert "EU_AI_ACT_2026_ART_13" in cert.compliance_standards

    def test_certificate_includes_fips203(self):
        from api.utils.eu_ai_act import issue_certificate
        a = self._get_compliant_assessment()
        cert = issue_certificate(a, "proof", 0.999)
        assert "FIPS_203_KYBER_READY" in cert.compliance_standards

    def test_certificate_energy_report_present(self):
        from api.utils.eu_ai_act import issue_certificate
        a = self._get_compliant_assessment()
        cert = issue_certificate(a, "proof", 0.999, energy_kwh=0.0001)
        assert cert.energy_report["cryogenic_required"] is False
        assert cert.energy_report["savings_vs_classical_percent"] == 99.99
        assert "O(1)" in cert.energy_report["algorithm_complexity"]

    def test_raises_for_non_compliant_system(self):
        from api.utils.eu_ai_act import assess_article9, issue_certificate
        a = assess_article9(
            "bad-001", "finance",
            system_params={"has_logging": False, "test_count": 0, "energy_kwh": 10.0}
        )
        if not a.compliant:
            with pytest.raises(ValueError, match="not compliant"):
                issue_certificate(a, "proof", 0.5)

    def test_valid_until_is_one_year_after_issued(self):
        from api.utils.eu_ai_act import issue_certificate
        from datetime import datetime, timezone
        a = self._get_compliant_assessment()
        cert = issue_certificate(a, "proof", 0.999)
        issued = datetime.fromisoformat(cert.issued_at)
        valid = datetime.fromisoformat(cert.valid_until)
        assert valid.year == issued.year + 1


class TestFormatComplianceReport:
    def test_report_has_required_keys(self):
        from api.utils.eu_ai_act import assess_article9, format_compliance_report
        a = assess_article9("rep-001", "government")
        report = format_compliance_report(a)
        for key in ("system_id", "domain", "risk_level", "overall_score",
                    "compliant", "checks", "known_risks", "summary"):
            assert key in report, f"Missing key: {key}"

    def test_report_summary_math(self):
        from api.utils.eu_ai_act import assess_article9, format_compliance_report
        a = assess_article9("rep-002", "finance")
        report = format_compliance_report(a)
        s = report["summary"]
        assert s["passed"] + s["failed"] == s["total"]
        assert s["total"] == len(a.checks)

    def test_report_serializable_to_json(self):
        from api.utils.eu_ai_act import assess_article9, format_compliance_report
        a = assess_article9("rep-003", "pharma")
        report = format_compliance_report(a)
        serialized = json.dumps(report)
        assert len(serialized) > 100


class TestAssessDataGovernance:
    """api/utils/eu_ai_act.py::assess_data_governance() -- Etap 6.2
    (docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md). Checklist
    text/structure is verified against the real Article 10(2)-(4) text
    (fetched from artificialintelligenceact.eu during implementation, not
    from memory -- same discipline as the Annex IV/VII correction earlier
    in this file)."""

    def test_ten_real_article10_items_present(self):
        from api.utils.eu_ai_act import assess_data_governance
        result = assess_data_governance("ds-001", "pharma", {}, {})
        assert result["summary"]["total"] == 10
        points = [i["point"] for i in result["items"]]
        assert points == [
            "10(2)(a)", "10(2)(b)", "10(2)(c)", "10(2)(d)", "10(2)(e)",
            "10(2)(f)", "10(2)(g)", "10(2)(h)", "10(3)", "10(4)",
        ]

    def test_empty_request_all_not_documented(self):
        from api.utils.eu_ai_act import assess_data_governance
        result = assess_data_governance("ds-002", "pharma", {}, {})
        text_items = result["items"][:8]
        assert all(i["status"] == "not_documented" for i in text_items)
        bool_items = result["items"][8:]
        assert all(i["status"] == "not_attested" for i in bool_items)

    def test_real_answers_marked_documented(self):
        from api.utils.eu_ai_act import assess_data_governance
        result = assess_data_governance(
            "ds-003", "pharma",
            text_fields={"design_choices": "Selected Tox21 subset for hepatotoxicity endpoints only"},
            quality_flags={"quality_attestation": True},
        )
        design = result["items"][0]
        assert design["field"] == "design_choices"
        assert design["status"] == "documented"
        quality = result["items"][8]
        assert quality["field"] == "quality_attestation"
        assert quality["status"] == "attested"

    def test_trivial_non_answer_not_marked_documented(self):
        """A trivial non-answer ("N/A", "-") must not count as real
        documentation -- the whole point of a >=20-char threshold."""
        from api.utils.eu_ai_act import assess_data_governance
        result = assess_data_governance(
            "ds-004", "pharma", {"design_choices": "N/A"}, {},
        )
        assert result["items"][0]["status"] == "not_documented"

    def test_attested_false_distinct_from_not_attested(self):
        from api.utils.eu_ai_act import assess_data_governance
        result = assess_data_governance(
            "ds-005", "pharma", {}, {"quality_attestation": False},
        )
        assert result["items"][8]["status"] == "attested_false"

    def test_legal_note_present_and_honest(self):
        from api.utils.eu_ai_act import assess_data_governance
        result = assess_data_governance("ds-006", "pharma", {}, {})
        assert "not verified" in result["legalNote"] or "not an independent audit" in result["legalNote"]

    def test_serializable_to_json(self):
        from api.utils.eu_ai_act import assess_data_governance
        result = assess_data_governance(
            "ds-007", "pharma",
            {"design_choices": "Real dataset selection rationale here"},
            {"quality_attestation": True},
        )
        assert len(json.dumps(result)) > 100


class TestAssessHumanOversight:
    """api/utils/eu_ai_act.py::assess_human_oversight() -- Etap 6.3
    (docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md). Checklist
    text/structure verified against the real Article 14(4)-(5) text
    (web search during implementation, not from memory)."""

    def test_six_real_article14_items_present(self):
        from api.utils.eu_ai_act import assess_human_oversight
        result = assess_human_oversight("sys-001", "pharma", False, {})
        assert result["summary"]["total"] == 6
        points = [i["point"] for i in result["items"]]
        assert points == [
            "14(4)(a)", "14(4)(b)", "14(4)(c)", "14(4)(d)", "14(4)(e)", "14(5)",
        ]

    def test_empty_request_all_not_documented_biometric_not_applicable(self):
        from api.utils.eu_ai_act import assess_human_oversight
        result = assess_human_oversight("sys-002", "pharma", False, {})
        oversight_items = result["items"][:5]
        assert all(i["status"] == "not_documented" for i in oversight_items)
        assert result["items"][5]["status"] == "not_applicable"

    def test_real_answers_marked_documented(self):
        from api.utils.eu_ai_act import assess_human_oversight
        result = assess_human_oversight(
            "sys-003", "pharma", False,
            {"stop_mechanism": "Emergency halt button in ops dashboard, "
                                "logged with timestamp and operator ID"},
        )
        stop_item = result["items"][4]
        assert stop_item["field"] == "stop_mechanism"
        assert stop_item["status"] == "documented"

    def test_biometric_flag_true_requires_documentation(self):
        from api.utils.eu_ai_act import assess_human_oversight
        result = assess_human_oversight("sys-004", "government", True, {})
        assert result["items"][5]["status"] == "not_documented"
        assert result["involvesBiometricIdentification"] is True

    def test_biometric_flag_true_with_answer_documented(self):
        from api.utils.eu_ai_act import assess_human_oversight
        result = assess_human_oversight(
            "sys-005", "government", True,
            {"two_person_biometric_verification": "Two-analyst sign-off required in the case management system before action"},
        )
        assert result["items"][5]["status"] == "documented"

    def test_trivial_non_answer_not_marked_documented(self):
        from api.utils.eu_ai_act import assess_human_oversight
        result = assess_human_oversight("sys-006", "pharma", False, {"stop_mechanism": "n/a"})
        assert result["items"][4]["status"] == "not_documented"

    def test_legal_note_distinguishes_from_assess_article9_flag(self):
        from api.utils.eu_ai_act import assess_human_oversight
        result = assess_human_oversight("sys-007", "pharma", False, {})
        assert "has_human_oversight" in result["legalNote"]

    def test_serializable_to_json(self):
        from api.utils.eu_ai_act import assess_human_oversight
        result = assess_human_oversight(
            "sys-008", "pharma", False,
            {"stop_mechanism": "Real halt mechanism description here"},
        )
        assert len(json.dumps(result)) > 100


# ── API endpoint tests ─────────────────────────────────────────────────────────

class TestComplianceEndpoints:
    def test_list_standards(self, client):
        r = client.get("/api/v1/compliance/standards")
        assert r.status_code == 200
        body = r.json()
        assert "standards" in body
        assert len(body["standards"]) >= 4
        ids = [s["id"] for s in body["standards"]]
        assert "EU_AI_ACT_2026_ART_9" in ids

    def test_list_domains(self, client):
        r = client.get("/api/v1/compliance/domains")
        assert r.status_code == 200
        body = r.json()
        assert "domains" in body
        assert len(body["domains"]) >= 7

    def test_assess_finance(self, client):
        r = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "test-finance-001",
            "domain": "finance",
            "qubits": 512,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["risk_level"] == "high"
        assert body["compliant"] is True
        assert body["overall_score"] >= 0.9
        assert "assessment_id" in body

    def test_assess_defense(self, client):
        r = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "test-defense-001",
            "domain": "defense",
            "qubits": 1023,
            "has_human_oversight": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["risk_level"] == "high"

    def test_assess_logistics(self, client):
        r = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "test-logistics-001",
            "domain": "logistics",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["risk_level"] == "limited"

    def test_assess_invalid_domain_rejected(self, client):
        r = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "bad-001",
            "domain": "invalid_domain_xyz",
        })
        assert r.status_code == 422

    def test_assess_empty_system_id_rejected(self, client):
        r = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "",
            "domain": "finance",
        })
        assert r.status_code == 422

    def test_report_after_assess(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "report-test-001",
            "domain": "government",
        })
        assert r1.status_code == 200
        assessment_id = r1.json()["assessment_id"]

        r2 = client.get(f"/api/v1/compliance/article9/report/{assessment_id}")
        assert r2.status_code == 200
        body = r2.json()
        assert "checks" in body
        assert len(body["checks"]) >= 12
        assert "known_risks" in body

    def test_report_unknown_id_returns_404(self, client):
        r = client.get("/api/v1/compliance/article9/report/nonexistent-id-xyz")
        assert r.status_code == 404

    def test_full_pipeline_assess_then_certify(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "cert-pipeline-001",
            "domain": "finance",
            "qubits": 512,
            "has_logging": True,
            "has_human_oversight": True,
        })
        assert r1.status_code == 200
        body1 = r1.json()
        assert body1["compliant"] is True
        assessment_id = body1["assessment_id"]

        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "cert-pipeline-001",
            "assessment_id": assessment_id,
        })
        assert r2.status_code == 200
        cert = r2.json()
        assert cert["certificate_id"] is not None
        assert len(cert["immutable_hash"]) == 64
        assert "EU_AI_ACT_2026_ART_9" in cert["compliance_standards"]
        assert cert["energy_kwh"] < 1.0
        assert cert["co2_kg"] < 1.0

    def test_certify_evidence_package_off_by_default(self, client):
        """2026-08-20: certify() language read as an officially issued EU
        AI Act certificate -- only a Notified Body may issue one (Article
        43, Module B/D, Annex VII). evidence_package is opt-in and, when
        omitted, must be absent, not a half-filled placeholder."""
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "evidence-default-001", "domain": "finance", "qubits": 512,
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "evidence-default-001", "assessment_id": assessment_id,
        })
        assert r2.status_code == 200
        assert r2.json()["evidence_package"] is None

    def test_certify_evidence_package_states_legal_status(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "evidence-legal-001", "domain": "pharma", "qubits": 512,
            "has_logging": True, "has_human_oversight": True,
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "evidence-legal-001", "assessment_id": assessment_id,
            "include_evidence_package": True,
        })
        assert r2.status_code == 200
        pkg = r2.json()["evidence_package"]
        assert pkg is not None
        assert pkg["legalStatus"]["isOfficialCertificate"] is False
        assert "Notified Body" in pkg["legalStatus"]["note"]
        assert pkg["riskManagement"]["system_id"] == "evidence-legal-001"
        assert pkg["internalComplianceRecord"]["recordId"] == r2.json()["certificate_id"]
        assert pkg["reproducibility"]["receipt_hash"]
        assert pkg["aiComponents"] == []  # include_ai_components not requested

    def test_certify_evidence_package_with_real_ai_components(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "evidence-ai-001", "domain": "pharma", "qubits": 512,
            "has_logging": True, "has_human_oversight": True,
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "evidence-ai-001", "assessment_id": assessment_id,
            "include_evidence_package": True, "include_ai_components": True,
        })
        pkg = r2.json()["evidence_package"]
        components = pkg["aiComponents"]
        assert len(components) > 0
        for c in components:
            # Real metrics only -- never a fabricated model name/version.
            assert c["componentId"]
            assert c["metadataSource"].startswith("core/ml_models/")
            assert 0.0 <= c["heldOutAccuracy"] <= 1.0

    def test_certify_blockchain_anchor_off_by_default(self, client):
        """K-176 (2026-08-29): /pharma/discovery/screen, /pharma/cascade-
        screen and /universal-cascade/screen all already offered
        anchor_on_chain (build_evidence_package's own blockchainAnchor
        field existed for this) -- /compliance/article9/certify, the one
        endpoint this actually exists for (pre-establishing dated,
        tamper-evident evidence for a client's regulatory-commission
        submission), was the one caller missing it."""
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "anchor-default-001", "domain": "finance", "qubits": 512,
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "anchor-default-001", "assessment_id": assessment_id,
            "include_evidence_package": True,
        })
        assert r2.status_code == 200
        assert r2.json()["blockchain_anchor"] is None
        assert r2.json()["evidence_package"]["blockchainAnchor"] is None

    def test_certify_anchor_on_chain_true_calls_registry(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "anchor-true-001", "domain": "finance", "qubits": 512,
        })
        assessment_id = r1.json()["assessment_id"]

        mock_registry = AsyncMock()
        mock_registry.anchor_receipt = AsyncMock(return_value="0x" + "b" * 64)
        mock_registry.contract_address = "0x" + "2" * 40
        with patch("api.routes.blockchain.get_receipt_registry", return_value=mock_registry):
            r2 = client.post("/api/v1/compliance/article9/certify", json={
                "system_id": "anchor-true-001", "assessment_id": assessment_id,
                "include_evidence_package": True, "anchor_on_chain": True,
            })

        assert r2.status_code == 200
        anchor = r2.json()["blockchain_anchor"]
        assert anchor is not None
        assert anchor["anchored"] is True
        assert anchor["tx_hash"] == "0x" + "b" * 64
        # The anchor result also flows into the evidence package itself,
        # not just the top-level field -- the JSON-LD document a client
        # actually submits/keeps needs to carry it.
        assert r2.json()["evidence_package"]["blockchainAnchor"] == anchor

    def test_certify_anchor_on_chain_requires_evidence_package(self, client):
        """anchor_on_chain=True with include_evidence_package left False
        (default) has no receipt to anchor -- must stay a harmless no-op,
        not a 500."""
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "anchor-noreceipt-001", "domain": "finance", "qubits": 512,
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "anchor-noreceipt-001", "assessment_id": assessment_id,
            "anchor_on_chain": True,
        })
        assert r2.status_code == 200
        assert r2.json()["blockchain_anchor"] is None

    def test_full_package_anchor_on_chain_true_calls_registry(self, client):
        mock_registry = AsyncMock()
        mock_registry.anchor_receipt = AsyncMock(return_value="0x" + "c" * 64)
        mock_registry.contract_address = "0x" + "3" * 40
        with patch("api.routes.blockchain.get_receipt_registry", return_value=mock_registry):
            r = client.post("/api/v1/compliance/article9/full-package", json={
                "system_id": "fp-anchor-001", "domain": "finance", "qubits": 512,
                "anchor_on_chain": True,
            })
        assert r.status_code == 200
        anchor = r.json()["blockchain_anchor"]
        assert anchor is not None
        assert anchor["tx_hash"] == "0x" + "c" * 64

    def test_full_package_anchor_skipped_when_not_compliant(self, client):
        """A non-compliant run produces no certificate/evidence_package at
        all (same recipe as TestFullPackageEndpoint::
        test_non_compliant_system_omits_certificate_but_returns_gap_
        analysis) -- anchor_on_chain must not attempt to anchor a receipt
        that was never computed."""
        r = client.post("/api/v1/compliance/article9/full-package", json={
            "system_id": "fp-anchor-noncompliant-001", "domain": "finance",
            "qubits": 1, "has_logging": False, "has_human_oversight": False,
            "energy_kwh": 10.0, "anchor_on_chain": True,
        })
        assert r.status_code == 200
        assert r.json()["compliant"] is False
        assert r.json()["blockchain_anchor"] is None

    def test_gap_analysis_unknown_assessment_returns_404(self, client):
        r = client.get("/api/v1/compliance/article9/gap-analysis/nonexistent-xyz")
        assert r.status_code == 404

    def test_gap_analysis_covers_all_9_annex_iv_sections(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "gap-001", "domain": "finance", "qubits": 512,
            "has_logging": True, "has_human_oversight": True,
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.get(f"/api/v1/compliance/article9/gap-analysis/{assessment_id}")
        assert r2.status_code == 200
        body = r2.json()
        assert body["system_id"] == "gap-001"
        assert "Annex IV" in body["annexReference"]
        assert "Article 11(1)" in body["annexReference"]
        sections = body["sections"]
        assert len(sections) == 9
        assert [s["section"] for s in sections] == [str(i) for i in range(1, 10)]
        for s in sections:
            assert s["status"] in ("covered", "partial", "requires_manufacturer_input")
            assert s["evidence"]
        # section 8 (EU declaration of conformity) can never be "covered" by
        # a platform alone -- issuing it is a legal act by the manufacturer.
        section_8 = next(s for s in sections if s["section"] == "8")
        assert section_8["status"] == "requires_manufacturer_input"
        total = body["summary"]["total"]
        assert total == 9
        assert (body["summary"]["covered"] + body["summary"]["partial"]
                + body["summary"]["requires_manufacturer_input"]) == total

    def test_gap_analysis_pharma_domain_covers_section_3(self, client):
        """Pharma's honest ADMET methodology_notes/known_limitations disclosure
        is real evidence for Annex IV §3 (monitoring/foreseeable outcomes) --
        confirm the domain-specific branch actually fires."""
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "gap-pharma-001", "domain": "pharma", "qubits": 512,
            "has_logging": True, "has_human_oversight": True,
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.get(f"/api/v1/compliance/article9/gap-analysis/{assessment_id}")
        section_3 = next(s for s in r2.json()["sections"] if s["section"] == "3")
        assert section_3["status"] == "covered"
        assert "LAT1" in section_3["evidence"]

    def test_declaration_template_off_by_default(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "decl-default-001", "domain": "finance", "qubits": 512,
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "decl-default-001", "assessment_id": assessment_id,
        })
        assert r2.json()["declaration_template"] is None

    def test_declaration_template_has_8_annex_v_items(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "decl-001", "domain": "pharma", "qubits": 512,
            "has_logging": True, "has_human_oversight": True,
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "decl-001", "assessment_id": assessment_id,
            "include_declaration_template": True,
        })
        assert r2.status_code == 200
        tpl = r2.json()["declaration_template"]
        assert tpl is not None
        assert "Annex V" in tpl["annexReference"]
        assert "Annex VI" in tpl["conformityAssessmentRoute"]
        items = tpl["items"]
        assert len(items) == 8
        # Real, derivable fields must be filled in, not blank.
        assert items["1_systemIdentification"]["value"] == "decl-001 (domain: pharma)"
        assert items["2_providerDetails"]["value"]
        assert "Compliant" in items["4_complianceConfirmation"]["value"]
        assert items["6_standardsReference"]["value"] == r2.json()["compliance_standards"]
        # Fields only a legal person can supply must stay honestly blank.
        assert items["3_responsibilityStatement"]["value"] is None
        assert items["5_dataProtectionCompliance"]["value"] is None
        assert items["8_signatureBlock"]["value"] is None
        for key in ("3_responsibilityStatement", "5_dataProtectionCompliance", "8_signatureBlock"):
            assert "requires_manufacturer_input" in items[key]["source"]

    def test_certify_system_id_mismatch_rejected(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "real-system",
            "domain": "finance",
        })
        assessment_id = r1.json()["assessment_id"]

        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "wrong-system",
            "assessment_id": assessment_id,
        })
        assert r2.status_code == 422

    def test_certify_unknown_assessment_returns_404(self, client):
        r = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "any",
            "assessment_id": "nonexistent-xyz",
        })
        assert r.status_code == 404

    def test_certificate_has_energy_disclosure(self, client):
        r1 = client.post("/api/v1/compliance/article9/assess", json={
            "system_id": "energy-cert-001",
            "domain": "pharma",
        })
        aid = r1.json()["assessment_id"]
        r2 = client.post("/api/v1/compliance/article9/certify", json={
            "system_id": "energy-cert-001",
            "assessment_id": aid,
        })
        cert = r2.json()
        assert cert["co2_kg"] >= 0.0
        assert cert["energy_kwh"] >= 0.0

    def test_all_domains_can_be_assessed(self, client):
        from api.utils.eu_ai_act import AISystemDomain
        for domain in AISystemDomain:
            r = client.post("/api/v1/compliance/article9/assess", json={
                "system_id": f"domain-test-{domain.value}",
                "domain": domain.value,
            })
            assert r.status_code == 200, f"Domain {domain.value} failed: {r.text}"


class TestPipelineDriftScanEndpoint:
    """POST /compliance/pipeline-drift/scan -- client-facing generalization
    of core/integration_contract_sentinel.py's field-drift probe (2026-08-22
    roadmap item, K-55/K-56/K-59/K-65's bug class)."""

    def test_clean_source_reports_clean(self, client):
        r = client.post("/api/v1/compliance/pipeline-drift/scan", json={
            "source_code": 'score = hit.get("candidate_score", 0.0)\n',
            "filename": "my_pipeline.py",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "clean"
        assert body["unknown_fields"] == []
        assert "candidate_score" in body["matched_fields"]
        assert "not a certification" in body["disclaimer"]

    def test_drifted_source_reports_issues(self, client):
        r = client.post("/api/v1/compliance/pipeline-drift/scan", json={
            "source_code": 'score = hit.get("score", 0.0)\n',
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "issues_found"
        assert body["unknown_fields"][0]["field_name"] == "score"
        assert "candidate_score" not in [f for f in body["field_lookups_found"]]

    def test_custom_variable_names_respected(self, client):
        r = client.post("/api/v1/compliance/pipeline-drift/scan", json={
            "source_code": 'x = compound.get("score", 0.0)\n',
            "hit_variable_names": ["compound"],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "issues_found"
        assert body["unknown_fields"][0]["field_name"] == "score"

    def test_default_variable_names_miss_custom_name(self, client):
        """Deliberately narrow by design -- must not silently catch a
        variable name it wasn't told about."""
        r = client.post("/api/v1/compliance/pipeline-drift/scan", json={
            "source_code": 'x = compound.get("score", 0.0)\n',
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "clean"
        assert body["field_lookups_found"] == []

    def test_invalid_variable_name_rejected(self, client):
        r = client.post("/api/v1/compliance/pipeline-drift/scan", json={
            "source_code": "x = 1",
            "hit_variable_names": ["hit)(evil"],
        })
        assert r.status_code == 422

    def test_empty_source_rejected(self, client):
        r = client.post("/api/v1/compliance/pipeline-drift/scan", json={
            "source_code": "",
        })
        assert r.status_code == 422

    def test_response_names_real_canonical_schema(self, client):
        r = client.post("/api/v1/compliance/pipeline-drift/scan", json={
            "source_code": 'x = hit.get("candidate_score")\n',
        })
        body = r.json()
        assert body["canonical_schema"] == "ScreenHit (api/routes/pharma.py)"
        assert body["canonical_field_count"] > 0


class TestFullPackageEndpoint:
    """POST /compliance/article9/full-package -- Etap 6.1 (docs/roadmaps/
    ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md): a single-call composition
    of /assess + /gap-analysis + /certify's evidence_package and
    declaration_template options. No new compliance logic -- these tests
    check the composition wiring, not the underlying eu_ai_act.py logic
    (already covered by test_assess_finance etc. and TestIssueCertificate)."""

    def test_compliant_system_returns_full_package(self, client):
        r = client.post("/api/v1/compliance/article9/full-package", json={
            "system_id": "full-pkg-compliant-001",
            "domain": "finance",
            "qubits": 512,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["compliant"] is True
        assert body["certification_note"] is None
        assert body["gap_analysis"]["annexReference"].startswith("Annex IV")
        assert body["certificate"]["certificate_id"]
        assert body["evidence_package"]["legalStatus"]["isOfficialCertificate"] is False
        assert body["declaration_template"] is not None

    def test_non_compliant_system_omits_certificate_but_returns_gap_analysis(self, client):
        r = client.post("/api/v1/compliance/article9/full-package", json={
            "system_id": "full-pkg-noncompliant-001",
            "domain": "finance",
            "qubits": 1,
            "has_logging": False,
            "has_human_oversight": False,
            "energy_kwh": 10.0,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["compliant"] is False
        assert body["certificate"] is None
        assert body["evidence_package"] is None
        assert body["declaration_template"] is None
        assert "not yet compliant" in body["certification_note"]
        # The whole point of this endpoint: the gap analysis is still real
        # and useful even when certification isn't possible yet.
        assert body["gap_analysis"]["annexReference"].startswith("Annex IV")
        assert len(body["gap_analysis"]["sections"]) > 0

    def test_same_assessment_id_reachable_via_report_endpoint(self, client):
        """The assessment created inside full-package must be cached the
        same way /assess does it -- GET /report/{id} must work for it too,
        proving _run_assessment() wasn't silently duplicated/diverged."""
        r1 = client.post("/api/v1/compliance/article9/full-package", json={
            "system_id": "full-pkg-report-001",
            "domain": "logistics",
        })
        assessment_id = r1.json()["assessment_id"]
        r2 = client.get(f"/api/v1/compliance/article9/report/{assessment_id}")
        assert r2.status_code == 200
        assert r2.json()["system_id"] == "full-pkg-report-001"

    def test_include_ai_components_flag_forwarded_to_evidence_package(self, client):
        r = client.post("/api/v1/compliance/article9/full-package", json={
            "system_id": "full-pkg-ai-components-001",
            "domain": "pharma",
            "qubits": 512,
            "include_ai_components": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["compliant"] is True
        assert "aiComponents" in body["evidence_package"]


class TestDataProvenanceCheckEndpoint:
    """POST /compliance/data-provenance/check -- Etap 6.2."""

    def test_empty_request_flags_all_ten_items(self, client):
        r = client.post("/api/v1/compliance/data-provenance/check", json={
            "dataset_id": "endpoint-ds-001",
            "domain": "pharma",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["articleReference"].startswith("Article 10")
        assert body["summary"]["total"] == 10
        assert body["summary"].get("not_documented", 0) == 8
        assert body["summary"].get("not_attested", 0) == 2

    def test_filled_request_marks_items_documented(self, client):
        r = client.post("/api/v1/compliance/data-provenance/check", json={
            "dataset_id": "endpoint-ds-002",
            "domain": "pharma",
            "design_choices": "Selected Tox21 subset limited to hepatotoxicity endpoints",
            "collection_origin_and_purpose": "NCATS Tox21 public repository, research use",
            "quality_attestation": True,
            "context_characteristics": False,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["summary"]["documented"] == 2
        assert body["summary"]["attested"] == 1
        assert body["summary"]["attested_false"] == 1

    def test_invalid_domain_rejected(self, client):
        r = client.post("/api/v1/compliance/data-provenance/check", json={
            "dataset_id": "endpoint-ds-003",
            "domain": "not_a_real_domain",
        })
        assert r.status_code == 422

    def test_response_names_real_article10_points(self, client):
        r = client.post("/api/v1/compliance/data-provenance/check", json={
            "dataset_id": "endpoint-ds-004",
            "domain": "finance",
        })
        body = r.json()
        points = [i["point"] for i in body["items"]]
        assert "10(2)(f)" in points  # bias examination
        assert "10(3)" in points     # quality attestation


class TestHumanOversightCheckEndpoint:
    """POST /compliance/human-oversight/check -- Etap 6.3."""

    def test_empty_request_biometric_not_applicable_by_default(self, client):
        r = client.post("/api/v1/compliance/human-oversight/check", json={
            "system_id": "endpoint-sys-001",
            "domain": "pharma",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["articleReference"].startswith("Article 14")
        assert body["summary"]["total"] == 6
        assert body["summary"]["not_documented"] == 5
        assert body["summary"]["not_applicable"] == 1

    def test_filled_request_marks_items_documented(self, client):
        r = client.post("/api/v1/compliance/human-oversight/check", json={
            "system_id": "endpoint-sys-002",
            "domain": "pharma",
            "monitoring_and_anomaly_detection": "Automated alerting on prediction-confidence drops below threshold",
            "stop_mechanism": "Emergency halt button in ops dashboard, logged with operator ID",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["summary"]["documented"] == 2

    def test_biometric_flag_true_requires_documentation(self, client):
        r = client.post("/api/v1/compliance/human-oversight/check", json={
            "system_id": "endpoint-sys-003",
            "domain": "government",
            "involves_biometric_identification": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["involvesBiometricIdentification"] is True
        biometric_item = [i for i in body["items"] if i["point"] == "14(5)"][0]
        assert biometric_item["status"] == "not_documented"

    def test_invalid_domain_rejected(self, client):
        r = client.post("/api/v1/compliance/human-oversight/check", json={
            "system_id": "endpoint-sys-004",
            "domain": "not_a_real_domain",
        })
        assert r.status_code == 422

    def test_response_names_real_article14_points(self, client):
        r = client.post("/api/v1/compliance/human-oversight/check", json={
            "system_id": "endpoint-sys-005",
            "domain": "finance",
        })
        body = r.json()
        points = [i["point"] for i in body["items"]]
        assert "14(4)(e)" in points  # stop mechanism
        assert "14(5)" in points     # biometric two-person verification


class TestDataBiasCheckEndpoint:
    """POST /compliance/data-bias/check -- Etap 6.4."""

    def test_identical_scaffolds_report_full_concentration(self, client):
        r = client.post("/api/v1/compliance/data-bias/check", json={
            "dataset_id": "endpoint-bias-001",
            "smiles": [
                "CC(=O)Oc1ccccc1C(=O)O",
                "CC(=O)Oc1ccccc1C(=O)OC",
                "CCc1ccccc1C(=O)O",
                "CC(=O)Oc1ccccc1",
            ],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["n_valid"] == 4
        assert body["scaffold_analysis"]["n_unique_scaffolds"] == 1
        assert body["scaffold_analysis"]["largest_scaffold_group_fraction_pct"] == 100.0
        assert "Article 10(2)(f)" in body["article_reference"]
        assert "does NOT" in body["legal_note"] or "CANNOT" in body["legal_note"]

    def test_invalid_smiles_reported_separately(self, client):
        r = client.post("/api/v1/compliance/data-bias/check", json={
            "dataset_id": "endpoint-bias-002",
            "smiles": ["c1ccccc1", "not_a_real_molecule_xyz"],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["n_valid"] == 1
        assert body["n_invalid"] == 1
        assert "not_a_real_molecule_xyz" in body["invalid_smiles"]

    def test_small_batch_reports_insufficient_data_for_anomaly_detection(self, client):
        r = client.post("/api/v1/compliance/data-bias/check", json={
            "dataset_id": "endpoint-bias-003",
            "smiles": ["CCO", "CCC"],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["anomaly_detection"]["status"] == "insufficient_data"

    def test_empty_smiles_list_rejected(self, client):
        r = client.post("/api/v1/compliance/data-bias/check", json={
            "dataset_id": "endpoint-bias-004",
            "smiles": [],
        })
        assert r.status_code == 422


class TestUncertaintyQuantificationCheckEndpoint:
    """POST /compliance/uncertainty-quantification/check -- Etap 6.5."""

    def test_valid_model_and_smiles_returns_full_structure(self, client):
        r = client.post("/api/v1/compliance/uncertainty-quantification/check", json={
            "smiles": "CN1CCC[C@H]1c1cccnc1",
            "model": "bbb",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["model_available"] is True
        assert 0.0 <= body["point_estimate"] <= 1.0
        assert 0.0 <= body["tree_vote_agreement_pct"] <= 100.0
        assert body["confidence_band"] in ("high", "medium", "low")
        assert body["n_trees"] == 300
        assert "Article 15" in body["article_reference"]
        assert "CANNOT" in body["methodology_note"]

    def test_all_four_models_accepted(self, client):
        for model_name in ("bbb", "pgp", "herg", "dili"):
            r = client.post("/api/v1/compliance/uncertainty-quantification/check", json={
                "smiles": "CC(=O)Oc1ccccc1C(=O)O",
                "model": model_name,
            })
            assert r.status_code == 200
            assert r.json()["model"] == model_name

    def test_unknown_model_rejected(self, client):
        r = client.post("/api/v1/compliance/uncertainty-quantification/check", json={
            "smiles": "CCO",
            "model": "not_a_real_model",
        })
        assert r.status_code == 422

    def test_invalid_smiles_returns_honest_error(self, client):
        r = client.post("/api/v1/compliance/uncertainty-quantification/check", json={
            "smiles": "not_a_real_smiles_string",
            "model": "bbb",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["model_available"] is True
        assert body["point_estimate"] is None
        assert body["error"]


class TestAuditTrailCheckEndpoint:
    """POST /compliance/audit-trail/check -- Etap 6.6."""

    def test_well_formed_record_finds_all_markers(self, client):
        r = client.post("/api/v1/compliance/audit-trail/check", json={
            "sample_records": [
                {
                    "user_id": "u-1",
                    "timestamp": "2026-08-22T10:00:00Z",
                    "action": "modify",
                    "old_value": "draft",
                    "new_value": "final",
                },
            ],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["markers"]["attributable"]["found"] is True
        assert body["markers"]["contemporaneous_timestamp"]["found"] is True
        assert body["markers"]["action_recorded"]["found"] is True
        assert body["markers"]["append_only_signal"]["found"] is True
        assert "11.10(e)" in body["regulation_reference"]
        assert "CANNOT" in body["legal_note"]

    def test_bare_record_reports_missing_markers(self, client):
        r = client.post("/api/v1/compliance/audit-trail/check", json={
            "sample_records": [{"msg": "something happened"}],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["markers"]["attributable"]["found"] is False
        assert body["markers"]["append_only_signal"]["found"] is False

    def test_inconsistent_schema_flagged(self, client):
        r = client.post("/api/v1/compliance/audit-trail/check", json={
            "sample_records": [
                {"user_id": "u1", "timestamp": "t1", "action": "create"},
                {"user_id": "u2", "timestamp": "t2"},
            ],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["schema_consistent"] is False
        assert body["inconsistent_record_indices"] == [1]

    def test_empty_sample_records_rejected(self, client):
        r = client.post("/api/v1/compliance/audit-trail/check", json={
            "sample_records": [],
        })
        assert r.status_code == 422


class TestGenomicSanitizerCheckEndpoint:
    """POST /compliance/genomic-sanitizer/check -- Etap 6.7."""

    def test_text_with_email_and_mrn_flagged(self, client):
        r = client.post("/api/v1/compliance/genomic-sanitizer/check", json={
            "text": ">seq1 contact=researcher@university.edu MRN: A1234567",
        })
        assert r.status_code == 200
        body = r.json()
        names = [f["pattern_name"] for f in body["findings"]]
        assert "email_address" in names
        assert "labeled_medical_record_number" in names
        assert "Article 9" in body["regulation_reference"]
        assert "NOT A DE-IDENTIFICATION GUARANTEE" in body["legal_note"]

    def test_clean_fasta_finds_nothing(self, client):
        r = client.post("/api/v1/compliance/genomic-sanitizer/check", json={
            "text": ">NC_000001.11 Homo sapiens chromosome 1, GRCh38\nACGTACGT",
        })
        assert r.status_code == 200
        body = r.json()
        assert body["findings"] == []
        assert body["total_matches"] == 0

    def test_too_long_text_rejected(self, client):
        r = client.post("/api/v1/compliance/genomic-sanitizer/check", json={
            "text": "a" * 20_001,
        })
        assert r.status_code in (422,)

    def test_empty_text_rejected(self, client):
        r = client.post("/api/v1/compliance/genomic-sanitizer/check", json={
            "text": "",
        })
        assert r.status_code == 422


class TestRepresentationRobustnessCheckEndpoint:
    """POST /compliance/representation-robustness/check -- Etap 6.8."""

    def test_nicotine_bbb_zero_spread(self, client):
        r = client.post("/api/v1/compliance/representation-robustness/check", json={
            "smiles": "CN1CCC[C@H]1c1cccnc1",
            "model": "bbb",
            "n_variants": 10,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["smiles_valid"] is True
        assert body["spread"] == 0.0
        assert body["all_predictions_identical"] is True
        assert "NOT an adversarial attack test" in body["methodology_note"] \
            or "NOT" in body["methodology_note"]
        assert "Article 15" in body["article_reference"]

    def test_unknown_model_rejected(self, client):
        r = client.post("/api/v1/compliance/representation-robustness/check", json={
            "smiles": "CCO",
            "model": "not_a_real_model",
            "n_variants": 5,
        })
        assert r.status_code == 422

    def test_invalid_smiles_returns_honest_error(self, client):
        r = client.post("/api/v1/compliance/representation-robustness/check", json={
            "smiles": "not_a_real_smiles_string",
            "model": "bbb",
            "n_variants": 5,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["smiles_valid"] is False
        assert body["error"]

    def test_n_variants_out_of_range_rejected(self, client):
        r = client.post("/api/v1/compliance/representation-robustness/check", json={
            "smiles": "CCO",
            "model": "bbb",
            "n_variants": 999,
        })
        assert r.status_code == 422


class TestFeatureAttributionCheckEndpoint:
    """POST /compliance/feature-attribution/check -- Etap 6.9."""

    def test_nicotine_bbb_returns_ranked_highlights(self, client):
        r = client.post("/api/v1/compliance/feature-attribution/check", json={
            "smiles": "CN1CCC[C@H]1c1cccnc1",
            "model": "bbb",
            "top_k": 5,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["smiles_valid"] is True
        assert len(body["highlights"]) > 0
        assert len(body["highlights"]) <= 5
        assert body["descriptor_names_not_atom_mappable"] == [
            "MolWt", "MolLogP", "NumHBD", "NumHBA", "TPSA",
            "NumRotatableBonds", "NumRings", "NumAromaticRings",
        ]
        assert "NOT SHAP" in body["methodology_note"]

    def test_pgp_has_zero_descriptor_residual(self, client):
        r = client.post("/api/v1/compliance/feature-attribution/check", json={
            "smiles": "CC(=O)Oc1ccccc1C(=O)O",
            "model": "pgp",
            "top_k": 5,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["descriptor_importance_residual_pct"] == 0.0
        assert body["descriptor_names_not_atom_mappable"] == []

    def test_unknown_model_rejected(self, client):
        r = client.post("/api/v1/compliance/feature-attribution/check", json={
            "smiles": "CCO",
            "model": "not_a_real_model",
            "top_k": 5,
        })
        assert r.status_code == 422

    def test_invalid_smiles_returns_honest_error(self, client):
        r = client.post("/api/v1/compliance/feature-attribution/check", json={
            "smiles": "not_a_real_smiles_string",
            "model": "bbb",
            "top_k": 5,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["smiles_valid"] is False
        assert body["error"]


class TestEngineConsensusCheckEndpoint:
    """POST /compliance/engine-consensus/check -- K-80."""

    def test_small_n_qubits_all_engines_consensus(self, client):
        r = client.post("/api/v1/compliance/engine-consensus/check", json={
            "n_qubits": 53,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["passed"] is True
        assert body["global_max_divergence"] == 0.0
        assert body["tolerance"] == 1e-12
        assert body["engines_available"] == {"python": True, "wasm": True, "rust": True}
        assert len(body["per_epsilon_results"]) == 3
        assert "Article 15" in body["article_reference"]

    def test_mantissa_horizon_n_qubits_still_consensus(self, client):
        r = client.post("/api/v1/compliance/engine-consensus/check", json={
            "n_qubits": 5000,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["passed"] is True

    def test_zero_n_qubits_rejected(self, client):
        r = client.post("/api/v1/compliance/engine-consensus/check", json={
            "n_qubits": 0,
        })
        assert r.status_code == 422

    def test_over_max_n_qubits_rejected(self, client):
        r = client.post("/api/v1/compliance/engine-consensus/check", json={
            "n_qubits": 5_000_000_001,
        })
        assert r.status_code == 422
