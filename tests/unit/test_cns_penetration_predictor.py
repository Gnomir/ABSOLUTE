# -*- coding: utf-8 -*-
"""
Tests for core/cns_penetration_predictor.py — the real, leak-audited
BBB + P-gp composite ML model that replaces the passive-diffusion-only
Pajouhesh & Lenz rule in /pharma/admet's bbb_class field whenever a
compound's SMILES is available.

Regression coverage for the methodology this closes: docs/reports/
PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md sections 10-18 found the old
rule gives a real, documented false negative on caffeine (a textbook
BBB+ compound) and has zero signal for P-gp-mediated efflux. These tests
verify the retrained models reproduce that report's own leak-free
validation pattern exactly, including its one confirmed, honest failure
(Methyldopa/LAT1) — a model that "fixed" that case without new LAT1
training data would be a red flag, not an improvement.

Skips entirely if core/ml_models/*.joblib aren't present (e.g. a dev
checkout that hasn't run scripts/train_cns_penetration_models.py) —
matches the module's own graceful-degradation contract.
"""
import pytest

rdkit = pytest.importorskip("rdkit", reason="rdkit is a Docker-only dependency")

from core.cns_penetration_predictor import predict, models_available

pytestmark = pytest.mark.skipif(
    not models_available(), reason="requires core/ml_models/*.joblib (run scripts/train_cns_penetration_models.py)"
)

# Real, literature SMILES — not resolved live (avoids network flakiness in CI).
CAFFEINE = "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"
METFORMIN = "CN(C)C(=N)NC(=N)N"
GEFITINIB = "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1"
METHYLDOPA = "CC(Cc1ccc(O)c(O)c1)(N)C(=O)O"


class TestModelAvailability:

    def test_models_available_when_artifacts_present(self):
        assert models_available() is True

    def test_metadata_present(self):
        from core.cns_penetration_predictor import get_metadata
        meta = get_metadata()
        assert meta is not None
        assert "bbb_model" in meta and "pgp_model" in meta
        assert meta["bbb_model"]["accuracy"] > 0.85
        assert meta["pgp_model"]["accuracy"] > 0.65


class TestPredictionsMatchDocumentedBehavior:
    """Each case here has a known, reasoned expectation from the source
    report — including the one case expected to be WRONG."""

    def test_caffeine_bbb_positive(self):
        """The rule this replaces gets caffeine wrong (false CNS-);
        the ML model's whole justification is fixing exactly this case."""
        r = predict(CAFFEINE)
        assert r["model_available"] is True
        assert r["bbb_class"] == "CNS+"
        assert r["p_bbb_plus"] > 0.5

    def test_metformin_fully_negative(self):
        """Metformin is the one compound in the source report confirmed
        clean on BOTH training sets in every round — the single most
        reliable data point available."""
        r = predict(METFORMIN)
        assert r["bbb_class"] == "CNS-"

    def test_gefitinib_pgp_substrate_recognized(self):
        """Independently confirmed clean (absent from the P-gp training
        set) in the source report — real P-gp substrate recognition,
        not memorization."""
        r = predict(GEFITINIB)
        assert r["p_pgp_substrate"] > 0.5
        assert r["bbb_class"] == "CNS-"

    def test_methyldopa_lat1_blind_spot_reproduced(self):
        """Methyldopa crosses the BBB via LAT1 active transport (CNS+ in
        reality) — neither model has any LAT1 signal, so the composite
        score is documented to get this wrong (net_score can only ever
        discount permeability down, never raise it). Reproducing this
        exact, named failure confirms the retrained models match the
        validated methodology rather than diverging from it."""
        r = predict(METHYLDOPA)
        assert r["bbb_class"] == "CNS-"  # documented miss — real biology is CNS+
        assert any("LAT1" in note for note in r["methodology_notes"])

    def test_net_score_formula(self):
        """net_score is computed from full-precision probabilities before
        p_bbb_plus/p_pgp_substrate are independently rounded for display —
        recomputing from the rounded display values only approximates it."""
        r = predict(CAFFEINE)
        approx = r["p_bbb_plus"] * (1.0 - r["p_pgp_substrate"])
        assert abs(r["net_cns_score"] - approx) < 0.001


class TestUncertaintyQuantification:
    """p_bbb_plus_std / p_pgp_substrate_std — real RandomForest tree-vote
    disagreement (2026-08-11), not the amp-derived decorative 'confidence'
    used elsewhere in api/routes/pharma.py."""

    def test_bbb_std_present_and_bounded(self):
        r = predict(CAFFEINE)
        assert r["p_bbb_plus_std"] is not None
        assert 0.0 <= r["p_bbb_plus_std"] <= 0.5

    def test_pgp_std_present_and_bounded(self):
        r = predict(GEFITINIB)
        assert r["p_pgp_substrate_std"] is not None
        assert 0.0 <= r["p_pgp_substrate_std"] <= 0.5

    def test_std_is_none_when_model_unavailable(self, monkeypatch):
        import core.cns_penetration_predictor as mod
        monkeypatch.setattr(mod, "_load_models", lambda: False)
        r = predict(METFORMIN)
        assert r["model_available"] is False
        assert r["p_bbb_plus_std"] is None
        assert r["p_pgp_substrate_std"] is None


class TestInvalidInput:

    def test_invalid_smiles_returns_none_class(self):
        r = predict("not_a_smiles_string_at_all")
        assert r["model_available"] is True
        assert r["bbb_class"] is None
        assert r["p_bbb_plus_std"] is None
        assert r["p_pgp_substrate_std"] is None
        assert r["methodology_notes"]  # explains why
