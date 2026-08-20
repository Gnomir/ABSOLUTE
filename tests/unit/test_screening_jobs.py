# -*- coding: utf-8 -*-
"""
Tests for api/utils/screening_jobs.py — async job queue for large screens.

Covers:
  - execute_library_screen: identical vectorized behavior to the old inline
    code in pharma_library.py::screen_library (regression), no-compounds ->
    ValueError (not HTTPException — no request context in a background task)
  - create_job / get_job / mark_running / mark_completed / mark_failed
  - run_screen_job: happy path (queued->running->completed) and failure path
    (queued->running->failed), webhook enqueue only when callback_url is set
"""
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")


class _Payload:
    """Duck-typed stand-in for pharma_library.ScreenLibraryRequest."""
    def __init__(self, library_id=None, qubits=256, max_mw=500.0, max_logp=5.0,
                 max_hbd=5, max_hba=10, lipinski_only=False,
                 binding_threshold_kcal=-7.0, certify=False, anchor_on_chain=False,
                 include_evidence_package=False, include_ai_components=False,
                 include_gap_analysis=False, include_declaration_template=False):
        self.library_id = library_id
        self.qubits = qubits
        self.max_mw = max_mw
        self.max_logp = max_logp
        self.max_hbd = max_hbd
        self.max_hba = max_hba
        self.lipinski_only = lipinski_only
        self.binding_threshold_kcal = binding_threshold_kcal
        self.certify = certify
        self.anchor_on_chain = anchor_on_chain
        self.include_evidence_package = include_evidence_package
        self.include_ai_components = include_ai_components
        self.include_gap_analysis = include_gap_analysis
        self.include_declaration_template = include_declaration_template

    def model_dump(self):
        return dict(self.__dict__)


def _rows_session(rows):
    rows_mock = MagicMock()
    rows_mock.__iter__ = MagicMock(return_value=iter([MagicMock(_mapping=r) for r in rows]))
    session = AsyncMock()
    session.execute = AsyncMock(return_value=rows_mock)
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


# ─── execute_library_screen ─────────────────────────────────────────────────

