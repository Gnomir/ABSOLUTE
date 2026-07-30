# -*- coding: utf-8 -*-
"""
Unit tests for AI School Security & Evolution features

Covers:
- Amplitude Kill Switch (security mechanism)
- Recursive Evolution (O(√N) amplitude resonance)
- New endpoint routing
- Pydantic model validations
- Security threshold boundary conditions

Author: Inventor Mironov Mykhailo Viktorovych
Chief Architect: AI Technical Partner
"""

import math
import pytest
from unittest.mock import patch

from tests.test_utils import grover_amplitude_stub as _fake_amplitude


# ── Module & Router ────────────────────────────────────────────────────────────

class TestAISchoolSecurityModule:

    def test_import(self):
        from api.routes import ai_school
        assert hasattr(ai_school, "router")

    def test_new_router_paths(self):
        from api.routes.ai_school import router
        paths = {r.path for r in router.routes}
        assert "/ai/school/kill_switch" in paths
        assert "/ai/school/recursive_evolution" in paths

    def test_kill_switch_constants(self):
        from api.routes.ai_school import (
            _KILL_SWITCH_AMPLITUDE_THRESHOLD,
            _KILL_SWITCH_CONSECUTIVE_VIOLATIONS,
            _AMPLITUDE_WHITE_NOISE_LEVEL,
        )
        assert _KILL_SWITCH_AMPLITUDE_THRESHOLD == 0.15
        assert _KILL_SWITCH_CONSECUTIVE_VIOLATIONS == 3
        assert _AMPLITUDE_WHITE_NOISE_LEVEL == 0.01


# ── Amplitude Kill Switch ──────────────────────────────────────────────────────

class TestAmplitudeKillSwitch:

    def test_normal_operation_no_violations(self):
        from api.routes.ai_school import _amplitude_kill_switch

        result = _amplitude_kill_switch(
            agent_id="agent_001",
            current_amplitude=0.85,  # Well above threshold
            violation_count=0,
        )

        assert result["kill_switch_activated"] is False
        assert result["agent_operational"] is True
        assert result["status"] == "authorized"
        assert result["violation_count"] == 0

    def test_single_violation_warning(self):
        from api.routes.ai_school import _amplitude_kill_switch

        result = _amplitude_kill_switch(
            agent_id="agent_002",
            current_amplitude=0.10,  # Below threshold (0.15)
            violation_count=0,
        )

        assert result["kill_switch_activated"] is False
        assert result["agent_operational"] is True
        assert result["violation_count"] == 1
        assert result["violations_to_trigger"] == 2  # 3 - 1 = 2 more needed

    def test_second_violation_warning(self):
        from api.routes.ai_school import _amplitude_kill_switch

        result = _amplitude_kill_switch(
            agent_id="agent_003",
            current_amplitude=0.12,  # Below threshold
            violation_count=1,
        )

        assert result["kill_switch_activated"] is False
        assert result["agent_operational"] is True
        assert result["violation_count"] == 2
        assert result["violations_to_trigger"] == 1  # 1 more needed

    def test_kill_switch_triggered_on_third_violation(self):
        from api.routes.ai_school import _amplitude_kill_switch

        result = _amplitude_kill_switch(
            agent_id="agent_rogue",
            current_amplitude=0.05,  # Way below threshold
            violation_count=2,  # Third violation (2 + 1 = 3 >= 3)
        )

        assert result["kill_switch_activated"] is True
        assert result["agent_operational"] is False
        assert result["action"] == "amplitude_collapsed_to_white_noise"
        assert result["collapsed_amplitude"] == 0.01
        assert result["violation_count"] == 3

    def test_collapse_to_white_noise(self):
        from api.routes.ai_school import _amplitude_kill_switch, _AMPLITUDE_WHITE_NOISE_LEVEL

        result = _amplitude_kill_switch(
            agent_id="agent_compromised",
            current_amplitude=0.01,
            violation_count=2,
        )

        assert result["collapsed_amplitude"] == _AMPLITUDE_WHITE_NOISE_LEVEL
        assert result["collapsed_amplitude"] < 0.02  # Near noise level

    def test_threshold_boundary_exactly_at_threshold(self):
        from api.routes.ai_school import _amplitude_kill_switch, _KILL_SWITCH_AMPLITUDE_THRESHOLD

        # Exactly at threshold should NOT trigger (needs to be BELOW)
        result = _amplitude_kill_switch(
            agent_id="agent_boundary",
            current_amplitude=_KILL_SWITCH_AMPLITUDE_THRESHOLD,  # 0.15
            violation_count=0,
        )

        assert result["kill_switch_activated"] is False
        assert result["agent_operational"] is True

    def test_just_below_threshold_triggers_warning(self):
        from api.routes.ai_school import _amplitude_kill_switch

        result = _amplitude_kill_switch(
            agent_id="agent_suspicious",
            current_amplitude=0.149,  # Just below 0.15
            violation_count=0,
        )

        assert result["violation_count"] == 1
        assert result["kill_switch_activated"] is False


