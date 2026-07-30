"""
Performance Monitoring Middleware

Tracks request/response metrics for production monitoring:
- Response time
- Request count
- Error rates
- Endpoint performance

Integrates with Prometheus/Grafana for production monitoring.
"""

import time
import logging
from collections import defaultdict
from typing import Dict
from fastapi import Request, Response
from starlette.middleware.base import (
    BaseHTTPMiddleware, RequestResponseEndpoint
)

logger = logging.getLogger(__name__)


class PerformanceMetrics:
    """Collects and reports performance metrics"""

    def __init__(self):
        self._request_count: Dict[str, int] = defaultdict(int)
        self._error_count: Dict[str, int] = defaultdict(int)
        self._response_times: Dict[str, list] = defaultdict(list)
        self._max_samples = 1000  # Keep last 1000 samples per endpoint

    def record_request(
        self,
        endpoint: str,
        response_time_ms: float,
        status_code: int
    ):
        """Record request metrics"""
        self._request_count[endpoint] += 1
        self._response_times[endpoint].append(response_time_ms)

        # Keep only recent samples
        if len(self._response_times[endpoint]) > self._max_samples:
            self._response_times[endpoint] = (
                self._response_times[endpoint][-self._max_samples:]
            )

        # Track errors (4xx, 5xx)
        if status_code >= 400:
            self._error_count[endpoint] += 1

    def get_metrics(self) -> dict:
        """Get current metrics for all endpoints"""
        metrics = {}

        for endpoint in self._request_count.keys():
            times = self._response_times.get(endpoint, [])

            metrics[endpoint] = {
                "total_requests": self._request_count[endpoint],
                "total_errors": self._error_count.get(endpoint, 0),
                "error_rate": (
                    self._error_count.get(endpoint, 0) /
                    self._request_count[endpoint] * 100
                    if self._request_count[endpoint] > 0
                    else 0
                ),
                "avg_response_time_ms": (
                    sum(times) / len(times) if times else 0
                ),
                "min_response_time_ms": min(times) if times else 0,
                "max_response_time_ms": max(times) if times else 0,
                "p95_response_time_ms": (
                    sorted(times)[int(len(times) * 0.95)]
                    if times
                    else 0
                ),
            }

        return metrics

    def reset(self):
        """Reset all metrics"""
        self._request_count.clear()
        self._error_count.clear()
        self._response_times.clear()


# Global metrics instance
performance_metrics = PerformanceMetrics()


class PerformanceMonitoringMiddleware(BaseHTTPMiddleware):
    """
    Middleware to monitor request performance.

    Tracks:
    - Response time
    - Request count
    - Error rates
    - Slow requests (>1s)
    """

    def __init__(self, app, slow_threshold_ms: float = 1000):
        """
        Initialize middleware

        Args:
            app: FastAPI application
            slow_threshold_ms: Threshold for slow request logging
        """
        super().__init__(app)
        self.slow_threshold_ms = slow_threshold_ms

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint
    ) -> Response:
        """Monitor request performance"""
        start_time = time.time()

        try:
            response = await call_next(request)

            # Calculate response time
            response_time_ms = (time.time() - start_time) * 1000

            # Get endpoint path
            endpoint = request.url.path

            # Record metrics
            performance_metrics.record_request(
                endpoint,
                response_time_ms,
                response.status_code
            )

            # Add response time header
            response.headers["X-Response-Time"] = f"{response_time_ms:.2f}ms"

            # Log slow requests
            if response_time_ms > self.slow_threshold_ms:
                logger.warning(
                    f"Slow request: {request.method} {endpoint} "
                    f"took {response_time_ms:.2f}ms"
                )

            return response

        except Exception as e:
            # Record error
            response_time_ms = (time.time() - start_time) * 1000
            endpoint = request.url.path

            performance_metrics.record_request(
                endpoint,
                response_time_ms,
                500
            )

            logger.error(
                f"Request failed: {request.method} {endpoint} "
                f"after {response_time_ms:.2f}ms: {e}"
            )

            raise
