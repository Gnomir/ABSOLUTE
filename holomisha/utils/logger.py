import hashlib
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
"""
Structured logging setup for RealityForge
"""
import structlog
import logging
from datetime import datetime


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

@mathematical_certainty()
def setup_structured_logging():
    """Setup structured logging with structlog"""
    # Configure structlog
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
            structlog.processors.JSONRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Configure root logger
    logging.basicConfig(
        format="%(message)s",
        level=logging.INFO,
    )


@mathematical_certainty()
def get_logger(name=None):
    """Get a configured logger instance"""
    if name:
        return structlog.get_logger(name)
    return structlog.get_logger()


# Initialize structured logging when module is imported
setup_structured_logging()
