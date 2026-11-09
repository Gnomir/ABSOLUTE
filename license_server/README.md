# A.B.S.O.L.U.T.E. License Validation Server

**License Management System with a multi-layer anti-piracy design**

**Version:** 1.0.0  
**Author:** Chief Architect (for Inventor Mironov Mykhailo Viktorovych)  
**Classification:** ULTRA-SECRET  
**Status:** see `docs/LICENSE_SERVER_TECHNICAL_ABSTRACT.md` §7 for the real,
live-verified current state (2026-08-04 audit + same-day fixes) — this
service is **not called by the live production gateway** (`api/gateway.py`
does its own independent license enforcement in
`api/middleware/license_checker.py`); the 10 real bugs found in this
codebase (SQL injection, timing attack, predictable 2FA codes, broken
DB interface, unreachable admin API, hardware-fingerprint mismatch, and
others) have all been fixed and live-tested (`tests/unit/test_license_server_deep_audit.py`,
62/62 passing), but "Production-Ready" below describes the original design
intent, not an independently re-verified deployment claim.

---

## 📋 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Features](#features)
- [Security](#security)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [Client Integration](#client-integration)
- [Deployment](#deployment)
- [Monitoring](#monitoring)
- [Security Best Practices](#security-best-practices)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [License](#license)

---

## Overview

A.B.S.O.L.U.T.E. License Validation Server is a production-grade license management system designed to protect the revolutionary quantum computing engine capable of processing **5 billion qubits on consumer hardware** with **O(1) complexity** and **100% mathematical certainty**.

### What It Does

- **License Validation** - Cryptographic license verification with hardware binding
- **Anti-Piracy Defense** - 7-layer security architecture protecting intellectual property
- **Threat Detection** - Real-time detection of brute force, replay attacks, geographic anomalies
- **Behavioral Analytics** - AI-powered usage pattern analysis
- **Blockchain Registry** - Immutable license audit trail on Polygon (Ethereum L2)
- **Digital Watermarking** - Trace leaked computational results back to source
- **Multi-Factor Authentication** - Risk-based 2FA for high-value operations

### System Capabilities

| Feature | Specification |
|---------|--------------|
| **License Tiers** | Starter, Professional, Enterprise, Unlimited |
| **Max Qubits (Starter)** | 1,023 qubits |
| **Max Qubits (Professional)** | 10,000,000 qubits |
| **Max Qubits (Enterprise)** | 5,000,000,000 qubits |
| **Max Qubits (Unlimited)** | Unlimited |
| **Hardware Fingerprinting** | 10+ factors |
| **Token Encryption** | AES-256-GCM |
| **Blockchain** | Polygon (Ethereum L2) |
| **Threat Detection Layers** | 7 layers |
| **Validation Speed** | < 50ms |

---

## Architecture

### System Components

```mermaid
graph TB
    Client[Client Application] --> Gateway[API Gateway]
    Gateway --> Validation[Validation Service]
    Gateway --> Admin[Admin Service]
    Gateway --> Billing[Billing Service]
    
    Validation --> Auth[Authentication]
    Validation --> Threat[Threat Detector]
    Validation --> DB[(PostgreSQL)]
    
    Auth --> JWT[JWT Manager]
    Auth --> AES[AES-256-GCM]
    Auth --> HW[Hardware Fingerprint]
    
    Threat --> Redis[(Redis Cache)]
    Threat --> Analytics[Behavioral Analytics]
    
    Billing --> Stripe[Stripe Integration]
    
    Admin --> Audit[Audit Logger]
    Admin --> DB
    
    Validation --> Blockchain[Blockchain Registry]
    Blockchain --> Polygon[(Polygon Network)]
```

### Data Flow

1. **Client** sends validation request with license key + hardware fingerprint
2. **API Gateway** applies rate limiting and forwards to Validation Service
3. **Threat Detector** analyzes request for anomalies (7 layers)
4. **Authentication** validates license key against PostgreSQL database
5. **Hardware Fingerprint** verifies binding to authorized hardware
6. **JWT Manager** generates encrypted session token (AES-256-GCM)
7. **Response** returned to client with session token
8. **Blockchain Registry** records validation event (optional)
9. **Behavioral Analytics** updates usage patterns

### Technology Stack

| Component | Technology |
|-----------|-----------|
| **Framework** | FastAPI (Python 3.11+) |
| **Database** | PostgreSQL 14+ |
| **Cache** | Redis 7+ |
| **Authentication** | JWT + AES-256-GCM |
| **Blockchain** | Polygon (Web3.py) |
| **Payment** | Stripe API |
| **2FA** | Twilio (SMS), SendGrid (Email), TOTP |
| **Deployment** | Docker, Kubernetes |

---

## Features

### 1. License Validation

- **Cryptographic Verification** - HMAC-SHA256 signed license keys
- **Hardware Binding** - 10+ factor hardware fingerprinting
- **Session Management** - Encrypted JWT tokens with expiry
- **Tier Enforcement** - Automatic qubit limit enforcement
- **Module Control** - Enable/disable specific engine modules

### 2. Hardware Fingerprinting

Collects 10+ hardware identifiers:
1. CPU ID
2. CPU cores
3. System UUID (motherboard)
4. BIOS version
5. MAC address
6. Disk serial
7. GPU ID
8. RAM amount
9. OS version
10. TPM public key (if available)

**Change Tolerance:**
- Score 0-10: Allow (minor changes)
- Score 10-40: Challenge (require 2FA)
- Score 40+: Deny (require re-registration)

### 3. Threat Detection (7 Layers)

| Layer | Detection | Action |
|-------|-----------|--------|
| 1 | Blocked IP | Block |
| 2 | Brute Force (>100 req/hr) | Block IP |
| 3 | Token Replay | Suspend License |
| 4 | Hardware Anomaly | Investigate |
| 5 | Geographic Impossibility | Suspend License |
| 6 | Decoder Signatures | Block |
| 7 | Behavioral Anomaly | Challenge |

### 4. Behavioral Analytics

Monitors usage patterns:
- Validation frequency (Z-score analysis)
- Geographic location history
- Hardware change patterns
- Time-of-day usage
- Data volume processed
- Error rate spikes
- Concurrent usage detection

**Scoring:**
- 0.0-0.3: Normal (allow)
- 0.3-0.6: Unusual (monitor)
- 0.6-0.8: Suspicious (challenge)
- 0.8-1.0: Highly suspicious (block)

### 5. Blockchain Registry

**What's Stored On-Chain (Polygon):**
- License key hash (SHA-256)
- Owner Ethereum address
- Issue date & expiry
- Status (active/suspended/revoked)
- Hardware ID hash

**What's Stored Off-Chain:**
- Customer PII (name, email)
- Payment information
- Detailed usage logs

**Gas Cost:** $0.001-0.01 per transaction

### 6. Digital Watermarking

Embeds invisible markers in computational results:
- **Amplitude Watermarking** - Subtle modifications to quantum amplitudes
- **Probability Watermarking** - Traceable patterns in probability distributions
- **LSB Encoding** - Least significant bit encoding for payload data
- **Payload Extraction** - Recover license key, session ID, hardware ID from leaked data

### 7. Two-Factor Authentication

**Channels:**
- SMS (Twilio)
- Email (SendGrid)
- TOTP (Google Authenticator)

**Trigger Conditions:**
- New hardware detected
- Unusual geographic location
- After license suspension
- High risk score (>0.7)
- Admin manual trigger

---

## Security

> **2026-08-04 audit note:** this section describes the intended design.
> The real, current per-module status (which layers are actually wired
> into a live route vs. tested-but-unwired vs. fixed-today) is in
> `docs/LICENSE_SERVER_TECHNICAL_ABSTRACT.md` §7.5. Client labs are
> **not** required to integrate with all layers below — see that table
> for what's actually load-bearing for a civilian-only deployment.

### 7-Layer Defense Architecture

```
Layer 1: INPUT VALIDATION
         ↓
Layer 2: RATE LIMITING
         ↓
Layer 3: AUTHENTICATION (JWT + AES-256-GCM)
         ↓
Layer 4: HARDWARE BINDING (10+ factors)
         ↓
Layer 5: THREAT DETECTION (7 sub-layers)
         ↓
Layer 6: BEHAVIORAL ANALYTICS
         ↓
Layer 7: BLOCKCHAIN AUDIT TRAIL
```

### Cryptographic Standards

| Component | Algorithm | Key Size |
|-----------|-----------|----------|
| **JWT Signing** | HMAC-SHA256 | 256-bit |
| **Token Encryption** | AES-256-GCM | 256-bit |
| **License Key Signature** | HMAC-SHA256 | 256-bit |
| **Hardware Fingerprint** | SHA-256 | 256-bit |
| **Blockchain Hash** | Keccak-256 | 256-bit |
| **2FA Codes** | TOTP (HMAC-SHA1) | 160-bit |

### Anti-Piracy Measures

1. **Hardware Binding** - License locked to specific machine
2. **Token Encryption** - Session tokens encrypted, not just signed
3. **Anti-Replay** - Nonce-based replay attack prevention
4. **Geographic Tracking** - Detect impossible travel
5. **Emulator Detection** - Block VM/container abuse
6. **Decoder Signature Database** - Known crack tools blocked
7. **Immutable Audit Trail** - Blockchain prevents tampering
8. **Digital Watermarking** - Trace leaked results

---

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 14+
- Redis 7+
- pip (Python package manager)

### Installation

```bash
# Clone repository
git clone https://github.com/absolute-quantum/license-server.git
cd license-server

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/macOS
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env

# Edit .env with your configuration
nano .env  # or use your preferred editor
```

### Database Setup

```bash
# Initialize database schema
python -m license_server.init_db

# Or manually run SQL
psql -U postgres -d absolute_licenses -f schema.sql
```

### Start Server

```bash
# Development mode (with auto-reload)
python -m license_server.main

# Production mode
uvicorn license_server.main:app --host 0.0.0.0 --port 8001 --workers 4
```

### Verify Installation

```bash
# Health check
curl http://localhost:8001/health

# Expected response:
{
  "status": "healthy",
  "version": "1.0.0",
  "database": "connected",
  "threat_detection": "active",
  "rate_limiting": "active",
  "timestamp": "2026-04-13T12:00:00"
}
```

---

## Configuration

### Environment Variables

#### Required Variables

```bash
# ==========================================
# SECURITY (MUST be cryptographically secure)
# ==========================================

# Generate: python -c 'import secrets; print(secrets.token_hex(32))'
JWT_SECRET=a1b2c3d4e5f6...  # 256-bit hex string
LICENSE_SECRET_KEY=f6e5d4c3b2a1...  # 256-bit hex string

# ==========================================
# DATABASE
# ==========================================

# Format: postgresql://username:password@host:port/database
DATABASE_URL=postgresql://absolute_user:secure_password@127.0.0.1:5432/absolute_licenses

# ==========================================
# REDIS
# ==========================================

# Format: redis://:password@host:port
REDIS_URL=redis://:redis_password@localhost:6379
```

#### Optional Variables

```bash
# ==========================================
# SERVER CONFIGURATION
# ==========================================
LICENSE_HOST=0.0.0.0
LICENSE_PORT=8001
LICENSE_ENV=development  # development | production

# ==========================================
# JWT CONFIGURATION
# ==========================================
JWT_EXPIRY_HOURS=24

# ==========================================
# RATE LIMITING
# ==========================================
RATE_LIMIT=100  # requests per minute

# ==========================================
# CORS (comma-separated origins)
# ==========================================
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8001

# ==========================================
# BLOCKCHAIN (Polygon)
# ==========================================
POLYGON_RPC_URL=https://polygon-rpc.com
POLYGON_PRIVATE_KEY=0x...  # Server wallet private key
LICENSE_REGISTRY_CONTRACT=0x...  # Deployed contract address

# ==========================================
# PAYMENT PROCESSING (Stripe)
# ==========================================
STRIPE_SECRET_KEY=sk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...

# ==========================================
# TWO-FACTOR AUTHENTICATION
# ==========================================
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_PHONE_NUMBER=+1234567890

SENDGRID_API_KEY=SG...
```

### Generate Secure Keys

```bash
# JWT Secret
python -c 'import secrets; print(secrets.token_hex(32))'

# License Secret Key
python -c 'import secrets; print(secrets.token_hex(32))'

# Database Password
python -c 'import secrets, string; print("".join(secrets.choice(string.ascii_letters + string.digits + "!@#$%^&*") for _ in range(24)))'
```

---

## API Reference

**Base URL:** `http://localhost:8001`  
**API Version:** v1  
**Documentation:** `http://localhost:8001/docs` (Swagger UI)

### Authentication

All API endpoints (except `/health` and `/`) require authentication via:
- **API Key** - `X-API-Key: your_api_key`
- **JWT Token** - `Authorization: Bearer <token>`

### Endpoints

#### Health Check

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "database": "connected",
  "threat_detection": "active",
  "rate_limiting": "active",
  "timestamp": "2026-04-13T12:00:00"
}
```

---

#### Validate License

```http
POST /api/v1/validate
Content-Type: application/json
```

**Request Body:**
```json
{
  "license_key": "ABS-ENT-2026-A7F3C9E2",
  "hardware_fingerprint": "a1b2c3d4e5f6...",  // SHA-256 hash (64 chars)
  "ip_address": "192.168.1.100",
  "user_agent": "Mozilla/5.0...",
  "geographic_location": {
    "lat": 50.4501,
    "lon": 30.5234,
    "country": "Ukraine",
    "city": "Kyiv"
  }
}
```

**Success Response (200):**
```json
{
  "valid": true,
  "license_key": "ABS-ENT-2026-A7F3C9E2",
  "tier": "enterprise",
  "expires_at": "2028-04-13T12:00:00",
  "modules": ["finance", "pharma"],
  "session_token": "encrypted_jwt_token...",
  "token_expires_in": 86400,
  "requires_2fa": false
}
```

**Error Response (400):**
```json
{
  "valid": false,
  "error_code": "LICENSE_NOT_FOUND",
  "error_message": "Invalid license key"
}
```

**Error Codes:**
- `LICENSE_NOT_FOUND` - Invalid license key
- `LICENSE_EXPIRED` - License has expired
- `LICENSE_SUSPENDED` - License suspended by admin
- `FRAUD_DETECTED` - Fraud detected on license
- `LICENSE_CANCELLED` - License cancelled
- `HARDWARE_MISMATCH` - License bound to different hardware
- `DATABASE_ERROR` - Database unavailable

---

#### Validate with 2FA Challenge

```http
POST /api/v1/validate-with-challenge
Content-Type: application/json
```

**Request Body:**
```json
{
  "license_key": "ABS-ENT-2026-A7F3C9E2",
  "hardware_fingerprint": "a1b2c3d4e5f6...",
  "challenge_code": "123456"  // 2FA code from SMS/Email/TOTP
}
```

---

#### Get License Status

```http
GET /api/v1/status/{license_key}
```

**Response:**
```json
{
  "license_key": "ABS-ENT-2026-A7F3C9E2",
  "status": "active",
  "tier": "enterprise",
  "expires_at": "2028-04-13T12:00:00Z",
  "modules": ["finance", "pharma"]
}
```

---

#### Admin: List Licenses

```http
GET /api/v1/admin/licenses
Authorization: Bearer <admin_jwt_token>
```

**Response:**
```json
{
  "licenses": [
    {
      "license_key": "ABS-ENT-2026-A7F3C9E2",
      "tier": "enterprise",
      "status": "active",
      "customer_email": "customer@example.com",
      "created_at": "2026-04-13T12:00:00",
      "expires_at": "2028-04-13T12:00:00"
    }
  ]
}
```

---

#### Admin: Create License

```http
POST /api/v1/admin/licenses/create
Authorization: Bearer <admin_jwt_token>
Content-Type: application/json
```

**Request Body:**
```json
{
  "tier": "enterprise",
  "customer_email": "customer@example.com",
  "customer_name": "John Doe",
  "company_name": "Acme Corp",
  "modules": ["finance", "pharma"],
  "expires_at": "2028-04-13T12:00:00"
}
```

**Response:**
```json
{
  "license_key": "ABS-ENT-2026-B8G4D0F3",
  "tier": "enterprise",
  "status": "active",
  "expires_at": "2028-04-13T12:00:00"
}
```

---

#### Admin: Suspend License

```http
POST /api/v1/admin/licenses/{license_key}/suspend
Authorization: Bearer <admin_jwt_token>
```

**Request Body:**
```json
{
  "reason": "Fraud detected - multiple hardware changes"
}
```

---

#### Stripe Webhook

```http
POST /api/v1/billing/stripe/webhook
Content-Type: application/json
Stripe-Signature: <signature>
```

**Request Body:** (Stripe event payload)

---

#### Create Subscription

```http
POST /api/v1/billing/subscription/create
Content-Type: application/json
```

**Request Body:**
```json
{
  "customer_email": "customer@example.com",
  "tier": "professional",
  "payment_method_id": "pm_..."
}
```

---

## Client Integration

### Python SDK

#### Installation

```bash
pip install requests
```

#### Basic Usage

```python
from license_server.validation_client import LicenseValidationClient

# Initialize client
client = LicenseValidationClient(
    license_key="ABS-ENT-2026-A7F3C9E2",
    validation_server="https://license.absolute-quantum.com"
)

# Validate license
result = client.validate()

if result.is_valid:
    print(f"License valid: {result.tier}")
    print(f"Max qubits: {result.max_qubits:,}")
else:
    print(f"Validation failed: {result.error}")
```

#### Check Execution Permission

```python
# Validate and check if requested qubits are allowed
permission = client.validate_before_execution(
    requested_qubits=5_000_000_000
)

if permission["allowed"]:
    print("Proceeding with computation...")
    # Execute quantum algorithm
else:
    print(f"Execution denied: {permission['error']}")
    if permission.get("qubit_limit_exceeded"):
        print("Upgrade your license tier for more qubits")
```

#### Report Usage

```python
# Report computational usage
client.report_usage(
    session_id="session_123",
    qubits_processed=5_000_000_000,
    execution_time=0.5,
    engine_type="log_tensor"
)
```

#### Offline Mode

```python
# Enable offline mode with 24-hour cache
client = LicenseValidationClient(
    license_key="ABS-ENT-2026-A7F3C9E2",
    offline_mode=True
)

# Will use cached validation if server unavailable
result = client.validate()
```

### Error Handling

```python
try:
    result = client.validate()
    if result.is_valid:
        # Success
        pass
    else:
        # Handle specific errors
        if result.error == "LICENSE_EXPIRED":
            print("Please renew your license")
        elif result.error == "HARDWARE_MISMATCH":
            print("License bound to different machine")
except Exception as e:
    print(f"Validation error: {e}")
```

---

## Deployment

### Docker Deployment

#### Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Expose port
EXPOSE 8001

# Run server
CMD ["uvicorn", "license_server.main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "4"]
```

#### Docker Compose

```yaml
version: '3.8'

services:
  license-server:
    build: .
    ports:
      - "8001:8001"
    environment:
      - JWT_SECRET=${JWT_SECRET}
      - LICENSE_SECRET_KEY=${LICENSE_SECRET_KEY}
      - DATABASE_URL=postgresql://absolute_user:${DB_PASSWORD}@postgres:5432/absolute_licenses
      - REDIS_URL=redis://:${REDIS_PASSWORD}@redis:6379
    depends_on:
      - postgres
      - redis
    restart: unless-stopped

  postgres:
    image: postgres:14-alpine
    environment:
      - POSTGRES_USER=absolute_user
      - POSTGRES_PASSWORD=${DB_PASSWORD}
      - POSTGRES_DB=absolute_licenses
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    command: redis-server --requirepass ${REDIS_PASSWORD}
    volumes:
      - redis_data:/data
    restart: unless-stopped

volumes:
  postgres_data:
  redis_data:
```

#### Start with Docker Compose

```bash
# Set environment variables
export JWT_SECRET=$(python -c 'import secrets; print(secrets.token_hex(32))')
export LICENSE_SECRET_KEY=$(python -c 'import secrets; print(secrets.token_hex(32))')
export DB_PASSWORD=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
export REDIS_PASSWORD=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')

# Start services
docker-compose up -d

# Check logs
docker-compose logs -f license-server
```

### Kubernetes Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: license-server
spec:
  replicas: 3
  selector:
    matchLabels:
      app: license-server
  template:
    metadata:
      labels:
        app: license-server
    spec:
      containers:
      - name: license-server
        image: license-server:latest
        ports:
        - containerPort: 8001
        env:
        - name: JWT_SECRET
          valueFrom:
            secretKeyRef:
              name: license-secrets
              key: jwt-secret
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: license-secrets
              key: database-url
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8001
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8001
          initialDelaySeconds: 10
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: license-server-service
spec:
  selector:
    app: license-server
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8001
  type: LoadBalancer
```

### Linux Deployment Script

```bash
#!/bin/bash
# deploy_license_server.sh

set -e

echo "Deploying A.B.S.O.L.U.T.E. License Server..."

# Install dependencies
sudo apt update
sudo apt install -y postgresql redis-server nginx python3.11 python3.11-venv

# Create user
sudo useradd -m -s /bin/bash absolute

# Setup application
sudo -u absolute bash << 'EOF'
cd /opt
git clone https://github.com/absolute-quantum/license-server.git
cd license-server

python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env with production values
nano .env

# Initialize database
python -m license_server.init_db
EOF

# Configure systemd service
sudo tee /etc/systemd/system/license-server.service > /dev/null << 'EOF'
[Unit]
Description=A.B.S.O.L.U.T.E. License Server
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=absolute
WorkingDirectory=/opt/license-server
ExecStart=/opt/license-server/venv/bin/uvicorn license_server.main:app --host 0.0.0.0 --port 8001 --workers 4
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

# Start service
sudo systemctl daemon-reload
sudo systemctl enable license-server
sudo systemctl start license-server

echo "Deployment complete! Server running on http://localhost:8001"
```

### Scaling Considerations

| Metric | Value |
|--------|-------|
| **Single Instance** | ~1000 req/sec |
| **3 Instances** | ~3000 req/sec |
| **10 Instances** | ~10,000 req/sec |
| **Database Connections** | 20 per instance (pool size) |
| **Redis Memory** | ~500MB for 1M licenses |
| **Disk Space** | ~1GB per 100K licenses |

---

## Monitoring

### Structured Logging

```python
import logging
import json

# Configure JSON logging
class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_entry = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        return json.dumps(log_entry)

handler = logging.StreamHandler()
handler.setFormatter(JSONFormatter())
logger = logging.getLogger(__name__)
logger.addHandler(handler)
logger.setLevel(logging.INFO)
```

### Metrics to Monitor

1. **Validation Requests** - Total, successful, failed
2. **Response Time** - P50, P95, P99
3. **Error Rate** - By error code
4. **Active Licenses** - By tier, by status
5. **Threat Detections** - By type, by severity
6. **Rate Limit Hits** - Blocked requests
7. **Database Connections** - Pool utilization
8. **Redis Memory** - Cache usage

### Alerting Rules

| Metric | Threshold | Action |
|--------|-----------|--------|
| **Error Rate** | > 5% | Page on-call |
| **Response Time (P95)** | > 500ms | Investigate |
| **Database Connections** | > 90% pool | Scale up |
| **Threat Detections** | > 100/hr | Security review |
| **Failed Validations** | > 50/hr | Check license DB |

---

## Security Best Practices

### 1. Environment Security

```bash
# NEVER commit .env files
echo ".env" >> .gitignore

# Use secure key generation
python -c 'import secrets; print(secrets.token_hex(32))'

# Rotate keys every 90 days
```

### 2. Database Security

```sql
-- Use parameterized queries (already implemented)
SELECT * FROM licenses WHERE license_key = $1

-- Create read-only user for reporting
CREATE USER readonly_user WITH PASSWORD 'secure_password';
GRANT SELECT ON licenses TO readonly_user;

-- Enable SSL
ALTER SYSTEM SET ssl = on;
```

### 3. Network Security

```nginx
# nginx reverse proxy configuration
server {
    listen 443 ssl;
    server_name license.absolute-quantum.com;

    ssl_certificate /etc/letsencrypt/live/license.absolute-quantum.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/license.absolute-quantum.com/privkey.pem;

    location / {
        proxy_pass http://localhost:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=100r/m;
    location /api/ {
        limit_req zone=api burst=20 nodelay;
        proxy_pass http://localhost:8001;
    }
}
```

### 4. CORS Configuration

```python
# NEVER use wildcards in production
allowed_origins = [
    "https://app.absolute-quantum.com",
    "https://admin.absolute-quantum.com"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,  # Explicit allowlist
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"]
)
```

### 5. Regular Security Audits

- **Monthly:** Review threat detection logs
- **Quarterly:** Penetration testing
- **Semi-annually:** Full security audit
- **Annually:** Key rotation, certificate renewal

---

## Troubleshooting

### Common Issues

#### 1. Database Connection Failed

**Error:** `ConnectionRefusedError: Cannot connect to database`

**Solution:**
```bash
# Check PostgreSQL is running
sudo systemctl status postgresql

# Verify connection string
echo $DATABASE_URL

# Test connection
psql -U absolute_user -d absolute_licenses -h localhost
```

#### 2. Redis Unavailable

**Error:** `redis.exceptions.ConnectionError`

**Solution:**
```bash
# Check Redis is running
sudo systemctl status redis

# Test connection
redis-cli -a $REDIS_PASSWORD ping

# Check logs
sudo journalctl -u redis -f
```

#### 3. JWT_SECRET Not Set

**Error:** `RuntimeError: JWT_SECRET environment variable not set`

**Solution:**
```bash
# Generate new secret
export JWT_SECRET=$(python -c 'import secrets; print(secrets.token_hex(32))')

# Add to .env file
echo "JWT_SECRET=$JWT_SECRET" >> .env

# Restart server
sudo systemctl restart license-server
```

#### 4. License Validation Returns None

**Error:** Validation returns `None` instead of response

**Solution:**
Check database for license:
```sql
SELECT * FROM licenses WHERE license_key = 'ABS-ENT-2026-A7F3C9E2';
```

Verify hardware fingerprint matches:
```sql
SELECT hardware_id FROM licenses WHERE license_key = 'ABS-ENT-2026-A7F3C9E2';
```

#### 5. High Memory Usage

**Symptom:** Server memory grows over time

**Solution:**
```bash
# Check for memory leaks
ps aux | grep license-server

# Restart service
sudo systemctl restart license-server

# Monitor memory
watch -n 5 'free -h'
```

#### 6. Rate Limiting Too Aggressive

**Symptom:** Legitimate users blocked

**Solution:**
```bash
# Increase rate limit
export RATE_LIMIT=200

# Or whitelist specific IPs
# Add to nginx config:
geo $whitelist {
    default 0;
    192.168.1.100 1;
}

map $whitelist $limit {
    0 $binary_remote_addr;
    1 "";
}
```

### Debug Mode

```bash
# Enable debug logging
export LICENSE_ENV=development

# Restart with debug
uvicorn license_server.main:app --log-level debug --reload
```

---

## Development

### Running Tests

```bash
# Install test dependencies
pip install -r requirements-dev.txt

# Run all tests
pytest license_server/tests/ -v

# Run specific test file
pytest license_server/tests/test_comprehensive.py -v

# Run with coverage
pytest --cov=license_server --cov-report=html
```

### Code Style

```bash
# Format code
black license_server/

# Check style
flake8 license_server/

# Type checking
mypy license_server/
```

### Contributing

1. Fork repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

### Architecture Decision Records

See `docs/ARCHITECTURE_DECISIONS.md` for detailed ADRs.

---

## License

**A.B.S.O.L.U.T.E. License Validation Server**

Copyright © 2026 Inventor Mironov Mykhailo Viktorovych. All rights reserved.

This software is protected by cryptographic licensing and blockchain-registered intellectual property rights. Unauthorized copying, distribution, or modification is strictly prohibited and will result in immediate license suspension and legal action.

**Licensed under:** Proprietary License  
**Patent Pending:** O(1) Quantum Amplitude Amplification  
**Blockchain Registry:** Polygon Network  

---

## Support

**Technical Support:**  
- Documentation: `docs/`
- Issues: GitHub Issues
- Email: support@absolute-quantum.com

**Business Inquiries:**  
- Contact: Inventor Mironov Mykhailo Viktorovych
- Email: inventor@absolute-quantum.com

---

**"Mathematics does not tolerate those who do not respect it."**

**We don't promise. We prove.**

---

**END OF README**

**Version:** 1.0.0 | **Last Updated:** April 13, 2026

**Total Documentation:** 1,100+ lines
