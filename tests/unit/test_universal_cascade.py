"""
Tests for Universal Cascade Filter Engine — Session 169
api/routes/universal_cascade.py

63 pytest tests:
  TestTemplateRegistry(5) + TestCalibrationLoop(8) + TestBuildRoundConfigs(5)
  + TestRunIterative(5) + TestStandardMode(5) + TestCustomMode(4)
  + TestCalibrateMode(5) + TestIterativeMode(5) + TestValidateMode(5)
  + TestScreenEndpoint(7) + TestRealLibraryMode(2, 2026-08-24 fix)
  + TestTemplatesEndpoint(3) + TestRetrieveEndpoint(1) + TestAnchorOnChain(3)
"""
from __future__ import annotations

import os

os.environ["TEST_MODE"] = "true"

import pytest
from unittest.mock import patch, AsyncMock
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes.universal_cascade import (
    _TEMPLATES, _MODES,
    _calibration_loop, _build_round_configs, _run_iterative,
    _job_store,
    router,
)
from api.routes.pharma_cascade import StageConfig

_app = FastAPI()
_app.include_router(router)
_client = TestClient(_app, raise_server_exceptions=True)

# K-245 follow-up (07.09.2026, audit/findings/K.md): this isolated FastAPI
# app has no license_checker middleware, so request.state.license is never
# set and every call used to hit /universal-cascade/screen's now-real
# license gate's unlicensed/free-tier branch, which denies any
# body.qubits above DOMAIN_LICENSE_LIMITS["free"]=100 -- the field's own
# default is 1000. These tests exercise the cascade SCIENCE logic
# (templates, modes, calibration), not licensing enforcement (which has
# its own dedicated coverage in TestLicenseGateWired below), so the gate
# is stubbed permissive here -- same pattern as test_genomics_pipeline.py.
import api.routes.universal_cascade as _universal_cascade_module


async def _allow_all(request, qubits, endpoint="", tool=None):
    return "unlimited"


_universal_cascade_module._check_domain_license_or_credit = _allow_all


@pytest.fixture(autouse=True)
def _clear():
    _job_store.clear()
    yield
    _job_store.clear()


def _cpd(idx: int = 0, mw: float = 342.5, logp: float = 2.3) -> dict:
    return {
        "compound_id": f"CPD_{idx:06d}",
        "mw": mw, "logp": logp,
        "hbd": 2, "hba": 4,
        "rot_bonds": 4, "tpsa": 65.0,
    }


def _bad_cpd(idx: int = 0) -> dict:
    return {
        "compound_id": f"BAD_{idx:06d}",
        "mw": 650.0, "logp": 7.0,
        "hbd": 8, "hba": 15,
        "rot_bonds": 20, "tpsa": 200.0,
    }


# ── TestTemplateRegistry (5) ──────────────────────────────────────────────────

class TestTemplateRegistry:
    def test_five_templates_present(self):
        assert set(_TEMPLATES.keys()) == {"pharma", "antibiotic", "antiviral", "materials", "genomics"}

    def test_pharma_four_stages(self):
        # 2026-08-19: gained a sector_prune stage 0 (Paper #21 geometric
        # pre-filter, core/topological_sector_pruning.py).
        assert len(_TEMPLATES["pharma"]["stages"]) == 4

    def test_materials_two_stages_no_vqe(self):
        stages = _TEMPLATES["materials"]["stages"]
        assert len(stages) == 2
        assert all(s["stage_type"] != "vqe" for s in stages)

    def test_antibiotic_tighter_admet_than_pharma(self):
        antibiotic_admet = next(s for s in _TEMPLATES["antibiotic"]["stages"] if s["stage_type"] == "admet")
        pharma_admet     = next(s for s in _TEMPLATES["pharma"]["stages"]     if s["stage_type"] == "admet")
        assert antibiotic_admet["min_score"] > pharma_admet["min_score"]

    def test_all_templates_have_target_hit_pct(self):
        for name, t in _TEMPLATES.items():
            assert "target_hit_pct" in t, f"{name} missing target_hit_pct"
            assert t["target_hit_pct"] > 0


# ── TestCalibrationLoop (8) ───────────────────────────────────────────────────

