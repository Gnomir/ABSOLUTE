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
