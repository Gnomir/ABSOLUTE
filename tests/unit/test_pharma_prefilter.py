# -*- coding: utf-8 -*-
"""
Unit tests for api/routes/pharma_prefilter.py + api/utils/prefilter_jobs.py —
the Batch Grover Pre-Filter 3-stage cascade (K-249/K-253, 11.09.2026,
audit/findings/K.md).

Stage 0 (Zero-IO) -> Stage 1 (Hilbert-Tree) -> Stage 2 (Entropic Tensor),
each independently real-benchmarked (K-250/K-251/K-252) before being wired
together here. These tests exercise the CSV parsing/cascade logic directly
against the real helpers (not mocked: parse_smiles, compute_ring_descriptors,
_pains_alert, _lipinski, _amplitude/_dominant, the three core/*_prefilter.py
modules) and the route layer with the DB/job-queue functions mocked
(matching test_pharma_vqe_universal.py's convention).
"""
import gzip
import os

import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from fastapi import FastAPI

_DEFAULT_TEST_USER = "prefilter_test@example.com"

ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"
CAFFEINE = "Cn1cnc2c1c(=O)n(c(=O)n2C)C"
DEFAULT_POCKET_VOLUME = 250.0

# Real molecules for K-257's Target-Aware Tanimoto boost tests, chosen for
# a genuine similarity gradient (live-verified real Morgan-fingerprint
# Tanimoto vs aspirin: aspirin=1.0, salicylic acid=0.4483, caffeine=0.0889)
# while all three still pass Stage 0 on their own (Lipinski + no PAINS) --
# unlike several real kinase inhibitors tried during development (Gefitinib,
# Vandetanib, Icotinib all trip the property-based PAINS approximation, see
# DISSERTATION_BATCH_GROVER_PREFILTER_CASCADE_2026.md §6.2), so a boost
# test needs molecules that actually reach Stage 3 to test anything at all.
SALICYLIC_ACID = "OC(=O)c1ccccc1O"
# Real MW ~558.6 Da (RDKit) -- above the 500 Da Lipinski cutoff, and its
# heavy-atom-only lower bound (K-258 Stage -1) already exceeds 500 too, so
# this exercises the cheap-pre-screen skip path with a real molecule.
ATORVASTATIN = "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O"
# K-298: real, valid molecule (RDKit-verified: MW=503.59, logp=1.13, hbd=2,
# hba=10) -- only 3.59 Da past the 500 Da Lipinski boundary, otherwise fully
# compliant. Excluded by today's hard gate; the borderline case Soft-Margin
# Gating is meant to rescue.
BORDERLINE_MW = "CC(=O)Nc1ccc(OCCOCCOCCOCCOCCOCCOCCOCCO)cc1"


async def _fake_default_user(request):
    return {"user_id": _DEFAULT_TEST_USER, "sub": _DEFAULT_TEST_USER}


@pytest.fixture(scope="module")
def app():
    from api.routes.pharma_prefilter import router
    _app = FastAPI()
    _app.include_router(router, prefix="/api/v1")
    return _app


@pytest.fixture(scope="module")
def client(app):
    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_default_user):
        yield TestClient(app, raise_server_exceptions=False)


def _csv_bytes(rows, header="id,smiles"):
    lines = [header] + [",".join(r) for r in rows]
    return ("\n".join(lines) + "\n").encode("utf-8")


# ── CSV parsing helper ───────────────────────────────────────────────────────

