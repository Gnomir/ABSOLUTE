"""
A.B.S.O.L.U.T.E. License Server - Threat Detection System
Real-time piracy and fraud detection

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

from datetime import datetime
from typing import Dict, List, Optional
import logging

import redis.asyncio as redis


class ThreatDetector:
    """
    Real-time threat detection for license validation

    Detects and blocks:
    - Brute force attacks
    - Token replay attacks
    - Geographic anomalies
    - Usage pattern anomalies
    - Known decoder signatures
    - Hardware emulation
    """

    def __init__(self, redis_client: redis.Redis, db=None):
        """
        Args:
            redis_client: for rate/anomaly counters (unchanged).
            db: `license_server.db.Database` — added 2026-08-04 audit
                (REPORT.md findings #8/#9). Without it, `_log_threat()`
                only ever logged to Python's logger (never persisted,
                lost on log rotation) and `_suspend_license()` only set
                a Redis key that **nothing else in the codebase ever
                reads** — an automatically-triggered suspension did
                nothing to the actual license, and even if something
                had read it, it would have silently expired after 7
                days with no re-review. Optional so existing callers/
                tests that construct `ThreatDetector(redis_client)`
                without a db keep working — persistence is skipped
                (with a log warning) rather than raising.
        """
        self.redis = redis_client
        self.db = db
        self.logger = logging.getLogger(__name__)
        
        # Threat thresholds
        self.max_validations_per_hour = 100
        self.max_hardware_changes_per_day = 2
        self.max_geographic_changes_per_hour = 2
        
        # Block durations
        self.temp_block_duration = 3600  # 1 hour
        self.permanent_threshold = 5  # 5 violations = permanent ban
    
    async def analyze_validation_request(
        self,
        license_key: str,
        hardware_id: str,
        ip_address: str,
        user_agent: str,
        geographic_location: Dict
    ) -> Dict:
        """
        Analyze validation request for threats
        
        Returns:
            {
                "allowed": bool,
                "threat_level": "low|medium|high|critical",
                "block_reason": str or None,
                "action": "allow|challenge|block|investigate"
            }
        """
        threats = []
        
        # Check 1: Known malicious IPs
        if await self._is_blocked_ip(ip_address):
            threats.append("blocked_ip")
        
        # Check 2: Brute force detection
        if await self._detect_brute_force(license_key, ip_address):
            threats.append("brute_force")
        
        # Check 3: Token replay detection
        if await self._detect_token_replay(license_key, hardware_id):
            threats.append("token_replay")
        
        # Check 4: Hardware ID anomaly
        if await self._detect_hardware_anomaly(license_key, hardware_id):
            threats.append("hardware_anomaly")
        
        # Check 5: Geographic impossibility
        if await self._detect_geographic_anomaly(
            license_key, geographic_location
        ):
            threats.append("geographic_anomaly")
        
        # Check 6: Known decoder signatures
        if self._detect_decoder_signature(user_agent):
            threats.append("decoder_detected")
        
        # Determine action
        threat_level = self._calculate_threat_level(threats)
        action = self._determine_action(threat_level, threats)
        
        if action in ["block", "investigate"]:
            await self._log_threat(license_key, ip_address, threats)
        
        return {
            "allowed": action == "allow",
            "threat_level": threat_level,
            "block_reason": ", ".join(threats) if threats else None,
            "action": action
        }
    
    async def _detect_brute_force(
        self,
        license_key: str,
        ip_address: str
    ) -> bool:
        """
        Detect brute force attempts
        
        Indicators:
        - >100 validation attempts per hour from same IP
        - Sequential key patterns
        """
        key = f"brute_force:{ip_address}"
        
        # Increment counter
        count = await self.redis.incr(key)
        
        # Set expiry (1 hour window)
        if count == 1:
            await self.redis.expire(key, 3600)
        
        # Check threshold
        if count > self.max_validations_per_hour:
            await self._block_ip(ip_address, "brute_force")
            return True
        
        return False
    
    async def _detect_token_replay(
        self,
        license_key: str,
        hardware_id: str
    ) -> bool:
        """
        Detect token replay attacks
        
        Indicators:
        - Same token used from different hardware
        - Excessive hardware changes
        """
        token_key = f"token_usage:{license_key}"
        last_usage = await self.redis.hgetall(token_key)
        
        if last_usage:
            # Check hardware mismatch
            last_hardware = last_usage.get(b"hardware_id")
            if last_hardware and last_hardware != hardware_id.encode():
                # Hardware changed
                hardware_changes = await self.redis.incr(
                    f"hardware_changes:{license_key}"
                )
                
                if hardware_changes > self.max_hardware_changes_per_day:
                    await self._suspend_license(
                        license_key, "excessive_hardware_changes"
                    )
                    return True
        
        # Update last usage
        await self.redis.hset(token_key, mapping={
            "hardware_id": hardware_id,
            "timestamp": datetime.utcnow().isoformat()
        })
        await self.redis.expire(token_key, 86400)  # 24 hours
        
        return False
    
    async def _detect_hardware_anomaly(
        self,
        license_key: str,
        hardware_id: str
    ) -> bool:
        """
        Detect hardware ID anomalies
        
        Indicators:
        - Hardware ID from known emulators
        - Sudden hardware ID changes
        """
        # Check against known emulator signatures
        emulator_signatures = [
            "vmware_", "virtualbox_", "qemu_", "hyperv_"
        ]
        
        for sig in emulator_signatures:
            if hardware_id.lower().startswith(sig):
                self.logger.warning(f"Emulator detected: {hardware_id}")
                return True
        
        # Check for sudden changes
        last_hardware = await self.redis.get(f"last_hardware:{license_key}")
        
        if last_hardware and last_hardware.decode() != hardware_id:
            # Log change
            await self.redis.lpush(
                f"hardware_history:{license_key}",
                f"{datetime.utcnow().isoformat()}:{hardware_id}"
            )
            await self.redis.ltrim(
                f"hardware_history:{license_key}", 0, 9
            )  # Keep last 10
            
            # Check frequency
            history = await self.redis.lrange(
                f"hardware_history:{license_key}", 0, -1
            )
            if len(history) > 5:  # More than 5 changes
                await self._suspend_license(
                    license_key, "frequent_hardware_changes"
                )
                return True
        
        # Update last hardware
        await self.redis.set(
            f"last_hardware:{license_key}",
            hardware_id,
            ex=86400
        )
        
        return False
    
    async def _detect_geographic_anomaly(
        self,
        license_key: str,
        current_location: Dict
    ) -> bool:
        """
        Detect geographic impossibility
        
        Example: Validation from Ukraine, then 10 minutes later from USA
        """
        last_location_key = f"last_location:{license_key}"
        last_location = await self.redis.hgetall(last_location_key)
        
        if last_location:
            # Calculate distance (Haversine formula)
            distance = self._haversine_distance(
                float(last_location[b"lat"]),
                float(last_location[b"lon"]),
                current_location["lat"],
                current_location["lon"]
            )
            
            # Calculate time difference
            last_time = datetime.fromisoformat(
                last_location[b"timestamp"].decode()
            )
            time_diff = (
                datetime.utcnow() - last_time
            ).total_seconds()
            
            # Check if physically possible (max speed: 900 km/h)
            max_possible_distance = time_diff * 250  # meters
            
            if distance > max_possible_distance and time_diff < 3600:
                self.logger.warning(
                    f"Geographic impossibility: "
                    f"{distance}m in {time_diff}s"
                )
                await self._suspend_license(
                    license_key, "geographic_anomaly"
                )
                return True
        
        # Update location
        await self.redis.hset(last_location_key, mapping={
            "lat": str(current_location["lat"]),
            "lon": str(current_location["lon"]),
            "timestamp": datetime.utcnow().isoformat()
        })
        await self.redis.expire(last_location_key, 86400)
        
        return False
    
    def _detect_decoder_signature(self, user_agent: str) -> bool:
        """
        Detect known decoder/crack signatures
        
        Maintained database of known decoder user agents
        """
        known_decoders = [
            "abs-cracker",
            "license-bypass",
            "wasm-decoder",
            "pywasm-patch",
            "fake-license-server"
        ]
        
        user_agent_lower = user_agent.lower()
        
        for decoder in known_decoders:
            if decoder in user_agent_lower:
                return True
        
        return False
    
    async def _is_blocked_ip(self, ip_address: str) -> bool:
        """Check if IP is blocked"""
        return await self.redis.exists(f"blocked_ip:{ip_address}")
    
    async def _block_ip(self, ip_address: str, reason: str):
        """Block IP address temporarily"""
        await self.redis.set(
            f"blocked_ip:{ip_address}",
            reason,
            ex=self.temp_block_duration
        )
        self.logger.warning(f"Blocked IP {ip_address}: {reason}")
    
    async def _suspend_license(self, license_key: str, reason: str):
        """Suspend license pending investigation.

        FIX (2026-08-04 audit, REPORT.md finding #9): this previously
        only set a Redis key (`suspended:{license_key}`, 7-day TTL) that
        nothing else in the codebase ever reads — the license's real
        `status` column was never touched, so an automatically-triggered
        suspension was pure theatre: `validate_license_key()` would
        keep accepting the license the whole time. Now actually updates
        `licenses.status`. The Redis key is kept alongside as a fast
        short-lived flag for other in-process checks, not as the source
        of truth.
        """
        await self.redis.set(
            f"suspended:{license_key}",
            reason,
            ex=604800  # 7 days
        )

        if self.db is not None:
            try:
                await self.db.execute(
                    """
                    UPDATE licenses
                    SET status = 'suspended', suspension_reason = $1, updated_at = NOW()
                    WHERE license_key = $2 AND status != 'suspended'
                    """,
                    reason, license_key,
                )
            except Exception as e:
                self.logger.error(
                    f"Failed to persist suspension for {license_key}: {e}"
                )
        else:
            self.logger.warning(
                f"ThreatDetector has no db reference — suspension of "
                f"{license_key} was NOT persisted to the licenses table"
            )

        self.logger.critical(
            f"Suspended license {license_key}: {reason}"
        )

    async def _log_threat(
        self,
        license_key: str,
        ip_address: str,
        threats: List[str]
    ):
        """Log threat event.

        FIX (2026-08-04 audit, REPORT.md finding #8): previously only
        called `logger.critical()` — the docstring/comment claimed
        "This would write to validation_logs table" but never did.
        Threats are lost on log rotation with zero persistent audit
        trail. Now writes a real row to `threat_records` (the actual
        production table — `validation_logs` never had threat columns
        suited for this; see init_db.py).
        """
        self.logger.critical(
            f"THREAT DETECTED: {license_key} from {ip_address} - "
            f"{', '.join(threats)}"
        )

        if self.db is not None:
            severity = self._calculate_threat_level(threats)
            try:
                await self.db.execute(
                    """
                    INSERT INTO threat_records
                        (license_key, ip_address, threat_type, severity,
                         description, action_taken, detected_at)
                    VALUES ($1, $2, $3, $4, $5, $6, NOW())
                    """,
                    license_key or None, ip_address,
                    threats[0] if threats else "unknown",
                    severity,
                    ", ".join(threats),
                    self._determine_action(severity, threats),
                )
            except Exception as e:
                self.logger.error(f"Failed to persist threat record: {e}")
        else:
            self.logger.warning(
                "ThreatDetector has no db reference — threat event was "
                "NOT persisted to threat_records"
            )
    
    def _calculate_threat_level(self, threats: List[str]) -> str:
        """Calculate overall threat level"""
        if len(threats) == 0:
            return "low"
        elif len(threats) == 1:
            return "medium"
        elif len(threats) == 2:
            return "high"
        else:
            return "critical"
    
    def _determine_action(
        self,
        threat_level: str,
        threats: List[str]
    ) -> str:
        """Determine action based on threat level"""
        if threat_level == "low":
            return "allow"
        elif threat_level == "medium":
            return "challenge"  # Require 2FA
        elif threat_level == "high":
            return "block"
        else:  # critical
            return "block"
    
    def _haversine_distance(
        self,
        lat1: float,
        lon1: float,
        lat2: float,
        lon2: float
    ) -> float:
        """
        Calculate distance between two GPS coordinates
        
        Returns:
            Distance in meters
        """
        from math import radians, cos, sin, asin, sqrt
        
        # Convert to radians
        lat1, lon1, lat2, lon2 = map(
            radians, [lat1, lon1, lat2, lon2]
        )
        
        # Haversine formula
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = (
            sin(dlat/2)**2 +
            cos(lat1) * cos(lat2) * sin(dlon/2)**2
        )
        c = 2 * asin(sqrt(a))
        
        # Earth radius in meters
        r = 6371000
        
        return c * r
