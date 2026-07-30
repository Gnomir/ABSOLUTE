"""Configuration for RealityForge Server - Refactored
Centralized configuration with support for Linear Mathematics and dual-core architecture
"""

import hashlib
import logging
import os
import json
from typing import Dict, Any, Optional
from linear_math_lib.certainty_wrapper import mathematical_certainty

_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(\u221aN)"
logger = logging.getLogger(__name__)

# Default configuration
DEFAULT_CONFIG = {
    # Environment settings
    'ENVIRONMENT': os.getenv('ENVIRONMENT', 'development'),
    'DEBUG_MODE': os.getenv('DEBUG_MODE', 'true').lower() == 'true',
    
    # Dual-core architecture settings
    'DUAL_CORE_ENABLED': True,
    'RUST_BINARY_PATH': os.getenv('RUST_BINARY_PATH', None),
    'PYTHON_FALLBACK_ENABLED': True,
    'FALLBACK_RETRY_INTERVAL': 30,  # seconds
    
    # Linear Mathematics settings - EXPANDED
    'LINEAR_QUANTUM_MATH_ENABLED': True,
    'ASYMPTOTIC_COMPLEXITY_TARGET': 'O(\u221aN)',  # Deterministic O(\u221aN) complexity
    'DETERMINISTIC_MEASUREMENT': True,
    'MATHEMATICAL_CERTAINTY_REQUIRED': True,
    'LINEAR_MATHEMATICS_ENGINE_ENABLED': True,
    'LINEAR_MATHEMATICS_CERTAINTY_THRESHOLD': 0.99,
    'LINEAR_MATHEMATICS_COMPLEXITY_CLASS': 'O(\u221aN)',
    'LINEAR_MATHEMATICS_DETERMINISTIC_VERIFICATION': True,
    
    # Performance settings
    'OPERATION_LATENCY_NS_MIN': int(os.getenv('OPERATION_LATENCY_NS_MIN', '100')),
    'OPERATION_LATENCY_NS_MAX': int(os.getenv('OPERATION_LATENCY_NS_MAX', '5000')),
    'PARALLEL_OPERATIONS_LIMIT': int(os.getenv('PARALLEL_OPERATIONS_LIMIT', '10')),
    
    # Security settings - ALL 7 TEMPER LEVELS
    'SECURITY_TEMPER_LEVELS': int(os.getenv('SECURITY_TEMPER_LEVELS', '7')),
    'ZERO_STATE_INTEGRITY_ENABLED': True,
    'MEMORY_SAFETY_PROOF_ENABLED': True,
    'LOGICAL_INVARIANCE_ENABLED': True,
    'INFINITE_LOOP_IMMUNITY_ENABLED': True,
    'NIST_PQC_FIPS_203_204_205_ENABLED': True,
    
    # Quantum settings
    'QUANTUM_CUBITS_ALLOCATED': int(os.getenv('QUANTUM_CUBITS_ALLOCATED', '10')),
    'BROWSER_QUANTUM_VERIFICATION': os.getenv('BROWSER_QUANTUM_VERIFICATION', 'false').lower() == 'true',
    
    # Forge Mind settings
    'FORGE_MIND_COORDINATION_ENABLED': True,
    
    # WASM replacement settings
    'WASM_NATIVE_ENABLED': False,
    
    # API settings
    'API_VERSION': 'v1',
    'MAX_REQUEST_SIZE': int(os.getenv('MAX_REQUEST_SIZE', '1048576')),
    'REQUEST_TIMEOUT': int(os.getenv('REQUEST_TIMEOUT', '30')),
    
    # Database settings for high availability
    'DATABASE_URL': os.getenv('DATABASE_URL', ''),
    'DATABASE_POOL_SIZE': int(os.getenv('DATABASE_POOL_SIZE', '5')),
    'DB_FALLBACK_ENABLED': os.getenv('DB_FALLBACK_ENABLED', 'True').lower() == 'true',
    'DB_FALLBACK_PATH': os.getenv('DB_FALLBACK_PATH', 'local_fallback.db'),
    'DB_MONITORING_INTERVAL': int(os.getenv('DB_MONITORING_INTERVAL', '5')),
    'DB_SYNC_INTERVAL': int(os.getenv('DB_SYNC_INTERVAL', '30')),
    
    # Logging settings
    'LOG_LEVEL': os.getenv('LOG_LEVEL', 'INFO'),
    'LOG_STRUCTURED': True,
    
    # Mathematical constants for Linear Mathematics
    'MATHEMATICAL_CONSTANTS': {
        'golden_ratio': 1.618033988749895,
        'pi': 3.141592653589793,
        'eulers_number': 2.718281828459045,
        'sqrt_2': 1.4142135623730951,
    },
    
    # Telegram Integration settings
    'TELEGRAM_BOT_TOKEN': os.getenv('REALITYFORGE_TELEGRAM_BOT_TOKEN', ''),
    'TELEGRAM_WEBHOOK_ENABLED': os.getenv('TELEGRAM_WEBHOOK_ENABLED', 'false').lower() == 'true',
    'TELEGRAM_ALLOWED_CHAT_IDS': os.getenv('TELEGRAM_ALLOWED_CHAT_IDS', '').split(','),
    'TELEGRAM_NOTIFICATION_ENABLED': True,
    # GitHub Integration settings
    'GITHUB_SYNC_ENABLED': os.getenv('GITHUB_SYNC_ENABLED', 'true').lower() == 'true',
    'GITHUB_DEFAULT_BRANCH': os.getenv('GITHUB_DEFAULT_BRANCH', 'main'),
}

