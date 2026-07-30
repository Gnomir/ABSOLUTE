"""
Structured Logging Configuration for RealityForge Server
"""

import hashlib
import structlog
import logging
import sys
from datetime import datetime


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

def setup_structured_logging():
    """Setup structured logging for the application"""
    
    # Configure the underlying logging framework
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        stream=sys.stdout,
    )
    
    # Configure structlog with standard, working processors
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.filter_by_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer() # Correct usage without invalid serializer
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

def get_logger(name=None):
    """Get a configured logger instance"""
    if name:
        return structlog.get_logger(name)
    return structlog.get_logger()

if __name__ == "__main__":
    setup_structured_logging()
    logger = get_logger()
    logger.info("logger_setup_completed", component="logging_system")
