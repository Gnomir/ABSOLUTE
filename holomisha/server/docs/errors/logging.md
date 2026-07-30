# Error Handling and Logging Mechanisms

## Overview
This document provides comprehensive information about the error handling and logging mechanisms in the RealityForge system. The system implements Linear Mathematics with O(√N) complexity and features a dual-core architecture with Rust and Python, 12 specialized Digital Specnaz agents, and seven-level security architecture with four foundational principles.

## Error Handling Architecture

### Exception Hierarchy
The system implements a comprehensive exception hierarchy:

```python
class RealityForgeError(Exception):
    """Base exception for all RealityForge errors"""
    def __init__(self, message: str, error_code: str = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.timestamp = datetime.utcnow()


class VerificationError(RealityForgeError):
    """Base exception for verification-related errors"""
    pass


class SecurityError(RealityForgeError):
    """Base exception for security-related errors"""
    pass


class LinearMathematicsError(RealityForgeError):
    """Base exception for Linear Mathematics-related errors"""
    pass


class DualCoreError(RealityForgeError):
    """Base exception for dual-core engine errors"""
    pass


class AgentCoordinationError(RealityForgeError):
    """Base exception for agent coordination errors"""
    pass
```

### Error Handling Patterns

#### 1. Try-Catch with Context
```python
def execute_verification_with_error_handling(code_artifact: str, verification_type: str):
    """Execute verification with comprehensive error handling"""
    try:
        result = dual_core_engine.execute_verification(
            code_artifact=code_artifact,
            verification_type=verification_type
        )
        logger.info(
            "verification_successful",
            verification_type=verification_type,
            code_artifact_len=len(code_artifact)
        )
        return result
    except DualCoreError as e:
        logger.error(
            "dual_core_verification_failed",
            error=str(e),
            verification_type=verification_type,
            code_artifact_len=len(code_artifact)
        )
        raise
    except LinearMathematicsError as e:
        logger.error(
            "linear_mathematics_verification_failed",
            error=str(e),
            verification_type=verification_type,
            code_artifact_len=len(code_artifact)
        )
        # Attempt fallback verification
        try:
            return python_fallback_engine.execute_verification(
                code_artifact=code_artifact,
                verification_type=verification_type
            )
        except Exception as fallback_error:
            logger.error(
                "fallback_verification_failed",
                error=str(fallback_error),
                original_error=str(e)
            )
            raise VerificationError(
                f"Verification failed: {str(e)}, fallback also failed: {str(fallback_error)}",
                error_code="VERIFICATION_CRITICAL_FAILURE"
            )
    except Exception as e:
        logger.error(
            "unexpected_verification_error",
            error=str(e),
            verification_type=verification_type,
            code_artifact_len=len(code_artifact),
            traceback=traceback.format_exc()
        )
        raise VerificationError(
            f"Unexpected error during verification: {str(e)}",
            error_code="VERIFICATION_UNEXPECTED_ERROR"
        )
```

#### 2. Circuit Breaker Pattern
```python
import asyncio
from enum import Enum
from datetime import datetime, timedelta

class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = CircuitState.CLOSED
    
    async def call(self, func, *args, **kwargs):
        """Call function with circuit breaker protection"""
        if self.state == CircuitState.OPEN:
            if datetime.utcnow() - self.last_failure_time > timedelta(seconds=self.timeout):
                self.state = CircuitState.HALF_OPEN
            else:
                logger.warning("circuit_breaker_open", function=func.__name__)
                raise CircuitBreakerOpenError("Circuit breaker is open")
        
        try:
            result = await func(*args, **kwargs)
            self.on_success()
            return result
        except Exception as e:
            self.on_failure()
            raise
    
    def on_success(self):
        """Handle successful operation"""
        self.failure_count = 0
        self.state = CircuitState.CLOSED
    
    def on_failure(self):
        """Handle failed operation"""
        self.failure_count += 1
        self.last_failure_time = datetime.utcnow()
        
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
            logger.critical(
                "circuit_breaker_opened",
                failure_count=self.failure_count,
                threshold=self.failure_threshold
            )
```

#### 3. Retry Pattern
```python
import random
from typing import Callable, Type, Tuple

def retry_with_backoff(
    func: Callable,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,)
):
    """Execute function with exponential backoff retry"""
    for attempt in range(max_attempts):
        try:
            return func()
        except exceptions as e:
            if attempt == max_attempts - 1:
                logger.error(
                    "retry_attempts_exhausted",
                    function=func.__name__,
                    attempts=max_attempts,
                    error=str(e)
                )
                raise
            
            delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
            logger.warning(
                "retry_attempt",
                attempt=attempt + 1,
                max_attempts=max_attempts,
                delay=delay,
                error=str(e)
            )
            time.sleep(delay)
```

### API Error Handling
The system implements comprehensive API error handling:

```python
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
import traceback

@app.exception_handler(RealityForgeError)
async def realityforge_error_handler(request: Request, exc: RealityForgeError):
    """Handle RealityForge-specific errors"""
    logger.error(
        "realityforge_error",
        error_type=exc.__class__.__name__,
        message=exc.message,
        error_code=exc.error_code,
        url=str(request.url),
        method=request.method
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": exc.message,
            "error_code": exc.error_code,
            "timestamp": exc.timestamp.isoformat() + "Z"
        }
    )

@app.exception_handler(ValidationError)
async def validation_error_handler(request: Request, exc: ValidationError):
    """Handle validation errors"""
    logger.warning(
        "validation_error",
        errors=exc.errors(),
        url=str(request.url),
        method=request.method
    )
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": exc.errors(),
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions"""
    logger.critical(
        "unhandled_exception",
        error=str(exc),
        traceback=traceback.format_exc(),
        url=str(request.url),
        method=request.method
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected error occurred",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
    )
```

## Logging Architecture

### Structured Logging Configuration
The system uses structlog for structured logging:

```python
import structlog
import logging
from structlog.stdlib import LoggerFactory
from structlog.processors import JSONRenderer
from structlog.dev import ConsoleRenderer

# Configure structlog
def configure_logging():
    """Configure structured logging for the application"""
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            JSONRenderer() if CONFIG.ENVIRONMENT == "production" else ConsoleRenderer(colors=True)
        ],
        context_class=dict,
        logger_factory=LoggerFactory(),
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        cache_logger_on_first_use=True,
    )

configure_logging()
logger = structlog.get_logger()
```

### Log Categories and Levels

#### 1. Debug Level
Used for detailed diagnostic information:

```python
logger.debug(
    "detailed_debug_info",
    function="solve_linear_system",
    coefficients_shape=(100, 100),
    constants_length=100,
    selected_algorithm="lu_decomposition"
)
```

#### 2. Info Level
Used for general operational information:

```python
logger.info(
    "verification_completed",
    verification_id="vf-12345",
    verification_type="formal",
    duration_ms=150.23,
    mathematical_certainty=0.95,
    linear_mathematics_applied=True
)
```

#### 3. Warning Level
Used for potential issues that don't stop execution:

```python
logger.warning(
    "performance_degradation_detected",
    current_response_time_ms=2500,
    threshold_ms=1000,
    operation="linear_transformation",
    input_size=10000
)
```

#### 4. Error Level
Used for errors that affect functionality but don't crash the system:

```python
logger.error(
    "database_connection_failed",
    host="localhost",
    port=5432,
    database="realityforge_db",
    retry_count=3,
    error="Connection timeout"
)
```

#### 5. Critical Level
Used for severe errors that may cause system failure:

```python
logger.critical(
    "security_breach_detected",
    event_type="unauthorized_access",
    source_ip="192.168.1.100",
    attempted_operation="modify_verification_result",
    security_level=7
)
```

### Specialized Loggers

#### 1. Security Logger
```python
security_logger = structlog.get_logger("security")

def log_security_event(event_type: str, details: dict, severity: str = "info"):
    """Log security-related events with appropriate context"""
    security_logger.log(
        getattr(logging, severity.upper()),
        event_type,
        **details
    )

# Example usage
log_security_event(
    "authentication_success",
    {
        "user_id": "user-123",
        "ip_address": "192.168.1.100",
        "method": "jwt_token",
        "token_validity_ns": 3600000000000
    }
)
```

#### 2. Performance Logger
```python
performance_logger = structlog.get_logger("performance")

def log_performance_metric(operation: str, duration_ns: int, metadata: dict = None):
    """Log performance metrics for operations"""
    perf_data = {
        "operation": operation,
        "duration_nanoseconds": duration_ns,
        "duration_microseconds": duration_ns / 1000,
        "duration_milliseconds": duration_ns / 1000000,
        "complexity_class": "O(√N)" if duration_ns < 1000000 else "higher"
    }
    
    if metadata:
        perf_data.update(metadata)
    
    performance_logger.info("performance_metric", **perf_data)
```

#### 3. Verification Logger
```python
verification_logger = structlog.get_logger("verification")

def log_verification_result(
    verification_id: str,
    verification_type: str,
    result: str,
    duration_ns: int,
    mathematical_certainty: float = None,
    linear_mathematics_applied: bool = True
):
    """Log verification results with mathematical context"""
    verification_data = {
        "verification_id": verification_id,
        "verification_type": verification_type,
        "result": result,
        "duration_nanoseconds": duration_ns,
        "linear_mathematics_applied": linear_mathematics_applied,
        "deterministic_verification": True
    }
    
    if mathematical_certainty is not None:
        verification_data["mathematical_certainty"] = mathematical_certainty
    
    verification_logger.info("verification_completed", **verification_data)
```

