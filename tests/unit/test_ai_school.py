# -*- coding: utf-8 -*-
"""
Unit tests for api/routes/ai_school.py

Covers:
- Module import and router path registration
- Quantum curriculum optimization
- Amplitude-guided lesson generation
- Knowledge assessment via amplitude
- Progress analytics
- Learning path optimization
- All Pydantic models (valid + boundary cases)
- Capabilities endpoint structure

Author: Inventor Mironov Mykhailo Viktorovych
"""

import math
import pytest
from unittest.mock import patch

from tests.test_utils import grover_amplitude_stub as _fake_amplitude


# ── Module & Router ────────────────────────────────────────────────────────────

class TestAISchoolModule:

    def test_import(self):
        from api.routes import ai_school
        assert hasattr(ai_school, "router")

    def test_router_paths(self):
        from api.routes.ai_school import router
        paths = {r.path for r in router.routes}
        assert "/ai/school/enroll" in paths
        assert "/ai/school/lesson" in paths
        assert "/ai/school/assess" in paths
        assert "/ai/school/progress" in paths
        assert "/ai/school/optimize_path" in paths
        assert "/ai/school/capabilities" in paths

    def test_constants_defined(self):
        from api.routes.ai_school import (
            _DIFFICULTY_LEVELS,
            _SUBJECTS,
            _MODALITIES,
            _MASTERY_THRESHOLDS,
        )
        assert len(_DIFFICULTY_LEVELS) == 6
        assert len(_SUBJECTS) >= 10
        assert len(_MODALITIES) >= 5
        assert len(_MASTERY_THRESHOLDS) == 6


# ── Helper Functions ───────────────────────────────────────────────────────────

class TestHelperFunctions:

    def test_calculate_learning_qubits(self):
        from api.routes.ai_school import _calculate_learning_qubits

        # 100 concepts × 50 exercises × 6 levels = 30,000 → 15 qubits
        qubits = _calculate_learning_qubits(100, 50)
        assert qubits == 15

    def test_calculate_qubits_small(self):
        from api.routes.ai_school import _calculate_learning_qubits
        qubits = _calculate_learning_qubits(10, 5)
        assert qubits >= 2  # Minimum 2 qubits

    def test_amplitude_to_mastery_level(self):
        from api.routes.ai_school import _amplitude_to_mastery_level

        assert _amplitude_to_mastery_level(0.99) == "master"
        assert _amplitude_to_mastery_level(0.95) == "expert"
        assert _amplitude_to_mastery_level(0.85) == "advanced"
        assert _amplitude_to_mastery_level(0.7) == "intermediate"
        assert _amplitude_to_mastery_level(0.5) == "elementary"
        assert _amplitude_to_mastery_level(0.3) == "beginner"
        assert _amplitude_to_mastery_level(0.1) == "beginner"


# ── Enrollment Request Models ──────────────────────────────────────────────────

class TestEnrollmentModels:

    def test_valid_enrollment(self):
        from api.routes.ai_school import EnrollmentRequest

        req = EnrollmentRequest(
            learner_id="student_001",
            learner_type="human",
            subject="machine_learning",
            initial_level="beginner",
            learning_style="visual",
            n_concepts=100,
            target_mastery="competent",
            available_hours_per_week=10.0,
        )
        assert req.learner_id == "student_001"
        assert req.n_concepts == 100

    def test_ai_model_enrollment(self):
        from api.routes.ai_school import EnrollmentRequest

        req = EnrollmentRequest(
            learner_id="gpt4_student",
            learner_type="ai_model",
            subject="deep_learning",
            n_concepts=500,
            available_hours_per_week=168.0,  # 24/7
        )
        assert req.learner_type == "ai_model"

    def test_n_concepts_too_low(self):
        from api.routes.ai_school import EnrollmentRequest
        with pytest.raises(Exception):
            EnrollmentRequest(
                learner_id="test",
                learner_type="human",
                subject="math",
                n_concepts=0,
                available_hours_per_week=5.0,
            )

    def test_n_concepts_too_high(self):
        from api.routes.ai_school import EnrollmentRequest
        with pytest.raises(Exception):
            EnrollmentRequest(
                learner_id="test",
                learner_type="human",
                subject="math",
                n_concepts=10_001,
                available_hours_per_week=5.0,
            )

    def test_hours_per_week_bounds(self):
        from api.routes.ai_school import EnrollmentRequest
        with pytest.raises(Exception):
            EnrollmentRequest(
                learner_id="test",
                learner_type="human",
                subject="math",
                n_concepts=50,
                available_hours_per_week=0.0,
            )


