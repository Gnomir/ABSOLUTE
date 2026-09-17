# -*- coding: utf-8 -*-
"""Real trained-model toxicity prediction — AQUA (GroverMultiHeadAttention)
transformer trained on Tox21 (MoleculeNet, ~7831 molecules, 12 binary assay
endpoints), loaded once and reused for inference.

This is the first LEARNED model in the pharma pipeline — every other
prediction in api/routes/pharma.py (ADMET risk levels, PAINS alerts, QED,
Lipinski) is a closed-form heuristic formula over MW/logP/HBD/HBA/RotBonds.
This module instead predicts each Tox21 endpoint from the SMILES sequence
itself via a real trained classifier, with an honestly-reported held-out
validation ROC-AUC baked into the checkpoint at training time — not a
theoretical claim, a measured one (see scripts/train_aqua_toxicity_model.py).

Architecture and training pipeline (SmilesTokenizer, AQUAClassifier,
Tox21Dataset) are NOT redefined here — reused as-is from
benchmarks/tox21_aqua_benchmark.py, the same code already benchmarked
against a Softmax baseline transformer on the same task.
"""
import logging
import os
import sys
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)

_ROOT = Path(__file__).parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

CHECKPOINT_PATH = _ROOT / "core" / "checkpoints" / "aqua_tox21_classifier.pt"


class AQUAToxicityPredictor:
    """Loads the trained checkpoint once; `predict()` is pure inference (no grad).

    torch (and the benchmarks.tox21_aqua_benchmark module that depends on it)
    are imported lazily here, not at module level, and api/routes/pharma.py
    imports this module unconditionally at startup. A module-level
    `import torch` would crash the whole API on any deployment that lacks
    it, even for requests that never touch this predictor.

    K-302 correction (18.09.2026): the Docker API image no longer excludes
    torch -- requirements.docker.txt added the CPU-only wheel on 2026-08-11
    specifically so this predictor works live (see that file's own comment).
    The lazy-import-in-__init__ pattern stays regardless, as defense for any
    other deployment target without torch -- it just no longer blocks a
    module-level warm-up, see _warm_predictor() below.
    """

    def __init__(self, checkpoint_path: Path = CHECKPOINT_PATH):
        try:
            import torch
        except ImportError as exc:
            raise RuntimeError(
                "AQUA toxicity predictor requires PyTorch, which is not "
                "installed in this environment (deliberately excluded from "
                "the Docker API image). Install torch to use "
                "/pharma/toxicity-predict."
            ) from exc

        if not checkpoint_path.exists():
            raise FileNotFoundError(
                f"No trained checkpoint at {checkpoint_path}. Run "
                f"scripts/train_aqua_toxicity_model.py first."
            )

        from benchmarks.tox21_aqua_benchmark import (
            SmilesTokenizer, AQUAClassifier, _PAD_IDX,
        )

        self._torch = torch
        self._pad_idx = _PAD_IDX
        ckpt = torch.load(checkpoint_path, map_location="cpu", weights_only=False)

        self.tokenizer = SmilesTokenizer()
        self.tokenizer._tok2id = ckpt["tokenizer_vocab"]
        self.tokenizer._id2tok = {v: k for k, v in ckpt["tokenizer_vocab"].items()}

        self.max_len: int = ckpt["max_len"]
        self.tasks = ckpt["tasks"]
        self.metrics: Dict = ckpt["metrics"]
        self.n_train: int = ckpt["n_train"]
        self.n_test: int = ckpt["n_test"]
        self.dataset_source: str = ckpt["dataset"]

        self.model = AQUAClassifier(**ckpt["model_config"])
        self.model.load_state_dict(ckpt["model_state_dict"])
        self.model.eval()

    def predict(self, smiles: str) -> Dict[str, float]:
        """Return {task_name: probability} for all 12 Tox21 endpoints."""
        torch = self._torch
        ids = self.tokenizer.encode(smiles, self.max_len)
        x = torch.tensor([ids], dtype=torch.long)
        pad_mask = (x == self._pad_idx)
        with torch.no_grad():
            logits = self.model(x, pad_mask)
        probs = torch.sigmoid(logits)[0].tolist()
        return {task: round(float(p), 6) for task, p in zip(self.tasks, probs)}

    def predict_with_explanation(self, smiles: str) -> Dict:
        """Same prediction as predict(), plus real per-token attention
        weight from the model's own last GroverMultiHeadAttention layer.

        2026-08-15: closes a documented real gap (docs/AQOE/"Потреби які ми
        можемо забезпечити.txt" §2.2 — "ринку потрібні ADMET-моделі, які
        пояснюють власні рішення"). GroverMultiHeadAttention.forward()
        already computed a real per-key attention amplitude
        (return_amplitudes=True) -- it was just never threaded through
        AQUAEncoderLayer/AQUAClassifier or surfaced by this predictor.
        No retraining needed: the checkpoint's learned weights are
        unchanged, this only exposes an already-computed intermediate
        tensor from the forward pass.

        Honest scope: this is the real attention the model's last encoder
        layer paid to each input token -- a genuine signal from the model's
        own computation, not a fabricated heatmap. It is NOT a formal
        causal attribution method (unlike SHAP/Integrated Gradients) --
        attention weight shows what the model looked at, not proof that a
        token caused the prediction. Treat as a research-stage explainability
        signal, same caveat tier as the underlying predictions themselves.
        """
        torch = self._torch
        raw_tokens = self.tokenizer._tokenize(smiles)
        ids = self.tokenizer.encode(smiles, self.max_len)
        x = torch.tensor([ids], dtype=torch.long)
        pad_mask = (x == self._pad_idx)
        with torch.no_grad():
            logits, per_key_amp = self.model(x, pad_mask, return_amplitudes=True)
        probs = torch.sigmoid(logits)[0].tolist()
        predictions = {task: round(float(p), 6) for task, p in zip(self.tasks, probs)}

        amp = per_key_amp.tolist()
        # Position 0 is always <CLS> (see SmilesTokenizer.encode); positions
        # 1..len(raw_tokens) are the real SMILES tokens; the rest is <PAD>.
        # Only the real tokens are chemically meaningful to a researcher.
        n_real = min(len(raw_tokens), self.max_len - 1)
        weights = amp[1: 1 + n_real]
        w_min, w_max = (min(weights), max(weights)) if weights else (0.0, 0.0)
        w_range = (w_max - w_min) or 1.0
        token_importance = [
            {
                "position": i,
                "token": raw_tokens[i],
                "attention_weight": round(float(w), 6),
                "relative_importance": round(float((w - w_min) / w_range), 4),
            }
            for i, w in enumerate(weights)
        ]

        return {
            "predictions": predictions,
            "token_importance": token_importance,
            "explanation_method": "last-layer GroverMultiHeadAttention amplitude "
                                   "(cos²(2εθ)), averaged over batch/heads/query",
            "explanation_note": (
                "Real attention weight the model paid to each SMILES token when "
                "producing this prediction -- not a formal causal attribution "
                "(SHAP/Integrated Gradients). relative_importance is min-max "
                "normalized within this molecule only, for visual ranking, not "
                "cross-molecule comparison."
            ),
        }

    @property
    def model_info(self) -> Dict:
        return {
            "architecture": "AQUA transformer (GroverMultiHeadAttention, cos²(2εθ) attention)",
            "trained_on": self.dataset_source,
            "n_train_molecules": self.n_train,
            "n_test_molecules_held_out": self.n_test,
            "validation_macro_roc_auc": round(self.metrics.get("macro_auc", 0.0), 4),
            "validation_tasks_with_valid_auc": self.metrics.get("valid_tasks", 0),
            "n_tasks": len(self.tasks),
            "note": "Real learned model, not a heuristic formula — distinct from "
                    "the rule-based ADMET/toxicity fields elsewhere in this API. "
                    "Per-endpoint AUC varies (see validation_task_aucs); treat as "
                    "a research-stage screening signal, not a clinical assay result.",
        }