### Log Context Management
The system uses context managers for consistent logging:

```python
from contextlib import contextmanager

@contextmanager
def log_context(operation: str, **context_data):
    """Context manager for consistent logging context"""
    start_time = time.perf_counter_ns()
    logger.bind(operation=operation, **context_data)
    
    try:
        yield
        duration = time.perf_counter_ns() - start_time
        logger.info(
            "operation_completed",
            operation=operation,
            duration_nanoseconds=duration,
            status="success"
        )
    except Exception as e:
        duration = time.perf_counter_ns() - start_time
        logger.error(
            "operation_failed",
            operation=operation,
            duration_nanoseconds=duration,
            error=str(e),
            status="failed"
        )
        raise
    finally:
        logger.unbind("operation", *context_data.keys())

# Example usage
with log_context("execute_linear_transformation", input_size=1000):
    result = linear_math_coordinator.execute_linear_transformation(input_vector)
```

### Error Reporting and Alerting

#### 1. Error Aggregation
```python
from collections import defaultdict, Counter
from datetime import datetime, timedelta

class ErrorAggregator:
    def __init__(self, aggregation_window_minutes: int = 5):
        self.aggregation_window = timedelta(minutes=aggregation_window_minutes)
        self.error_counts = Counter()
        self.error_details = defaultdict(list)
        self.last_aggregation = datetime.utcnow()
    
    def record_error(self, error_type: str, details: dict):
        """Record an error for aggregation"""
        self.error_counts[error_type] += 1
        self.error_details[error_type].append({
            "timestamp": datetime.utcnow(),
            "details": details
        })
    
    def get_aggregated_errors(self) -> dict:
        """Get aggregated error information"""
        current_time = datetime.utcnow()
        aggregated = {
            "timestamp": current_time.isoformat() + "Z",
            "time_window_start": (
                current_time - self.aggregation_window
            ).isoformat() + "Z",
            "error_counts": dict(self.error_counts),
            "unique_error_types": len(self.error_counts)
        }
        
        return aggregated
    
    def should_alert(self) -> bool:
        """Determine if alerting threshold is reached"""
        total_errors = sum(self.error_counts.values())
        unique_errors = len(self.error_counts)
        
        # Alert if more than 10 errors or more than 3 unique error types in window
        return total_errors > 10 or unique_errors > 3
```

#### 2. Alerting System
```python
class AlertManager:
    def __init__(self, webhook_urls: list = None):
        self.webhook_urls = webhook_urls or []
        self.aggregator = ErrorAggregator()
        self.alert_thresholds = {
            "high_error_rate": 10,  # errors per minute
            "critical_error": 1,    # any critical error
            "security_event": 1     # any security event
        }
    
    def process_error(self, error_type: str, severity: str, details: dict):
        """Process error and determine if alerting is needed"""
        self.aggregator.record_error(error_type, details)
        
        # Check for alert conditions
        if self._should_alert(error_type, severity):
            self._send_alert(error_type, severity, details)
    
    def _should_alert(self, error_type: str, severity: str) -> bool:
        """Determine if an alert should be sent"""
        if severity.lower() in ["critical", "error"]:
            return True
        
        if self.aggregator.should_alert():
            return True
        
        return False
    
    def _send_alert(self, error_type: str, severity: str, details: dict):
        """Send alert to configured endpoints"""
        alert_payload = {
            "alert_type": "system_error",
            "error_type": error_type,
            "severity": severity,
            "details": details,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "service": "RealityForge",
            "environment": CONFIG.ENVIRONMENT
        }
        
        for webhook_url in self.webhook_urls:
            try:
                response = requests.post(webhook_url, json=alert_payload, timeout=5)
                response.raise_for_status()
            except requests.RequestException as e:
                logger.error("alert_delivery_failed", webhook_url=webhook_url, error=str(e))
```

### Log Rotation and Retention

#### 1. File Rotation Configuration
```python
import logging.handlers

def setup_file_logging(log_dir: str = "logs"):
    """Setup file logging with rotation"""
    import os
    os.makedirs(log_dir, exist_ok=True)
    
    # Create rotating file handler
    file_handler = logging.handlers.RotatingFileHandler(
        filename=os.path.join(log_dir, "application.log"),
        maxBytes=100 * 1024 * 1024,  # 100 MB
        backupCount=10
    )
    
    # Create error-specific handler
    error_handler = logging.handlers.RotatingFileHandler(
        filename=os.path.join(log_dir, "errors.log"),
        maxBytes=50 * 1024 * 1024,  # 50 MB
        backupCount=5
    )
    
    # Configure handlers
    file_handler.setLevel(logging.INFO)
    error_handler.setLevel(logging.ERROR)
    
    # Add handlers to root logger
    logging.getLogger().addHandler(file_handler)
    logging.getLogger().addHandler(error_handler)
```