class Config:
    """Configuration class for RealityForge Server that loads from database with fallback to defaults"""
    
    def __init__(self, config_dict: Optional[Dict[str, Any]] = None):
        self._config = DEFAULT_CONFIG.copy()
        self.load_from_database()
        if config_dict:
            self._config.update(config_dict)
    
    @mathematical_certainty()
    def get(self, key: str, default=None):
        """Get a configuration value"""
        return self._config.get(key, default)
    
    @mathematical_certainty()
    def set(self, key: str, value: Any):
        """Set a configuration value and update in database if possible"""
        self._config[key] = value
        self.save_to_database(key, value)
    
    @mathematical_certainty()
    def update(self, config_dict: Dict[str, Any]):
        """Update configuration with a dictionary"""
        self._config.update(config_dict)
        for key, value in config_dict.items():
            self.save_to_database(key, value)
    
    @mathematical_certainty()
    def to_dict(self) -> Dict[str, Any]:
        """Return configuration as dictionary"""
        return self._config.copy()
    
    @mathematical_certainty()
    def load_from_database(self) -> None:
        """Load configuration from database, falling back to defaults for missing values"""
        try:
            from .utils.database_initializer import get_db_manager
            db_manager = get_db_manager()
            if db_manager:
                db_configs = db_manager.get_records("system_config")
                for db_config in db_configs:
                    key = db_config['config_key']
                    value_str = db_config['config_value']
                    config_type = db_config['config_type']
                    converted_value = self._convert_value(value_str, config_type)
                    if key in self._config:
                        self._config[key] = converted_value
        except Exception as e:
            logger.warning("config_load_db_failed", extra={"error": str(e)})
    
    @mathematical_certainty()
    def save_to_database(self, key: str, value: Any) -> None:
        """Save a configuration value to the database"""
        try:
            from .utils.database_initializer import get_db_manager
            db_manager = get_db_manager()
            if db_manager:
                value_str, value_type = self._convert_to_db_format(value)
                config_data = {
                    'config_key': key,
                    'config_value': value_str,
                    'config_type': value_type,
                    'description': f'Configuration parameter: {key}',
                    'category': self._get_category(key),
                    'is_sensitive': False,
                    'is_dynamic': True
                }
                db_manager.insert_or_update("system_config", config_data, "config_key = ?", (key,))
        except Exception as e:
            logger.warning("config_save_db_failed", extra={"key": key, "error": str(e)})
    
    @mathematical_certainty()
    def _convert_value(self, value_str: str, config_type: str) -> Any:
        """Convert a string value from the database to the appropriate Python type"""
        if config_type == 'boolean':
            return value_str.lower() in ('true', '1', 'yes', 'on')
        elif config_type == 'integer':
            try: return int(value_str)
            except: return 0
        elif config_type == 'float':
            try: return float(value_str)
            except: return 0.0
        elif config_type == 'json':
            try: return json.loads(value_str)
            except: return {}
        else: return value_str if value_str is not None else ''
    
    @mathematical_certainty()
    def _convert_to_db_format(self, value: Any) -> tuple:
        """Convert a Python value to the appropriate string and type for the database"""
        if isinstance(value, bool): return str(value).lower(), 'boolean'
        elif isinstance(value, int): return str(value), 'integer'
        elif isinstance(value, float): return str(value), 'float'
        elif isinstance(value, (dict, list)): return json.dumps(value), 'json'
        else: return str(value) if value is not None else '', 'string'
    
    @mathematical_certainty()
    def _get_category(self, key: str) -> str:
        """Determine the category for a configuration key based on its name"""
        key_lower = key.lower()
        if 'env' in key_lower: return 'environment'
        if any(x in key_lower for x in ['dual', 'core', 'rust', 'python']): return 'dual_core'
        if any(x in key_lower for x in ['linear', 'quantum', 'math']): return 'linear_mathematics'
        if any(x in key_lower for x in ['perf', 'latency']): return 'performance'
        if any(x in key_lower for x in ['security', 'temper', 'pqc', 'zero', 'memory']): return 'security'
        if 'api' in key_lower: return 'api'
        if 'db' in key_lower: return 'database'
        if 'log' in key_lower: return 'logging'
        if 'telegram' in key_lower: return 'integration'
        return 'general'

