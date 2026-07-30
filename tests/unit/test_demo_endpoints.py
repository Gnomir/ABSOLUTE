# -*- coding: utf-8 -*-
"""
Tests for kernel/demo_mode.py + api/routes/demo.py

Covers:
- DemoSession: is_expired, time_remaining, can_execute, record_computation,
  get_status, generate_demo_watermark
- DemoModeManager: create_session, get_session, validate_session
- Pydantic models: DemoStartRequest, DemoComputeRequest, DemoComputeResponse
- GET /demo/status/{session_id} — found / not found
- GET /demo/system-status — structure
- POST /demo/end/{session_id} — found / not found
- POST /demo/start — creates session, returns limits

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import time
import pytest
from unittest.mock import MagicMock, patch
from pydantic import ValidationError


# ── DemoSession ───────────────────────────────────────────────────────────────

class TestDemoSession:
    def _new_session(self, **kwargs):
        from kernel.demo_mode import DemoSession
        defaults = dict(
            session_id="test-sess-001",
            client_ip="127.0.0.1",
            started_at=time.time(),
            last_active=time.time(),
        )
        defaults.update(kwargs)
        return DemoSession(**defaults)

    def test_not_expired_when_new(self):
        s = self._new_session()
        assert s.is_expired() is False

    def test_expired_when_old(self):
        s = self._new_session(started_at=time.time() - 7200)  # 2h ago
        assert s.is_expired() is True

    def test_time_remaining_positive_for_new(self):
        s = self._new_session()
        assert s.time_remaining() > 0

    def test_time_remaining_zero_when_expired(self):
        s = self._new_session(started_at=time.time() - 7200)
        assert s.time_remaining() == 0

    def test_time_remaining_close_to_max_duration(self):
        s = self._new_session()
        assert s.time_remaining() <= s.max_duration

    def test_can_execute_ok(self):
        s = self._new_session()
        allowed, reason = s.can_execute(100)
        assert allowed is True
        assert reason == "OK"

    def test_can_execute_expired(self):
        s = self._new_session(started_at=time.time() - 7200)
        allowed, reason = s.can_execute(100)
        assert allowed is False
        assert "expired" in reason.lower()

    def test_can_execute_over_qubit_limit(self):
        s = self._new_session()
        allowed, reason = s.can_execute(501)
        assert allowed is False
        assert "500" in reason or "qubit" in reason.lower()

    def test_can_execute_at_qubit_limit(self):
        s = self._new_session()
        allowed, reason = s.can_execute(500)
        assert allowed is True

    def test_can_execute_at_computation_limit(self):
        s = self._new_session()
        s.computations_count = 50  # at limit
        allowed, reason = s.can_execute(100)
        assert allowed is False
        assert "limit" in reason.lower()

    def test_record_computation_increments_count(self):
        s = self._new_session()
        s.record_computation(200)
        assert s.computations_count == 1

    def test_record_computation_tracks_max_qubits(self):
        s = self._new_session()
        s.record_computation(100)
        s.record_computation(300)
        s.record_computation(200)
        assert s.max_qubits_used == 300

    def test_get_status_keys(self):
        s = self._new_session()
        status = s.get_status()
        required = {
            "session_id", "time_remaining_seconds", "time_remaining_minutes",
            "computations_used", "computations_remaining", "max_qubits_allowed",
            "watermark", "is_expired"
        }
        assert required.issubset(set(status.keys()))

    def test_get_status_computations_remaining(self):
        s = self._new_session()
        s.record_computation(100)
        status = s.get_status()
        assert status["computations_remaining"] == 49

    def test_generate_watermark_has_demo_prefix(self):
        s = self._new_session()
        wm = s.generate_demo_watermark("comp-001")
        assert wm.startswith("DEMO-")

    def test_generate_watermark_contains_comp_id(self):
        s = self._new_session()
        wm = s.generate_demo_watermark("mycomp123")
        assert "mycomp123" in wm

    def test_generate_watermark_deterministic(self):
        s = self._new_session()
        wm1 = s.generate_demo_watermark("x")
        wm2 = s.generate_demo_watermark("x")
        assert wm1 == wm2


# ── DemoModeManager ───────────────────────────────────────────────────────────

class TestDemoModeManager:
    def _new_manager(self):
        from kernel.demo_mode import DemoModeManager
        return DemoModeManager()

    def test_create_session_returns_session(self):
        mgr = self._new_manager()
        session = mgr.create_session("10.0.0.1")
        assert session is not None
        assert session.client_ip == "10.0.0.1"
        assert len(session.session_id) > 0

    def test_get_session_returns_created(self):
        mgr = self._new_manager()
        s = mgr.create_session("1.2.3.4")
        retrieved = mgr.get_session(s.session_id)
        assert retrieved is s

    def test_get_session_returns_none_for_unknown(self):
        mgr = self._new_manager()
        assert mgr.get_session("nonexistent-id") is None

    def test_validate_session_ok(self):
        mgr = self._new_manager()
        s = mgr.create_session("1.2.3.4")
        allowed, reason, session = mgr.validate_session(s.session_id, 100)
        assert allowed is True
        assert session is s

    def test_validate_session_unknown_id(self):
        mgr = self._new_manager()
        allowed, reason, session = mgr.validate_session("bad-id", 100)
        assert allowed is False
        assert session is None

    def test_validate_session_over_qubit_limit(self):
        mgr = self._new_manager()
        s = mgr.create_session("1.2.3.4")
        allowed, reason, session = mgr.validate_session(s.session_id, 999)
        assert allowed is False

    def test_two_sessions_unique_ids(self):
        mgr = self._new_manager()
        s1 = mgr.create_session("1.1.1.1")
        s2 = mgr.create_session("2.2.2.2")
        assert s1.session_id != s2.session_id

    def test_sessions_stored_in_manager(self):
        mgr = self._new_manager()
        s = mgr.create_session("3.3.3.3")
        assert s.session_id in mgr._sessions


# ── Pydantic Models ───────────────────────────────────────────────────────────

class TestDemoModels:
    def test_demo_start_request_client_name_optional(self):
        from api.routes.demo import DemoStartRequest
        m = DemoStartRequest()
        assert m.client_name is None

    def test_demo_start_request_with_name(self):
        from api.routes.demo import DemoStartRequest
        m = DemoStartRequest(client_name="Mykhailo")
        assert m.client_name == "Mykhailo"

    def test_demo_compute_request_valid(self):
        from api.routes.demo import DemoComputeRequest
        m = DemoComputeRequest(qubit_count=100)
        assert m.qubit_count == 100

    def test_demo_compute_request_qubit_ge_1(self):
        from api.routes.demo import DemoComputeRequest
        with pytest.raises(ValidationError):
            DemoComputeRequest(qubit_count=0)

    def test_demo_compute_request_qubit_le_500(self):
        from api.routes.demo import DemoComputeRequest
        with pytest.raises(ValidationError):
            DemoComputeRequest(qubit_count=501)

    def test_demo_compute_request_at_max(self):
        from api.routes.demo import DemoComputeRequest
        m = DemoComputeRequest(qubit_count=500)
        assert m.qubit_count == 500

    def test_demo_compute_request_target_values_optional(self):
        from api.routes.demo import DemoComputeRequest
        m = DemoComputeRequest(qubit_count=50)
        assert m.target_values is None

    def test_demo_start_response(self):
        from api.routes.demo import DemoStartResponse
        r = DemoStartResponse(
            success=True,
            session_id="abc123",
            message="Started",
            limits={"max_qubits": 500},
            time_remaining_seconds=3600,
        )
        assert r.success is True

    def test_demo_status_response(self):
        from api.routes.demo import DemoStatusResponse
        r = DemoStatusResponse(
            session_id="abc",
            is_expired=False,
            time_remaining_seconds=1800,
            time_remaining_minutes=30.0,
            computations_used=5,
            computations_remaining=45,
            max_qubits_allowed=500,
            watermark="DEMO",
        )
        assert r.computations_remaining == 45


# ── POST /demo/start ──────────────────────────────────────────────────────────

class TestStartDemoSession:
    @pytest.mark.asyncio
    async def test_creates_session(self):
        from api.routes.demo import start_demo_session

        mock_request = MagicMock()
        mock_request.client.host = "127.0.0.1"

        result = await start_demo_session(request=mock_request)

        assert result.success is True
        assert len(result.session_id) > 0
        assert result.time_remaining_seconds > 0

    @pytest.mark.asyncio
    async def test_returns_limits(self):
        from api.routes.demo import start_demo_session

        mock_request = MagicMock()
        mock_request.client.host = "10.0.0.1"

        result = await start_demo_session(request=mock_request)

        assert result.limits["max_qubits"] == 500
        assert result.limits["max_computations"] == 50

    @pytest.mark.asyncio
    async def test_message_contains_hour(self):
        from api.routes.demo import start_demo_session

        mock_request = MagicMock()
        mock_request.client.host = "5.5.5.5"

        result = await start_demo_session(request=mock_request)
        assert "hour" in result.message.lower() or "1" in result.message


# ── GET /demo/status/{session_id} ─────────────────────────────────────────────

class TestGetDemoStatus:
    @pytest.mark.asyncio
    async def test_returns_status_for_valid_session(self):
        from api.routes.demo import get_demo_status, start_demo_session

        mock_request = MagicMock()
        mock_request.client.host = "1.2.3.4"
        created = await start_demo_session(request=mock_request)
        session_id = created.session_id

        result = await get_demo_status(session_id=session_id)

        assert result.session_id == session_id
        assert result.is_expired is False
        assert result.max_qubits_allowed == 500

    @pytest.mark.asyncio
    async def test_raises_404_for_unknown_session(self):
        from api.routes.demo import get_demo_status
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            await get_demo_status(session_id="nonexistent-xyz")
        assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_computations_remaining_starts_at_50(self):
        from api.routes.demo import get_demo_status, start_demo_session

        mock_request = MagicMock()
        mock_request.client.host = "2.3.4.5"
        created = await start_demo_session(request=mock_request)

        result = await get_demo_status(session_id=created.session_id)
        assert result.computations_remaining == 50


# ── GET /demo/system-status ───────────────────────────────────────────────────

class TestGetDemoSystemStatus:
    @pytest.mark.asyncio
    async def test_returns_dict(self):
        from api.routes.demo import get_demo_system_status
        result = await get_demo_system_status()
        assert isinstance(result, dict)


# ── POST /demo/end/{session_id} ───────────────────────────────────────────────

class TestEndDemoSession:
    @pytest.mark.asyncio
    async def test_ends_existing_session(self):
        from api.routes.demo import end_demo_session, start_demo_session, get_demo_status
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.client.host = "9.8.7.6"
        created = await start_demo_session(request=mock_request)
        session_id = created.session_id

        result = await end_demo_session(session_id=session_id)
        assert result["success"] is True

        # Session should now be gone
        with pytest.raises(HTTPException) as exc:
            await get_demo_status(session_id=session_id)
        assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_raises_404_for_unknown_session(self):
        from api.routes.demo import end_demo_session
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            await end_demo_session(session_id="fake-session-xyz")
        assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_end_response_contains_session_id(self):
        from api.routes.demo import end_demo_session, start_demo_session

        mock_request = MagicMock()
        mock_request.client.host = "7.7.7.7"
        created = await start_demo_session(request=mock_request)

        result = await end_demo_session(session_id=created.session_id)
        assert result["session_id"] == created.session_id
