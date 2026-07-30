"""
conftest.py for tests/unit/ — AQUA-LLM pipeline tests
=======================================================
Pre-loads ABSOLUTE_COLAB/core modules into sys.modules BEFORE pytest
collects test files. This avoids the 'core' package conflict where the
root conftest.py caches ROOT/core as sys.modules['core'].

How it works:
    Python's import system checks sys.modules['pkg.submodule'] FIRST,
    before looking up the submodule inside the parent package's __path__.
    So pre-registering 'core.paged_grover_cache' → ABSOLUTE_COLAB version
    makes all 'from core.paged_grover_cache import ...' use COLAB code,
    even though sys.modules['core'] still points to ROOT/core.

Load order respects dependencies:
    paged_grover_cache (no COLAB imports)
    → aqua_longcontext  (imports canonical_theta from paged_grover_cache)
    → aqua_lm_trainer   (imports canonical_theta from paged_grover_cache)
    → grover_attention  (standalone COLAB module)
"""
import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
COLAB_CORE = ROOT / "ABSOLUTE_COLAB" / "core"


def _preload_colab(sys_module_name: str, filename: str) -> None:
    """
    Load a file from ABSOLUTE_COLAB/core/ and register it in sys.modules
    under the given name. Skips if already loaded.
    """
    if sys_module_name in sys.modules:
        return
    file_path = COLAB_CORE / filename
    if not file_path.exists():
        return
    spec = importlib.util.spec_from_file_location(sys_module_name, file_path)
    if spec is None:
        return
    mod = importlib.util.module_from_spec(spec)
    sys.modules[sys_module_name] = mod  # register BEFORE exec_module (handles circular)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:
        # Leave partial module in sys.modules so dependent tests get a clear error
        import warnings
        warnings.warn(f"[AQUA conftest] Failed to load {filename}: {exc}")


def pytest_configure(config):
    """Pre-load COLAB modules in dependency order before test collection."""
    # Ensure ROOT is in sys.path. ABSOLUTE_COLAB is deliberately NOT added:
    # _preload_colab() below loads COLAB files by direct file path
    # (importlib.util.spec_from_file_location), so it never needs
    # ABSOLUTE_COLAB on sys.path — and adding it ahead of ROOT here
    # previously shadowed the real core/ package for every test in this
    # directory (e.g. `from core.poincare_disk_metric import
    # MANTISSA_HORIZON_N` resolved to ABSOLUTE_COLAB/core's stale copy,
    # which lacks that symbol — found 2026-07-30 when the two copies
    # diverged for the first time in a way that made the shadowing visible).
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    # Load in strict dependency order:
    _preload_colab("core.paged_grover_cache",   "paged_grover_cache.py")
    _preload_colab("core.aqua_longcontext",      "aqua_longcontext.py")
    _preload_colab("core.aqua_lm_trainer",       "aqua_lm_trainer.py")
    _preload_colab("core.grover_attention",      "grover_attention.py")
    _preload_colab("core.qalf_loss",             "qalf_loss.py")
    _preload_colab("core.n_annealing_colab",     "n_annealing.py")  # COLAB variant
    _preload_colab("core.modality_bridge",        "modality_bridge.py")
    _preload_colab("core.aqua_generator",         "aqua_generator.py")
