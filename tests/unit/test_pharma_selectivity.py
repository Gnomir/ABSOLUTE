# -*- coding: utf-8 -*-
"""
Tests for multi-target selectivity comparison (2026-08-03).

Covers:
  - _target_profile(): deterministic (same target -> same profile),
    different targets -> different profiles
  - _target_specific_binding_energy(): identical compound scores
    differently against different target profiles (the actual fix —
    target_protein used to be inert metadata, this proves it now isn't)
  - POST /pharma/screen/selectivity: validation, response shape,
    most_selective_for / selectivity_index / ranking
"""
import os
import numpy as np
import pytest

os.environ.setdefault("TEST_MODE", "true")


def _make_compound(idx=1, mw=350.0, logp=2.5, hbd=3, hba=6, rot_bonds=5):
    return {
        "id": f"COMP_{idx}",
        "smiles": f"CCO_{idx}",
        "molecular_weight": mw,
        "logp": logp,
        "hbd": hbd,
        "hba": hba,
        "rotatable_bonds": rot_bonds,
    }


# ─── _target_profile ────────────────────────────────────────────────────────

class TestTargetProfile:
    def test_same_target_deterministic(self):
        from api.routes.pharma import _target_profile
        p1 = _target_profile("EGFR")
        p2 = _target_profile("EGFR")
        assert p1 == p2

    def test_case_and_whitespace_insensitive(self):
        from api.routes.pharma import _target_profile
        assert _target_profile("EGFR") == _target_profile("  egfr  ")

    def test_different_targets_different_profiles(self):
        from api.routes.pharma import _target_profile
        assert _target_profile("EGFR") != _target_profile("BRAF")

    def test_profile_keys_in_documented_ranges(self):
        from api.routes.pharma import _target_profile
        p = _target_profile("KRAS")
        assert 250.0 <= p["optimal_mw"] <= 450.0
        assert 1.0 <= p["optimal_logp"] <= 4.0
        assert 0.5 <= p["hbd_sensitivity"] <= 1.5
        assert 0.5 <= p["flexibility_tolerance"] <= 1.5


# ─── _target_specific_binding_energy ────────────────────────────────────────

class TestTargetSpecificBindingEnergy:
    def test_same_compound_scores_differently_across_targets(self):
        """The actual regression proof: target_protein used to be inert —
        this fails if the two energies come out identical."""
        from api.routes.pharma import _target_profile, _target_specific_binding_energy

        mw = np.array([350.0], dtype=np.float32)
        logp = np.array([2.5], dtype=np.float32)
        hbd = np.array([3.0], dtype=np.float32)
        rotb = np.array([5.0], dtype=np.float32)

        e_egfr = _target_specific_binding_energy(
            mw, logp, hbd, rotb, 0.9, _target_profile("EGFR"))
        e_braf = _target_specific_binding_energy(
            mw, logp, hbd, rotb, 0.9, _target_profile("BRAF"))

        assert e_egfr[0] != e_braf[0]

    def test_compound_matching_target_optimum_scores_best(self):
        from api.routes.pharma import _target_specific_binding_energy

        profile = {"optimal_mw": 350.0, "optimal_logp": 2.5,
                   "hbd_sensitivity": 1.0, "flexibility_tolerance": 1.0}
        on_target = np.array([350.0], dtype=np.float32)
        off_target = np.array([700.0], dtype=np.float32)
        logp = np.array([2.5], dtype=np.float32)
        hbd = np.array([1.0], dtype=np.float32)
        rotb = np.array([1.0], dtype=np.float32)

        e_on = _target_specific_binding_energy(on_target, logp, hbd, rotb, 0.9, profile)
        e_off = _target_specific_binding_energy(off_target, logp, hbd, rotb, 0.9, profile)

        assert e_on[0] < e_off[0]  # more negative = stronger binding


# ─── POST /pharma/screen/selectivity ────────────────────────────────────────

class TestSelectivityEndpoint:
    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={
                "Origin": "http://localhost",
                "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
            })
        finally:
            license_validator.enabled = original_enabled

    def test_requires_at_least_two_targets(self, client):
        r = client.post("/api/v1/pharma/screen/selectivity", json={
            "compounds": [_make_compound(1)],
            "targets": ["EGFR"],
        })
        assert r.status_code == 422

    def test_basic_comparison(self, client):
        r = client.post("/api/v1/pharma/screen/selectivity", json={
            "compounds": [_make_compound(1)],
            "targets": ["EGFR", "BRAF", "KRAS"],
        })
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "success"
        assert body["targets"] == ["EGFR", "BRAF", "KRAS"]
        assert body["compounds_screened"] == 1
        result = body["results"][0]
        assert set(result["per_target"].keys()) == {"EGFR", "BRAF", "KRAS"}
        assert result["most_selective_for"] in {"EGFR", "BRAF", "KRAS"}
        assert result["selectivity_class"] in {"highly_selective", "selective", "non_selective"}
        # the three targets must not all score identically (root fix)
        energies = {t: v["binding_energy_kcal_mol"] for t, v in result["per_target"].items()}
        assert len(set(energies.values())) > 1

    def test_lipophilic_efficiency_present_and_matches_formula(self, client):
        """K-457 (04.10.2026, audit/findings/K.md): per-target LLE = pIC50 -
        logP was computed nowhere despite pIC50 (per target) and logP (per
        compound) both already being in the response -- added so labs can
        see which target gives the best affinity/lipophilicity trade-off,
        not just the strongest binder."""
        r = client.post("/api/v1/pharma/screen/selectivity", json={
            "compounds": [_make_compound(1, logp=2.5)],
            "targets": ["EGFR", "BRAF", "KRAS"],
        })
        assert r.status_code == 200
        result = r.json()["results"][0]
        for t, detail in result["per_target"].items():
            assert "lipophilic_efficiency" in detail
            expected = round(detail["pic50"] - 2.5, 2)
            assert detail["lipophilic_efficiency"] == pytest.approx(expected, abs=1e-6)
        # must differ across targets since pIC50 differs across targets
        # (the same root-fix property test_basic_comparison already proves
        # for binding_energy_kcal_mol)
        lles = {v["lipophilic_efficiency"] for v in result["per_target"].values()}
        assert len(lles) > 1

    def test_duplicate_targets_deduplicated(self, client):
        r = client.post("/api/v1/pharma/screen/selectivity", json={
            "compounds": [_make_compound(1)],
            "targets": ["EGFR", "EGFR", "BRAF"],
        })
        assert r.status_code == 200
        assert r.json()["targets"] == ["EGFR", "BRAF"]

    def test_results_sorted_by_selectivity_index_descending(self, client):
        compounds = [_make_compound(i, mw=200.0 + i * 60, logp=1.0 + i * 0.7)
                     for i in range(1, 6)]
        r = client.post("/api/v1/pharma/screen/selectivity", json={
            "compounds": compounds,
            "targets": ["EGFR", "BRAF"],
        })
        assert r.status_code == 200
        indices = [row["selectivity_index"] for row in r.json()["results"]]
        assert indices == sorted(indices, reverse=True)

    def test_same_target_pair_reproducible_across_calls(self, client):
        payload = {"compounds": [_make_compound(1)], "targets": ["EGFR", "BRAF"]}
        r1 = client.post("/api/v1/pharma/screen/selectivity", json=payload)
        r2 = client.post("/api/v1/pharma/screen/selectivity", json=payload)
        assert r1.json()["results"][0]["per_target"] == r2.json()["results"][0]["per_target"]
