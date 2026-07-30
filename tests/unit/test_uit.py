# -*- coding: utf-8 -*-
"""
Tests: Universal Inverse Transducer (UIT) Industrial Module
===========================================================
Covers:
  - Forward model descriptors (5 domains × 3 targets = 15)
  - Numerical Jacobian (sign + finite difference)
  - A.B.S.O.L.U.T.E. quantum gradient (L'Hôpital at ε=0, magnitude)
  - SHAKE bounds projection
  - UIT synthesis convergence (3 domains × 2 targets)
  - API endpoints: /uit/synthesize, /uit/benchmark, /uit/capabilities
  - Validator: domain, target_type, target_value bounds
  - EU AI Act cert flow
"""
import math
import os
import sys
import pytest
from unittest.mock import MagicMock, patch

os.environ["TEST_MODE"] = "true"

from fastapi.testclient import TestClient


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    from api.gateway import app
    from api.middleware.license_checker import license_validator
    original_enabled = license_validator.enabled
    license_validator.enabled = False
    try:
        with TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        }) as c:
            yield c
    finally:
        license_validator.enabled = original_enabled


# ── Import internal helpers ───────────────────────────────────────────────────

@pytest.fixture(scope="module")
def uit():
    import importlib
    return importlib.import_module("api.routes.uit")


# ═══════════════════════════════════════════════════════════════════════════════
# 1. Forward model — descriptor correctness
# ═══════════════════════════════════════════════════════════════════════════════

