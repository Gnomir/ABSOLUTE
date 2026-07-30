"""
Comprehensive tests for behavioral_analytics.py sanitization
and error-handling improvements.

Covers:
- _is_real_number() static helper
- _sanitize_usage_data() edge cases
- _sanitize_baseline() edge cases
- Redis failure resilience in analyze_usage_pattern()
- _check_concurrent_usage() Redis error handling
- _check_temporal_anomaly() bool rejection
- _haversine_distance() near-antipodal safety clamp
- license_key validation
- anomaly score clamping
- _log_anomaly() Redis failure handling

Author: Chief Architect
"""

import json
import math

import pytest
from unittest.mock import AsyncMock

import sys
import os

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from license_server.behavioral_analytics import (  # noqa: E402
    BehavioralAnalyticsEngine,
)


# ====================================================================
# Fixtures
# ====================================================================


@pytest.fixture
def mock_redis():
    redis_mock = AsyncMock()
    redis_mock.get = AsyncMock(return_value=None)
    redis_mock.set = AsyncMock()
    redis_mock.hgetall = AsyncMock(return_value={})
    redis_mock.smembers = AsyncMock(return_value=set())
    redis_mock.lpush = AsyncMock()
    redis_mock.ltrim = AsyncMock()
    return redis_mock


@pytest.fixture
def engine(mock_redis):
    return BehavioralAnalyticsEngine(mock_redis)


# ====================================================================
# _is_real_number
# ====================================================================


class TestIsRealNumber:
    """Verify the _is_real_number static helper rejects bools and
    non-finite values while accepting genuine numbers."""

    @pytest.mark.parametrize(
        "value,expected",
        [
            (0, True),
            (42, True),
            (-1, True),
            (0.0, True),
            (3.14, True),
            (-99.9, True),
            (1e308, True),
            # Must REJECT:
            (True, False),       # bool is subclass of int
            (False, False),
            (float("inf"), False),
            (float("-inf"), False),
            (float("nan"), False),
            ("42", False),       # string
            (None, False),       # NoneType
            ([1], False),        # list
            ({}, False),         # dict
        ],
    )
    def test_is_real_number(self, value, expected):
        assert BehavioralAnalyticsEngine._is_real_number(value) is expected


# ====================================================================
# _sanitize_usage_data
# ====================================================================


class TestSanitizeUsageDataNonDict:
    """Non-dict inputs must return {} and never crash."""

    def test_none_input(self, engine):
        assert engine._sanitize_usage_data(None) == {}

    def test_string_input(self, engine):
        assert engine._sanitize_usage_data("hello") == {}

    def test_list_input(self, engine):
        assert engine._sanitize_usage_data([1, 2, 3]) == {}

    def test_int_input(self, engine):
        assert engine._sanitize_usage_data(42) == {}

    def test_empty_dict(self, engine):
        result = engine._sanitize_usage_data({})
        assert isinstance(result, dict)
        assert "validation_frequency" in result
        assert result["validation_frequency"] == 0.0


class TestSanitizeUsageDataBoolExploit:
    """Bool values must be treated as invalid, not as 0/1."""

    def test_bool_validation_frequency(self, engine):
        result = engine._sanitize_usage_data(
            {"validation_frequency": True}
        )
        assert result["validation_frequency"] == 0.0

    def test_bool_session_duration(self, engine):
        result = engine._sanitize_usage_data(
            {"average_session_duration": False}
        )
        assert result["average_session_duration"] == 0.0

    def test_bool_hardware_changes(self, engine):
        result = engine._sanitize_usage_data(
            {"hardware_changes": True}
        )
        assert result["hardware_changes"] == 0

    def test_bool_api_calls(self, engine):
        result = engine._sanitize_usage_data(
            {"api_calls_per_session": True}
        )
        assert result["api_calls_per_session"] == 0.0

    def test_bool_error_rate(self, engine):
        result = engine._sanitize_usage_data(
            {"error_rate": True}
        )
        assert result["error_rate"] == 0.0

    def test_bool_data_volume(self, engine):
        result = engine._sanitize_usage_data(
            {"data_volume": False}
        )
        assert result["data_volume"] == 0.0

    def test_bool_in_peak_hours(self, engine):
        """True/False in peak_usage_hours must be filtered out."""
        result = engine._sanitize_usage_data(
            {"peak_usage_hours": [True, False, 5, 10]}
        )
        assert result["peak_usage_hours"] == [5, 10]

    def test_bool_hour(self, engine):
        """True/False as hour must be rejected."""
        result = engine._sanitize_usage_data({"hour": True})
        assert "hour" not in result

        result = engine._sanitize_usage_data({"hour": False})
        assert "hour" not in result


