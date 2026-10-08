"""
Extended conformance vector tests — Direction C.

Verifies the expanded _CANONICAL_CHALLENGES list (20 vectors: 8+8+4)
and correctness of _aqpu_p_reference across all three regimes.

Patent claim 14: self-diagnostic module with 20 canonical vectors,
8 Regime I (N≤53) + 8 Regime II (54≤N≤1023) + 4 Regime III (N>1023).

Run:
  cd D:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher
  python -m pytest tests/test_conformance_extended.py -v
"""
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

for _mod in ("tkinter", "tkinter.ttk", "tkinter.filedialog",
             "tkinter.messagebox", "tkinter.simpledialog"):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

if "serial" not in sys.modules:
    sys.modules["serial"] = MagicMock()


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def challenges():
    from flasher import _CANONICAL_CHALLENGES
    return _CANONICAL_CHALLENGES

@pytest.fixture(scope="module")
def p_ref():
    from flasher import _aqpu_p_reference
    return _aqpu_p_reference


# ══════════════════════════════════════════════════════════════════════════════
# §1  Structure — 20 vectors with correct distribution
# ══════════════════════════════════════════════════════════════════════════════

class TestCanonicalChallengesStructure:

    def test_total_count_is_20(self, challenges):
        assert len(challenges) == 20

    def test_regime_i_count_is_8(self, challenges):
        count = sum(1 for ch in challenges if ch["regime"] == "exact")
        assert count == 8, f"Expected 8 Regime I vectors, got {count}"

    def test_regime_ii_count_is_8(self, challenges):
        count = sum(1 for ch in challenges if ch["regime"] == "logscale")
        assert count == 8, f"Expected 8 Regime II vectors, got {count}"

    def test_regime_iii_count_is_4(self, challenges):
        count = sum(1 for ch in challenges if ch["regime"] == "underflow")
        assert count == 4, f"Expected 4 Regime III vectors, got {count}"

    def test_all_three_regimes_present(self, challenges):
        regimes = {ch["regime"] for ch in challenges}
        assert regimes == {"exact", "logscale", "underflow"}

    def test_each_entry_has_required_keys(self, challenges):
        for ch in challenges:
            assert "N" in ch
            assert "P_ref" in ch
            assert "regime" in ch
            assert "tol" in ch

    def test_n_values_are_positive_ints(self, challenges):
        for ch in challenges:
            assert isinstance(ch["N"], int) and ch["N"] >= 1

    def test_n_values_are_strictly_increasing(self, challenges):
        ns = [ch["N"] for ch in challenges]
        assert ns == sorted(ns), "N values must be in ascending order"

    def test_no_duplicate_n_values(self, challenges):
        ns = [ch["N"] for ch in challenges]
        assert len(ns) == len(set(ns))

    def test_regime_i_n_values_all_le_53(self, challenges):
        for ch in challenges:
            if ch["regime"] == "exact":
                assert ch["N"] <= 53, f"Regime I N={ch['N']} must be ≤53"

    def test_regime_ii_n_values_in_range(self, challenges):
        for ch in challenges:
            if ch["regime"] == "logscale":
                assert 54 <= ch["N"] <= 1023, \
                    f"Regime II N={ch['N']} must be in [54,1023]"

    def test_regime_iii_n_values_gt_1023(self, challenges):
        for ch in challenges:
            if ch["regime"] == "underflow":
                assert ch["N"] > 1023, f"Regime III N={ch['N']} must be >1023"

    def test_tolerances_are_positive(self, challenges):
        for ch in challenges:
            assert ch["tol"] > 0


# ══════════════════════════════════════════════════════════════════════════════
# §2  P_ref values correctness
# ══════════════════════════════════════════════════════════════════════════════

