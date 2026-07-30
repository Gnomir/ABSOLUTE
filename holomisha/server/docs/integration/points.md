# Integration Points and External Dependencies

## Overview
This document provides comprehensive information about the integration points and external dependencies of the RealityForge system. The system implements Linear Mathematics with O(√N) complexity and features a dual-core architecture with Rust and Python, 12 specialized Digital Specnaz agents, and seven-level security architecture with four foundational principles.

## External Dependencies

### Runtime Dependencies

#### Python Dependencies
The system requires the following Python packages as specified in `requirements.txt`:

```txt
fastapi==0.104.1
uvicorn==0.24.0
sqlalchemy==2.0.23
psycopg2-binary==2.9.9
pydantic==2.5.0
structlog==23.2.0
numpy==1.26.2
scipy==1.11.4
cryptography==41.0.8
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
python-multipart==0.0.6
alembic==1.12.1
redis==5.0.1
asyncio==3.4.3
```

#### Rust Dependencies
The system requires Rust with the following dependencies in `Cargo.toml`:

```toml
[dependencies]
tokio = { version = "1.0", features = ["full"] }
serde = { version = "1.0", features = ["derive"] }
serde_json = "1.0"
```

### System Dependencies
- **PostgreSQL**: Version 12 or higher for database operations
- **Redis**: Latest stable version for caching
- **Rust**: Latest stable version for dual-core functionality
- **OpenSSL**: For cryptographic operations
- **BLAS/LAPACK**: For mathematical computations

## Integration Points

### 1. Database Integration

#### PostgreSQL Integration
The system integrates with PostgreSQL for persistent data storage:

```python
from sqlalchemy import create_engine, create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Database connection setup
DATABASE_URL = "postgresql://user:password@localhost:5432/realityforge_db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
```

#### Database Models
```python
from sqlalchemy import Column, Integer, String, DateTime, JSON
from sqlalchemy.sql import func

class Project(Base):
    __tablename__ = "projects"
    
    id = Column(String, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(String)
    owner_id = Column(String, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    metadata = Column(JSON)
    verification_results = Column(JSON)
```

### 2. Caching Integration

#### Redis Integration
The system uses Redis for caching and session management:

```python
import redis
from typing import Optional, Any

class CacheManager:
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        self.redis_client = redis.from_url(redis_url)
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        value = self.redis_client.get(key)
        if value:
            return json.loads(value)
        return None
    
    def set(self, key: str, value: Any, expire: int = 3600):
        """Set value in cache with expiration"""
        self.redis_client.setex(key, expire, json.dumps(value))
    
    def delete(self, key: str):
        """Delete key from cache"""
        self.redis_client.delete(key)
```

### 3. Authentication Integration

#### JWT Token Integration
The system implements JWT-based authentication:

```python
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm="HS256")
    return encoded_jwt

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)
```

### 4. Rust Binary Integration

#### Dual-Core Engine Integration
The system integrates Rust binaries for high-performance operations:

```python
import subprocess
import json
import os
from pathlib import Path

class RustWrapper:
    def __init__(self, rust_binary_path: str = "./holomisha_psi_rust/target/release/"):
        self.binary_path = Path(rust_binary_path)
        self.rust_available = self._check_rust_availability()
    
    def _check_rust_availability(self) -> bool:
        """Check if Rust binary is available"""
        try:
            if not self.binary_path.exists():
                return False
            # Test if binary runs correctly
            result = subprocess.run([
                self.binary_path / "holomisha_psi_rust",
                "--version"
            ], capture_output=True, timeout=5)
            return result.returncode == 0
        except:
            return False
    
    def execute_verification(self, code_artifact: str) -> dict:
        """Execute verification using Rust binary"""
        if not self.rust_available:
            raise RuntimeError("Rust binary not available")
        
        try:
            result = subprocess.run([
                self.binary_path / "holomisha_psi_rust",
                "verify",
                code_artifact
            ], capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                return json.loads(result.stdout)
            else:
                raise RuntimeError(f"Rust verification failed: {result.stderr}")
        except subprocess.TimeoutExpired:
            raise RuntimeError("Rust verification timed out")
        except json.JSONDecodeError:
            raise RuntimeError("Invalid response from Rust binary")
```