_predictor: Optional[AQUAToxicityPredictor] = None


def get_predictor() -> AQUAToxicityPredictor:
    """Process-wide singleton — checkpoint loaded once, reused across requests."""
    global _predictor
    if _predictor is None:
        _predictor = AQUAToxicityPredictor()
    return _predictor


def _warm_predictor() -> None:
    """K-302 (18.09.2026, audit/findings/K.md): same cold-start bug class
    as sascorer/novelty/target-reference/ADMET-ML (K-299/K-301) -- live-
    profiled in the real deployed container at ~1422ms singleton init
    (torch.load of the checkpoint) + ~230ms first predict() call, vs
    ~6.9ms/call steady-state. This module's own class docstring used to
    justify skipping a module-level warm-up here by claiming "the Docker
    API image deliberately excludes torch" -- that constraint was already
    lifted on 2026-08-11 (requirements.docker.txt added the CPU-only
    torch wheel specifically for this predictor), so the reason no longer
    applies; get_predictor() still fails soft (RuntimeError/FileNotFoundError)
    on any deployment where torch or the checkpoint genuinely is absent."""
    try:
        get_predictor().predict("C")
        logger.info("aqua_toxicity_predictor: model warm-up succeeded")
    except Exception as e:
        logger.warning("aqua_toxicity_predictor: warm-up failed (non-fatal): %s", e)


if os.environ.get("TEST_MODE", "").lower() != "true":
    _warm_predictor()