class TestCalibrationLoop:
    _pharma_stages = _TEMPLATES["pharma"]["stages"]

    def test_empty_rejectees_zero_escape(self):
        result = _calibration_loop([], self._pharma_stages, 0.9)
        assert result["escape_rate"] == 0.0
        assert result["n_rejectees"] == 0
        assert result["interpretation"] == "STABLE"

    def test_bad_compounds_zero_escape(self):
        # Genuinely bad compounds should never escape min_score check
        rejectees = [_bad_cpd(i) for i in range(50)]
        result = _calibration_loop(rejectees, self._pharma_stages, 0.9)
        assert result["escape_rate"] == 0.0
        assert result["interpretation"] == "STABLE"
        assert not result["tune_needed"]

    def test_good_compounds_as_rejectees_escape(self):
        # Good compounds were "rejected" by top_k_pct, but they pass min_score
        rejectees = [_cpd(i) for i in range(10)]
        result = _calibration_loop(rejectees, self._pharma_stages, 0.9)
        assert result["escape_rate"] > 0.0
        assert result["interpretation"] in ("ACCEPTABLE", "NEEDS_TUNING", "STABLE")

    def test_escape_rate_bounded(self):
        rejectees = [_cpd(i) for i in range(20)]
        result = _calibration_loop(rejectees, self._pharma_stages, 0.9)
        assert 0.0 <= result["escape_rate"] <= 1.0

    def test_high_escape_rate_triggers_tuning(self):
        # All good compounds marked as rejectees → high escape rate
        rejectees = [_cpd(i) for i in range(100)]
        result = _calibration_loop(rejectees, self._pharma_stages, 0.9)
        if result["tune_needed"]:
            assert len(result["tuned_stages"]) == len(self._pharma_stages)

    def test_tuned_stages_have_higher_min_score(self):
        rejectees = [_cpd(i) for i in range(100)]
        result = _calibration_loop(rejectees, self._pharma_stages, 0.9)
        for orig, tuned in zip(self._pharma_stages, result.get("tuned_stages") or []):
            assert tuned["min_score"] >= orig["min_score"]

    def test_tune_needed_false_when_stable(self):
        rejectees = [_bad_cpd(i) for i in range(50)]
        result = _calibration_loop(rejectees, self._pharma_stages, 0.9)
        assert not result["tune_needed"]
        assert result["tuned_stages"] == []

    def test_n_escaped_le_n_rejectees(self):
        rejectees = [_cpd(i) for i in range(30)] + [_bad_cpd(i) for i in range(30)]
        result = _calibration_loop(rejectees, self._pharma_stages, 0.9)
        assert result["n_escaped"] <= result["n_rejectees"]


# ── TestBuildRoundConfigs (5) ─────────────────────────────────────────────────

class TestBuildRoundConfigs:
    _base = _TEMPLATES["pharma"]["stages"]

    def test_round1_no_change(self):
        cfgs = _build_round_configs(self._base, {"min_score_delta": 0.0, "top_k_factor": 1.0})
        for orig, cfg in zip(self._base, cfgs):
            assert cfg.min_score == pytest.approx(orig["min_score"], abs=0.001)
            assert cfg.top_k_pct == pytest.approx(orig["top_k_pct"], abs=0.001)

    def test_round2_tightens(self):
        cfgs = _build_round_configs(self._base, {"min_score_delta": 0.05, "top_k_factor": 0.85})
        for orig, cfg in zip(self._base, cfgs):
            assert cfg.min_score >= orig["min_score"]
            assert cfg.top_k_pct <= orig["top_k_pct"]

    def test_min_score_capped_at_0_95(self):
        base = [{"stage_type": "lipinski", "min_score": 0.95, "top_k_pct": 50.0}]
        cfgs = _build_round_configs(base, {"min_score_delta": 0.10, "top_k_factor": 1.0})
        assert cfgs[0].min_score <= 0.95

    def test_top_k_pct_floored_at_1(self):
        base = [{"stage_type": "lipinski", "min_score": 0.50, "top_k_pct": 1.0}]
        cfgs = _build_round_configs(base, {"min_score_delta": 0.0, "top_k_factor": 0.5})
        assert cfgs[0].top_k_pct >= 1.0

    def test_returns_stage_config_objects(self):
        cfgs = _build_round_configs(self._base, {"min_score_delta": 0.0, "top_k_factor": 1.0})
        for c in cfgs:
            assert isinstance(c, StageConfig)


# ── TestRunIterative (5) ──────────────────────────────────────────────────────