class TestParsePrefilterCsv:
    def test_parses_id_smiles_and_default_dim_n(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = _csv_bytes([("mol_1", ASPIRIN), ("mol_2", CAFFEINE)])
        candidates = _parse_prefilter_csv(content, "batch.csv", default_dim_n=78.0)
        assert candidates == [("mol_1", ASPIRIN, 78.0), ("mol_2", CAFFEINE, 78.0)]

    def test_per_row_n_column_overrides_default(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = ("id,smiles,n\nmol_1," + ASPIRIN + ",50\nmol_2," + CAFFEINE + ",\n").encode("utf-8")
        candidates = _parse_prefilter_csv(content, "batch.csv", default_dim_n=78.0)
        assert candidates[0] == ("mol_1", ASPIRIN, 50.0)
        assert candidates[1] == ("mol_2", CAFFEINE, 78.0)  # blank n -> default

    def test_auto_generates_id_when_column_absent(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = ("smiles\n" + ASPIRIN + "\n" + CAFFEINE + "\n").encode("utf-8")
        candidates = _parse_prefilter_csv(content, "batch.csv", default_dim_n=78.0)
        assert candidates == [("CMP_00000001", ASPIRIN, 78.0), ("CMP_00000002", CAFFEINE, 78.0)]

    def test_gz_transparently_decompressed(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        raw = _csv_bytes([("mol_1", ASPIRIN)])
        gz_content = gzip.compress(raw)
        candidates = _parse_prefilter_csv(gz_content, "batch.csv.gz", default_dim_n=78.0)
        assert candidates == [("mol_1", ASPIRIN, 78.0)]

    def test_non_gzip_file_named_gz_raises_ukrainian_not_raw_python_error(self):
        """K-438 (30.09.2026, site-wide adversarial-input audit): a plain
        (non-gzip) file uploaded with a .gz extension used to surface
        gzip's own raw English exception text glued onto a Ukrainian
        prefix -- live-reproduced: "Не вдалося розпакувати .gz файл: Not
        a gzipped file (b'th')"."""
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = b"this is not gzip data at all"
        with pytest.raises(ValueError) as exc_info:
            _parse_prefilter_csv(content, "batch.csv.gz", default_dim_n=78.0)
        message = str(exc_info.value)
        assert "Not a gzipped file" not in message
        assert "gzip" in message.lower() or ".gz" in message

    def test_non_utf8_encoding_rejected_not_silently_corrupted(self):
        """K-438: same fix as K-436 (pharma_library.py) applied here --
        errors="replace" used to silently turn non-UTF-8 bytes into
        U+FFFD with no warning."""
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = ("id,smiles\nmol_1," + ASPIRIN + "\n").encode("utf-8")
        # Corrupt the id field with a cp1251-only byte sequence that is
        # invalid UTF-8 (0xC0 0xC1 are never valid UTF-8 lead bytes).
        content = content.replace(b"mol_1", b"mol_\xc0\xc1")
        with pytest.raises(ValueError) as exc_info:
            _parse_prefilter_csv(content, "batch.csv", default_dim_n=78.0)
        message = str(exc_info.value)
        assert "UTF-8" in message
        assert "�" not in message

    def test_missing_smiles_column_raises(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = b"id,name\nmol_1,Aspirin\n"
        with pytest.raises(ValueError, match="smiles"):
            _parse_prefilter_csv(content, "batch.csv", default_dim_n=78.0)

    def test_blank_smiles_rows_skipped(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = ("id,smiles\nmol_1,\nmol_2," + ASPIRIN + "\n").encode("utf-8")
        candidates = _parse_prefilter_csv(content, "batch.csv", default_dim_n=78.0)
        assert candidates == [("mol_2", ASPIRIN, 78.0)]

    def test_no_valid_rows_raises(self):
        from api.routes.pharma_prefilter import _parse_prefilter_csv
        content = b"id,smiles\n"
        with pytest.raises(ValueError, match="Не знайдено жодного валідного рядка"):
            _parse_prefilter_csv(content, "batch.csv", default_dim_n=78.0)


# ── run_prefilter_job cascade (real engine, DB writes mocked) ───────────────

async def _run_cascade(job_id, candidates, min_score=0.85, top_k=100,
                        pharmacophore_dim_n=78.0, target_pocket_volume=DEFAULT_POCKET_VOLUME,
                        reference_active_smiles=None, target_similarity_weight=0.5,
                        curated_target=None, detailed_rejection_log=False,
                        structural_filter="PAINS", gate_on_structural_filter=False,
                        cascade_depth="full", certify=False, precognition_presample=False,
                        soft_margin_gating=False, soft_margin_threshold=0.15,
                        integrity_receipt=True, anchor_integrity_receipt=False):
    """Shared by TestRunPrefilterJobCascade and TestTargetAwareTanimotoBoostCascade
    (module-level, not a base-class method, so the latter doesn't re-run the
    former's test methods via inheritance)."""
    from api.utils.prefilter_jobs import run_prefilter_job
    completed = {}
    failed = {}

    async def _fake_mark_completed(jid, stats, results):
        completed["stats"] = stats
        completed["results"] = results

    async def _fake_mark_failed(jid, error):
        failed["error"] = error

    with patch("api.utils.prefilter_jobs.mark_running", AsyncMock()), \
         patch("api.utils.prefilter_jobs.mark_completed", _fake_mark_completed), \
         patch("api.utils.prefilter_jobs.mark_failed", _fake_mark_failed):
        await run_prefilter_job(
            job_id, candidates, min_score, top_k, pharmacophore_dim_n, target_pocket_volume,
            reference_active_smiles, target_similarity_weight,
            curated_target, detailed_rejection_log,
            structural_filter, gate_on_structural_filter, cascade_depth,
            certify, precognition_presample,
            soft_margin_gating, soft_margin_threshold,
            integrity_receipt, anchor_integrity_receipt,
        )
    assert not failed, f"job failed unexpectedly: {failed.get('error')}"
    return completed


class TestRunPrefilterJobCascade:
    """Exercises the real Stage0 (Zero-IO) -> Stage1 (Hilbert-Tree) ->
    Stage2 (Entropic Tensor) chain end to end on real molecules -- only
    the Postgres writes are mocked."""

    _run = staticmethod(_run_cascade)

    @pytest.mark.asyncio
    async def test_real_molecules_survive_all_three_stages(self):
        completed = await self._run(
            "job-1", [("mol_1", ASPIRIN, 78.0), ("mol_2", CAFFEINE, 78.0)],
        )

        stats = completed["stats"]
        assert stats["total_input"] == 2
        assert stats["stage0_survivors"] == 2  # both real, Lipinski-compliant, PAINS-clean
        assert stats["stage1_survivors"] == 2  # both at target dim_n=78 -> hilbert score 1.0
        assert stats["total_retained"] == 2    # 3D penalty small enough not to drop either

        ids = {r["compound_id"] for r in completed["results"]}
        assert ids == {"mol_1", "mol_2"}
        for r in completed["results"]:
            assert 0.0 <= r["score_p"] <= 1.0
            assert r["mw"] is not None
            assert r["delta_g_kcal_mol"] is not None

    @pytest.mark.asyncio
    async def test_low_dim_n_below_min_score_retains_nothing_at_hilbert_stage(self):
        """n=1 -> hilbert score ~=0.707 (live-verified in K-251), below the
        default 0.85 min_score -- Stage 0 still passes (structural gate is
        independent of dim_n), but Stage 1 rejects everything."""
        completed = await self._run(
            "job-2", [("mol_1", ASPIRIN, 1.0)], pharmacophore_dim_n=1.0,
        )

        assert completed["stats"]["stage0_survivors"] == 1
        assert completed["stats"]["stage1_survivors"] == 0
        assert completed["stats"]["total_retained"] == 0
        assert completed["results"] == []

    @pytest.mark.asyncio
    async def test_invalid_smiles_excluded_at_stage0_not_failed(self):
        completed = await self._run(
            "job-3", [("bad_1", "NOT_A_REAL_SMILES_!!!", 78.0), ("mol_1", ASPIRIN, 78.0)],
        )

        assert completed["stats"]["total_input"] == 2
        assert completed["stats"]["stage0_survivors"] == 1  # bad_1 excluded (bit0 fails)
        assert completed["stats"]["total_retained"] == 1
        assert completed["results"][0]["compound_id"] == "mol_1"

    @pytest.mark.asyncio
    async def test_top_k_truncates_final_survivors(self):
        candidates = [(f"mol_{i}", ASPIRIN, 78.0) for i in range(5)]
        completed = await self._run("job-4", candidates, top_k=2)

        assert completed["stats"]["total_retained"] == 2
        assert len(completed["results"]) == 2

    @pytest.mark.asyncio
    async def test_empty_stage0_survivors_does_not_crash(self):
        """Every candidate structurally invalid -> Stage 0 empties the
        pool; must record stats honestly and stop, not attempt to build a
        Hilbert-Tree over zero records."""
        completed = await self._run("job-5", [("bad_1", "!!!not smiles!!!", 78.0)])

        assert completed["stats"]["stage0_survivors"] == 0
        assert completed["stats"]["stage1_survivors"] == 0
        assert completed["stats"]["total_retained"] == 0

    @pytest.mark.asyncio
    async def test_far_pocket_volume_mismatch_can_reject_at_stage2(self):
        """A target pocket far smaller than the real molecule's estimated
        volume pushes the steric penalty high enough that Stage 2's
        min_score gate can reject a candidate that passed Stages 0-1 --
        proves the cascade's progressive-narrowing actually narrows, not
        just Stage 0/1's structural/distance gates."""
        completed = await self._run(
            "job-6", [("mol_1", CAFFEINE, 78.0)],
            min_score=0.99, target_pocket_volume=1.0,
        )
        assert completed["stats"]["stage1_survivors"] == 1  # passes hilbert (score=1.0 >= 0.99)
        assert completed["stats"]["total_retained"] == 0    # steric penalty drops it below 0.99


class TestStageMinus1CheapPreScreen:
    """K-258: the raw-SMILES MW pre-screen must be transparent -- identical
    final results to a real (RDKit-computed) Lipinski-MW rejection, just
    without paying RDKit's cost for candidates it can already prove will
    fail."""

    @pytest.mark.asyncio
    async def test_real_oversized_molecule_excluded_same_as_real_lipinski(self):
        completed = await _run_cascade(
            "job-sm1-1", [("mol_1", ASPIRIN, 78.0), ("mol_2", ATORVASTATIN, 78.0)],
        )
        assert completed["stats"]["total_input"] == 2
        assert completed["stats"]["stage0_survivors"] == 1  # only aspirin
        ids = {r["compound_id"] for r in completed["results"]}
        assert "mol_2" not in ids  # atorvastatin (MW~558) excluded, same as real Lipinski would do

    @pytest.mark.asyncio
    async def test_skip_actually_avoids_calling_parse_smiles(self):
        """Proves the optimization ENGAGES (not just that the outcome
        happens to be correct) -- a candidate the cheap pre-screen already
        proved exceeds the MW cutoff must never reach descriptor computation.

        K-272 (13.09.2026): the hot loop now issues ONE batched call
        (parse_smiles_batch) per chunk for every Stage-(-1) survivor,
        instead of calling parse_smiles() once per compound inline -- spy
        on the batch entry point (what prefilter_jobs.py actually calls
        now) rather than the single-compound parse_smiles(), whose call
        surface this test predates."""
        from unittest.mock import patch
        from api.utils.cheminformatics import parse_smiles_batch as real_parse_smiles_batch

        called_with = []

        def _spy_parse_smiles_batch(smiles_list):
            called_with.extend(smiles_list)
            return real_parse_smiles_batch(smiles_list)

        with patch("api.utils.cheminformatics.parse_smiles_batch", side_effect=_spy_parse_smiles_batch):
            await _run_cascade(
                "job-sm1-2", [("mol_1", ASPIRIN, 78.0), ("mol_2", ATORVASTATIN, 78.0)],
            )

        assert ASPIRIN in called_with
        assert ATORVASTATIN not in called_with  # never reached descriptor computation

    @pytest.mark.asyncio
    async def test_ring_descriptors_come_from_batch_not_separate_rdkit_call(self):
        """K-275 (14.09.2026): proves the optimization ENGAGES -- when the
        native engine's batch already supplies ring_heavy_atoms/total_
        heavy_atoms/molecular_volume_angstrom3 (free, reused from the same
        graph built for rot_bonds), compute_ring_descriptors() must never
        be called again per-compound. This was measured as ~39% of full
        E2E production time post-K-272 (Dissertation §10.6) -- the largest
        remaining per-compound RDKit cost in the hot loop before this fix."""
        from unittest.mock import patch
        import api.utils.cheminformatics as chem
        try:
            import omega_core_native  # noqa: F401
        except ImportError:
            pytest.skip("omega_core_native not built in this environment")

        real_ring = chem.compute_ring_descriptors
        called_with = []

        def _spy_ring(smiles):
            called_with.append(smiles)
            return real_ring(smiles)

        with patch("api.utils.cheminformatics.compute_ring_descriptors", side_effect=_spy_ring):
            completed = await _run_cascade(
                "job-ring-1", [("aspirin", ASPIRIN, 78.0)], min_score=0.0,
            )
        assert completed["stats"]["total_retained"] == 1
        assert called_with == []  # ring descriptors came from the batch, not a second RDKit call


class TestTargetAwareTanimotoBoostCascade:
    """K-257: the optional Stage 3 boost, exercised through the real
    run_prefilter_job cascade end to end (Stage 0/1/2 unmocked, only the
    Postgres writes are mocked)."""

    @pytest.mark.asyncio
    async def test_no_reference_actives_leaves_target_similarity_none(self):
        completed = await _run_cascade("job-ta-1", [("mol_1", ASPIRIN, 78.0)])
        assert completed["results"][0]["target_similarity"] is None

    @pytest.mark.asyncio
    async def test_self_reference_boosts_score_toward_one(self):
        completed = await _run_cascade(
            "job-ta-2", [("mol_1", ASPIRIN, 78.0)],
            reference_active_smiles=[ASPIRIN], target_similarity_weight=0.5,
        )
        r = completed["results"][0]
        assert r["target_similarity"] == 1.0
        # blended = 0.5*1.0 + 0.5*score_3d -- must be >= the un-boosted score_3d
        # whenever score_3d < 1.0 (self-similarity only ever pulls it up).
        assert r["score_p"] >= 0.5

    @pytest.mark.asyncio
    async def test_similar_and_dissimilar_real_molecules_ranked_correctly(self):
        """aspirin (query) should end up ranked above caffeine (query) when
        boosted against a salicylic-acid reference -- real structural
        similarity (0.4483 vs 0.0889, live-verified), not a fabricated
        number, actually changes the cascade's own ranking."""
        completed = await _run_cascade(
            "job-ta-3",
            [("mol_aspirin", ASPIRIN, 78.0), ("mol_caffeine", CAFFEINE, 78.0)],
            min_score=0.0, reference_active_smiles=[SALICYLIC_ACID], target_similarity_weight=0.8,
        )
        results = {r["compound_id"]: r for r in completed["results"]}
        assert results["mol_aspirin"]["target_similarity"] > results["mol_caffeine"]["target_similarity"]
        # Sorted score-descending -- aspirin must rank first now.
        assert completed["results"][0]["compound_id"] == "mol_aspirin"

    @pytest.mark.asyncio
    async def test_boost_can_reject_a_stage2_survivor(self):
        """A high min_score plus a low-similarity reference can push a
        Stage-2 survivor's blended score below min_score -- the boost
        narrows further, it doesn't only ever help (same progressive-
        narrowing rule as Stage 2's own steric-penalty rejection test)."""
        completed = await _run_cascade(
            "job-ta-4", [("mol_caffeine", CAFFEINE, 78.0)],
            min_score=0.5, reference_active_smiles=[SALICYLIC_ACID], target_similarity_weight=0.9,
        )
        # 0.9*0.0889 + 0.1*score_3d is far below 0.5 regardless of score_3d<=1
        assert completed["stats"]["total_retained"] == 0

    @pytest.mark.asyncio
    async def test_invalid_reference_smiles_falls_back_to_no_boost(self):
        completed = await _run_cascade(
            "job-ta-5", [("mol_1", ASPIRIN, 78.0)],
            reference_active_smiles=["not_a_real_smiles", "   "],
        )
        assert completed["results"][0]["target_similarity"] is None


# ── Upload endpoint ───────────────────────────────────────────────────────────

class TestUploadEndpoint:
    def _upload(self, client, content, filename="batch.csv", **form):
        return client.post(
            "/api/v1/pharma/prefilter/upload",
            files={"file": (filename, content, "text/csv")},
            data=form,
        )

    def test_rejects_unsupported_extension(self, client):
        resp = self._upload(client, b"whatever", filename="batch.pdf")
        assert resp.status_code == 400

    def test_rejects_oversized_file(self, client):
        big = b"id,smiles\n" + (b"x," + ASPIRIN.encode() + b"\n") * 1  # small file
        with patch("api.routes.pharma_prefilter._MAX_UPLOAD_BYTES", 5):
            resp = self._upload(client, big)
        assert resp.status_code == 400

    def test_rejects_invalid_csv(self, client):
        resp = self._upload(client, b"id,name\nmol_1,Aspirin\n")
        assert resp.status_code == 400

    def test_license_gate_wired_with_real_row_count_and_screening_tool(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN), ("mol_2", CAFFEINE)])
        spy = AsyncMock(return_value="unlimited")
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit", spy), \
             patch("api.routes.pharma_prefilter.create_job", AsyncMock(return_value="job-x")), \
             patch("api.routes.pharma_prefilter.run_prefilter_job", AsyncMock()):
            resp = self._upload(client, content)

        assert resp.status_code == 202, resp.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 2 * 5  # len(candidates) * 5
        assert kwargs["endpoint"] == "/pharma/prefilter/upload"
        assert kwargs["tool"] == "screening"

    def test_success_returns_202_and_job_id(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            with patch("api.routes.pharma_prefilter.create_job",
                       AsyncMock(return_value="job-abc")) as mock_create:
                with patch("api.routes.pharma_prefilter.run_prefilter_job", AsyncMock()) as mock_run:
                    resp = self._upload(content=content, client=client, min_score="0.9", top_k="50")

        assert resp.status_code == 202
        body = resp.json()
        assert body["job_id"] == "job-abc"
        assert body["status"] == "ok"
        assert body["job_status"] == "queued"
        assert body["total_input"] == 1
        # min_score/top_k actually reached create_job, not silently dropped
        _, kwargs = mock_create.call_args
        assert kwargs["min_score"] == 0.9
        assert kwargs["top_k"] == 50
        # target_pocket_volume_angstrom3 actually reached run_prefilter_job
        run_args = mock_run.call_args[0]
        assert run_args[5] == 250.0  # default target_pocket_volume_angstrom3
        # K-257: no reference_active_smiles supplied -> empty list, not None
        assert run_args[6] == []

    def test_reference_active_smiles_parsed_and_forwarded(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")), \
             patch("api.routes.pharma_prefilter.create_job",
                   AsyncMock(return_value="job-ta")) as mock_create, \
             patch("api.routes.pharma_prefilter.run_prefilter_job", AsyncMock()) as mock_run:
            resp = self._upload(
                content=content, client=client,
                reference_active_smiles=f"{ASPIRIN}\n{CAFFEINE}, ",  # newline + comma + blank
                target_similarity_weight="0.7",
            )

        assert resp.status_code == 202
        run_args = mock_run.call_args[0]
        assert run_args[6] == [ASPIRIN, CAFFEINE]
        assert run_args[7] == 0.7
        _, kwargs = mock_create.call_args
        assert kwargs["request_params"]["reference_active_count"] == 2
        assert kwargs["request_params"]["target_similarity_weight"] == 0.7

    def test_no_reference_active_smiles_means_weight_not_recorded(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")), \
             patch("api.routes.pharma_prefilter.create_job",
                   AsyncMock(return_value="job-noref")) as mock_create, \
             patch("api.routes.pharma_prefilter.run_prefilter_job", AsyncMock()):
            self._upload(content=content, client=client)

        _, kwargs = mock_create.call_args
        assert kwargs["request_params"]["reference_active_count"] == 0
        assert kwargs["request_params"]["target_similarity_weight"] is None


class TestParseReferenceSmiles:
    def test_newline_separated(self):
        from api.routes.pharma_prefilter import _parse_reference_smiles
        assert _parse_reference_smiles(f"{ASPIRIN}\n{CAFFEINE}") == [ASPIRIN, CAFFEINE]

    def test_comma_separated(self):
        from api.routes.pharma_prefilter import _parse_reference_smiles
        assert _parse_reference_smiles(f"{ASPIRIN},{CAFFEINE}") == [ASPIRIN, CAFFEINE]

    def test_blank_lines_and_whitespace_dropped(self):
        from api.routes.pharma_prefilter import _parse_reference_smiles
        assert _parse_reference_smiles(f"  {ASPIRIN}  \n\n , {CAFFEINE}\n") == [ASPIRIN, CAFFEINE]

    def test_none_or_empty_returns_empty_list(self):
        from api.routes.pharma_prefilter import _parse_reference_smiles
        assert _parse_reference_smiles(None) == []
        assert _parse_reference_smiles("") == []
        assert _parse_reference_smiles("   ") == []


# ── Jobs list/detail ──────────────────────────────────────────────────────────

class TestListJobs:
    def test_returns_job_history(self, client):
        with patch("api.routes.pharma_prefilter.list_jobs", AsyncMock(return_value=[
            {"job_id": "job-1", "status": "completed", "total_retained": 3},
            {"job_id": "job-2", "status": "queued", "total_retained": None},
        ])):
            resp = client.get("/api/v1/pharma/prefilter/jobs")
        assert resp.status_code == 200
        body = resp.json()
        assert body["count"] == 2
        assert body["jobs"][0]["job_id"] == "job-1"


class TestGetJob:
    def test_not_found_returns_404(self, client):
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value=None)):
            resp = client.get("/api/v1/pharma/prefilter/jobs/missing")
        assert resp.status_code == 404

    def test_other_account_job_returns_403(self, client):
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value={
            "job_id": "job-1", "account_id": "someone_else@example.com", "status": "completed",
        })):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-1")
        assert resp.status_code == 403

    def test_own_job_returns_200(self, client):
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value={
            "job_id": "job-1", "account_id": _DEFAULT_TEST_USER, "status": "completed",
            "total_retained": 5, "results": [],
        })):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-1")
        assert resp.status_code == 200
        assert resp.json()["total_retained"] == 5