class TestSanitizeUsageDataNanInf:
    """NaN and infinity values must be replaced with safe defaults."""

    def test_nan_frequency(self, engine):
        result = engine._sanitize_usage_data(
            {"validation_frequency": float("nan")}
        )
        assert result["validation_frequency"] == 0.0

    def test_inf_frequency(self, engine):
        result = engine._sanitize_usage_data(
            {"validation_frequency": float("inf")}
        )
        assert result["validation_frequency"] == 0.0

    def test_neg_inf_duration(self, engine):
        result = engine._sanitize_usage_data(
            {"average_session_duration": float("-inf")}
        )
        assert result["average_session_duration"] == 0.0

    def test_nan_error_rate(self, engine):
        result = engine._sanitize_usage_data(
            {"error_rate": float("nan")}
        )
        assert result["error_rate"] == 0.0

    def test_inf_data_volume(self, engine):
        result = engine._sanitize_usage_data(
            {"data_volume_processed": float("inf")}
        )
        assert math.isfinite(result["data_volume"])


class TestSanitizeUsageDataNegativeClamping:
    """Negative values where inappropriate must be clamped to 0."""

    def test_negative_frequency(self, engine):
        result = engine._sanitize_usage_data(
            {"validation_frequency": -50}
        )
        assert result["validation_frequency"] == 0.0

    def test_negative_duration(self, engine):
        result = engine._sanitize_usage_data(
            {"average_session_duration": -100}
        )
        assert result["average_session_duration"] == 0.0

    def test_negative_hardware_changes(self, engine):
        result = engine._sanitize_usage_data(
            {"hardware_changes": -5}
        )
        assert result["hardware_changes"] == 0

    def test_negative_api_calls(self, engine):
        result = engine._sanitize_usage_data(
            {"api_calls_per_session": -100}
        )
        assert result["api_calls_per_session"] == 0.0

    def test_negative_data_volume(self, engine):
        result = engine._sanitize_usage_data(
            {"data_volume": -999}
        )
        assert result["data_volume"] == 0.0

    def test_negative_error_rate(self, engine):
        result = engine._sanitize_usage_data(
            {"error_rate": -0.5}
        )
        assert result["error_rate"] == 0.0


class TestSanitizeUsageDataUpperBounds:
    """Extremely large values must be clamped to configured max."""

    def test_frequency_clamped(self, engine):
        result = engine._sanitize_usage_data(
            {"validation_frequency": 1_000_000}
        )
        assert result[
            "validation_frequency"
        ] == engine._MAX_VALIDATION_FREQUENCY

    def test_duration_clamped(self, engine):
        result = engine._sanitize_usage_data(
            {"average_session_duration": 200_000}
        )
        assert result[
            "average_session_duration"
        ] == engine._MAX_SESSION_DURATION

    def test_api_calls_clamped(self, engine):
        result = engine._sanitize_usage_data(
            {"api_calls_per_session": 500_000}
        )
        assert result[
            "api_calls_per_session"
        ] == engine._MAX_API_CALLS_PER_SESSION

    def test_data_volume_clamped(self, engine):
        result = engine._sanitize_usage_data(
            {"data_volume": 5_000_000}
        )
        assert result["data_volume"] == engine._MAX_DATA_VOLUME

    def test_hardware_changes_clamped(self, engine):
        result = engine._sanitize_usage_data(
            {"hardware_changes": 9999}
        )
        assert result[
            "hardware_changes"
        ] == engine._MAX_HARDWARE_CHANGES

    def test_error_rate_clamped_above_one(self, engine):
        result = engine._sanitize_usage_data(
            {"error_rate": 2.0}
        )
        assert result["error_rate"] == 1.0

    def test_error_rate_exactly_one(self, engine):
        result = engine._sanitize_usage_data(
            {"error_rate": 1.0}
        )
        assert result["error_rate"] == 1.0