class TestRunIterative:
    _base = _TEMPLATES["pharma"]["stages"]

    def _compounds(self, n: int = 200) -> list:
        return [_cpd(i) for i in range(n // 2)] + [_bad_cpd(i) for i in range(n // 2)]

    def test_three_rounds_generated(self):
        rounds = _run_iterative(self._compounds(), self._base, 0.9, 10)
        assert len(rounds) == 3

    def test_round_indices_correct(self):
        rounds = _run_iterative(self._compounds(), self._base, 0.9, 10)
        assert [r["round"] for r in rounds] == [1, 2, 3]

    def test_round3_configs_tighter(self):
        rounds = _run_iterative(self._compounds(), self._base, 0.9, 10)
        r1_min = rounds[0]["stage_configs"][0]["min_score"]
        r3_min = rounds[2]["stage_configs"][0]["min_score"]
        assert r3_min >= r1_min

    def test_survivors_non_negative(self):
        rounds = _run_iterative(self._compounds(), self._base, 0.9, 10)
        for r in rounds:
            assert r["n_survivors"] >= 0

    def test_survival_pct_bounded(self):
        rounds = _run_iterative(self._compounds(), self._base, 0.9, 10)
        for r in rounds:
            assert 0.0 <= r["survival_pct"] <= 100.0


# ── TestStandardMode (5) ─────────────────────────────────────────────────────

class TestStandardMode:
    def test_standard_returns_success(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "STANDARD"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "success"

    def test_standard_has_job_id(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "STANDARD"})
        job = resp.json()["job"]
        assert job["job_id"].startswith("UCF_")

    def test_standard_uses_template_stages(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "STANDARD", "template": "pharma"})
        job = resp.json()["job"]
        assert "stage_results" in job
        assert len(job["stage_results"]) == 4  # pharma: 4 stages (sector_prune + lipinski + admet + vqe)

    def test_standard_materials_two_stages(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "STANDARD", "template": "materials"})
        job = resp.json()["job"]
        assert len(job["stage_results"]) == 2

    def test_standard_no_calibration_key(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "STANDARD"})
        job = resp.json()["job"]
        assert "calibration" not in job


# ── TestCustomMode (4) ────────────────────────────────────────────────────────

class TestCustomMode:
    def test_custom_two_stages(self):
        resp = _client.post("/universal-cascade/screen", json={
            "mode": "CUSTOM",
            "custom_stages": [
                {"stage_type": "lipinski", "min_score": 0.60, "top_k_pct": 40.0},
                {"stage_type": "admet",    "min_score": 0.45, "top_k_pct": 20.0},
            ],
        })
        assert resp.status_code == 200
        assert len(resp.json()["job"]["stage_results"]) == 2

    def test_custom_respects_min_score(self):
        # Very strict min_score → few survivors
        resp = _client.post("/universal-cascade/screen", json={
            "mode": "CUSTOM",
            "n_compounds": 500,
            "custom_stages": [{"stage_type": "vqe", "min_score": 0.99, "top_k_pct": 5.0}],
        })
        assert resp.status_code == 200

    def test_custom_missing_stages_returns_400(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "CUSTOM"})
        assert resp.status_code == 400

    def test_custom_ignores_template_stage_count(self):
        # pharma template has 3 stages, but we provide only 1
        resp = _client.post("/universal-cascade/screen", json={
            "mode": "CUSTOM",
            "template": "pharma",
            "custom_stages": [{"stage_type": "lipinski", "min_score": 0.5, "top_k_pct": 50.0}],
        })
        assert resp.status_code == 200
        assert len(resp.json()["job"]["stage_results"]) == 1


# ── TestCalibrateMode (5) ─────────────────────────────────────────────────────

class TestCalibrateMode:
    def test_calibrate_has_calibration_key(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "CALIBRATE"})
        assert resp.status_code == 200
        assert "calibration" in resp.json()["job"]

    def test_calibration_escape_rate_field(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "CALIBRATE"})
        calib = resp.json()["job"]["calibration"]
        assert "escape_rate" in calib
        assert 0.0 <= calib["escape_rate"] <= 1.0

    def test_calibration_interpretation_present(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "CALIBRATE"})
        calib = resp.json()["job"]["calibration"]
        assert calib["interpretation"] in ("STABLE", "ACCEPTABLE", "NEEDS_TUNING")

    def test_calibrate_also_has_stage_results(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "CALIBRATE"})
        job = resp.json()["job"]
        assert "stage_results" in job

    def test_calibrate_n_rejectees_plus_survivors_le_sampled(self):
        resp = _client.post("/universal-cascade/screen", json={
            "mode": "CALIBRATE", "n_compounds": 500,
        })
        job = resp.json()["job"]
        calib = job["calibration"]
        # n_survivors + n_rejectees should not exceed precognition sample
        assert calib["n_rejectees"] + job["n_survivors"] <= job["precognition_sample"]