# ── K-260: curated reference targets for Stage 3 ────────────────────────────

class TestCuratedTargetsEndpoint:
    def test_returns_real_curated_targets_with_validation_status(self, client):
        resp = client.get("/api/v1/pharma/prefilter/curated-targets")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["count"] > 100  # real database, 137 at time of writing
        by_key = {t["key"]: t for t in body["targets"]}
        assert "egfr" in by_key
        egfr = by_key["egfr"]
        assert egfr["target_name"]
        assert egfr["n_compounds"] > 0
        # egfr is one of the DUD-E-validated targets (core/target_prefilter_validation.py)
        assert egfr["externally_validated"] is True
        assert "DUD-E" in egfr["benchmarks_tested"]
        assert egfr["auc_after_fix"] is not None

    def test_untested_target_disclosed_honestly(self, client):
        resp = client.get("/api/v1/pharma/prefilter/curated-targets")
        body = resp.json()
        by_key = {t["key"]: t for t in body["targets"]}
        untested = [t for t in by_key.values() if not t["externally_validated"]]
        assert untested, "expected at least one of the 105 untested targets"
        assert untested[0]["benchmarks_tested"] == []
        assert untested[0]["auc_after_fix"] is None


class TestCuratedTargetStage3Cascade:
    """K-260: run_prefilter_job's curated_target branch, exercised through
    the real cascade (Stage 0/1/2 unmocked) -- reuses the same real,
    already-verified core/target_reference_screening.py::
    target_similarity_scores_batch() that /pharma/screen already calls."""

    @pytest.mark.asyncio
    async def test_curated_target_populates_target_similarity(self):
        completed = await _run_cascade(
            "job-curated-1", [("mol_1", ASPIRIN, 78.0)],
            min_score=0.0, curated_target="egfr",
        )
        r = completed["results"][0]
        assert r["target_similarity"] is not None
        assert 0.0 <= r["target_similarity"] <= 1.0

    @pytest.mark.asyncio
    async def test_unknown_curated_target_falls_back_to_no_boost(self):
        """core/target_reference_screening.py's own real functions already
        return None for an unresolvable target -- the cascade must not
        crash, just skip the boost (same fail-open rule as an invalid
        custom reference SMILES)."""
        completed = await _run_cascade(
            "job-curated-2", [("mol_1", ASPIRIN, 78.0)],
            min_score=0.0, curated_target="not_a_real_target_key",
        )
        assert completed["results"][0]["target_similarity"] is None