# ── Lesson Request Models ─────────────────────────────────────────────────────

class TestLessonModels:

    def test_valid_lesson_request(self):
        from api.routes.ai_school import LessonRequest

        req = LessonRequest(
            learner_id="student_001",
            curriculum_id="curr_abc123",
            current_concept_index=10,
            previous_mastery_score=0.85,
            time_since_last_lesson_hours=48.0,
        )
        assert req.current_concept_index == 10

    def test_default_values(self):
        from api.routes.ai_school import LessonRequest

        req = LessonRequest(
            learner_id="student_001",
            curriculum_id="curr_abc123",
        )
        assert req.current_concept_index == 0
        assert req.time_since_last_lesson_hours == 24.0


# ── Assessment Request Models ─────────────────────────────────────────────────

class TestAssessmentModels:

    def test_valid_assessment(self):
        from api.routes.ai_school import AssessmentRequest

        req = AssessmentRequest(
            learner_id="student_001",
            curriculum_id="curr_abc123",
            n_questions=50,
            difficulty="intermediate",
            subject="machine_learning",
        )
        assert req.n_questions == 50

    def test_n_questions_bounds(self):
        from api.routes.ai_school import AssessmentRequest

        # Too few questions
        with pytest.raises(Exception):
            AssessmentRequest(
                learner_id="test",
                curriculum_id="curr_abc",
                n_questions=3,
                difficulty="beginner",
                subject="math",
            )

        # Too many questions
        with pytest.raises(Exception):
            AssessmentRequest(
                learner_id="test",
                curriculum_id="curr_abc",
                n_questions=501,
                difficulty="beginner",
                subject="math",
            )


# ── Progress Request Models ───────────────────────────────────────────────────

class TestProgressModels:

    def test_valid_progress_request(self):
        from api.routes.ai_school import ProgressRequest

        req = ProgressRequest(
            learner_id="student_001",
            curriculum_id="curr_abc123",
        )
        assert req.learner_id == "student_001"


# ── Path Optimization Models ──────────────────────────────────────────────────

class TestPathOptimizationModels:

    def test_valid_optimization_request(self):
        from api.routes.ai_school import PathOptimizationRequest

        req = PathOptimizationRequest(
            learner_id="student_001",
            curriculum_id="curr_abc123",
            optimization_target="balance",
            available_hours_per_week=15.0,
        )
        assert req.optimization_target == "balance"

    def test_all_optimization_targets(self):
        from api.routes.ai_school import PathOptimizationRequest

        for target in ["speed", "mastery", "balance"]:
            req = PathOptimizationRequest(
                learner_id="test",
                curriculum_id="curr_abc",
                optimization_target=target,
            )
            assert req.optimization_target == target


# ── Capabilities Endpoint ─────────────────────────────────────────────────────

