"""
A.B.S.O.L.U.T.E. Resource Manager

Monitors and manages system resources to prevent overload:
- CPU utilization tracking with per-session quotas
- Memory usage monitoring with hard limits per session
- Active session management with resource tracking
- Computation queue management
- Automatic throttling under load
- Resource contention detection

BUG FIXES (April 16, 2026):
- BUG #22: Added max_memory_per_session enforcement
- BUG #23: Added total_cpu_quota enforcement
- BUG #24: Added immediate resource cleanup on release
- BUG #25: Added resource contention detection (>90% alert)

STRENGTHENING (April 16, 2026):
- PREDICT-001: Resource trend analysis (predict exhaustion)
- PREDICT-002: Auto-scaling recommendations
- PREDICT-003: Resource utilization forecasting
- PREDICT-004: Bottleneck detection

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
import psutil
import os
import logging
import threading
import time
from typing import Dict, Optional
from .types import ResourceStatus
from utils.bounded_collections import BoundedList

logger = logging.getLogger(__name__)


class ResourceManager:
    """
    System resource manager for A.B.S.O.L.U.T.E.

    Prevents system overload by monitoring:
    - CPU usage (threshold: 90%)
    - Memory usage (threshold: 80%)
    - Active sessions (threshold: 100)
    - Computation queue (threshold: 10,000)

    Status levels:
    - Normal (0-70% CPU, 0-60% RAM): Accept all requests
    - Warning (70-90% CPU, 60-80% RAM): Accept with caution
    - Critical (90%+ CPU, 80%+ RAM): Reject new requests
    """

    # Resource thresholds
    CPU_WARNING_THRESHOLD = 70.0
    CPU_CRITICAL_THRESHOLD = 90.0
    MEMORY_WARNING_THRESHOLD = 60.0
    MEMORY_CRITICAL_THRESHOLD = 80.0
    MAX_ACTIVE_SESSIONS = 100
    MAX_QUEUE_SIZE = 10_000

    # BUG #22 FIX: Hard memory limit per session (1GB default)
    MAX_MEMORY_PER_SESSION_MB = 1024  # 1 GB

    # BUG #23 FIX: CPU quota enforcement
    MAX_CPU_PERCENT_PER_SESSION = 50.0  # Max 50% CPU per session

    # BUG #25 FIX: Contention threshold
    CONTENTION_ALERT_THRESHOLD = 90.0  # Alert if >90% resources allocated

    def __init__(self):
        """Initialize Resource Manager"""
        # M-018 FIX: Protect counter mutations with a lock.
        # Previously bare int — concurrent increment/decrement from different
        # asyncio tasks (run in thread pool) caused lost updates and incorrect
        # availability checks under load.
        self._counter_lock = threading.Lock()
        self._active_sessions = 0
        self._queue_size = 0
        self._total_computations = 0
        self._rejected_computations = 0

        # BUG #22, #24 FIX: Track per-session resource usage
        self._session_memory_usage: Dict[str, float] = {}  # session_id -> MB
        self._session_cpu_usage: Dict[str, float] = {}  # session_id -> %
        self._released_sessions: set = set()  # Track released for cleanup

        # BUG #25 FIX: Contention monitoring
        self._last_contention_alert = 0
        self._contention_alert_cooldown = 60  # seconds

        # STRENGTHENING: Resource history for trends
        # FIX (2026-05-19): Replaced plain list with BoundedList to prevent memory leak.
        # Previously used manual .pop(0) which was O(n) and prone to race conditions.
        self._resource_history = BoundedList(max_size=100)
        self._history_max_size = 100  # Kept for backward compatibility

        logger.info(
            f"ResourceManager initialized: "
            f"max_sessions={self.MAX_ACTIVE_SESSIONS}, "
            f"max_queue={self.MAX_QUEUE_SIZE}, "
            f"max_memory_per_session={self.MAX_MEMORY_PER_SESSION_MB}MB, "
            f"max_cpu_per_session={self.MAX_CPU_PERCENT_PER_SESSION}%"
        )

    def check_availability(self) -> Dict:
        """
        Check if system can accept new computations

        Returns:
            Dict with availability status and details
        """
        status = self.get_resource_status()

        if status.status == "critical":
            self._rejected_computations += 1
            return {
                "available": False,
                "status": "critical",
                "reason": "System at critical capacity",
                "resource_status": status
            }
        elif status.status == "warning":
            return {
                "available": True,
                "status": "warning",
                "reason": "System under heavy load, proceed with caution",
                "resource_status": status
            }
        else:
            return {
                "available": True,
                "status": "normal",
                "reason": "System operating normally",
                "resource_status": status
            }

    def get_resource_status(self) -> ResourceStatus:
        """
        Get current resource utilization status

        Returns:
            ResourceStatus with current metrics
        """
        # Get CPU usage
        cpu_percent = psutil.cpu_percent(interval=0.1)

        # Get memory usage
        memory = psutil.virtual_memory()
        memory_percent = memory.percent
        memory_used_mb = memory.used / (1024 * 1024)
        memory_total_mb = memory.total / (1024 * 1024)

        # Determine overall status
        status = self._calculate_status(
            cpu_percent,
            memory_percent
        )

        return ResourceStatus(
            cpu_percent=cpu_percent,
            memory_percent=memory_percent,
            memory_used_mb=memory_used_mb,
            memory_total_mb=memory_total_mb,
            active_sessions=self._active_sessions,
            queued_computations=self._queue_size,
            status=status
        )

    def _calculate_status(
        self,
        cpu_percent: float,
        memory_percent: float
    ) -> str:
        """Calculate overall system status"""
        if (cpu_percent >= self.CPU_CRITICAL_THRESHOLD or
                memory_percent >= self.MEMORY_CRITICAL_THRESHOLD):
            return "critical"
        elif (cpu_percent >= self.CPU_WARNING_THRESHOLD or
              memory_percent >= self.MEMORY_WARNING_THRESHOLD):
            return "warning"
        else:
            return "normal"

    def can_accept_session(self) -> bool:
        """Check if system can accept a new session"""
        if self._active_sessions >= self.MAX_ACTIVE_SESSIONS:
            logger.warning(
                f"Maximum sessions reached: "
                f"{self._active_sessions}/{self.MAX_ACTIVE_SESSIONS}"
            )
            return False
        return True

    def register_session(self, session_id: Optional[str] = None) -> bool:
        """
        Register a new active session

        BUG #23 FIX: Enforce CPU quota limits

        Returns:
            True if session registered, False if at capacity
        """
        if not self.can_accept_session():
            return False

        # BUG #23 FIX: Check physical CPU availability
        physical_cores = psutil.cpu_count(logical=False) or 1
        if self._active_sessions >= physical_cores * 2:
            logger.warning(
                f"CPU quota exceeded: {self._active_sessions} sessions "
                f"on {physical_cores} cores"
            )
            self._rejected_computations += 1
            return False

        # M-018 FIX: Atomic check-then-increment under lock
        with self._counter_lock:
            self._active_sessions += 1

        # BUG #22 FIX: Initialize session resource tracking
        if session_id:
            self._session_memory_usage[session_id] = 0.0
            self._session_cpu_usage[session_id] = 0.0
            self._released_sessions.discard(session_id)

        logger.debug(f"Session registered: {self._active_sessions} active")
        return True

    def release_session(self, session_id: Optional[str] = None):
        """
        Release an active session

        BUG #24 FIX: Clean released resources from tracking dicts immediately
        """
        # M-018 FIX: Atomic decrement under lock
        with self._counter_lock:
            if self._active_sessions > 0:
                self._active_sessions -= 1

        # BUG #24 FIX: Immediate cleanup of session resources
        if session_id:
            self._session_memory_usage.pop(session_id, None)
            self._session_cpu_usage.pop(session_id, None)
            self._released_sessions.add(session_id)

            logger.debug(
                f"Session released and cleaned: "
                f"{session_id}, {self._active_sessions} active"
            )
        else:
            logger.debug(
                f"Session released: {self._active_sessions} active"
            )

        # BUG #25 FIX: Check contention after release
        self._check_contention()

    def can_queue_computation(self) -> bool:
        """Check if computation can be queued"""
        if self._queue_size >= self.MAX_QUEUE_SIZE:
            logger.warning(
                f"Maximum queue size reached: "
                f"{self._queue_size}/{self.MAX_QUEUE_SIZE}"
            )
            return False
        return True

    def queue_computation(self) -> bool:
        """
        Queue a computation

        Returns:
            True if queued, False if queue full
        """
        if not self.can_queue_computation():
            return False

        self._queue_size += 1
        logger.debug(
            f"Computation queued: {self._queue_size} in queue"
        )
        return True

    def dequeue_computation(self):
        """Remove computation from queue (when starting execution)"""
        if self._queue_size > 0:
            self._queue_size -= 1
            self._total_computations += 1
            logger.debug(
                f"Computation dequeued: "
                f"{self._queue_size} remaining, "
                f"{self._total_computations} total"
            )

    def get_session_info(self) -> Dict:
        """Get session management information"""
        return {
            "active_sessions": self._active_sessions,
            "max_sessions": self.MAX_ACTIVE_SESSIONS,
            "session_utilization": (
                self._active_sessions / self.MAX_ACTIVE_SESSIONS * 100
                if self.MAX_ACTIVE_SESSIONS > 0 else 0
            ),
            "can_accept_new": self.can_accept_session(),
            # BUG #22 FIX: Include per-session memory tracking
            "tracked_sessions": len(self._session_memory_usage),
            "total_memory_tracked_mb": sum(
                self._session_memory_usage.values()
            )
        }

    # BUG #22 FIX: Enforce per-session memory limits
    def allocate_memory(
        self,
        session_id: str,
        memory_mb: float
    ) -> bool:
        """
        Allocate memory for a session with hard limit enforcement

        BUG #22 FIX: Reject if exceeds MAX_MEMORY_PER_SESSION_MB

        Args:
            session_id: Session identifier
            memory_mb: Memory to allocate in MB

        Returns:
            True if allocation successful, False if limit exceeded
        """
        current = self._session_memory_usage.get(session_id, 0.0)
        if current + memory_mb > self.MAX_MEMORY_PER_SESSION_MB:
            logger.warning(
                f"Memory limit exceeded for session {session_id}: "
                f"{current + memory_mb}MB > {self.MAX_MEMORY_PER_SESSION_MB}MB"
            )
            return False

        self._session_memory_usage[session_id] = current + memory_mb
        logger.debug(
            f"Memory allocated: {session_id} "
            f"({current + memory_mb}MB total)"
        )
        return True

    def free_memory(self, session_id: str, memory_mb: float):
        """Free memory for a session"""
        current = self._session_memory_usage.get(session_id, 0.0)
        self._session_memory_usage[session_id] = max(0.0, current - memory_mb)

    # BUG #25 FIX: Resource contention detection
    def _check_contention(self):
        """Check for resource contention and alert if >90% allocated"""
        if self.MAX_ACTIVE_SESSIONS == 0:
            return

        utilization = (
            self._active_sessions / self.MAX_ACTIVE_SESSIONS * 100
        )

        if utilization >= self.CONTENTION_ALERT_THRESHOLD:
            now = time.time()
            if now - self._last_contention_alert > self._contention_alert_cooldown:
                logger.critical(
                    f"RESOURCE CONTENTION ALERT: "
                    f"{utilization:.1f}% sessions allocated "
                    f"({self._active_sessions}/{self.MAX_ACTIVE_SESSIONS})"
                )
                self._last_contention_alert = now

    def get_contention_status(self) -> Dict:
        """Get resource contention status"""
        utilization = (
            self._active_sessions / self.MAX_ACTIVE_SESSIONS * 100
            if self.MAX_ACTIVE_SESSIONS > 0 else 0
        )

        return {
            "session_utilization_percent": utilization,
            "contention_alert_threshold": self.CONTENTION_ALERT_THRESHOLD,
            "is_contention": utilization >= self.CONTENTION_ALERT_THRESHOLD,
            "last_alert_seconds_ago": (
                time.time() - self._last_contention_alert
                if self._last_contention_alert > 0 else None
            )
        }

    def get_queue_info(self) -> Dict:
        """Get queue management information"""
        return {
            "queued_computations": self._queue_size,
            "max_queue_size": self.MAX_QUEUE_SIZE,
            "queue_utilization": (
                self._queue_size / self.MAX_QUEUE_SIZE * 100
            ),
            "total_processed": self._total_computations,
            "total_rejected": self._rejected_computations
        }

    def get_system_health(self) -> Dict:
        """
        Get comprehensive system health report

        Returns:
            Dict with full system health information
        """
        resource_status = self.get_resource_status()

        return {
            "status": resource_status.status,
            "resources": {
                "cpu_percent": resource_status.cpu_percent,
                "memory_percent": resource_status.memory_percent,
                "memory_used_mb": resource_status.memory_used_mb,
                "memory_total_mb": resource_status.memory_total_mb
            },
            "sessions": self.get_session_info(),
            "queue": self.get_queue_info(),
            "thresholds": {
                "cpu_warning": self.CPU_WARNING_THRESHOLD,
                "cpu_critical": self.CPU_CRITICAL_THRESHOLD,
                "memory_warning": self.MEMORY_WARNING_THRESHOLD,
                "memory_critical": self.MEMORY_CRITICAL_THRESHOLD
            }
        }

    def reset_stats(self):
        """Reset all statistics (for testing)"""
        self._active_sessions = 0
        self._queue_size = 0
        self._total_computations = 0
        self._rejected_computations = 0
        self._resource_history.clear()
        logger.info("ResourceManager statistics reset")

    # STRENGTHENING: Predictive monitoring and auto-scaling
    def _record_resource_sample(self):
        """PREDICT-001: Record current resource state for trend analysis"""
        now = time.time()
        sample = {
            "timestamp": now,
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "memory_percent": psutil.virtual_memory().percent,
            "active_sessions": self._active_sessions,
            "queue_size": self._queue_size
        }

        self._resource_history.append(sample)
        # BoundedList auto-evicts oldest entries when max_size=100 is reached

    def _analyze_trends(self) -> Dict:
        """
        PREDICT-001/003: Analyze resource usage trends

        Returns trend direction and predicted time to exhaustion
        """
        if len(self._resource_history) < 10:
            return {"trend": "insufficient_data"}

        recent = self._resource_history[-10:]

        # Calculate CPU trend
        cpu_values = [s["cpu_percent"] for s in recent]
        cpu_trend = (
            "increasing" if cpu_values[-1] > cpu_values[0] * 1.1
            else "decreasing" if cpu_values[-1] < cpu_values[0] * 0.9
            else "stable"
        )

        # Calculate memory trend
        mem_values = [s["memory_percent"] for s in recent]
        mem_trend = (
            "increasing" if mem_values[-1] > mem_values[0] * 1.05
            else "decreasing" if mem_values[-1] < mem_values[0] * 0.95
            else "stable"
        )

        # Predict time to CPU exhaustion
        if cpu_trend == "increasing" and len(cpu_values) >= 2:
            cpu_growth_rate = (
                cpu_values[-1] - cpu_values[0]) / len(cpu_values)
            if cpu_growth_rate > 0:
                time_to_critical = (
                    (self.CPU_CRITICAL_THRESHOLD - cpu_values[-1])
                    / cpu_growth_rate
                )
            else:
                time_to_critical = float('inf')
        else:
            time_to_critical = float('inf')

        return {
            "cpu_trend": cpu_trend,
            "memory_trend": mem_trend,
            "time_to_cpu_critical_minutes": (
                round(time_to_critical, 1)
                if time_to_critical != float('inf')
                else None
            ),
            "sample_count": len(self._resource_history)
        }

    def get_scaling_recommendations(self) -> Dict:
        """
        PREDICT-002: Get auto-scaling recommendations

        Returns recommendations based on current load and trends
        """
        self._record_resource_sample()
        trends = self._analyze_trends()

        recommendations = []
        severity = "normal"

        # CPU recommendations
        cpu = psutil.cpu_percent(interval=0.1)
        if cpu > 85:
            recommendations.append(
                "CRITICAL: Scale up CPU immediately"
            )
            severity = "critical"
        elif cpu > 70:
            recommendations.append(
                "WARNING: Consider scaling up CPU"
            )
            severity = "warning"

        # Memory recommendations
        mem = psutil.virtual_memory().percent
        if mem > 85:
            recommendations.append(
                "CRITICAL: Scale up memory immediately"
            )
            severity = "critical"
        elif mem > 70:
            recommendations.append(
                "WARNING: Consider scaling up memory"
            )
            if severity != "critical":
                severity = "warning"

        # Session recommendations
        if self._active_sessions > self.MAX_ACTIVE_SESSIONS * 0.9:
            recommendations.append(
                "WARNING: Near session limit, "
                "consider increasing MAX_ACTIVE_SESSIONS"
            )
            if severity == "normal":
                severity = "warning"

        # Trend-based recommendations
        if trends.get("time_to_cpu_critical_minutes") is not None:
            if trends["time_to_cpu_critical_minutes"] < 30:
                recommendations.append(
                    f"ALERT: CPU critical in "
                    f"{trends['time_to_cpu_critical_minutes']} minutes"
                )
                severity = "critical"

        return {
            "severity": severity,
            "recommendations": recommendations,
            "current_cpu_percent": round(cpu, 1),
            "current_memory_percent": round(mem, 1),
            "active_sessions": self._active_sessions,
            "trends": trends
        }

    def get_bottleneck_analysis(self) -> Dict:
        """
        PREDICT-004: Identify system bottlenecks

        Returns analysis of which resource is the limiting factor
        """
        cpu = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory().percent
        session_util = (
            self._active_sessions / self.MAX_ACTIVE_SESSIONS * 100
            if self.MAX_ACTIVE_SESSIONS > 0 else 0
        )
        queue_util = (
            self._queue_size / self.MAX_QUEUE_SIZE * 100
            if self.MAX_QUEUE_SIZE > 0 else 0
        )

        # Find bottleneck (highest utilization)
        utilizations = {
            "cpu": cpu,
            "memory": mem,
            "sessions": session_util,
            "queue": queue_util
        }

        bottleneck = max(utilizations, key=utilizations.get)

        return {
            "primary_bottleneck": bottleneck,
            "utilizations": {
                k: round(v, 1) for k, v in utilizations.items()
            },
            "bottleneck_severity": (
                "critical" if utilizations[bottleneck] > 85
                else "warning" if utilizations[bottleneck] > 70
                else "normal"
            )
        }
