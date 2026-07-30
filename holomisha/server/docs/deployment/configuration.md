# Deployment and Configuration Guide

## Overview
This document provides comprehensive instructions for deploying and configuring the RealityForge system. The system implements Linear Mathematics with O(√N) complexity and features a dual-core architecture with Rust and Python, 12 specialized Digital Specnaz agents, and seven-level security architecture with four foundational principles.

## Prerequisites

### System Requirements
- **Operating System**: Linux (Ubuntu 20.04+ recommended) or Windows 10/11
- **Processor**: Multi-core processor with SSE4.1 support
- **Memory**: Minimum 8GB RAM (16GB recommended)
- **Storage**: Minimum 50GB free space
- **Network**: Stable internet connection for dependency installation

### Software Dependencies
- **Python**: Version 3.9 or higher
- **Rust**: Latest stable version (for dual-core functionality)
- **PostgreSQL**: Version 12 or higher
- **Redis**: Latest stable version (for caching)
- **Docker**: Latest stable version (optional, for containerized deployment)
- **Git**: Latest stable version

### Security Prerequisites
- Hardware security module (HSM) or secure key storage (recommended)
- SSL/TLS certificates for production deployment
- Firewall configured to allow required ports
- VPN or secure network access for administrative tasks

## Installation

### 1. Clone the Repository
```bash
git clone https://github.com/realityforge/server_new.git
cd server_new
```

### 2. Set up Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Python Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Install Rust Components
```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source ~/.cargo/env
# Verify installation
rustc --version
```

### 5. Compile Rust Binaries
```bash
cd holomisha_psi_rust
cargo build --release
cd ..
```

## Configuration

### 1. Environment Variables
Create a `.env` file in the project root with the following variables:

```env
# Application Settings
ENVIRONMENT=production
DEBUG_MODE=false

# Security Settings
SECRET_KEY=your-very-secure-secret-key-here
DATABASE_URL=postgresql://username:password@localhost:5432/realityforge_db
REDIS_URL=redis://localhost:6379/0

# Rust Binary Path
RUST_BINARY_PATH=./holomisha_psi_rust/target/release/

# Operation Latency Settings (in nanoseconds)
OPERATION_LATENCY_NS_MIN=5
OPERATION_LATENCY_NS_MAX=500000

# Security Settings
SECURITY_TEMPER_LEVELS=7
ZERO_STATE_INTEGRITY_ENABLED=true
MEMORY_SAFETY_PROOF_ENABLED=true
LOGICAL_INVARIANCE_ENABLED=true
INFINITE_LOOP_IMMUNITY_ENABLED=true

# NIST PQC Compliance Settings
NIST_PQC_COMPLIANT=true
FIPS_203_COMPLIANT=true
FIPS_204_COMPLIANT=true
FIPS_205_COMPLIANT=true

# Server Settings
HOST=0.0.0.0
PORT=8000
WORKERS=4

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json
```

### 2. Database Configuration
#### PostgreSQL Setup
```sql
-- Create database
CREATE DATABASE realityforge_db;

-- Create user with appropriate permissions
CREATE USER realityforge_user WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE realityforge_db TO realityforge_user;

-- Enable required extensions
\c realityforge_db
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
```

#### Run Database Migrations
```bash
# If using Alembic for migrations
alembic upgrade head
```

### 3. Configuration File
The system uses a `config.py` file for application configuration:

```python
from pydantic import BaseSettings
from typing import Optional

class Config(BaseSettings):
    ENVIRONMENT: str = "development"
    DEBUG_MODE: bool = False
    SECRET_KEY: str
    DATABASE_URL: str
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

## Deployment Options

### Option 1: Standalone Deployment

#### 1. Prepare the Application
```bash
# Ensure all dependencies are installed
pip install -r requirements.txt

# Compile Rust binaries
cd holomisha_psi_rust && cargo build --release && cd ..

# Run database migrations
python -m alembic upgrade head
```

#### 2. Start the Application
```bash
# For development
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# For production
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

### Option 2: Docker Deployment