class TestSanitizeUsageDataListBounds:
    """Unbounded lists must be capped."""

    def test_peak_hours_capped(self, engine):
        hours = list(range(24)) + [0, 1]  # 26 entries, some dupes
        result = engine._sanitize_usage_data(
            {"peak_usage_hours": hours}
        )
        assert len(result["peak_usage_hours"]) <= engine._MAX_PEAK_HOURS

    def test_geo_locations_capped(self, engine):
        locs = [{"lat": 0, "lon": 0}] * 200
        result = engine._sanitize_usage_data(
            {"geographic_locations": locs}
        )
        assert len(result["geographic_locations"]) <= engine._MAX_GEO_LOCATIONS

    def test_peak_hours_non_list(self, engine):
        result = engine._sanitize_usage_data(
            {"peak_usage_hours": "not a list"}
        )
        assert result["peak_usage_hours"] == []

    def test_geo_locations_non_list(self, engine):
        result = engine._sanitize_usage_data(
            {"geographic_locations": 42}
        )
        assert result["geographic_locations"] == []

    def test_peak_hours_invalid_entries(self, engine):
        result = engine._sanitize_usage_data(
            {"peak_usage_hours": [25, -1, 1.5, "3", None, 12, True]}
        )
        assert result["peak_usage_hours"] == [12]


class TestSanitizeUsageDataGeographicCoordinates:
    """Invalid coordinates must be rejected; valid ones preserved."""

    def test_valid_location(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lat": 40.7128, "lon": -74.006}}
        )
        assert result["location"]["lat"] == pytest.approx(40.7128)
        assert result["location"]["lon"] == pytest.approx(-74.006)

    def test_invalid_lat_out_of_range(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lat": 91, "lon": 0}}
        )
        assert "location" not in result

    def test_invalid_lon_out_of_range(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lat": 0, "lon": 181}}
        )
        assert "location" not in result

    def test_nan_lat(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lat": float("nan"), "lon": 0}}
        )
        assert "location" not in result

    def test_inf_lon(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lat": 0, "lon": float("inf")}}
        )
        assert "location" not in result

    def test_missing_lat(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lon": 0}}
        )
        assert "location" not in result

    def test_missing_lon(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lat": 0}}
        )
        assert "location" not in result

    def test_location_not_dict(self, engine):
        result = engine._sanitize_usage_data(
            {"location": "New York"}
        )
        assert "location" not in result

    def test_boundary_lat_90(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lat": 90, "lon": 0}}
        )
        assert result["location"]["lat"] == 90.0

    def test_boundary_lon_180(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lat": 0, "lon": 180}}
        )
        assert result["location"]["lon"] == 180.0

    def test_negative_lon_valid(self, engine):
        result = engine._sanitize_usage_data(
            {"location": {"lat": 0, "lon": -180}}
        )
        assert result["location"]["lon"] == -180.0

    def test_geo_locations_mixed_valid_invalid(self, engine):
        result = engine._sanitize_usage_data({
            "geographic_locations": [
                {"lat": 40.7128, "lon": -74.006},   # valid
                {"lat": 999, "lon": 0},               # invalid lat
                {"lat": 0, "lon": 0},                  # valid
                {"lat": float("nan"), "lon": 0},       # invalid nan
                {"not": "a location dict"},             # missing keys
            ]
        })
        assert len(result["geographic_locations"]) == 2

    def test_data_volume_alias(self, engine):
        """data_volume_processed should be mapped to data_volume."""
        result = engine._sanitize_usage_data(
            {"data_volume_processed": 500}
        )
        assert result["data_volume"] == 500.0

    def test_data_volume_preferred_over_processed(self, engine):
        """If both keys present, data_volume takes priority."""
        result = engine._sanitize_usage_data({
            "data_volume": 100,
            "data_volume_processed": 200,
        })
        assert result["data_volume"] == 100.0


