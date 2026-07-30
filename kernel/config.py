"""
A.B.S.O.L.U.T.E. Kernel Configuration
Central configuration for all kernel components

Author: Inventor Mironov Mykhailo Viktorovych
"""

from pathlib import Path
from typing import Dict, Any

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# =========================================================================
# DATABASE CONFIGURATION (SQLite for Development)
# =========================================================================

DATABASE_CONFIG = {
    "type": "sqlite",
    "databases": {
        "realityforge": str(DATA_DIR / "realityforge.db"),
        "license_server": str(DATA_DIR / "license_server.db"),
        "kernel": str(DATA_DIR / "kernel.db"),
    },
    "settings": {
        "timeout": 30,
        "isolation_level": "DEFERRED",
        "check_same_thread": False,
    }
}

# =========================================================================
# ENGINE CONFIGURATION
# =========================================================================

ENGINE_CONFIG = {
    "engine_1": {
        "name": "Traditional SIMD",
        "max_qubits": 1023,
        "module": "engines.wasm_bridge",
        "class": "WASMBridgeEngine",
        "tier": "starter",
    },
    "engine_2": {
        "name": "Log-Scalar",
        "max_qubits": 5_000_000_000,
        "module": "engines.wasm_bridge",
        "class": "WASMBridgeEngine",
        "tier": "professional",
    },
    "engine_3": {
        "name": "Unlimited Sovereign",
        "max_qubits": 18_446_744_073_709_551_615,  # u64::MAX
        "module": "engines.wasm_bridge",
        "class": "WASMBridgeEngine",
        "tier": "unlimited",
    },
}

# =========================================================================
# LICENSE SERVER CONFIGURATION
# =========================================================================

LICENSE_CONFIG = {
    "server_url": "http://localhost:8000",  # Local for development
    "timeout": 10,
    "retry_count": 3,
    "cache_ttl": 86400,  # 24 hours (seconds)
    "validate_on_startup": True,
}

# =========================================================================
# RESOURCE MANAGEMENT CONFIGURATION
# =========================================================================

RESOURCE_CONFIG = {
    "max_concurrent_sessions": 100,
    "max_memory_percent": 80,  # Don't exceed 80% RAM
    "max_cpu_percent": 90,  # Don't exceed 90% CPU
    "computation_timeout": 300,  # 5 minutes max per computation
    "queue_size": 10000,
    "check_interval": 5,  # Check resources every 5 seconds
}

# =========================================================================
# MONITORING CONFIGURATION
# =========================================================================

MONITOR_CONFIG = {
    "enabled": True,
    "metrics_interval": 60,  # Record metrics every 60 seconds
    "log_level": "INFO",
    "log_file": str(LOGS_DIR / "kernel.log"),
    "performance_tracking": True,
    "max_log_size_mb": 100,
    "log_rotation_count": 5,
}

# =========================================================================
# DEMO MODE CONFIGURATION
# =========================================================================

DEMO_CONFIG = {
    "enabled": True,
    "max_qubits": 500,
    "max_targets": 100,
    "session_duration": 3600,  # 1 hour (seconds)
    "max_computations": 50,
    "watermark": "DEMO",
}

# =========================================================================
# SECURITY CONFIGURATION
# =========================================================================

SECURITY_CONFIG = {
    "enable_threat_detection": True,
    "enable_behavioral_analytics": True,
    "enable_watermarking": True,
    "enable_blockchain_registry": True,
    "max_failed_auth_attempts": 5,
    "lockout_duration": 3600,  # 1 hour (seconds)
}

# =========================================================================
# PERFORMANCE TARGETS
# =========================================================================

PERFORMANCE_TARGETS = {
    "min_ops_per_sec": 10_000_000,  # 10M ops/sec minimum
    "max_latency_ms": 100,  # Maximum 100ms per computation
    "max_error_rate": 0.01,  # Less than 1% error rate
    "max_memory_growth_mb": 50,  # Less than 50MB growth per hour
    "uptime_target": 99.9,  # 99.9% uptime
}
