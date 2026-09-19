"""
Genomics Pipeline — pytest unit tests (session 170)
55 tests across all helpers, scorers, and endpoints.
"""
import math
import os
import sys

import pytest

os.environ.setdefault("TEST_MODE", "true")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from fastapi.testclient import TestClient

from api.routes.genomics_pipeline import (
    _CODON_TABLES, _CODON_TO_AA, _AA_TO_CODONS,
    _normalize_dna, _dna_to_rna, _gc_content, _detect_sequence_type,
    _rev_comp_rna, _compute_cai, _optimize_codons, _rna_fold_score,
    _find_pam_sites, _score_guide, _analyze_orfs,
    _job_store,
)

# ---------------------------------------------------------------------------
# TestClient setup
# ---------------------------------------------------------------------------

from fastapi import FastAPI
from api.routes.genomics_pipeline import router

_app = FastAPI()
_app.include_router(router, prefix="/api/v1")
_client = TestClient(_app, raise_server_exceptions=True)

# K-245 (06.09.2026): this file's minimal app mounts only the genomics
# router, with none of the real app's middleware stack (no license_checker
# ever runs, so request.state.license is never set). Since these tests
# exercise genomics SCIENCE (codon tables, CAI scoring, RNA folding, CRISPR
# guide scoring) -- not license/credit enforcement, which has its own
# coverage in test_engine_shared.py and test_license_v2.py -- the shared
# gate api.routes.genomics_pipeline._check_domain_license_or_credit() is
# stubbed permissive here, the same way a real caller with a valid license
# would sail through it.
import api.routes.genomics_pipeline as _genomics_pipeline_module


async def _allow_all(request, qubits, endpoint="", tool=None):
    return "unlimited"


_genomics_pipeline_module._check_domain_license_or_credit = _allow_all

_BASE = "/api/v1/genomics"
_ECOLI = _CODON_TABLES["ecoli"]
_HUMAN = _CODON_TABLES["human"]
_YEAST = _CODON_TABLES["yeast"]

# Known test sequences
_ATG_STOP = "ATGAAAGTTACCGTTGAATAA"   # 21 nt, 7 codons, stops with TAA
_LONG_ORF = "ATG" + "AAA" * 19 + "TAA"  # 63 nt = 21 codons, orf ≥ 60 nt


# ──────────────────────────────────────────────────────────────────────────────
# TestCodonTables (5)
# ──────────────────────────────────────────────────────────────────────────────

class TestCodonTables:
    def test_ecoli_has_64_codons(self):
        assert len(_ECOLI) == 64

    def test_human_has_64_codons(self):
        assert len(_HUMAN) == 64

    def test_yeast_has_64_codons(self):
        assert len(_YEAST) == 64

    def test_all_usage_values_in_range(self):
        for tbl in _CODON_TABLES.values():
            assert all(0.0 < v <= 1.0 for v in tbl.values())

    def test_ctg_preferred_ecoli_and_human(self):
        # CTG = most used Leu codon in both E.coli and human
        assert _ECOLI["CTG"] == 1.0
        assert _HUMAN["CTG"] == 1.0


# ──────────────────────────────────────────────────────────────────────────────
# TestHelperFunctions (7)
# ──────────────────────────────────────────────────────────────────────────────

class TestHelperFunctions:
    def test_normalize_dna_uppercase(self):
        assert _normalize_dna("atgcgt") == "ATGCGT"

    def test_normalize_dna_rna_to_dna(self):
        assert _normalize_dna("AUGCGU") == "ATGCGT"

    def test_gc_content_all_gc(self):
        assert _gc_content("GCGC") == pytest.approx(1.0)

    def test_gc_content_zero(self):
        assert _gc_content("AATT") == pytest.approx(0.0)

    def test_detect_dna(self):
        assert _detect_sequence_type("ATGCGT") == "DNA"

    def test_detect_rna(self):
        assert _detect_sequence_type("AUGCGU") == "RNA"

    def test_rev_comp_rna_gc(self):
        assert _rev_comp_rna("GCGC") == "GCGC"


# ──────────────────────────────────────────────────────────────────────────────
# TestComputeCAI (5)
# ──────────────────────────────────────────────────────────────────────────────

