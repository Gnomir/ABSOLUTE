"""
A.B.S.O.L.U.T.E. Demo Mode System

Provides safe, time-limited access for potential customers
to test the system without a license key.

Limits:
- Duration: 1 hour (3600 seconds)
- Max Qubits: 500
- Max Targets: 100
- Max Computations: 50
- Watermark: "DEMO" visible + invisible marker

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Customer acquisition through safe demonstration
"""

import time
import hashlib
import logging
from typing import Dict, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class DemoSession:
    """Demo session tracking"""
    session_id: str
    client_ip: str
    started_at: float
    last_active: float
    computations_count: int = 0
    max_qubits_used: int = 0

    # Limits
    max_duration: int = 3600  # 1 hour
    max_qubits: int = 500
    max_computations: int = 50

    # Watermark
    watermark: str = "DEMO"

    def is_expired(self) -> bool:
        """Check if demo session has expired"""
        return (time.time() - self.started_at) > self.max_duration

    def time_remaining(self) -> int:
        """Get remaining time in seconds"""
        remaining = self.max_duration - (time.time() - self.started_at)
        return max(0, int(remaining))

    def can_execute(self, qubits: int) -> tuple[bool, str]:
        """
        Check if computation is allowed within demo limits

        Returns:
            (allowed, reason)
        """
        # Check expiry
        if self.is_expired():
            return (
                False,
                "Demo session expired. "
                "Please register for full access."
            )

        # Check computation limit
        if self.computations_count >= self.max_computations:
            return (
                False,
                f"Demo limit reached ({self.max_computations} computations). "
                "Please register for full access."
            )

        # Check qubit limit
        if qubits > self.max_qubits:
            return (
                False,
                f"Qubit count {qubits} exceeds "
                f"demo limit of {self.max_qubits}. "
                "Please register for full access."
            )

        return True, "OK"

    def record_computation(self, qubits: int):
        """Record a computation for tracking"""
        self.computations_count += 1
        self.max_qubits_used = max(self.max_qubits_used, qubits)
        self.last_active = time.time()

    def get_status(self) -> Dict:
        """Get demo session status"""
        return {
            "session_id": self.session_id,
            "time_remaining_seconds": self.time_remaining(),
            "time_remaining_minutes": round(self.time_remaining() / 60, 1),
            "computations_used": self.computations_count,
            "computations_remaining": (
                self.max_computations - self.computations_count
            ),
            "max_qubits_allowed": self.max_qubits,
            "watermark": self.watermark,
            "is_expired": self.is_expired()
        }

    def generate_demo_watermark(self, computation_id: str) -> str:
        """
        Generate invisible watermark for demo results

        Format: DEMO-{session_hash}-{timestamp}-{computation_id}
        """
        session_hash = hashlib.sha256(
            f"{self.session_id}{self.client_ip}".encode()
        ).hexdigest()[:16]

        timestamp = int(self.started_at)

        return f"DEMO-{session_hash}-{timestamp}-{computation_id}"


class DemoModeManager:
    """
    Manages all demo sessions

    Features:
    - Session creation and tracking
    - Limit enforcement
    - Automatic cleanup of expired sessions
    - Watermark generation
    """

    def __init__(self):
        self._sessions: Dict[str, DemoSession] = {}
        self._cleanup_interval = 300  # 5 minutes
        self._last_cleanup = time.time()

        logger.info("Demo Mode Manager initialized")

    def create_session(self, client_ip: str) -> DemoSession:
        """
        Create new demo session

        Args:
            client_ip: Client IP address for tracking

        Returns:
            DemoSession object
        """
        # Generate unique session ID
        session_id = hashlib.sha256(
            f"{client_ip}{time.time()}".encode()
        ).hexdigest()[:16]

        # Create session
        session = DemoSession(
            session_id=session_id,
            client_ip=client_ip,
            started_at=time.time(),
            last_active=time.time()
        )

        # Store session
        self._sessions[session_id] = session

        logger.info(
            f"Demo session created: {session_id[:8]}..., "
            f"IP: {client_ip}"
        )

        return session

    def get_session(self, session_id: str) -> Optional[DemoSession]:
        """Get demo session by ID"""
        return self._sessions.get(session_id)

    def validate_session(
        self,
        session_id: str,
        qubits: int
    ) -> tuple[bool, str, Optional[DemoSession]]:
        """
        Validate demo session and check limits

        Args:
            session_id: Demo session ID
            qubits: Requested qubit count

        Returns:
            (allowed, reason, session)
        """
        # Get session
        session = self.get_session(session_id)
        if not session:
            return False, "Invalid demo session ID", None

        # Check limits
        allowed, reason = session.can_execute(qubits)

        if not allowed:
            logger.warning(
                f"Demo session {session_id[:8]}... rejected: {reason}"
            )
            return False, reason, session

        return True, "OK", session

    def record_computation(
        self,
        session_id: str,
        qubits: int
    ) -> Optional[str]:
        """
        Record computation and generate watermark

        Args:
            session_id: Demo session ID
            qubits: Qubits used

        Returns:
            Watermark string or None if session not found
        """
        session = self.get_session(session_id)
        if not session:
            return None

        # Record computation
        session.record_computation(qubits)

        # Generate watermark
        computation_id = hashlib.sha256(
            f"{session_id}{time.time()}".encode()
        ).hexdigest()[:8]

        watermark = session.generate_demo_watermark(computation_id)

        logger.info(
            f"Demo computation recorded: {session_id[:8]}..., "
            f"qubits={qubits}, "
            f"count={session.computations_count}/{session.max_computations}"
        )

        return watermark

    def cleanup_expired_sessions(self):
        """Remove expired demo sessions"""
        current_time = time.time()

        # Check if cleanup is needed
        if current_time - self._last_cleanup < self._cleanup_interval:
            return

        # Find expired sessions
        expired = [
            sid for sid, session in self._sessions.items()
            if session.is_expired()
        ]

        # Remove expired sessions
        for session_id in expired:
            del self._sessions[session_id]

        self._last_cleanup = current_time

        if expired:
            logger.info(f"Cleaned up {len(expired)} expired demo sessions")

    def get_active_sessions_count(self) -> int:
        """Get count of active (non-expired) sessions"""
        return sum(
            1 for session in self._sessions.values()
            if not session.is_expired()
        )

    def get_system_status(self) -> Dict:
        """Get demo mode system status"""
        self.cleanup_expired_sessions()

        return {
            "demo_mode_enabled": True,
            "active_sessions": self.get_active_sessions_count(),
            "total_sessions_created": len(self._sessions),
            "session_limits": {
                "max_duration_hours": 1,
                "max_qubits": 500,
                "max_computations": 50,
                "max_targets": 100
            }
        }


# Global instance
demo_manager = DemoModeManager()
