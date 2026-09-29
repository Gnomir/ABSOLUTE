"""Tests for core/plate_layout_qap.py -- HTS plate-layout QAP.

2026-08-12 (ROADMAP: first production use of core/qap_two_exchange_solver.py,
built and verified the same day against real QAPLIB chr12a). Requires rdkit
(Docker-only dependency, see requirements.docker.txt) -- skipped entirely
when unavailable, mirroring tests/unit/test_chemistry.py's pattern. Live-
verified inside the absolute-api container against 5 real EGFR inhibitors
(a structurally similar cluster) + 5 unrelated common drugs.
"""
import pytest

rdkit = pytest.importorskip("rdkit", reason="rdkit is a Docker-only dependency")

from core.plate_layout_qap import (
    MAX_COMPOUNDS,
    solve_plate_layout,
    well_grid_positions,
    well_label,
)

# Real EGFR inhibitors (structurally similar cluster).
_EGFR_SMILES = [
    "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1",  # Gefitinib
    "COCCOc1cc2ncnc(Nc3cccc(C#C)c3)c2cc1OCCOC",  # Erlotinib
    "COc1cc(N(C)CCN(C)C)c(NC(=O)C=C)cc1Nc1nccc(-c2cn(C)c3ccccc23)n1",  # Osimertinib
    "CN(C)C/C=C/C(=O)Nc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1O[C@H]1CCOC1",  # Afatinib
    "CS(=O)(=O)CCNCc1oc(-c2ccc3ncnc(Nc4ccc(OCc5cccc(F)c5)c(Cl)c4)c3c2)cc1",  # Lapatinib
]
# Unrelated common drugs (chemically dissimilar to the EGFR cluster and each other).
_UNRELATED_SMILES = [
    "CC(=O)Oc1ccccc1C(=O)O",  # Aspirin
    "CN(C)C(=N)N=C(N)N",  # Metformin
    "Cn1cnc2c1c(=O)n(C)c(=O)n2C",  # Caffeine
    "CC(C)Cc1ccc(C(C)C(=O)O)cc1",  # Ibuprofen
    "CC(=O)Nc1ccc(O)cc1",  # Paracetamol
]
_ALL_SMILES = _EGFR_SMILES + _UNRELATED_SMILES


class TestWellGridGeometry:
    def test_96_well_grid_has_96_positions(self):
        positions = well_grid_positions(8, 12, 9.0)
        assert len(positions) == 96

    def test_well_label_row_major(self):
        assert well_label(0, 12) == "A1"
        assert well_label(11, 12) == "A12"
        assert well_label(12, 12) == "B1"


class TestSolvePlateLayoutValidity:
    def test_assignment_is_a_bijection_onto_distinct_wells(self):
        result = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=1)
        wells = [a["well_index"] for a in result["assignments"]]
        assert len(set(wells)) == len(wells) == len(_ALL_SMILES)

    def test_every_compound_present_in_order(self):
        result = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=1)
        assert [a["smiles"] for a in result["assignments"]] == _ALL_SMILES

    def test_rejects_too_many_compounds(self):
        with pytest.raises(ValueError, match="Максимум"):
            solve_plate_layout(["CC(=O)Oc1ccccc1C(=O)O"] * (MAX_COMPOUNDS + 1), plate_format="96")

    def test_rejects_unparseable_smiles(self):
        with pytest.raises(ValueError, match="нерозпізнаний"):
            solve_plate_layout(["not_a_real_smiles!!!", "CC(=O)Oc1ccccc1C(=O)O"], plate_format="96")

    def test_rejects_single_compound(self):
        with pytest.raises(ValueError):
            solve_plate_layout(["CC(=O)Oc1ccccc1C(=O)O"], plate_format="96")


class TestRealOptimizationEffect:
    """Regression-pins the real, live-measured effect: the QAP layout must
    push the actual Tanimoto-similarity-weighted well distance strictly
    ABOVE a random layout restricted to the same candidate wells -- proof
    the optimization does something real, not a decorative pass-through."""

    def test_optimized_beats_random_baseline(self):
        result = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=1)
        assert (result["optimized_similarity_weighted_distance_mm"]
                >= result["random_baseline_similarity_weighted_distance_mm"])

    def test_improvement_positive_across_multiple_seeds(self):
        """Live-measured 2026-08-12: +8.3% to +27.9% across 5 seeds. Loosened
        to >0 so this doesn't flake on unrelated future changes while still
        catching a real regression (e.g. a broken QAP call that silently
        returns the initial/random permutation unchanged)."""
        for seed in (1, 2, 3, 4, 5):
            result = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=seed)
            assert result["improvement_pct"] > 0, f"seed={seed} produced no improvement"

    def test_methodology_note_discloses_real_data_sources(self):
        result = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=1)
        note = result["methodology_note"]
        assert "Tanimoto" in note and "invented" in note

    def test_completes_in_a_few_seconds(self):
        import time
        t0 = time.perf_counter()
        solve_plate_layout(_ALL_SMILES, plate_format="96", seed=1)
        elapsed_s = time.perf_counter() - t0
        assert elapsed_s < 5.0


class TestReproducibilityReceipt:
    """2026-08-13 (lab_bottlenecks_roadmap.md Point A): the plate-layout
    endpoint is the flagship case for the reproducibility-receipt work --
    real Tanimoto + real geometry, live-verified in Chrome, now with a
    provable determinism guarantee attached."""

    def test_receipt_present_with_expected_shape(self):
        result = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=1)
        receipt = result["reproducibility_receipt"]
        assert set(receipt.keys()) == {
            "method", "seed", "code_version", "input_hash",
            "output_hash", "receipt_hash", "issued_at",
        }
        assert receipt["method"] == "plate_layout"
        assert receipt["seed"] == 1

    def test_output_hash_stable_across_identical_calls(self):
        r1 = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=1)
        r2 = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=1)
        assert (r1["reproducibility_receipt"]["output_hash"]
                == r2["reproducibility_receipt"]["output_hash"])
        # The actual scientific results must also be identical -- the
        # receipt isn't just claiming stability, the underlying computation
        # genuinely doesn't vary.
        assert r1["assignments"] == r2["assignments"]

    def test_output_hash_not_shared_with_a_different_seed(self):
        """Not a strict requirement (different seeds could coincidentally
        find the same layout on a small instance), but on this 10-compound
        set seed=1 and seed=2 are live-confirmed to diverge -- regression-
        pins that the receipt isn't a constant that ignores its inputs."""
        r1 = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=1)
        r2 = solve_plate_layout(_ALL_SMILES, plate_format="96", seed=2)
        assert (r1["reproducibility_receipt"]["output_hash"]
                != r2["reproducibility_receipt"]["output_hash"])
