# -*- coding: utf-8 -*-
"""
Unit tests for Government module (api/routes/government.py)

Tests cover:
- Module import and router registration
- Pydantic model validation
- Internal helpers (_amplitude, _dominant, _fraud_score, _haversine_km)
- Capabilities endpoint
- Engine routing constants

Author: Inventor Mironov Mykhailo Viktorovych
"""

import asyncio
import math
import pytest
from unittest.mock import patch

from tests.test_utils import grover_amplitude_stub as _fake_amplitude


# ──────────────────────────────────────────────────────────────────────────────
# Module basics
# ──────────────────────────────────────────────────────────────────────────────

class TestGovernmentModule:

    def test_import(self):
        from api.routes import government
        assert hasattr(government, "router")

    def test_router_paths(self):
        from api.routes.government import router
        paths = {r.path for r in router.routes}
        assert "/government/budget" in paths
        assert "/government/audit" in paths
        assert "/government/urban" in paths
        assert "/government/emergency" in paths
        assert "/government/tax" in paths
        assert "/government/compliance" in paths
        assert "/government/capabilities" in paths

    def test_rust_threshold(self):
        from api.routes.government import _RUST_MAX_QUBITS
        assert _RUST_MAX_QUBITS == 1_023

    def test_wasm_threshold(self):
        from api.routes.government import _WASM_MAX_QUBITS
        assert _WASM_MAX_QUBITS == 5_000_000_000

    def test_amplitude_small(self):
        from api.routes.government import _amplitude
        prob, x, y, label = _amplitude(10)
        assert 0.0 <= prob <= 1.0
        assert isinstance(label, str)

    def test_amplitude_large(self):
        from api.routes.government import _amplitude
        prob, x, y, label = _amplitude(1000)
        assert 0.0 <= prob <= 1.0

    def test_dominant_y(self):
        from api.routes.government import _dominant
        assert _dominant(0.001, 0.999) == pytest.approx(0.999, abs=1e-9)

    def test_dominant_x(self):
        from api.routes.government import _dominant
        assert _dominant(0.9, 0.1) == pytest.approx(0.9, abs=1e-9)

    def test_dominant_equal(self):
        from api.routes.government import _dominant
        result = _dominant(0.5, 0.5)
        assert result == pytest.approx(0.5, abs=1e-9)

    @patch("api.routes.government._amplitude", side_effect=_fake_amplitude)
    def test_capabilities_endpoint(self, _):
        from api.routes.government import government_capabilities
        result = asyncio.run(government_capabilities())
        assert "module" in result
        assert result["module"] == "A.B.S.O.L.U.T.E. Government Engine"
        assert "capabilities" in result
        assert len(result["capabilities"]) >= 8


# ──────────────────────────────────────────────────────────────────────────────
# Budget models
# ──────────────────────────────────────────────────────────────────────────────

class TestBudgetModels:

    def test_budget_item_model(self):
        from api.routes.government import BudgetItem
        item = BudgetItem(
            department="Ministry of Health",
            current_allocation=2_500.0,
            min_required=2_000.0,
            priority_score=8.5,
            efficiency_score=7.2,
        )
        assert item.priority_score == pytest.approx(8.5)

    def test_budget_request_valid(self):
        from api.routes.government import BudgetRequest, BudgetItem
        req = BudgetRequest(
            departments=[
                BudgetItem(department="Health", current_allocation=2000.0),
                BudgetItem(department="Defense", current_allocation=3000.0),
                BudgetItem(department="Education", current_allocation=1500.0),
            ],
            total_budget=10_000.0,
            fiscal_year="2026",
            optimization_target="balanced",
        )
        assert req.total_budget == 10_000.0
        assert len(req.departments) == 3

    def test_budget_request_invalid_target(self):
        from api.routes.government import BudgetRequest, BudgetItem
        with pytest.raises(Exception):
            BudgetRequest(
                departments=[
                    BudgetItem(department="A", current_allocation=100.0),
                    BudgetItem(department="B", current_allocation=200.0),
                ],
                total_budget=300.0,
                optimization_target="invalid_target",
            )

    @pytest.mark.parametrize("target", ["efficiency", "equity", "balanced", "growth"])
    def test_budget_valid_targets(self, target):
        from api.routes.government import BudgetRequest, BudgetItem
        req = BudgetRequest(
            departments=[
                BudgetItem(department="A", current_allocation=100.0),
                BudgetItem(department="B", current_allocation=200.0),
            ],
            total_budget=300.0,
            optimization_target=target,
        )
        assert req.optimization_target == target


# ──────────────────────────────────────────────────────────────────────────────
# Audit models and fraud scoring
# ──────────────────────────────────────────────────────────────────────────────

