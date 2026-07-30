# -*- coding: utf-8 -*-
"""
Unit tests for api/routes/ai_collaborative.py

Covers:
- Module import and router path registration (6 endpoints)
- Quantum entanglement calculations
- Collective intelligence synergy
- Knowledge transfer via quantum teleportation
- Group assessment via collective amplitude
- All Pydantic models (valid + boundary cases)
- Capabilities endpoint structure

Author: Inventor Mironov Mykhailo Viktorovych
Chief Architect: AI Technical Partner
"""

import math
import pytest
from unittest.mock import patch

from tests.test_utils import grover_amplitude_stub as _fake_amplitude


# ── Module & Router ────────────────────────────────────────────────────────────

class TestCollaborativeModule:

    def test_import(self):
        from api.routes import ai_collaborative
        assert hasattr(ai_collaborative, "router")

    def test_router_paths(self):
        from api.routes.ai_collaborative import router
        paths = {r.path for r in router.routes}
        assert "/ai/collab/create_room" in paths
        assert "/ai/collab/join_room" in paths
        assert "/ai/collab/solve_problem" in paths
        assert "/ai/collab/knowledge_share" in paths
        assert "/ai/collab/room_state" in paths
        assert "/ai/collab/assess_group" in paths
        assert "/ai/collab/capabilities" in paths

    def test_constants_defined(self):
        from api.routes.ai_collaborative import (
            _MAX_ROOM_SIZE,
            _MIN_ENTANGLEMENT_THRESHOLD,
            _QUANTUM_TELEPORTATION_FIDELITY,
            _COMPLEXITY_LEVELS,
            _ENTANGLEMENT_TYPES,
            _SYNERGY_MULTIPLIER,
        )
        assert _MAX_ROOM_SIZE == 10_000
        assert _MIN_ENTANGLEMENT_THRESHOLD == 0.7
        assert _QUANTUM_TELEPORTATION_FIDELITY == 0.95
        assert len(_COMPLEXITY_LEVELS) == 5
        assert len(_ENTANGLEMENT_TYPES) == 4
        assert _SYNERGY_MULTIPLIER == 2.5


# ── Helper Functions ───────────────────────────────────────────────────────────

class TestHelperFunctions:

    def test_calculate_entanglement_qubits(self):
        from api.routes.ai_collaborative import _calculate_entanglement_qubits

        # 100 students × 10^12 complexity × 4 types = 4×10^14 → 49 qubits
        qubits = _calculate_entanglement_qubits(100, "advanced")
        assert qubits >= 40  # Should be substantial

    def test_calculate_collective_amplitude_synergy(self):
        from api.routes.ai_collaborative import _calculate_collective_amplitude

        # Test quantum synergy: collective > average
        amplitudes = [0.7, 0.8, 0.75, 0.85, 0.9]
        result = _calculate_collective_amplitude(amplitudes)

        classical_avg = sum(amplitudes) / len(amplitudes)
        assert result["collective_amplitude"] > classical_avg
        assert result["synergy_factor"] > 1.0

    def test_collective_amplitude_emergent_knowledge(self):
        from api.routes.ai_collaborative import _calculate_collective_amplitude

        # High amplitudes should trigger emergent knowledge
        amplitudes = [0.9, 0.95, 0.92, 0.88, 0.93]
        result = _calculate_collective_amplitude(amplitudes)

        assert result["emergent_knowledge"] is True
        assert result["emergent_bonus"] > 0

    def test_quantum_knowledge_transfer(self):
        from api.routes.ai_collaborative import _quantum_knowledge_transfer

        # Expert teaches beginner
        result = _quantum_knowledge_transfer(
            source_amplitude=0.95,
            target_amplitude=0.3,
            knowledge_complexity=0.5,
        )

        assert result["transfer_fidelity"] > 0
        assert result["new_target_amplitude"] > 0.3
        assert result["knowledge_gain"] > 0
        assert result["quantum_teleportation"] is True

    def test_assess_collective_mastery_levels(self):
        from api.routes.ai_collaborative import _assess_collective_mastery

        # Test all mastery levels
        assert _assess_collective_mastery(0.96, 42, "advanced")[
            "collective_mastery_level"] == "quantum_mastery"
        assert _assess_collective_mastery(0.88, 42, "advanced")[
            "collective_mastery_level"] == "emergent_understanding"
        assert _assess_collective_mastery(0.75, 42, "advanced")[
            "collective_mastery_level"] == "collective_competence"
        assert _assess_collective_mastery(0.60, 42, "advanced")[
            "collective_mastery_level"] == "partial_collaboration"
        assert _assess_collective_mastery(0.40, 42, "advanced")[
            "collective_mastery_level"] == "needs_more_entanglement"


# ── Pydantic Models ────────────────────────────────────────────────────────────

