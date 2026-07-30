# -*- coding: utf-8 -*-
"""
Tests for INT-02: synergy_certificates DB schema + holomisha user merge.

Covers:
- _persist_certificate(): user_id / license_key flow-through
- AsyncComputeRepository mock round-trips (insert/get/list)
- GET /synergy/certificates/{id} — found / 404
- GET /synergy/certificates — auth required / user scoped
- POST /synergy/certificates/validate — hash match / mismatch
- holomisha user merge: user_id from JWT state stored in certificate
"""

import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_certificate(task_type="nlp", cert_id="cert-abc-123"):
    return {
        "certificate_id": cert_id,
        "issued_at": "2026-04-27T12:00:00Z",
        "issuer": "A.B.S.O.L.U.T.E. × holomisha RealityForge",
        "pipeline": "ABSOLUTE_O(1)_SEARCH → HOLOMISHA_O(√N)_VERIFY",
        "task_type": task_type,
        "formal_verification": {
            "verdict": "VERIFIED",
            "certainty": 0.9999,
            "complexity": "O(√N)",
            "agent": "holomisha_verify_amplitude",
        },
        "energy_disclosure": {
            "absolute_energy_kwh": 0.0001,
            "classical_energy_mwh": 1.2,
            "displacement_factor": 12000,
            "co2_saved_tonnes": 0.55,
        },
        "architecture_summary": {
            "n_layers": 12,
            "hidden_dim": 768,
            "n_heads": 12,
            "est_params": 110_000_000,
        },
        "immutable_hash": "a" * 64,
        "compliance_standards": [
            "EU_AI_ACT_2026_ART_13_TRANSPARENCY",
            "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT",
        ],
    }


def _mock_request(user_id="user-42", license_key="LIC-001"):
    req = MagicMock()
    req.state = MagicMock()
    req.state.user_id = user_id
    req.state.license = {
        "tier": "professional", "valid": True, "source": "sqlite",
        "user_id": user_id,
    }
    req.headers = {"X-License-Key": license_key}
    return req


# ── _persist_certificate ─────────────────────────────────────────────────────

class TestPersistCertificate:
    # NOTE: AsyncComputeRepository is imported locally inside _persist_certificate,
    # so the patch target must be api.db.async_repo.AsyncComputeRepository.

    @pytest.mark.asyncio
    async def test_persist_success_returns_cert_id(self):
        from api.routes.synergy import _persist_certificate

        mock_repo = AsyncMock()
        mock_repo.insert_certificate.return_value = True

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            cert = _make_certificate()
            result = await _persist_certificate(cert, "job-001")

        assert result == "cert-abc-123"
        mock_repo.insert_certificate.assert_called_once()

    @pytest.mark.asyncio
    async def test_persist_passes_user_id(self):
        from api.routes.synergy import _persist_certificate

        mock_repo = AsyncMock()
        mock_repo.insert_certificate.return_value = True

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            await _persist_certificate(
                _make_certificate(), "job-001",
                user_id="user-999", license_key="LIC-XYZ",
            )

        call_kwargs = mock_repo.insert_certificate.call_args.kwargs
        assert call_kwargs["user_id"] == "user-999"
        assert call_kwargs["license_key"] == "LIC-XYZ"

    @pytest.mark.asyncio
    async def test_persist_empty_user_stored_as_none(self):
        """Empty user_id must become None (not empty string) in DB."""
        from api.routes.synergy import _persist_certificate

        mock_repo = AsyncMock()
        mock_repo.insert_certificate.return_value = True

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            await _persist_certificate(_make_certificate(), "job-001",
                                       user_id="", license_key="")

        call_kwargs = mock_repo.insert_certificate.call_args.kwargs
        assert call_kwargs["user_id"] is None
        assert call_kwargs["license_key"] is None

    @pytest.mark.asyncio
    async def test_persist_false_returns_none(self):
        from api.routes.synergy import _persist_certificate

        mock_repo = AsyncMock()
        mock_repo.insert_certificate.return_value = False

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            result = await _persist_certificate(_make_certificate(), "job-002")

        assert result is None

    @pytest.mark.asyncio
    async def test_persist_exception_returns_none(self):
        """DB failure must NOT propagate — non-blocking."""
        from api.routes.synergy import _persist_certificate

        mock_repo = AsyncMock()
        mock_repo.insert_certificate.side_effect = RuntimeError("DB down")

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            result = await _persist_certificate(_make_certificate(), "job-003")

        assert result is None  # swallowed — non-blocking

    @pytest.mark.asyncio
    async def test_persist_explicit_endpoint_nas(self):
        """Explicit endpoint='certified-nas' overrides pipeline string detection."""
        from api.routes.synergy import _persist_certificate

        mock_repo = AsyncMock()
        mock_repo.insert_certificate.return_value = True

        cert = _make_certificate()  # pipeline doesn't contain "NAS"

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            await _persist_certificate(cert, "job-nas",
                                        endpoint="certified-nas")

        call_kwargs = mock_repo.insert_certificate.call_args.kwargs
        assert call_kwargs["endpoint"] == "certified-nas"

    @pytest.mark.asyncio
    async def test_persist_explicit_endpoint_hyperopt(self):
        """Explicit endpoint='certified-hyperopt' is stored correctly."""
        from api.routes.synergy import _persist_certificate

        mock_repo = AsyncMock()
        mock_repo.insert_certificate.return_value = True

        cert = _make_certificate()

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            await _persist_certificate(cert, "job-hyp",
                                        endpoint="certified-hyperopt")

        call_kwargs = mock_repo.insert_certificate.call_args.kwargs
        assert call_kwargs["endpoint"] == "certified-hyperopt"