class TestExecuteLibraryScreen:
    @pytest.mark.asyncio
    async def test_no_compounds_raises_value_error(self):
        from api.utils.screening_jobs import execute_library_screen

        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session([])):
            with pytest.raises(ValueError):
                await execute_library_screen("user@example.com", _Payload())

    @pytest.mark.asyncio
    async def test_returns_hits_sorted_by_binding_energy(self):
        from api.utils.screening_jobs import execute_library_screen

        comps = [
            {"id": i, "name": f"C{i}", "smiles": "CC", "mw": 200 + i * 10,
             "logp": 2.0, "hbd": 1, "hba": 2, "rotatable_bonds": 3,
             "lipinski_pass": True}
            for i in range(5)
        ]
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                result = await execute_library_screen("user@example.com", _Payload())

        assert result["status"] == "ok"
        assert result["library_size"] == 5
        energies = [h["binding_energy_kcal_mol"] for h in result["hits"]]
        assert energies == sorted(energies)

    @pytest.mark.asyncio
    async def test_hits_carry_full_medchem_profile(self):
        """2026-08-20: pharma.py's /pharma/screen has long carried real
        IC50/pIC50/QED/potency-class/hERG/CYP3A4/size-class/oral-
        bioavailability-class/PAINS/SA scoring -- this endpoint (real
        uploaded-library screening, shared by both the sync
        /pharma/library/screen and the async job path) only ever returned
        binding_energy + a generic drug_likeness_score. Reused pharma.py's
        own functions, not reimplemented. Also regression-covers
        rotatable_bonds, which the SQL query already selected but the code
        silently dropped before this fix."""
        from api.utils.screening_jobs import execute_library_screen

        comps = [
            {"id": i, "name": f"C{i}", "smiles": "CC(=O)Oc1ccccc1C(=O)O",
             "mw": 200 + i * 10, "logp": 2.0, "hbd": 1, "hba": 2,
             "rotatable_bonds": 3, "lipinski_pass": True}
            for i in range(5)
        ]
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                result = await execute_library_screen("user@example.com", _Payload())

        assert result["hits"], "fixture should produce at least one hit"
        for h in result["hits"]:
            assert h["rot_bonds"] == 3
            assert h["ic50_nm"] > 0
            assert h["pic50"] > 0
            assert h["potency_class"] in {
                "ULTRA_POTENT", "VERY_POTENT", "POTENT", "MODERATE", "WEAK", "INACTIVE"}
            assert 0.0 < h["qed_score"] <= 1.0
            assert h["herg_risk"] in {"LOW", "MEDIUM", "HIGH"}
            assert h["cyp3a4_risk"] in {"LOW", "MEDIUM", "HIGH"}
            assert h["size_class"] in {"FRAGMENT", "LEAD_LIKE", "DRUG_LIKE", "BEYOND_RO5"}
            assert h["oral_bioavailability_class"] in {
                "CLASS_I_HIGH", "CLASS_II_MEDIUM", "CLASS_III_LOW"}
            assert "type" in h["pains_alert"] and "count" in h["pains_alert"]
            # Real SMILES in this fixture -> sa_score must be a real number.
            assert h["sa_score"] is not None
            assert 1.0 <= h["sa_score"] <= 10.0

    @pytest.mark.asyncio
    async def test_reproducibility_receipt_always_present(self):
        """2026-08-20: unlike its synthetic-demo siblings (pharma_discovery_
        screen, cascade_screen, /pharma/screen), this endpoint -- the one
        that screens a scientist's actual uploaded compounds -- had no
        reproducibility receipt at all. Always computed now, regardless of
        certify."""
        from api.utils.screening_jobs import execute_library_screen

        comps = [{"id": 1, "name": "C1", "smiles": "CCO", "mw": 250.0,
                  "logp": 2.0, "hbd": 1, "hba": 2, "rotatable_bonds": 3,
                  "lipinski_pass": True}]
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                result = await execute_library_screen("user@example.com", _Payload())

        receipt = result["reproducibility_receipt"]
        assert receipt is not None
        assert receipt["method"] == "pharma_library_screen"
        assert "receipt_hash" in receipt
        assert result["certificate"] is None  # certify=False by default

    @pytest.mark.asyncio
    async def test_certify_true_issues_certificate(self):
        from api.utils.screening_jobs import execute_library_screen

        comps = [{"id": 1, "name": "C1", "smiles": "CCO", "mw": 250.0,
                  "logp": 2.0, "hbd": 1, "hba": 2, "rotatable_bonds": 3,
                  "lipinski_pass": True}]
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                result = await execute_library_screen(
                    "user@example.com", _Payload(certify=True))

        assert result["certificate"] is not None
        assert "certificate_id" in result["certificate"]
        assert "immutable_hash" in result["certificate"]
        assert result["evidence_package"] is None
        assert result["annex_iv_gap_analysis"] is None
        assert result["declaration_of_conformity_template"] is None

    @pytest.mark.asyncio
    async def test_certify_true_with_compliance_artifacts(self):
        from api.utils.screening_jobs import execute_library_screen

        comps = [{"id": 1, "name": "C1", "smiles": "CCO", "mw": 250.0,
                  "logp": 2.0, "hbd": 1, "hba": 2, "rotatable_bonds": 3,
                  "lipinski_pass": True}]
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                result = await execute_library_screen(
                    "user@example.com", _Payload(
                        certify=True, include_evidence_package=True,
                        include_ai_components=True, include_gap_analysis=True,
                        include_declaration_template=True,
                    ))

        assert result["evidence_package"]["legalStatus"]["isOfficialCertificate"] is False
        assert (result["evidence_package"]["internalComplianceRecord"]["recordId"]
                == result["certificate"]["certificate_id"])
        assert len(result["annex_iv_gap_analysis"]["sections"]) == 9
        assert "Annex V" in result["declaration_of_conformity_template"]["annexReference"]

    @pytest.mark.asyncio
    async def test_receipt_deterministic_for_identical_inputs(self):
        """Same inputs -> same receipt_hash. Regression guard against the
        exact bug class already found+fixed in cascade_screen (random ID or
        wall-clock timing baked into the hashed payload)."""
        from api.utils.screening_jobs import execute_library_screen

        comps = [{"id": 1, "name": "C1", "smiles": "CCO", "mw": 250.0,
                  "logp": 2.0, "hbd": 1, "hba": 2, "rotatable_bonds": 3,
                  "lipinski_pass": True}]
        # Fresh session/row-iterator per call -- a single shared mock's
        # __iter__ is one-shot and would starve the second call.
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   side_effect=lambda: _rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                r1 = await execute_library_screen("user@example.com", _Payload())
                r2 = await execute_library_screen("user@example.com", _Payload())

        assert r1["reproducibility_receipt"]["receipt_hash"] == \
            r2["reproducibility_receipt"]["receipt_hash"]

    @pytest.mark.asyncio
    async def test_anomaly_fields_absent_below_min_samples(self):
        """2026-08-20: pharma_discovery_screen runs statistical outlier
        detection over real compounds -- deliberately never over synthetic
        ones, since 'outlier' isn't chemically meaningful for analytically-
        generated stand-ins. execute_library_screen only ever screens real
        uploaded compounds, so it's exactly the case that check is for --
        but never ran it. Below MIN_SAMPLES_FOR_DETECTION (10), skipped
        entirely (matches core/compound_anomaly_sentinel.py's own guard)."""
        from api.utils.screening_jobs import execute_library_screen

        comps = [{"id": i, "name": f"C{i}", "smiles": "CCO", "mw": 250.0 + i,
                  "logp": 2.0, "hbd": 1, "hba": 2, "rotatable_bonds": 3,
                  "lipinski_pass": True} for i in range(5)]
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                result = await execute_library_screen("user@example.com", _Payload())

        assert result["compound_anomalies"] is None
        for h in result["hits"]:
            assert "is_anomalous" not in h

    @pytest.mark.asyncio
    async def test_anomaly_detected_for_real_outlier_in_large_batch(self):
        from api.utils.screening_jobs import execute_library_screen

        normal = [{"id": i, "name": f"C{i}", "smiles": "CCO", "mw": 300.0,
                   "logp": 2.5, "hbd": 1, "hba": 2, "rotatable_bonds": 3,
                   "lipinski_pass": True} for i in range(12)]
        outlier = {"id": 999, "name": "Outlier", "smiles": "CCO", "mw": 5000.0,
                   "logp": 40.0, "hbd": 30, "hba": 40, "rotatable_bonds": 50,
                   "lipinski_pass": False}
        comps = normal + [outlier]
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                result = await execute_library_screen(
                    "user@example.com",
                    _Payload(max_mw=10000.0, max_logp=100.0, max_hbd=100, max_hba=100,
                             binding_threshold_kcal=0.0))

        # Anomaly detection runs over the full fetched batch, independent of
        # which compounds clear the binding-energy hit threshold -- assert
        # at that population level rather than assuming the outlier (whose
        # extreme descriptors also tank its binding-score formula) becomes
        # a hit itself.
        assert result["compound_anomalies"] is not None
        assert result["compound_anomalies"]["n_checked"] == 13
        assert 999 in result["compound_anomalies"]["anomalous_compound_ids"]
        # A normal compound (not the outlier) that does clear the binding
        # threshold must carry the annotation too, correctly False.
        normal_hit = next(h for h in result["hits"] if h["compound_id"] != 999)
        assert normal_hit["is_anomalous"] is False

    @pytest.mark.asyncio
    async def test_anchor_on_chain_default_does_not_anchor(self):
        """2026-08-20: pharma_discovery_screen and cascade_screen both offer
        anchor_on_chain; this endpoint computes an identical
        reproducibility_receipt but never let a caller anchor it."""
        from api.utils.screening_jobs import execute_library_screen

        comps = [{"id": 1, "name": "C1", "smiles": "CCO", "mw": 250.0,
                  "logp": 2.0, "hbd": 1, "hba": 2, "rotatable_bonds": 3,
                  "lipinski_pass": True}]
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                result = await execute_library_screen("user@example.com", _Payload())

        assert result["blockchain_anchor"] is None

    @pytest.mark.asyncio
    async def test_anchor_on_chain_true_calls_registry(self):
        from api.utils.screening_jobs import execute_library_screen

        comps = [{"id": 1, "name": "C1", "smiles": "CCO", "mw": 250.0,
                  "logp": 2.0, "hbd": 1, "hba": 2, "rotatable_bonds": 3,
                  "lipinski_pass": True}]
        mock_registry = AsyncMock()
        mock_registry.anchor_receipt = AsyncMock(return_value="0x" + "c" * 64)
        mock_registry.contract_address = "0x" + "3" * 40

        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                with patch("api.routes.blockchain.get_receipt_registry",
                           return_value=mock_registry):
                    result = await execute_library_screen(
                        "user@example.com", _Payload(anchor_on_chain=True))

        anchor = result["blockchain_anchor"]
        assert anchor is not None
        assert anchor["anchored"] is True
        assert anchor["tx_hash"] == "0x" + "c" * 64

    @pytest.mark.asyncio
    async def test_hits_sa_score_none_without_smiles(self):
        from api.utils.screening_jobs import execute_library_screen

        comps = [
            {"id": 1, "name": "C1", "smiles": None, "mw": 250.0, "logp": 2.0,
             "hbd": 1, "hba": 2, "rotatable_bonds": 3, "lipinski_pass": True}
        ]
        with patch("api.utils.screening_jobs.AsyncSessionLocal",
                   return_value=_rows_session(comps)):
            with patch("api.routes._engine_shared._amplitude",
                       return_value=(0.85, 0.2, 0.9, "rust_native")):
                result = await execute_library_screen("user@example.com", _Payload())

        if result["hits"]:
            assert result["hits"][0]["sa_score"] is None

    @pytest.mark.asyncio
    async def test_row_limit_bound_param_used_not_old_5000_literal(self):
        """Regression: the artificial LIMIT 5000 cap is gone — the query
        binds _MAX_SCREEN_LIBRARY_ROWS (1_000_000) as a parameter."""
        from api.utils.screening_jobs import execute_library_screen, _MAX_SCREEN_LIBRARY_ROWS

        session = _rows_session([])
        with patch("api.utils.screening_jobs.AsyncSessionLocal", return_value=session):
            with pytest.raises(ValueError):
                await execute_library_screen("user@example.com", _Payload())

        bound_params = session.execute.call_args[0][1]
        assert bound_params["row_limit"] == _MAX_SCREEN_LIBRARY_ROWS
        assert _MAX_SCREEN_LIBRARY_ROWS == 1_000_000