# ── Recursive Evolution ────────────────────────────────────────────────────────

class TestRecursiveEvolution:

    def test_basic_evolution_succeeds(self):
        from api.routes.ai_school import _recursive_evolution

        result = _recursive_evolution(
            student_amplitude=0.70,
            teacher_amplitude=0.85,
            knowledge_space_size=10000,
            evolution_cycles=3,
        )

        assert result["evolution_success"] is True
        assert result["final_best_amplitude"] >= result["initial_amplitude"]
        assert result["amplitude_gain"] >= 0
        assert result["evolution_cycles_completed"] >= 1

    def test_student_surpasses_teacher(self):
        from api.routes.ai_school import _recursive_evolution

        result = _recursive_evolution(
            student_amplitude=0.80,
            teacher_amplitude=0.85,
            knowledge_space_size=100000,
            evolution_cycles=5,
        )

        # Student should evolve beyond teacher
        assert result["final_best_amplitude"] >= result["teacher_amplitude"]

    def test_golden_amplitudes_discovered(self):
        from api.routes.ai_school import _recursive_evolution

        result = _recursive_evolution(
            student_amplitude=0.60,
            teacher_amplitude=0.75,
            knowledge_space_size=50000,
            evolution_cycles=5,
        )

        assert result["golden_amplitudes_discovered"] >= 1
        assert "evolution_history" in result
        assert len(result["evolution_history"]) >= 1

    def test_evolution_history_structure(self):
        from api.routes.ai_school import _recursive_evolution

        result = _recursive_evolution(
            student_amplitude=0.70,
            teacher_amplitude=0.80,
            knowledge_space_size=10000,
            evolution_cycles=3,
        )

        for cycle_data in result["evolution_history"]:
            assert "cycle" in cycle_data
            assert "search_depth" in cycle_data
            assert "amplitude_before" in cycle_data
            assert "amplitude_explored" in cycle_data
            assert "golden_amplitude_found" in cycle_data
            assert "best_amplitude_so_far" in cycle_data

    def test_search_depth_is_sqrt_n(self):
        from api.routes.ai_school import _recursive_evolution

        knowledge_space = 10000
        result = _recursive_evolution(
            student_amplitude=0.70,
            teacher_amplitude=0.80,
            knowledge_space_size=knowledge_space,
            evolution_cycles=1,
        )

        expected_depth = int(math.sqrt(knowledge_space))
        assert result["evolution_history"][0]["search_depth"] == expected_depth

    def test_early_termination_at_maximum(self):
        from api.routes.ai_school import _recursive_evolution

        # Start very close to maximum (0.999)
        result = _recursive_evolution(
            student_amplitude=0.998,
            teacher_amplitude=0.999,
            knowledge_space_size=10000,
            evolution_cycles=10,  # Request 10 cycles
        )

        # Should terminate early after hitting 0.999
        assert result["evolution_cycles_completed"] < 10

    def test_evolution_metrics(self):
        from api.routes.ai_school import _recursive_evolution

        result = _recursive_evolution(
            student_amplitude=0.70,
            teacher_amplitude=0.85,
            knowledge_space_size=10000,
            evolution_cycles=3,
        )

        assert "evolution_method" in result
        assert result["evolution_method"] == "recursive_amplitude_resonance"
        assert "classical_equivalent_days" in result
        assert "quantum_speedup" in result
        assert result["computation_time_ms"] >= 0

    def test_resonance_factor_increases_exploration(self):
        from api.routes.ai_school import _recursive_evolution

        result = _recursive_evolution(
            student_amplitude=0.50,
            teacher_amplitude=0.60,
            knowledge_space_size=50000,
            evolution_cycles=5,
        )

        # Each cycle should explore further
        history = result["evolution_history"]
        for i in range(1, len(history)):
            # Amplitude should generally increase (or hit ceiling at 1.0)
            assert history[i]["amplitude_explored"] >= history[i-1]["amplitude_explored"] or \
                history[i]["amplitude_explored"] == 1.0


