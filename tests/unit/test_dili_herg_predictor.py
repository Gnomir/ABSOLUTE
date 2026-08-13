# -*- coding: utf-8 -*-
"""
Tests for core/dili_herg_predictor.py — the real ChEMBL/DILIrank-trained
RandomForest models that replace the rule-based herg_risk/hepatotoxicity_risk
heuristics in /pharma/admet whenever a compound's SMILES is available.

Unlike test_cns_penetration_predictor.py's leak-free validation (real
compounds independently confirmed absent from training data), the
compounds below are textbook hERG/DILI cases almost certainly present in
ChEMBL/DILIrank themselves — these are sanity/regression checks that the
models reproduce well-known pharmacology, not independent leak-free
validation. No leak-free spot-check has been run for these two models yet
(honestly documented as a known limitation in dili_herg_metadata.json).

Skips entirely if core/ml_models/*.joblib aren't present (e.g. a dev
checkout that hasn't run scripts/train_dili_herg_models.py) — matches the
module's own graceful-degradation contract.
"""
import pytest

rdkit = pytest.importorskip("rdkit", reason="rdkit is a Docker-only dependency")

from core.dili_herg_predictor import predict, models_available

pytestmark = pytest.mark.skipif(
    not models_available(), reason="requires core/ml_models/*.joblib (run scripts/train_dili_herg_models.py)"
)

# Real, literature SMILES — not resolved live (avoids network flakiness in CI).
TERFENADINE = "CC(C)(C)c1ccc(C(O)CCCN2CCC(C(O)(c3ccccc3)c3ccccc3)CC2)cc1"  # withdrawn for hERG cardiotoxicity
ASTEMIZOLE = "COc1ccc(CCN2CCC(Nc3nc4ccccc4n3Cc3ccc(F)cc3)CC2)cc1"           # withdrawn for hERG cardiotoxicity
METFORMIN = "CN(C)C(=N)NC(=N)N"                                              # small, polar, no known hERG/DILI signal
TROGLITAZONE = "Cc1c(C)c2c(c(C)c1O)CCC(C)(COc1ccc(CC3SC(=O)NC3=O)cc1)O2"     # withdrawn for hepatotoxicity


class TestModelAvailability:

    def test_models_available_when_artifacts_present(self):
        assert models_available() is True

    def test_metadata_present(self):
        from core.dili_herg_predictor import get_metadata
        meta = get_metadata()
        assert meta is not None
        assert "herg_model" in meta and "dili_model" in meta
        assert meta["herg_model"]["accuracy"] > 0.70
        assert meta["dili_model"]["accuracy"] > 0.60


class TestHergPredictions:

    def test_terfenadine_flagged_as_blocker(self):
        """Textbook hERG blocker — withdrawn from market specifically for
        cardiotoxicity (torsades de pointes risk)."""
        r = predict(TERFENADINE)
        assert r["model_available"] is True
        assert r["p_herg_blocker"] > 0.5
        assert r["herg_risk_ml"] in ("MEDIUM", "HIGH")

    def test_astemizole_flagged_as_blocker(self):
        """Same withdrawal class as terfenadine — second-generation
        antihistamine pulled for hERG-mediated QT prolongation."""
        r = predict(ASTEMIZOLE)
        assert r["p_herg_blocker"] > 0.5

    def test_metformin_not_flagged_as_herg_blocker(self):
        """Small, highly polar, positively-charged biguanide — no known
        hERG liability, structurally nothing like the lipophilic-amine
        hERG pharmacophore. Live-verified: p_herg_blocker=0.35 (below the
        0.5 blocker threshold, landing in the MEDIUM band) — the model
        isn't confident either way on this atypical tiny scaffold, which
        is itself an honest result, not a false positive."""
        r = predict(METFORMIN)
        assert r["p_herg_blocker"] < 0.5
        assert r["herg_risk_ml"] in ("LOW", "MEDIUM")


class TestDiliPredictions:

    def test_troglitazone_flagged_as_dili_risk(self):
        """Withdrawn specifically for idiosyncratic hepatotoxicity —
        one of the most cited DILI withdrawal cases in the literature."""
        r = predict(TROGLITAZONE)
        assert r["model_available"] is True
        assert r["p_dili"] > 0.5

    def test_metformin_low_dili_risk(self):
        r = predict(METFORMIN)
        assert r["hepatotoxicity_risk_ml"] in ("LOW", "MEDIUM")


class TestUncertaintyQuantification:
    """p_herg_blocker_std / p_dili_std — real RandomForest tree-vote
    disagreement (2026-08-11), not the amp-derived decorative 'confidence'
    used elsewhere in api/routes/pharma.py. Bounded in [0, 0.5] for a
    probability std-dev; near 0 means the forest is unanimous."""

    def test_herg_std_present_and_bounded(self):
        r = predict(TERFENADINE)
        assert r["p_herg_blocker_std"] is not None
        assert 0.0 <= r["p_herg_blocker_std"] <= 0.5

    def test_dili_std_present_and_bounded(self):
        r = predict(TROGLITAZONE)
        assert r["p_dili_std"] is not None
        assert 0.0 <= r["p_dili_std"] <= 0.5

    def test_std_is_none_when_model_unavailable(self, monkeypatch):
        import core.dili_herg_predictor as mod
        monkeypatch.setattr(mod, "_load_models", lambda: False)
        r = predict(METFORMIN)
        assert r["model_available"] is False
        assert r["p_herg_blocker_std"] is None
        assert r["p_dili_std"] is None


class TestMethodologyDisclosure:

    def test_known_limitations_present(self):
        r = predict(METFORMIN)
        assert r["methodology_notes"]
        assert any("heterogeneous" in note for note in r["methodology_notes"])


class TestInvalidInput:

    def test_invalid_smiles_returns_none(self):
        r = predict("not_a_smiles_string_at_all")
        assert r["model_available"] is True
        assert r["p_herg_blocker"] is None
        assert r["p_herg_blocker_std"] is None
        assert r["p_dili"] is None
        assert r["p_dili_std"] is None
        assert r["methodology_notes"]  # explains why