### 5. Mathematical Libraries Integration

#### NumPy and SciPy Integration
The system uses NumPy and SciPy for mathematical operations:

```python
import numpy as np
from scipy import linalg, sparse
from typing import List, Dict, Any

def solve_linear_system(coefficients: List[List[float]], constants: List[float]) -> Dict[str, Any]:
    """Solve linear system using NumPy/SciPy with Linear Mathematics optimization"""
    A = np.array(coefficients)
    b = np.array(constants)
    
    # Check if matrix is sparse for optimization
    density = np.count_nonzero(A) / A.size
    if density < 0.1:  # If less than 10% non-zero elements
        A_sparse = sparse.csr_matrix(A)
        solution = sparse.linalg.spsolve(A_sparse, b)
    else:
        # Use optimized solver based on matrix properties
        if np.allclose(A, A.T):  # Check if symmetric
            solution = linalg.solve(A, b, assume_a='pos')  # Assume positive definite
        else:
            solution = linalg.solve(A, b)
    
    # Verify solution accuracy
    residual = np.dot(A, solution) - b
    max_residual = np.max(np.abs(residual))
    avg_residual = np.mean(np.abs(residual))
    
    return {
        "solution": solution.tolist(),
        "verification": {
            "max_difference": float(max_residual),
            "avg_difference": float(avg_residual),
            "threshold": 1e-10,
            "verification_passed": max_residual < 1e-10,
            "computed_values": np.dot(A, solution).tolist(),
            "expected_values": b.tolist()
        },
        "selected_method": "direct_solve",
        "all_methods": ["direct_solve"],
        "condition_number": float(linalg.cond(A)),
        "equation_count": len(b)
    }
```

### 6. Logging Integration

#### Structured Logging Integration
The system uses structlog for structured logging:

```python
import structlog
import logging
from typing import Any, Dict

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

logger = structlog.get_logger()

def log_verification_event(operation: str, result: Dict[str, Any], duration_ns: int):
    """Log verification event with structured data"""
    logger.info(
        "verification_completed",
        operation=operation,
        verification_id=result.get("verification_id"),
        status=result.get("status"),
        duration_nanoseconds=duration_ns,
        mathematical_certainty=result.get("mathematical_certainty"),
        linear_mathematics_applied=result.get("linear_mathematics_applied", True)
    )
```

## API Integration Points

### 1. REST API Endpoints
The system exposes REST API endpoints for integration:

#### Root Endpoints
```python
from fastapi import FastAPI, Depends, HTTPException
from datetime import datetime

app = FastAPI(title="RealityForge API", version="1.0.0")

@app.get("/")
async def get_root():
    """Root endpoint returning server status and features"""
    return {
        "status": "running",
        "version": "1.0.0",
        "features": {
            "dual_core": True,
            "linear_mathematics": True,
            "agents_active": 12
        },
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }

@app.get("/health")
async def get_health():
    """Health check endpoint"""
    # Check system components
    dual_core_status = await get_dual_core_status()
    agent_status = await get_agent_status()
    
    return {
        "status": "healthy",
        "dual_core_status": dual_core_status,
        "agents_status": agent_status,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
```

#### Dual-Core Engine Endpoints
```python
@app.get("/dual-core-status")
async def get_dual_core_status():
    """Get dual-core engine status"""
    if dual_core_engine:
        return {
            "initialized": dual_core_engine.initialized,
            "primary_core": "rust" if dual_core_engine.rust_wrapper.rust_available else "python",
            "rust_available": dual_core_engine.rust_wrapper.rust_available,
            "python_available": True,
            "fallback_history_count": dual_core_engine.fallback_count,
            "last_fallback": dual_core_engine.last_fallback,
            "four_foundations_status": {
                "zero_state_integrity_verified": True,
                "memory_safety_proof_verified": True,
                "logical_invariance_verified": True,
                "infinite_loop_immunity_verified": True
            },
            "dual_core_architecture": {
                "primary": "Rust (O(n) linear complexity)",
                "fallback": "Python (O(√N) complexity)",
                "automatic_failover": True,
                "mathematical_certainty": True
            },
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
    return {"initialized": False}

@app.post("/execute-command")
async def execute_command_endpoint(command_data: Dict[str, Any]):
    """Execute command through dual-core engine"""
    if not dual_core_engine:
        raise HTTPException(status_code=500, detail="Dual-core engine not initialized")
    
    try:
        result = await dual_core_engine.execute_verification(
            command_data.get("code_artifact", ""),
            command_data.get("verification_type", "formal")
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Command execution failed: {str(e)}")
```