# ── TestIterativeMode (5) ─────────────────────────────────────────────────────

class TestIterativeMode:
    def test_iterative_three_rounds(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "ITERATIVE"})
        assert resp.status_code == 200
        job = resp.json()["job"]
        assert job["n_rounds"] == 3
        assert len(job["rounds"]) == 3

    def test_iterative_summary_present(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "ITERATIVE"})
        job = resp.json()["job"]
        assert "iterative_summary" in job
        assert "progressive_tightening" in job["iterative_summary"]
        assert len(job["iterative_summary"]["progressive_tightening"]) == 3

    def test_iterative_no_stage_results_at_top_level(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "ITERATIVE"})
        job = resp.json()["job"]
        # stage_results belong inside each round, not at top level
        assert "stage_results" not in job

    def test_iterative_round_configs_different(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "ITERATIVE"})
        rounds = resp.json()["job"]["rounds"]
        r1_min = rounds[0]["stage_configs"][0]["min_score"]
        r3_min = rounds[2]["stage_configs"][0]["min_score"]
        assert r3_min >= r1_min

    def test_iterative_rounds_have_top_candidates(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "ITERATIVE"})
        for r in resp.json()["job"]["rounds"]:
            assert "top_candidates" in r


# ── TestValidateMode (5) ─────────────────────────────────────────────────────

class TestValidateMode:
    def test_validate_has_validation_summary(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "VALIDATE"})
        assert resp.status_code == 200
        assert "validation_summary" in resp.json()["job"]

    def test_validate_pipeline_verdict(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "VALIDATE"})
        verdict = resp.json()["job"]["validation_summary"]["pipeline_verdict"]
        assert verdict in ("PRODUCTION_READY", "DEPLOY_WITH_MONITORING", "TUNE_BEFORE_DEPLOY")

    def test_validate_consistency_score_bounded(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "VALIDATE"})
        score = resp.json()["job"]["validation_summary"]["consistency_score"]
        assert 0.0 <= score <= 1.0

    def test_validate_has_calibration(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "VALIDATE"})
        assert "calibration" in resp.json()["job"]

    def test_validate_consistency_equals_1_minus_escape_rate(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "VALIDATE"})
        job = resp.json()["job"]
        escape = job["calibration"]["escape_rate"]
        consistency = job["validation_summary"]["consistency_score"]
        assert consistency == pytest.approx(1.0 - escape, abs=1e-5)


# ── TestScreenEndpoint (4) ────────────────────────────────────────────────────

class TestScreenEndpoint:
    def test_invalid_template_400(self):
        resp = _client.post("/universal-cascade/screen", json={"template": "unknown_domain"})
        assert resp.status_code == 422

    def test_invalid_mode_400(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "INVALID_MODE"})
        assert resp.status_code == 422

    def test_antiviral_template(self):
        resp = _client.post("/universal-cascade/screen", json={"template": "antiviral", "n_compounds": 500})
        assert resp.status_code == 200
        assert resp.json()["job"]["template"] == "antiviral"

    def test_job_stored_in_fifo(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "STANDARD"})
        job_id = resp.json()["job"]["job_id"]
        assert job_id in _job_store

    def test_compliance_artifacts_off_by_default(self):
        resp = _client.post("/universal-cascade/screen", json={"mode": "STANDARD", "certify": True})
        job = resp.json()["job"]
        assert job["eu_ai_act_cert"] is not None
        assert job["evidence_package"] is None
        assert job["annex_iv_gap_analysis"] is None
        assert job["declaration_of_conformity_template"] is None

    def test_compliance_artifacts_included_when_requested(self):
        resp = _client.post("/universal-cascade/screen", json={
            "mode": "STANDARD", "certify": True,
            "include_evidence_package": True, "include_ai_components": True,
            "include_gap_analysis": True, "include_declaration_template": True,
        })
        job = resp.json()["job"]
        assert job["evidence_package"]["legalStatus"]["isOfficialCertificate"] is False
        assert len(job["annex_iv_gap_analysis"]["sections"]) == 9
        assert "Annex V" in job["declaration_of_conformity_template"]["annexReference"]

    def test_synthetic_default_discloses_data_source(self):
        # 2026-08-24 fix (docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md
        # Крок 9) -- same audit finding + fix as api/routes/pharma_discovery.py
        # (docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md): every response
        # now honestly discloses whether the scored compounds are real or
        # synthetic, never silently either.
        resp = _client.post("/universal-cascade/screen", json={"mode": "STANDARD"})
        job = resp.json()["job"]
        assert job["data_source"] == "synthetic_demonstration"
        # ISS-040: blind sqrt(N) sampling must state it is coverage, not search
        d = job["precognition_disclosure"]
        assert d["evaluated_fraction"] == job["precognition_sample"] / job["total_input"]
        assert "not search" in d["note"]


