# -*- coding: utf-8 -*-
"""
Tests for INT-02: Synergy Certificate Storage

Verifies:
- SynergyCertificate model creation
- Repository methods (insert, get, list)
- Integration with synergy.py endpoints
- Alembic migration

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")


# ── Sample certificate data ──────────────────────────────────────────────

_SAMPLE_CERT = {
    "certificate_id": "test-cert-001",
    "issued_at": "2026-04-26T12:00:00Z",
    "issuer": "A.B.S.O.L.U.T.E. × holomisha RealityForge Ω-7 MAXIMA",
    "pipeline": "ABSOLUTE_O(1)_SEARCH → HOLOMISHA_O(√N)_VERIFY",
    "task_type": "nlp",
    "compliance_standards": [
        "EU_AI_ACT_2026_ART_13_TRANSPARENCY",
        "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT",
    ],
    "formal_verification": {
        "verdict": "VERIFIED",
        "certainty": 0.975,
        "complexity": "O(√N)",
        "agent": "holomisha_verify_amplitude (direct)",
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


# ── SynergyCertificate Model ─────────────────────────────────────────────

class TestSynergyCertificateModel:
    def test_model_exists(self):
        from api.db.models import SynergyCertificate
        assert SynergyCertificate.__tablename__ == "synergy_certificates"

    def test_model_has_required_columns(self):
        from api.db.models import SynergyCertificate
        columns = [c.name for c in SynergyCertificate.__table__.columns]

        required = [
            "id", "certificate_id", "job_id", "user_id",
            "license_key", "task_type", "pipeline", "endpoint",
            "search_result", "verification_result", "certificate_data",
            "immutable_hash", "created_at",
        ]

        for col in required:
            assert col in columns, f"Missing column: {col}"

    def test_model_has_indexes(self):
        from api.db.models import SynergyCertificate
        indexes = [idx.name for idx in SynergyCertificate.__table__.indexes]

        expected_indexes = [
            "idx_synergy_cert_cert_id",
            "idx_synergy_cert_job_id",
            "idx_synergy_cert_user_id",
            "idx_synergy_cert_created_at",
            "idx_synergy_cert_hash",
        ]

        for idx in expected_indexes:
            assert idx in indexes, f"Missing index: {idx}"


# ── Repository Methods ───────────────────────────────────────────────────

class TestCertificateRepository:
    @pytest.mark.asyncio
    async def test_insert_certificate_success(self):
        from api.db.async_repo import AsyncComputeRepository

        repo = AsyncComputeRepository()

        # Mock session
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        with patch.object(repo, '_get_factory') as mock_factory:
            mock_factory.return_value.return_value.__aenter__ = AsyncMock(
                return_value=mock_session
            )
            mock_factory.return_value.return_value.__aexit__ = AsyncMock(
                return_value=False
            )

            result = await repo.insert_certificate(
                certificate_id="550e8400-e29b-41d4-a716-446655440000",
                job_id="test-job-001",
                certificate_data=_SAMPLE_CERT,
                user_id="test-user@example.com",
                task_type="nlp",
                pipeline="ABSOLUTE_O(1)_SEARCH → HOLOMISHA_O(√N)_VERIFY",
                endpoint="certified-nas",
                search_result={"architecture_summary": {}},
                verification_result={"verdict": "VERIFIED"},
                immutable_hash="a" * 64,
            )

            assert result is True
            mock_session.add.assert_called_once()
            mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_insert_certificate_integrity_error(self):
        from api.db.async_repo import AsyncComputeRepository
        from sqlalchemy.exc import IntegrityError

        repo = AsyncComputeRepository()

        # Mock session that raises IntegrityError
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        exc = IntegrityError("", [], Exception())
        mock_commit = AsyncMock(side_effect=exc)
        mock_session.commit = mock_commit

        with patch.object(repo, '_get_factory') as mock_factory:
            mock_factory.return_value.return_value.__aenter__ = AsyncMock(
                return_value=mock_session
            )
            mock_factory.return_value.return_value.__aexit__ = AsyncMock(
                return_value=False
            )

            result = await repo.insert_certificate(
                certificate_id="550e8400-e29b-41d4-a716-446655440001",
                job_id="test-job-001",
                certificate_data=_SAMPLE_CERT,
            )

            assert result is False


# ── Synergy Integration ──────────────────────────────────────────────────

class TestSynergyCertificatePersistence:
    @pytest.mark.asyncio
    async def test_persist_certificate_calls_repository(self):
        from api.routes.synergy import _persist_certificate_stub

        # Mock AsyncComputeRepository
        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.insert_certificate = AsyncMock(return_value=True)
            mock_repo_cls.return_value = mock_repo

            result = await _persist_certificate_stub(
                certificate=_SAMPLE_CERT,
                job_id="test-job-001",
                user_id="test-user@example.com",
            )

            assert result == "test-cert-001"
            mock_repo.insert_certificate.assert_called_once()

    @pytest.mark.asyncio
    async def test_persist_certificate_handles_failure(self):
        from api.routes.synergy import _persist_certificate_stub

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.insert_certificate = AsyncMock(return_value=False)
            mock_repo_cls.return_value = mock_repo

            result = await _persist_certificate_stub(
                certificate=_SAMPLE_CERT,
                job_id="test-job-001",
            )

            assert result is None


# ── API Endpoints ────────────────────────────────────────────────────────

class TestCertificateEndpoints:
    @pytest.mark.asyncio
    async def test_get_certificate_success(self):
        from api.routes.synergy import get_certificate

        mock_cert = {
            "id": "test-uuid",
            "certificate_id": "test-cert-001",
            "job_id": "test-job-001",
            "certificate_data": _SAMPLE_CERT,
        }

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(return_value=mock_cert)
            mock_repo_cls.return_value = mock_repo

            result = await get_certificate("test-cert-001")

            assert result.status == "found"
            assert result.certificate == mock_cert

    @pytest.mark.asyncio
    async def test_get_certificate_not_found(self):
        from api.routes.synergy import get_certificate
        from fastapi import HTTPException

        mock_path = "api.db.async_repo.AsyncComputeRepository"
        with patch(mock_path) as mock_repo_cls:
            mock_repo = AsyncMock()
            mock_repo.get_certificate = AsyncMock(return_value=None)
            mock_repo_cls.return_value = mock_repo

            with pytest.raises(HTTPException) as exc_info:
                await get_certificate("nonexistent-cert")

            assert exc_info.value.status_code == 404
            assert "not found" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_validate_certificate_valid(self):
        from api.routes.synergy import validate_certificate
        import hashlib

        cert_id = "test-cert-001"
        certainty = 0.975
        est_params = 7000000000

        expected_hash = hashlib.sha256(
            f"{cert_id}:{certainty}:{est_params}".encode()
        ).hexdigest()

        body = {
            "certificate_data": {
                "certificate_id": cert_id,
                "formal_verification": {"certainty": certainty},
                "architecture_summary": {"est_params": est_params},
                "immutable_hash": expected_hash,
            }
        }

        result = await validate_certificate(body)

        assert result["valid"] is True
        assert result["certificate_id"] == cert_id

    @pytest.mark.asyncio
    async def test_validate_certificate_tampered(self):
        from api.routes.synergy import validate_certificate

        body = {
            "certificate_data": {
                "certificate_id": "test-cert-001",
                "formal_verification": {"certainty": 0.975},
                "architecture_summary": {"est_params": 7000000000},
                "immutable_hash": "invalid-hash",  # Tampered
            }
        }

        result = await validate_certificate(body)

        assert result["valid"] is False