# ====================================================================
# _sanitize_baseline
# ====================================================================


class TestSanitizeBaselineNonDict:
    """Non-dict baselines must return {} (treated as empty)."""

    def test_none_input(self, engine):
        assert engine._sanitize_baseline(None) == {}

    def test_string_input(self, engine):
        assert engine._sanitize_baseline("corrupt") == {}

    def test_list_input(self, engine):
        assert engine._sanitize_baseline([1, 2]) == {}

    def test_empty_dict(self, engine):
        result = engine._sanitize_baseline({})
        assert isinstance(result, dict)
        # All fields should have safe defaults
        assert result["avg_frequency"] == 0
        assert result["std_frequency"] == 0
        assert result["locations"] == []
        assert result["frequencies"] == []


class TestSanitizeBaselineScalarFields:
    """NaN/inf in scalar baseline fields must be replaced with defaults."""

    def test_nan_avg_frequency(self, engine):
        result = engine._sanitize_baseline(
            {"avg_frequency": float("nan")}
        )
        assert result["avg_frequency"] == 0

    def test_inf_std_frequency(self, engine):
        result = engine._sanitize_baseline(
            {"std_frequency": float("inf")}
        )
        assert result["std_frequency"] == 0

    def test_nan_avg_volume(self, engine):
        result = engine._sanitize_baseline(
            {"avg_volume": float("nan")}
        )
        assert result["avg_volume"] == 0

    def test_nan_avg_error_rate(self, engine):
        result = engine._sanitize_baseline(
            {"avg_error_rate": float("nan")}
        )
        assert result["avg_error_rate"] == 0

    def test_valid_values_preserved(self, engine):
        result = engine._sanitize_baseline({
            "avg_frequency": 42.5,
            "std_frequency": 3.14,
            "avg_volume": 100,
            "avg_error_rate": 0.05,
        })
        assert result["avg_frequency"] == pytest.approx(42.5)
        assert result["std_frequency"] == pytest.approx(3.14)
        assert result["avg_volume"] == 100
        assert result["avg_error_rate"] == pytest.approx(0.05)

    def test_missing_keys_get_defaults(self, engine):
        result = engine._sanitize_baseline({})
        assert result["avg_frequency"] == 0
        assert result["std_frequency"] == 0
        assert result["avg_volume"] == 0
        assert result["avg_error_rate"] == 0


class TestSanitizeBaselineHardwareChanges:
    """hardware_changes must always be a non-negative int."""

    def test_int_preserved(self, engine):
        result = engine._sanitize_baseline({"hardware_changes": 5})
        assert result["hardware_changes"] == 5
        assert isinstance(result["hardware_changes"], int)

    def test_float_converted_to_int(self, engine):
        result = engine._sanitize_baseline({"hardware_changes": 3.7})
        assert result["hardware_changes"] == 3
        assert isinstance(result["hardware_changes"], int)

    def test_negative_clamped(self, engine):
        result = engine._sanitize_baseline({"hardware_changes": -5})
        assert result["hardware_changes"] == 0

    def test_oversized_clamped(self, engine):
        result = engine._sanitize_baseline({"hardware_changes": 9999})
        assert result["hardware_changes"] == engine._MAX_HARDWARE_CHANGES

    def test_nan_replaced(self, engine):
        result = engine._sanitize_baseline(
            {"hardware_changes": float("nan")}
        )
        assert result["hardware_changes"] == 0

    def test_bool_rejected(self, engine):
        result = engine._sanitize_baseline({"hardware_changes": True})
        assert result["hardware_changes"] == 0

    def test_missing_key_default(self, engine):
        result = engine._sanitize_baseline({})
        assert result["hardware_changes"] == 0


