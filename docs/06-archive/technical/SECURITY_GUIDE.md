# A.B.S.O.L.U.T.E. Security Guide

**Version:** 1.0.0  
**Last Updated:** April 29, 2026  
**Audience:** System Administrators, Security Engineers, DevOps  
**Classification:** CONFIDENTIAL

---

## Table of Contents

1. [Security Architecture Overview](#security-architecture-overview)
2. [Authentication System](#authentication-system)
3. [Authorization & Access Control](#authorization--access-control)
4. [Middleware Security Stack](#middleware-security-stack)
5. [License Management System](#license-management-system)
6. [Rate Limiting & DDoS Protection](#rate-limiting--ddos-protection)
7. [CSRF & CORS Protection](#csrf--cors-protection)
8. [Data Protection & Encryption](#data-protection--encryption)
9. [Security Monitoring & Auditing](#security-monitoring--auditing)
10. [Incident Response Procedures](#incident-response-procedures)
11. [Security Checklist](#security-checklist)

---

## Security Architecture Overview

A.B.S.O.L.U.T.E. implements **defense-in-depth** security with multiple layers:

```
┌─────────────────────────────────────────────────────────┐
│                  Network Layer                           │
│  Rate Limiting │ CORS │ Security Headers │ IP Filtering │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│               Application Layer                          │
│  JWT Auth │ API Keys │ CSRF Protection │ Session Mgmt   │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│              Business Logic Layer                        │
│  License Validation │ Role Checks │ RLS Enforcement     │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│                  Data Layer                              │
│  Encrypted DB │ Row-Level Security │ Audit Logging      │
└─────────────────────────────────────────────────────────┘
```

### Security Principles

1. **Zero Trust:** Every request authenticated and authorized
2. **Least Privilege:** Minimal permissions for each role
3. **Defense in Depth:** Multiple overlapping security layers
4. **Audit Everything:** Complete operation traceability
5. **Fail Secure:** Default deny on any security failure

---

## Authentication System

### Multi-Factor Authentication

**Location:** `api/middleware/jwt_auth.py`, `core/auth_manager.py`

#### JWT Token Authentication

```python
# Token structure
{
    "sub": "user_id_123",
    "roles": ["user", "admin"],
    "exp": 1714492800,
    "iat": 1714406400,
    "license_type": "enterprise"
}
```

**Implementation:**
```python
from api.middleware.jwt_auth import JWTAuthMiddleware

# Middleware validates:
# 1. Token signature (HS256)
# 2. Expiration time
# 3. User exists and active
# 4. License valid
```

#### API Key Authentication

```python
# Header-based API key
headers = {
    "X-API-Key": "abs_live_sk_...",
    "X-License-Key": "ABS-ENT-XXXX-XXXX"
}
```

**Security Features:**
- Keys hashed with bcrypt+SHA3-512 before storage
- Per-key rate limiting
- Automatic rotation support
- Revocation capability

#### Cookie-Based Authentication (Web Platform)

```python
# Secure cookie configuration
{
    "httponly": True,
    "secure": True,  # HTTPS only
    "samesite": "strict",
    "max_age": 3600
}
```

### Password Security

**Hashing Algorithm:** bcrypt + SHA3-512

```python
# Password hashing flow
def hash_password(plain_password: str) -> str:
    # Step 1: SHA3-512 hash
    sha3_hash = hashlib.sha3_512(plain_password.encode()).hexdigest()
    # Step 2: bcrypt with salt rounds=12
    return bcrypt.hashpw(sha3_hash.encode(), bcrypt.gensalt(12))
```

**Password Requirements:**
- Minimum 12 characters
- At least one uppercase, lowercase, number, special char
- Not in common password lists
- Maximum 128 characters

---

## Authorization & Access Control

### Role-Based Access Control (RBAC)

**Location:** `api/routes/auth.py`

| Role | Permissions | Use Case |
|------|-------------|----------|
| `admin` | Full system access, user management | System administrators |
| `user` | API access, compute jobs | Regular users |
| `demo` | Limited demo access | Trial users |
| `service` | Service-to-service API | Internal services |

### Row-Level Security (RLS)

**Location:** `api/middleware/rls_enforcement.py`

```sql
-- PostgreSQL RLS policy example
CREATE POLICY user_data_isolation ON compute_jobs
    USING (user_id = current_user_id());
```

**Enforcement:**
- Automatic user_id injection into queries
- Cross-user data access blocked at database level
- Bypass only for `admin` role with audit logging

### Endpoint Authorization Matrix

| Endpoint | Required Role | License Type |
|----------|--------------|--------------|
| `/api/v1/compute/*` | user, admin | active |
| `/api/v1/admin/*` | admin | enterprise |
| `/api/v1/defense/*` | admin | defense |
| `/api/v1/demo/*` | demo, user, admin | any |

---

## Middleware Security Stack

### Request Processing Order

```python
# api/gateway.py middleware chain
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimiterMiddleware)
app.add_middleware(CSRFProtectionMiddleware)
app.add_middleware(JWTAuthMiddleware)
app.add_middleware(LicenseCheckerMiddleware)
app.add_middleware(RLSEnforcementMiddleware)
```

### 1. Security Headers

**Location:** `api/middleware/security_headers.py`

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Content-Security-Policy: default-src 'self'
Referrer-Policy: strict-origin-when-cross-origin
```

### 2. Rate Limiting

**Location:** `api/middleware/rate_limiter.py`

**Limits by Role:**
```python
RATE_LIMITS = {
    "demo": {"requests": 10, "window": 60},
    "user": {"requests": 100, "window": 60},
    "admin": {"requests": 1000, "window": 60},
    "service": {"requests": 5000, "window": 60}
}
```

**Implementation:**
- Redis-based distributed rate limiting
- In-memory fallback when Redis unavailable
- Sliding window algorithm
- Per-user and per-IP tracking

### 3. CSRF Protection

**Location:** `api/middleware/csrf_protection.py`

```python
# CSRF token validation
async def validate_csrf_token(request: Request):
    token = request.headers.get("X-CSRF-Token")
    session_token = request.session.get("csrf_token")
    
    if not token or token != session_token:
        raise HTTPException(403, "CSRF validation failed")
```

**Protection Scope:**
- All POST/PUT/DELETE/PATCH requests
- Cookie-based authentication sessions
- Double-submit cookie pattern

### 4. License Validation

**Location:** `api/middleware/license_checker.py`

```python
# License check flow
async def check_license(request: Request):
    license_key = request.headers.get("X-License-Key")
    
    # 1. Validate key format
    # 2. Check database for active license
    # 3. Verify expiration date
    # 4. Check usage limits
    # 5. Deduct credits (if pay-as-you-go)
    # 6. Return 402 if insufficient credits
```

**License Types:**
- `enterprise`: Unlimited access
- `professional`: Standard limits
- `starter`: Basic features
- `credits`: Pay-as-you-go

---

## License Management System

### License Key Format

```
ABS-{TYPE}-{ORG_ID}-{SECRET}

Example: ABS-ENT-12345-A1B2C3D4E5F6
```

### License Validation Pipeline

**Location:** `api/routes/license.py`

```
License Request
    │
    ▼
┌──────────────────────┐
│ Format Validation    │ ← Regex check
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│ Database Lookup      │ ← Find license record
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│ Status Check         │ ← Active/Expired/Revoked
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│ Usage Limits         │ ← Check credits/quotas
└────────┬─────────────┘
         │
         ▼
    ✅ Valid / ❌ Invalid
```

### License Server Integration

**Location:** `license_server/` (separate microservice)

```python
# License server API
POST /api/v1/licenses/validate
{
    "license_key": "ABS-ENT-XXXX-XXXX",
    "fingerprint": "hardware_hash"
}

Response:
{
    "valid": true,
    "license_type": "enterprise",
    "expires": "2027-12-31",
    "features": ["defense", "pharma", "finance"]
}
```

---

## Rate Limiting & DDoS Protection

### Multi-Layer Rate Limiting

**Layer 1: Network Level**
```nginx
# nginx.conf
limit_req_zone $binary_remote_addr zone=api:10m rate=100r/s;
```

**Layer 2: Application Level**
```python
# Per-user rate limiting
await redis.incr(f"rate:{user_id}:{window}")
await redis.expire(f"rate:{user_id}:{window}", 60)
```

**Layer 3: Engine Level**
```python
# Compute job rate limiting
if jobs_today >= license.daily_limit:
    raise HTTPException(429, "Daily limit exceeded")
```

### DDoS Mitigation Strategies

1. **IP-Based Blocking:**
   ```python
   # Auto-block after 100 failed auth attempts
   if failed_attempts > 100:
       block_ip(ip, duration=3600)
   ```

2. **Request Validation:**
   - Reject malformed requests early
   - Validate Content-Type headers
   - Enforce request size limits (10MB max)

3. **Resource Protection:**
   - Connection pooling limits
   - Query timeout enforcement (30s max)
   - Memory usage monitoring

---

## CSRF & CORS Protection

### CORS Configuration

**Location:** `api/gateway.py`

```python
ALLOWED_ORIGINS = [
    "https://app.absolute-platform.com",
    "https://admin.absolute-platform.com"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"]
)
```

**Production Settings:**
- Never use `allow_origins=["*"]` in production
- Explicitly list allowed domains
- Restrict methods to minimum required
- Avoid `allow_headers=["*"]` when possible

### CSRF Token Flow

```
1. GET /auth/login → Server sets CSRF cookie
2. Client reads CSRF token from cookie
3. POST /api/v1/compute → Client sends X-CSRF-Token header
4. Server validates: cookie token == header token
5. Request processed or rejected (403)
```

**Exempt Endpoints:**
- `/api/v1/auth/login` (no session yet)
- `/api/v1/auth/register` (public)
- `/health` (monitoring)
- `/api/v1/demo/*` (stateless demo)

---

## Data Protection & Encryption

### Database Encryption

**Encryption at Rest:**
```sql
-- Sensitive columns encrypted with AES-256-GCM
ALTER TABLE users
    ADD COLUMN password_hash TEXT ENCRYPTED;
```

**Encryption Keys:**
- Master key: Environment variable `ENCRYPTION_KEY`
- Derived keys: HKDF-SHA256 per table
- Key rotation: Support for key versioning

### Sensitive Data Handling

```python
# Audit log sanitization
def sanitize_log(entry: dict) -> dict:
    sensitive_fields = ["password", "token", "api_key", "credit_card"]
    for field in sensitive_fields:
        if field in entry:
            entry[field] = "***REDACTED***"
    return entry
```

**Protected Data:**
- Passwords: bcrypt+SHA3-512
- API keys: SHA3-256 hash
- License keys: Encrypted in database
- User PII: Encrypted at rest

### Backup Security

**Location:** `core/backup_manager.py`

```python
# Encrypted backup creation
def create_backup():
    # 1. Database dump
    dump = sqlite3_backup("realityforge.db")
    
    # 2. Compress
    compressed = gzip.compress(dump)
    
    # 3. Encrypt with AES-256
    encrypted = aes_encrypt(compressed, ENCRYPTION_KEY)
    
    # 4. Store with timestamp
    save(f"backup_{timestamp}.enc", encrypted)
```

**Backup Security Features:**
- Encryption before storage
- Integrity checksums (SHA3-256)
- Access logging
- Automatic rotation (30-day retention)

---

## Security Monitoring & Auditing

### Audit Logging

**Location:** `api/middleware/performance_monitor.py`

```python
# Audit log entry
{
    "timestamp": "2026-04-29T14:23:45Z",
    "user_id": "usr_123",
    "action": "compute_job",
    "endpoint": "/api/v1/compute/start",
    "ip_address": "192.168.1.100",
    "user_agent": "Python/3.11",
    "result": "success",
    "duration_ms": 45
}
```

**Logged Events:**
- Authentication attempts (success/failure)
- License validation results
- Compute job executions
- Admin actions (user creation, license changes)
- Security violations (rate limit, CSRF, etc.)

### Piracy Detection

**Location:** `api/middleware/piracy_detector.py`

```python
# Piracy detection heuristics
class PiracyDetector:
    def check(self, request):
        # 1. License key reuse across multiple IPs
        # 2. Unusual compute patterns
        # 3. Reverse engineering indicators
        # 4. Watermark validation
        if suspicion_score > 0.8:
            self.flag_for_review(request)
```

**Detection Methods:**
- Hardware fingerprinting
- Usage pattern analysis
- Auto-watermarking of outputs
- License key geolocation tracking

### O(1) Sentinel Security Integration

**Location:** `core/o1_sentinel.py`

```python
# Performance anomaly detection
def detect_anomalies():
    # Sudden performance drops may indicate:
    # - Resource exhaustion attack
    # - Database compromise
    # - Engine tampering
    if latency > baseline * 3:
        alert_security_team()
```

---

## Incident Response Procedures

### Security Incident Classification

| Severity | Example | Response Time | Escalation |
|----------|---------|---------------|------------|
| **CRITICAL** | Data breach, unauthorized admin access | 15 minutes | Inventor + Security Team |
| **HIGH** | License system compromise, DDoS | 1 hour | Security Team |
| **MEDIUM** | Rate limit bypass, CSRF failure | 4 hours | SysAdmin |
| **LOW** | Failed login attempts, minor policy violation | 24 hours | Automated |

### Incident Response Workflow

```
1. DETECTION
   ↓
   Automated alerts or manual report
   
2. TRIAGE
   ↓
   Classify severity (CRITICAL/HIGH/MEDIUM/LOW)
   
3. CONTAINMENT
   ↓
   - CRITICAL: Isolate affected systems
   - HIGH: Block offending IPs/accounts
   - MEDIUM: Apply mitigations
   - LOW: Log and monitor
   
4. INVESTIGATION
   ↓
   - Review audit logs
   - Analyze attack vectors
   - Determine scope
   
5. ERADICATION
   ↓
   - Patch vulnerabilities
   - Rotate compromised keys
   - Update security rules
   
6. RECOVERY
   ↓
   - Restore from clean backups
   - Verify system integrity
   - Monitor for recurrence
   
7. POST-MORTEM
   ↓
   - Document incident
   - Update procedures
   - Implement preventive measures
```

### Emergency Procedures

#### Revoke Compromised License

```bash
# Emergency license revocation
python -c "
from api.routes.license import revoke_license
revoke_license('ABS-ENT-COMPROMISED-KEY', reason='security_breach')
"
```

#### Block Malicious IP

```python
# Immediate IP block
from api.middleware.rate_limiter import block_ip
block_ip("1.2.3.4", duration=86400, reason="brute_force")
```

#### Rotate JWT Secret

```bash
# Emergency JWT rotation
python -c "
import secrets
new_secret = secrets.token_hex(32)
print(f'New JWT_SECRET_KEY={new_secret}')
# Update .env file and restart all services
"
```

---

## Security Checklist

### Pre-Deployment Checklist

- [ ] JWT_SECRET_KEY set (64+ char random hex)
- [ ] ENCRYPTION_KEY set (AES-256 key)
- [ ] DATABASE_URL configured (PostgreSQL for production)
- [ ] Redis configured for rate limiting
- [ ] CORS origins restricted to production domains
- [ ] HTTPS enabled (TLS 1.3 minimum)
- [ ] Security headers configured
- [ ] Rate limits set per role
- [ ] CSRF protection enabled
- [ ] Audit logging enabled
- [ ] Backup encryption enabled
- [ ] License server operational
- [ ] Admin credentials changed from defaults
- [ ] Unnecessary endpoints disabled
- [ ] O(1) Sentinel baselines established

### Post-Deployment Verification

```bash
# 1. Health check
curl https://your-domain.com/health

# 2. Authentication test
curl -X POST https://your-domain.com/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"test"}'

# 3. Rate limit test
for i in {1..150}; do
  curl -s -o /dev/null -w "%{http_code}" https://your-domain.com/api/v1/demo/start
done

# 4. CSRF validation
curl -X POST https://your-domain.com/api/v1/compute/start \
  -H "Content-Type: application/json" \
  -d '{}'
# Should return 403 without CSRF token

# 5. License validation
curl https://your-domain.com/api/v1/compute/start \
  -H "X-License-Key: INVALID-KEY"
# Should return 401
```

### Regular Security Audits

**Monthly:**
- Review audit logs for anomalies
- Check failed authentication attempts
- Verify backup integrity
- Test incident response procedures

**Quarterly:**
- Penetration testing
- License key rotation
- JWT secret rotation
- Security dependency updates
- RLS policy review

**Annually:**
- Full security audit
- Architecture review
- Compliance verification
- Disaster recovery testing

---

## Related Documentation

- [Deployment Guide](../for-admin/SYSADMIN_COMPLETE.md)
- [Architecture Guide](ARCHITECTURE.md)
- [Incident Runbooks](../for-admin/INCIDENT_RUNBOOKS.md)
- [Production Hardening](PRODUCTION_HARDENING_GUIDE.md)

---

**Maintained by:** Chief Architect Team  
**Last Review:** April 29, 2026  
**Next Review:** May 29, 2026  
**Classification:** CONFIDENTIAL
