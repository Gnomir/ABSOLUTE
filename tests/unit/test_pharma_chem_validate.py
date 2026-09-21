"""
Tests for Pharma-Chem Blind Validation Pipeline — Session 168
api/routes/pharma_chem_validate.py

54 pytest tests:
  TestStatFunctions(18) + TestMoleculeHelpers(4) + TestPropertyMetrics(5)
  + TestPerClassMetrics(3) + TestLipinskiValidation(3) + TestOverallScore(3)
  + TestVerdict(3) + TestValidationEndpoint(5) + TestDatasetEndpoint(2) + TestRetrieveEndpoint(1)
  + TestAbInitioHomoLumoOptIn(7, K-364, 3 skipped without pyscf)
"""
from __future__ import annotations

import math
import os

os.environ["TEST_MODE"] = "true"

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes.pharma_chem_validate import (
    _rmse, _mae, _mean_error, _pearson_r, _spearman_r, _metric_rating,
    _mean_en_for_formula, _n_electrons_for_formula,
    _property_metrics, _per_class_metrics, _lipinski_validation,
    _overall_score, _verdict,
    _REFERENCE_DATASET, _val_store,
    get_property_confidence, _cached_property_ratings,
    _run_molecule_blind, _get_engine,
    router,
)
from api.routes import pharma_chem_validate

_app = FastAPI()


@_app.middleware("http")
async def _fake_license(request, call_next):
    # 2026-08-08: /pharma-chem/validate now gates on request.state.license
    # (free/credit-tier fallback, api/routes/pharma_chem.py::_gate_free_tier)
    # — this bare-router test app has no license_checker middleware, so
    # simulate an always-licensed caller to keep these tests focused on
    # the validation pipeline rather than auth plumbing.
    request.state.license = {"tier": "unlimited"}
    return await call_next(request)


_app.include_router(router)
_client = TestClient(_app, raise_server_exceptions=True)


@pytest.fixture(autouse=True)
def _clear_store():
    _val_store.clear()
    yield
    _val_store.clear()


# ── TestStatFunctions (18) ────────────────────────────────────────────────────