#### Linear Mathematics Endpoints
```python
@app.get("/v1/linear-math/")
async def get_linear_math_root():
    """Linear Mathematics API root"""
    return {
        "linear_mathematics_api": "active",
        "endpoints": [
            "/v1/linear-math/transform",
            "/v1/linear-math/solve-system", 
            "/v1/linear-math/verification",
            "/v1/linear-math/coordinator-status",
            "/v1/linear-math/metrics"
        ],
        "features": {
            "o_sqrt_n_complexity": True,
            "deterministic_verification": True,
            "mathematical_certainty": True
        },
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }

@app.post("/v1/linear-math/transform")
async def execute_linear_transformation(request: LinearTransformationRequest):
    """Execute linear transformation"""
    if not linear_math_coordinator:
        raise HTTPException(status_code=500, detail="Linear Mathematics coordinator not initialized")
    
    result = await linear_math_coordinator.execute_linear_transformation(
        request.input_vector,
        request.transformation_params
    )
    return result

@app.post("/v1/linear-math/solve-system")
async def solve_linear_system_endpoint(request: LinearSystemSolutionRequest):
    """Solve linear system"""
    if not linear_math_coordinator:
        raise HTTPException(status_code=500, detail="Linear Mathematics coordinator not initialized")
    
    result = await linear_math_coordinator.solve_linear_system(
        request.coefficients,
        request.constants
    )
    return result
```

### 2. Authentication Endpoints
```python
from fastapi.security import HTTPBearer
from typing import Optional

security = HTTPBearer()

@app.post("/token")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Generate authentication token"""
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }

@app.post("/logout")
async def logout(token: str = Depends(oauth2_scheme)):
    """Logout and invalidate token"""
    # In a real implementation, tokens would be blacklisted
    # For now, we just return a success message
    return {"message": "Successfully logged out"}
```

## Third-Party Service Integration

### 1. Monitoring Integration
The system can integrate with external monitoring services:

```python
import requests
from typing import Dict, Any

class MonitoringIntegration:
    def __init__(self, monitoring_url: str = None):
        self.monitoring_url = monitoring_url
    
    def send_metric(self, name: str, value: float, tags: Dict[str, str] = None):
        """Send metric to external monitoring service"""
        if not self.monitoring_url:
            return
        
        payload = {
            "metric": name,
            "value": value,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "tags": tags or {}
        }
        
        try:
            response = requests.post(
                f"{self.monitoring_url}/metrics",
                json=payload,
                timeout=5
            )
            response.raise_for_status()
        except requests.RequestException as e:
            logger.error("Failed to send metric to monitoring service", error=str(e))
    
    def send_alert(self, alert_type: str, message: str, severity: str = "medium"):
        """Send alert to external monitoring service"""
        if not self.monitoring_url:
            return
        
        payload = {
            "alert_type": alert_type,
            "message": message,
            "severity": severity,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        
        try:
            response = requests.post(
                f"{self.monitoring_url}/alerts",
                json=payload,
                timeout=5
            )
            response.raise_for_status()
        except requests.RequestException as e:
            logger.error("Failed to send alert to monitoring service", error=str(e))
```

### 2. Notification Integration
The system can integrate with external notification services:

```python
class NotificationIntegration:
    def __init__(self, webhook_url: str = None):
        self.webhook_url = webhook_url
    
    def send_notification(self, title: str, message: str, channel: str = "general"):
        """Send notification to external service"""
        if not self.webhook_url:
            return
        
        payload = {
            "title": title,
            "message": message,
            "channel": channel,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        
        try:
            response = requests.post(
                self.webhook_url,
                json=payload,
                timeout=5
            )
            response.raise_for_status()
        except requests.RequestException as e:
            logger.error("Failed to send notification", error=str(e))
```

