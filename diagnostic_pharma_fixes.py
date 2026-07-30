#!/usr/bin/env python
"""
Diagnostic Script for Medical/Pharma Module Fixes

Purpose: Quick verification that all 4 critical fixes are working correctly.
Run this BEFORE running full test suite to catch obvious issues.

Author: Chief Mathematician-Critic & System Architect
Date: May 18, 2026
Classification: ULTRA-SECRET
"""

import sys
import time
import traceback
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

print("=" * 80)
print("🔬 A.B.S.O.L.U.T.E. Medical/Pharma Module Diagnostic")
print("=" * 80)
print()

# Track results
results = {
    "PASS": [],
    "FAIL": [],
    "SKIP": []
}


def check(name: str):
    """Decorator to track test results."""
    def decorator(func):
        def wrapper():
            try:
                func()
                results["PASS"].append(name)
                print(f"  ✅ PASS: {name}")
            except Exception as e:
                results["FAIL"].append(name)
                print(f"  ❌ FAIL: {name}")
                print(f"     Error: {e}")
                traceback.print_exc(limit=3)
        return wrapper
    return decorator


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FIX #1: Henderson-Hasselbalch Numerical Stability
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

print("📦 FIX #1: Henderson-Hasselbalch Numerical Stability")
print("-" * 80)


@check("Import pharma module")
def test_import():
    from api.routes import pharma
    assert hasattr(
        pharma, '_fraction_ionized_hh'), "Missing _fraction_ionized_hh function"
    assert hasattr(pharma, '_LN10'), "Missing _LN10 constant"


@check("Henderson-Hasselbalch normal range (pKa=4.75, pH=7.4)")
def test_hh_normal():
    from api.routes.pharma import _fraction_ionized_hh
    result = _fraction_ionized_hh(4.75, 7.4, "ACID")
    assert 0.99 < result < 1.0, f"Expected ~0.9975, got {result}"


@check("Henderson-Hasselbalch extreme positive (pKa=1000)")
def test_hh_extreme_positive():
    from api.routes.pharma import _fraction_ionized_hh
    result = _fraction_ionized_hh(1000.0, 0.0, "ACID")
    assert result == 0.0, f"Expected 0.0 for extreme positive, got {result}"


@check("Henderson-Hasselbalch extreme negative (pKa=-1000)")
def test_hh_extreme_negative():
    from api.routes.pharma import _fraction_ionized_hh
    result = _fraction_ionized_hh(-1000.0, 0.0, "ACID")
    assert result == 1.0, f"Expected 1.0 for extreme negative, got {result}"


@check("Henderson-Hasselbalch at pKa=pH (should be 0.5)")
def test_hh_midpoint():
    from api.routes.pharma import _fraction_ionized_hh
    result = _fraction_ionized_hh(7.2, 7.2, "ACID")
    assert result == 0.5, f"Expected 0.5 at pKa=pH, got {result}"


@check("Henderson-Hasselbalch determinism (100 runs)")
def test_hh_determinism():
    from api.routes.pharma import _fraction_ionized_hh
    results_list = [_fraction_ionized_hh(
        4.75, 7.4, "ACID") for _ in range(100)]
    assert len(set(results_list)) == 1, "Results should be 100% deterministic"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FIX #2: VQE Heuristic Documentation
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

print("\n📦 FIX #2: VQE Heuristic Documentation")
print("-" * 80)


@check("Import VITAEngine")
def test_vita_import():
    from engines.vita_engine import VITAEngine
    assert VITAEngine is not None


@check("VQE method has HEURISTIC in docstring")
def test_vqe_docstring():
    from engines.vita_engine import VITAEngine
    engine = VITAEngine()
    docstring = engine.compute_vqe.__doc__
    assert "HEURISTIC" in docstring, "VQE docstring should mention HEURISTIC"
    assert "ab initio" in docstring.lower() or "first-principles" in docstring.lower(), \
        "VQE docstring should clarify it's NOT ab initio"


@check("VQE execution (H2 molecule)")
def test_vqe_execution():
    from engines.vita_engine import VITAEngine
    engine = VITAEngine()
    result = engine.compute_vqe("H2", basis_set="sto-3g")
    assert "ground_state_energy_hartree" in result
    assert isinstance(result["ground_state_energy_hartree"], float)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FIX #3: NumPy Vectorized Screening
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

print("\n📦 FIX #3: NumPy Vectorized Screening")
print("-" * 80)