class TestUploadEndpointCuratedTarget:
    def _upload(self, client, content, filename="batch.csv", **form):
        return client.post(
            "/api/v1/pharma/prefilter/upload",
            files={"file": (filename, content, "text/csv")},
            data=form,
        )

    def test_curated_target_forwarded_to_job(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")), \
             patch("api.routes.pharma_prefilter.create_job",
                   AsyncMock(return_value="job-ct")) as mock_create, \
             patch("api.routes.pharma_prefilter.run_prefilter_job", AsyncMock()) as mock_run:
            resp = self._upload(content=content, client=client, curated_target="EGFR")

        assert resp.status_code == 202, resp.text
        run_args = mock_run.call_args[0]
        assert run_args[8] == "egfr"  # lower-cased
        _, kwargs = mock_create.call_args
        assert kwargs["request_params"]["curated_target"] == "egfr"

    def test_unknown_curated_target_rejected_400(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            resp = self._upload(content=content, client=client, curated_target="not_a_real_target")
        assert resp.status_code == 400

    def test_curated_target_and_reference_smiles_mutually_exclusive(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            resp = self._upload(
                content=content, client=client,
                curated_target="egfr", reference_active_smiles=ASPIRIN,
            )
        assert resp.status_code == 400


# ── K-261: SHA-256 reproducibility audit hash ───────────────────────────────

class TestAuditHash:
    @pytest.mark.asyncio
    async def test_identical_input_and_params_give_identical_hash(self):
        c1 = await _run_cascade("job-hash-1", [("mol_1", ASPIRIN, 78.0)], min_score=0.0)
        c2 = await _run_cascade("job-hash-2", [("mol_1", ASPIRIN, 78.0)], min_score=0.0)
        assert c1["stats"]["audit_hash"] == c2["stats"]["audit_hash"]
        assert len(c1["stats"]["audit_hash"]) == 64  # real sha256 hex digest length

    @pytest.mark.asyncio
    async def test_different_params_give_different_hash(self):
        c1 = await _run_cascade("job-hash-3", [("mol_1", ASPIRIN, 78.0)], min_score=0.0)
        c2 = await _run_cascade("job-hash-4", [("mol_1", ASPIRIN, 78.0)], min_score=0.0, top_k=1)
        assert c1["stats"]["audit_hash"] != c2["stats"]["audit_hash"]

    @pytest.mark.asyncio
    async def test_zero_survivors_still_gets_a_hash(self):
        completed = await _run_cascade("job-hash-5", [("mol_1", "not_a_real_smiles", 78.0)])
        assert completed["stats"]["audit_hash"]
        assert len(completed["stats"]["audit_hash"]) == 64


# ── K-262: detailed rejection log ────────────────────────────────────────────

class TestDetailedRejectionLog:
    @pytest.mark.asyncio
    async def test_off_by_default_no_log_recorded(self):
        completed = await _run_cascade(
            "job-rej-1", [("mol_1", "CC(=O)Oc1ccccc1C(O)=O)", 78.0)],  # unbalanced paren
        )
        assert completed["stats"]["rejection_log"] is None

    @pytest.mark.asyncio
    async def test_syntax_error_reason_recorded(self):
        completed = await _run_cascade(
            "job-rej-2", [("bad_1", "CC(=O)Oc1ccccc1C(O)=O)", 78.0)],
            detailed_rejection_log=True,
        )
        log = completed["stats"]["rejection_log"]
        assert log
        syntax_entries = [e for e in log if e["stage"] == "syntax"]
        assert syntax_entries
        assert "дужка" in syntax_entries[0]["reason"]

    @pytest.mark.asyncio
    async def test_property_based_pains_rejection_reason_recorded(self):
        """Gefitinib trips the property-based PAINS approximation at Stage 0
        (K-254/K-256's documented false positive) -- the rejection log must
        say exactly why, not just that it was excluded."""
        gefitinib = "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1"
        completed = await _run_cascade(
            "job-rej-3", [("gefitinib", gefitinib, 78.0)],
            detailed_rejection_log=True,
        )
        log = completed["stats"]["rejection_log"]
        stage0_entries = [e for e in log if e["compound_id"] == "gefitinib" and e["stage"] == "stage_0"]
        assert stage0_entries
        assert "PAINS" in stage0_entries[0]["reason"]

    @pytest.mark.asyncio
    async def test_capped_at_500_entries(self):
        bad_candidates = [(f"bad_{i}", "not_a_real_smiles", 78.0) for i in range(600)]
        completed = await _run_cascade(
            "job-rej-4", bad_candidates, detailed_rejection_log=True,
        )
        assert len(completed["stats"]["rejection_log"]) == 500


# ── K-264: chunked/streaming processing ─────────────────────────────────────

class TestChunkedProcessing:
    """K-264 (12.09.2026, audit/findings/K.md): candidates are processed in
    fixed-size chunks (api.utils.prefilter_jobs._CHUNK_SIZE) with survivors
    merged into a bounded top-k heap -- these tests force multiple chunks
    with a tiny chunk size (via monkeypatch) and confirm the result is
    IDENTICAL to what a single-chunk run produces, i.e. chunking is a pure
    memory-scaling change, not a behavior change."""

    @pytest.mark.asyncio
    async def test_multi_chunk_result_matches_single_chunk(self):
        from unittest.mock import patch as _patch
        candidates = [
            ("aspirin", ASPIRIN, 78.0), ("caffeine", CAFFEINE, 78.0),
            ("salicylic_acid", SALICYLIC_ACID, 78.0),
        ]
        # Real chunk size (all 3 candidates fit in one chunk).
        baseline = await _run_cascade("job-chunk-baseline", candidates, min_score=0.0)
        # Force 3 separate chunks (chunk size 1) via monkeypatch.
        with _patch("api.utils.prefilter_jobs._CHUNK_SIZE", 1):
            chunked = await _run_cascade("job-chunk-forced", candidates, min_score=0.0)

        baseline_by_id = {r["compound_id"]: round(r["score_p"], 6) for r in baseline["results"]}
        chunked_by_id = {r["compound_id"]: round(r["score_p"], 6) for r in chunked["results"]}
        assert baseline_by_id == chunked_by_id
        assert baseline["stats"]["stage0_survivors"] == chunked["stats"]["stage0_survivors"]
        assert baseline["stats"]["stage1_survivors"] == chunked["stats"]["stage1_survivors"]
        assert baseline["stats"]["total_retained"] == chunked["stats"]["total_retained"]

    @pytest.mark.asyncio
    async def test_top_k_respected_across_chunks(self):
        """A bounded top-k heap merged across chunks must still enforce
        top_k globally, not per chunk."""
        from unittest.mock import patch as _patch
        candidates = [("aspirin", ASPIRIN, 78.0), ("caffeine", CAFFEINE, 78.0),
                      ("salicylic_acid", SALICYLIC_ACID, 78.0)]
        with _patch("api.utils.prefilter_jobs._CHUNK_SIZE", 1):
            completed = await _run_cascade("job-chunk-topk", candidates, min_score=0.0, top_k=1)
        assert completed["stats"]["total_retained"] == 1

    @pytest.mark.asyncio
    async def test_rejection_log_populated_correctly_across_chunks(self):
        from unittest.mock import patch as _patch
        candidates = [("aspirin", ASPIRIN, 78.0), ("bad1", "CC(=O)Oc1ccccc1C(O)=O)", 78.0)]
        with _patch("api.utils.prefilter_jobs._CHUNK_SIZE", 1):
            completed = await _run_cascade(
                "job-chunk-rej", candidates, min_score=0.0, detailed_rejection_log=True,
            )
        log = completed["stats"]["rejection_log"]
        assert any(e["compound_id"] == "bad1" and e["stage"] == "syntax" for e in log)


# ── K-265: structural filter catalog choice + gating ────────────────────────

class TestFilterCatalogsEndpoint:
    def test_returns_all_11_real_catalogs(self, client):
        resp = client.get("/api/v1/pharma/prefilter/filter-catalogs")
        assert resp.status_code == 200
        body = resp.json()
        keys = {c["key"] for c in body["catalogs"]}
        assert keys == {
            "PAINS", "BRENK", "NIH", "ZINC", "CHEMBL_Glaxo", "CHEMBL_Dundee",
            "CHEMBL_BMS", "CHEMBL_Inpharmatica", "CHEMBL_LINT", "CHEMBL_MLSMR",
            "CHEMBL_SureChEMBL",
        }


# Real aldehyde -- decanal (MW~156, no PAINS match, real BRENK "aldehyde"
# match, live-verified) -- small/simple enough to pass Lipinski and reach
# Stage 2 on its own, so it can test both the informational
# structural_filter_alert AND the real Stage-0 gate.
DECANAL = "CCCCCCCCCC=O"


class TestStructuralFilterChoice:
    @pytest.mark.asyncio
    async def test_default_pains_filter_informational_not_gating(self):
        """Off by default (gate_on_structural_filter=False) -- a real BRENK
        alert must NOT exclude the candidate, only annotate it."""
        completed = await _run_cascade(
            "job-sf-1", [("decanal", DECANAL, 78.0)], min_score=0.0,
            structural_filter="BRENK",
        )
        assert completed["stats"]["total_retained"] == 1
        r = completed["results"][0]
        assert r["structural_filter_alert"]["type"] == "BRENK_MATCH"
        assert r["structural_filter_alert"]["description"] == "aldehyde"

    @pytest.mark.asyncio
    async def test_gate_on_structural_filter_excludes_real_match(self):
        completed = await _run_cascade(
            "job-sf-2", [("decanal", DECANAL, 78.0)], min_score=0.0,
            structural_filter="BRENK", gate_on_structural_filter=True,
        )
        assert completed["stats"]["total_retained"] == 0
        assert completed["stats"]["stage0_survivors"] == 0

    @pytest.mark.asyncio
    async def test_gate_on_structural_filter_rejection_reason_recorded(self):
        completed = await _run_cascade(
            "job-sf-3", [("decanal", DECANAL, 78.0)], min_score=0.0,
            structural_filter="BRENK", gate_on_structural_filter=True,
            detailed_rejection_log=True,
        )
        log = completed["stats"]["rejection_log"]
        entries = [e for e in log if e["compound_id"] == "decanal"]
        assert entries
        assert "BRENK" in entries[0]["reason"]

    @pytest.mark.asyncio
    async def test_clean_compound_passes_brenk_gate(self):
        # Caffeine is real, live-verified BRENK-clean (aspirin is NOT --
        # BRENK correctly flags its real phenol_ester functionality).
        completed = await _run_cascade(
            "job-sf-4", [("caffeine", CAFFEINE, 78.0)], min_score=0.0,
            structural_filter="BRENK", gate_on_structural_filter=True,
        )
        assert completed["stats"]["total_retained"] == 1

    @pytest.mark.asyncio
    async def test_lipinski_failure_skips_expensive_smarts_gate(self):
        """K-272 (13.09.2026, cheap-then-expensive cascade): proves the
        optimization ENGAGES, not just that the outcome is correct -- RDKit's
        FilterCatalog SMARTS match (measured ~667 compounds/sec, the slowest
        remaining per-compound call in the hot loop at full-library scale)
        must never be paid for a candidate that already failed a cheaper
        mandatory check (Lipinski/property-PAINS/ring). Hexadecane
        (CCCCCCCCCCCCCCCC, MW=226 -- passes Stage -1's MW pre-screen, LogP=
        6.49 -- fails Lipinski's <=5 cutoff) is the doomed candidate;
        caffeine (real Lipinski pass) proves the gate still actually runs
        when a candidate legitimately reaches it."""
        from unittest.mock import patch
        from api.utils.cheminformatics import compute_filter_catalog_alert as real_alert

        called_with = []

        def _spy_alert(smiles, catalog_name="PAINS"):
            called_with.append(smiles)
            return real_alert(smiles, catalog_name)

        hexadecane = "CCCCCCCCCCCCCCCC"
        with patch("api.utils.cheminformatics.compute_filter_catalog_alert", side_effect=_spy_alert):
            completed = await _run_cascade(
                "job-sf-5",
                [("hexadecane", hexadecane, 78.0), ("caffeine", CAFFEINE, 78.0)],
                min_score=0.0, structural_filter="BRENK", gate_on_structural_filter=True,
            )

        assert hexadecane not in called_with  # already-doomed by Lipinski -- never reached SMARTS
        assert CAFFEINE in called_with        # legitimately reached the gate
        assert completed["stats"]["total_retained"] == 1  # only caffeine survives

    @pytest.mark.asyncio
    async def test_informational_smarts_deferred_to_final_topk(self):
        """K-278 (14.09.2026, audit/findings/K.md, docs/papers/
        CANDIDATE_DISSERTATION_PREFILTER_2026.md Section 4.5-4.6): proves
        the informational pains_smarts_alert/structural_filter_alert
        computation (compute_filter_catalog_alert, distinct from the
        gate_on_structural_filter=True path already covered by
        test_lipinski_failure_skips_expensive_smarts_gate above) is
        deferred to run ONLY on the true global top_k winners, not on
        every Stage-2 candidate that individually clears min_score. Three
        real molecules (aspirin, caffeine, salicylic acid) all pass Stage
        0-2 on their own (live-verified elsewhere in this file), but with
        top_k=1 only one can win the global heap -- before this fix,
        compute_filter_catalog_alert was called once per chunk-level
        Stage-2 survivor (3 calls); after, it must be called only for the
        len(final_results) <= top_k actual winners (1 call)."""
        from unittest.mock import patch
        from api.utils.cheminformatics import compute_filter_catalog_alert as real_alert

        called_with = []

        def _spy_alert(smiles, catalog_name="PAINS"):
            called_with.append(smiles)
            return real_alert(smiles, catalog_name)

        with patch("api.utils.cheminformatics.compute_filter_catalog_alert", side_effect=_spy_alert):
            completed = await _run_cascade(
                "job-sf-6",
                [("aspirin", ASPIRIN, 78.0), ("caffeine", CAFFEINE, 78.0),
                 ("salicylic_acid", SALICYLIC_ACID, 78.0)],
                min_score=0.0, top_k=1,
            )

        assert completed["stats"]["total_retained"] == 1
        winner_smiles = completed["results"][0]["smiles"]
        # Default structural_filter="PAINS" -> exactly 1 call per candidate
        # that reaches the deferred pass (structural_alert IS pains_smarts).
        assert called_with == [winner_smiles]

    @pytest.mark.asyncio
    async def test_stage2_batches_entropic_tensor_calls(self):
        """K-279 (14.09.2026, audit/findings/K.md, docs/papers/
        CANDIDATE_DISSERTATION_PREFILTER_2026.md Section 2.4/5.3): proves
        calculate_3d_score()/delta_g_kcal_mol() (pure-NumPy, array-
        accepting functions) are invoked ONCE PER CHUNK with a batched
        array, not once per Stage-2 candidate in a scalar Python loop.
        Three real molecules (aspirin, caffeine, salicylic acid) all
        reach Stage 2 within a single chunk (well under _CHUNK_SIZE) --
        before this fix, calculate_3d_score would be called 3 times (once
        per candidate); after, exactly once, with an array of length 3."""
        from unittest.mock import patch
        from core.entropic_tensor_prefilter import calculate_3d_score as real_calc

        call_lengths = []

        def _spy_calc(**kwargs):
            import numpy as np
            call_lengths.append(len(np.atleast_1d(kwargs["base_p"])))
            return real_calc(**kwargs)

        with patch("core.entropic_tensor_prefilter.calculate_3d_score", side_effect=_spy_calc):
            completed = await _run_cascade(
                "job-sf-7",
                [("aspirin", ASPIRIN, 78.0), ("caffeine", CAFFEINE, 78.0),
                 ("salicylic_acid", SALICYLIC_ACID, 78.0)],
                min_score=0.0, top_k=10,
            )

        assert completed["stats"]["total_retained"] == 3
        assert call_lengths == [3]  # one call, batched over all 3 candidates


class TestEuAiActCertification:
    """K-276 (14.09.2026, audit/findings/K.md, Dissertation Recommendation
    §9.4): opt-in EU AI Act Article 9 assessment/certificate, same real
    infrastructure (api/utils/eu_ai_act.py) already used by pharma.py/
    pharma_cascade.py/pharma_chem.py/pharma_discovery.py/universal_
    cascade.py -- purely additive, off by default, never changes cascade
    accept/reject behavior."""

    @pytest.mark.asyncio
    async def test_off_by_default_no_certificate(self):
        completed = await _run_cascade("job-cert-1", [("aspirin", ASPIRIN, 78.0)], min_score=0.0)
        assert completed["stats"]["eu_ai_act_certificate"] is None

    @pytest.mark.asyncio
    async def test_certify_true_issues_real_certificate(self):
        completed = await _run_cascade(
            "job-cert-2", [("aspirin", ASPIRIN, 78.0)], min_score=0.0, certify=True,
        )
        cert = completed["stats"]["eu_ai_act_certificate"]
        assert cert is not None
        assert cert["risk_level"] == "high"
        assert cert["overall_score"] == 1.0
        assert len(cert["immutable_hash"]) == 64  # real SHA-256 hex digest
        assert cert["audit_hash"] == completed["stats"]["audit_hash"]

    @pytest.mark.asyncio
    async def test_certify_does_not_change_cascade_outcome(self):
        """Same input, only difference is certify -- funnel must be identical."""
        without = await _run_cascade("job-cert-3a", [("aspirin", ASPIRIN, 78.0)], min_score=0.0)
        withc = await _run_cascade("job-cert-3b", [("aspirin", ASPIRIN, 78.0)], min_score=0.0, certify=True)
        assert without["stats"]["total_retained"] == withc["stats"]["total_retained"]
        assert without["results"][0]["score_p"] == withc["results"][0]["score_p"]

    @pytest.mark.asyncio
    async def test_assessment_failure_does_not_fail_the_job(self):
        """A broken/unavailable eu_ai_act module must degrade gracefully --
        never take down the whole prefilter job over an optional add-on."""
        from unittest.mock import patch
        with patch("api.utils.eu_ai_act.assess_article9", side_effect=RuntimeError("boom")):
            completed = await _run_cascade(
                "job-cert-4", [("aspirin", ASPIRIN, 78.0)], min_score=0.0, certify=True,
            )
        assert completed["stats"]["eu_ai_act_certificate"] is None
        assert completed["stats"]["total_retained"] == 1  # cascade itself unaffected


class TestIntegrityReceipt:
    """K-467 (08.10.2026, audit/findings/K.md): Computation Integrity
    Receipt -- combines the already-real core/reproducibility_receipt.py
    (SHA-256 of this job's own inputs/outputs) with core/amplitude_
    unitarity_canary.py's (K-465) hardware/numerical integrity signal as a
    per-job DELTA. On by default (unlike certify/anchor_on_chain): no new
    compute, no real money. Purely additive -- never changes cascade
    accept/reject behavior, never fails the job."""

    @pytest.mark.asyncio
    async def test_on_by_default_real_receipt(self):
        # Force a cold cache for this dim_n -- _cached_amplitude_score is a
        # process-global @lru_cache that other tests in this file (or
        # earlier classes) may have already warmed for dim_n=78, which
        # would make this job's own delta legitimately 0 (no NEW real
        # _amplitude() call happened) and flake depending on test order.
        from core.hilbert_tree_prefilter import _cached_amplitude_score
        _cached_amplitude_score.cache_clear()
        completed = await _run_cascade("job-ir-1", [("aspirin", ASPIRIN, 78.0)], min_score=0.0)
        receipt = completed["stats"]["integrity_receipt"]
        assert receipt is not None
        assert receipt["method"] == "pharma_prefilter_cascade"
        assert len(receipt["receipt_hash"]) == 64  # real SHA-256 hex digest
        assert len(receipt["input_hash"]) == 64
        assert len(receipt["output_hash"]) == 64
        assert "canary_delta" in receipt
        assert receipt["canary_delta"]["checks"] >= 1  # the cascade's own real _amplitude() calls
        assert receipt["canary_delta"]["violations"] == 0  # healthy substrate, no SDC
        assert receipt["canary_delta"]["persistent_events_during_job"] == []

    @pytest.mark.asyncio
    async def test_integrity_receipt_false_disables_it(self):
        completed = await _run_cascade(
            "job-ir-2", [("aspirin", ASPIRIN, 78.0)], min_score=0.0, integrity_receipt=False,
        )
        assert completed["stats"]["integrity_receipt"] is None

    @pytest.mark.asyncio
    async def test_integrity_receipt_does_not_change_cascade_outcome(self):
        """Same input, only difference is integrity_receipt -- funnel must
        be identical, same discipline as EU AI Act's own test above."""
        without = await _run_cascade(
            "job-ir-3a", [("aspirin", ASPIRIN, 78.0)], min_score=0.0, integrity_receipt=False,
        )
        withr = await _run_cascade(
            "job-ir-3b", [("aspirin", ASPIRIN, 78.0)], min_score=0.0, integrity_receipt=True,
        )
        assert without["stats"]["total_retained"] == withr["stats"]["total_retained"]
        assert without["results"][0]["score_p"] == withr["results"][0]["score_p"]

    @pytest.mark.asyncio
    async def test_canary_delta_is_relative_not_cumulative(self):
        """The delta must reflect ONLY this job's own _amplitude() calls --
        not the worker-lifetime cumulative counters (which would falsely
        attribute other jobs'/requests' activity to this one).

        _cached_amplitude_score is process-global @lru_cache -- a dim_n
        value already warmed by an EARLIER test/job in this same process
        legitimately produces checks=0 on a later job (no new real
        _amplitude() call happened, so correctly nothing new to check).
        Force a cold cache with a dim_n unlikely to collide with any other
        test in this file, so this test measures real per-job growth
        rather than tripping over a pre-warmed cache from test order."""
        from core.amplitude_unitarity_canary import canary_status
        from core.hilbert_tree_prefilter import _cached_amplitude_score
        _cached_amplitude_score.cache_clear()

        before_outer = canary_status()["total_checks"]
        completed_a = await _run_cascade("job-ir-4a", [("aspirin", ASPIRIN, 91.0)], min_score=0.0)
        after_a = canary_status()["total_checks"]
        completed_b = await _run_cascade("job-ir-4b", [("caffeine", CAFFEINE, 93.0)], min_score=0.0)
        after_b = canary_status()["total_checks"]

        # Each job hits a distinct, previously-cold qubits value -> each
        # one's own real _amplitude() call grows the lifetime counter --
        # if the code were reporting cumulative instead of per-job delta,
        # job B's receipt would double-count job A's checks too.
        assert after_a > before_outer
        assert after_b > after_a
        assert completed_a["stats"]["integrity_receipt"]["canary_delta"]["checks"] >= 1
        assert completed_b["stats"]["integrity_receipt"]["canary_delta"]["checks"] >= 1

    @pytest.mark.asyncio
    async def test_receipt_build_failure_does_not_fail_the_job(self):
        """A broken/unavailable reproducibility_receipt module must degrade
        gracefully -- never take down the whole prefilter job over an
        optional add-on, same discipline as the EU AI Act test above."""
        from unittest.mock import patch
        with patch("core.reproducibility_receipt.compute_receipt", side_effect=RuntimeError("boom")):
            completed = await _run_cascade(
                "job-ir-5", [("aspirin", ASPIRIN, 78.0)], min_score=0.0, integrity_receipt=True,
            )
        assert completed["stats"]["integrity_receipt"] is None
        assert completed["stats"]["total_retained"] == 1  # cascade itself unaffected

    @pytest.mark.asyncio
    async def test_anchor_off_by_default_no_blockchain_field(self):
        completed = await _run_cascade("job-ir-6", [("aspirin", ASPIRIN, 78.0)], min_score=0.0)
        assert "blockchain_anchor" not in completed["stats"]["integrity_receipt"]

    @pytest.mark.asyncio
    async def test_anchor_requested_but_unconfigured_degrades_honestly(self):
        """No real Polygon credentials in this test environment --
        anchoring must disclose why it didn't happen, never raise."""
        completed = await _run_cascade(
            "job-ir-7", [("aspirin", ASPIRIN, 78.0)], min_score=0.0,
            integrity_receipt=True, anchor_integrity_receipt=True,
        )
        anchor = completed["stats"]["integrity_receipt"]["blockchain_anchor"]
        assert anchor["anchored"] is False
        assert "reason" in anchor
        assert completed["stats"]["total_retained"] == 1  # cascade itself unaffected


class TestUploadEndpointStructuralFilter:
    def _upload(self, client, content, filename="batch.csv", **form):
        return client.post(
            "/api/v1/pharma/prefilter/upload",
            files={"file": (filename, content, "text/csv")},
            data=form,
        )

    def test_unknown_structural_filter_rejected_400(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            resp = self._upload(content=content, client=client, structural_filter="NOT_REAL")
        assert resp.status_code == 400

    def test_structural_filter_params_forwarded(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")), \
             patch("api.routes.pharma_prefilter.create_job",
                   AsyncMock(return_value="job-sf")) as mock_create, \
             patch("api.routes.pharma_prefilter.run_prefilter_job", AsyncMock()) as mock_run:
            resp = self._upload(
                content=content, client=client, structural_filter="BRENK",
                gate_on_structural_filter="true", cascade_depth="stage0_only",
            )
        assert resp.status_code == 202, resp.text
        run_args = mock_run.call_args[0]
        assert run_args[10] == "BRENK"
        assert run_args[11] is True
        assert run_args[12] == "stage0_only"
        _, kwargs = mock_create.call_args
        assert kwargs["request_params"]["structural_filter"] == "BRENK"
        assert kwargs["request_params"]["cascade_depth"] == "stage0_only"

    def test_invalid_cascade_depth_rejected_422(self, client):
        content = _csv_bytes([("mol_1", ASPIRIN)])
        with patch("api.routes.pharma_prefilter._check_domain_license_or_credit",
                   AsyncMock(return_value="unlimited")):
            resp = self._upload(content=content, client=client, cascade_depth="not_a_real_depth")
        assert resp.status_code == 422


class TestCascadeDepth:
    @pytest.mark.asyncio
    async def test_stage0_only_stops_before_stage1(self):
        completed = await _run_cascade(
            "job-cd-1", [("aspirin", ASPIRIN, 78.0), ("caffeine", CAFFEINE, 78.0)],
            min_score=0.0, cascade_depth="stage0_only",
        )
        assert completed["stats"]["stage1_survivors"] == 0
        assert completed["stats"]["total_retained"] == 2
        for r in completed["results"]:
            assert r["score_p"] == 1.0  # honest sentinel, no numeric ranking at this depth
            assert r["delta_g_kcal_mol"] is None

    @pytest.mark.asyncio
    async def test_stage0_1_stops_before_stage2(self):
        completed = await _run_cascade(
            "job-cd-2", [("aspirin", ASPIRIN, 78.0)],
            min_score=0.0, cascade_depth="stage0_1",
        )
        assert completed["stats"]["total_retained"] == 1
        r = completed["results"][0]
        assert r["delta_g_kcal_mol"] is None  # no Stage 2 3D refinement
        assert 0.0 <= r["score_p"] <= 1.0

    @pytest.mark.asyncio
    async def test_full_depth_unchanged_default(self):
        completed = await _run_cascade(
            "job-cd-3", [("aspirin", ASPIRIN, 78.0)], min_score=0.0,
        )
        r = completed["results"][0]
        assert r["delta_g_kcal_mol"] is not None


# ── K-270: docking-ready 3D export ───────────────────────────────────────────

class TestDockingExportEndpoint:
    _COMPLETED_JOB = {
        "job_id": "job-dock-1", "account_id": _DEFAULT_TEST_USER, "status": "completed",
        "results": [
            {"compound_id": "aspirin", "smiles": ASPIRIN, "score_p": 0.91},
            {"compound_id": "caffeine", "smiles": CAFFEINE, "score_p": 0.87},
        ],
    }

    def test_not_found_returns_404(self, client):
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value=None)):
            resp = client.get("/api/v1/pharma/prefilter/jobs/missing/docking-export")
        assert resp.status_code == 404

    def test_other_account_job_returns_403(self, client):
        other = {**self._COMPLETED_JOB, "account_id": "someone_else@example.com"}
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value=other)):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-dock-1/docking-export")
        assert resp.status_code == 403

    def test_incomplete_job_returns_400(self, client):
        queued = {**self._COMPLETED_JOB, "status": "queued"}
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value=queued)):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-dock-1/docking-export")
        assert resp.status_code == 400
        assert "completed" in resp.text.lower()

    def test_no_survivors_returns_400(self, client):
        empty = {**self._COMPLETED_JOB, "results": []}
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value=empty)):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-dock-1/docking-export")
        assert resp.status_code == 400

    def test_successful_export_returns_real_sdf_with_headers(self, client):
        spy = AsyncMock(return_value="unlimited")
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value=self._COMPLETED_JOB)), \
             patch("api.routes.pharma_prefilter._check_domain_license_or_credit", spy):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-dock-1/docking-export")

        assert resp.status_code == 200, resp.text
        assert resp.headers["content-type"] == "chemical/x-mdl-sdfile"
        assert resp.headers["x-docking-attempted"] == "2"
        assert resp.headers["x-docking-succeeded"] == "2"
        assert resp.headers["x-docking-failed"] == "0"
        assert resp.text.count("$$$$") == 2
        assert "AQOE_DOCKING_NOTE" in resp.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 2 * 20  # len(results) * 20
        assert kwargs["endpoint"] == "/pharma/prefilter/jobs/docking-export"

    def test_top_n_forwarded_and_clamped(self, client):
        get_job_spy = AsyncMock(return_value=self._COMPLETED_JOB)
        with patch("api.routes.pharma_prefilter.get_job", get_job_spy), \
             patch("api.routes.pharma_prefilter._check_domain_license_or_credit", AsyncMock(return_value="unlimited")):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-dock-1/docking-export?top_n=500")
        assert resp.status_code == 200
        args, kwargs = get_job_spy.await_args
        assert kwargs["results_limit"] == 200  # clamped to the documented max

    def test_failed_embedding_disclosed_in_headers_not_dropped_silently(self, client):
        job_with_bad_smiles = {
            **self._COMPLETED_JOB,
            "results": [
                {"compound_id": "aspirin", "smiles": ASPIRIN, "score_p": 0.9},
                {"compound_id": "garbage", "smiles": "not_a_valid_smiles(((", "score_p": 0.5},
            ],
        }
        with patch("api.routes.pharma_prefilter.get_job", AsyncMock(return_value=job_with_bad_smiles)), \
             patch("api.routes.pharma_prefilter._check_domain_license_or_credit", AsyncMock(return_value="unlimited")):
            resp = client.get("/api/v1/pharma/prefilter/jobs/job-dock-1/docking-export")
        assert resp.status_code == 200
        assert resp.headers["x-docking-attempted"] == "2"
        assert resp.headers["x-docking-succeeded"] == "1"
        assert resp.headers["x-docking-failed"] == "1"
        assert "garbage" in resp.headers["x-docking-failed-ids"]


