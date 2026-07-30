"""Tests for AQOE Certified Exam System (api/routes/aqoe_certified.py)."""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from api.routes.aqoe_certified import (
    router, _exam_sessions, _certificates, _exam_attempts,
    _cert_level, _issue_certificate, _get_attempts,
    _QUESTIONS, _QUESTIONS_SHOWN, _PASSING_SCORE,
)


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def clear_stores():
    _exam_sessions.clear()
    _certificates.clear()
    _exam_attempts.clear()
    yield
    _exam_sessions.clear()
    _certificates.clear()
    _exam_attempts.clear()


def _make_client(role="user", user_id="partner_001"):
    from fastapi import FastAPI
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app, raise_server_exceptions=False)

    mock_user = {"user_id": user_id, "role": role, "username": "Test Partner"}

    def _override():
        return mock_user

    from api.middleware.jwt_auth import get_current_user
    app.dependency_overrides[get_current_user] = _override
    return client


@pytest.fixture
def client():
    return _make_client()


@pytest.fixture
def admin_client():
    return _make_client(role="admin", user_id="admin_001")


@pytest.fixture
def client_with_attempt(client):
    """Client that has 1 exam attempt pre-granted."""
    _exam_attempts["partner_001"] = {"remaining": 1, "total_taken": 0, "best_score": None}
    return client


def _all_correct_answers(session_id: str) -> list:
    """Build a perfectly-correct answer list for a session."""
    session = _exam_sessions[session_id]
    q_lookup = {q["id"]: q for q in _QUESTIONS}
    answers = []
    for qid in session["question_ids"]:
        answers.append({"question_id": qid, "selected_option": q_lookup[qid]["correct"]})
    return answers


def _fail_answers(session_id: str) -> list:
    """Build a zero-correct answer list (always pick wrong option 0 or wrap)."""
    session = _exam_sessions[session_id]
    q_lookup = {q["id"]: q for q in _QUESTIONS}
    answers = []
    for qid in session["question_ids"]:
        correct = q_lookup[qid]["correct"]
        wrong = (correct + 1) % 4
        answers.append({"question_id": qid, "selected_option": wrong})
    return answers


# ── TestExamInfo ───────────────────────────────────────────────────────────────

class TestExamInfo:
    def test_info_returns_200(self, client):
        r = client.get("/aqoe-certified/info")
        assert r.status_code == 200

    def test_info_passing_score(self, client):
        data = client.get("/aqoe-certified/info").json()
        assert data["passing_score_pct"] == 80

    def test_info_includes_three_levels(self, client):
        data = client.get("/aqoe-certified/info").json()
        levels = [lvl["level"] for lvl in data["levels"]]
        assert "AQOE Expert" in levels
        assert "AQOE Professional" in levels
        assert "AQOE Associate" in levels


# ── TestCertLevel ──────────────────────────────────────────────────────────────

class TestCertLevel:
    def test_expert_at_95(self):
        assert _cert_level(0.95) == "AQOE Expert"

    def test_expert_at_100(self):
        assert _cert_level(1.00) == "AQOE Expert"

    def test_professional_at_90(self):
        assert _cert_level(0.90) == "AQOE Professional"

    def test_professional_at_94(self):
        assert _cert_level(0.94) == "AQOE Professional"

    def test_associate_at_80(self):
        assert _cert_level(0.80) == "AQOE Associate"

    def test_associate_at_89(self):
        assert _cert_level(0.89) == "AQOE Associate"

    def test_none_below_80(self):
        assert _cert_level(0.79) is None

    def test_none_at_zero(self):
        assert _cert_level(0.0) is None


# ── TestGrantAttempt ───────────────────────────────────────────────────────────

class TestGrantAttempt:
    def test_admin_can_grant(self, admin_client):
        r = admin_client.post("/aqoe-certified/admin/grant-attempt", json={"partner_id": "p1"})
        assert r.status_code == 200
        assert r.json()["granted"] == 1

    def test_non_admin_blocked(self, client):
        r = client.post("/aqoe-certified/admin/grant-attempt", json={"partner_id": "p1"})
        assert r.status_code == 403

    def test_grant_updates_remaining(self, admin_client):
        admin_client.post("/aqoe-certified/admin/grant-attempt",
                          json={"partner_id": "p2", "attempts": 3})
        assert _exam_attempts["p2"]["remaining"] == 3

    def test_grant_with_reason(self, admin_client):
        r = admin_client.post("/aqoe-certified/admin/grant-attempt",
                              json={"partner_id": "p3", "reason": "beta tester"})
        assert r.json()["reason"] == "beta tester"

    def test_grant_accumulates(self, admin_client):
        admin_client.post("/aqoe-certified/admin/grant-attempt", json={"partner_id": "p4", "attempts": 2})
        admin_client.post("/aqoe-certified/admin/grant-attempt", json={"partner_id": "p4", "attempts": 1})
        assert _exam_attempts["p4"]["remaining"] == 3