# ─── Job CRUD ────────────────────────────────────────────────────────────

class TestJobCrud:
    @pytest.mark.asyncio
    async def test_create_job_inserts_and_returns_job_id(self):
        from api.utils import screening_jobs

        session = AsyncMock()
        session.execute = AsyncMock()
        session.commit = AsyncMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.screening_jobs.AsyncSessionLocal", return_value=session):
            job_id = await screening_jobs.create_job("user@example.com", _Payload(), "https://cb.example.com")

        assert isinstance(job_id, str) and len(job_id) > 0
        params = session.execute.call_args[0][1]
        assert params["account_id"] == "user@example.com"
        assert params["callback_url"] == "https://cb.example.com"

    @pytest.mark.asyncio
    async def test_get_job_not_found_returns_none(self):
        from api.utils import screening_jobs

        result = MagicMock()
        result.fetchone.return_value = None
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.screening_jobs.AsyncSessionLocal", return_value=session):
            job = await screening_jobs.get_job("missing")
        assert job is None

    @pytest.mark.asyncio
    async def test_get_job_deserializes_json_fields(self):
        from api.utils import screening_jobs
        import json

        row = {
            "id": "job-1", "account_id": "user@example.com", "status": "completed",
            "request_params": json.dumps({"qubits": 256}),
            "result": json.dumps({"hits": []}), "error": None,
            "callback_url": None, "created_at": None, "started_at": None,
            "completed_at": None,
        }
        result = MagicMock()
        rec = MagicMock()
        rec._mapping = row
        result.fetchone.return_value = rec
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.screening_jobs.AsyncSessionLocal", return_value=session):
            job = await screening_jobs.get_job("job-1")

        assert job["request_params"] == {"qubits": 256}
        assert job["result"] == {"hits": []}
        assert job["status"] == "completed"


    @pytest.mark.asyncio
    async def test_list_jobs_orders_newest_first_and_excludes_payload(self):
        from api.utils import screening_jobs

        rows = [
            {"id": "job-2", "status": "completed", "created_at": None,
             "started_at": None, "completed_at": None, "error": None},
            {"id": "job-1", "status": "failed", "created_at": None,
             "started_at": None, "completed_at": None, "error": "boom"},
        ]
        result = MagicMock()
        result.fetchall.return_value = [MagicMock(_mapping=r) for r in rows]
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.screening_jobs.AsyncSessionLocal", return_value=session):
            jobs = await screening_jobs.list_jobs("user@example.com", limit=20, offset=0)

        assert [j["job_id"] for j in jobs] == ["job-2", "job-1"]
        assert "request_params" not in jobs[0] and "result" not in jobs[0]
        bound_params = session.execute.call_args[0][1]
        assert bound_params == {"account_id": "user@example.com", "limit": 20, "offset": 0}

    @pytest.mark.asyncio
    async def test_list_jobs_empty_returns_empty_list(self):
        from api.utils import screening_jobs

        result = MagicMock()
        result.fetchall.return_value = []
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.utils.screening_jobs.AsyncSessionLocal", return_value=session):
            jobs = await screening_jobs.list_jobs("nobody@example.com")

        assert jobs == []