# ── holomisha user merge ──────────────────────────────────────────────────────

class TestHolomishaUserMerge:
    """
    Verify that user_id from JWT request state flows into the certificate
    record — this is the INT-02 holomisha user merge requirement.
    """

    @pytest.mark.asyncio
    async def test_certified_nas_passes_user_id_to_persist(self):
        """certified_nas() must pass user_id from JWT state to _persist_certificate."""
        from api.routes.synergy import certified_nas, CertifiedNASRequest

        req = _mock_request(user_id="jwt-user-001", license_key="LIC-NAS")
        body = CertifiedNASRequest(param_budget=5_000_000_000, task_type="nlp")

        captured = {}

        async def mock_persist(cert, job_id, user_id="", license_key="",
                               endpoint=""):
            captured["user_id"] = user_id
            captured["license_key"] = license_key
            captured["endpoint"] = endpoint
            return "cert-id"

        with patch("api.routes.synergy._persist_certificate",
                   side_effect=mock_persist), \
             patch("api.routes.synergy._run_amplitude_verification",
                   new_callable=AsyncMock,
                   return_value={
                       "engine": "stub", "verdict": "VERIFIED",
                       "certainty": 0.99, "verification_proof": "abc",
                       "predicates_passed": 4, "predicates_total": 4,
                       "complexity": "O(√N)", "elapsed_ms": 1.0,
                       "transport": "stub",
                   }):
            result = await certified_nas(req, body)

        assert captured.get("user_id") == "jwt-user-001"
        assert captured.get("license_key") == "LIC-NAS"
        assert captured.get("endpoint") == "certified-nas"
        assert result.status == "certified"

    @pytest.mark.asyncio
    async def test_certified_hyperopt_passes_user_id_to_persist(self):
        from api.routes.synergy import certified_hyperopt, CertifiedHyperoptRequest

        req = _mock_request(user_id="jwt-user-002", license_key="LIC-HYP")
        body = CertifiedHyperoptRequest(
            search_space_size=1_000_000,
            model_type="transformer",
            task="classification",
        )

        captured = {}

        async def mock_persist(cert, job_id, user_id="", license_key="",
                               endpoint=""):
            captured["user_id"] = user_id
            captured["license_key"] = license_key
            captured["endpoint"] = endpoint
            return "cert-id"

        with patch("api.routes.synergy._persist_certificate",
                   side_effect=mock_persist), \
             patch("api.routes.synergy._run_amplitude_verification",
                   new_callable=AsyncMock,
                   return_value={
                       "engine": "stub", "verdict": "VERIFIED",
                       "certainty": 0.99, "verification_proof": "abc",
                       "predicates_passed": 4, "predicates_total": 4,
                       "complexity": "O(√N)", "elapsed_ms": 1.0,
                       "transport": "stub",
                   }):
            result = await certified_hyperopt(req, body)

        assert captured.get("user_id") == "jwt-user-002"
        assert captured.get("license_key") == "LIC-HYP"
        assert captured.get("endpoint") == "certified-hyperopt"
        assert result.status == "certified"

    @pytest.mark.asyncio
    async def test_anonymous_user_gives_empty_string(self):
        """Request without JWT state user_id → empty string → stored as None."""
        from api.routes.synergy import _persist_certificate

        mock_repo = AsyncMock()
        mock_repo.insert_certificate.return_value = True

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            await _persist_certificate(_make_certificate(), "job-anon",
                                       user_id="")

        call_kwargs = mock_repo.insert_certificate.call_args.kwargs
        assert call_kwargs["user_id"] is None

    def test_stream_gen_accepts_user_id_param(self):
        """_certified_nas_stream_gen() must accept user_id and license_key."""
        import inspect
        from api.routes.synergy import _certified_nas_stream_gen

        sig = inspect.signature(_certified_nas_stream_gen)
        assert "user_id" in sig.parameters
        assert "license_key" in sig.parameters


