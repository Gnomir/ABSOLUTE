# -*- coding: utf-8 -*-
"""Guard: no script may regenerate a production module wholesale (ISS-075).

`scripts/implement_p1_geometric_optimizations.py` was a one-shot scaffolder
from July 2026. It carried `core/poincare_disk_metric.py` and
`tests/unit/test_p1_geometric_optimizations.py` as embedded string literals
and wrote them with `Path(...).write_text(...)`. It was never retired, so
running it again at any point would have silently reverted the canonical
`PoincareDiskMetric` to its July state -- dropping `MANTISSA_HORIZON_N`, the
Paper 09 four-tier dispatch, and ISS-064's horizon correction -- and
overwritten the test file with assertions for a regime vocabulary
(`exact`/`log_scalar`/`hyperbolic`) that production has never returned.

That vocabulary is how the problem surfaced: three tests in
test_p1_geometric_optimizations.py had been red because they came from the
scaffolder, not from the code. tests/unit/test_poincare_engine.py had
root-caused the same mismatch on 2026-08-16 and fixed its own six
assertions -- only its own. The instance was fixed; the source was not.

The distinction this guard draws is deliberate:

* a PATCH script reads the target, edits the text, writes it back. It
  composes with whatever the file has become, so it stays honest as the
  file evolves. `scripts/apply_p0_pharma_fixes.py` and the three
  `apply_*_poincare_integration.py` scripts are of this kind and are fine.
* a GENERATOR script writes content it holds itself. Its copy is frozen at
  the moment it was written, so every later improvement to the real file is
  something it will undo. That is what is banned here.

So the rule is not "scripts may not write to core/" -- it is "a script that
writes a production module must have read it first".
"""

import ast
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Directories that hold production code the rest of the system imports.
_PRODUCTION_PREFIXES = ("core/", "api/", "engines/", "kernel/", "utils/")

# Directories that hold scripts, i.e. things that may be run by hand.
_SCRIPT_DIRS = ("scripts", "experiments", "tools", "demonstration")


def _production_write_targets(tree: ast.AST) -> set:
    """Paths under a production directory that this file passes to Path()."""
    targets = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = getattr(func, "id", None) or getattr(func, "attr", None)
        if name != "Path" or not node.args:
            continue
        arg = node.args[0]
        if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str):
            continue
        value = arg.value.replace("\\", "/")
        if value.endswith(".py") and value.startswith(_PRODUCTION_PREFIXES):
            targets.add(value)
    return targets


def test_no_script_regenerates_a_production_module():
    offenders = []
    for d in _SCRIPT_DIRS:
        root = PROJECT_ROOT / d
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            source = path.read_text(encoding="utf-8", errors="replace")
            if "write_text" not in source and "open(" not in source:
                continue
            try:
                tree = ast.parse(source, filename=str(path))
            except SyntaxError:
                continue
            targets = _production_write_targets(tree)
            if not targets:
                continue
            # A patch script reads what it is about to rewrite.
            if "read_text" in source or "readlines" in source:
                continue
            offenders.append(
                f"{path.relative_to(PROJECT_ROOT).as_posix()} -> "
                + ",".join(sorted(targets))
            )
    assert not offenders, (
        "a script writes a production module from content it holds itself, so "
        "running it reverts that module to the script's own frozen copy "
        "(ISS-075). Make it read-modify-write, or move it to "
        "docs/06-archive/: " + "; ".join(offenders)
    )


def test_archived_scaffolder_stays_archived():
    """The one that caused ISS-075 must not come back to scripts/."""
    live = PROJECT_ROOT / "scripts/implement_p1_geometric_optimizations.py"
    archived = (PROJECT_ROOT / "docs/06-archive/one-shot-scaffolders"
                / "implement_p1_geometric_optimizations.py")
    assert not live.exists(), (
        "implement_p1_geometric_optimizations.py is back in scripts/ -- it "
        "overwrites core/poincare_disk_metric.py with its July 2026 copy"
    )
    assert archived.exists(), (
        "the archived copy is gone; it is kept for provenance, not for use "
        "(AGENT_ONBOARDING_PIPELINE Етап 6: archive, do not delete silently)"
    )


def test_regime_vocabulary_has_one_live_source():
    """The vocabulary that caused this must not have two live producers.

    `ABSOLUTE_COLAB/core/poincare_disk_metric.py` still returns the old
    `exact`/`log_scalar`/`hyperbolic`/`event_horizon` names. That is a
    separate Colab deployment copy whose `regime_classification` has no
    importer anywhere in that package (checked), so it is recorded in
    docs/ISSUES_JOURNAL.md ISS-076 rather than changed here -- altering a
    second deployment's behaviour is not part of making these tests honest.
    This test pins what the live production source says, so that if the two
    ever converge or diverge further, it is a decision and not a drift.
    """
    from core.poincare_disk_metric import PoincareDiskMetric, MANTISSA_HORIZON_N

    metric = PoincareDiskMetric()
    produced = {metric.regime_classification(n)[0] for n in (
        1, 53, MANTISSA_HORIZON_N - 1, MANTISSA_HORIZON_N, 1023, 1024,
        5_000, 5_000_000_000, 5_000_000_001,
    )}
    assert produced == {
        "rust_native", "asymptotic", "wasm_log_scalar", "wasm_unlimited",
    }, f"production tier vocabulary changed: {sorted(produced)}"

    stale = {"exact", "log_scalar", "hyperbolic", "event_horizon"}
    assert not (produced & stale), (
        "production is returning the maths-regime vocabulary from the "
        "scaffolder again (ISS-075)"
    )
