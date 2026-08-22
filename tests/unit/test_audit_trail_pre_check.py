# -*- coding: utf-8 -*-
"""
Tests for core/audit_trail_pre_check.py -- Etap 6.6 (docs/roadmaps/
ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md), ALCOA+ Audit Trail
Pre-Check against the real text of 21 CFR Part 11 Section 11.10(e).
"""
import pytest

from core.audit_trail_pre_check import (
    NoRecordsSubmitted,
    TooManyRecords,
    check_audit_trail_markers,
)


class TestAllMarkersPresent:
    def test_well_formed_log_record_finds_all_4_markers(self):
        records = [
            {
                "user_id": "u-42",
                "timestamp": "2026-08-22T10:00:00Z",
                "action": "create",
                "record_id": "rec-1",
                "old_value": None,
                "new_value": {"status": "draft"},
            },
        ]
        result = check_audit_trail_markers(records)
        assert result.n_records_analyzed == 1
        assert result.markers["attributable"].found is True
        assert "user_id" in result.markers["attributable"].matched_keys
        assert result.markers["contemporaneous_timestamp"].found is True
        assert result.markers["action_recorded"].found is True
        assert result.markers["append_only_signal"].found is True
        assert "old_value" in result.markers["append_only_signal"].matched_keys


class TestMissingMarkers:
    def test_bare_log_record_missing_attribution_and_change_tracking(self):
        records = [{"msg": "something happened", "when": "yesterday"}]
        result = check_audit_trail_markers(records)
        assert result.markers["attributable"].found is False
        assert result.markers["attributable"].matched_keys == []
        assert result.markers["append_only_signal"].found is False

    def test_note_cites_11_10_e(self):
        records = [{"msg": "x"}]
        result = check_audit_trail_markers(records)
        for marker in result.markers.values():
            assert "11.10(e)" in marker.note


class TestSchemaConsistency:
    def test_identical_schema_across_records_is_consistent(self):
        records = [
            {"user_id": "u1", "timestamp": "t1", "action": "create"},
            {"user_id": "u2", "timestamp": "t2", "action": "modify"},
        ]
        result = check_audit_trail_markers(records)
        assert result.schema_consistent is True
        assert result.inconsistent_record_indices == []

    def test_divergent_schema_flagged_with_index(self):
        records = [
            {"user_id": "u1", "timestamp": "t1", "action": "create"},
            {"user_id": "u2", "timestamp": "t2"},  # missing "action"
        ]
        result = check_audit_trail_markers(records)
        assert result.schema_consistent is False
        assert result.inconsistent_record_indices == [1]


class TestInputValidation:
    def test_empty_list_rejected(self):
        with pytest.raises(NoRecordsSubmitted):
            check_audit_trail_markers([])

    def test_too_many_records_rejected(self):
        with pytest.raises(TooManyRecords):
            check_audit_trail_markers([{"a": 1}] * 1001)


class TestKeyMatchingIsTokenBasedCaseInsensitive:
    def test_prefixed_and_uppercase_keys_still_match(self):
        records = [{"Operator_User_ID": "u1", "EVENT_TIMESTAMP": "t1"}]
        result = check_audit_trail_markers(records)
        assert result.markers["attributable"].found is True
        assert result.markers["contemporaneous_timestamp"].found is True

    def test_camelcase_keys_also_match(self):
        records = [{"createdBy": "u1", "eventTimestamp": "t1"}]
        result = check_audit_trail_markers(records)
        assert result.markers["attributable"].found is True
        assert result.markers["contemporaneous_timestamp"].found is True


class TestUnrelatedFieldsDoNotFalsePositive:
    """Regression test for a real, empirically-confirmed false-positive:
    a login/HTTP-access record with password_hash/user_agent/event_id
    (nothing to do with WHO changed WHAT in a data record) previously
    scored 3/4 markers "found" under naive substring matching."""

    def test_http_access_log_fields_do_not_trigger_markers(self):
        records = [{
            "password_hash": "abc123",
            "user_agent": "Mozilla/5.0",
            "event_id": "evt-9",
        }]
        result = check_audit_trail_markers(records)
        assert result.markers["attributable"].found is False
        assert result.markers["action_recorded"].found is False
        assert result.markers["append_only_signal"].found is False

    def test_transaction_id_does_not_trigger_action_recorded(self):
        """"action" as a raw substring is inside "transaction" -- token
        matching must not conflate the two."""
        records = [{"transaction_id": "tx-1"}]
        result = check_audit_trail_markers(records)
        assert result.markers["action_recorded"].found is False
