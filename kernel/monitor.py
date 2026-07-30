"""
A.B.S.O.L.U.T.E. Kernel Monitor

Performance monitoring and metrics collection for all computations.
Tracks execution times, throughput, error rates, and engine utilization.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
import time
import logging
from typing import Dict, List
from collections import defaultdict

logger = logging.getLogger(__name__)


class KernelMonitor:
    """
    Performance monitor for A.B.S.O.L.U.T.E. KERNEL
    
    Tracks:
    - Total computations processed
    - Average execution time
    - Operations per second (throughput)
    - Error rates
    - Engine utilization distribution
    - Latency percentiles (p50, p95, p99)
    """
    
    def __init__(self):
        """Initialize Kernel Monitor"""
        self._total_computations = 0
        self._successful_computations = 0
        self._failed_computations = 0
        self._total_execution_time_ms = 0.0
        self._execution_times: List[float] = []
        self._engine_utilization: Dict[str, int] = defaultdict(int)
        self._errors: List[Dict] = []
        self._start_time = time.time()
        
        logger.info("KernelMonitor initialized")
    
    def record_computation(self, computation: Dict):
        """
        Record a completed computation
        
        Args:
            computation: Computation result dict with:
                - engine_used: str
                - execution_time_ms: float
                - ops_per_sec: float
                - qubits_processed: int
                - success: bool
        """
        self._total_computations += 1
        
        execution_time = computation.get("execution_time_ms", 0.0)
        success = computation.get("success", False)
        engine = computation.get("engine_used", "unknown")
        
        # Track execution time
        self._total_execution_time_ms += execution_time
        self._execution_times.append(execution_time)
        
        # Keep only last 10,000 execution times for percentile calculation
        if len(self._execution_times) > 10_000:
            self._execution_times = self._execution_times[-10_000:]
        
        # Track success/failure
        if success:
            self._successful_computations += 1
        else:
            self._failed_computations += 1
            error_msg = computation.get("error", "Unknown error")
            self._errors.append({
                "timestamp": time.time(),
                "engine": engine,
                "error": error_msg,
                "execution_time_ms": execution_time
            })
            
            # Keep only last 1000 errors
            if len(self._errors) > 1000:
                self._errors = self._errors[-1000:]
        
        # Track engine utilization
        self._engine_utilization[engine] += 1
        
        # Log every 100th computation
        if self._total_computations % 100 == 0:
            stats = self.get_performance_stats()
            logger.info(
                f"Performance checkpoint: "
                f"total={self._total_computations}, "
                f"avg_time={stats['avg_execution_time_ms']:.2f}ms, "
                f"ops_per_sec={stats['overall_ops_per_sec']:,.0f}, "
                f"error_rate={stats['error_rate']:.2f}%"
            )
    
    def get_performance_stats(self) -> Dict:
        """
        Get comprehensive performance statistics
        
        Returns:
            Dict with performance metrics
        """
        uptime_seconds = time.time() - self._start_time
        
        # Calculate average execution time
        avg_execution_time = (
            self._total_execution_time_ms / self._total_computations
            if self._total_computations > 0
            else 0.0
        )
        
        # Calculate overall throughput
        overall_ops_per_sec = (
            self._total_computations / uptime_seconds
            if uptime_seconds > 0
            else 0.0
        )
        
        # Calculate error rate
        error_rate = (
            (self._failed_computations / self._total_computations * 100)
            if self._total_computations > 0
            else 0.0
        )
        
        # Calculate latency percentiles
        percentiles = self._calculate_percentiles()
        
        return {
            "total_computations": self._total_computations,
            "successful_computations": self._successful_computations,
            "failed_computations": self._failed_computations,
            "error_rate": error_rate,
            "uptime_seconds": uptime_seconds,
            "overall_ops_per_sec": overall_ops_per_sec,
            "avg_execution_time_ms": avg_execution_time,
            "total_execution_time_ms": self._total_execution_time_ms,
            "latency_percentiles": percentiles,
            "engine_utilization": dict(self._engine_utilization)
        }
    
    def _calculate_percentiles(self) -> Dict[str, float]:
        """Calculate latency percentiles (p50, p95, p99)"""
        if not self._execution_times:
            return {"p50": 0.0, "p95": 0.0, "p99": 0.0}
        
        sorted_times = sorted(self._execution_times)
        n = len(sorted_times)
        
        return {
            "p50": sorted_times[int(n * 0.50)],
            "p95": sorted_times[int(n * 0.95)],
            "p99": sorted_times[int(n * 0.99)],
            "min": sorted_times[0],
            "max": sorted_times[-1]
        }
    
    def get_engine_utilization(self) -> Dict:
        """Get engine utilization breakdown"""
        total = sum(self._engine_utilization.values())
        
        utilization = {}
        for engine, count in self._engine_utilization.items():
            utilization[engine] = {
                "count": count,
                "percentage": (count / total * 100) if total > 0 else 0.0
            }
        
        return utilization
    
    def get_recent_errors(self, limit: int = 10) -> List[Dict]:
        """Get most recent errors"""
        return self._errors[-limit:]
    
    def get_error_summary(self) -> Dict:
        """Get error summary statistics"""
        return {
            "total_errors": self._failed_computations,
            "error_rate": (
                (self._failed_computations / self._total_computations * 100)
                if self._total_computations > 0
                else 0.0
            ),
            "recent_errors": len(self._errors),
            "most_common_errors": self._get_most_common_errors()
        }
    
    def _get_most_common_errors(self) -> List[Dict]:
        """Get most common error types"""
        error_counts = defaultdict(int)
        
        for error in self._errors:
            error_counts[error["error"]] += 1
        
        # Sort by count
        sorted_errors = sorted(
            error_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        return [
            {"error": error, "count": count}
            for error, count in sorted_errors[:10]
        ]
    
    def reset_stats(self):
        """Reset all monitoring statistics (for testing)"""
        self._total_computations = 0
        self._successful_computations = 0
        self._failed_computations = 0
        self._total_execution_time_ms = 0.0
        self._execution_times = []
        self._engine_utilization = defaultdict(int)
        self._errors = []
        self._start_time = time.time()
        logger.info("KernelMonitor statistics reset")