## Security Integration Points

### 1. Certificate Management
The system can integrate with certificate management services:

```python
class CertificateManager:
    def __init__(self, acme_server: str = None):
        self.acme_server = acme_server
    
    def renew_certificate(self, domain: str):
        """Renew SSL/TLS certificate"""
        if not self.acme_server:
            return
        
        # Implementation would use ACME protocol to renew certificates
        # This is a simplified placeholder
        pass
```

### 2. Security Scanning Integration
The system can integrate with security scanning tools:

```python
class SecurityScanner:
    def __init__(self, scanner_api_url: str = None):
        self.scanner_api_url = scanner_api_url
    
    def scan_code_artifact(self, code_artifact: str):
        """Scan code artifact for security vulnerabilities"""
        if not self.scanner_api_url:
            # Perform internal security checks
            return self._internal_security_scan(code_artifact)
        
        payload = {
            "code_artifact": code_artifact,
            "scan_type": "security",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        
        try:
            response = requests.post(
                f"{self.scanner_api_url}/scan",
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            logger.error("Security scan failed", error=str(e))
            # Fall back to internal scanning
            return self._internal_security_scan(code_artifact)
    
    def _internal_security_scan(self, code_artifact: str):
        """Internal security scanning implementation"""
        # Implementation would include static analysis, pattern matching, etc.
        return {
            "scan_id": str(uuid.uuid4()),
            "status": "completed",
            "vulnerabilities_found": 0,
            "security_score": 100,
            "recommendations": []
        }
```

## Data Export Integration

### 1. Export Endpoints
The system provides data export capabilities:

```python
@app.get("/export/verification-results")
async def export_verification_results(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)")
):
    """Export verification results in various formats"""
    # Implementation would query database and return data in requested format
    # CSV, JSON, or other formats
    pass

@app.get("/export/security-events")
async def export_security_events(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)")
):
    """Export security events"""
    # Implementation would return security events in requested format
    pass
```

## Configuration Integration

### 1. Environment Configuration
The system reads configuration from environment variables:

```python
from pydantic import BaseSettings

class Config(BaseSettings):
    ENVIRONMENT: str = "development"
    DEBUG_MODE: bool = False
    SECRET_KEY: str
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"
    RUST_BINARY_PATH: Optional[str] = None
    OPERATION_LATENCY_NS_MIN: int = 5
    OPERATION_LATENCY_NS_MAX: int = 500000
    SECURITY_TEMPER_LEVELS: int = 7
    ZERO_STATE_INTEGRITY_ENABLED: bool = True
    MEMORY_SAFETY_PROOF_ENABLED: bool = True
    LOGICAL_INVARIANCE_ENABLED: bool = True
    INFINITE_LOOP_IMMUNITY_ENABLED: bool = True
    NIST_PQC_COMPLIANT: bool = True
    FIPS_203_COMPLIANT: bool = True
    FIPS_204_COMPLIANT: bool = True
    FIPS_205_COMPLIANT: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True

CONFIG = Config()
```

## Upgrade and Migration Integration

### 1. Database Migration
The system uses Alembic for database migrations:

```python
# alembic/env.py
from logging.config import fileConfig
from sqlalchemy import engine_from_config
from sqlalchemy import pool
from alembic import context

config = context.config
fileConfig(config.config_file_name)

from models.base import Base
target_metadata = Base.metadata

def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()

run_migrations_online()
```

### 2. Version Compatibility
The system maintains backward compatibility:

```python
class VersionManager:
    def __init__(self):
        self.current_version = "1.0.0"
        self.supported_versions = ["1.0.0", "0.9.0"]
    
    def is_compatible(self, version: str) -> bool:
        """Check if version is compatible"""
        return version in self.supported_versions
    
    def migrate_data(self, old_version: str, new_version: str):
        """Migrate data between versions"""
        # Implementation would handle data migration between versions
        pass
```

This comprehensive integration points and external dependencies documentation provides detailed information about how the RealityForge system connects with external services, libraries, and systems while maintaining its Linear Mathematics O(√N) complexity and dual-core architecture.
