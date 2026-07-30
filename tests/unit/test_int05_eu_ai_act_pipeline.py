# -*- coding: utf-8 -*-
"""
Tests for INT-05: EU AI Act Certification Pipeline

Verifies:
- Certificate export with cryptographic signature
- Full certificate validation (hash + signature)
- Compliance attestation generation
- Compliance summary aggregation
- Repository methods for INT-05

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

os.environ.setdefault("TEST_MODE", "true")


# ── Sample certificate data ──────────────────────────────────────────────

_SAMPLE_CERTIFICATE = {
    "certificate_id": "550e8400-e29b-41d4-a716-446655440000",
    "issued_at": "2026-04-26T12:00:00Z",
    "issuer": "A.B.S.O.L.U.T.E. × holomisha RealityForge Ω-7 MAXIMA",
    "pipeline": "ABSOLUTE_O(1)_SEARCH → HOLOMISHA_O(√N)_VERIFY",
    "task_type": "nlp",
    "compliance_standards": [
        "EU_AI_ACT_2026_ART_13_TRANSPARENCY",
        "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT",
        "FIPS_203_KYBER",
        "FIPS_204_DILITHIUM",
    ],
    "formal_verification": {
        "verdict": "VERIFIED",
        "certainty": 0.975,
        "complexity": "O(√N)",
        "agent": "holomisha_verify_amplitude",
    },
    "energy_disclosure": {
        "absolute_energy_kwh": 2.6e-8,
        "classical_energy_mwh": 100.0,
        "displacement_factor": 3846153.0,
        "co2_saved_tonnes": 40.0,
    },
    "architecture_summary": {
        "n_layers": 32,
        "hidden_dim": 4096,
        "n_heads": 32,
        "est_params": 7000000000,
    },
    "immutable_hash": "a" * 64,
}


# ── Certificate Signature Computation ────────────────────────────────────

class TestCertificateSignature:
    def test_compute_signature_deterministic(self):
        from api.routes.synergy import _compute_certificate_signature

        sig1 = _compute_certificate_signature(_SAMPLE_CERTIFICATE)
        sig2 = _compute_certificate_signature(_SAMPLE_CERTIFICATE)

        assert sig1 == sig2
        assert len(sig1) == 64  # SHA-256 hex length

    def test_compute_signature_changes_with_data(self):
        from api.routes.synergy import _compute_certificate_signature

        cert1 = _SAMPLE_CERTIFICATE.copy()
        cert2 = _SAMPLE_CERTIFICATE.copy()
        cert2["formal_verification"] = cert2["formal_verification"].copy()
        cert2["formal_verification"]["certainty"] = 0.999

        sig1 = _compute_certificate_signature(cert1)
        sig2 = _compute_certificate_signature(cert2)

        assert sig1 != sig2


# ── Certificate Export Endpoint ──────────────────────────────────────────

class TestCertificateExport:
    @pytest.mark.asyncio
    async def test_export_certificate_success(self):
        from api.routes.synergy import export_certificate

        # Create mock request with authenticated user
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = "test-user-123"
        mock_request.state.license = {}

        mock_cert_record = {
            "id": "test-uuid",
            "certificate_id": "550e8400-e29b-41d4-a716-446655440000",
            "certificate_data": _SAMPLE_CERTIFICATE,
        }

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(
                return_value=mock_cert_record
            )
            mock_repo_cls.return_value = mock_repo

            result = await export_certificate(
                request=mock_request,
                certificate_id="550e8400-e29b-41d4-a716-446655440000",
                format="json",
            )

            assert result.status == "exported"
            assert result.signature is not None
            assert len(result.signature) == 64
            assert result.export_format == "json"
            assert "cryptographic_signature" in result.certificate
            # Verify original certificate_data was not mutated
            assert "cryptographic_signature" not in _SAMPLE_CERTIFICATE

    @pytest.mark.asyncio
    async def test_export_certificate_not_found(self):
        from api.routes.synergy import export_certificate
        from fastapi import HTTPException

        # Create mock request with authenticated user
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = "test-user-123"
        mock_request.state.license = {}

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(return_value=None)
            mock_repo_cls.return_value = mock_repo

            with pytest.raises(HTTPException) as exc_info:
                await export_certificate(
                    request=mock_request,
                    certificate_id="nonexistent",
                )

            assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_export_certificate_unauthenticated(self):
        from api.routes.synergy import export_certificate
        from fastapi import HTTPException

        # Create mock request WITHOUT authentication
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = None
        mock_request.state.license = {}

        with pytest.raises(HTTPException) as exc_info:
            await export_certificate(
                request=mock_request,
                certificate_id="some-id",
            )

        assert exc_info.value.status_code == 401


# ── Full Certificate Validation Endpoint ─────────────────────────────────

class TestFullCertificateValidation:
    @pytest.mark.asyncio
    async def test_validate_certificate_valid(self):
        from api.routes.synergy import validate_certificate_full
        from api.routes.synergy import _compute_certificate_hash

        # Compute hash using the new complete certificate hash function
        expected_hash = _compute_certificate_hash(_SAMPLE_CERTIFICATE)

        mock_cert_record = {
            "id": "test-uuid",
            "certificate_id": _SAMPLE_CERTIFICATE["certificate_id"],
            "immutable_hash": expected_hash,
            "certificate_data": _SAMPLE_CERTIFICATE,
        }

        # Create mock request with authenticated user
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = "test-user-123"
        mock_request.state.license = {}

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(
                return_value=mock_cert_record
            )
            mock_repo_cls.return_value = mock_repo

            result = await validate_certificate_full(
                request=mock_request,
                certificate_id=_SAMPLE_CERTIFICATE["certificate_id"],
            )

            assert result.valid is True
            assert result.verdict == "VERIFIED"
            assert result.certainty == 0.975
            assert len(result.compliance_standards) == 4

    @pytest.mark.asyncio
    async def test_validate_certificate_not_found(self):
        from api.routes.synergy import validate_certificate_full

        # Create mock request with authenticated user
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = "test-user-123"
        mock_request.state.license = {}

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(return_value=None)
            mock_repo_cls.return_value = mock_repo

            result = await validate_certificate_full(
                request=mock_request,
                certificate_id="nonexistent",
            )

            assert result.valid is False
            assert result.verdict == "NOT_FOUND"

    @pytest.mark.asyncio
    async def test_validate_certificate_tampered_hash(self):
        from api.routes.synergy import validate_certificate_full

        # Create mock request with authenticated user
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = "test-user-123"
        mock_request.state.license = {}

        mock_cert_record = {
            "id": "test-uuid",
            "certificate_id": "550e8400-e29b-41d4-a716-446655440000",
            "immutable_hash": "tampered-hash",
            "certificate_data": _SAMPLE_CERTIFICATE,
        }

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(
                return_value=mock_cert_record
            )
            mock_repo_cls.return_value = mock_repo

            result = await validate_certificate_full(
                request=mock_request,
                certificate_id="550e8400-e29b-41d4-a716-446655440000",
            )

            assert result.valid is False
            assert result.stored_hash == "tampered-hash"
            assert result.stored_hash != result.recomputed_hash

    @pytest.mark.asyncio
    async def test_validate_certificate_unauthenticated(self):
        from api.routes.synergy import validate_certificate_full
        from fastapi import HTTPException

        # Create mock request WITHOUT authentication
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = None
        mock_request.state.license = {}

        with pytest.raises(HTTPException) as exc_info:
            await validate_certificate_full(
                request=mock_request,
                certificate_id="some-id",
            )

        assert exc_info.value.status_code == 401


# ── Certificate Attestation Endpoint ─────────────────────────────────────

class TestCertificateAttestation:
    @pytest.mark.asyncio
    async def test_attestation_generated_successfully(self):
        from api.routes.synergy import get_certificate_attestation

        # Create mock request with authenticated user
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = "test-user-123"
        mock_request.state.license = {}

        mock_cert_record = {
            "id": "test-uuid",
            "certificate_id": "550e8400-e29b-41d4-a716-446655440000",
            "certificate_data": _SAMPLE_CERTIFICATE,
        }

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(
                return_value=mock_cert_record
            )
            mock_repo_cls.return_value = mock_repo

            result = await get_certificate_attestation(
                request=mock_request,
                certificate_id="550e8400-e29b-41d4-a716-446655440000",
            )

            assert result.status == "attestation_generated"
            assert result.certificate_id == _SAMPLE_CERTIFICATE[
                "certificate_id"
            ]
            assert "verification_details" in result.attestation
            assert "energy_efficiency" in result.attestation
            assert "architecture_verified" in result.attestation

    @pytest.mark.asyncio
    async def test_attestation_compliance_summary(self):
        from api.routes.synergy import get_certificate_attestation

        # Create mock request with authenticated user
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = "test-user-123"
        mock_request.state.license = {}

        mock_cert_record = {
            "id": "test-uuid",
            "certificate_id": "550e8400-e29b-41d4-a716-446655440000",
            "certificate_data": _SAMPLE_CERTIFICATE,
        }

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(
                return_value=mock_cert_record
            )
            mock_repo_cls.return_value = mock_repo

            result = await get_certificate_attestation(
                request=mock_request,
                certificate_id="550e8400-e29b-41d4-a716-446655440000",
            )

            summary = result.compliance_summary
            assert summary["total_standards"] == 4
            assert summary["standards_met"] == 4
            assert summary["compliance_percentage"] == 100.0

            # Check each standard is detailed
            assert "EU_AI_ACT_2026_ART_13_TRANSPARENCY" in summary[
                "standards"
            ]
            assert "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT" in summary[
                "standards"
            ]
            assert "FIPS_203_KYBER" in summary["standards"]
            assert "FIPS_204_DILITHIUM" in summary["standards"]

    @pytest.mark.asyncio
    async def test_attestation_not_found(self):
        from api.routes.synergy import get_certificate_attestation
        from fastapi import HTTPException

        # Create mock request with authenticated user
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = "test-user-123"
        mock_request.state.license = {}

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(return_value=None)
            mock_repo_cls.return_value = mock_repo

            with pytest.raises(HTTPException) as exc_info:
                await get_certificate_attestation(
                    request=mock_request,
                    certificate_id="nonexistent",
                )

            assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_attestation_unauthenticated(self):
        from api.routes.synergy import get_certificate_attestation
        from fastapi import HTTPException

        # Create mock request WITHOUT authentication
        mock_request = AsyncMock()
        mock_request.state = AsyncMock()
        mock_request.state.user_id = None
        mock_request.state.license = {}

        with pytest.raises(HTTPException) as exc_info:
            await get_certificate_attestation(
                request=mock_request,
                certificate_id="some-id",
            )

        assert exc_info.value.status_code == 401


# ── Compliance Summary Endpoint ──────────────────────────────────────────

class TestComplianceSummary:
    @pytest.mark.asyncio
    async def test_compliance_summary_success(self):
        from api.routes.synergy import get_compliance_summary

        # Create mock certificates
        mock_certs = [
            {
                "certificate_id": f"cert-{i}",
                "certificate_data": {
                    "formal_verification": {
                        "verdict": "VERIFIED" if i < 8 else "PARTIAL",
                        "certainty": 0.95 + (i * 0.005),
                    },
                    "compliance_standards": [
                        "EU_AI_ACT_2026_ART_13_TRANSPARENCY",
                        "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT",
                    ],
                },
            }
            for i in range(10)
        ]

        mock_request = MagicMock()
        mock_request.state.user_id = "test-user@example.com"
        mock_request.state.license = {}

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.list_user_certificates = AsyncMock(
                return_value=mock_certs
            )
            mock_repo_cls.return_value = mock_repo

            result = await get_compliance_summary(mock_request)

            assert result["status"] == "success"
            assert result["summary"]["total_certificates"] == 10
            assert result["summary"]["verified"] == 8
            assert result["summary"]["partial"] == 2
            assert result["summary"]["verification_rate"] == 80.0

    @pytest.mark.asyncio
    async def test_compliance_summary_unauthenticated(self):
        from api.routes.synergy import get_compliance_summary
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.state.user_id = None
        mock_request.state.license = {}

        with pytest.raises(HTTPException) as exc_info:
            await get_compliance_summary(mock_request)

        assert exc_info.value.status_code == 401


# ── INT-05 Repository Methods ────────────────────────────────────────────

class TestINT05RepositoryMethods:
    @pytest.mark.asyncio
    async def test_validate_certificate_integrity_valid(self):
        from api.db.async_repo import AsyncComputeRepository
        import hashlib

        repo = AsyncComputeRepository()

        cert_id = "550e8400-e29b-41d4-a716-446655440000"
        certainty = 0.975
        est_params = 7000000000

        expected_hash = hashlib.sha256(
            f"{cert_id}:{certainty}:{est_params}".encode()
        ).hexdigest()

        mock_cert = {
            "id": "test-uuid",
            "certificate_id": cert_id,
            "immutable_hash": expected_hash,
            "certificate_data": _SAMPLE_CERTIFICATE,
        }

        with patch.object(repo, 'get_certificate',
                          new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_cert

            result = await repo.validate_certificate_integrity(
                certificate_id=cert_id,
                expected_hash=expected_hash,
            )

            assert result["valid"] is True
            assert result["hash_match"] is True

    @pytest.mark.asyncio
    async def test_validate_certificate_integrity_invalid(self):
        from api.db.async_repo import AsyncComputeRepository

        repo = AsyncComputeRepository()

        mock_cert = {
            "id": "test-uuid",
            "certificate_id": "550e8400-e29b-41d4-a716-446655440000",
            "immutable_hash": "stored-hash",
            "certificate_data": _SAMPLE_CERTIFICATE,
        }

        with patch.object(repo, 'get_certificate',
                          new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_cert

            result = await repo.validate_certificate_integrity(
                certificate_id="550e8400-e29b-41d4-a716-446655440000",
                expected_hash="different-hash",
            )

            assert result["valid"] is False
            assert result["hash_match"] is False

    @pytest.mark.asyncio
    async def test_get_compliance_statistics(self):
        from api.db.async_repo import AsyncComputeRepository
        from unittest.mock import AsyncMock, patch

        repo = AsyncComputeRepository()

        # Create mock certificate objects
        mock_cert = MagicMock()
        mock_cert.certificate_data = _SAMPLE_CERTIFICATE
        mock_cert.created_at = datetime.utcnow()

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_cert]
        mock_session.execute.return_value = mock_result

        with patch.object(repo, '_get_factory') as mock_factory:
            mock_factory.return_value.return_value.__aenter__ = \
                AsyncMock(return_value=mock_session)
            mock_factory.return_value.return_value.__aexit__ = \
                AsyncMock(return_value=False)

            result = await repo.get_compliance_statistics(
                user_id="test-user@example.com",
                days=30,
            )

            assert result["total_certificates"] == 1
            assert result["verified_count"] == 1
            assert result["verification_rate"] == 100.0