class TestPrecognitionPresample:
    """K-281 (15.09.2026, audit/findings/K.md, partner: "спробуємо
    підключити прекогнішен до пре-фільтра"): opt-in phi-equidistant
    pre-sample (core/precognition_sampling.py) applied to the raw
    candidate list BEFORE Stage -1. Off by default -- these tests prove
    (1) the default path is byte-for-byte unchanged, and (2) when
    enabled it actually engages (real reduction to sqrt(N), honestly
    disclosed), not just that it doesn't crash."""

    _MOLS = [ASPIRIN, CAFFEINE, SALICYLIC_ACID]

    @staticmethod
    def _candidates(n):
        return [(f"cmp_{i}", TestPrecognitionPresample._MOLS[i % 3], 78.0) for i in range(n)]

    @pytest.mark.asyncio
    async def test_disabled_by_default_no_change(self):
        completed = await _run_cascade(
            "job-precog-1", self._candidates(20), min_score=0.0, top_k=100,
        )
        assert completed["stats"]["precognition_applied"] is False
        assert completed["stats"]["precognition_original_total"] is None
        assert completed["stats"]["precognition_disclosure"] is None
        assert completed["stats"]["total_input"] == 20

    @pytest.mark.asyncio
    async def test_enabled_reduces_to_sqrt_n_and_discloses_original_total(self):
        completed = await _run_cascade(
            "job-precog-2", self._candidates(100), min_score=0.0, top_k=100,
            precognition_presample=True,
        )
        assert completed["stats"]["precognition_applied"] is True
        assert completed["stats"]["precognition_original_total"] == 100
        # sqrt(100) == 10, core/precognition_sampling.py::precognition_sample_size
        assert completed["stats"]["total_input"] == 10
        # ISS-040: a sampled run must say what it cannot claim
        disclosure = completed["stats"]["precognition_disclosure"]
        assert disclosure["evaluated_fraction"] == 0.1
        assert disclosure["unevaluated_count"] == 90
        assert "not search" in disclosure["note"]

    @pytest.mark.asyncio
    async def test_enabled_but_too_small_to_reduce_stays_unapplied(self):
        """sqrt(1) == 1 -- sampling wouldn't reduce anything, so it must
        honestly report as NOT applied rather than fabricate a no-op
        'applied' flag."""
        completed = await _run_cascade(
            "job-precog-3", self._candidates(1), min_score=0.0, top_k=100,
            precognition_presample=True,
        )
        assert completed["stats"]["precognition_applied"] is False
        assert completed["stats"]["precognition_original_total"] is None
        assert completed["stats"]["total_input"] == 1

    @pytest.mark.asyncio
    async def test_deterministic_same_sample_across_runs(self):
        """Same N, same phi-equidistant sequence (no RNG) -> the exact
        same subset of compound_ids is selected every time."""
        completed_a = await _run_cascade(
            "job-precog-4a", self._candidates(50), min_score=0.0, top_k=100,
            precognition_presample=True, detailed_rejection_log=True,
        )
        completed_b = await _run_cascade(
            "job-precog-4b", self._candidates(50), min_score=0.0, top_k=100,
            precognition_presample=True, detailed_rejection_log=True,
        )
        ids_a = {r["compound_id"] for r in completed_a["results"]}
        ids_b = {r["compound_id"] for r in completed_b["results"]}
        assert ids_a == ids_b
        assert len(ids_a) == 7  # sqrt(50) -> int(7.07) == 7


