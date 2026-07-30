# Configuration Guide - RealityForge Quantum Security Platform

## Overview

The RealityForge platform is configured through the `config.py` file, which contains centralized configuration settings for all system components. The configuration supports both default values and environment variable overrides.

## Configuration Structure

Located in: `server/config.py`

### Core Configuration Dictionary

The main CONFIG dictionary contains all system-wide settings:

#### Quantum Engine Settings
- **`QUANTUM_ENGINE`**: Default `'DILITHIUM_CORE'`
  - Specifies the quantum engine implementation to use
  - Currently supports only Dilithium Core

- **`LINEAR_QUANTUM_MATH_ENABLED`**: Default `True`
  - Enables Linear Quantum Mathematics implementation
  - Required for O(√N) complexity operations

- **`DETERMINISTIC_MEASUREMENT`**: Default `True`
  - Enables deterministic measurement for quantum operations
  - Provides mathematical certainty instead of probabilistic results

#### Performance Metrics
- **`ASYMPTOTIC_COMPLEXITY_TARGET`**: Default `'O_N_SQRT'`
  - Defines the target complexity for quantum operations
  - Currently set to O(√N) for optimal performance

- **`NANOSECOND_OPERATIONS`**: Default `True`
  - Enables sub-millisecond quantum verification operations
  - Provides high-speed processing capabilities

- **`OPERATION_LATENCY_NS_MIN`**: Default `4000` (4,000 ns)
  - Minimum latency for quantum operations in nanoseconds

- **`OPERATION_LATENCY_NS_MAX`**: Default `40000` (40,000 ns)
  - Maximum latency for quantum operations in nanoseconds

#### Security Levels (7 Temper Levels)
- **`SECURITY_TEMPER_LEVELS`**: Default `7`
  - Sets the security hardening level (1-7)
  - Level 7 provides maximum security with total seclusion

- **`ZERO_STATE_INTEGRITY_ENABLED`**: Default `True`
  - Enables zero-state integrity verification
  - Ensures systems cannot enter unauthorized states

- **`MEMORY_SAFETY_PROOF_ENABLED`**: Default `True`
  - Enables memory safety proofs
  - Provides mathematical guarantees against memory corruption

- **`LOGICAL_INVARIANCE_ENABLED`**: Default `True`
  - Enables logical invariance checks
  - Ensures complete correspondence between code and business logic

- **`INFINITE_LOOP_IMMUNITY_ENABLED`**: Default `True`
  - Enables infinite loop immunity
  - Provides mathematical proof of termination

#### NIST Post-Quantum Cryptography Compliance
- **`NIST_PQC_FIPS_203_204_205_ENABLED`**: Default `True`
  - Enables compliance with NIST Post-Quantum Cryptography standards
  - Implements FIPS 203/204/205 for quantum-resistant security

#### Agent Configuration
- **`FORGE_MIND_COORDINATION_ENABLED`**: Default `True`
  - Enables the 12-Agent Digital Specnaz coordination system
  - Activates the Forge-Mind agent collaboration framework

- **`ACTIVE_AGENTS`**: Default from environment variable or `12`
  - Number of active agents (default is 12 for full Digital Specnaz system)
  - Can be overridden with ACTIVE_AGENTS environment variable

- **`AGENT_SCALING_ENABLED`**: Default from environment variable or `false`
  - Enables dynamic agent scaling
  - Set to 'true' to enable automatic scaling

- **`MAX_AGENTS`**: Default from environment variable or `24`
  - Maximum number of agents that can be instantiated
  - Prevents resource exhaustion

#### WASM Integration
- **`WASM_NATIVE_ENABLED`**: Default `True`
  - Enables WebAssembly native execution
  - Allows browser-native quantum verification

- **`BROWSER_QUANTUM_VERIFICATION`**: Default `True`
  - Enables quantum verification in browser environment
  - Provides client-side verification capabilities

#### API Settings
- **`API_VERSION`**: Default `'v1'`
  - Current API version
  - Used for versioning and compatibility

- **`MAX_CONCURRENT_REQUESTS`**: Default `1000`
  - Maximum number of concurrent API requests
  - Controls system load and resource usage

- **`RATE_LIMIT_WINDOW_SECONDS`**: Default `60`
  - Time window for rate limiting in seconds
  - Prevents API abuse and DoS attacks

#### Environment Settings
- **`ENVIRONMENT`**: Default from environment variable or `'development'`
  - Current environment setting
  - Options: 'development', 'staging', 'production'
  - Can be overridden with ENVIRONMENT environment variable

- **`DEBUG_MODE`**: Default from environment variable or `'False'`
  - Enables debug mode with additional logging
  - Set to 'true' to enable debugging
  - Can be overridden with DEBUG environment variable

#### Database Settings
- **`DATABASE_URL`**: Default from environment variable or `'sqlite:///realityforge.db'`
  - Database connection URL
  - Supports SQLite (default), PostgreSQL, MySQL
  - Can be overridden with DATABASE_URL environment variable

- **`DATABASE_POOL_SIZE`**: Default `20`
  - Size of the database connection pool
  - Controls concurrent database connections