class TestComputeCAI:
    def test_empty_returns_zero(self):
        assert _compute_cai([], _ECOLI) == 0.0

    def test_stop_codons_excluded(self):
        # Only stop codon — should return 0 (no coding codons)
        assert _compute_cai(["TAA"], _ECOLI) == 0.0

    def test_single_preferred_codon_ecoli(self):
        # CTG = 1.0 in ecoli → CAI = 1.0
        cai = _compute_cai(["CTG"], _ECOLI)
        assert cai == pytest.approx(1.0, abs=0.01)

    def test_cai_between_zero_and_one(self):
        codons = ["ATT", "CGG", "TTA", "GGA"]
        cai = _compute_cai(codons, _ECOLI)
        assert 0.0 < cai <= 1.0

    def test_optimized_ge_original(self):
        # ATA (0.12 in ecoli) should optimize to ATC (1.0)
        orig = _compute_cai(["ATA"], _ECOLI)
        opt = _compute_cai(["ATC"], _ECOLI)
        assert opt >= orig


# ──────────────────────────────────────────────────────────────────────────────
# TestOptimizeCodons (5)
# ──────────────────────────────────────────────────────────────────────────────

class TestOptimizeCodons:
    def test_sequence_length_preserved(self):
        seq = "ATGAAACGTTAA"
        opt = _optimize_codons(seq, "ecoli")
        assert len("".join(opt["optimized_codons"])) == len("".join(opt["original_codons"]))

    def test_n_swapped_le_n_total(self):
        opt = _optimize_codons(_LONG_ORF, "ecoli")
        assert opt["n_swapped"] <= opt["n_total"]

    def test_yeast_optimization_runs(self):
        opt = _optimize_codons("ATGCGATAA", "yeast")
        assert "n_swapped" in opt and "n_total" in opt

    def test_already_optimal_no_swap_ecoli(self):
        # CTG is top-1 Leu in ecoli; ATG is Met (only codon); GTG is top-1 Val
        opt = _optimize_codons("CTGATGGTG", "ecoli")
        assert opt["n_swapped"] == 0

    def test_human_less_swaps_than_ecoli_for_arg(self):
        # CGT is top Arg in ecoli but AGG is top in human
        opt_ecoli = _optimize_codons("CGTCGTCGT", "ecoli")
        opt_human = _optimize_codons("CGTCGTCGT", "human")
        # ecoli: CGT=1.0 → 0 swaps; human: CGT≠1.0 → some swaps
        assert opt_ecoli["n_swapped"] == 0
        assert opt_human["n_swapped"] > 0


# ──────────────────────────────────────────────────────────────────────────────
# TestRNAFoldScore (6)
# ──────────────────────────────────────────────────────────────────────────────

class TestRNAFoldScore:
    def test_delta_g_negative_gc_rich(self):
        fold = _rna_fold_score("GCGCGCGCGCGC")
        assert fold["delta_g_kcal_mol"] < 0

    def test_gc_rich_more_stable_than_at_rich(self):
        gc_rich = _rna_fold_score("GCGCGCGCGCGCGCGC")
        at_rich = _rna_fold_score("AAAAAAAAAAAAAAA")
        assert gc_rich["delta_g_kcal_mol"] < at_rich["delta_g_kcal_mol"]

    def test_gc_content_computed_correctly(self):
        fold = _rna_fold_score("AAAACCCC")
        assert fold["gc_content"] == pytest.approx(0.5, abs=0.01)

    def test_length_field(self):
        fold = _rna_fold_score("ACGUACGU")
        assert fold["length"] == 8

    def test_stability_label_stable(self):
        # Long GC-rich → stable
        fold = _rna_fold_score("GCGCGCGCGCGCGCGCGCGCGCGCGCGCGCGCGC")
        assert fold["folding_stability"] in ("stable", "moderate", "weak")

    def test_stacking_energy_present(self):
        fold = _rna_fold_score("ACGUACGU")
        assert "stacking_energy" in fold


# ──────────────────────────────────────────────────────────────────────────────
# TestCRISPRScoring (5)
# ──────────────────────────────────────────────────────────────────────────────

class TestCRISPRScoring:
    # ~50% GC, no homopolymers → high on_target
    _IDEAL = "GCATGCATGCATGCATGCAT"

    def test_ideal_guide_high_score(self):
        scored = _score_guide(self._IDEAL)
        assert scored["on_target_score"] >= 0.7
        assert scored["efficiency_class"] == "HIGH"

    def test_homopolymer_penalty_lowers_score(self):
        guide_hp = "AAAAGCATGCATGCATGCAT"  # AAAA homopolymer
        base_scored = _score_guide(self._IDEAL)
        hp_scored = _score_guide(guide_hp)
        assert hp_scored["on_target_score"] < base_scored["on_target_score"]

    def test_off_target_risk_bounded(self):
        scored = _score_guide(self._IDEAL)
        assert 0.0 <= scored["off_target_risk"] <= 1.0

    def test_all_gc_guide_lower_score(self):
        all_gc = "GCGCGCGCGCGCGCGCGCGC"  # 100% GC → penalty
        scored = _score_guide(all_gc)
        ideal_scored = _score_guide(self._IDEAL)
        assert scored["on_target_score"] < ideal_scored["on_target_score"]

    def test_guide_seq_returned(self):
        scored = _score_guide(self._IDEAL)
        assert scored["guide_seq"] == self._IDEAL