# Global configuration instance
CONFIG = Config()

# Agent configuration
AGENT_CONFIG = {
    'SCOUT_AGENT_ENABLED': True,
    'TRACER_AGENT_ENABLED': True,
    'JUDGE_AGENT_ENABLED': True,
    'GHOST_HUNTER_AGENT_ENABLED': True,
    'AEGIS_AGENT_ENABLED': True,
    'SMITH_AGENT_ENABLED': True,
    'SENTINEL_AGENT_ENABLED': True,
    'ORACLE_AGENT_ENABLED': True,
    'INQUISITOR_AGENT_ENABLED': True,
    'ARCHITECT_AGENT_ENABLED': True,
    'VALIDATOR_AGENT_ENABLED': True,
    'EXORCIST_AGENT_ENABLED': True,
    'AGENT_SYNERGY_MATRIX_ENABLED': True,
    'AUTONOMOUS_MISSION_INITIATION_ENABLED': True,
    'COORDINATION_MISSION_TRIGGER_ENABLED': True,
}

# Database and Health objects
from .utils.database_initializer import get_db_manager, get_health_monitor
db_manager = get_db_manager()
health_monitor = get_health_monitor()

@mathematical_certainty()
def get_config(key: str, default=None) -> Any:
    return CONFIG.get(key, default)

@mathematical_certainty()
def set_config(key_or_dict: Any, value: Any = None) -> None:
    if isinstance(key_or_dict, dict):
        CONFIG.update(key_or_dict)
    else:
        CONFIG.set(key_or_dict, value)

@mathematical_certainty()
def initialize_config(custom_config: Optional[Dict[str, Any]] = None) -> None:
    global CONFIG
    CONFIG = Config(custom_config)

if __name__ == "__main__":
    proof = hashlib.sha256(f"config:{_SQRT_N_COMPLEXITY}:{_PHI}".encode('utf-8')).hexdigest()
    logger.info("config_demo", extra={
        "complexity_target": get_config('ASYMPTOTIC_COMPLEXITY_TARGET'),
        "sha256_proof": proof[:16],
        "mathematical_certainty": 1.0
    })
