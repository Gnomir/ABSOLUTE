"""
INNO-003 — Immutable Security Audit Ledger
==========================================

60 unit tests for:
  - SecurityAuditLog model fields and indexes
  - AuditLogger SHA-256 chain computation
  - Chain linking (genesis, sequential, tamper detection)
  - In-memory fallback log (get, filter, reset)
  - Convenience wrappers (log_threat_detected, log_coalition_activated, ...)
  - Security route audit-log endpoints (GET list, verify, export)
  - SpecnazGuard audit wiring (dispatch calls logger)

Pattern: spec_from_file_location for audit_logger (avoids heavy package init).
Event loop: asyncio.run() helper — no pytest-asyncio dependency.
"""
import asyncio
import hashlib
import importlib.util
import json
import os
import sys
import time
import types
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

# ── Force TEST_MODE so no DB writes happen ────────────────────────────────────
os.environ.setdefault("TEST_MODE", "true")

# ── helpers ───────────────────────────────────────────────────────────────────

def run(coro):
    return asyncio.run(coro)


def _load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod  = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


BASE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
AUDIT_LOGGER_PATH = os.path.join(BASE, "api", "utils", "audit_logger.py")


def _fresh_logger():
    """Load a fresh copy of audit_logger with empty memory state."""
    # Remove cached module so we get a fresh instance with empty _memory_log
    for key in list(sys.modules.keys()):
        if "audit_logger" in key:
            del sys.modules[key]
    mod = _load(AUDIT_LOGGER_PATH, "audit_logger_fresh")
    mod.reset_memory_log()
    return mod


# ═══════════════════════════════════════════════════════════════════════════════
# 1. SecurityAuditLog model fields
# ═══════════════════════════════════════════════════════════════════════════════

class TestSecurityAuditLogModel(unittest.TestCase):

    def setUp(self):
        # Patch sqlalchemy dependencies to avoid real DB init
        self.mocked_base = MagicMock()
        self.patch_base = patch.dict(
            "sys.modules", {
                "api.db.database": MagicMock(Base=MagicMock()),
                "sqlalchemy":        types.ModuleType("sqlalchemy"),
                "sqlalchemy.orm":    MagicMock(),
            }
        )

    def test_event_type_enum_values(self):
        """SecurityAuditEventType covers all required event types."""
        from api.db.models import SecurityAuditEventType
        values = {e.value for e in SecurityAuditEventType}
        required = {
            "threat_detected", "coalition_activated", "heal_completed",
            "audit_run", "manual_trigger", "system_startup", "rate_limit_hit",
        }
        assert required.issubset(values), f"Missing: {required - values}"

    def test_event_type_is_string_enum(self):
        from api.db.models import SecurityAuditEventType
        for e in SecurityAuditEventType:
            assert isinstance(e.value, str)

    def test_model_has_chain_columns(self):
        from api.db.models import SecurityAuditLog
        cols = {c.key for c in SecurityAuditLog.__table__.columns}
        assert "previous_hash" in cols
        assert "entry_hash" in cols

    def test_model_has_event_metadata(self):
        from api.db.models import SecurityAuditLog
        cols = {c.key for c in SecurityAuditLog.__table__.columns}
        for required in ("event_type", "actor_id", "resource_id", "severity",
                         "threat_score", "alliance", "verdict"):
            assert required in cols, f"Missing column: {required}"

    def test_model_has_immutable_timestamp(self):
        from api.db.models import SecurityAuditLog
        cols = {c.key for c in SecurityAuditLog.__table__.columns}
        assert "ts_ns" in cols
        assert "created_at" in cols

    def test_model_has_details_json(self):
        from api.db.models import SecurityAuditLog
        cols = {c.key for c in SecurityAuditLog.__table__.columns}
        assert "details" in cols

    def test_model_has_indexes(self):
        from api.db.models import SecurityAuditLog
        idx_names = {idx.name for idx in SecurityAuditLog.__table__.indexes}
        for required in ("ix_audit_log_event_type", "ix_audit_log_actor_id",
                         "ix_audit_log_created_at"):
            assert required in idx_names, f"Missing index: {required}"

    def test_entry_hash_unique_constraint(self):
        from api.db.models import SecurityAuditLog
        unique_cols = set()
        for constraint in SecurityAuditLog.__table__.constraints:
            if hasattr(constraint, "columns"):
                for col in constraint.columns:
                    if getattr(col, "unique", False):
                        unique_cols.add(col.key)
        # entry_hash must be unique (either via constraint or index)
        idx_unique = {
            list(idx.columns.keys())[0]
            for idx in SecurityAuditLog.__table__.indexes
            if idx.unique and len(list(idx.columns)) == 1
        }
        assert "entry_hash" in idx_unique, "entry_hash must have a unique index"