class TestSanitizeBaselineListFields:
    """Time-series lists must have invalid elements removed and be
    capped at _MAX_BASELINE_SAMPLES."""

    def test_frequencies_with_nan_inf(self, engine):
        result = engine._sanitize_baseline({
            "frequencies": [10, float("nan"), 20, float("inf"), 30]
        })
        assert result["frequencies"] == [10, 20, 30]

    def test_volumes_with_invalid(self, engine):
        result = engine._sanitize_baseline({
            "volumes": [1, float("nan"), 2, True, 3]
        })
        assert result["volumes"] == [1, 2, 3]

    def test_error_rates_with_invalid(self, engine):
        result = engine._sanitize_baseline({
            "error_rates": [0.1, float("inf"), 0.2, False, 0.3]
        })
        assert result["error_rates"] == pytest.approx([0.1, 0.2, 0.3])

    def test_non_list_replaced_with_empty(self, engine):
        result = engine._sanitize_baseline({
            "frequencies": "not a list",
            "volumes": 42,
            "error_rates": None,
        })
        assert result["frequencies"] == []
        assert result["volumes"] == []
        assert result["error_rates"] == []

    def test_list_capped_to_max_samples(self, engine):
        huge = list(range(engine._MAX_BASELINE_SAMPLES + 500))
        result = engine._sanitize_baseline({"frequencies": huge})
        assert len(result["frequencies"]) == engine._MAX_BASELINE_SAMPLES

    def test_missing_list_defaults_empty(self, engine):
        result = engine._sanitize_baseline({})
        assert result["frequencies"] == []
        assert result["volumes"] == []
        assert result["error_rates"] == []


class TestSanitizeBaselineHours:
    """Hours lists must contain only valid ints in [0, 23]."""

    def test_valid_hours(self, engine):
        result = engine._sanitize_baseline({"hours": [0, 12, 23]})
        assert result["hours"] == [0, 12, 23]

    def test_invalid_hours_filtered(self, engine):
        result = engine._sanitize_baseline({
            "hours": [25, -1, 12, True, 5.5, None, 8]
        })
        assert result["hours"] == [12, 8]

    def test_peak_hours_capped(self, engine):
        result = engine._sanitize_baseline({
            "peak_hours": list(range(24)) + [0]
        })
        assert len(result["peak_hours"]) <= engine._MAX_PEAK_HOURS

    def test_peak_hours_non_list(self, engine):
        result = engine._sanitize_baseline({"peak_hours": "bad"})
        assert result["peak_hours"] == []

    def test_hours_non_list(self, engine):
        result = engine._sanitize_baseline({"hours": 42})
        assert result["hours"] == []


class TestSanitizeBaselineLocations:
    """Location dicts must have valid lat/lon and be capped."""

    def test_valid_locations(self, engine):
        result = engine._sanitize_baseline({
            "locations": [
                {"lat": 40.7128, "lon": -74.006},
                {"lat": 51.5074, "lon": -0.1278},
            ]
        })
        assert len(result["locations"]) == 2

    def test_invalid_coords_rejected(self, engine):
        result = engine._sanitize_baseline({
            "locations": [
                {"lat": 91, "lon": 0},
                {"lat": 0, "lon": 181},
                {"lat": float("nan"), "lon": 0},
                {"lat": 40.7128, "lon": -74.006},  # valid
            ]
        })
        assert len(result["locations"]) == 1

    def test_locations_capped(self, engine):
        locs = [{"lat": 0, "lon": i} for i in range(60)]
        result = engine._sanitize_baseline({"locations": locs})
        assert len(result["locations"]) <= engine._MAX_BASELINE_LOCATIONS

    def test_locations_non_list(self, engine):
        result = engine._sanitize_baseline({"locations": "bad"})
        assert result["locations"] == []

    def test_location_missing_keys(self, engine):
        result = engine._sanitize_baseline({
            "locations": [{"not_lat": 0, "not_lon": 0}]
        })
        assert result["locations"] == []