# ── TestExamStart ──────────────────────────────────────────────────────────────

class TestExamStart:
    def test_start_without_attempt_fails(self, client):
        r = client.post("/aqoe-certified/start")
        assert r.status_code == 402

    def test_start_creates_session(self, client_with_attempt):
        r = client_with_attempt.post("/aqoe-certified/start")
        assert r.status_code == 200
        data = r.json()
        assert "session_id" in data
        assert data["session_id"].startswith("ses-")

    def test_start_returns_20_questions(self, client_with_attempt):
        r = client_with_attempt.post("/aqoe-certified/start")
        assert len(r.json()["questions"]) == _QUESTIONS_SHOWN

    def test_start_questions_have_no_correct_field(self, client_with_attempt):
        r = client_with_attempt.post("/aqoe-certified/start")
        for q in r.json()["questions"]:
            assert "correct" not in q

    def test_start_consumes_attempt(self, client_with_attempt):
        client_with_attempt.post("/aqoe-certified/start")
        assert _exam_attempts["partner_001"]["remaining"] == 0

    def test_start_second_time_without_attempt_fails(self, client_with_attempt):
        client_with_attempt.post("/aqoe-certified/start")
        r = client_with_attempt.post("/aqoe-certified/start")
        assert r.status_code == 402


# ── TestExamSubmit ─────────────────────────────────────────────────────────────

class TestExamSubmit:
    def _start(self, client):
        r = client.post("/aqoe-certified/start")
        return r.json()["session_id"]

    def test_all_correct_passes(self, client_with_attempt):
        sid = self._start(client_with_attempt)
        r = client_with_attempt.post("/aqoe-certified/submit", json={
            "session_id": sid,
            "answers": _all_correct_answers(sid),
        })
        assert r.status_code == 200
        assert r.json()["passed"] is True

    def test_all_correct_score_100(self, client_with_attempt):
        sid = self._start(client_with_attempt)
        r = client_with_attempt.post("/aqoe-certified/submit", json={
            "session_id": sid,
            "answers": _all_correct_answers(sid),
        })
        assert r.json()["score_pct"] == 100.0

    def test_all_correct_earns_expert_level(self, client_with_attempt):
        sid = self._start(client_with_attempt)
        r = client_with_attempt.post("/aqoe-certified/submit", json={
            "session_id": sid,
            "answers": _all_correct_answers(sid),
        })
        assert r.json()["level"] == "AQOE Expert"

    def test_all_wrong_fails(self, client_with_attempt):
        sid = self._start(client_with_attempt)
        r = client_with_attempt.post("/aqoe-certified/submit", json={
            "session_id": sid,
            "answers": _fail_answers(sid),
        })
        assert r.json()["passed"] is False

    def test_pass_issues_certificate(self, client_with_attempt):
        sid = self._start(client_with_attempt)
        r = client_with_attempt.post("/aqoe-certified/submit", json={
            "session_id": sid,
            "answers": _all_correct_answers(sid),
        })
        cert = r.json()["certificate"]
        assert cert is not None
        assert cert["cert_id"].startswith("AQOE-")
        assert "integrity_hash" in cert

    def test_fail_no_certificate(self, client_with_attempt):
        sid = self._start(client_with_attempt)
        r = client_with_attempt.post("/aqoe-certified/submit", json={
            "session_id": sid,
            "answers": _fail_answers(sid),
        })
        assert r.json()["certificate"] is None

    def test_invalid_session_404(self, client):
        r = client.post("/aqoe-certified/submit", json={
            "session_id": "invalid-session",
            "answers": [{"question_id": "q01", "selected_option": 0}],
        })
        assert r.status_code == 404

    def test_double_submit_409(self, client_with_attempt):
        sid = self._start(client_with_attempt)
        answers = _all_correct_answers(sid)
        client_with_attempt.post("/aqoe-certified/submit", json={"session_id": sid, "answers": answers})
        r = client_with_attempt.post("/aqoe-certified/submit", json={"session_id": sid, "answers": answers})
        assert r.status_code == 409


# ── TestCertificateVerification ────────────────────────────────────────────────