class TestAuditAndFraud:

    def test_procurement_record_model(self):
        from api.routes.government import ProcurementRecord
        rec = ProcurementRecord(
            contract_id="UA-2026-0001",
            supplier="BuildCorp LLC",
            amount=5_000_000.0,
            department="Infrastructure",
            category="Construction",
            num_bidders=1,
            days_to_award=2,
            single_source=True,
            price_vs_market_pct=45.0,
        )
        assert rec.single_source is True

    def test_fraud_score_clean_contract(self):
        """Contract with many bidders, fair price → low risk."""
        from api.routes.government import _fraud_score, ProcurementRecord
        rec = ProcurementRecord(
            contract_id="clean",
            supplier="FairCo",
            amount=100_000.0,
            department="IT",
            category="IT",
            num_bidders=10,
            days_to_award=30,
            single_source=False,
            price_vs_market_pct=2.0,
        )
        score = _fraud_score(rec)
        assert score < 0.25

    def test_fraud_score_high_risk(self):
        """Single source + few bidders + fast award + above market → high risk."""
        from api.routes.government import _fraud_score, ProcurementRecord
        rec = ProcurementRecord(
            contract_id="risky",
            supplier="ShadyCo",
            amount=15_000_000.0,
            department="Construction",
            category="Construction",
            num_bidders=1,
            days_to_award=3,
            single_source=True,
            price_vs_market_pct=50.0,
        )
        score = _fraud_score(rec)
        assert score >= 0.7

    def test_fraud_score_range(self):
        """Score must always be in [0.0, 1.0]."""
        from api.routes.government import _fraud_score, ProcurementRecord
        for single in (True, False):
            rec = ProcurementRecord(
                contract_id="x",
                supplier="X",
                amount=1_000_000.0,
                department="X",
                category="Goods",
                num_bidders=1 if single else 5,
                days_to_award=2,
                single_source=single,
                price_vs_market_pct=60.0,
            )
            score = _fraud_score(rec)
            assert 0.0 <= score <= 1.0

    def test_audit_request_model(self):
        from api.routes.government import AuditRequest, ProcurementRecord
        req = AuditRequest(
            records=[
                ProcurementRecord(
                    contract_id="c1", supplier="S1",
                    amount=1_000_000.0, department="IT", category="IT",
                )
            ],
            sensitivity="high",
        )
        assert req.sensitivity == "high"

    def test_audit_invalid_sensitivity(self):
        from api.routes.government import AuditRequest, ProcurementRecord
        with pytest.raises(Exception):
            AuditRequest(
                records=[
                    ProcurementRecord(
                        contract_id="c1", supplier="S1",
                        amount=1_000_000.0, department="IT", category="IT",
                    )
                ],
                sensitivity="extreme",
            )


# ──────────────────────────────────────────────────────────────────────────────
# Urban planning models
# ──────────────────────────────────────────────────────────────────────────────

class TestUrbanModels:

    def test_infrastructure_node_model(self):
        from api.routes.government import InfrastructureNode
        node = InfrastructureNode(
            node_id="hospital_1",
            node_type="hospital",
            lat=50.45,
            lon=30.52,
            capacity=500,
            current_load_pct=140.0,  # overloaded
            condition_score=6.5,
        )
        assert node.current_load_pct == pytest.approx(140.0)

    def test_urban_request_model(self):
        from api.routes.government import UrbanRequest, InfrastructureNode
        req = UrbanRequest(
            nodes=[
                InfrastructureNode(
                    node_id="n1", node_type="school",
                    lat=50.0, lon=30.0, capacity=300,
                ),
                InfrastructureNode(
                    node_id="n2", node_type="hospital",
                    lat=50.1, lon=30.1, capacity=500,
                ),
            ],
            population=100_000,
            budget_available_m=50.0,
        )
        assert req.population == 100_000


# ──────────────────────────────────────────────────────────────────────────────
# Emergency dispatch helpers
# ──────────────────────────────────────────────────────────────────────────────

class TestEmergencyHelpers:

    def test_haversine_zero(self):
        """Same point → distance = 0."""
        from api.routes.government import _haversine_km
        d = _haversine_km(50.45, 30.52, 50.45, 30.52)
        assert d == pytest.approx(0.0, abs=1e-6)

    def test_haversine_known(self):
        """Kyiv to Lviv ≈ 470 km."""
        from api.routes.government import _haversine_km
        d = _haversine_km(50.45, 30.52, 49.84, 24.03)
        assert 460.0 < d < 490.0

    def test_haversine_symmetry(self):
        from api.routes.government import _haversine_km
        d1 = _haversine_km(50.0, 30.0, 51.0, 31.0)
        d2 = _haversine_km(51.0, 31.0, 50.0, 30.0)
        assert d1 == pytest.approx(d2, rel=1e-9)

    def test_emergency_unit_model(self):
        from api.routes.government import EmergencyUnit
        unit = EmergencyUnit(
            unit_id="amb_01",
            unit_type="ambulance",
            lat=50.45,
            lon=30.52,
            status="available",
            response_time_min=3.0,
        )
        assert unit.status == "available"

    def test_incident_model(self):
        from api.routes.government import IncidentReport
        inc = IncidentReport(
            incident_id="inc_001",
            incident_type="medical",
            severity=4,
            lat=50.46,
            lon=30.54,
            people_affected=3,
        )
        assert inc.severity == 4

    def test_emergency_request_model(self):
        from api.routes.government import EmergencyRequest, EmergencyUnit, IncidentReport
        req = EmergencyRequest(
            units=[
                EmergencyUnit(
                    unit_id="p1", unit_type="police",
                    lat=50.0, lon=30.0,
                )
            ],
            incidents=[
                IncidentReport(
                    incident_id="i1", incident_type="crime",
                    severity=3, lat=50.01, lon=30.01, people_affected=1,
                )
            ],
        )
        assert len(req.units) == 1
        assert len(req.incidents) == 1