# ── AsyncComputeRepository mock round-trips ───────────────────────────────────

class TestAsyncRepoMock:
    @pytest.mark.asyncio
    async def test_insert_and_get_round_trip(self):
        """Mock insert + get returns consistent data."""
        from api.db.async_repo import AsyncComputeRepository

        import uuid
        cert_id = str(uuid.uuid4())
        job_id = str(uuid.uuid4())
        cert_data = _make_certificate(cert_id=cert_id)

        stored = {}

        async def mock_insert(**kwargs):
            stored.update(kwargs)
            return True

        async def mock_get(certificate_id):
            if certificate_id == cert_id:
                return {
                    "certificate_id": stored["certificate_id"],
                    "job_id": stored["job_id"],
                    "user_id": stored.get("user_id"),
                    "certificate_data": stored["certificate_data"],
                    "immutable_hash": stored["immutable_hash"],
                    "created_at": "2026-04-27T12:00:00",
                }
            return None

        repo = AsyncComputeRepository()
        with patch.object(repo, "insert_certificate",
                          side_effect=mock_insert), \
             patch.object(repo, "get_certificate",
                          side_effect=mock_get):
            ok = await repo.insert_certificate(
                certificate_id=cert_id,
                job_id=job_id,
                certificate_data=cert_data,
                user_id="user-test",
                license_key="LIC-TEST",
                task_type="nlp",
                pipeline="A.B.S.O.L.U.T.E. → holomisha",
                endpoint="certified-nas",
                search_result={},
                verification_result={},
                immutable_hash="b" * 64,
            )
            assert ok is True

            record = await repo.get_certificate(cert_id)

        assert record["certificate_id"] == cert_id
        assert record["job_id"] == job_id
        assert record["user_id"] == "user-test"

    @pytest.mark.asyncio
    async def test_list_user_certificates_pagination(self):
        from api.db.async_repo import AsyncComputeRepository

        fake_certs = [
            {"certificate_id": f"cert-{i}", "task_type": "nlp",
             "created_at": "2026-04-27T12:00:00"}
            for i in range(5)
        ]

        repo = AsyncComputeRepository()
        with patch.object(repo, "list_user_certificates",
                          new_callable=AsyncMock,
                          return_value=fake_certs[:3]):
            result = await repo.list_user_certificates(
                user_id="user-x", limit=3, offset=0)

        assert len(result) == 3
        assert result[0]["certificate_id"] == "cert-0"

    @pytest.mark.asyncio
    async def test_get_certificate_not_found_returns_none(self):
        from api.db.async_repo import AsyncComputeRepository

        repo = AsyncComputeRepository()
        with patch.object(repo, "get_certificate",
                          new_callable=AsyncMock, return_value=None):
            result = await repo.get_certificate("nonexistent-cert-id")

        assert result is None

    @pytest.mark.asyncio
    async def test_insert_duplicate_returns_false(self):
        from api.db.async_repo import AsyncComputeRepository

        repo = AsyncComputeRepository()
        # Simulates IntegrityError (duplicate certificate_id)
        with patch.object(repo, "insert_certificate",
                          new_callable=AsyncMock, return_value=False):
            result = await repo.insert_certificate(
                certificate_id="dup-cert",
                job_id="job-dup",
                certificate_data={},
                immutable_hash="x" * 64,
                task_type="nlp",
                pipeline="test",
                endpoint="certified-nas",
            )

        assert result is False


# ── Certificate API endpoints ─────────────────────────────────────────────────
# NOTE: Tests call handlers directly (no TestClient) to avoid CSRF middleware.