# ── Kill Switch Pydantic Models ────────────────────────────────────────────────

class TestKillSwitchModels:

    def test_valid_kill_switch_request(self):
        from api.routes.ai_school import KillSwitchRequest

        req = KillSwitchRequest(
            agent_id="agent_001",
            current_amplitude=0.85,
            violation_count=0,
        )
        assert req.agent_id == "agent_001"
        assert req.current_amplitude == 0.85

    def test_kill_switch_violation_count_bounds(self):
        from api.routes.ai_school import KillSwitchRequest

        # Negative violations rejected
        with pytest.raises(Exception):
            KillSwitchRequest(
                agent_id="test",
                current_amplitude=0.5,
                violation_count=-1,
            )

    def test_amplitude_bounds(self):
        from api.routes.ai_school import KillSwitchRequest

        # Amplitude must be > 0 and <= 1.0
        with pytest.raises(Exception):
            KillSwitchRequest(
                agent_id="test",
                current_amplitude=0.0,
            )

        with pytest.raises(Exception):
            KillSwitchRequest(
                agent_id="test",
                current_amplitude=1.5,
            )


# ── Recursive Evolution Pydantic Models ────────────────────────────────────────

class TestRecursiveEvolutionModels:

    def test_valid_evolution_request(self):
        from api.routes.ai_school import RecursiveEvolutionRequest

        req = RecursiveEvolutionRequest(
            agent_id="agent_evolve_001",
            student_amplitude=0.70,
            teacher_amplitude=0.85,
            knowledge_space_size=100000,
            evolution_cycles=5,
        )
        assert req.evolution_cycles == 5

    def test_knowledge_space_size_bounds(self):
        from api.routes.ai_school import RecursiveEvolutionRequest

        # Too small (< 1000)
        with pytest.raises(Exception):
            RecursiveEvolutionRequest(
                agent_id="test",
                student_amplitude=0.7,
                teacher_amplitude=0.8,
                knowledge_space_size=999,
            )

        # Too large (> 10^18)
        with pytest.raises(Exception):
            RecursiveEvolutionRequest(
                agent_id="test",
                student_amplitude=0.7,
                teacher_amplitude=0.8,
                knowledge_space_size=10**18 + 1,
            )

    def test_evolution_cycles_bounds(self):
        from api.routes.ai_school import RecursiveEvolutionRequest

        # Too few (< 1)
        with pytest.raises(Exception):
            RecursiveEvolutionRequest(
                agent_id="test",
                student_amplitude=0.7,
                teacher_amplitude=0.8,
                knowledge_space_size=10000,
                evolution_cycles=0,
            )

        # Too many (> 10)
        with pytest.raises(Exception):
            RecursiveEvolutionRequest(
                agent_id="test",
                student_amplitude=0.7,
                teacher_amplitude=0.8,
                knowledge_space_size=10000,
                evolution_cycles=11,
            )

    def test_default_evolution_cycles(self):
        from api.routes.ai_school import RecursiveEvolutionRequest

        req = RecursiveEvolutionRequest(
            agent_id="test",
            student_amplitude=0.7,
            teacher_amplitude=0.8,
            knowledge_space_size=10000,
        )
        assert req.evolution_cycles == 3  # Default