class TestCreateRoomModels:

    def test_valid_request(self):
        from api.routes.ai_collaborative import CreateRoomRequest

        req = CreateRoomRequest(
            room_name="Quantum ML Class",
            subject="machine_learning",
            max_students=100,
            problem_complexity="advanced",
            entanglement_type="adaptive_coherence",
            instructor_id="prof_001",
        )
        assert req.room_name == "Quantum ML Class"
        assert req.max_students == 100

    def test_min_max_students(self):
        from api.routes.ai_collaborative import CreateRoomRequest

        # Minimum 2 students
        req = CreateRoomRequest(
            room_name="Min Class",
            subject="math",
            max_students=2,
            problem_complexity="basic",
            instructor_id="prof_001",
        )
        assert req.max_students == 2

    def test_max_students_limit(self):
        from api.routes.ai_collaborative import CreateRoomRequest
        from api.routes.ai_collaborative import _MAX_ROOM_SIZE

        # Maximum 10,000 students
        req = CreateRoomRequest(
            room_name="Max Class",
            subject="physics",
            max_students=_MAX_ROOM_SIZE,
            problem_complexity="supercomplex",
            instructor_id="prof_001",
        )
        assert req.max_students == _MAX_ROOM_SIZE

    def test_too_few_students_rejected(self):
        from api.routes.ai_collaborative import CreateRoomRequest
        with pytest.raises(Exception):
            CreateRoomRequest(
                room_name="Invalid",
                subject="math",
                max_students=1,
                problem_complexity="basic",
                instructor_id="prof_001",
            )


class TestJoinRoomModels:

    def test_valid_request(self):
        from api.routes.ai_collaborative import JoinRoomRequest

        req = JoinRoomRequest(
            room_id="qroom_abc123",
            student_id="student_001",
            current_mastery_level=0.75,
            learning_style="visual",
        )
        assert req.current_mastery_level == 0.75

    def test_mastery_bounds(self):
        from api.routes.ai_collaborative import JoinRoomRequest

        # Valid bounds
        req_min = JoinRoomRequest(
            room_id="qroom_abc",
            student_id="student_001",
            current_mastery_level=0.0,
        )
        req_max = JoinRoomRequest(
            room_id="qroom_abc",
            student_id="student_001",
            current_mastery_level=1.0,
        )

        # Invalid bounds
        with pytest.raises(Exception):
            JoinRoomRequest(
                room_id="qroom_abc",
                student_id="student_001",
                current_mastery_level=1.5,
            )


class TestSolveProblemModels:

    def test_valid_request(self):
        from api.routes.ai_collaborative import SolveProblemRequest

        req = SolveProblemRequest(
            room_id="qroom_abc123",
            problem_id="prob_xyz789",
            problem_complexity="supercomplex",
            n_subtasks=100,
            time_limit_minutes=120,
        )
        assert req.problem_complexity == "supercomplex"

    def test_all_complexity_levels(self):
        from api.routes.ai_collaborative import SolveProblemRequest

        for complexity in ["basic", "intermediate", "advanced", "expert", "supercomplex"]:
            req = SolveProblemRequest(
                room_id="qroom_abc",
                problem_id="prob_xyz",
                problem_complexity=complexity,
                n_subtasks=10,
            )
            assert req.problem_complexity == complexity


class TestKnowledgeShareModels:

    def test_valid_request(self):
        from api.routes.ai_collaborative import KnowledgeShareRequest

        req = KnowledgeShareRequest(
            room_id="qroom_abc123",
            source_student_id="expert_001",
            target_student_id="beginner_001",
            knowledge_topic="quantum_entanglement",
            knowledge_complexity=0.8,
        )
        assert req.knowledge_complexity == 0.8

    def test_complexity_bounds(self):
        from api.routes.ai_collaborative import KnowledgeShareRequest

        with pytest.raises(Exception):
            KnowledgeShareRequest(
                room_id="qroom_abc",
                source_student_id="student_1",
                target_student_id="student_2",
                knowledge_topic="math",
                knowledge_complexity=1.5,  # > 1.0
            )


class TestRoomStateModels:

    def test_valid_request(self):
        from api.routes.ai_collaborative import RoomStateRequest

        req = RoomStateRequest(room_id="qroom_abc123")
        assert req.room_id == "qroom_abc123"


class TestAssessGroupModels:

    def test_valid_request(self):
        from api.routes.ai_collaborative import AssessGroupRequest

        req = AssessGroupRequest(
            room_id="qroom_abc123",
            assessment_topic="quantum_mechanics",
            n_questions=50,
            difficulty="advanced",
        )
        assert req.n_questions == 50

    def test_question_bounds(self):
        from api.routes.ai_collaborative import AssessGroupRequest

        # Too few questions
        with pytest.raises(Exception):
            AssessGroupRequest(
                room_id="qroom_abc",
                assessment_topic="math",
                n_questions=3,
                difficulty="basic",
            )

        # Too many questions
        with pytest.raises(Exception):
            AssessGroupRequest(
                room_id="qroom_abc",
                assessment_topic="math",
                n_questions=501,
                difficulty="basic",
            )


