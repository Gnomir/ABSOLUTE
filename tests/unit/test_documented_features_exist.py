# -*- coding: utf-8 -*-
"""Guard: a document may not mark a feature IMPLEMENTED unless it exists (ISS-073).

Paper #26 Section 6.2 listed three items as **IMPLEMENTED**, naming the file
for each. `docs/CHANGELOG.md` [7.1.0] went further and reported measurements
for one of them -- "+0.42% energy improvement (random QUBO), -3.7% time
overhead" and "100% CERTIFIED confidence across all 40 test instances".

One of the three did not exist. `EnhancedLandscapeConfig` had no
`curvature_guided` field, `EnhancedAmplitudeLandscape` had no
`_curvature_guided_refinement` method, `git log -S curvature_guided --
core/alo_enhanced.py` was empty, and none of the eight dated snapshots under
D:\\backup contained it either. It was never written, so those numbers were
never produced by any code -- and when the feature was finally implemented
(10.11.2026) the real figures came out +0.58% / +0.83% energy at +50..74%
time, i.e. the time claim had the wrong SIGN.

The same claim also sat in `experiments/alo_calibration/run_paper26_
integration_benchmark.py`, which passed `curvature_guided=` to a frozen
dataclass that had no such field -- so the benchmark behind the published
numbers could not have run.

This guard makes a documented claim checkable: every entry below names a
document that asserts a feature, and the symbol that assertion requires. The
import is what fails, not a docstring.
"""

import importlib
import re
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# (document, quoted claim fragment, module, attribute path within it)
_CLAIMS = [
    (
        "docs/papers/PAPER_26_AMPLITUDE_MANIFOLD_GEOMETRY_v3.md",
        "curvature-guided refinement",
        "core.alo_enhanced",
        "EnhancedLandscapeConfig.curvature_guided",
    ),
    (
        "docs/papers/PAPER_26_AMPLITUDE_MANIFOLD_GEOMETRY_v3.md",
        "curvature-guided refinement",
        "core.alo_enhanced",
        "EnhancedAmplitudeLandscape._curvature_guided_refinement",
    ),
    (
        "docs/papers/PAPER_26_AMPLITUDE_MANIFOLD_GEOMETRY_v3.md",
        "core/amplitude_certifier.py",
        "core.amplitude_certifier",
        "AmplitudeCertifier.certify",
    ),
    (
        "docs/CHANGELOG.md",
        "Curvature-guided refinement in EnhancedALO",
        "core.alo_enhanced",
        "EnhancedLandscapeConfig.curvature_k_threshold",
    ),
]


def _resolve(module_name: str, dotted: str):
    obj = importlib.import_module(module_name)
    for part in dotted.split("."):
        obj = getattr(obj, part)
    return obj


@pytest.mark.parametrize(
    "doc,fragment,module,dotted",
    _CLAIMS,
    ids=[f"{c[0].split('/')[-1]}:{c[3]}" for c in _CLAIMS],
)
def test_documented_feature_actually_exists(doc, fragment, module, dotted):
    """The document still makes the claim, and the claim is still true."""
    path = PROJECT_ROOT / doc
    assert path.exists(), f"{doc} is gone -- prune this claim from the guard"
    text = path.read_text(encoding="utf-8", errors="replace")
    if fragment.lower() not in text.lower():
        pytest.skip(
            f"{doc} no longer claims {fragment!r} -- nothing left to guard"
        )
    try:
        _resolve(module, dotted)
    except (ImportError, AttributeError) as exc:
        pytest.fail(
            f"{doc} says {fragment!r} is implemented, but "
            f"{module}.{dotted} does not exist: {exc} (ISS-073)"
        )


def test_benchmark_scripts_only_pass_config_fields_that_exist():
    """A script that configures a frozen dataclass with a missing field
    cannot have produced the numbers published from it.

    `run_paper26_integration_benchmark.py` passed `curvature_guided=` for
    months while `EnhancedLandscapeConfig` was frozen and had no such field,
    so every call raised TypeError.
    """
    import dataclasses
    from core.alo_enhanced import EnhancedLandscapeConfig

    known = {f.name for f in dataclasses.fields(EnhancedLandscapeConfig)}
    pattern = re.compile(r"EnhancedLandscapeConfig\(([^)]*)\)", re.S)
    kwarg = re.compile(r"(\w+)\s*=")

    offenders = []
    for d in ("experiments", "scripts", "core", "api"):
        root = PROJECT_ROOT / d
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            src = path.read_text(encoding="utf-8", errors="replace")
            if "EnhancedLandscapeConfig(" not in src:
                continue
            for call in pattern.findall(src):
                for name in kwarg.findall(call):
                    if name not in known:
                        offenders.append(
                            f"{path.relative_to(PROJECT_ROOT).as_posix()}: "
                            f"{name}="
                        )
    assert not offenders, (
        "EnhancedLandscapeConfig is a frozen dataclass -- these calls raise "
        "TypeError, so anything published from them is not a measurement "
        "(ISS-073): " + ", ".join(sorted(set(offenders)))
    )