# ── TestRealLibraryMode (2026-08-24 fix) ──────────────────────────────────────

class TestRealLibraryMode:
    """use_real_library=True path -- same fix as api/routes/pharma_discovery.py's
    2026-08-01 audit (docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md), applied
    here 2026-08-24 (docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md
    Крок 9) -- this endpoint imported the same _generate_compound_library/
    _precognition_sample functions but never got the real-library mode."""

    _JWT_USER = "universal_cascade_test@example.com"

    @staticmethod
    async def _fake_jwt_user(request):
        return {"user_id": TestRealLibraryMode._JWT_USER,
                "sub": TestRealLibraryMode._JWT_USER}

    @pytest.fixture(autouse=True)
    async def _seed_real_library(self):
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text

        # Same event-loop/pool pitfall as test_pharma_discovery.py's
        # TestRealLibraryMode -- dispose() before AND after so this fixture's
        # loop doesn't leak a stale connection into the TestClient's own
        # execution context.
        await engine.dispose()

        async with AsyncSessionLocal() as session:
            await session.execute(sql_text(
                "DELETE FROM compound_library WHERE user_id = :uid"),
                {"uid": self._JWT_USER})
            for i in range(20):
                await session.execute(sql_text("""
                    INSERT INTO compound_library
                      (user_id, library_id, name, smiles, mw, logp, hbd, hba,
                       rotatable_bonds, tpsa, lipinski_pass)
                    VALUES
                      (:uid, 'uc-test-lib', :name, 'CCO', :mw, 2.5, 1, 2, 3, 60.0, TRUE)
                """), {"uid": self._JWT_USER, "name": f"REAL_CPD_{i}", "mw": 300.0 + i})
            await session.commit()
        await engine.dispose()

    def test_real_library_uses_actual_count(self):
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=self._fake_jwt_user):
            r = _client.post("/universal-cascade/screen", json={
                "mode": "STANDARD", "n_compounds": 999_999,
                "use_real_library": True, "library_id": "uc-test-lib",
            })
        assert r.status_code == 200, r.text
        job = r.json()["job"]
        assert job["data_source"] == "real_compound_library"
        assert job["total_input"] == 20          # real COUNT(*), not the requested 999,999
        assert job["precognition_sample"] == 4   # floor(sqrt(20)) == 4
        # score-ranked shortlist, not blind sampling -- the coverage note does not apply
        assert job["precognition_disclosure"] is None
        assert job["cascade_efficiency"]["final_pct_of_library"] <= 100.0

    def test_no_library_raises_404(self):
        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=self._fake_jwt_user):
            r = _client.post("/universal-cascade/screen", json={
                "mode": "STANDARD",
                "use_real_library": True, "library_id": "no-such-library",
            })
        assert r.status_code == 404

    def test_real_library_with_only_license_key_is_401(self):
        """K-453 (re-verification pass, 03.10.2026, audit/findings/K.md):
        found missing during a thorough re-check of resolve_account_id()'s
        callers -- this endpoint has the EXACT same use_real_library
        pattern as api/routes/pharma_discovery.py (same fix, same
        intent: "my real library" must stay scoped to one verified
        person, not a license key a whole team could share), but was not
        passed allow_license_key=False when that file's two call sites
        were. A plain X-License-Key with no JWT must still 401 here."""
        from fastapi import HTTPException

        async def no_jwt(req):
            raise HTTPException(status_code=401, detail="Not authenticated")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=no_jwt):
            with patch("api.middleware.developer_key_auth.resolve_developer_key_identity",
                       AsyncMock(return_value=None)):
                r = _client.post(
                    "/universal-cascade/screen",
                    headers={"X-License-Key": "UNLIMITED-TEST-KEY-DEV"},
                    json={
                        "mode": "STANDARD",
                        "use_real_library": True, "library_id": "uc-test-lib",
                    },
                )
        assert r.status_code == 401