#### 1. Build Docker Images
```dockerfile
# Dockerfile for main application
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Rust
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
ENV PATH="/root/.cargo/bin:${PATH}"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Build Rust components
RUN cd holomisha_psi_rust && cargo build --release && cd ..

CMD ["gunicorn", "main:app", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "--bind", "0.0.0.0:8000"]
```

#### 2. Docker Compose Configuration
```yaml
# docker-compose.yml
version: '3.8'

services:
  app:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://user:password@db:5432/realityforge_db
      - REDIS_URL=redis://redis:6379/0
      - SECRET_KEY=${SECRET_KEY}
    depends_on:
      - db
      - redis
    volumes:
      - ./logs:/app/logs

  db:
    image: postgres:14
    environment:
      POSTGRES_DB: realityforge_db
      POSTGRES_USER: user
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  redis:
    image: redis:latest
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

volumes:
  postgres_data:
  redis_data:
```

#### 3. Deploy with Docker Compose
```bash
# Create environment file
echo "SECRET_KEY=your-secret-key" > .env

# Start services
docker-compose up -d
```

### Option 3: Kubernetes Deployment

#### 1. Kubernetes Manifests
```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: realityforge-app
spec:
  replicas: 3
  selector:
    matchLabels:
      app: realityforge-app
  template:
    metadata:
      labels:
        app: realityforge-app
    spec:
      containers:
      - name: app
        image: realityforge/app:latest
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: db-secret
              key: url
        - name: SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: app-secret
              key: secret-key
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "1Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: realityforge-service
spec:
  selector:
    app: realityforge-app
  ports:
    - protocol: TCP
      port: 80
      targetPort: 8000
  type: LoadBalancer
```

#### 2. Deploy to Kubernetes
```bash
# Apply manifests
kubectl apply -f deployment.yaml

# Check deployment status
kubectl get pods
```

## Security Configuration

### 1. Certificate Setup
For production deployments, configure SSL/TLS certificates:

```bash
# Generate self-signed certificate for testing
openssl req -x509 -newkey rsa:4096 -keyout key.pem -out cert.pem -days 365 -nodes -subj "/CN=localhost"

# For production, use certificates from a trusted CA
```

### 2. Security Hardening
Configure security settings in your environment:

```env
# Disable debug mode in production
DEBUG_MODE=false

# Use strong secret key (minimum 32 characters)
SECRET_KEY=generate-a-very-long-and-random-secret-key-here

# Restrict database access
DATABASE_URL=postgresql://restricted_user:password@localhost:5432/realityforge_db

# Configure security headers
SECURE_SSL_REDIRECT=true
SECURE_HSTS_SECONDS=31536000
SECURE_CONTENT_TYPE_NOSNIFF=true
SECURE_BROWSER_XSS_FILTER=true
```

### 3. NIST PQC Compliance
Ensure FIPS 203/204/205 compliance by configuring:

```env
# Enable NIST PQC compliance
NIST_PQC_COMPLIANT=true
FIPS_203_COMPLIANT=true  # ML-KEM (Module-Lattice-Based Key Encapsulation)
FIPS_204_COMPLIANT=true  # ML-DSA (Module-Lattice-Based Digital Signatures)
FIPS_205_COMPLIANT=true  # Additional post-quantum cryptographic standards
```

## Performance Tuning

### 1. Worker Configuration
Adjust the number of workers based on available CPU cores:

```env
# Number of workers should typically be 2 * number of CPU cores + 1
WORKERS=8  # For a 4-core system
```

### 2. Database Connection Pooling
Configure database connection pooling:

```python
# In your database configuration
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=20,  # Number of connections to maintain
    max_overflow=30,  # Additional connections beyond pool_size
    pool_pre_ping=True,  # Verify connections before use
)
```

### 3. Caching Configuration
Set up Redis for caching:

```env
# Redis configuration
REDIS_URL=redis://localhost:6379/0
CACHE_TTL=3600  # Cache time-to-live in seconds
```

## Monitoring and Logging

### 1. Logging Configuration
Configure structured logging:

```python
import structlog
import logging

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
```

### 2. Health Checks
The system provides health check endpoints:

```python
# Health check implementation
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "dual_core_status": {
            "primary_core": "rust",
            "rust_available": True,
            "python_available": True,
            "active_core": "rust"
        },
        "agents_status": {
            "total_agents": 12,
            "active_agents": 12,
            "last_mission_time": "2023-10-27T09:59:55Z"
        },
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
```

## Backup and Recovery

### 1. Database Backups
Schedule regular database backups:

```bash
#!/bin/bash
# backup.sh
DATE=$(date +%Y%m%d_%H%M%S)
pg_dump -h localhost -U realityforge_user -d realityforge_db > backup_$DATE.sql
gzip backup_$DATE.sql
```

### 2. Configuration Backups
Backup configuration files regularly:

```bash
# Backup configuration directory
tar -czf config_backup_$(date +%Y%m%d_%H%M%S).tar.gz .env config.py
```

## Troubleshooting

### 1. Common Issues

#### Rust Binary Not Found
- **Issue**: `FileNotFoundError: [Errno 2] No such file or directory: 'holomisha_psi_rust/target/release/'`
- **Solution**: Ensure Rust is installed and binaries are compiled:
```bash
cd holomisha_psi_rust
cargo build --release
```

#### Database Connection Failed
- **Issue**: `sqlalchemy.exc.OperationalError: (psycopg2.OperationalError) FATAL: database "realityforge_db" does not exist`
- **Solution**: Create the database as described in the Database Configuration section

#### Port Already in Use
- **Issue**: `OSError: [Errno 98] Address already in use`
- **Solution**: Kill the process using the port or use a different port:
```bash
lsof -i :8000  # Find process using port 8000
kill -9 <PID>   # Kill the process
```

### 2. Debugging Commands
```bash
# Check if Rust is available
rustc --version

# Check Python dependencies
pip list | grep -E "(fastapi|sqlalchemy|structlog)"

# Check database connectivity
python -c "import sqlalchemy; engine = sqlalchemy.create_engine('postgresql://...'); engine.connect()"

# Check if the server starts correctly
python -c "from main import app; print('Import successful')"
```

## Scaling

### Horizontal Scaling
The application is designed to scale horizontally:

1. **Load Balancer**: Use a load balancer to distribute requests across multiple instances
2. **Shared Database**: Ensure all instances connect to the same database
3. **Shared Cache**: Use Redis or similar for shared caching
4. **Stateless Design**: The application is stateless and can run multiple instances

### Vertical Scaling
For vertical scaling, increase resources:

1. **CPU**: More cores improve parallel processing
2. **Memory**: Increase RAM for larger cache sizes
3. **Storage**: Faster SSDs improve database performance

## Post-Deployment Verification

### 1. Verify System Status
```bash
# Check if the server is responding
curl http://localhost:8000/health

# Check dual-core status
curl http://localhost:8000/dual-core-status

# Verify Linear Mathematics endpoints
curl http://localhost:8000/v1/linear-math/
```

### 2. Test Verification Capabilities
```bash
# Test a simple verification
curl -X POST http://localhost:8000/execute-command \
  -H "Content-Type: application/json" \
  -d '{
    "operation": "verification",
    "code_artifact": "test code",
    "verification_type": "formal"
  }'
```

### 3. Verify Security Features
```bash
# Test authentication
curl -X POST http://localhost:8000/token \
  -H "Content-Type: application/json" \
  -d '{"username": "test", "password": "test"}'
```

## Maintenance

### Regular Maintenance Tasks
1. **Log Rotation**: Rotate logs to prevent disk space issues
2. **Database Maintenance**: Run vacuum and analyze operations
3. **Security Updates**: Regularly update dependencies
4. **Performance Monitoring**: Monitor system performance and adjust as needed

### Update Procedures
```bash
# Update Python dependencies
pip install --upgrade -r requirements.txt

# Update Rust components
cd holomisha_psi_rust
git pull origin main
cargo build --release
cd ..

# Run database migrations if needed
alembic upgrade head
```

This deployment and configuration guide ensures that the RealityForge system with its Linear Mathematics O(√N) complexity and dual-core architecture is properly deployed and configured for optimal performance and security.