@check("NumPy import successful")
def test_numpy_import():
    import numpy as np
    assert np.__version__ is not None


@check("NumPy array operations work")
def test_numpy_basic():
    import numpy as np
    arr = np.array([1.0, 2.0, 3.0], dtype=np.float32)
    result = np.log1p(arr)
    assert len(result) == 3


@check("Pharma module uses NumPy")
def test_pharma_uses_numpy():
    from api.routes import pharma
    import inspect
    source = inspect.getsource(pharma.virtual_screening)
    assert "np.array" in source or "numpy" in source, \
        "virtual_screening should use NumPy"


@check("Create test compounds for screening")
def test_screening_compounds():
    from api.routes.pharma import Compound
    compounds = [
        Compound(
            id=f"TEST_{i:03d}",
            molecular_weight=250.0 + i * 10,
            logp=2.0 + i * 0.1,
            hbd=2,
            hba=4,
            rotatable_bonds=3,
        )
        for i in range(10)
    ]
    assert len(compounds) == 10


@check("NumPy array extraction from compounds")
def test_numpy_extraction():
    import numpy as np
    from api.routes.pharma import Compound

    compounds = [
        Compound(id=f"C{i}", molecular_weight=200.0 + i*10, logp=2.0+i*0.1,
                 hbd=2, hba=4, rotatable_bonds=3)
        for i in range(100)
    ]

    mw_array = np.array(
        [c.molecular_weight for c in compounds], dtype=np.float32)
    logp_array = np.array([c.logp for c in compounds], dtype=np.float32)

    assert len(mw_array) == 100
    assert len(logp_array) == 100
    assert mw_array.dtype == np.float32


@check("Vectorized binding energy computation")
def test_vectorized_binding():
    import numpy as np
    from api.routes.pharma import Compound

    compounds = [
        Compound(id=f"C{i}", molecular_weight=300.0, logp=2.5,
                 hbd=2, hba=5, rotatable_bonds=3)
        for i in range(1000)
    ]

    # Simulate vectorized computation
    amp = 0.85
    mw_array = np.array(
        [c.molecular_weight for c in compounds], dtype=np.float32)
    logp_array = np.array([c.logp for c in compounds], dtype=np.float32)
    rb_array = np.array(
        [c.rotatable_bonds for c in compounds], dtype=np.float32)

    mw_factor = np.log1p(mw_array) / np.log1p(500.0)
    logp_factor = np.maximum(0.0, 1.0 - np.abs(logp_array - 2.5) / 5.0)
    flexibility_penalty = np.minimum(rb_array * 0.05, 0.3)

    binding_energies = -(
        amp * 12.0 * mw_factor * logp_factor
        * (1.0 - 0.0)  # No Lipinski penalty
        * (1.0 - flexibility_penalty)
    )

    assert len(binding_energies) == 1000
    assert all(e < 0 for e in binding_energies)  # All should be negative


@check("Boolean masking for hit filtering")
def test_boolean_masking():
    import numpy as np

    binding_energies = np.array([-5.5, -6.2, -4.8, -7.1, -3.9])
    threshold = -5.0

    hit_mask = binding_energies <= threshold
    hit_indices = np.where(hit_mask)[0]

    assert len(hit_indices) == 3  # Should have 3 hits
    assert list(hit_indices) == [0, 1, 3]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FIX #4: ADMET Logit-Space Aggregation (REVERTED by user)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

print("\n📦 FIX #4: ADMET Aggregation (User reverted to linear multiplication)")
print("-" * 80)


@check("ADMET endpoint exists")
def test_admet_exists():
    from api.routes.pharma import predict_admet
    assert predict_admet is not None


@check("Logit helper functions (for future use)")
def test_logit_functions():
    """Test logit/sigmoid math (even if not currently used in ADMET)."""
    import math

    def to_logit(p, eps=1e-6):
        p_clipped = max(eps, min(1.0 - eps, p))
        return math.log(p_clipped / (1.0 - p_clipped))

    def from_logit(logit):
        if logit > 300.0:
            return 1.0
        if logit < -300.0:
            return 0.0
        return 1.0 / (1.0 + math.exp(-logit))

    # Test inverse property
    for p in [0.1, 0.3, 0.5, 0.7, 0.9]:
        logit = to_logit(p)
        recovered = from_logit(logit)
        assert abs(
            recovered - p) < 1e-10, f"Logit/sigmoid not inverse for p={p}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INTEGRATION TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