class TestCertificateVerification:
    def _issue(self):
        return _issue_certificate("p1", "Partner One", 0.95, 19, 20)

    def test_public_lookup_valid_cert(self, client):
        cert = self._issue()
        r = client.get(f"/aqoe-certified/certificate/{cert['cert_id']}")
        assert r.status_code == 200
        assert r.json()["partner_name"] == "Partner One"

    def test_invalid_cert_id_404(self, client):
        r = client.get("/aqoe-certified/certificate/AQOE-DOESNOTEXIST")
        assert r.status_code == 404

    def test_cert_has_integrity_hash(self, client):
        cert = self._issue()
        r = client.get(f"/aqoe-certified/certificate/{cert['cert_id']}")
        assert "integrity_hash" in r.json()
        assert len(r.json()["integrity_hash"]) == 64

    def test_cert_includes_expiry(self, client):
        cert = self._issue()
        r = client.get(f"/aqoe-certified/certificate/{cert['cert_id']}")
        assert "expires_at" in r.json()

    def test_cert_level_in_response(self, client):
        cert = self._issue()
        r = client.get(f"/aqoe-certified/certificate/{cert['cert_id']}")
        assert r.json()["level"] == "AQOE Expert"


# ── TestDirectory ──────────────────────────────────────────────────────────────

class TestDirectory:
    def test_empty_directory(self, client):
        r = client.get("/aqoe-certified/directory")
        assert r.status_code == 200
        assert r.json()["total"] == 0
        assert r.json()["certified_partners"] == []

    def test_directory_shows_issued_cert(self, client):
        _issue_certificate("p1", "Alpha Corp", 0.90, 18, 20)
        r = client.get("/aqoe-certified/directory")
        assert r.json()["total"] == 1
        assert r.json()["certified_partners"][0]["partner_name"] == "Alpha Corp"

    def test_directory_no_auth_required(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        app = FastAPI()
        app.include_router(router)
        c = TestClient(app, raise_server_exceptions=False)
        r = c.get("/aqoe-certified/directory")
        assert r.status_code == 200

    def test_directory_pagination_limit(self, client):
        for i in range(5):
            _issue_certificate(f"p{i}", f"Partner {i}", 0.85, 17, 20)
        r = client.get("/aqoe-certified/directory?limit=3")
        assert len(r.json()["certified_partners"]) == 3
        assert r.json()["total"] == 5


# ── TestMyStatus ───────────────────────────────────────────────────────────────

class TestMyStatus:
    def test_status_not_certified_by_default(self, client):
        r = client.get("/aqoe-certified/my-status")
        assert r.status_code == 200
        assert r.json()["certified"] is False

    def test_status_after_cert_issued(self, client):
        _issue_certificate("partner_001", "Test Partner", 0.90, 18, 20)
        r = client.get("/aqoe-certified/my-status")
        assert r.json()["certified"] is True
        assert r.json()["current_level"] == "AQOE Professional"

    def test_status_shows_attempts_remaining(self, client):
        _exam_attempts["partner_001"] = {"remaining": 2, "total_taken": 1, "best_score": 0.75}
        r = client.get("/aqoe-certified/my-status")
        assert r.json()["attempts_remaining"] == 2

    def test_status_shows_best_score(self, client):
        _exam_attempts["partner_001"] = {"remaining": 0, "total_taken": 2, "best_score": 0.75}
        r = client.get("/aqoe-certified/my-status")
        assert r.json()["best_score_pct"] == 75.0


# ── TestAdminStats ─────────────────────────────────────────────────────────────

class TestAdminStats:
    def test_admin_stats_returns_200(self, admin_client):
        r = admin_client.get("/aqoe-certified/admin/stats")
        assert r.status_code == 200

    def test_non_admin_blocked(self, client):
        r = client.get("/aqoe-certified/admin/stats")
        assert r.status_code == 403

    def test_stats_counts_certificates(self, admin_client):
        _issue_certificate("p1", "P One", 0.95, 19, 20)
        _issue_certificate("p2", "P Two", 0.80, 16, 20)
        r = admin_client.get("/aqoe-certified/admin/stats")
        assert r.json()["total_certificates_issued"] == 2

    def test_stats_by_level(self, admin_client):
        _issue_certificate("p1", "P One", 0.95, 19, 20)
        _issue_certificate("p2", "P Two", 0.80, 16, 20)
        r = admin_client.get("/aqoe-certified/admin/stats")
        by_level = r.json()["by_level"]
        assert by_level.get("AQOE Expert") == 1
        assert by_level.get("AQOE Associate") == 1
