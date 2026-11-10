# -*- coding: utf-8 -*-
"""ISS-042: every bundled model in core/ml_models/ must load under the
installed scikit-learn without InconsistentVersionWarning. A mismatch
means predictions may silently differ from the ones the models were
validated with (sklearn's own warning: "might lead to breaking code or
invalid results"). requirements*.txt pin the exact pickling version."""
import warnings
from pathlib import Path

import joblib
import pytest
import sklearn
from sklearn.exceptions import InconsistentVersionWarning

_MODEL_DIR = Path(__file__).resolve().parents[2] / "core" / "ml_models"
_MODELS = sorted(_MODEL_DIR.glob("*.joblib"))


def test_models_present():
    assert _MODELS, f"no .joblib models under {_MODEL_DIR}"


@pytest.mark.parametrize("path", _MODELS, ids=lambda p: p.name)
def test_model_loads_without_version_mismatch(path):
    with warnings.catch_warnings():
        warnings.simplefilter("error", InconsistentVersionWarning)
        joblib.load(path)


@pytest.mark.parametrize("req", ["requirements.txt", "requirements.docker.txt"])
def test_requirements_pin_installed_version(req):
    text = (_MODEL_DIR.parents[1] / req).read_text(encoding="utf-8")
    assert f"scikit-learn=={sklearn.__version__}" in text, (
        f"{req} must pin scikit-learn=={sklearn.__version__} (the version the models load cleanly with)")