class TestSanitizeBaselineTimestamps:
    """Timestamps should be preserved if present."""

    def test_timestamps_preserved(self, engine):
        ts = "2026-04-22T12:00:00"
        result = engine._sanitize_baseline({
            "created_at": ts,
            "updated_at": ts,
        })
        assert result["created_at"] == ts
        assert result["updated_at"] == ts

    def test_no_timestamps_if_absent(self, engine):
        result = engine._sanitize_baseline({})
        assert "created_at" not in result
        assert "updated_at" not in result


class TestSanitizeBaselineCorruptedRedisData:
    """Simulate various forms of corrupted Redis data."""

    def test_deeply_corrupted_baseline(self, engine):
        """All fields invalid — should return safe defaults."""
        result = engine._sanitize_baseline({
            "avg_frequency": float("nan"),
            "std_frequency": float("inf"),
            "avg_volume": "not a number",
            "avg_error_rate": True,
            "hardware_changes": -999,
            "frequencies": [1, float("nan"), float("inf"), True, "bad"],
            "volumes": None,
            "error_rates": "corrupt",
            "hours": [25, True, -1],
            "peak_hours": [99, False],
            "locations": [
                {"lat": 999, "lon": 0},
                "not a dict",
            ],
        })
        assert result["avg_frequency"] == 0
        assert result["std_frequency"] == 0
        assert result["avg_volume"] == 0
        assert result["avg_error_rate"] == 0
        assert result["hardware_changes"] == 0
        assert result["frequencies"] == [1]
        assert result["volumes"] == []
        assert result["error_rates"] == []
        assert result["hours"] == []
        assert result["peak_hours"] == []
        assert result["locations"] == []

    def test_baseline_with_extra_keys_ignored(self, engine):
        """Extra keys not in the schema are silently dropped."""
        result = engine._sanitize_baseline({
            "avg_frequency": 10,
            "unknown_key": "should be dropped",
        })
        assert "unknown_key" not in result
        assert result["avg_frequency"] == 10


# ====================================================================
# license_key validation in analyze_usage_pattern
# ====================================================================


class TestLicenseKeyValidation:
    """Invalid license keys must be rejected with a safe response."""

    @pytest.mark.asyncio
    async def test_none_license_key(self, engine):
        result = await engine.analyze_usage_pattern(None, {})
        assert result["status"] == "invalid_license_key"
        assert result["anomaly_score"] == 0.0

    @pytest.mark.asyncio
    async def test_empty_license_key(self, engine):
        result = await engine.analyze_usage_pattern("", {})
        assert result["status"] == "invalid_license_key"

    @pytest.mark.asyncio
    async def test_whitespace_license_key(self, engine):
        result = await engine.analyze_usage_pattern("   ", {})
        assert result["status"] == "invalid_license_key"

    @pytest.mark.asyncio
    async def test_int_license_key(self, engine):
        result = await engine.analyze_usage_pattern(12345, {})
        assert result["status"] == "invalid_license_key"

    @pytest.mark.asyncio
    async def test_overlength_license_key(self, engine):
        result = await engine.analyze_usage_pattern("x" * 300, {})
        assert result["status"] == "invalid_license_key"

    @pytest.mark.asyncio
    async def test_valid_license_key_accepted(self, engine, mock_redis):
        mock_redis.get.return_value = None
        result = await engine.analyze_usage_pattern("ABS-ENT-2026-TEST", {})
        assert result["status"] != "invalid_license_key"