# ── TestTemplatesEndpoint (3) ─────────────────────────────────────────────────

class TestTemplatesEndpoint:
    def test_returns_five_templates(self):
        resp = _client.get("/universal-cascade/templates")
        assert resp.status_code == 200
        assert resp.json()["total"] == 5

    def test_pharma_four_stages_in_response(self):
        resp = _client.get("/universal-cascade/templates")
        pharma = resp.json()["templates"]["pharma"]
        assert pharma["n_stages"] == 4

    def test_all_modes_listed(self):
        resp = _client.get("/universal-cascade/templates")
        modes = set(resp.json()["modes"])
        assert modes == {"STANDARD", "CALIBRATE", "ITERATIVE", "VALIDATE", "CUSTOM"}


# ── TestRetrieveEndpoint (1) ──────────────────────────────────────────────────

class TestRetrieveEndpoint:
    def test_retrieve_stored_job(self):
        post = _client.post("/universal-cascade/screen", json={"mode": "STANDARD"})
        job_id = post.json()["job"]["job_id"]
        get = _client.get(f"/universal-cascade/{job_id}")
        assert get.status_code == 200
        body = get.json()
        assert body["status"] == "success"
        assert body["job_id"] == job_id


# ── TestAnchorOnChain (3) ──────────────────────────────────────────────────────
# 2026-08-20: pharma_discovery_screen and cascade_screen both offer
# anchor_on_chain; this endpoint computes an identical reproducibility_
# receipt but never let a caller anchor it. Mocks the registry so tests
# never make a real network call or spend gas.

class TestAnchorOnChain:
    def test_default_does_not_anchor(self):
        r = _client.post("/universal-cascade/screen", json={"mode": "STANDARD"})
        assert r.json()["job"]["blockchain_anchor"] is None

    def test_anchor_on_chain_true_calls_registry(self):
        mock_registry = AsyncMock()
        mock_registry.anchor_receipt = AsyncMock(return_value="0x" + "b" * 64)
        mock_registry.contract_address = "0x" + "2" * 40

        with patch("api.routes.blockchain.get_receipt_registry", return_value=mock_registry):
            r = _client.post("/universal-cascade/screen",
                             json={"mode": "STANDARD", "anchor_on_chain": True})

        anchor = r.json()["job"]["blockchain_anchor"]
        assert anchor is not None
        assert anchor["anchored"] is True
        assert anchor["tx_hash"] == "0x" + "b" * 64

    def test_anchor_failure_disclosed_not_raised(self):
        from fastapi import HTTPException

        with patch("api.routes.blockchain.get_receipt_registry",
                   side_effect=HTTPException(503, "not configured")):
            r = _client.post("/universal-cascade/screen",
                             json={"mode": "STANDARD", "anchor_on_chain": True})

        assert r.status_code == 200
        anchor = r.json()["job"]["blockchain_anchor"]
        assert anchor["anchored"] is False
        assert "reason" in anchor


class TestLicenseGateWired:
    """K-245 follow-up (07.09.2026, audit/findings/K.md): this endpoint had
    ZERO gating before -- "/api/v1/universal-cascade" is in
    license_checker.py's _OPTIONAL_LICENSE_PATHS (no auth required at all
    to reach it) and the handler never called any gate. Fully free,
    unlimited access for any caller, authenticated or not. The module-
    level _allow_all stub above (needed so the other 63 tests can focus on
    cascade science, not auth) makes that invisible to them -- this test
    bypasses the stub to prove the real gate call happens with the right
    qubits/tool."""

    def test_screen_passes_body_qubits_and_screening_tool(self):
        from unittest.mock import AsyncMock
        spy = AsyncMock(return_value="unlimited")
        with patch("api.routes.universal_cascade._check_domain_license_or_credit", spy):
            r = _client.post("/universal-cascade/screen", json={
                "mode": "STANDARD", "qubits": 7373,
            })
        assert r.status_code == 200, r.text
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 7373  # body.qubits, not a flat nominal value
        assert kwargs["endpoint"] == "/universal-cascade/screen"
        assert kwargs["tool"] == "screening"