#### 2. Log Archival
```python
import gzip
import shutil
from pathlib import Path

def archive_old_logs(log_directory: str = "logs", days_old: int = 30):
    """Archive logs older than specified days"""
    log_path = Path(log_directory)
    
    for log_file in log_path.glob("*.log"):
        if log_file.stat().st_mtime < (time.time() - (days_old * 24 * 3600)):
            # Compress the log file
            archive_path = log_file.with_suffix(log_file.suffix + ".gz")
            with open(log_file, 'rb') as f_in:
                with gzip.open(archive_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            
            # Remove original file after compression
            log_file.unlink()
            
            logger.info("log_archived", original_file=str(log_file), archive_file=str(archive_path))
```

### Distributed Tracing Integration
The system supports distributed tracing for complex operations:

```python
import uuid
from contextvars import ContextVar

# Context variable to track trace ID
trace_id_var: ContextVar[str] = ContextVar('trace_id', default=None)

class TracingMiddleware:
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        
        # Generate or extract trace ID
        trace_id = self._extract_or_generate_trace_id(scope)
        trace_id_var.set(trace_id)
        
        # Add trace ID to logger context
        structlog.contextvars.bind_contextvars(trace_id=trace_id)
        
        try:
            await self.app(scope, receive, send)
        finally:
            # Clear context after request
            structlog.contextvars.clear_contextvars()
    
    def _extract_or_generate_trace_id(self, scope) -> str:
        """Extract trace ID from headers or generate new one"""
        headers = dict(scope['headers'])
        
        # Check for existing trace ID in headers
        trace_header = headers.get(b'x-trace-id')
        if trace_header:
            return trace_header.decode('utf-8')
        
        # Generate new trace ID
        return str(uuid.uuid4())

# Add middleware to application
app.add_middleware(TracingMiddleware)
```

### Error Recovery Patterns

#### 1. Graceful Degradation
```python
class GracefulDegradationHandler:
    def __init__(self):
        self.degradation_levels = {
            "full_service": 0,
            "reduced_functionality": 1,
            "essential_only": 2,
            "maintenance_mode": 3
        }
        self.current_level = "full_service"
    
    def handle_error_and_degrade(self, error: Exception) -> str:
        """Handle error and determine appropriate degradation level"""
        error_type = type(error).__name__
        
        if isinstance(error, (DualCoreError, LinearMathematicsError)):
            # Critical errors affecting core functionality
            self.current_level = "reduced_functionality"
            logger.warning(
                "service_degraded",
                reason="core_functionality_affected",
                error_type=error_type
            )
        elif isinstance(error, SecurityError):
            # Security errors require immediate attention
            self.current_level = "essential_only"
            logger.critical(
                "security_triggered_degradation",
                error_type=error_type
            )
        else:
            # Other errors may not require degradation
            logger.info(
                "error_handled_no_degradation",
                error_type=error_type
            )
            return "full_service"
        
        return self.current_level
    
    def is_functionality_available(self, feature: str) -> bool:
        """Check if specific functionality is available at current degradation level"""
        availability_map = {
            "verification": self.current_level in ["full_service", "reduced_functionality"],
            "linear_mathematics": self.current_level in ["full_service", "reduced_functionality"],
            "agent_coordination": self.current_level == "full_service",
            "advanced_analytics": self.current_level == "full_service"
        }
        
        return availability_map.get(feature, False)
```

#### 2. Circuit Breaker Integration
```python
class CircuitBreakerIntegration:
    def __init__(self):
        self.circuit_breakers = {}
    
    def get_circuit_breaker(self, service_name: str) -> CircuitBreaker:
        """Get or create circuit breaker for service"""
        if service_name not in self.circuit_breakers:
            self.circuit_breakers[service_name] = CircuitBreaker(
                failure_threshold=5,
                timeout=60
            )
        return self.circuit_breakers[service_name]
    
    async def call_with_circuit_breaker(self, service_name: str, func, *args, **kwargs):
        """Call function with circuit breaker protection"""
        cb = self.get_circuit_breaker(service_name)
        
        try:
            return await cb.call(func, *args, **kwargs)
        except CircuitBreakerOpenError:
            logger.warning(
                "circuit_breaker_protected_call",
                service=service_name,
                fallback_action="return_cached_result"
            )
            # Return cached or default result
            return self._get_fallback_result(service_name)
    
    def _get_fallback_result(self, service_name: str):
        """Get fallback result when circuit breaker is open"""
        # Implementation would return cached data or default values
        # appropriate for the service
        return {"status": "degraded", "service": service_name}
```

This comprehensive error handling and logging mechanisms documentation provides detailed information about how the RealityForge system manages errors and logs events while maintaining its Linear Mathematics O(√N) complexity and dual-core architecture.