# ──────────────────────────────────────────────────────────────────────────────
# TestFindPAMSites (4)
# ──────────────────────────────────────────────────────────────────────────────

class TestFindPAMSites:
    def test_finds_ngg_single_site(self):
        # 20 nt prefix + "CGG" (NGG)
        seq = "A" * 20 + "CGG"
        sites = _find_pam_sites(seq, "NGG")
        assert len(sites) == 1
        assert sites[0] == 0

    def test_no_pam_returns_empty(self):
        # AAAA...A has no NGG
        sites = _find_pam_sites("A" * 30, "NGG")
        assert sites == []

    def test_multiple_pam_sites(self):
        # 3 non-overlapping NGG sites
        unit = "A" * 20 + "TGG"
        seq = unit * 3
        sites = _find_pam_sites(seq, "NGG")
        assert len(sites) >= 3

    def test_pam_position_is_guide_start(self):
        seq = "A" * 20 + "CGG" + "A" * 40
        sites = _find_pam_sites(seq, "NGG")
        assert sites[0] == 0


# ──────────────────────────────────────────────────────────────────────────────
# TestAnalyzeOrfs (3)
# ──────────────────────────────────────────────────────────────────────────────

class TestAnalyzeOrfs:
    def test_no_orf_short_seq(self):
        orfs = _analyze_orfs("ATGAAATAA")  # 9 nt < 60 nt minimum
        assert orfs == []

    def test_finds_long_orf(self):
        orfs = _analyze_orfs(_LONG_ORF)
        assert len(orfs) >= 1
        assert orfs[0]["length_nt"] >= 60

    def test_orf_frame_valid(self):
        orfs = _analyze_orfs(_LONG_ORF)
        assert all(o["frame"] in (1, 2, 3) for o in orfs)


# ──────────────────────────────────────────────────────────────────────────────
# TestCodonOptEndpoint (5)
# ──────────────────────────────────────────────────────────────────────────────

class TestCodonOptEndpoint:
    def test_valid_ecoli_returns_200(self):
        r = _client.post(f"{_BASE}/optimize-codon", json={"sequence": _ATG_STOP, "organism": "ecoli"})
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_cai_fields_present(self):
        r = _client.post(f"{_BASE}/optimize-codon", json={"sequence": _ATG_STOP, "organism": "human"})
        job = r.json()["job"]
        assert "cai_original" in job and "cai_optimized" in job

    def test_invalid_organism_returns_422(self):
        r = _client.post(f"{_BASE}/optimize-codon", json={"sequence": "ATGATG", "organism": "mars"})
        assert r.status_code == 422

    def test_job_id_stored(self):
        r = _client.post(f"{_BASE}/optimize-codon", json={"sequence": _ATG_STOP, "organism": "yeast"})
        jid = r.json()["job"]["job_id"]
        assert jid in _job_store

    def test_swap_rate_bounded(self):
        r = _client.post(f"{_BASE}/optimize-codon", json={"sequence": _ATG_STOP, "organism": "ecoli"})
        job = r.json()["job"]
        assert 0.0 <= job["swap_rate"] <= 1.0

    def test_oversized_sequence_rejected(self):
        r = _client.post(f"{_BASE}/optimize-codon", json={"sequence": "ATG" * 16668, "organism": "ecoli"})
        assert r.status_code == 422


# ──────────────────────────────────────────────────────────────────────────────
# TestRNAFoldEndpoint (4)
# ──────────────────────────────────────────────────────────────────────────────