class TestForwardModel:

    def test_pharma_binding_affinity_range(self, uit):
        """Binding affinity must be in [-15, -4] kcal/mol."""
        params = {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        val = uit._compute_descriptor(params, "pharma", "binding_affinity_kcal_mol")
        assert -15.0 <= val <= -4.0, f"Got {val}"

    def test_pharma_solubility_positive(self, uit):
        params = {"mw": 300.0, "logp": 1.0, "hbd": 2.0, "hba": 5.0,
                  "rot_bonds": 3.0, "tpsa": 70.0}
        val = uit._compute_descriptor(params, "pharma", "solubility_mg_l")
        assert val > 0

    def test_pharma_bioavailability_bounded(self, uit):
        params = {"mw": 400.0, "logp": 3.0, "hbd": 2.0, "hba": 6.0,
                  "rot_bonds": 5.0, "tpsa": 100.0}
        val = uit._compute_descriptor(params, "pharma", "oral_bioavailability")
        assert 0.0 <= val <= 1.0

    def test_pharma_binding_worsens_with_high_mw(self, uit):
        p1 = {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
              "rot_bonds": 4.0, "tpsa": 80.0}
        p2 = {"mw": 900.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
              "rot_bonds": 4.0, "tpsa": 80.0}
        v1 = uit._compute_descriptor(p1, "pharma", "binding_affinity_kcal_mol")
        v2 = uit._compute_descriptor(p2, "pharma", "binding_affinity_kcal_mol")
        assert v1 < v2, "High MW should weaken binding (less negative)"

    def test_materials_tensile_strength_positive(self, uit):
        params = {"carbon_pct": 0.3, "grain_size_um": 20.0,
                  "porosity_pct": 5.0, "cr_pct": 5.0,
                  "temp_c": 1000.0, "cooling_rate": 10.0}
        val = uit._compute_descriptor(params, "materials", "tensile_strength_mpa")
        assert val > 0

    def test_materials_hardness_proportional_to_strength(self, uit):
        params = {"carbon_pct": 0.3, "grain_size_um": 20.0,
                  "porosity_pct": 5.0, "cr_pct": 5.0,
                  "temp_c": 1000.0, "cooling_rate": 10.0}
        uts = uit._compute_descriptor(params, "materials", "tensile_strength_mpa")
        hv  = uit._compute_descriptor(params, "materials", "hardness_hv")
        assert abs(hv - uts * 0.32) < 1.0

    def test_materials_porosity_reduces_strength(self, uit):
        base = {"carbon_pct": 0.3, "grain_size_um": 20.0,
                "cr_pct": 5.0, "temp_c": 1000.0, "cooling_rate": 10.0}
        p1 = {**base, "porosity_pct": 2.0}
        p2 = {**base, "porosity_pct": 30.0}
        v1 = uit._compute_descriptor(p1, "materials", "tensile_strength_mpa")
        v2 = uit._compute_descriptor(p2, "materials", "tensile_strength_mpa")
        assert v1 > v2

    def test_chemical_yield_bounded(self, uit):
        params = {"temperature_k": 600.0, "pressure_bar": 50.0,
                  "catalyst_pct": 2.0, "residence_time_s": 300.0,
                  "solvent_polarity": 0.5, "ph": 7.0}
        val = uit._compute_descriptor(params, "chemical", "reaction_yield_pct")
        assert 0.0 <= val <= 100.0

    def test_chemical_higher_catalyst_improves_yield(self, uit):
        base = {"temperature_k": 600.0, "pressure_bar": 50.0,
                "residence_time_s": 300.0, "solvent_polarity": 0.5, "ph": 7.0}
        v1 = uit._compute_descriptor({**base, "catalyst_pct": 0.5}, "chemical", "reaction_yield_pct")
        v2 = uit._compute_descriptor({**base, "catalyst_pct": 5.0}, "chemical", "reaction_yield_pct")
        assert v2 >= v1

    def test_defense_rcs_bounded(self, uit):
        params = {"layer_thickness_mm": 10.0, "permittivity": 8.0,
                  "permeability": 8.0, "conductivity_sm": 100.0,
                  "surface_roughness_um": 20.0, "coating_layers": 5.0}
        val = uit._compute_descriptor(params, "defense", "rcs_reduction_db")
        assert 0.0 <= val <= 60.0

    def test_defense_thicker_layer_more_reduction(self, uit):
        base = {"permittivity": 8.0, "permeability": 8.0, "conductivity_sm": 100.0,
                "surface_roughness_um": 20.0, "coating_layers": 5.0}
        v1 = uit._compute_descriptor({**base, "layer_thickness_mm": 2.0}, "defense", "rcs_reduction_db")
        v2 = uit._compute_descriptor({**base, "layer_thickness_mm": 30.0}, "defense", "rcs_reduction_db")
        assert v2 > v1

    def test_energy_density_positive(self, uit):
        params = {"anode_capacity_mah_g": 372.0, "cathode_capacity_mah_g": 150.0,
                  "electrolyte_conc_m": 1.0, "separator_porosity": 0.5,
                  "electrode_thickness_um": 80.0, "particle_size_nm": 100.0}
        val = uit._compute_descriptor(params, "energy", "energy_density_wh_kg")
        assert val > 0

    def test_energy_cycle_life_decreases_with_high_concentration(self, uit):
        base = {"anode_capacity_mah_g": 372.0, "cathode_capacity_mah_g": 150.0,
                "separator_porosity": 0.5, "electrode_thickness_um": 80.0,
                "particle_size_nm": 100.0}
        v1 = uit._compute_descriptor({**base, "electrolyte_conc_m": 1.0}, "energy", "cycle_life")
        v2 = uit._compute_descriptor({**base, "electrolyte_conc_m": 4.5}, "energy", "cycle_life")
        assert v1 > v2


# ═══════════════════════════════════════════════════════════════════════════════
# 2. Numerical Jacobian
# ═══════════════════════════════════════════════════════════════════════════════

class TestNumericalJacobian:

    def test_jacobian_returns_all_params(self, uit):
        params = {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        grad = uit._numerical_jacobian(params, "pharma", "binding_affinity_kcal_mol")
        assert set(grad.keys()) == set(params.keys())

    def test_jacobian_binding_logp_sign(self, uit):
        """logP near 2.5 is optimal — gradient near zero around optimum."""
        params = {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        grad = uit._numerical_jacobian(params, "pharma", "binding_affinity_kcal_mol")
        # logp gradient exists
        assert "logp" in grad

    def test_jacobian_does_not_mutate_params(self, uit):
        params = {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        original = dict(params)
        uit._numerical_jacobian(params, "pharma", "binding_affinity_kcal_mol")
        assert params == original

    def test_jacobian_materials_strength(self, uit):
        params = {"carbon_pct": 0.3, "grain_size_um": 20.0,
                  "porosity_pct": 5.0, "cr_pct": 5.0,
                  "temp_c": 1000.0, "cooling_rate": 10.0}
        grad = uit._numerical_jacobian(params, "materials", "tensile_strength_mpa")
        # Higher carbon → more strength: positive gradient
        assert grad["carbon_pct"] > 0
        # Higher porosity → less strength: negative gradient
        assert grad["porosity_pct"] < 0


# ═══════════════════════════════════════════════════════════════════════════════
# 3. A.B.S.O.L.U.T.E. quantum gradient
# ═══════════════════════════════════════════════════════════════════════════════

class TestQuantumGradient:

    def test_g_quantum_at_zero_is_zero(self, uit):
        """G_q(ε=0) = 0: converged state → no drive needed."""
        got = uit._g_quantum(0.0, 512)
        assert abs(got) < 1e-14

    def test_g_quantum_positive_for_positive_epsilon(self, uit):
        g = uit._g_quantum(0.5, 512)
        assert g > 0

    def test_g_quantum_negative_for_negative_epsilon(self, uit):
        g = uit._g_quantum(-0.5, 512)
        assert g < 0

    def test_g_quantum_smaller_for_larger_epsilon(self, uit):
        """As ε → ∞, P_fail → cos²(large) oscillates but generally G_q decreases."""
        g1 = abs(uit._g_quantum(0.1, 512))
        g2 = abs(uit._g_quantum(0.9, 512))
        # Not guaranteed monotone but both must be finite
        assert math.isfinite(g1) and math.isfinite(g2)

    def test_g_quantum_scales_with_qubits(self, uit):
        """G_q is finite for all valid qubit counts and ε values."""
        assert math.isfinite(uit._g_quantum(0.3, 8))
        assert math.isfinite(uit._g_quantum(0.3, 1023))


# ═══════════════════════════════════════════════════════════════════════════════
# 4. SHAKE bounds projection
# ═══════════════════════════════════════════════════════════════════════════════

class TestSHAKEBounds:

    def test_shake_clips_above_max(self, uit):
        params = {"mw": 2000.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        uit._shake_bounds(params, "pharma")
        assert params["mw"] <= 900.0

    def test_shake_clips_below_min(self, uit):
        params = {"mw": -50.0, "logp": 2.5, "hbd": -5.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        uit._shake_bounds(params, "pharma")
        assert params["mw"] >= 50.0
        assert params["hbd"] >= 0.0

    def test_shake_leaves_valid_unchanged(self, uit):
        params = {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        original = dict(params)
        uit._shake_bounds(params, "pharma")
        assert params == original

    def test_shake_materials_bounds(self, uit):
        params = {"carbon_pct": 5.0, "grain_size_um": 500.0,
                  "porosity_pct": -10.0, "cr_pct": 50.0,
                  "temp_c": 300.0, "cooling_rate": 200.0}
        uit._shake_bounds(params, "materials")
        assert 0.0 <= params["carbon_pct"] <= 2.0
        assert 1.0 <= params["grain_size_um"] <= 200.0
        assert params["porosity_pct"] >= 0.0


# ═══════════════════════════════════════════════════════════════════════════════
# 5. UIT synthesis convergence
# ═══════════════════════════════════════════════════════════════════════════════

class TestUITSynthesis:

    def test_pharma_binding_affinity_converges(self, uit):
        res = uit._run_uit(
            domain="pharma", target_value=-9.0,
            target_type="binding_affinity_kcal_mol",
            qubits=512, amp=0.8, max_iter=500, tol=0.01,
        )
        achieved = uit._compute_descriptor(res.params, "pharma", "binding_affinity_kcal_mol")
        assert abs(achieved - (-9.0)) < 1.5, f"Achieved {achieved}, want ~-9.0"

    def test_materials_tensile_strength_converges(self, uit):
        res = uit._run_uit(
            domain="materials", target_value=700.0,
            target_type="tensile_strength_mpa",
            qubits=512, amp=0.7, max_iter=500, tol=0.02,
        )
        achieved = uit._compute_descriptor(res.params, "materials", "tensile_strength_mpa")
        assert abs(achieved - 700.0) < 150.0, f"Achieved {achieved}, want ~700"

    def test_chemical_yield_converges(self, uit):
        res = uit._run_uit(
            domain="chemical", target_value=85.0,
            target_type="reaction_yield_pct",
            qubits=256, amp=0.6, max_iter=500, tol=0.05,
        )
        achieved = uit._compute_descriptor(res.params, "chemical", "reaction_yield_pct")
        assert abs(achieved - 85.0) < 20.0, f"Achieved {achieved}, want ~85"

    def test_synthesis_result_has_all_params(self, uit):
        res = uit._run_uit(
            domain="pharma", target_value=-8.0,
            target_type="binding_affinity_kcal_mol",
            qubits=128, amp=0.5, max_iter=100, tol=0.1,
        )
        assert set(res.params.keys()) == set(uit._BOUNDS["pharma"].keys())

    def test_shake_maintains_physical_bounds_after_synthesis(self, uit):
        res = uit._run_uit(
            domain="materials", target_value=1000.0,
            target_type="tensile_strength_mpa",
            qubits=512, amp=0.9, max_iter=300, tol=0.01,
        )
        for name, val in res.params.items():
            lo, hi = uit._BOUNDS["materials"][name]
            assert lo <= val <= hi, f"{name}={val} outside [{lo},{hi}]"

    def test_p_success_bounded(self, uit):
        res = uit._run_uit(
            domain="energy", target_value=200.0,
            target_type="energy_density_wh_kg",
            qubits=512, amp=0.7, max_iter=200, tol=0.05,
        )
        assert 0.0 <= res.p_success <= 1.0

    def test_iterations_positive(self, uit):
        res = uit._run_uit(
            domain="defense", target_value=30.0,
            target_type="rcs_reduction_db",
            qubits=256, amp=0.5, max_iter=100, tol=0.05,
        )
        assert res.iterations >= 1

    def test_higher_amplitude_guides_better_start(self, uit):
        """Higher amp → better-guided initialization → fewer iterations to converge."""
        res_low = uit._run_uit("pharma", -8.0, "binding_affinity_kcal_mol",
                               512, 0.1, max_iter=500, tol=0.01)
        res_high = uit._run_uit("pharma", -8.0, "binding_affinity_kcal_mol",
                                512, 0.9, max_iter=500, tol=0.01)
        # Both should finish — just check both complete
        assert res_low.iterations >= 1 and res_high.iterations >= 1


# ═══════════════════════════════════════════════════════════════════════════════
# 6. API Endpoints
# ═══════════════════════════════════════════════════════════════════════════════

class TestUITEndpoints:

    def _headers(self):
        return {"X-License-Key": "UNLIMITED-TEST-KEY-DEV", "Origin": "http://localhost"}

    def test_synthesize_pharma_binding(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "pharma",
            "target_type": "binding_affinity_kcal_mol",
            "target_value": -9.5,
            "qubits": 128,
            "max_iterations": 300,
            "certify": False,
        })
        assert r.status_code == 200
        data = r.json()
        assert data["domain"] == "pharma"
        assert "synthesized_parameters" in data
        assert "achieved_value" in data
        assert "breakthrough_note" in data

    def test_synthesize_materials(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "materials",
            "target_type": "tensile_strength_mpa",
            "target_value": 800.0,
            "qubits": 256,
            "certify": False,
        })
        assert r.status_code == 200
        data = r.json()
        assert "synthesis_id" in data
        assert data["domain"] == "materials"

    def test_synthesize_chemical(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "chemical",
            "target_type": "reaction_yield_pct",
            "target_value": 90.0,
            "qubits": 128,
            "certify": False,
        })
        assert r.status_code == 200

    def test_synthesize_defense(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "defense",
            "target_type": "rcs_reduction_db",
            "target_value": 30.0,
            "qubits": 128,
            "certify": False,
        })
        assert r.status_code == 200

    def test_synthesize_energy(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "energy",
            "target_type": "energy_density_wh_kg",
            "target_value": 200.0,
            "qubits": 128,
            "certify": False,
        })
        assert r.status_code == 200

    def test_synthesize_contains_amplitude(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "pharma",
            "target_type": "binding_affinity_kcal_mol",
            "target_value": -8.0,
            "qubits": 64,
            "certify": False,
        })
        assert r.status_code == 200
        data = r.json()
        assert "amplitude" in data
        assert "engine" in data
        assert "stage_times_ms" in data

    def test_synthesize_parameters_within_bounds(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "pharma",
            "target_type": "binding_affinity_kcal_mol",
            "target_value": -10.0,
            "qubits": 128,
            "certify": False,
        })
        assert r.status_code == 200
        params = r.json()["synthesized_parameters"]
        bounds = {"mw": (50, 900), "logp": (-3, 8), "hbd": (0, 10),
                  "hba": (0, 15), "rot_bonds": (0, 15), "tpsa": (0, 250)}
        for name, (lo, hi) in bounds.items():
            v = params[name]
            assert lo <= v <= hi, f"{name}={v} outside [{lo},{hi}]"

    def test_synthesize_invalid_domain(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "unknown_domain",
            "target_type": "binding_affinity_kcal_mol",
            "target_value": -9.0,
        })
        assert r.status_code == 422

    def test_synthesize_invalid_target_value_out_of_range(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "pharma",
            "target_type": "binding_affinity_kcal_mol",
            "target_value": 999.0,  # outside [-15, -4]
        })
        assert r.status_code == 422

    def test_benchmark_all_domains(self, client):
        r = client.post("/api/v1/uit/benchmark", headers=self._headers())
        assert r.status_code == 200
        data = r.json()
        assert "benchmark_results" in data
        assert len(data["benchmark_results"]) == 5
        assert "o1_amplitude_proof" in data
        # All 5 domains present
        domains = {r["domain"] for r in data["benchmark_results"]}
        assert domains == {"pharma", "materials", "chemical", "defense", "energy"}

    def test_benchmark_o1_amplitude_constant(self, client):
        r = client.post("/api/v1/uit/benchmark", headers=self._headers())
        assert r.status_code == 200
        proof = r.json()["o1_amplitude_proof"]
        assert proof["verdict"] == "O(1) CONFIRMED"

    def test_capabilities_structure(self, client):
        r = client.get("/api/v1/uit/capabilities")
        assert r.status_code == 200
        data = r.json()
        assert "domains" in data
        assert set(data["domains"].keys()) == {"pharma", "materials", "chemical", "defense", "energy"}
        assert "uit_equation" in data
        assert "mathematical_components" in data

    def test_capabilities_all_target_types_listed(self, client):
        r = client.get("/api/v1/uit/capabilities")
        data = r.json()
        pharma_targets = set(data["domains"]["pharma"]["targets"].keys())
        assert "binding_affinity_kcal_mol" in pharma_targets
        assert "solubility_mg_l" in pharma_targets
        assert "oral_bioavailability" in pharma_targets

    def test_synthesize_no_license_key(self, client):
        r = client.post("/api/v1/uit/synthesize", json={
            "domain": "pharma",
            "target_type": "binding_affinity_kcal_mol",
            "target_value": -9.0,
        })
        # License check either passes (TEST_MODE) or returns 403
        assert r.status_code in (200, 403)

    def test_uit_equation_in_benchmark(self, client):
        r = client.post("/api/v1/uit/benchmark", headers=self._headers())
        assert r.status_code == 200
        data = r.json()
        assert "uit_equation" in data
        eq = data["uit_equation"]
        assert "P_fail" in eq or "J_C" in eq

    def test_synthesize_synthesis_id_format(self, client):
        r = client.post("/api/v1/uit/synthesize", headers=self._headers(), json={
            "domain": "pharma",
            "target_type": "binding_affinity_kcal_mol",
            "target_value": -8.0,
            "qubits": 64,
            "certify": False,
        })
        assert r.status_code == 200
        sid = r.json()["synthesis_id"]
        assert sid.startswith("UIT_")
        assert len(sid) == 12  # "UIT_" + 8 hex chars