# ── Integration Tests ──────────────────────────────────────────────────────────

class TestKillSwitchEndpoint:

    def test_kill_switch_normal_operation(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/kill_switch",
                    json={
                        "agent_id": "agent_001",
                        "current_amplitude": 0.85,
                        "violation_count": 0,
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert data["kill_switch_activated"] is False
                assert data["agent_operational"] is True

    def test_kill_switch_triggered(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/kill_switch",
                    json={
                        "agent_id": "agent_rogue",
                        "current_amplitude": 0.05,
                        "violation_count": 2,  # Third violation
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "security_alert"
                assert data["kill_switch_activated"] is True
                assert data["agent_operational"] is False
                assert data["collapsed_amplitude"] == 0.01


class TestRecursiveEvolutionEndpoint:

    def test_recursive_evolution_success(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/recursive_evolution",
                    json={
                        "agent_id": "agent_evolve_001",
                        "student_amplitude": 0.70,
                        "teacher_amplitude": 0.85,
                        "knowledge_space_size": 100000,
                        "evolution_cycles": 5,
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert data["evolution_success"] is True
                assert data["final_best_amplitude"] >= data["initial_amplitude"]
                assert "golden_amplitudes_discovered" in data

    def test_recursive_evolution_discovers_golden_amplitudes(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/recursive_evolution",
                    json={
                        "agent_id": "agent_genius",
                        "student_amplitude": 0.60,
                        "teacher_amplitude": 0.75,
                        "knowledge_space_size": 50000,
                        "evolution_cycles": 5,
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["golden_amplitudes_discovered"] >= 1
                assert data["amplitude_gain"] > 0


# ── Capabilities Endpoint Update ───────────────────────────────────────────────

class TestCapabilitiesEndpointUpdated:

    def test_capabilities_include_security_features(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            app = FastAPI()
            app.include_router(router, prefix="/api/v1")
            client = TestClient(app)

            response = client.get("/api/v1/ai/school/capabilities")
            assert response.status_code == 200

            data = response.json()
            assert "security_features" in data
            assert "amplitude_kill_switch" in data["security_features"]
            assert "violation_threshold" in data["security_features"]

    def test_capabilities_include_all_new_endpoints(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            app = FastAPI()
            app.include_router(router, prefix="/api/v1")
            client = TestClient(app)

            response = client.get("/api/v1/ai/school/capabilities")
            data = response.json()

            endpoint_names = [cap["endpoint"] for cap in data["capabilities"]]

            # New endpoints must be present
            assert "POST /api/v1/ai/school/kill_switch" in endpoint_names
            assert "POST /api/v1/ai/school/recursive_evolution" in endpoint_names
            assert "POST /api/v1/ai/school/train_ai_agent" in endpoint_names
            assert "POST /api/v1/ai/school/generate_agent" in endpoint_names
            assert "POST /api/v1/ai/school/quantum_weight_transfer" in endpoint_names

    def test_capabilities_revolutionary_features_updated(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            app = FastAPI()
            app.include_router(router, prefix="/api/v1")
            client = TestClient(app)

            response = client.get("/api/v1/ai/school/capabilities")
            data = response.json()

            features = data["revolutionary_features"]

            # New features must be listed
            assert any("AI-to-AI Training" in f for f in features)
            assert any("Recursive Evolution" in f for f in features)
            assert any("Amplitude Kill Switch" in f for f in features)