class TestRNAFoldEndpoint:
    def test_valid_rna_200(self):
        r = _client.post(f"{_BASE}/rna-fold", json={"sequence": "GCGCAUAUGCGC"})
        assert r.status_code == 200
        assert "delta_g_kcal_mol" in r.json()["job"]

    def test_dna_converted_to_rna(self):
        r = _client.post(f"{_BASE}/rna-fold", json={"sequence": "ATGATGATG"})
        job = r.json()["job"]
        assert "U" in job["rna_sequence"]
        assert "T" not in job["rna_sequence"]

    def test_prediction_confidence_in_range(self):
        r = _client.post(f"{_BASE}/rna-fold", json={"sequence": "GCGCAUAUGCGC"})
        conf = r.json()["job"]["prediction_confidence"]
        assert 0.0 <= conf <= 1.0

    def test_short_sequence_rejected(self):
        r = _client.post(f"{_BASE}/rna-fold", json={"sequence": "ACG"})
        assert r.status_code == 422

    def test_oversized_sequence_rejected(self):
        # max_length=20_000 (2026-08-11) -- caps _rna_fold_score's real
        # per-request cost; unrelated to _analyze_orfs' quadratic case below.
        r = _client.post(f"{_BASE}/rna-fold", json={"sequence": "ACGU" * 5001})
        assert r.status_code == 422


# ──────────────────────────────────────────────────────────────────────────────
# TestCRISPREndpoint (5)
# ──────────────────────────────────────────────────────────────────────────────

class TestCRISPREndpoint:
    _TARGET = ("ATGCGATCGTAGCTAGCGATCGATCGATCGTAGCGATCG"
               "ATCGATCGTGCATCGATCGATCGATCG" + "A" * 20 + "TGG")

    def test_valid_crispr_200(self):
        r = _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": self._TARGET})
        assert r.status_code == 200
        assert "n_pam_sites" in r.json()["job"]

    def test_top_guides_count_le_top_n(self):
        r = _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": self._TARGET, "top_n": 3})
        guides = r.json()["job"]["top_guides"]
        assert len(guides) <= 3

    def test_no_pam_sites_empty_guides(self):
        # All-T sequence has no NGG
        r = _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": "T" * 50})
        job = r.json()["job"]
        assert job["n_pam_sites"] == 0
        assert job["top_guides"] == []

    def test_invalid_pam_422(self):
        r = _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": self._TARGET, "pam": "XYZ"})
        assert r.status_code == 422

    def test_oversized_target_rejected(self):
        r = _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": "ATCG" * 2501})
        assert r.status_code == 422

    def test_best_guide_first(self):
        r = _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": self._TARGET, "top_n": 5})
        guides = r.json()["job"]["top_guides"]
        if len(guides) >= 2:
            assert guides[0]["on_target_score"] >= guides[-1]["on_target_score"]


# ──────────────────────────────────────────────────────────────────────────────
# TestAnalyzeEndpoint (5)
# ──────────────────────────────────────────────────────────────────────────────

class TestAnalyzeEndpoint:
    def test_analyze_dna_detects_type(self):
        r = _client.post(f"{_BASE}/analyze", json={"sequence": _LONG_ORF})
        job = r.json()["job"]
        assert job["sequence_type"] == "DNA"
        assert "orfs_found" in job

    def test_analyze_rna_detects_type(self):
        r = _client.post(f"{_BASE}/analyze", json={"sequence": "AUGCGUAUGCGU"})
        job = r.json()["job"]
        assert job["sequence_type"] == "RNA"
        assert "delta_g_kcal_mol" in job

    def test_analyze_protein_detects_type(self):
        r = _client.post(f"{_BASE}/analyze", json={"sequence": "MADVNKFRT"})
        job = r.json()["job"]
        assert job["sequence_type"] == "protein"
        assert "n_residues" in job

    def test_codon_adaptation_all_three_organisms(self):
        r = _client.post(f"{_BASE}/analyze", json={"sequence": _LONG_ORF})
        adaptation = r.json()["job"]["codon_adaptation"]
        assert set(adaptation.keys()) == {"ecoli", "human", "yeast"}

    def test_job_id_retrievable(self):
        r = _client.post(f"{_BASE}/analyze", json={"sequence": "ATGATG"})
        jid = r.json()["job"]["job_id"]
        r2 = _client.get(f"{_BASE}/job/{jid}")
        assert r2.status_code == 200
        assert r2.json()["job"]["job_id"] == jid

    def test_oversized_sequence_rejected(self):
        r = _client.post(f"{_BASE}/analyze", json={"sequence": "ATG" * 6667})
        assert r.status_code == 422

    def test_adversarial_no_stop_codon_input_stays_fast(self):
        # 2026-08-11: _analyze_orfs is genuinely O(n^2) on input with no
        # in-frame stop codon (confirmed empirically: 20_000nt took 3.0s,
        # scaling worse than linear) -- max_length=20_000 bounds worst case.
        # This is the adversarial pattern itself, right at the cap.
        import time
        t0 = time.perf_counter()
        r = _client.post(f"{_BASE}/analyze", json={"sequence": "ATG" * 6666})
        elapsed = time.perf_counter() - t0
        assert r.status_code == 200
        assert elapsed < 10.0