class TestCapabilitiesEndpoint:

    def test_capabilities_structure(self):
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
            assert data["module"] == "A.B.S.O.L.U.T.E. AI School Engine"
            assert "revolutionary_features" in data
            assert "capabilities" in data
            assert "subject_domains" in data
            assert "mastery_levels" in data
            assert "quantum_advantage" in data

    def test_capabilities_endpoints_list(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            app = FastAPI()
            app.include_router(router, prefix="/api/v1")
            client = TestClient(app)

            response = client.get("/api/v1/ai/school/capabilities")
            data = response.json()

            # Verify all 10 capabilities are listed (5 original + 5 new AI-to-AI & Security)
            assert len(data["capabilities"]) == 10

            endpoint_names = [cap["endpoint"] for cap in data["capabilities"]]
            assert "POST /api/v1/ai/school/enroll" in endpoint_names
            assert "POST /api/v1/ai/school/lesson" in endpoint_names
            assert "POST /api/v1/ai/school/assess" in endpoint_names
            assert "POST /api/v1/ai/school/progress" in endpoint_names
            assert "POST /api/v1/ai/school/optimize_path" in endpoint_names


# ── Integration Tests (with mocked amplitude) ─────────────────────────────────

class TestEnrollmentEndpoint:

    def test_enroll_human_learner(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/enroll",
                    json={
                        "learner_id": "student_001",
                        "learner_type": "human",
                        "subject": "machine_learning",
                        "initial_level": "beginner",
                        "learning_style": "visual",
                        "n_concepts": 100,
                        "target_mastery": "competent",
                        "available_hours_per_week": 10.0,
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert "curriculum_id" in data
                assert data["qubits_allocated"] > 0

    def test_enroll_ai_model(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/enroll",
                    json={
                        "learner_id": "llama_student",
                        "learner_type": "ai_model",
                        "subject": "deep_learning",
                        "n_concepts": 500,
                        "available_hours_per_week": 168.0,
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"


class TestLessonEndpoint:

    def test_generate_lesson(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/lesson",
                    json={
                        "learner_id": "student_001",
                        "curriculum_id": "curr_abc123",
                        "current_concept_index": 10,
                        "previous_mastery_score": 0.85,
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert "lesson_id" in data
                assert len(data["concepts_covered"]) > 0
                assert data["amplitude_guided"] is True


class TestAssessmentEndpoint:

    def test_assess_knowledge(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/assess",
                    json={
                        "learner_id": "student_001",
                        "curriculum_id": "curr_abc123",
                        "n_questions": 50,
                        "difficulty": "intermediate",
                        "subject": "machine_learning",
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert 0.0 <= data["amplitude_score"] <= 1.0
                assert 0.0 <= data["accuracy_pct"] <= 100.0
                assert "mastery_level" in data
                assert "assessment_passed" in data


class TestProgressEndpoint:

    def test_get_progress(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/progress",
                    json={
                        "learner_id": "student_001",
                        "curriculum_id": "curr_abc123",
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert 0.0 <= data["completion_pct"] <= 100.0
                assert data["learning_velocity"] > 0
                assert "current_mastery_level" in data


class TestPathOptimizationEndpoint:

    def test_optimize_for_speed(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/optimize_path",
                    json={
                        "learner_id": "student_001",
                        "curriculum_id": "curr_abc123",
                        "optimization_target": "speed",
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert data["time_saved_days"] > 0
                assert data["efficiency_gain_pct"] > 0

    def test_optimize_for_mastery(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/optimize_path",
                    json={
                        "learner_id": "student_001",
                        "curriculum_id": "curr_abc123",
                        "optimization_target": "mastery",
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"

    def test_optimize_for_balance(self):
        from api.routes.ai_school import router
        from fastapi.testclient import TestClient
        from fastapi import FastAPI

        with patch('api.routes.ai_school._amplitude', side_effect=_fake_amplitude):
            with patch('api.routes.ai_school._check_license'):
                app = FastAPI()
                app.include_router(router, prefix="/api/v1")
                client = TestClient(app)

                response = client.post(
                    "/api/v1/ai/school/optimize_path",
                    json={
                        "learner_id": "student_001",
                        "curriculum_id": "curr_abc123",
                        "optimization_target": "balance",
                    }
                )
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