# ═══════════════════════════════════════════════════════════════════════════════
# 2. SHA-256 chain hash computation
# ═══════════════════════════════════════════════════════════════════════════════

class TestChainHashComputation(unittest.TestCase):

    def setUp(self):
        self.al = _fresh_logger()

    def test_genesis_hash_constant(self):
        assert self.al._GENESIS_HASH == "0" * 64

    def test_compute_entry_hash_deterministic(self):
        """Same inputs always produce the same hash."""
        h1 = self.al._compute_entry_hash(
            "abc", "threat_detected", "1.2.3.4", "/api", "HIGH", 12345, "{}")
        h2 = self.al._compute_entry_hash(
            "abc", "threat_detected", "1.2.3.4", "/api", "HIGH", 12345, "{}")
        assert h1 == h2

    def test_compute_entry_hash_length(self):
        h = self.al._compute_entry_hash(
            "abc", "audit_run", "system", "", "INFO", 99999, "{}")
        assert len(h) == 64

    def test_compute_entry_hash_hex(self):
        h = self.al._compute_entry_hash(
            "abc", "audit_run", "system", "", "INFO", 99999, "{}")
        assert all(c in "0123456789abcdef" for c in h)

    def test_different_inputs_produce_different_hashes(self):
        h1 = self.al._compute_entry_hash(
            "abc", "threat_detected", "1.2.3.4", "/api", "HIGH", 12345, "{}")
        h2 = self.al._compute_entry_hash(
            "abc", "threat_detected", "5.6.7.8", "/api", "HIGH", 12345, "{}")
        assert h1 != h2

    def test_previous_hash_changes_output(self):
        h1 = self.al._compute_entry_hash(
            "aaa", "audit_run", "system", "", "INFO", 1, "{}")
        h2 = self.al._compute_entry_hash(
            "bbb", "audit_run", "system", "", "INFO", 1, "{}")
        assert h1 != h2

    def test_ts_ns_changes_output(self):
        h1 = self.al._compute_entry_hash(
            "abc", "audit_run", "system", "", "INFO", 1, "{}")
        h2 = self.al._compute_entry_hash(
            "abc", "audit_run", "system", "", "INFO", 2, "{}")
        assert h1 != h2

    def test_details_json_changes_output(self):
        h1 = self.al._compute_entry_hash(
            "abc", "audit_run", "system", "", "INFO", 1, '{"a": 1}')
        h2 = self.al._compute_entry_hash(
            "abc", "audit_run", "system", "", "INFO", 1, '{"a": 2}')
        assert h1 != h2


# ═══════════════════════════════════════════════════════════════════════════════
# 3. Chain linking — log_security_event memory path
# ═══════════════════════════════════════════════════════════════════════════════