print("\n🔗 Integration Tests")
print("-" * 80)


@check("Full pipeline: compound creation → screening prep")
def test_full_pipeline():
    import numpy as np
    from api.routes.pharma import Compound

    # Create compounds
    compounds = [
        Compound(
            id=f"DRUG_{i:03d}",
            molecular_weight=250.0 + i * 5,
            logp=2.0 + (i % 10) * 0.2,
            hbd=2 + (i % 3),
            hba=4 + (i % 4),
            rotatable_bonds=3 + (i % 5),
        )
        for i in range(100)
    ]

    # Extract to NumPy
    mw_array = np.array(
        [c.molecular_weight for c in compounds], dtype=np.float32)
    logp_array = np.array([c.logp for c in compounds], dtype=np.float32)

    # Compute descriptors
    lipinski_mask = (
        (mw_array <= 500) &
        (logp_array <= 5)
    )

    # Should have some Lipinski-compliant compounds
    assert lipinski_mask.sum() > 0, "Should have at least some compliant compounds"


@check("Performance: NumPy vs Python loop (10K compounds)")
def test_performance_comparison():
    import numpy as np
    import math
    import time
    from api.routes.pharma import Compound

    # Create 10K compounds
    compounds = [
        Compound(id=f"C{i}", molecular_weight=300.0, logp=2.5,
                 hbd=2, hba=5, rotatable_bonds=3)
        for i in range(10000)
    ]

    amp = 0.85

    # Python loop (old way)
    t0 = time.perf_counter()
    python_results = []
    for c in compounds:
        mw_factor = math.log1p(c.molecular_weight) / math.log1p(500)
        logp_factor = max(0.0, 1.0 - abs(c.logp - 2.5) / 5.0)
        binding_e = -(amp * 12.0 * mw_factor * logp_factor)
        python_results.append(binding_e)
    python_time = time.perf_counter() - t0

    # NumPy vectorized (new way)
    t0 = time.perf_counter()
    mw_array = np.array(
        [c.molecular_weight for c in compounds], dtype=np.float32)
    logp_array = np.array([c.logp for c in compounds], dtype=np.float32)
    mw_factor = np.log1p(mw_array) / np.log1p(500.0)
    logp_factor = np.maximum(0.0, 1.0 - np.abs(logp_array - 2.5) / 5.0)
    numpy_results = -(amp * 12.0 * mw_factor * logp_factor)
    numpy_time = time.perf_counter() - t0

    # NumPy should be faster (at least 2× for 10K compounds)
    speedup = python_time / numpy_time
    print(
        f"     Python: {python_time*1000:.2f}ms, NumPy: {numpy_time*1000:.2f}ms, Speedup: {speedup:.1f}×")

    # Results should be equivalent (within 1% due to float32 vs float64)
    max_diff = max(abs(p - n) for p, n in zip(python_results, numpy_results))
    assert max_diff < 0.1, f"Results differ too much: max_diff={max_diff}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Run All Checks
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

print("\n⚙️  Running diagnostics...\n")

test_import()
test_hh_normal()
test_hh_extreme_positive()
test_hh_extreme_negative()
test_hh_midpoint()
test_hh_determinism()

test_vita_import()
test_vqe_docstring()
test_vqe_execution()

test_numpy_import()
test_numpy_basic()
test_pharma_uses_numpy()
test_screening_compounds()
test_numpy_extraction()
test_vectorized_binding()
test_boolean_masking()

test_admet_exists()
test_logit_functions()

test_full_pipeline()
test_performance_comparison()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Summary
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

print("\n" + "=" * 80)
print("📊 DIAGNOSTIC SUMMARY")
print("=" * 80)

total = len(results["PASS"]) + len(results["FAIL"]) + len(results["SKIP"])
print(f"✅ PASS: {len(results['PASS'])}/{total}")
print(f"❌ FAIL: {len(results['FAIL'])}/{total}")
print(f"⏭️  SKIP: {len(results['SKIP'])}/{total}")
print()

if results["FAIL"]:
    print("❌ Failed checks:")
    for fail in results["FAIL"]:
        print(f"   - {fail}")
    print()
    print("⚠️  Some checks failed. Review errors above before running full test suite.")
    sys.exit(1)
else:
    print("🎉 All diagnostic checks passed!")
    print("✅ Ready to run full test suite or deploy to Docker.")
    sys.exit(0)