# ====================================================================
# Redis failure resilience
# ====================================================================


class TestRedisFailureResilience:
    """All Redis failure points must be handled gracefully."""

    @pytest.mark.asyncio
    async def test_redis_get_failure_returns_fallback(
        self, engine, mock_redis
    ):
        mock_redis.get.side_effect = Exception("Connection refused")
        result = await engine.analyze_usage_pattern("key", {})
        assert result["status"] == "fallback_mode"
        assert result["anomaly_score"] == 0.0

    @pytest.mark.asyncio
    async def test_redis_set_failure_during_baseline_init(
        self, engine, mock_redis
    ):
        mock_redis.get.return_value = None  # no baseline
        mock_redis.set.side_effect = Exception("Write failed")
        # Should NOT crash — just log the error
        result = await engine.analyze_usage_pattern("key", {})
        assert result["status"] == "baseline_building"

    @pytest.mark.asyncio
    async def test_redis_set_failure_during_baseline_update(
        self, engine, mock_redis
    ):
        baseline = {"avg_frequency": 10, "std_frequency": 2}
        mock_redis.get.return_value = json.dumps(baseline)
        mock_redis.set.side_effect = Exception("Write failed")
        # Should NOT crash — return analysis results anyway
        result = await engine.analyze_usage_pattern("key", {})
        assert "anomaly_score" in result

    @pytest.mark.asyncio
    async def test_concurrent_usage_redis_failure(
        self, engine, mock_redis
    ):
        baseline = {"avg_frequency": 10, "std_frequency": 2}
        mock_redis.get.return_value = json.dumps(baseline)
        mock_redis.smembers.side_effect = Exception("Redis down")
        # Should NOT crash — _check_concurrent_usage catches it
        result = await engine.analyze_usage_pattern("key", {})
        assert "anomaly_score" in result

    @pytest.mark.asyncio
    async def test_log_anomaly_redis_failure(
        self, engine, mock_redis
    ):
        """If lpush/ltrim fail, the main flow must continue."""
        baseline = {
            "avg_frequency": 100,
            "std_frequency": 5,
            "locations": [{"lat": 0, "lon": 0}],
        }
        mock_redis.get.return_value = json.dumps(baseline)
        mock_redis.lpush.side_effect = Exception("lpush failed")
        # This should trigger a high anomaly score (frequency spike)
        # and _log_anomaly should handle the lpush failure
        result = await engine.analyze_usage_pattern(
            "key", {"validation_frequency": 200}
        )
        assert "anomaly_score" in result


# ====================================================================
# _check_temporal_anomaly bool rejection
# ====================================================================


class TestTemporalAnomalyBoolRejection:
    """Bool values for current_hour must be rejected."""

    def test_bool_true_rejected(self, engine):
        result = engine._check_temporal_anomaly(
            {"peak_hours": [1, 2, 3]},
            {"hour": True},
        )
        assert result == 0.0

    def test_bool_false_rejected(self, engine):
        result = engine._check_temporal_anomaly(
            {"peak_hours": [0, 1, 2]},
            {"hour": False},
        )
        assert result == 0.0

    def test_valid_int_accepted(self, engine):
        result = engine._check_temporal_anomaly(
            {"peak_hours": [1, 2, 3]},
            {"hour": 1},
        )
        assert result == 0.0  # hour is in peak_hours


# ====================================================================
# _haversine_distance near-antipodal clamp
# ====================================================================


