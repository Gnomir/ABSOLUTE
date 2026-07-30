"""
A.B.S.O.L.U.T.E. License Server - Behavioral Analytics Engine
AI-powered anomaly detection for license usage patterns

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Detect piracy through usage pattern analysis
"""

import statistics
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
from collections import Counter
import redis.asyncio as redis
import json
import math
import logging

logger = logging.getLogger(__name__)


@dataclass
class UsagePattern:
    """Usage pattern metrics for a license"""
    license_key: str
    validation_frequency: float  # validations per hour
    average_session_duration: float  # seconds
    peak_usage_hours: List[int]  # 0-23
    geographic_locations: List[Dict]
    hardware_changes: int
    api_calls_per_session: float
    data_volume_processed: float  # MB
    error_rate: float  # 0-1
    last_seen: datetime


class BehavioralAnalyticsEngine:
    """
    AI-powered behavioral analytics for license monitoring

    Detects:
    - Unusual validation patterns
    - Geographic anomalies
    - Hardware change patterns
    - API usage anomalies
    - Data volume spikes
    - Time-of-day anomalies
    - Concurrent usage detection

    Scoring:
    - 0.0-0.3: Normal behavior
    - 0.3-0.6: Slightly unusual (monitor)
    - 0.6-0.8: Suspicious (challenge)
    - 0.8-1.0: Highly suspicious (block)
    """

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.baseline_period_days = 30
        self.alert_threshold = 0.7

    # ------------------------------------------------------------------
    # BUG #8 FIX: Input validation / sanitization
    # ------------------------------------------------------------------
    # Constraints derived from the UsagePattern dataclass and physical
    # limits.  Any value that falls outside these bounds is either
    # clamped (for minor overshoot) or discarded (for absurd values
    # like inf / NaN).  This prevents baseline poisoning attacks
    # where an attacker submits extreme values to corrupt the
    # anomaly-detection baseline.
    # ------------------------------------------------------------------

    # Upper bounds for numeric fields
    _MAX_VALIDATION_FREQUENCY = 10_000   # per hour – far beyond legit use
    _MAX_SESSION_DURATION = 86400        # 24 h in seconds
    _MAX_API_CALLS_PER_SESSION = 100_000
    _MAX_DATA_VOLUME = 1_000_000        # MB
    _MAX_HARDWARE_CHANGES = 1000
    _MAX_PEAK_HOURS = 24                 # at most 24 hours in a day
    _MAX_GEO_LOCATIONS = 100             # cap per submission
    _MAX_BASELINE_LOCATIONS = 50         # cap in stored baseline
    _MAX_LICENSE_KEY_LEN = 256           # prevent absurdly long keys
    _MAX_BASELINE_SAMPLES = 1000         # cap for baseline time-series lists

    @staticmethod
    def _is_real_number(value) -> bool:
        """Check *value* is a genuine int/float (not bool) and finite."""
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        )

    def _sanitize_usage_data(self, raw: Dict) -> Dict:
        """
        Sanitize and validate raw usage data before it enters the
        analytics pipeline.

        Returns a new dict with every field clamped to sane bounds
        and invalid entries removed.  Never raises – invalid values
        are replaced with safe defaults so the pipeline continues.

        Handles: bool exploits (bool is subclass of int), NaN/inf
        values, negative numbers where inappropriate, extremely
        large numeric values, invalid geographic coordinates,
        malformed data structures, and unbounded list lengths.
        """
        if not isinstance(raw, dict):
            logger.warning(
                "_sanitize_usage_data received non-dict: %s",
                type(raw).__name__
            )
            return {}

        clean: Dict = {}

        # --- validation_frequency: non-negative, finite, bounded ---
        freq = raw.get("validation_frequency", 0)
        if not self._is_real_number(freq):
            freq = 0
        clean["validation_frequency"] = max(
            0.0, min(float(freq), self._MAX_VALIDATION_FREQUENCY)
        )

        # --- average_session_duration: non-negative, finite, bounded ---
        dur = raw.get("average_session_duration", 0)
        if not self._is_real_number(dur):
            dur = 0
        clean["average_session_duration"] = max(
            0.0, min(float(dur), self._MAX_SESSION_DURATION)
        )

        # --- peak_usage_hours: list of ints in [0, 23], bounded length ---
        raw_hours = raw.get("peak_usage_hours", [])
        if isinstance(raw_hours, list):
            clean["peak_usage_hours"] = [
                h for h in raw_hours
                if (isinstance(h, int)
                    and not isinstance(h, bool)
                    and 0 <= h <= 23)
            ][:self._MAX_PEAK_HOURS]
        else:
            clean["peak_usage_hours"] = []

        # --- hour: int in [0, 23] ---
        hour = raw.get("hour")
        if (isinstance(hour, int)
                and not isinstance(hour, bool)
                and 0 <= hour <= 23):
            clean["hour"] = hour

        # --- location: dict with lat in [-90,90], lon in [-180,180] ---
        loc = raw.get("location")
        if isinstance(loc, dict):
            lat = loc.get("lat")
            lon = loc.get("lon")
            if (self._is_real_number(lat)
                    and self._is_real_number(lon)
                    and -90 <= lat <= 90 and -180 <= lon <= 180):
                clean["location"] = {"lat": float(lat), "lon": float(lon)}

        # --- geographic_locations: list of valid location dicts, bounded ---
        raw_locs = raw.get("geographic_locations", [])
        if isinstance(raw_locs, list):
            valid_locs = []
            for gloc in raw_locs[:self._MAX_GEO_LOCATIONS]:
                if isinstance(gloc, dict):
                    lat = gloc.get("lat")
                    lon = gloc.get("lon")
                    if (self._is_real_number(lat)
                            and self._is_real_number(lon)
                            and -90 <= lat <= 90 and -180 <= lon <= 180):
                        valid_locs.append(
                            {"lat": float(lat), "lon": float(lon)}
                        )
            clean["geographic_locations"] = valid_locs
        else:
            clean["geographic_locations"] = []

        # --- hardware_changes: non-negative int, bounded ---
        hw = raw.get("hardware_changes", 0)
        if not self._is_real_number(hw):
            hw = 0
        clean["hardware_changes"] = int(
            max(0, min(hw, self._MAX_HARDWARE_CHANGES))
        )

        # --- api_calls_per_session: non-negative, finite, bounded ---
        api = raw.get("api_calls_per_session", 0)
        if not self._is_real_number(api):
            api = 0
        clean["api_calls_per_session"] = max(
            0.0, min(float(api), self._MAX_API_CALLS_PER_SESSION)
        )

        # --- data_volume: non-negative, finite, bounded ---
        vol = raw.get("data_volume", raw.get("data_volume_processed", 0))
        if not self._is_real_number(vol):
            vol = 0
        clean["data_volume"] = max(
            0.0, min(float(vol), self._MAX_DATA_VOLUME)
        )

        # --- error_rate: float in [0.0, 1.0] ---
        er = raw.get("error_rate", 0)
        if not self._is_real_number(er):
            er = 0
        clean["error_rate"] = max(0.0, min(float(er), 1.0))

        return clean

    def _sanitize_baseline(self, baseline: Dict) -> Dict:
        """
        Sanitize a baseline dict loaded from Redis.

        Baseline data is deserialized from JSON which means numeric
        fields could contain NaN / inf if the store was somehow
        corrupted.  This method clamps or replaces such values so
        downstream anomaly checks never crash on non-finite numbers.
        """
        if not isinstance(baseline, dict):
            logger.warning(
                "_sanitize_baseline: non-dict baseline discarded"
            )
            return {}

        clean_base: Dict = {}

        # Scalar numeric fields – must be finite
        for key, default in (
            ("avg_frequency", 0),
            ("std_frequency", 0),
            ("avg_volume", 0),
            ("avg_error_rate", 0),
        ):
            val = baseline.get(key, default)
            if self._is_real_number(val):
                clean_base[key] = float(val) if isinstance(val, float) else val
            else:
                clean_base[key] = default

        # hardware_changes – must be a non-negative int
        hw_val = baseline.get("hardware_changes", 0)
        if self._is_real_number(hw_val):
            clean_base["hardware_changes"] = int(
                max(0, min(hw_val, self._MAX_HARDWARE_CHANGES))
            )
        else:
            clean_base["hardware_changes"] = 0

        # List fields – must be lists, elements finite, bounded
        for key in ("frequencies", "volumes", "error_rates"):
            raw_list = baseline.get(key, [])
            if isinstance(raw_list, list):
                clean_base[key] = [
                    v for v in raw_list
                    if self._is_real_number(v)
                ][:self._MAX_BASELINE_SAMPLES]
            else:
                clean_base[key] = []

        # Hours list – ints in [0, 23]
        raw_hours = baseline.get("hours", [])
        if isinstance(raw_hours, list):
            clean_base["hours"] = [
                h for h in raw_hours
                if (isinstance(h, int)
                    and not isinstance(h, bool)
                    and 0 <= h <= 23)
            ]
        else:
            clean_base["hours"] = []

        # Peak hours – ints in [0, 23]
        raw_peak = baseline.get("peak_hours", [])
        if isinstance(raw_peak, list):
            clean_base["peak_hours"] = [
                h for h in raw_peak
                if (isinstance(h, int)
                    and not isinstance(h, bool)
                    and 0 <= h <= 23)
            ][:self._MAX_PEAK_HOURS]
        else:
            clean_base["peak_hours"] = []

        # Locations – list of valid dicts
        raw_locs = baseline.get("locations", [])
        if isinstance(raw_locs, list):
            valid = []
            for loc in raw_locs[:self._MAX_BASELINE_LOCATIONS]:
                if isinstance(loc, dict):
                    lat = loc.get("lat")
                    lon = loc.get("lon")
                    if (self._is_real_number(lat)
                            and self._is_real_number(lon)
                            and -90 <= lat <= 90
                            and -180 <= lon <= 180):
                        valid.append({"lat": float(lat), "lon": float(lon)})
            clean_base["locations"] = valid
        else:
            clean_base["locations"] = []

        # Preserve timestamps if present
        for ts_key in ("created_at", "updated_at"):
            if ts_key in baseline:
                clean_base[ts_key] = baseline[ts_key]

        return clean_base

    async def analyze_usage_pattern(
        self,
        license_key: str,
        current_usage: Dict
    ) -> Dict:
        """
        Analyze current usage against historical baseline

        Args:
            license_key: License being analyzed
            current_usage: Current session data

        Returns:
            Anomaly score and details
        """
        # Validate license_key – must be a non-empty string of reasonable length
        if (not isinstance(license_key, str)
                or not license_key.strip()
                or len(license_key) > self._MAX_LICENSE_KEY_LEN):
            logger.warning(
                "analyze_usage_pattern: invalid license_key rejected")
            return {
                "anomaly_score": 0.0,
                "status": "invalid_license_key",
                "details": "Invalid license key provided"
            }

        # BUG #8 FIX: Sanitize input before it enters the pipeline
        current_usage = self._sanitize_usage_data(current_usage)

        try:
            # Get historical baseline
            baseline = await self._get_baseline(license_key)
        except Exception as exc:
            logger.error("Redis read failed in analyze_usage_pattern: %s", exc)
            return {
                "anomaly_score": 0.0,
                "status": "fallback_mode",
                "details": "Redis unavailable, using safe defaults"
            }

        # Validate baseline data from Redis (defence against corrupted data)
        baseline = self._sanitize_baseline(baseline) if baseline else baseline

        if not baseline:
            # No baseline yet - create one
            try:
                await self._update_baseline(license_key, current_usage)
            except Exception as exc:
                logger.error(
                    "Redis write failed during baseline init: %s", exc)
            return {
                "anomaly_score": 0.0,
                "status": "baseline_building",
                "details": "Collecting baseline data"
            }

        # Calculate anomaly scores for each dimension
        scores = {
            "frequency": self._check_frequency_anomaly(
                baseline, current_usage
            ),
            "geographic": self._check_geographic_anomaly(
                baseline, current_usage
            ),
            "hardware": self._check_hardware_anomaly(
                baseline, current_usage
            ),
            "temporal": self._check_temporal_anomaly(
                baseline, current_usage
            ),
            "volume": self._check_volume_anomaly(
                baseline, current_usage
            ),
            "error_rate": self._check_error_rate_anomaly(
                baseline, current_usage
            ),
            "concurrent": await self._check_concurrent_usage(
                license_key, current_usage
            )
        }

        # Calculate weighted anomaly score
        weights = {
            "frequency": 0.15,
            "geographic": 0.25,
            "hardware": 0.20,
            "temporal": 0.10,
            "volume": 0.15,
            "error_rate": 0.10,
            "concurrent": 0.05
        }

        anomaly_score = sum(
            scores[dimension] * weights[dimension]
            for dimension in scores
        )

        # Clamp final score to [0.0, 1.0] for safety
        anomaly_score = max(0.0, min(anomaly_score, 1.0))

        # Update baseline with new data
        try:
            await self._update_baseline(license_key, current_usage)
        except Exception as exc:
            logger.error("Redis write failed during baseline update: %s", exc)

        # Determine action
        action = self._determine_action(anomaly_score)

        # Log anomaly if significant
        if anomaly_score > 0.5:
            await self._log_anomaly(
                license_key,
                anomaly_score,
                scores,
                current_usage
            )

        return {
            "anomaly_score": anomaly_score,
            "status": action,
            "dimension_scores": scores,
            "details": {
                "baseline_validations_per_hour": baseline.get(
                    "avg_frequency", 0
                ),
                "current_validations_per_hour": current_usage.get(
                    "validation_frequency", 0
                ),
                "baseline_locations": len(baseline.get(
                    "locations", []
                )),
                "current_location": current_usage.get(
                    "location", {}
                )
            }
        }

    def _check_frequency_anomaly(
        self,
        baseline: Dict,
        current: Dict
    ) -> float:
        """
        Check if validation frequency is anomalous

        Returns:
            Anomaly score (0-1)
        """
        baseline_freq = baseline.get("avg_frequency", 0)
        current_freq = current.get("validation_frequency", 0)
        std_dev = baseline.get("std_frequency", 0)

        if std_dev == 0:
            return 0.0

        # Z-score
        z_score = abs(current_freq - baseline_freq) / std_dev

        # Convert to 0-1 score
        if z_score < 1:
            return 0.0
        elif z_score < 2:
            return 0.3
        elif z_score < 3:
            return 0.6
        else:
            return 1.0

    def _check_geographic_anomaly(
        self,
        baseline: Dict,
        current: Dict
    ) -> float:
        """
        Check if geographic location is anomalous

        Returns:
            Anomaly score (0-1)
        """
        baseline_locations = baseline.get("locations", [])
        current_location = current.get("location", {})

        if not baseline_locations or not current_location:
            return 0.0

        # Check if current location is in baseline
        current_coords = (
            current_location.get("lat", 0),
            current_location.get("lon", 0)
        )

        min_distance = float('inf')

        for baseline_loc in baseline_locations:
            baseline_coords = (
                baseline_loc.get("lat", 0),
                baseline_loc.get("lon", 0)
            )

            distance = self._haversine_distance(
                current_coords[0], current_coords[1],
                baseline_coords[0], baseline_coords[1]
            )

            min_distance = min(min_distance, distance)

        # Score based on distance
        if min_distance < 100000:  # < 100km
            return 0.0
        elif min_distance < 500000:  # < 500km
            return 0.3
        elif min_distance < 1000000:  # < 1000km
            return 0.6
        else:
            return 1.0

    def _check_hardware_anomaly(
        self,
        baseline: Dict,
        current: Dict
    ) -> float:
        """
        Check if hardware changes are anomalous

        Returns:
            Anomaly score (0-1)
        """
        baseline_changes = baseline.get("hardware_changes", 0)
        current_changes = current.get("hardware_changes", 0)

        delta = current_changes - baseline_changes
        if delta <= 0:
            return 0.0
        elif delta == 1:
            return 0.4   # single change – mild suspicion
        elif delta <= 3:
            return 0.7   # a few changes – suspicious
        else:
            return 1.0   # many changes – highly suspicious

    def _check_temporal_anomaly(
        self,
        baseline: Dict,
        current: Dict
    ) -> float:
        """
        Check if usage time is anomalous

        Returns:
            Anomaly score (0-1)
        """
        baseline_hours = baseline.get("peak_hours", [])
        current_hour = current.get("hour", 0)

        if (not isinstance(current_hour, int)
                or isinstance(current_hour, bool)
                or not (0 <= current_hour <= 23)):
            return 0.0  # invalid hour – can't assess

        if not baseline_hours:
            return 0.0

        # Check if current hour is in peak hours
        if current_hour in baseline_hours:
            return 0.0

        # Not a peak hour – return a mild anomaly score
        # rather than a flat 0.5 which is too coarse
        # (peak_hours has at most 5 of 24 hours, so being
        # outside them is common and not very suspicious)
        return 0.3

    def _check_volume_anomaly(
        self,
        baseline: Dict,
        current: Dict
    ) -> float:
        """
        Check if data volume is anomalous

        Returns:
            Anomaly score (0-1)
        """
        baseline_volume = baseline.get("avg_volume", 0)
        current_volume = current.get("data_volume", 0)

        if baseline_volume == 0:
            return 0.0

        ratio = current_volume / baseline_volume

        if ratio < 2:
            return 0.0
        elif ratio < 5:
            return 0.3
        elif ratio < 10:
            return 0.6
        else:
            return 1.0

    def _check_error_rate_anomaly(
        self,
        baseline: Dict,
        current: Dict
    ) -> float:
        """
        Check if error rate is anomalous

        Returns:
            Anomaly score (0-1)
        """
        current_error = current.get("error_rate", 0)

        # High error rate suggests cracking attempts
        if current_error < 0.05:
            return 0.0
        elif current_error < 0.15:
            return 0.3
        elif current_error < 0.30:
            return 0.6
        else:
            return 1.0

    async def _check_concurrent_usage(
        self,
        license_key: str,
        current: Dict
    ) -> float:
        """
        Check for concurrent usage (license sharing)

        Returns:
            Anomaly score (0-1)
        """
        key = f"active_sessions:{license_key}"

        try:
            # Get active sessions
            active_sessions = await self.redis.smembers(key)

            # If multiple sessions from different hardware
            if len(active_sessions) > 1:
                return 1.0
        except Exception as exc:
            logger.error(
                "Redis failed in _check_concurrent_usage: %s", exc
            )

        return 0.0

    def _haversine_distance(
        self,
        lat1: float,
        lon1: float,
        lat2: float,
        lon2: float
    ) -> float:
        """Calculate distance between two GPS coordinates in meters."""
        lat1_r = math.radians(lat1)
        lon1_r = math.radians(lon1)
        lat2_r = math.radians(lat2)
        lon2_r = math.radians(lon2)

        dlat = lat2_r - lat1_r
        dlon = lon2_r - lon1_r

        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1_r) * math.cos(lat2_r)
            * math.sin(dlon / 2) ** 2
        )

        # Clamp a to [0.0, 1.0] to avoid domain error in asin
        # for near-antipodal points where floating-point
        # rounding can push a slightly above 1.0
        a = max(0.0, min(a, 1.0))

        c = 2 * math.asin(math.sqrt(a))

        return c * 6371000  # Earth radius in meters

    async def _get_baseline(self, license_key: str) -> Optional[Dict]:
        """Get historical baseline for license"""
        key = f"baseline:{license_key}"
        data = await self.redis.get(key)

        if data:
            return json.loads(data)

        return None

    async def _update_baseline(
        self,
        license_key: str,
        current_usage: Dict
    ):
        """Update baseline with new usage data"""
        key = f"baseline:{license_key}"

        # Get existing baseline
        baseline = await self._get_baseline(license_key)

        if not baseline:
            # Initialize baseline
            baseline = {
                "avg_frequency": current_usage.get(
                    "validation_frequency", 0
                ),
                "std_frequency": 0,
                "frequencies": [],
                "locations": [],
                "hardware_changes": current_usage.get(
                    "hardware_changes", 0
                ),
                "peak_hours": [],
                "hours": [],
                "avg_volume": current_usage.get("data_volume", 0),
                "volumes": [],
                "avg_error_rate": current_usage.get("error_rate", 0),
                "error_rates": [],
                "created_at": datetime.utcnow().isoformat(),
                "updated_at": datetime.utcnow().isoformat()
            }

        # Ensure all required keys exist (defensive against partial baselines)
        baseline.setdefault("frequencies", [])
        baseline.setdefault("locations", [])
        baseline.setdefault("hours", [])
        baseline.setdefault("peak_hours", [])
        baseline.setdefault("volumes", [])
        baseline.setdefault("error_rates", [])
        baseline.setdefault("avg_frequency", 0)
        baseline.setdefault("std_frequency", 0)
        baseline.setdefault("avg_volume", 0)
        baseline.setdefault("avg_error_rate", 0)
        baseline.setdefault("hardware_changes", 0)

        # Update with new data
        baseline["frequencies"].append(
            current_usage.get("validation_frequency", 0)
        )

        # Keep last 1000 samples
        if len(baseline["frequencies"]) > 1000:
            baseline["frequencies"] = baseline["frequencies"][-1000:]

        # Recalculate statistics
        if baseline["frequencies"]:
            baseline["avg_frequency"] = statistics.mean(
                baseline["frequencies"]
            )
            baseline["std_frequency"] = statistics.stdev(
                baseline["frequencies"]
            ) if len(baseline["frequencies"]) > 1 else 0

        # Update location (with cap to prevent unbounded growth)
        location = current_usage.get("location")
        if location and location not in baseline["locations"]:
            baseline["locations"].append(location)
        if len(baseline["locations"]) > self._MAX_BASELINE_LOCATIONS:
            baseline["locations"] = baseline["locations"][
                -self._MAX_BASELINE_LOCATIONS:
            ]

        # Update hour
        hour = current_usage.get("hour")
        if hour is not None:
            baseline["hours"].append(hour)
            if len(baseline["hours"]) > 1000:
                baseline["hours"] = baseline["hours"][-1000:]

            # Recalculate peak hours
            hour_counts = Counter(baseline["hours"])
            baseline["peak_hours"] = [
                h for h, _ in hour_counts.most_common(5)
            ]

        # Update volume
        baseline["volumes"].append(
            current_usage.get("data_volume", 0)
        )

        if len(baseline["volumes"]) > 1000:
            baseline["volumes"] = baseline["volumes"][-1000:]

        if baseline["volumes"]:
            baseline["avg_volume"] = statistics.mean(
                baseline["volumes"]
            )

        # Update error rate
        baseline["error_rates"].append(
            current_usage.get("error_rate", 0)
        )

        if len(baseline["error_rates"]) > 1000:
            baseline["error_rates"] = baseline["error_rates"][-1000:]

        if baseline["error_rates"]:
            baseline["avg_error_rate"] = statistics.mean(
                baseline["error_rates"]
            )

        baseline["updated_at"] = datetime.utcnow().isoformat()

        # Store baseline (30-day TTL)
        await self.redis.set(
            key,
            json.dumps(baseline),
            ex=30 * 24 * 3600  # 30 days
        )

    def _determine_action(self, anomaly_score: float) -> str:
        """
        Determine action based on anomaly score

        Returns:
            Action string
        """
        if anomaly_score < 0.3:
            return "allow"
        elif anomaly_score < 0.6:
            return "monitor"
        elif anomaly_score < 0.8:
            return "challenge"
        else:
            return "block"

    async def _log_anomaly(
        self,
        license_key: str,
        anomaly_score: float,
        dimension_scores: Dict,
        current_usage: Dict
    ):
        """Log anomaly for investigation."""
        anomaly_record = {
            "license_key": license_key,
            "anomaly_score": anomaly_score,
            "dimension_scores": dimension_scores,
            "timestamp": datetime.utcnow().isoformat(),
            "usage_data": current_usage
        }

        try:
            # Store in Redis list
            await self.redis.lpush(
                f"anomalies:{license_key}",
                json.dumps(anomaly_record)
            )

            # Keep last 100 anomalies
            await self.redis.ltrim(
                f"anomalies:{license_key}",
                0,
                99
            )
        except Exception as exc:
            logger.error(
                "Failed to log anomaly for %s: %s",
                license_key, exc
            )
