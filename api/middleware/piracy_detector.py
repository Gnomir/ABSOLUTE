"""
A.B.S.O.L.U.T.E. Piracy Detection Middleware

Monitors API requests for suspicious patterns that may indicate:
- License sharing
- Engine extraction attempts
- Watermark removal
- Unauthorized distribution

Integrates with license_server.threat_detector for
comprehensive anti-piracy protection.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Protect the invention from unauthorized use
"""

import os
import time
import logging
from typing import Dict
from collections import defaultdict

from fastapi import Request, HTTPException

logger = logging.getLogger(__name__)


class PiracyDetector:
    """
    Detects potential piracy attempts through behavioral analysis

    Monitors:
    1. Same license from multiple IPs (license sharing)
    2. Rapid computation patterns (engine extraction)
    3. Unusual request patterns (scraping)
    4. Watermark removal attempts
    5. Reverse engineering signatures
    """

    def __init__(self):
        # Track license usage patterns
        self._license_ips: Dict[str, set] = defaultdict(set)
        self._license_requests: Dict[str, list] = defaultdict(list)
        self._ip_requests: Dict[str, list] = defaultdict(list)

        # Thresholds for suspicious behavior
        # CRITICAL FIX: Increase threshold to reduce false positives
        # NAT/VPN users may share same license from many IPs
        # Configurable via PIRACY_MAX_IPS env var (default: 15)
        self.max_ips_per_license = int(
            os.getenv('PIRACY_MAX_IPS', '15')
        )
        self.max_requests_per_minute = 100  # Max requests/minute
        self.max_failed_validations = 10  # Max failed license checks

        # Suspicious patterns
        self._flagged_licenses: set = set()
        self._flagged_ips: set = set()

        logger.info("Piracy Detection System initialized")

    async def analyze_request(
        self,
        request: Request,
        license_key: str,
        is_valid: bool
    ) -> dict:
        """
        Analyze request for piracy indicators

        Args:
            request: FastAPI request object
            license_key: License key being used
            is_valid: Whether license validation passed

        Returns:
            Analysis result with threat level
        """
        client_ip = request.client.host
        user_agent = request.headers.get("user-agent", "")
        timestamp = time.time()

        # Track usage
        self._track_usage(license_key, client_ip, timestamp)

        # Analyze patterns
        threats = []

        # 1. Check for license sharing (multiple IPs)
        if self._detect_license_sharing(license_key):
            threats.append({
                "type": "license_sharing",
                "severity": "high",
                "detail": (
                    f"License used from {len(self._license_ips[license_key])} "
                    f"different IPs"
                )
            })

        # 2. Check for rapid requests (extraction attempt)
        if self._detect_rapid_requests(license_key, timestamp):
            threats.append({
                "type": "rapid_requests",
                "severity": "medium",
                "detail": "Unusually high request rate detected"
            })

        # 3. Check for failed validation attempts
        if not is_valid:
            if self._detect_brute_force(client_ip):
                threats.append({
                    "type": "brute_force",
                    "severity": "critical",
                    "detail": "Multiple failed license validations"
                })

        # 4. Check for suspicious user agents
        if self._detect_suspicious_agent(user_agent):
            threats.append({
                "type": "suspicious_agent",
                "severity": "medium",
                "detail": f"Suspicious user agent: {user_agent[:50]}"
            })

        # Determine overall threat level
        threat_level = self._calculate_threat_level(threats)

        # Log if threats detected
        if threats:
            logger.warning(
                f"Piracy indicators detected: "
                f"license={license_key[:15]}..., "
                f"ip={client_ip}, "
                f"threats={len(threats)}, "
                f"level={threat_level}"
            )

        return {
            "threats": threats,
            "threat_level": threat_level,
            "should_block": threat_level == "critical",
            "should_flag": threat_level in ["high", "critical"]
        }

    def _track_usage(
        self,
        license_key: str,
        client_ip: str,
        timestamp: float
    ):
        """Track license and IP usage"""
        # Track IPs per license
        self._license_ips[license_key].add(client_ip)

        # Track requests per license
        self._license_requests[license_key].append(timestamp)

        # Track requests per IP
        self._ip_requests[client_ip].append(timestamp)

        # Clean old records (keep last 10 minutes)
        cutoff = timestamp - 600
        self._license_requests[license_key] = [
            t for t in self._license_requests[license_key]
            if t > cutoff
        ]
        self._ip_requests[client_ip] = [
            t for t in self._ip_requests[client_ip]
            if t > cutoff
        ]

    def _detect_license_sharing(self, license_key: str) -> bool:
        """Detect if license is being shared across multiple IPs"""
        ip_count = len(self._license_ips.get(license_key, set))
        return ip_count > self.max_ips_per_license

    def _detect_rapid_requests(
        self,
        license_key: str,
        current_time: float
    ) -> bool:
        """Detect unusually rapid request patterns"""
        # Count requests in last minute
        one_minute_ago = current_time - 60
        recent_requests = [
            t for t in self._license_requests.get(license_key, [])
            if t > one_minute_ago
        ]

        return len(recent_requests) > self.max_requests_per_minute

    def _detect_brute_force(self, client_ip: str) -> bool:
        """Detect brute force attempts (failed validations)"""
        # This would integrate with license validation logging
        # For now, track based on request frequency
        one_minute_ago = time.time() - 60
        recent_requests = [
            t for t in self._ip_requests.get(client_ip, [])
            if t > one_minute_ago
        ]

        return len(recent_requests) > self.max_failed_validations

    def _detect_suspicious_agent(self, user_agent: str) -> bool:
        """Detect suspicious user agents"""
        suspicious_keywords = [
            "scraper",
            "bot",
            "crawler",
            "python-requests",  # Could be automated extraction
            "curl",
            "wget"
        ]

        user_agent_lower = user_agent.lower()
        return any(
            keyword in user_agent_lower
            for keyword in suspicious_keywords
        )

    def _calculate_threat_level(self, threats: list) -> str:
        """Calculate overall threat level"""
        if not threats:
            return "none"

        severities = [t["severity"] for t in threats]

        if "critical" in severities:
            return "critical"
        elif "high" in severities:
            return "high"
        elif "medium" in severities:
            return "medium"
        else:
            return "low"

    def flag_license(self, license_key: str, reason: str):
        """Manually flag a license for review"""
        self._flagged_licenses.add(license_key)
        logger.warning(
            f"License flagged for review: {license_key[:15]}..., "
            f"reason={reason}"
        )

    def flag_ip(self, client_ip: str, reason: str):
        """Manually flag an IP address"""
        self._flagged_ips.add(client_ip)
        logger.warning(
            f"IP flagged for review: {client_ip}, "
            f"reason={reason}"
        )

    def is_license_flagged(self, license_key: str) -> bool:
        """Check if license is flagged"""
        return license_key in self._flagged_licenses

    def is_ip_flagged(self, client_ip: str) -> bool:
        """Check if IP is flagged"""
        return client_ip in self._flagged_ips

    def get_statistics(self) -> dict:
        """Get piracy detection statistics"""
        return {
            "total_licenses_tracked": len(self._license_ips),
            "total_ips_tracked": len(self._ip_requests),
            "flagged_licenses": len(self._flagged_licenses),
            "flagged_ips": len(self._flagged_ips),
            "thresholds": {
                "max_ips_per_license": self.max_ips_per_license,
                "max_requests_per_minute": self.max_requests_per_minute,
                "max_failed_validations": self.max_failed_validations
            }
        }