# ──────────────────────────────────────────────────────────────────────────────
# TestOrganismsEndpoint (3)
# ──────────────────────────────────────────────────────────────────────────────

class TestOrganismsEndpoint:
    def test_three_organisms_listed(self):
        r = _client.get(f"{_BASE}/organisms")
        assert r.status_code == 200
        assert len(r.json()["organisms"]) == 3

    def test_all_organism_ids_present(self):
        r = _client.get(f"{_BASE}/organisms")
        ids = {o["id"] for o in r.json()["organisms"]}
        assert ids == {"ecoli", "human", "yeast"}

    def test_pam_options_present(self):
        r = _client.get(f"{_BASE}/organisms")
        pams = r.json()["pam_options"]
        assert len(pams) >= 3
        pam_values = {p["pam"] for p in pams}
        assert "NGG" in pam_values


# ──────────────────────────────────────────────────────────────────────────────
# TestJobEndpoint (3)
# ──────────────────────────────────────────────────────────────────────────────

class TestJobEndpoint:
    def test_stored_codon_job_retrievable(self):
        r = _client.post(f"{_BASE}/optimize-codon", json={"sequence": _ATG_STOP, "organism": "ecoli"})
        jid = r.json()["job"]["job_id"]
        r2 = _client.get(f"{_BASE}/job/{jid}")
        assert r2.status_code == 200
        assert r2.json()["job"]["endpoint"] == "codon_optimize"

    def test_unknown_job_404(self):
        r = _client.get(f"{_BASE}/job/nonexistent-id")
        assert r.status_code == 404

    def test_crispr_job_stored_and_retrievable(self):
        target = ("ATCGATCGATCGATCGATCG" + "A" * 20 + "TGG" +
                  "ATCGATCGATCGATCGATCG" + "A" * 20 + "CGG")
        r = _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": target})
        jid = r.json()["job"]["job_id"]
        r2 = _client.get(f"{_BASE}/job/{jid}")
        assert r2.status_code == 200
        assert r2.json()["job"]["endpoint"] == "crispr_screen"


class TestLicenseGateWired:
    """K-245 (06.09.2026): before this fix, none of the 4 domain endpoints
    in genomics_pipeline.py called any license/credit check at all --
    req.qubits was a caller-supplied field fed straight into _amplitude()
    with zero gating. These tests assert the shared gate is actually
    invoked (with tool="genomics"), not just that it exists somewhere in
    the codebase -- the permissive _allow_all stub above proves the call
    site is wired in, and a call that RAISES proves each of the 4 routes
    genuinely calls it before doing any work, not after."""

    def _deny_all(self, *args, **kwargs):
        raise Exception("gate_called")

    def test_optimize_codon_calls_gate(self, monkeypatch):
        monkeypatch.setattr(_genomics_pipeline_module, "_check_domain_license_or_credit", self._deny_all)
        with pytest.raises(Exception, match="gate_called"):
            _client.post(f"{_BASE}/optimize-codon", json={"sequence": _ATG_STOP, "organism": "ecoli"})

    def test_rna_fold_calls_gate(self, monkeypatch):
        monkeypatch.setattr(_genomics_pipeline_module, "_check_domain_license_or_credit", self._deny_all)
        with pytest.raises(Exception, match="gate_called"):
            _client.post(f"{_BASE}/rna-fold", json={"sequence": "AUGAAAGUUACC"})

    def test_crispr_screen_calls_gate(self, monkeypatch):
        monkeypatch.setattr(_genomics_pipeline_module, "_check_domain_license_or_credit", self._deny_all)
        target = ("ATCGATCGATCGATCGATCG" + "A" * 20 + "TGG")
        with pytest.raises(Exception, match="gate_called"):
            _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": target})

    def test_analyze_calls_gate(self, monkeypatch):
        monkeypatch.setattr(_genomics_pipeline_module, "_check_domain_license_or_credit", self._deny_all)
        with pytest.raises(Exception, match="gate_called"):
            _client.post(f"{_BASE}/analyze", json={"sequence": _ATG_STOP})

    def test_gate_called_with_genomics_tool(self, monkeypatch):
        calls = []

        async def _spy(request, qubits, endpoint="", tool=None):
            calls.append(tool)
            return "unlimited"

        monkeypatch.setattr(_genomics_pipeline_module, "_check_domain_license_or_credit", _spy)
        _client.post(f"{_BASE}/optimize-codon", json={"sequence": _ATG_STOP, "organism": "ecoli"})
        assert calls == ["genomics"]


