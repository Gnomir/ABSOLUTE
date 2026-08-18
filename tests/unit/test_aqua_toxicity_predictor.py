# -*- coding: utf-8 -*-
"""Tests for core/aqua_toxicity_predictor.py — real trained AQUA (GroverMultiHeadAttention)
model inference over Tox21 toxicity endpoints, loaded from a checkpoint produced by
scripts/train_aqua_toxicity_model.py."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.aqua_toxicity_predictor import (
    AQUAToxicityPredictor, get_predictor, CHECKPOINT_PATH,
)

pytestmark = pytest.mark.skipif(
    not CHECKPOINT_PATH.exists(),
    reason=f"No trained checkpoint at {CHECKPOINT_PATH} — run scripts/train_aqua_toxicity_model.py",
)


class TestAQUAToxicityPredictor:
    def test_missing_checkpoint_raises_clear_error(self, tmp_path):
        bogus = tmp_path / "does_not_exist.pt"
        with pytest.raises(FileNotFoundError):
            AQUAToxicityPredictor(checkpoint_path=bogus)

    def test_predict_returns_all_12_tasks(self):
        predictor = get_predictor()
        result = predictor.predict("CC(=O)Oc1ccccc1C(=O)O")  # aspirin
        assert len(result) == 12
        for task, prob in result.items():
            assert 0.0 <= prob <= 1.0

    def test_predict_deterministic_in_eval_mode(self):
        predictor = get_predictor()
        r1 = predictor.predict("CC(=O)Oc1ccccc1C(=O)O")
        r2 = predictor.predict("CC(=O)Oc1ccccc1C(=O)O")
        assert r1 == r2

    def test_different_molecules_get_different_predictions(self):
        predictor = get_predictor()
        aspirin = predictor.predict("CC(=O)Oc1ccccc1C(=O)O")
        caffeine = predictor.predict("Cn1cnc2c1c(=O)n(c(=O)n2C)C")
        assert aspirin != caffeine

    def test_model_info_has_real_measured_auc(self):
        predictor = get_predictor()
        info = predictor.model_info
        assert "AQUA" in info["architecture"]
        assert 0.0 <= info["validation_macro_roc_auc"] <= 1.0
        assert info["n_train_molecules"] > 0
        assert info["n_test_molecules_held_out"] > 0
        assert info["n_tasks"] == 12

    def test_singleton_reused_across_calls(self):
        p1 = get_predictor()
        p2 = get_predictor()
        assert p1 is p2

    def test_empty_smiles_does_not_crash(self):
        predictor = get_predictor()
        result = predictor.predict("")
        assert len(result) == 12


class TestPredictWithExplanation:
    """2026-08-15: predict_with_explanation() surfaces the real per-token
    attention weight GroverMultiHeadAttention already computed internally
    (return_amplitudes) but never exposed — closes a documented XAI gap
    (docs/AQOE) without retraining the checkpoint."""

    def test_predictions_match_plain_predict(self):
        """The explanation path must not change what's being explained."""
        predictor = get_predictor()
        smiles = "CC(=O)Oc1ccccc1C(=O)O"  # aspirin
        plain = predictor.predict(smiles)
        explained = predictor.predict_with_explanation(smiles)
        assert explained["predictions"] == plain

    def test_token_importance_covers_every_smiles_character(self):
        predictor = get_predictor()
        smiles = "CCO"  # ethanol, 3 single-char tokens, no 2-char atoms
        result = predictor.predict_with_explanation(smiles)
        assert len(result["token_importance"]) == 3
        assert [t["token"] for t in result["token_importance"]] == ["C", "C", "O"]
        assert [t["position"] for t in result["token_importance"]] == [0, 1, 2]

    def test_token_importance_handles_two_char_atoms(self):
        predictor = get_predictor()
        smiles = "ClCCl"  # 2 Cl (2-char tokens) + 1 C
        result = predictor.predict_with_explanation(smiles)
        tokens = [t["token"] for t in result["token_importance"]]
        assert tokens == ["Cl", "C", "Cl"]

    def test_attention_weights_are_real_valued_and_bounded(self):
        predictor = get_predictor()
        result = predictor.predict_with_explanation("CC(=O)Oc1ccccc1C(=O)O")
        for t in result["token_importance"]:
            assert 0.0 <= t["attention_weight"] <= 1.0
            assert 0.0 <= t["relative_importance"] <= 1.0

    def test_relative_importance_is_min_max_normalized_within_molecule(self):
        predictor = get_predictor()
        result = predictor.predict_with_explanation("CC(=O)Oc1ccccc1C(=O)O")
        rel = [t["relative_importance"] for t in result["token_importance"]]
        assert min(rel) == 0.0
        assert max(rel) == 1.0

    def test_deterministic_in_eval_mode(self):
        predictor = get_predictor()
        smiles = "CC(=O)Oc1ccccc1C(=O)O"
        r1 = predictor.predict_with_explanation(smiles)
        r2 = predictor.predict_with_explanation(smiles)
        assert r1["token_importance"] == r2["token_importance"]

    def test_explanation_note_discloses_it_is_not_causal_attribution(self):
        """Honest-disclosure requirement: attention weight != causal proof."""
        predictor = get_predictor()
        result = predictor.predict_with_explanation("CCO")
        assert "not a formal causal attribution" in result["explanation_note"]

    def test_empty_smiles_returns_empty_token_importance_not_crash(self):
        predictor = get_predictor()
        result = predictor.predict_with_explanation("")
        assert result["token_importance"] == []
        assert len(result["predictions"]) == 12