class TestHaversineAntipodalClamp:
    """Near-antipodal points must not cause domain error."""

    def test_same_point(self, engine):
        d = engine._haversine_distance(0, 0, 0, 0)
        assert d == pytest.approx(0, abs=1)

    def test_antipodal(self, engine):
        """Antipodal points should return ~20,015 km (half Earth)."""
        d = engine._haversine_distance(0, 0, 0, 180)
        assert d == pytest.approx(20_015_086, rel=0.01)

    def test_near_antipodal_no_crash(self, engine):
        """Near-antipodal — must not raise math domain error."""
        d = engine._haversine_distance(0, 0, 0.0001, 179.9999)
        assert d > 10_000_000  # should be a very large distance

    def test_known_distance(self, engine):
        """NYC to London is ~5,570 km."""
        d = engine._haversine_distance(
            40.7128, -74.0060, 51.5074, -0.1278
        )
        assert d == pytest.approx(5_570_000, rel=0.02)


# ====================================================================
# Anomaly score clamping
# ====================================================================


class TestAnomalyScoreClamping:
    """The final anomaly score must always be in [0.0, 1.0]."""

    @pytest.mark.asyncio
    async def test_score_never_exceeds_one(self, engine, mock_redis):
        """Even with multiple high anomaly dimensions, score <= 1.0."""
        baseline = {
            "avg_frequency": 10,
            "std_frequency": 1,
            "locations": [{"lat": 0, "lon": 0}],
            "peak_hours": [1],
            "avg_volume": 10,
            "hardware_changes": 0,
        }
        mock_redis.get.return_value = json.dumps(baseline)
        mock_redis.smembers.return_value = {"s1", "s2", "s3"}

        result = await engine.analyze_usage_pattern("key", {
            "validation_frequency": 10000,
            "location": {"lat": -90, "lon": 180},
            "hardware_changes": 999,
            "hour": 23,
            "data_volume": 999999,
            "error_rate": 1.0,
        })
        assert 0.0 <= result["anomaly_score"] <= 1.0


# ====================================================================
# _check_hardware_anomaly graded scoring
# ====================================================================


class TestHardwareAnomalyGradedScoring:
    """Hardware anomaly should use graduated scoring, not binary."""

    def test_no_change(self, engine):
        assert engine._check_hardware_anomaly(
            {"hardware_changes": 5}, {"hardware_changes": 5}
        ) == 0.0

    def test_decrease(self, engine):
        assert engine._check_hardware_anomaly(
            {"hardware_changes": 5}, {"hardware_changes": 3}
        ) == 0.0

    def test_single_change(self, engine):
        assert engine._check_hardware_anomaly(
            {"hardware_changes": 0}, {"hardware_changes": 1}
        ) == 0.4

    def test_few_changes(self, engine):
        assert engine._check_hardware_anomaly(
            {"hardware_changes": 0}, {"hardware_changes": 3}
        ) == 0.7

    def test_many_changes(self, engine):
        assert engine._check_hardware_anomaly(
            {"hardware_changes": 0}, {"hardware_changes": 10}
        ) == 1.0


# ====================================================================
# _is_real_number edge cases
# ====================================================================


class TestIsRealNumberEdgeCases:
    """Additional edge cases for the static helper."""

    def test_large_int(self):
        assert BehavioralAnalyticsEngine._is_real_number(2**62) is True

    def test_large_float(self):
        assert BehavioralAnalyticsEngine._is_real_number(1e300) is True

    def test_negative_zero(self):
        assert BehavioralAnalyticsEngine._is_real_number(-0.0) is True

    def test_very_small_float(self):
        assert BehavioralAnalyticsEngine._is_real_number(1e-300) is True

    def test_complex_number(self):
        assert BehavioralAnalyticsEngine._is_real_number(1 + 2j) is False

    def test_decimal_type(self):
        from decimal import Decimal
        assert BehavioralAnalyticsEngine._is_real_number(
            Decimal("3.14")
        ) is False  # Decimal is not int/float

    def test_numpy_like(self):
        """Objects that aren't int/float are rejected."""
        assert BehavioralAnalyticsEngine._is_real_number(b"1") is False