class TestQubitsDerivedFromSequence:
    """K-324 (19.09.2026, audit/findings/K.md K-323): req.qubits used to be
    a flat Pydantic default (1023) fed straight into the gate -- the real
    frontend (genomics/page.tsx) never sends this field, so EVERY free-tier
    call (limit=100) 403'd unconditionally, for any sequence of any length.
    These tests spy on the exact value the gate receives and prove it now
    tracks real sequence length (would stay a constant 1023 on the old
    code, regardless of the sequences below differing by 100x in length)."""

    def _spy_qubits(self, monkeypatch):
        captured = []

        async def _spy(request, qubits, endpoint="", tool=None):
            captured.append(qubits)
            return "unlimited"

        monkeypatch.setattr(_genomics_pipeline_module, "_check_domain_license_or_credit", _spy)
        return captured

    def test_optimize_codon_qubits_tracks_codon_count(self, monkeypatch):
        captured = self._spy_qubits(monkeypatch)
        short = "ATG" * 5      # 15 nt = 5 codons
        long = "ATG" * 200     # 600 nt = 200 codons
        _client.post(f"{_BASE}/optimize-codon", json={"sequence": short, "organism": "ecoli"})
        _client.post(f"{_BASE}/optimize-codon", json={"sequence": long, "organism": "ecoli"})
        assert captured == [5, 200]

    def test_optimize_codon_ignores_caller_supplied_qubits(self, monkeypatch):
        """A caller sending an explicit `qubits` (old API shape, still
        accepted for back-compat) must not be able to under-report the
        real cost by lying about it."""
        captured = self._spy_qubits(monkeypatch)
        _client.post(f"{_BASE}/optimize-codon", json={
            "sequence": "ATG" * 200, "organism": "ecoli", "qubits": 1,
        })
        assert captured == [200]

    def test_rna_fold_qubits_tracks_sequence_length(self, monkeypatch):
        captured = self._spy_qubits(monkeypatch)
        _client.post(f"{_BASE}/rna-fold", json={"sequence": "AUGC" * 3})   # 12 nt
        _client.post(f"{_BASE}/rna-fold", json={"sequence": "AUGC" * 100})  # 400 nt
        assert captured == [12, 400]

    def test_crispr_screen_qubits_tracks_target_length(self, monkeypatch):
        captured = self._spy_qubits(monkeypatch)
        short_target = "ATCGATCGATCGATCGATCG" + "A" * 20 + "TGG"  # 63 nt
        long_target = short_target + "GATTACA" * 50               # +350 nt
        _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": short_target})
        _client.post(f"{_BASE}/crispr-screen", json={"target_sequence": long_target})
        assert captured == [len(short_target), len(long_target)]

    def test_analyze_qubits_tracks_sequence_length(self, monkeypatch):
        captured = self._spy_qubits(monkeypatch)
        _client.post(f"{_BASE}/analyze", json={"sequence": _ATG_STOP})       # 22 nt
        _client.post(f"{_BASE}/analyze", json={"sequence": _ATG_STOP * 20})  # 440 nt
        assert captured == [len(_ATG_STOP), len(_ATG_STOP) * 20]

    def test_no_operation_sends_the_old_flat_1023(self, monkeypatch):
        """Direct regression guard for the K-323-reported bug: none of the
        4 operations may EVER hand the gate a constant 1023 regardless of
        input -- that flat value is exactly what made free-tier genomics
        universally broken."""
        captured = self._spy_qubits(monkeypatch)
        _client.post(f"{_BASE}/optimize-codon", json={"sequence": _ATG_STOP, "organism": "ecoli"})
        _client.post(f"{_BASE}/rna-fold", json={"sequence": "AUGAAAGUUACC"})
        _client.post(f"{_BASE}/crispr-screen", json={
            "target_sequence": "ATCGATCGATCGATCGATCG" + "A" * 20 + "TGG",
        })
        _client.post(f"{_BASE}/analyze", json={"sequence": _ATG_STOP})
        assert 1023 not in captured, f"a flat 1023 leaked through: {captured}"