class TestChainLinking(unittest.TestCase):

    def setUp(self):
        self.al = _fresh_logger()

    def test_first_entry_uses_genesis_hash(self):
        entry = run(self.al.log_security_event(
            event_type="audit_run",
            actor_id="system",
        ))
        assert entry["previous_hash"] == self.al._GENESIS_HASH

    def test_second_entry_links_to_first(self):
        e1 = run(self.al.log_security_event("audit_run", "system"))
        e2 = run(self.al.log_security_event("threat_detected", "1.2.3.4"))
        assert e2["previous_hash"] == e1["entry_hash"]

    def test_chain_of_five_entries(self):
        entries = []
        for i in range(5):
            e = run(self.al.log_security_event("audit_run", f"actor_{i}"))
            entries.append(e)
        # Verify sequential linking
        for i in range(1, 5):
            assert entries[i]["previous_hash"] == entries[i - 1]["entry_hash"]

    def test_entry_hash_not_equal_to_previous_hash(self):
        e = run(self.al.log_security_event("audit_run", "system"))
        assert e["entry_hash"] != e["previous_hash"]

    def test_severity_auto_computed_from_score(self):
        e = run(self.al.log_security_event(
            "threat_detected", "1.2.3.4", threat_score=0.9))
        assert e["severity"] == "CRITICAL"

    def test_severity_high_for_score_05_to_08(self):
        e = run(self.al.log_security_event(
            "threat_detected", "1.2.3.4", threat_score=0.6))
        assert e["severity"] == "HIGH"

    def test_severity_info_for_audit_run(self):
        e = run(self.al.log_security_event(
            "audit_run", "system", threat_score=0.9))
        assert e["severity"] == "INFO"

    def test_severity_override_respected(self):
        e = run(self.al.log_security_event(
            "threat_detected", "1.2.3.4",
            threat_score=0.3, severity="CRITICAL"))
        assert e["severity"] == "CRITICAL"

    def test_entry_has_all_required_fields(self):
        e = run(self.al.log_security_event(
            "coalition_activated", "2.2.2.2",
            resource_id="/security/coalition",
            alliance="GUARDIAN_SITE",
            threat_score=0.6,
            details={"test": True},
        ))
        for field in ("id", "previous_hash", "entry_hash", "event_type",
                      "actor_id", "resource_id", "severity", "ts_ns"):
            assert field in e, f"Missing field: {field}"

    def test_memory_log_appended(self):
        initial_len = len(list(self.al._memory_log))
        run(self.al.log_security_event("audit_run", "system"))
        assert len(list(self.al._memory_log)) == initial_len + 1


# ═══════════════════════════════════════════════════════════════════════════════
# 4. Chain verification
# ═══════════════════════════════════════════════════════════════════════════════

class TestChainVerification(unittest.TestCase):

    def setUp(self):
        self.al = _fresh_logger()

    def test_empty_chain_is_valid(self):
        result = self.al.verify_memory_chain()
        assert result["valid"] is True
        assert result["entries_checked"] == 0

    def test_single_entry_chain_is_valid(self):
        run(self.al.log_security_event("audit_run", "system"))
        result = self.al.verify_memory_chain()
        assert result["valid"] is True

    def test_multi_entry_chain_is_valid(self):
        for _ in range(10):
            run(self.al.log_security_event("threat_detected", "1.1.1.1",
                                           threat_score=0.7))
        result = self.al.verify_memory_chain()
        assert result["valid"] is True
        assert result["entries_checked"] == 10

    def test_tampered_chain_detected(self):
        run(self.al.log_security_event("audit_run", "system"))
        run(self.al.log_security_event("threat_detected", "1.1.1.1"))
        # Tamper: change the actor_id of the second entry
        entries = list(self.al._memory_log)
        entries[1]["actor_id"] = "TAMPERED"
        # Clear and re-add tampered entries
        self.al._memory_log.clear()
        for e in entries:
            self.al._memory_log.append(e)

        result = self.al.verify_memory_chain()
        # Hash mismatch because actor_id changed but entry_hash was not recomputed
        assert result["valid"] is False

    def test_verify_result_has_required_keys(self):
        result = self.al.verify_memory_chain()
        for key in ("valid", "entries_checked", "broken_at", "error"):
            assert key in result


# ═══════════════════════════════════════════════════════════════════════════════
# 5. In-memory log filtering and reset
# ═══════════════════════════════════════════════════════════════════════════════