#### Quantum Processing Units
- **`QUANTUM_CUBITS_ALLOCATED`**: Default from environment variable or `5`
  - Number of quantum cubits allocated per operation
  - Can be overridden with QUANTUM_CUBITS environment variable

#### Security Keys
- **`SECRET_KEY`**: Required from environment variable
  - Secret key for JWT token signing and encryption
  - Must be set as SECRET_KEY environment variable
  - Should be a strong, randomly generated string

#### External Service Integration
- **`GITHUB_API_ENABLED`**: Default `True`
  - Enables GitHub API integration
  - Used for repository analysis and security scanning

- **`LLM_INTEGRATION_ENABLED`**: Default `True`
  - Enables Large Language Model integration
  - Used for enhanced analysis capabilities

#### Audit Trail
- **`AUDIT_LOGGING_ENABLED`**: Default `True`
  - Enables comprehensive audit logging
  - Tracks all system operations and security events

- **`LOG_RETENTION_DAYS`**: Default `365`
  - Number of days to retain log files
  - Controls storage usage for audit logs

## Environment Variables

The system supports configuration through environment variables:

```
# Quantum settings
QUANTUM_CUBITS=10
ACTIVE_AGENTS=12
AGENT_SCALING_ENABLED=true
MAX_AGENTS=24

# Environment settings
ENVIRONMENT=production
DEBUG=false

# Database settings
DATABASE_URL=postgresql://user:pass@localhost/dbname

# Security settings
SECRET_KEY=your-super-secret-key-change-this-in-production

# Security levels
SECURITY_TEMPER_LEVELS=7
```

## Agent Configuration

The AGENT_CONFIG dictionary contains specialized configurations for each Digital Specnaz Agent:

### Digital Specnaz Agents
- **SCOUT**: Asset Inventory Mapping - Discovery of hidden entry points
- **TRACER**: Leak Path Analysis - Blocking data leaks
- **JUDGE**: Formal Logic Proof - Final verdict on integrity
- **GHOST_HUNTER**: Behavioral Ghost Analysis - Detection of logical backdoors
- **AEGIS**: Quantum Entropy Scan - Resistance to quantum attacks
- **SMITH**: Hot-Patching Generation - Automatic patch creation
- **SENTINEL**: Shadow Comparison - Detection of Reality Breach
- **ORACLE**: Teacher-Student Model - Predicting Zero-Day attacks
- **INQUISITOR**: Deep-fake Code Analysis - Auditing third-party libraries
- **ARCHITECT**: Cloud Access Invariance - Proof of cloud configuration
- **VALIDATOR**: Syntax Smelting - Guarantee of memory safety
- **EXORCIST**: Firmware Smelting - Purification of firmware

## Mathematical Constants

The MATHEMATICAL_CONSTANTS dictionary contains constants for quantum operations:
- **`LINEAR_TRANSFORMATION_MATRIX_ENABLED`**: Default `True`
- **`DETERMINISTIC_SAMPLING_ENABLED`**: Default `True`
- **`FORMAL_VERIFICATION_SOLVER`**: Default `'LINEAR_MATH_ONLY'`
- **`PROOF_OF_BUG_ABSOLUTE_ABSENCE`**: Default `True`
- **`DIGITAL_FORGE_TEMPER_LEVELS`**: Default `7`

## Configuration Functions

### `get_config(key, default=None)`
Retrieves a configuration value by key with an optional default value.

**Parameters**:
- `key`: Configuration key to retrieve
- `default`: Default value if key is not found

**Returns**: Configuration value or default

**Example**:
```python
from config import get_config
debug_mode = get_config('DEBUG_MODE', False)
```

### `get_agent_config(agent_name)`
Retrieves configuration for a specific agent.

**Parameters**:
- `agent_name`: Name of the agent to get configuration for

**Returns**: Agent configuration dictionary

**Example**:
```python
from config import get_agent_config
scout_config = get_agent_config('SCOUT')
```

## Setup Instructions

### Development Environment
1. Create a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Linux/macOS
   .venv\Scripts\activate     # Windows
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Set up environment variables:
   ```bash
   export SECRET_KEY="your-super-secret-key-change-this-in-production"
   export ENVIRONMENT="development"
   export DEBUG="true"
   ```

### Production Environment
1. Configure security settings:
   - Set a strong SECRET_KEY
   - Disable DEBUG_MODE
   - Set ENVIRONMENT to "production"

2. Database configuration:
   - Set DATABASE_URL to production database
   - Configure appropriate connection pooling

3. Security hardening:
   - Set SECURITY_TEMPER_LEVELS to 7 (maximum)
   - Enable all security features

## Configuration Validation

The system validates configuration at startup:
- Checks that SECRET_KEY is properly set
- Verifies database connectivity
- Validates quantum engine settings
- Confirms security level appropriateness

## Troubleshooting

### Common Issues
1. **Missing SECRET_KEY**: Set SECRET_KEY environment variable
2. **Database Connection Issues**: Verify DATABASE_URL format
3. **Performance Issues**: Adjust MAX_CONCURRENT_REQUESTS
4. **Agent Issues**: Check ACTIVE_AGENTS configuration

### Configuration Changes
Configuration changes require application restart to take effect, except for some runtime-adjustable settings.