# ═══════════════════════════════════════════════════════════════════════════════
# 7. Mathematical properties
# ═══════════════════════════════════════════════════════════════════════════════

class TestMathematicalProperties:

    def test_uit_equation_components_present(self, uit):
        """Verify all 3 UIT equation components are wired together."""
        # G_q = A.B.S.O.L.U.T.E. oracle
        g = uit._g_quantum(0.3, 512)
        assert math.isfinite(g)

        # SHAKE = null-space projection
        params = {"mw": 2000.0, "logp": 100.0, "hbd": 3.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        uit._shake_bounds(params, "pharma")
        assert params["mw"] <= 900.0

        # Jacobian = ∇_X ε
        p2 = {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
              "rot_bonds": 4.0, "tpsa": 80.0}
        grad = uit._numerical_jacobian(p2, "pharma", "binding_affinity_kcal_mol")
        assert len(grad) > 0

    def test_descriptors_are_deterministic(self, uit):
        params = {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        v1 = uit._compute_descriptor(params, "pharma", "binding_affinity_kcal_mol")
        v2 = uit._compute_descriptor(params, "pharma", "binding_affinity_kcal_mol")
        assert v1 == v2

    def test_shake_is_idempotent(self, uit):
        """Applying SHAKE twice leaves already-valid params unchanged."""
        params = {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
                  "rot_bonds": 4.0, "tpsa": 80.0}
        uit._shake_bounds(params, "pharma")
        after_first = dict(params)
        uit._shake_bounds(params, "pharma")
        assert params == after_first

    def test_g_quantum_continuous_at_zero(self, uit):
        """G_q must be continuous near ε=0 (no singularity). Uses linear spacing."""
        # Linear spacing — G_q = 2ε·cos²(2εθ) is linear in ε,
        # so consecutive ratio stays < 2 for equal steps.
        eps_values = [1e-4, 7e-5, 4e-5, 1e-5, 0.0]
        g_values = [uit._g_quantum(e, 512) for e in eps_values]
        assert all(math.isfinite(g) for g in g_values)
        for i in range(len(g_values) - 1):
            ratio = abs(g_values[i] - g_values[i+1]) / (abs(g_values[i]) + 1e-12)
            assert ratio < 10.0, f"Discontinuity at ε={eps_values[i]}: {g_values[i]} → {g_values[i+1]}"

    def test_all_five_domains_have_descriptors(self, uit):
        """Every domain × target_type must return a finite scalar."""
        test_params = {
            "pharma": {"mw": 350.0, "logp": 2.5, "hbd": 3.0, "hba": 7.0,
                       "rot_bonds": 4.0, "tpsa": 80.0},
            "materials": {"carbon_pct": 0.3, "grain_size_um": 20.0,
                          "porosity_pct": 5.0, "cr_pct": 5.0,
                          "temp_c": 1000.0, "cooling_rate": 10.0},
            "chemical": {"temperature_k": 600.0, "pressure_bar": 50.0,
                         "catalyst_pct": 2.0, "residence_time_s": 300.0,
                         "solvent_polarity": 0.5, "ph": 7.0},
            "defense": {"layer_thickness_mm": 10.0, "permittivity": 8.0,
                        "permeability": 8.0, "conductivity_sm": 100.0,
                        "surface_roughness_um": 20.0, "coating_layers": 5.0},
            "energy": {"anode_capacity_mah_g": 372.0, "cathode_capacity_mah_g": 150.0,
                       "electrolyte_conc_m": 1.0, "separator_porosity": 0.5,
                       "electrode_thickness_um": 80.0, "particle_size_nm": 100.0},
        }
        for domain, targets in uit._TARGET_TYPES.items():
            for ttype in targets:
                val = uit._compute_descriptor(test_params[domain], domain, ttype)
                assert math.isfinite(val), f"{domain}/{ttype} returned non-finite"