class TestConformanceVectorValues:

    def test_all_20_vectors_pass(self, challenges, p_ref):
        failures = []
        for ch in challenges:
            P = p_ref(ch["N"])
            delta = abs(P - ch["P_ref"])
            if delta > ch["tol"]:
                failures.append(f"N={ch['N']}: P={P:.10f} ref={ch['P_ref']:.10f} Δ={delta:.2e} tol={ch['tol']:.2e}")
        assert failures == [], "Conformance failures:\n" + "\n".join(failures)

    def test_n1_p_ref_is_nontrivial(self, challenges):
        ch = next(c for c in challenges if c["N"] == 1)
        assert 0.70 < ch["P_ref"] < 0.80, f"N=1: expected P≈0.726, got {ch['P_ref']}"

    def test_n2_p_ref_close_to_one(self, challenges):
        ch = next(c for c in challenges if c["N"] == 2)
        assert ch["P_ref"] > 0.99

    def test_n3_p_ref_is_nontrivial(self, challenges):
        ch = next(c for c in challenges if c["N"] == 3)
        assert 0.95 < ch["P_ref"] < 0.975

    def test_n4_p_ref_matches_reference(self, p_ref):
        P = p_ref(4)
        assert abs(P - 0.96822834) < 1e-6

    def test_regime_iii_all_exact_one(self, challenges):
        for ch in challenges:
            if ch["regime"] == "underflow":
                assert ch["P_ref"] == 1.0

    def test_p_ref_in_unit_interval(self, challenges):
        for ch in challenges:
            assert 0.0 <= ch["P_ref"] <= 1.0, \
                f"N={ch['N']}: P_ref={ch['P_ref']} not in [0,1]"


# ══════════════════════════════════════════════════════════════════════════════
# §3  Regime boundary correctness
# ══════════════════════════════════════════════════════════════════════════════

class TestRegimeBoundaries:

    def test_n53_is_regime_i(self, challenges):
        ch = next(c for c in challenges if c["N"] == 53)
        assert ch["regime"] == "exact"

    def test_n54_is_regime_ii(self, challenges):
        ch = next(c for c in challenges if c["N"] == 54)
        assert ch["regime"] == "logscale"

    def test_n1023_is_regime_ii(self, challenges):
        ch = next(c for c in challenges if c["N"] == 1023)
        assert ch["regime"] == "logscale"

    def test_n1024_is_regime_iii(self, challenges):
        ch = next(c for c in challenges if c["N"] == 1024)
        assert ch["regime"] == "underflow"

    def test_n1025_is_regime_iii(self, challenges):
        ch = next(c for c in challenges if c["N"] == 1025)
        assert ch["regime"] == "underflow"

    def test_regime_i_boundary_tighter_tol(self, challenges):
        for ch in challenges:
            if ch["regime"] == "exact" and ch["N"] <= 10:
                assert ch["tol"] <= 1e-5, \
                    f"N={ch['N']}: non-trivial Regime I should have tol≤1e-5"


# ══════════════════════════════════════════════════════════════════════════════
# §4  Reference function properties
# ══════════════════════════════════════════════════════════════════════════════

class TestReferenceFunction:

    def test_n0_returns_zero(self, p_ref):
        assert p_ref(0) == 0.0

    def test_n1024_returns_exact_one(self, p_ref):
        assert p_ref(1024) == 1.0

    def test_n1000000_returns_exact_one(self, p_ref):
        assert p_ref(1_000_000) == 1.0

    def test_n1_is_between_zero_and_one(self, p_ref):
        P = p_ref(1)
        assert 0.0 < P < 1.0

    def test_all_regime_i_results_in_unit_interval(self, p_ref):
        for N in [1, 2, 3, 4, 5, 10, 52, 53]:
            P = p_ref(N)
            assert 0.0 <= P <= 1.0, f"N={N}: P={P} not in [0,1]"

    def test_large_n_convergence(self, p_ref):
        for N in [100, 500, 1000]:
            assert p_ref(N) >= 0.999, f"N={N}: expected P≥0.999"

    def test_regime_iii_all_exactly_one(self, p_ref):
        for N in [1024, 1025, 2048, 10_000, 5_000_000_000]:
            assert p_ref(N) == 1.0, f"N={N}: expected P=1.0 exactly"