# ── Capabilities Endpoint ─────────────────────────────────────────────────────

class TestCapabilitiesEndpoint:

    def test_capabilities_structure(self):
        from api.routes.ai_collaborative import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_collaborative._amplitude', side_effect=_fake_amplitude):
            app = FastAPI()
            app.include_router(router, prefix="/api/v1")
            client = TestClient(app)

            response = client.get("/api/v1/ai/collab/capabilities")
            assert response.status_code == 200

            data = response.json()
            assert data["module"] == "A.B.S.O.L.U.T.E. Quantum Collaborative Learning Engine"
            assert "revolutionary_features" in data
            assert "capabilities" in data
            assert "complexity_levels" in data
            assert "entanglement_types" in data
            assert "quantum_advantage" in data

    def test_capabilities_endpoints_list(self):
        from api.routes.ai_collaborative import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_collaborative._amplitude', side_effect=_fake_amplitude):
            app = FastAPI()
            app.include_router(router, prefix="/api/v1")
            client = TestClient(app)

            response = client.get("/api/v1/ai/collab/capabilities")
            data = response.json()

            # Verify all 6 capabilities are listed
            assert len(data["capabilities"]) == 6

            endpoint_names = [cap["endpoint"] for cap in data["capabilities"]]
            assert "POST /api/v1/ai/collab/create_room" in endpoint_names
            assert "POST /api/v1/ai/collab/join_room" in endpoint_names
            assert "POST /api/v1/ai/collab/solve_problem" in endpoint_names
            assert "POST /api/v1/ai/collab/knowledge_share" in endpoint_names
            assert "POST /api/v1/ai/collab/room_state" in endpoint_names
            assert "POST /api/v1/ai/collab/assess_group" in endpoint_names


# ── Integration Tests (with mocked amplitude) ─────────────────────────────────

class TestCreateRoomEndpoint:

    def test_create_quantum_room(self):
        from api.routes.ai_collaborative import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_collaborative._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_collaborative._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/collab/create_room",
                    json={
                        "room_name": "Quantum ML Class",
                        "subject": "machine_learning",
                        "max_students": 100,
                        "problem_complexity": "advanced",
                        "entanglement_type": "adaptive_coherence",
                        "instructor_id": "prof_001",
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert "room_id" in data
                assert data["qubits_allocated"] > 0
                assert data["estimated_collective_speedup"] > 1.0


class TestJoinRoomEndpoint:

    def test_join_quantum_room(self):
        from api.routes.ai_collaborative import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_collaborative._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_collaborative._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/collab/join_room",
                    json={
                        "room_id": "qroom_abc123",
                        "student_id": "student_001",
                        "current_mastery_level": 0.75,
                        "learning_style": "visual",
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert "entanglement_successful" in data
                assert "entanglement_amplitude" in data


class TestSolveProblemEndpoint:

    def test_collective_problem_solving(self):
        from api.routes.ai_collaborative import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_collaborative._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_collaborative._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/collab/solve_problem",
                    json={
                        "room_id": "qroom_abc123",
                        "problem_id": "prob_xyz789",
                        "problem_complexity": "supercomplex",
                        "n_subtasks": 100,
                        "time_limit_minutes": 120,
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert "collective_amplitude" in data
                assert "synergy_factor" in data
                assert data["synergy_factor"] > 1.0  # Quantum advantage
                assert "emergent_knowledge_achieved" in data


class TestKnowledgeShareEndpoint:

    def test_quantum_knowledge_transfer(self):
        from api.routes.ai_collaborative import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_collaborative._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_collaborative._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/collab/knowledge_share",
                    json={
                        "room_id": "qroom_abc123",
                        "source_student_id": "expert_001",
                        "target_student_id": "beginner_001",
                        "knowledge_topic": "quantum_entanglement",
                        "knowledge_complexity": 0.7,
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert data["quantum_teleportation"] is True
                assert data["knowledge_gain"] > 0


class TestRoomStateEndpoint:

    def test_get_room_quantum_state(self):
        from api.routes.ai_collaborative import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_collaborative._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_collaborative._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/collab/room_state",
                    json={
                        "room_id": "qroom_abc123",
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert "collective_amplitude" in data
                assert "entanglement_coherence" in data
                assert "synergy_factor" in data
                assert "top_performers" in data
                assert "students_needing_support" in data


class TestAssessGroupEndpoint:

    def test_group_assessment(self):
        from api.routes.ai_collaborative import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_collaborative._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_collaborative._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/collab/assess_group",
                    json={
                        "room_id": "qroom_abc123",
                        "assessment_topic": "quantum_mechanics",
                        "n_questions": 50,
                        "difficulty": "advanced",
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert "collective_mastery_level" in data
                assert "quantum_advantage_pct" in data
                assert data["quantum_advantage_pct"] > 0