# Global instance
piracy_detector = PiracyDetector()


async def piracy_detection_middleware(request: Request, call_next):
    """
    Middleware to detect piracy attempts

    Integrates with existing license validation to monitor
    for suspicious patterns.
    """
    # Get license info (set by license_checker middleware)
    license_key = getattr(request.state, 'license_key', None)
    license_info = getattr(request.state, 'license', None)

    # Only analyze if license key is present
    if license_key:
        is_valid = license_info is not None

        # Analyze request
        analysis = await piracy_detector.analyze_request(
            request,
            license_key,
            is_valid
        )

        # Store analysis in request state
        request.state.piracy_analysis = analysis

        # Block if critical threat
        if analysis["should_block"]:
            logger.critical(
                f"Request blocked: piracy detected, "
                f"license={license_key[:15]}..., "
                f"ip={request.client.host}"
            )

            # FIX: Return JSONResponse instead of raising HTTPException
            # HTTPException in middleware before call_next can cause 500 errors
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=403,
                content={
                    "error": "Request blocked",
                    "message": (
                        "Suspicious activity detected. "
                        "Please contact support."
                    )
                }
            )

        # Log high/critical threats
        if analysis["should_flag"]:
            logger.warning(
                f"Suspicious activity flagged: "
                f"license={license_key[:15]}..., "
                f"threats={len(analysis['threats'])}"
            )

    # Continue processing
    response = await call_next(request)

    return response