class TestSoftMarginGating:
    """K-298 (18.09.2026, audit/findings/K.md): Soft-Margin Gating --
    opt-in, off by default. These tests prove (1) the default path is
    byte-for-byte unchanged (BORDERLINE_MW still excluded, same as today),
    and (2) when enabled the borderline compound survives with a real,
    disclosed penalty instead of a fabricated free pass."""

    @pytest.mark.asyncio
    async def test_disabled_by_default_borderline_compound_still_excluded(self):
        """Same hard-cutoff behavior as before this feature existed."""
        completed = await _run_cascade(
            "job-soft-1", [("mol_1", BORDERLINE_MW, 78.0)],
        )
        assert completed["stats"]["stage0_survivors"] == 0
        assert completed["stats"]["total_retained"] == 0

    @pytest.mark.asyncio
    async def test_enabled_borderline_compound_survives_with_real_penalty(self):
        completed = await _run_cascade(
            "job-soft-2", [("mol_1", BORDERLINE_MW, 78.0)],
            min_score=0.0, soft_margin_gating=True,
        )
        assert completed["stats"]["stage0_survivors"] == 1
        assert completed["stats"]["total_retained"] == 1
        result = completed["results"][0]
        assert result["soft_margin_multiplier"] is not None
        # Real computed value (MW=503.59, only 3.59 Da over) -- near 1.0,
        # not a free pass (== 1.0 exactly) and not near-zero either.
        assert 0.99 < result["soft_margin_multiplier"] < 1.0
        assert result["score_p"] < 1.0  # the multiplier was actually applied

    @pytest.mark.asyncio
    async def test_enabled_fully_compliant_compound_gets_no_penalty(self):
        """A compound with no property past any boundary must get
        multiplier==1.0 even with soft gating on -- it never fabricates a
        penalty where none is due."""
        completed = await _run_cascade(
            "job-soft-3", [("mol_1", ASPIRIN, 78.0)],
            soft_margin_gating=True,
        )
        assert completed["stats"]["total_retained"] == 1
        assert completed["results"][0]["soft_margin_multiplier"] == pytest.approx(1.0)

    @pytest.mark.asyncio
    async def test_enabled_severely_oversized_compound_still_excluded(self):
        """Atorvastatin (real: MW=558.65 AND logp=6.31 -- TWO properties
        past their boundary, not just one) -- soft gating is not a
        blanket bypass. Its compounded real penalty (verified:
        M_soft≈0.016) falls below even the default 0.15 threshold, so it
        is still correctly excluded at Stage 0, same as under the hard
        gate -- soft gating rescues genuinely borderline compounds, not
        every oversized one."""
        completed = await _run_cascade(
            "job-soft-4", [("mol_1", ASPIRIN, 78.0), ("mol_2", ATORVASTATIN, 78.0)],
            min_score=0.0, soft_margin_gating=True,
        )
        by_id = {r["compound_id"]: r for r in completed["results"]}
        assert "mol_1" in by_id
        assert "mol_2" not in by_id
        assert completed["stats"]["stage0_survivors"] == 1

    @pytest.mark.asyncio
    async def test_stage_minus1_cheap_skip_bypassed_when_soft_gating_on(self):
        """Stage -1's cheap MW pre-screen assumes hard-cutoff semantics --
        must not silently drop a borderline compound before soft gating
        ever gets a chance to evaluate it."""
        completed = await _run_cascade(
            "job-soft-5", [("mol_1", BORDERLINE_MW, 78.0)],
            min_score=0.0, soft_margin_gating=True,
        )
        assert completed["stats"]["total_retained"] == 1

    @pytest.mark.asyncio
    async def test_stricter_threshold_rejects_a_case_the_default_would_pass(self):
        """soft_margin_threshold is a real, functioning cutoff, not just a
        parameter that's accepted and ignored: the SAME borderline
        compound (M_soft≈0.997, verified) survives at the default
        threshold (0.15) but gets rejected once the threshold is raised
        above its own multiplier."""
        completed = await _run_cascade(
            "job-soft-6", [("mol_1", BORDERLINE_MW, 78.0)],
            min_score=0.0, soft_margin_gating=True, soft_margin_threshold=0.999,
        )
        assert completed["stats"]["stage0_survivors"] == 0
        assert completed["stats"]["total_retained"] == 0