class TestMemoryLogOperations(unittest.TestCase):

    def setUp(self):
        self.al = _fresh_logger()

    def test_get_memory_log_empty(self):
        entries = self.al.get_memory_log()
        assert entries == []

    def test_get_memory_log_returns_entries(self):
        run(self.al.log_security_event("audit_run", "system"))
        run(self.al.log_security_event("threat_detected", "1.1.1.1"))
        entries = self.al.get_memory_log()
        assert len(entries) == 2

    def test_get_memory_log_most_recent_first(self):
        run(self.al.log_security_event("audit_run", "first"))
        run(self.al.log_security_event("threat_detected", "second"))
        entries = self.al.get_memory_log()
        assert entries[0]["actor_id"] == "second"
        assert entries[1]["actor_id"] == "first"

    def test_get_memory_log_filter_by_event_type(self):
        run(self.al.log_security_event("audit_run", "system"))
        run(self.al.log_security_event("threat_detected", "1.1.1.1"))
        run(self.al.log_security_event("audit_run", "system2"))
        entries = self.al.get_memory_log(event_type="audit_run")
        assert all(e["event_type"] == "audit_run" for e in entries)
        assert len(entries) == 2

    def test_get_memory_log_filter_by_severity(self):
        run(self.al.log_security_event(
            "threat_detected", "1.1.1.1", threat_score=0.9))  # CRITICAL
        run(self.al.log_security_event(
            "audit_run", "system"))  # INFO
        critical = self.al.get_memory_log(severity="CRITICAL")
        assert all(e["severity"] == "CRITICAL" for e in critical)

    def test_get_memory_log_limit(self):
        for i in range(20):
            run(self.al.log_security_event("audit_run", f"a{i}"))
        entries = self.al.get_memory_log(limit=5)
        assert len(entries) == 5

    def test_get_memory_log_offset(self):
        for i in range(10):
            run(self.al.log_security_event("audit_run", f"a{i}"))
        page1 = self.al.get_memory_log(limit=5, offset=0)
        page2 = self.al.get_memory_log(limit=5, offset=5)
        all_ids = {e["id"] for e in page1} | {e["id"] for e in page2}
        assert len(all_ids) == 10  # no overlap, no gaps

    def test_reset_clears_log(self):
        run(self.al.log_security_event("audit_run", "system"))
        self.al.reset_memory_log()
        entries = self.al.get_memory_log()
        assert entries == []

    def test_reset_resets_genesis_hash(self):
        run(self.al.log_security_event("audit_run", "system"))
        self.al.reset_memory_log()
        next_entry = run(self.al.log_security_event("audit_run", "system"))
        assert next_entry["previous_hash"] == self.al._GENESIS_HASH


# ═══════════════════════════════════════════════════════════════════════════════
# 6. Convenience wrappers
# ═══════════════════════════════════════════════════════════════════════════════

class TestConvenienceWrappers(unittest.TestCase):

    def setUp(self):
        self.al = _fresh_logger()

    def test_log_threat_detected_event_type(self):
        e = run(self.al.log_threat_detected("1.2.3.4", "/api/v1/optimize", 0.8))
        assert e["event_type"] == "threat_detected"

    def test_log_threat_detected_actor_id(self):
        e = run(self.al.log_threat_detected("9.9.9.9", "/path", 0.5))
        assert e["actor_id"] == "9.9.9.9"

    def test_log_coalition_activated_alliance(self):
        e = run(self.al.log_coalition_activated(
            "2.2.2.2", "GUARDIAN_SITE", 0.6, "guard-123", "stub"))
        assert e["alliance"] == "GUARDIAN_SITE"

    def test_log_coalition_activated_resource_id(self):
        e = run(self.al.log_coalition_activated(
            "3.3.3.3", "SINGULARITY_GUARD", 0.9, "guard-456", "http"))
        assert e["resource_id"] == "guard-456"

    def test_log_heal_completed_verdict(self):
        e = run(self.al.log_heal_completed(
            "user-abc", "heal-001", 3, True, "stub"))
        assert e["verdict"] == "APPROVED"

    def test_log_heal_completed_conditional_verdict(self):
        e = run(self.al.log_heal_completed(
            "user-abc", "heal-002", 5, False, "stub"))
        assert e["verdict"] == "CONDITIONAL"

    def test_log_audit_run_event_type(self):
        e = run(self.al.log_audit_run(
            "user-xyz", "audit-001", "SECURE", 0.1, 0.995))
        assert e["event_type"] == "audit_run"

    def test_log_audit_run_verdict_in_details(self):
        e = run(self.al.log_audit_run(
            "user-xyz", "audit-002", "CRITICAL", 0.85, 0.90))
        assert e["details"]["verdict"] == "CRITICAL"