class TestCertificateEndpoints:
    @pytest.mark.asyncio
    async def test_get_certificate_found(self):
        from api.routes.synergy import get_certificate

        cert_record = {
            "id": "cert-uuid-001",
            "certificate_id": "cert-uuid-001",
            "job_id": "job-uuid-001",
            "user_id": "user-1",
            "task_type": "nlp",
            "pipeline": "test",
            "endpoint": "certified-nas",
            "certificate_data": _make_certificate(),
            "immutable_hash": "a" * 64,
            "created_at": "2026-04-27T12:00:00",
        }

        mock_repo = AsyncMock()
        mock_repo.get_certificate.return_value = cert_record

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            result = await get_certificate("cert-uuid-001")

        assert result.status == "found"
        assert result.certificate["certificate_id"] == "cert-uuid-001"

    @pytest.mark.asyncio
    async def test_get_certificate_not_found_raises_404(self):
        from api.routes.synergy import get_certificate
        from fastapi import HTTPException

        mock_repo = AsyncMock()
        mock_repo.get_certificate.return_value = None

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            with pytest.raises(HTTPException) as exc_info:
                await get_certificate("nonexistent-cert")

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_list_certificates_no_user_id_raises_401(self):
        from api.routes.synergy import list_certificates
        from fastapi import HTTPException

        req = MagicMock()
        req.state = MagicMock()
        req.state.user_id = None
        req.state.license = {}

        with pytest.raises(HTTPException) as exc_info:
            await list_certificates(req, limit=50, offset=0)

        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_list_certificates_with_user_id(self):
        from api.routes.synergy import list_certificates

        req = MagicMock()
        req.state.user_id = "user-xyz"
        req.state.license = {"user_id": "user-xyz"}

        fake_certs = [
            {"certificate_id": "cert-1", "task_type": "nlp",
             "created_at": "2026-04-27T12:00:00"}
        ]

        mock_repo = AsyncMock()
        mock_repo.list_user_certificates.return_value = fake_certs

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            result = await list_certificates(req, limit=50, offset=0)

        assert result.status == "success"
        assert result.total == 1
        assert result.certificates[0]["certificate_id"] == "cert-1"

    @pytest.mark.asyncio
    async def test_validate_certificate_no_body_raises_400(self):
        from api.routes.synergy import validate_certificate
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await validate_certificate({})  # neither key

        assert exc_info.value.status_code == 400

    @pytest.mark.asyncio
    async def test_validate_certificate_by_data_hash_mismatch(self):
        from api.routes.synergy import validate_certificate

        cert = _make_certificate()
        cert["immutable_hash"] = "wrong_hash_000"

        result = await validate_certificate({"certificate_data": cert})

        # stored_hash != recomputed_hash → valid=False
        assert result["valid"] is False
        assert result["stored_hash"] == "wrong_hash_000"

    @pytest.mark.asyncio
    async def test_validate_certificate_by_id_found(self):
        from api.routes.synergy import validate_certificate

        cert_data = _make_certificate()
        record = {
            "certificate_id": "cert-abc-123",
            "certificate_data": cert_data,
            "immutable_hash": cert_data["immutable_hash"],
        }

        mock_repo = AsyncMock()
        mock_repo.get_certificate.return_value = record

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            result = await validate_certificate(
                {"certificate_id": "cert-abc-123"})

        assert "valid" in result
        assert result["certificate_id"] == "cert-abc-123"

    @pytest.mark.asyncio
    async def test_validate_certificate_by_id_not_found(self):
        from api.routes.synergy import validate_certificate

        mock_repo = AsyncMock()
        mock_repo.get_certificate.return_value = None

        with patch("api.db.async_repo.AsyncComputeRepository",
                   return_value=mock_repo):
            result = await validate_certificate(
                {"certificate_id": "ghost-cert"})

        assert result["valid"] is False
        assert "not found" in result.get("reason", "").lower()


# ── Alembic migration smoke-check ─────────────────────────────────────────────

class TestAlembicMigration:
    def test_migration_file_exists(self):
        import os
        path = os.path.join(
            os.path.dirname(__file__), "..", "..",
            "alembic", "versions",
            "synergy_001_add_synergy_certificates_table.py",
        )
        assert os.path.exists(os.path.abspath(path)), \
            "alembic/versions/synergy_001_add_synergy_certificates_table.py missing"

    def test_migration_revision_matches(self):
        import importlib.util, os
        mig_path = os.path.abspath(os.path.join(
            os.path.dirname(__file__), "..", "..",
            "alembic", "versions",
            "synergy_001_add_synergy_certificates_table.py",
        ))
        spec = importlib.util.spec_from_file_location("synergy_mig", mig_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert mod.revision == "synergy_001"
        assert mod.down_revision == "business_001_initial"

    def test_synergy_certificate_model_columns(self):
        """SynergyCertificate model must have all INT-02 required columns."""
        from api.db.models import SynergyCertificate
        from sqlalchemy import inspect as sa_inspect

        cols = {c.name for c in SynergyCertificate.__table__.columns}
        required = {
            "id", "certificate_id", "job_id", "user_id", "license_key",
            "task_type", "pipeline", "endpoint",
            "search_result", "verification_result", "certificate_data",
            "immutable_hash", "created_at",
        }
        assert required.issubset(cols), \
            f"Missing columns: {required - cols}"

    def test_synergy_certificate_indexes(self):
        """SynergyCertificate must have performance indexes."""
        from api.db.models import SynergyCertificate

        index_names = {idx.name for idx in SynergyCertificate.__table__.indexes}
        assert "idx_synergy_cert_user_id" in index_names
        assert "idx_synergy_cert_job_id" in index_names
        assert "idx_synergy_cert_hash" in index_names
