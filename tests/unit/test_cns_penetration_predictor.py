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

from core.cns_penetration_predictor import predict, predict_batch, models_available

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


class TestLat1SubstrateAlert:
    """K-468 (09.10.2026, audit/findings/K.md): turns the generic LAT1
    blind-spot footnote above into a per-compound structural alert — a
    disclosed SMARTS pattern match (free alpha-amino-acid motif, LAT1's
    real substrate-recognition feature), not a transport prediction."""

    LEVODOPA = "C([C@@H](C(=O)O)N)c1ccc(O)c(O)c1"
    PHENYLALANINE = "N[C@@H](Cc1ccccc1)C(=O)O"
    BACLOFEN = "OC(=O)CC(N)Cc1ccc(Cl)cc1"
    GABAPENTIN = "OC(=O)CC1(CN)CCCCC1"

    def test_methyldopa_triggers_alert(self):
        r = predict(METHYLDOPA)
        assert r["lat1_substrate_alert"] is True
        assert any("K-468" in note for note in r["methodology_notes"])

    def test_levodopa_triggers_alert(self):
        """Second of the two named leak-free LAT1 failures (Methyldopa,
        Fluorodopa) -- levodopa shares the same alpha-amino-acid backbone."""
        r = predict(self.LEVODOPA)
        assert r["lat1_substrate_alert"] is True

    def test_phenylalanine_triggers_alert(self):
        """LAT1's own natural cargo -- the chemotype the pattern targets."""
        r = predict(self.PHENYLALANINE)
        assert r["lat1_substrate_alert"] is True

    def test_caffeine_no_alert(self):
        r = predict(CAFFEINE)
        assert r["lat1_substrate_alert"] is False
        assert not any("K-468" in note for note in r["methodology_notes"])

    def test_metformin_no_alert(self):
        """Has free amines but no alpha-amino-acid (amine adjacent to
        carboxyl) backbone -- must not false-positive on amines alone."""
        r = predict(METFORMIN)
        assert r["lat1_substrate_alert"] is False

    def test_beta_gamma_amino_acids_not_flagged(self):
        """Honest scope limit, not a silent gap: baclofen/gabapentin are
        LAT1-adjacent GABA-analog chemotypes (amine and carboxyl separated
        by more than one carbon) -- a structurally DIFFERENT motif from
        the alpha-amino-acid pattern this alert targets. False here means
        'this specific pattern didn't match', never 'confirmed no risk'."""
        assert predict(self.BACLOFEN)["lat1_substrate_alert"] is False
        assert predict(self.GABAPENTIN)["lat1_substrate_alert"] is False

    def test_alert_is_none_when_model_unavailable(self, monkeypatch):
        import core.cns_penetration_predictor as mod
        monkeypatch.setattr(mod, "_load_models", lambda: False)
        r = predict(METHYLDOPA)
        assert r["model_available"] is False
        assert r["lat1_substrate_alert"] is None

    def test_alert_is_none_for_invalid_smiles(self):
        r = predict("not_a_smiles_string_at_all")
        assert r["lat1_substrate_alert"] is None

    def test_batch_alert_matches_single(self):
        smiles = [METHYLDOPA, CAFFEINE, self.LEVODOPA, METFORMIN]
        single = [predict(s)["lat1_substrate_alert"] for s in smiles]
        batch = [r["lat1_substrate_alert"] for r in predict_batch(smiles)]
        assert single == batch == [True, False, True, False]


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


class TestPredictBatch:
    """K-337 (20.09.2026): predict_batch() -- ONE pass over each model's
    tree ensemble for the whole batch instead of one predict() call per
    compound (fixes the ~173ms/compound bottleneck dominating the unified
    9-stage pipeline's Stage 7, K-336). Must be a byte-identical drop-in
    replacement for [predict(s) for s in smiles_list]."""

    SMILES_LIST = [CAFFEINE, METFORMIN, GEFITINIB, METHYLDOPA]

    def test_batch_matches_per_compound_predict(self):
        single = [predict(s) for s in self.SMILES_LIST]
        batch = predict_batch(self.SMILES_LIST)
        assert batch == single

    def test_batch_preserves_order_and_length(self):
        batch = predict_batch(self.SMILES_LIST)
        assert len(batch) == len(self.SMILES_LIST)
        assert batch[0]["bbb_class"] == "CNS+"   # caffeine
        assert batch[1]["bbb_class"] == "CNS-"   # metformin

    def test_batch_handles_invalid_smiles_inline(self):
        mixed = [CAFFEINE, "not_a_smiles_string_at_all", METFORMIN]
        batch = predict_batch(mixed)
        assert batch[0]["model_available"] is True and batch[0]["bbb_class"] == "CNS+"
        assert batch[1]["model_available"] is True and batch[1]["bbb_class"] is None
        assert batch[1]["methodology_notes"]
        assert batch[2]["model_available"] is True and batch[2]["bbb_class"] == "CNS-"

    def test_batch_handles_none_and_empty_smiles(self):
        batch = predict_batch([CAFFEINE, None, ""])
        assert batch[0]["bbb_class"] == "CNS+"
        assert batch[1]["model_available"] is True and batch[1]["bbb_class"] is None
        assert batch[2]["model_available"] is True and batch[2]["bbb_class"] is None

    def test_empty_list_returns_empty_list(self):
        assert predict_batch([]) == []

    def test_all_invalid_batch_still_returns_per_item_dicts(self):
        batch = predict_batch(["garbage1", "garbage2"])
        assert len(batch) == 2
        assert all(b["model_available"] is True and b["bbb_class"] is None for b in batch)

    def test_batch_unavailable_when_models_not_loaded(self, monkeypatch):
        import core.cns_penetration_predictor as mod
        monkeypatch.setattr(mod, "_load_models", lambda: False)
        batch = predict_batch([CAFFEINE, METFORMIN])
        assert len(batch) == 2
        assert all(b["model_available"] is False for b in batch)