# ═══════════════════════════════════════════════════════════════════════════════
# 7. Security route audit-log endpoints (minimal FastAPI app)
# ═══════════════════════════════════════════════════════════════════════════════

class TestAuditLogEndpoints(unittest.TestCase):
    """Test the three new /security/audit-log/* endpoints."""

    def _build_app(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        # Patch audit_logger in routes.security to use the fresh module
        fresh = _fresh_logger()
        # Pre-populate with test data
        for i in range(5):
            run(fresh.log_security_event("audit_run", f"actor_{i}"))
        run(fresh.log_security_event("threat_detected", "bad-ip", threat_score=0.9))

        from api.routes import security as sec_mod
        orig_get    = sec_mod.get_memory_log
        orig_verify = sec_mod.verify_memory_chain

        sec_mod.get_memory_log      = fresh.get_memory_log
        sec_mod.verify_memory_chain = fresh.verify_memory_chain

        app = FastAPI()
        app.include_router(sec_mod.router, prefix="/api/v1")

        client = TestClient(app, raise_server_exceptions=False)
        return client, sec_mod, orig_get, orig_verify

    def test_get_audit_log_requires_admin(self):
        client, sec_mod, orig_get, orig_verify = self._build_app()
        resp = client.get("/api/v1/security/audit-log")
        assert resp.status_code in (401, 422)  # no token → 401

    def test_get_audit_log_response_structure(self):
        """With a mocked admin JWT, the endpoint returns the correct structure."""
        client, sec_mod, orig_get, orig_verify = self._build_app()

        with patch(
            "api.routes.security.get_memory_log",
            return_value=[{"id": "abc", "event_type": "audit_run",
                           "severity": "INFO", "ts_ns": 1}]
        ), patch("api.middleware.jwt_auth.get_auth_manager") as mock_auth:
            mock_mgr = MagicMock()
            mock_mgr.verify_token.return_value = {"role": "admin", "sub": "a@b.com"}
            mock_auth.return_value = mock_mgr

            resp = client.get(
                "/api/v1/security/audit-log",
                headers={"Authorization": "Bearer fake-admin-token"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "entries" in data
        assert "count" in data
        assert "eu_ai_act" in data

        sec_mod.get_memory_log      = orig_get
        sec_mod.verify_memory_chain = orig_verify

    def test_verify_audit_chain_requires_admin(self):
        client, sec_mod, _, __ = self._build_app()
        resp = client.get("/api/v1/security/audit-log/verify")
        assert resp.status_code in (401, 422)

    def test_verify_audit_chain_structure(self):
        client, sec_mod, orig_get, orig_verify = self._build_app()

        with patch(
            "api.routes.security.verify_memory_chain",
            return_value={"valid": True, "entries_checked": 6,
                          "broken_at": None, "error": None}
        ), patch("api.middleware.jwt_auth.get_auth_manager") as mock_auth:
            mock_mgr = MagicMock()
            mock_mgr.verify_token.return_value = {"role": "admin", "sub": "a@b.com"}
            mock_auth.return_value = mock_mgr

            resp = client.get(
                "/api/v1/security/audit-log/verify",
                headers={"Authorization": "Bearer fake-token"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is True
        assert "algorithm" in data
        assert data["algorithm"] == "SHA-256"

        sec_mod.get_memory_log      = orig_get
        sec_mod.verify_memory_chain = orig_verify

    def test_export_requires_admin(self):
        client, sec_mod, _, __ = self._build_app()
        resp = client.get("/api/v1/security/audit-log/export")
        assert resp.status_code in (401, 422)

    def test_export_content_type(self):
        client, sec_mod, orig_get, orig_verify = self._build_app()

        with patch(
            "api.routes.security.get_memory_log",
            return_value=[{"id": "x", "event_type": "audit_run",
                           "severity": "INFO", "ts_ns": 1, "details": {}}]
        ), patch("api.middleware.jwt_auth.get_auth_manager") as mock_auth:
            mock_mgr = MagicMock()
            mock_mgr.verify_token.return_value = {"role": "admin", "sub": "a@b.com"}
            mock_auth.return_value = mock_mgr

            resp = client.get(
                "/api/v1/security/audit-log/export",
                headers={"Authorization": "Bearer fake-token"},
            )
        assert resp.status_code == 200
        assert "ndjson" in resp.headers.get("content-type", "")

        sec_mod.get_memory_log      = orig_get
        sec_mod.verify_memory_chain = orig_verify


# ═══════════════════════════════════════════════════════════════════════════════
# 8. SpecnazGuard audit wiring
# ═══════════════════════════════════════════════════════════════════════════════

class TestSpecnazGuardAuditWiring(unittest.TestCase):
    """Verify that _dispatch_coalition calls the audit logger."""

    def test_dispatch_calls_log_threat_detected(self):
        """_dispatch_coalition should call log_threat_detected on success,
        and must NOT call log_coalition_activated / activate_guard_coalition.

        K-247 (07.09.2026, audit/findings/K.md) -- this assertion was
        inverted for 9 days: K-180 (29.08.2026, commit b5917cc) deliberately
        removed _dispatch_coalition's call to activate_guard_coalition (a
        real HTTP round-trip that computed a "certainty" score but took no
        actual defensive action -- see the function's own docstring and
        api/middleware/specnaz_guard.py's K-180 comment block). K-180's own
        test file (test_specnaz_guard.py) was updated to match; this
        duplicate/overlapping test in a different file was missed, so it
        kept asserting the pre-K-180 behavior and has been failing ever
        since (confirmed: still fails against a real Postgres-connected
        collection run, not just a local-env skip artifact). Fixed to match
        the intentional, live-verified current behavior instead of
        reverting K-180."""
        spec_path = os.path.join(BASE, "api", "middleware", "specnaz_guard.py")
        spec = importlib.util.spec_from_file_location("specnaz_guard_test", spec_path)
        mod  = importlib.util.module_from_spec(spec)

        mock_client = MagicMock()
        mock_client.activate_guard_coalition = AsyncMock(return_value={
            "guard_id": "g-001", "_transport": "stub", "certainty": 0.5})

        called = {"log_threat": False, "log_coalition": False}

        async def fake_log_threat(actor_ip, path, threat_score, details=None):
            called["log_threat"] = True
            return {}

        async def fake_log_coalition(actor_id, alliance, threat_score,
                                     guard_id, transport):
            called["log_coalition"] = True
            return {}

        sys.modules["api.utils.holomisha_client"] = mock_client
        sys.modules["api.utils.audit_logger"] = MagicMock(
            log_threat_detected=fake_log_threat,
            log_coalition_activated=fake_log_coalition,
        )

        spec.loader.exec_module(mod)

        run(mod._dispatch_coalition(0.7, "/api/v1/optimize", "1.1.1.1"))

        assert called["log_threat"], "log_threat_detected was not called"
        assert not called["log_coalition"], (
            "log_coalition_activated WAS called -- K-180 removed this "
            "call intentionally (real HTTP round-trip, no actual "
            "enforcement action); a real re-wiring of coalition dispatch "
            "should update this assertion deliberately, not silently."
        )
        mock_client.activate_guard_coalition.assert_not_called()

    def test_dispatch_no_crash_on_logger_failure(self):
        """_dispatch_coalition must not propagate exceptions from logger."""
        spec_path = os.path.join(BASE, "api", "middleware", "specnaz_guard.py")
        spec = importlib.util.spec_from_file_location("specnaz_guard_test2", spec_path)
        mod  = importlib.util.module_from_spec(spec)

        mock_client = MagicMock()
        mock_client.activate_guard_coalition = AsyncMock(side_effect=RuntimeError("DB down"))

        async def bad_logger(*a, **kw):
            raise RuntimeError("DB down")

        sys.modules["api.utils.holomisha_client"] = mock_client
        sys.modules["api.utils.audit_logger"] = MagicMock(
            log_threat_detected=bad_logger,
            log_coalition_activated=bad_logger,
        )

        spec.loader.exec_module(mod)

        # Should not raise
        run(mod._dispatch_coalition(0.7, "/api/v1/optimize", "1.1.1.1"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