# ─── run_screen_job ──────────────────────────────────────────────────────

class TestRunScreenJob:
    @pytest.mark.asyncio
    async def test_happy_path_marks_completed_no_webhook_without_callback(self):
        from api.utils import screening_jobs

        with patch("api.utils.screening_jobs.mark_running", AsyncMock()) as mock_running:
            with patch("api.utils.screening_jobs.execute_library_screen",
                       AsyncMock(return_value={"hit_rate_pct": 12.5, "library_size": 10})):
                with patch("api.utils.screening_jobs.mark_completed", AsyncMock()) as mock_completed:
                    with patch("api.utils.screening_jobs.mark_failed", AsyncMock()) as mock_failed:
                        with patch("api.utils.screening_jobs.get_job",
                                   AsyncMock(return_value={"callback_url": None})):
                            with patch("api.utils.webhook_queue.WebhookQueue") as mock_wq:
                                await screening_jobs.run_screen_job("job-1", "user@example.com", _Payload())

        mock_running.assert_awaited_once_with("job-1")
        mock_completed.assert_awaited_once()
        mock_failed.assert_not_awaited()
        mock_wq.assert_not_called()

    @pytest.mark.asyncio
    async def test_failure_path_marks_failed(self):
        from api.utils import screening_jobs

        with patch("api.utils.screening_jobs.mark_running", AsyncMock()):
            with patch("api.utils.screening_jobs.execute_library_screen",
                       AsyncMock(side_effect=ValueError("No compounds found for this library"))):
                with patch("api.utils.screening_jobs.mark_completed", AsyncMock()) as mock_completed:
                    with patch("api.utils.screening_jobs.mark_failed", AsyncMock()) as mock_failed:
                        with patch("api.utils.screening_jobs.get_job",
                                   AsyncMock(return_value={"callback_url": None})):
                            await screening_jobs.run_screen_job("job-1", "user@example.com", _Payload())

        mock_failed.assert_awaited_once()
        mock_completed.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_callback_url_enqueues_webhook(self):
        from api.utils import screening_jobs

        mock_queue_instance = MagicMock()
        with patch("api.utils.screening_jobs.mark_running", AsyncMock()):
            with patch("api.utils.screening_jobs.execute_library_screen",
                       AsyncMock(return_value={"hit_rate_pct": 5.0, "library_size": 100})):
                with patch("api.utils.screening_jobs.mark_completed", AsyncMock()):
                    with patch("api.utils.screening_jobs.get_job",
                               AsyncMock(return_value={"callback_url": "https://cb.example.com/hook"})):
                        with patch("api.utils.webhook_queue.WebhookQueue",
                                   return_value=mock_queue_instance):
                            await screening_jobs.run_screen_job("job-1", "user@example.com", _Payload())

        mock_queue_instance.enqueue.assert_called_once()
        call_kwargs = mock_queue_instance.enqueue.call_args.kwargs
        assert call_kwargs["event_type"] == "pharma.screen.completed"
        assert call_kwargs["key_id"] == "user@example.com"
        assert call_kwargs["webhook_url"] == "https://cb.example.com/hook"
        assert call_kwargs["payload"]["job_id"] == "job-1"
        assert call_kwargs["payload"]["status"] == "completed"

    @pytest.mark.asyncio
    async def test_webhook_enqueue_failure_does_not_raise(self):
        """A broken webhook queue must not turn a completed job into an
        unhandled exception in the background task."""
        from api.utils import screening_jobs

        with patch("api.utils.screening_jobs.mark_running", AsyncMock()):
            with patch("api.utils.screening_jobs.execute_library_screen",
                       AsyncMock(return_value={"hit_rate_pct": 5.0, "library_size": 100})):
                with patch("api.utils.screening_jobs.mark_completed", AsyncMock()):
                    with patch("api.utils.screening_jobs.get_job",
                               AsyncMock(return_value={"callback_url": "https://cb.example.com/hook"})):
                        with patch("api.utils.webhook_queue.WebhookQueue",
                                   side_effect=RuntimeError("db locked")):
                            await screening_jobs.run_screen_job("job-1", "user@example.com", _Payload())
        # no exception raised -> test passes