class TestStatFunctions:

    # _rmse (3)
    def test_rmse_perfect(self):
        assert _rmse([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) == pytest.approx(0.0, abs=1e-9)

    def test_rmse_known_value(self):
        # errors [1, 0, -1] → RMSE = sqrt(2/3) ≈ 0.8165
        result = _rmse([2.0, 2.0, 2.0], [1.0, 2.0, 3.0])
        assert result == pytest.approx(math.sqrt(2 / 3), rel=1e-6)

    def test_rmse_empty_returns_nan(self):
        assert math.isnan(_rmse([], []))

    # _mae (2)
    def test_mae_perfect(self):
        assert _mae([1.0, 2.0], [1.0, 2.0]) == pytest.approx(0.0, abs=1e-9)

    def test_mae_known_value(self):
        # errors |2-1|=1, |2-3|=1 → MAE = 1.0
        assert _mae([2.0, 2.0], [1.0, 3.0]) == pytest.approx(1.0, rel=1e-6)

    # _mean_error (2)
    def test_mean_error_over_prediction(self):
        # predict 2.0, known 1.0 → mean error +1.0 (over-prediction)
        result = _mean_error([2.0, 2.0], [1.0, 1.0])
        assert result == pytest.approx(1.0, rel=1e-6)

    def test_mean_error_under_prediction(self):
        result = _mean_error([0.0, 0.0], [1.0, 1.0])
        assert result == pytest.approx(-1.0, rel=1e-6)

    # _pearson_r (4)
    def test_pearson_r_perfect_positive(self):
        x = [1.0, 2.0, 3.0, 4.0, 5.0]
        assert _pearson_r(x, x) == pytest.approx(1.0, rel=1e-6)

    def test_pearson_r_perfect_negative(self):
        x = [1.0, 2.0, 3.0]
        neg = [3.0, 2.0, 1.0]
        assert _pearson_r(x, neg) == pytest.approx(-1.0, rel=1e-6)

    def test_pearson_r_uncorrelated(self):
        # constant predicted → NaN (zero std)
        result = _pearson_r([1.0, 1.0, 1.0], [1.0, 2.0, 3.0])
        assert math.isnan(result)

    def test_pearson_r_single_point_nan(self):
        assert math.isnan(_pearson_r([1.0], [1.0]))

    # _spearman_r (4)
    def test_spearman_r_perfect_positive(self):
        x = [1.0, 2.0, 3.0, 4.0]
        assert _spearman_r(x, x) == pytest.approx(1.0, rel=1e-6)

    def test_spearman_r_perfect_negative(self):
        x = [1.0, 2.0, 3.0]
        neg = [3.0, 2.0, 1.0]
        assert _spearman_r(x, neg) == pytest.approx(-1.0, rel=1e-6)

    def test_spearman_r_partial_correlation(self):
        # 3 items, 1 rank swap → moderate Spearman
        r = _spearman_r([1.0, 3.0, 2.0], [1.0, 2.0, 3.0])
        assert -1.0 < r < 1.0

    def test_spearman_r_single_point_nan(self):
        assert math.isnan(_spearman_r([1.0], [1.0]))

    # _metric_rating (4)
    def test_rating_excellent(self):
        assert _metric_rating(0.97) == "EXCELLENT"

    def test_rating_good(self):
        assert _metric_rating(0.88) == "GOOD"

    def test_rating_fair(self):
        assert _metric_rating(0.72) == "FAIR"

    def test_rating_poor(self):
        assert _metric_rating(0.50) == "POOR"


# ── TestMoleculeHelpers (4) ───────────────────────────────────────────────────

class TestMoleculeHelpers:

    def test_mean_en_h2_is_hydrogen_en(self):
        # H2 → all H → EN = 2.20
        en = _mean_en_for_formula("H2")
        assert en == pytest.approx(2.20, abs=0.01)

    def test_mean_en_h2o_weighted(self):
        # H2O: 2H(2.20) + 1O(3.44) / 3 = (4.40+3.44)/3 = 2.6133
        en = _mean_en_for_formula("H2O")
        expected = (2 * 2.20 + 3.44) / 3
        assert en == pytest.approx(expected, abs=0.01)

    def test_n_electrons_h2(self):
        # H2: 2 × Z(H)=1 = 2
        assert _n_electrons_for_formula("H2") == 2

    def test_n_electrons_h2o(self):
        # H2O: 2×1 + 1×8 = 10
        assert _n_electrons_for_formula("H2O") == 10


# ── TestPropertyMetrics (5) ──────────────────────────────────────────────────

class TestPropertyMetrics:

    def _make_preds(self, ref_vals, pred_vals, ref_key="ref_ip_ev",
                    pred_key="predicted_ip_ev"):
        preds = []
        for r, p in zip(ref_vals, pred_vals):
            preds.append({
                "engine_ok": True,
                pred_key: p,
                "_ref": {ref_key: r},
            })
        return preds

    def test_perfect_correlation(self):
        preds = self._make_preds([10.0, 12.0, 14.0], [10.0, 12.0, 14.0])
        m = _property_metrics(preds, "ref_ip_ev", "predicted_ip_ev")
        assert m["pearson_r"] == pytest.approx(1.0, rel=1e-5)
        assert m["rmse"] == pytest.approx(0.0, abs=1e-9)
        assert m["rating"] == "EXCELLENT"

    def test_no_samples_returns_na(self):
        m = _property_metrics([], "ref_ip_ev", "predicted_ip_ev")
        assert m["n_samples"] == 0
        assert m["pearson_r"] is None
        assert m["rating"] == "N/A"

    def test_engine_failed_excluded(self):
        preds = [{"engine_ok": False, "predicted_ip_ev": 10.0, "_ref": {"ref_ip_ev": 10.0}}]
        m = _property_metrics(preds, "ref_ip_ev", "predicted_ip_ev")
        assert m["n_samples"] == 0

    def test_none_ref_excluded(self):
        preds = [{"engine_ok": True, "predicted_ip_ev": 10.0, "_ref": {"ref_ip_ev": None}}]
        m = _property_metrics(preds, "ref_ip_ev", "predicted_ip_ev")
        assert m["n_samples"] == 0

    def test_mean_error_sign(self):
        # predicted all +2 over reference → positive bias
        preds = self._make_preds([10.0, 12.0], [12.0, 14.0])
        m = _property_metrics(preds, "ref_ip_ev", "predicted_ip_ev")
        assert m["mean_error"] == pytest.approx(2.0, abs=0.01)


# ── TestPerClassMetrics (3) ──────────────────────────────────────────────────

class TestPerClassMetrics:

    def _pred(self, cls, ip_pred, ip_ref, en_pred):
        return {
            "mol_class": cls,
            "engine_ok": True,
            "predicted_ip_ev": ip_pred,
            "predicted_en": en_pred,
            "_ref": {"ref_ip_ev": ip_ref, "ref_en": 2.5},
        }

    def test_class_count_correct(self):
        preds = [self._pred("A_small", 15.0, 15.0, 2.2)] * 3
        result = _per_class_metrics(preds, "A_small")
        assert result["n_molecules"] == 3
        assert result["n_ok"] == 3

    def test_wrong_class_excluded(self):
        preds = [self._pred("B_organic", 10.0, 10.0, 2.5)]
        result = _per_class_metrics(preds, "A_small")
        assert result["n_molecules"] == 0

    def test_rating_present(self):
        preds = [self._pred("A_small", 10.0 + i, 10.0 + i, 2.2) for i in range(5)]
        result = _per_class_metrics(preds, "A_small")
        assert result["ip_rating"] in ("EXCELLENT", "GOOD", "FAIR", "POOR", "N/A")


# ── TestLipinskiValidation (3) ───────────────────────────────────────────────

class TestLipinskiValidation:
    # 2026-08-03 fix: predicted_pass is now REALLY computed from SMILES via
    # RDKit (parse_smiles), not a hardcoded True -- these fixtures use real,
    # PubChem-verified SMILES so the tests exercise the actual computation,
    # including a genuine failing case (Cyclosporine, a real macrocyclic
    # peptide drug, MW=1201.8/HBA=12, both well over the Ro5 limits -- the
    # kind of case the old hardcoded-True logic could never have caught).

    _ASPIRIN_SMILES = "CC(=O)OC1=CC=CC=C1C(=O)O"          # MW=180, real Lipinski pass
    _CYCLOSPORINE_SMILES = (                                # MW=1201.8, real Lipinski FAIL
        "CC[C@H]1C(=O)N(CC(=O)N([C@H](C(=O)N[C@H](C(=O)N([C@H](C(=O)N[C@H]"
        "(C(=O)N[C@@H](C(=O)N([C@H](C(=O)N([C@H](C(=O)N([C@H](C(=O)N([C@H]"
        "(C(=O)N1)[C@@H]([C@H](C)C/C=C/C)O)C)C(C)C)C)CC(C)C)C)CC(C)C)C)C)C"
        ")CC(C)C)C)C(C)C)CC(C)C)C)C"
    )

    def _drug_pred(self, formula="C9H8O4", pass_val=True, smiles=None):
        return {
            "mol_class": "D_drug",
            "formula": formula,
            "drug_name": "Aspirin",
            "engine_ok": True,
            "_ref": {"lipinski_pass": pass_val,
                     "smiles": smiles if smiles is not None else self._ASPIRIN_SMILES},
        }

    def test_all_pass_perfect_accuracy(self):
        preds = [self._drug_pred() for _ in range(5)]
        result = _lipinski_validation(preds)
        assert result["accuracy"] == pytest.approx(1.0)
        assert result["correct_predictions"] == 5
        assert all(d["predicted_pass"] is True for d in result["details"])

    def test_real_violation_correctly_predicted_fail(self):
        # The case the old hardcoded-True logic structurally could not catch.
        preds = [self._drug_pred(formula="C62H111N11O12", pass_val=False,
                                  smiles=self._CYCLOSPORINE_SMILES)]
        result = _lipinski_validation(preds)
        assert result["details"][0]["predicted_pass"] is False
        assert result["accuracy"] == pytest.approx(1.0)

    def test_mismatch_is_scored_incorrect(self):
        # Reference says pass, but the real structure (Cyclosporine) fails --
        # the computation must disagree, not rubber-stamp the reference.
        preds = [self._drug_pred(pass_val=True, smiles=self._CYCLOSPORINE_SMILES)]
        result = _lipinski_validation(preds)
        assert result["details"][0]["predicted_pass"] is False
        assert result["details"][0]["correct"] is False
        assert result["accuracy"] == pytest.approx(0.0)

    def test_missing_smiles_does_not_fabricate_a_verdict(self):
        preds = [self._drug_pred(smiles=None)]
        preds[0]["_ref"].pop("smiles")
        result = _lipinski_validation(preds)
        assert result["details"][0]["predicted_pass"] is None
        assert result["details"][0]["correct"] is False

    def test_empty_drug_class(self):
        result = _lipinski_validation([])
        assert result["n_drug_class"] == 0
        assert result["accuracy"] == 0.0

    def test_non_drug_excluded(self):
        preds = [{"mol_class": "A_small", "engine_ok": True,
                  "_ref": {"lipinski_pass": True}, "formula": "H2", "drug_name": None}]
        result = _lipinski_validation(preds)
        assert result["n_drug_class"] == 0


# ── TestOverallScore (3) ─────────────────────────────────────────────────────

class TestOverallScore:

    def _metrics(self, energy_r, ip_r, gap_r, en_r):
        return {
            "ground_state_energy_hartree": {"pearson_r": energy_r},
            "ionization_potential_ev":     {"pearson_r": ip_r},
            "homo_lumo_gap_ev":            {"pearson_r": gap_r},
            "mean_electronegativity":      {"pearson_r": en_r},
        }

    def test_perfect_score(self):
        score = _overall_score(self._metrics(1.0, 1.0, 1.0, 1.0))
        assert score == pytest.approx(1.0, abs=1e-4)

    def test_partial_score_weights(self):
        # only IP and EN: 0.30+0.20 = 0.50 total weight; score = 0.80*0.30+0.60*0.20=0.36/0.50=0.72
        score = _overall_score({
            "ionization_potential_ev":  {"pearson_r": 0.80},
            "mean_electronegativity":   {"pearson_r": 0.60},
        })
        assert score == pytest.approx(0.72, abs=0.01)

    def test_negative_r_clamped_to_zero(self):
        # negative Pearson r contributes 0 to score (max(0, r))
        score = _overall_score(self._metrics(-0.5, 1.0, 1.0, 1.0))
        # energy 0, IP 0.30, gap 0.20, EN 0.20 → 0.70 / 1.0 = 0.70
        assert score == pytest.approx(0.70, abs=0.01)


# ── TestVerdict (3) ──────────────────────────────────────────────────────────

class TestVerdict:

    def test_validated(self):
        assert _verdict(0.92) == "VALIDATED"

    def test_partial(self):
        assert _verdict(0.80) == "PARTIAL"

    def test_needs_review(self):
        assert _verdict(0.60) == "NEEDS_REVIEW"


# ── TestValidationEndpoint (5) ───────────────────────────────────────────────

class TestValidationEndpoint:

    def test_full_validation_runs(self):
        resp = _client.post("/pharma-chem/validate", json={})
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "success"
        assert "validation" in body

    def test_response_structure(self):
        resp = _client.post("/pharma-chem/validate", json={})
        val = resp.json()["validation"]
        assert "validation_id" in val
        assert "verdict" in val
        assert "overall_score" in val
        assert "metrics" in val
        assert "per_class" in val
        assert "molecules" in val
        assert "summary" in val

    def test_subset_a_small(self):
        resp = _client.post("/pharma-chem/validate", json={"subset": "A_small"})
        assert resp.status_code == 200
        val = resp.json()["validation"]
        assert val["n_molecules"] == 10
        assert val["subset_filter"] == "A_small"
        assert all(m["mol_class"] == "A_small" for m in val["molecules"])

    def test_subset_d_drug(self):
        resp = _client.post("/pharma-chem/validate", json={"subset": "D_drug"})
        assert resp.status_code == 200
        val = resp.json()["validation"]
        assert val["n_molecules"] == 10
        assert "lipinski_validation" in val

    def test_run_id_stored(self):
        resp = _client.post("/pharma-chem/validate", json={"subset": "A_small"})
        val_id = resp.json()["validation"]["validation_id"]
        assert val_id.startswith("VAL_")
        assert val_id in _val_store

    def test_certify_false_by_default_no_certificate(self):
        """2026-08-15 regression guard: ValidationRequest.certify existed
        since this file was written but was never read -- certify=True
        silently produced no certificate and no error. Default (certify
        omitted) must stay uncertified."""
        resp = _client.post("/pharma-chem/validate", json={"subset": "A_small"})
        assert resp.status_code == 200
        assert resp.json()["validation"]["eu_ai_act_cert"] is None

    def test_certify_true_issues_real_certificate(self):
        resp = _client.post("/pharma-chem/validate", json={
            "subset": "A_small", "certify": True})
        assert resp.status_code == 200
        cert = resp.json()["validation"]["eu_ai_act_cert"]
        assert cert is not None
        assert cert["certificate_id"]
        assert cert["domain"] == "pharma"


# ── TestDatasetEndpoint (2) ──────────────────────────────────────────────────

class TestDatasetEndpoint:

    def test_returns_48_molecules(self):
        """2026-08-12: dataset expanded 40->48 (3 new Class B + 5 new Class C,
        all verified live via NIST WebBook -- see pharma_chem_validate.py's
        _REFERENCE_DATASET comments for exact sourcing)."""
        resp = _client.get("/pharma-chem/validate/dataset")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 48

    def test_by_class_counts(self):
        resp = _client.get("/pharma-chem/validate/dataset")
        by_class = resp.json()["by_class"]
        assert by_class["A_small"] == 10
        assert by_class["B_organic"] == 13
        assert by_class["C_hetero"] == 15
        assert by_class["D_drug"] == 10


# ── TestBadgeEndpoint (5) ────────────────────────────────────────────────────
# 2026-08-16 (ABS-RM-2026-08 Phase 4 "Live Accuracy" badge): the full
# /validate endpoint hard-401s anonymous callers (_gate_free_tier requires a
# license key or credit-metered JWT) -- this endpoint is the public,
# no-auth, cached alternative that makes the partner's publish/don't-publish
# decision technically real to act on.

class TestBadgeEndpoint:

    def test_no_auth_required(self):
        """No X-License-Key, no JWT cookie -- must not 401."""
        resp = _client.get("/pharma-chem/validate/badge")
        assert resp.status_code == 200

    def test_returns_verdict_and_score(self):
        resp = _client.get("/pharma-chem/validate/badge")
        body = resp.json()
        assert body["verdict"] in ("EXCELLENT", "GOOD", "NEEDS_REVIEW", "POOR")
        assert 0.0 <= body["overall_score"] <= 1.0
        assert body["n_molecules"] == 48

    def test_per_property_summary_has_real_sample_counts(self):
        """2026-08-16: caught live -- first draft read metrics["n"] but
        _property_metrics() actually returns "n_samples"; every property
        silently reported n=null. Pin the real key here."""
        resp = _client.get("/pharma-chem/validate/badge")
        summary = resp.json()["per_property_summary"]
        for prop, m in summary.items():
            assert m["n"] is not None and m["n"] > 0, f"{prop} has no sample count"

    def test_does_not_expose_raw_molecule_predictions(self):
        """Public endpoint stays summary-only -- per-molecule raw data is
        reserved for the authenticated /pharma-chem/validate."""
        resp = _client.get("/pharma-chem/validate/badge")
        body = resp.json()
        assert "molecules" not in body
        assert "per_property_summary" in body

    def test_second_call_hits_cache(self):
        r1 = _client.get("/pharma-chem/validate/badge").json()
        r2 = _client.get("/pharma-chem/validate/badge").json()
        assert r2["cache_hit"] is True
        assert r2["verdict"] == r1["verdict"]
        assert r2["overall_score"] == r1["overall_score"]

    def test_verdict_never_hidden_even_when_poor(self):
        """ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md: 'Ніколи не приховувати
        POOR-рейтинги в UI' -- pin that the badge route has no branch that
        suppresses or reformats a NEEDS_REVIEW/POOR verdict."""
        import inspect
        from api.routes import pharma_chem_validate as mod
        src = inspect.getsource(mod.validate_badge)
        assert "NEEDS_REVIEW" not in src and "POOR" not in src  # no special-casing


# ── TestRetrieveEndpoint (1) ─────────────────────────────────────────────────

class TestRetrieveEndpoint:

    def test_retrieve_stored_run(self):
        # First run validation to get a stored result
        post_resp = _client.post("/pharma-chem/validate", json={"subset": "A_small"})
        val_id = post_resp.json()["validation"]["validation_id"]
        # Retrieve by run_id
        get_resp = _client.get(f"/pharma-chem/validate/{val_id}")
        assert get_resp.status_code == 200
        body = get_resp.json()
        assert body["status"] == "success"
        assert body["run_id"] == val_id


# ── TestPropertyConfidence (5) ────────────────────────────────────────────────
# 2026-08-11: get_property_confidence() reuses this module's own blind-run +
# _property_metrics logic (not a re-derivation) to give
# api/routes/pharma_chem.py's /analyze and /compare a per-property rating —
# ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md item 2.

class TestBlindnessGuarantee:
    """2026-08-11 (ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md, PROTECTION item 2):
    everything above trusts that _run_molecule_blind() never reads the
    reference values it's later graded against -- these tests pin that
    structurally, not just "the metrics come out right". A future
    "optimization" that quietly starts peeking at ref_* fields (e.g. to
    special-case a hard molecule) would break these even if it left the
    computed metrics numerically unchanged on the real dataset."""

    def test_predictions_unaffected_by_poisoned_reference_values(self):
        """Same formula, wildly wrong reference values -- predictions must
        be bit-identical, proving nothing in the reference block is read."""
        eng = _get_engine()
        real_mol = next(m for m in _REFERENCE_DATASET if m["formula"] == "H2O")
        poisoned_mol = dict(real_mol)
        poisoned_mol.update({
            "ref_energy_hartree": 999999.0,
            "ref_ip_ev": -999999.0,
            "ref_en": 999999.0,
            "ref_homo_lumo_ev": -999999.0,
            "lipinski_pass": not real_mol.get("lipinski_pass"),
        })

        real_pred = _run_molecule_blind(eng, real_mol)
        poisoned_pred = _run_molecule_blind(eng, poisoned_mol)

        for key in ("predicted_energy_hartree", "predicted_ip_ev",
                    "predicted_en", "predicted_homo_lumo_ev"):
            assert real_pred[key] == poisoned_pred[key], (
                f"{key} changed when only reference values were poisoned -- "
                f"blind run is reading ground truth"
            )

    def test_predicted_dict_carries_no_reference_keys(self):
        """The dict _run_molecule_blind returns must not itself leak any
        ref_* / lipinski_pass field -- callers should have no way to
        accidentally compare a molecule against itself."""
        eng = _get_engine()
        mol = next(m for m in _REFERENCE_DATASET if m["formula"] == "H2O")
        pred = _run_molecule_blind(eng, mol)
        leaked = [k for k in pred if k.startswith("ref_") or k == "lipinski_pass"]
        assert leaked == []

    def test_source_never_names_a_reference_field(self):
        """Belt-and-suspenders static check alongside the behavioral ones
        above: the function body must not even mention a ref_*/lipinski_pass
        key literal, so a reviewer (or a future agent) sees the guarantee
        without having to run the behavioral test to notice a violation."""
        import inspect
        src = inspect.getsource(_run_molecule_blind)
        for forbidden in ("ref_energy_hartree", "ref_ip_ev", "ref_en",
                           "ref_homo_lumo_ev", "lipinski_pass"):
            assert forbidden not in src, (
                f"_run_molecule_blind's source mentions {forbidden!r} -- "
                f"blind run must never reference a ground-truth field"
            )


class TestPropertyConfidence:

    def setup_method(self):
        _cached_property_ratings.cache_clear()

    def test_returns_all_four_properties(self):
        ratings = get_property_confidence("sto-3g")
        assert set(ratings.keys()) == {
            "ground_state_energy_hartree", "ionization_potential_ev",
            "homo_lumo_gap_ev", "mean_electronegativity",
        }

    def test_ratings_are_valid_labels(self):
        ratings = get_property_confidence("sto-3g")
        for v in ratings.values():
            assert v in ("EXCELLENT", "GOOD", "FAIR", "POOR", "N/A")

    def test_matches_a_live_validate_call(self):
        """The cached ratings must equal what a real POST /pharma-chem/validate
        (all 40 molecules, same basis_set) reports for the same properties —
        this is a disclosure of an existing measurement, not a new one."""
        ratings = get_property_confidence("sto-3g")
        live = _client.post("/pharma-chem/validate", json={"basis_set": "sto-3g"}).json()["validation"]
        for prop, rating in ratings.items():
            assert rating == live["metrics"][prop]["rating"]

    def test_cached_across_calls(self):
        r1 = get_property_confidence("sto-3g")
        r2 = get_property_confidence("sto-3g")
        assert r1 == r2
        assert _cached_property_ratings.cache_info().hits >= 1

    def test_falls_back_gracefully_on_engine_failure(self, monkeypatch):
        def _boom(*a, **kw):
            raise RuntimeError("engine unavailable")
        monkeypatch.setattr(pharma_chem_validate, "_get_engine", _boom)
        ratings = get_property_confidence("sto-3g")
        assert all(v == "UNVALIDATED" for v in ratings.values())


# ── TestAbInitioHomoLumoOptIn (7) ─────────────────────────────────────────────
#
# K-364 (21.09.2026, audit/findings/K.md): opt-in real RHF/PySCF HOMO-LUMO
# gap, gated behind ValidationRequest.use_ab_initio_homo_lumo (default
# False). Live-verified via the real POST /pharma-chem/validate through the
# full Docker stack: Pearson r -0.358 (heuristic) -> +0.756 (ab-initio) on
# the same 40-molecule set (see the K-364 journal entry for the full
# transcript). The tests below are split: default-path regression tests run
# everywhere (no pyscf needed -- they must never invoke it); the ab-initio
# path itself is skipped unless pyscf/openfermion are installed (never true
# on the native Windows host, always true inside absolute-api's Linux
# container -- same convention as tests/unit/test_universal_vqe_engine.py).

import importlib.util as _importlib_util  # noqa: E402

_needs_pyscf = pytest.mark.skipif(
    not (
        _importlib_util.find_spec("pyscf") is not None
        and _importlib_util.find_spec("openfermion") is not None
        and _importlib_util.find_spec("openfermionpyscf") is not None
    ),
    reason="pyscf/openfermion not installed (Windows dev env)",
)


class TestAbInitioHomoLumoOptIn:

    def test_default_flag_is_false(self):
        from api.routes.pharma_chem_validate import ValidationRequest
        assert ValidationRequest().use_ab_initio_homo_lumo is False

    def test_default_path_unaffected_by_new_smiles_field(self):
        """K-364 added a `smiles` field to every Class A/B/C reference
        entry (needed for the opt-in ab-initio path) -- this must NOT
        change default (flag omitted) behavior, which stays the fast
        VITAEngine heuristic regardless of whether `smiles` is present."""
        eng = _get_engine()
        h2o = next(m for m in _REFERENCE_DATASET if m["formula"] == "H2O")
        assert "smiles" in h2o  # sanity: the field really was added
        pred = _run_molecule_blind(eng, h2o)
        assert pred["homo_lumo_source"] == "heuristic"

    def test_flag_true_without_smiles_falls_back_silently(self):
        """A molecule with no `smiles` (Class C entries without a confirmed
        G2 gap, ref_homo_lumo_ev=None) must fall back to the heuristic even
        with the flag on -- never raise just because the opt-in has nothing
        to opt into."""
        eng = _get_engine()
        no_smiles_mol = next(
            m for m in _REFERENCE_DATASET
            if "smiles" not in m and m["mol_class"] == "C_hetero"
        )
        pred = _run_molecule_blind(eng, no_smiles_mol, use_ab_initio_homo_lumo=True)
        assert pred["homo_lumo_source"] == "heuristic"
        assert pred["engine_ok"] is True

    def test_endpoint_default_omits_ab_initio(self):
        """Omitting use_ab_initio_homo_lumo from the request body must stay
        on today's fast path -- this is the regression guard against ever
        silently defaulting the slow path on for the public badge or the
        confidence-rating cache, both of which call this same endpoint code
        path indirectly."""
        resp = _client.post("/pharma-chem/validate", json={"subset": "A_small"})
        assert resp.status_code == 200
        molecules = resp.json()["validation"]["molecules"]
        assert all(m["homo_lumo_source"] == "heuristic" for m in molecules)

    @_needs_pyscf
    def test_flag_true_uses_real_ab_initio_source(self):
        eng = _get_engine()
        h2o = next(m for m in _REFERENCE_DATASET if m["formula"] == "H2O")
        pred = _run_molecule_blind(eng, h2o, use_ab_initio_homo_lumo=True)
        assert "RHF/sto-3g" in pred["homo_lumo_source"]
        assert "PySCF" in pred["homo_lumo_source"]
        # Live-measured (docker exec, 21.09.2026): 26.8269 eV -- see
        # TestComputeAbInitioHomoLumoGap in test_universal_vqe_engine.py for
        # the same assertion range with its full rationale.
        assert 15.0 < pred["predicted_homo_lumo_ev"] < 40.0

    @_needs_pyscf
    def test_ab_initio_failure_falls_back_and_says_why(self, monkeypatch):
        def _boom(smiles, basis_set="sto-3g"):
            raise RuntimeError("SCF did not converge")
        monkeypatch.setattr(
            "engines.universal_vqe_engine.compute_ab_initio_homo_lumo_gap", _boom)
        eng = _get_engine()
        h2o = next(m for m in _REFERENCE_DATASET if m["formula"] == "H2O")
        pred = _run_molecule_blind(eng, h2o, use_ab_initio_homo_lumo=True)
        # Falls back to the heuristic's own predicted value (engine_ok=True
        # path already computed it before the opt-in override was attempted)
        # and records why in homo_lumo_source -- never a silent None.
        assert pred["predicted_homo_lumo_ev"] is not None
        assert "ab_initio failed" in pred["homo_lumo_source"]

    @_needs_pyscf
    def test_endpoint_opt_in_reports_improved_correlation(self):
        """End-to-end regression pin for the K-364 finding itself: on the
        real 10-molecule A_small subset, the opt-in path's Pearson r must be
        positive (the heuristic measured -0.358 on the full 40-molecule
        set) -- this is the one test that would catch a future silent
        regression back toward the broken heuristic-equivalent behavior."""
        resp = _client.post("/pharma-chem/validate", json={
            "subset": "A_small", "use_ab_initio_homo_lumo": True})
        assert resp.status_code == 200
        metrics = resp.json()["validation"]["metrics"]["homo_lumo_gap_ev"]
        assert metrics["pearson_r"] > 0.3
