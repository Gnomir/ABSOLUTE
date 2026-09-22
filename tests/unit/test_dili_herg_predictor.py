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

from core.dili_herg_predictor import predict, predict_batch, models_available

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
        hERG pharmacophore. Live-verified post-K-382 (calibration +
        prior-shift correction, cv=3 after the GitHub 100MB file-size
        follow-up): p_herg_blocker=0.4344 (below the 0.5 blocker
        threshold, landing in the MEDIUM band) — the model isn't
        confident either way on this atypical tiny scaffold, which is
        itself an honest result, not a false positive. This exact value
        shifts slightly across retrains (cv fold count, library versions)
        -- the assertions below check the band, not this literal number."""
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


class TestPredictBatch:
    """K-337 (20.09.2026): predict_batch() -- ONE pass over each model's
    tree ensemble for the whole batch instead of one predict() call per
    compound (fixes the ~173ms/compound bottleneck dominating the unified
    9-stage pipeline's Stage 7, K-336). Must be a byte-identical drop-in
    replacement for [predict(s) for s in smiles_list]."""

    SMILES_LIST = [TERFENADINE, ASTEMIZOLE, METFORMIN, TROGLITAZONE]

    def test_batch_matches_per_compound_predict(self):
        single = [predict(s) for s in self.SMILES_LIST]
        batch = predict_batch(self.SMILES_LIST)
        assert batch == single

    def test_batch_preserves_order_and_length(self):
        batch = predict_batch(self.SMILES_LIST)
        assert len(batch) == len(self.SMILES_LIST)
        assert batch[0]["p_herg_blocker"] > 0.5   # terfenadine
        assert batch[3]["p_dili"] > 0.5            # troglitazone

    def test_batch_handles_invalid_smiles_inline(self):
        mixed = [TERFENADINE, "not_a_smiles_string_at_all", METFORMIN]
        batch = predict_batch(mixed)
        assert batch[0]["model_available"] is True and batch[0]["p_herg_blocker"] > 0.5
        assert batch[1]["model_available"] is True and batch[1]["p_herg_blocker"] is None
        assert batch[1]["methodology_notes"]
        assert batch[2]["model_available"] is True and batch[2]["p_herg_blocker"] is not None

    def test_batch_handles_none_and_empty_smiles(self):
        batch = predict_batch([TERFENADINE, None, ""])
        assert batch[0]["p_herg_blocker"] > 0.5
        assert batch[1]["model_available"] is True and batch[1]["p_herg_blocker"] is None
        assert batch[2]["model_available"] is True and batch[2]["p_herg_blocker"] is None

    def test_empty_list_returns_empty_list(self):
        assert predict_batch([]) == []

    def test_all_invalid_batch_still_returns_per_item_dicts(self):
        batch = predict_batch(["garbage1", "garbage2"])
        assert len(batch) == 2
        assert all(b["model_available"] is True and b["p_herg_blocker"] is None for b in batch)

    def test_batch_unavailable_when_models_not_loaded(self, monkeypatch):
        import core.dili_herg_predictor as mod
        monkeypatch.setattr(mod, "_load_models", lambda: False)
        batch = predict_batch([TERFENADINE, METFORMIN])
        assert len(batch) == 2
        assert all(b["model_available"] is False for b in batch)
