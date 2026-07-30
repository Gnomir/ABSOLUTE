# Error Codes Reference

Complete reference for all A.B.S.O.L.U.T.E. error codes and their solutions.

---

## HTTP Status Codes

### 4xx Client Errors

#### 400 Bad Request

**Description:** Malformed request or invalid JSON

**Example Response:**
```json
{
  "detail": "Invalid JSON in request body"
}
```

**Common Causes:**
- Invalid JSON syntax
- Missing required fields
- Incorrect content type (should be `application/json`)

**Solution:**
```bash
# Check request format
curl -X POST http://localhost:8000/chemistry \
  -H "Content-Type: application/json" \
  -d '{"operation": "vqe_compute", "molecule": "H2O"}'
```

---

#### 401 Unauthorized

**Description:** Missing or invalid authentication

**Example Response:**
```json
{
  "detail": "Invalid authentication credentials"
}
```

**Common Causes:**
- Missing Authorization header
- Invalid or expired license token
- Incorrect token format

**Solution:**
```bash
# Correct format
curl -H "Authorization: Bearer YOUR_LICENSE_TOKEN" \
  http://localhost:8000/health

# Verify token is valid
echo $LICENSE_TOKEN | base64 -d
```

---

#### 403 Forbidden

**Description:** Valid token but insufficient permissions

**Example Response:**
```json
{
  "detail": "Insufficient permissions for this operation"
}
```

**Common Causes:**
- License tier doesn't support requested operation
- Account suspended or disabled

**Solution:**
- Upgrade license tier
- Contact support: support@absolute-quantum.com

---

#### 404 Not Found

**Description:** Endpoint doesn't exist

**Example Response:**
```json
{
  "detail": "Endpoint not found"
}
```

**Common Causes:**
- Typo in URL
- Using deprecated endpoint

**Solution:**
```bash
# Check available endpoints
curl http://localhost:8000/docs

# Correct endpoints:
# POST /chemistry
# GET  /chemistry/operations
# POST /pharma/screen
# GET  /health
# GET  /metrics
```

---

#### 422 Unprocessable Entity

**Description:** Validation error in request parameters

**Example Response:**
```json
{
  "detail": "sequence required for protein_folding"
}
```

**Common Causes:**
- Missing required parameters
- Invalid parameter values
- Incorrect data types

**Solutions by Operation:**

**Protein Folding:**
```json
{
  "operation": "protein_folding",
  "sequence": "MKWVTFISLLFILFFLFIFFI"  // Required, 20-5000 residues
}
```

**VQE Compute:**
```json
{
  "operation": "vqe_compute",
  "molecule": "H2O",  // Required
  "basis_set": "sto-3g"  // Optional, default: sto-3g
}
```

**Reaction Enthalpy:**
```json
{
  "operation": "reaction_enthalpy",
  "reactants": ["CH4", "2O2"],  // Required
  "products": ["CO2", "2H2O"]   // Required
}
```

**Binding Energy:**
```json
{
  "operation": "binding_energy",
  "molecule1": "C9H8O4",  // Required
  "molecule2": "ASPirin_Receptor"  // Required
}
```

---

#### 429 Too Many Requests

**Description:** Rate limit exceeded

**Example Response:**
```json
{
  "detail": "Rate limit exceeded. Try again in 60 seconds."
}
```

**Rate Limits by Tier:**

| Tier | Requests/minute | Requests/day |
|------|----------------|--------------|
| Starter | 60 | 1,000 |
| Professional | 600 | 50,000 |
| Enterprise | 6,000 | Unlimited |
| Sovereign | Unlimited | Unlimited |

**Solution:**
- Implement request queuing
- Use caching for repeated queries
- Upgrade license tier

---

### 5xx Server Errors

#### 500 Internal Server Error

**Description:** Unexpected server error

**Example Response:**
```json
{
  "detail": "Internal server error"
}
```

**Common Causes:**
- Unhandled exception in code
- Database connection failure
- Out of memory

**Solution:**
```bash
# Check logs
docker-compose logs api | grep ERROR

# Check server resources
docker stats

# Restart service
docker-compose restart api

# If persists, contact support with error details
```

---

#### 502 Bad Gateway

**Description:** Upstream server error

**Example Response:**
```html
<html>
<head><title>502 Bad Gateway</title></head>
<body>
<center><h1>502 Bad Gateway</h1></center>
<hr><center>nginx</center>
</body>
</html>
```

**Common Causes:**
- API server crashed
- API server restarting
- Timeout waiting for response

**Solution:**
```bash
# Check API status
docker-compose ps api

# Check API logs
docker-compose logs --tail=100 api

# Restart API
docker-compose restart api

# Check nginx logs
docker-compose logs nginx
```

---

#### 503 Service Unavailable

**Description:** Service temporarily unavailable

**Example Response:**
```json
{
  "detail": "Chemistry engine temporarily unavailable"
}
```

**Common Causes:**
- VITAEngine initialization failed
- Database migration in progress
- Maintenance mode

**Solution:**
```bash
# Check engine status
curl http://localhost:8000/health | jq .engine

# Should be: "initialized"
# If "not_initialized", restart:
docker-compose restart api

# Check for maintenance
curl http://localhost:8000/health | jq .maintenance_mode
```

---

#### 504 Gateway Timeout

**Description:** Upstream server timeout

**Example Response:**
```html
<html>
<head><title>504 Gateway Timeout</title></head>
<body>
<center><h1>504 Gateway Timeout</h1></center>
<hr><center>nginx</center>
</body>
</html>
```

**Common Causes:**
- Long-running computation (> 60s)
- Database query timeout
- Deadlock

**Solution:**
```bash
# Increase timeout in nginx.conf
location /api/ {
    proxy_read_timeout 300s;  # 5 minutes
}

# Check for slow queries
docker-compose logs postgres | grep "duration:"

# Optimize database
docker-compose exec postgres psql -U absolute -c "VACUUM ANALYZE;"
```

---

## Application Error Codes

### Chemistry Errors

#### CHEM_001: Invalid Molecule Formula

**Description:** Molecule formula doesn't match expected pattern

**Example:**
```json
{
  "error_code": "CHEM_001",
  "detail": "Invalid molecule formula: 'water'. Use standard notation like 'H2O'"
}
```

**Solution:**
```json
// Correct format:
{
  "molecule": "H2O"  // ✅
}

// Incorrect:
{
  "molecule": "water"  // ❌
}
```

---

#### CHEM_002: Invalid Amino Acid Sequence

**Description:** Sequence contains invalid amino acid codes

**Example:**
```json
{
  "error_code": "CHEM_002",
  "detail": "Invalid amino acids: {'B', 'Z', 'X'}. Valid: ACDEFGHIKLMNPQRSTVWY"
}
```

**Solution:**
```json
// Valid amino acids: A, C, D, E, F, G, H, I, K, L, M, N, P, Q, R, S, T, V, W, Y

{
  "sequence": "MKWVTFISLLFILFFLFIFFI"  // ✅
}

{
  "sequence": "MKWVTFBZ"  // ❌ Contains B, Z
}
```

---

#### CHEM_003: Sequence Length Invalid

**Description:** Protein sequence too short or too long

**Example:**
```json
{
  "error_code": "CHEM_003",
  "detail": "Sequence length 10 is below minimum (20 residues)"
}
```

**Constraints:**
- Minimum: 20 residues
- Maximum: 5,000 residues

**Solution:**
```json
{
  "sequence": "MKWVTFISLLFILFFLFIFFI"  // 21 residues ✅
}
```

---

#### CHEM_004: Unsupported Basis Set

**Description:** Basis set not supported

**Example:**
```json
{
  "error_code": "CHEM_004",
  "detail": "Unsupported basis set: '6-311g'. Supported: sto-3g, 6-31g, cc-pvdz"
}
```

**Solution:**
```json
{
  "basis_set": "sto-3g"   // ✅
  // or "6-31g"
  // or "cc-pvdz"
}
```

---

### Pharma Errors

#### PHARMA_001: Empty Compound Library

**Description:** No compounds provided for screening

**Example:**
```json
{
  "error_code": "PHARMA_001",
  "detail": "Compound library cannot be empty"
}
```

**Solution:**
```json
{
  "compounds": [
    {"smiles": "CCO", "name": "Ethanol"},
    {"smiles": "CC(=O)O", "name": "Acetic acid"}
  ]
}
```

---

#### PHARMA_002: Invalid SMILES String

**Description:** Compound has invalid SMILES notation

**Example:**
```json
{
  "error_code": "PHARMA_002",
  "detail": "Invalid SMILES string: 'CCOXX' at position 3"
}
```

**Solution:**
- Validate SMILES using RDKit or online validator
- Check for typos in chemical structure

```json
{
  "compounds": [
    {"smiles": "CCO", "name": "Ethanol"}  // ✅ Valid
  ]
}
```

---

#### PHARMA_003: Library Size Exceeded

**Description:** Compound library exceeds tier limit

**Example:**
```json
{
  "error_code": "PHARMA_003",
  "detail": "Library size 10000 exceeds Starter tier limit (1000 compounds)"
}
```

**Limits by Tier:**

| Tier | Max Compounds |
|------|---------------|
| Starter | 1,000 |
| Professional | 100,000 |
| Enterprise | 1,000,000 |
| Sovereign | Unlimited |

**Solution:**
- Reduce library size
- Upgrade license tier
- Split into multiple requests

---

### Engine Errors

#### ENG_001: Qubit Limit Exceeded

**Description:** Requested qubits exceed tier limit

**Example:**
```json
{
  "error_code": "ENG_001",
  "detail": "Requested 10000 qubits exceeds Starter tier limit (1000 qubits)"
}
```

**Qubit Limits by Tier:**

| Tier | Max Qubits |
|------|------------|
| Starter | 1,000 |
| Professional | 100,000 |
| Enterprise | 5,000,000 |
| Sovereign | 18,446,744,073,709,551,615 (u64::MAX) |

**Solution:**
- Reduce qubit count
- Upgrade license tier

---

#### ENG_002: Engine Initialization Failed

**Description:** Quantum engine failed to initialize

**Example:**
```json
{
  "error_code": "ENG_002",
  "detail": "VITAEngine initialization failed: insufficient memory"
}
```

**Solution:**
```bash
# Check available memory
docker stats

# Increase memory limit
# docker-compose.yml
services:
  api:
    deploy:
      resources:
        limits:
          memory: 4G

# Restart service
docker-compose restart api
```

---

#### ENG_003: Computation Timeout

**Description:** Computation exceeded time limit

**Example:**
```json
{
  "error_code": "ENG_003",
  "detail": "Computation timed out after 300 seconds"
}
```

**Solution:**
- Reduce problem complexity
- Increase timeout limit
- Use higher tier (longer timeouts)

---

### Database Errors

#### DB_001: Connection Failed

**Description:** Cannot connect to database

**Example:**
```json
{
  "error_code": "DB_001",
  "detail": "Database connection failed: could not connect to server"
}
```

**Solution:**
```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Test connection
docker-compose exec postgres pg_isready -U absolute

# Restart PostgreSQL
docker-compose restart postgres

# Check logs
docker-compose logs postgres
```

---

#### DB_002: Migration Required

**Description:** Database schema out of date

**Example:**
```json
{
  "error_code": "DB_002",
  "detail": "Database migration required. Run: alembic upgrade head"
}
```

**Solution:**
```bash
# Run migrations
docker-compose exec api alembic upgrade head

# Verify
docker-compose exec api alembic current
```

---

#### DB_003: Query Timeout

**Description:** Database query exceeded timeout

**Example:**
```json
{
  "error_code": "DB_003",
  "detail": "Query timed out after 30 seconds"
}
```

**Solution:**
```bash
# Check for slow queries
docker-compose logs postgres | grep "duration:"

# Add indexes
docker-compose exec postgres psql -U absolute -c "
  CREATE INDEX CONCURRENTLY idx_compounds_smiles ON compounds(smiles);
"

# Optimize query
docker-compose exec postgres psql -U absolute -c "EXPLAIN ANALYZE <your-query>;"
```

---

### Redis Errors

#### REDIS_001: Connection Failed

**Description:** Cannot connect to Redis

**Example:**
```json
{
  "error_code": "REDIS_001",
  "detail": "Redis connection failed: Connection refused"
}
```

**Solution:**
```bash
# Check Redis is running
docker-compose ps redis

# Test connection
docker-compose exec redis redis-cli ping

# Restart Redis
docker-compose restart redis
```

---

#### REDIS_002: Memory Limit Exceeded

**Description:** Redis out of memory

**Example:**
```json
{
  "error_code": "REDIS_002",
  "detail": "Redis OOM command not allowed when out of memory"
}
```

**Solution:**
```bash
# Check memory usage
docker-compose exec redis redis-cli INFO memory

# Clear cache
docker-compose exec redis redis-cli FLUSHDB

# Increase memory limit
# docker-compose.yml
redis:
  command: redis-server --maxmemory 2gb --maxmemory-policy allkeys-lru
```

---

### Authentication Errors

#### AUTH_001: Token Expired

**Description:** License token has expired

**Example:**
```json
{
  "error_code": "AUTH_001",
  "detail": "License token expired on 2026-01-01"
}
```

**Solution:**
- Renew license at https://license.absolute-quantum.com
- Request new token from admin

---

#### AUTH_002: Invalid Token Format

**Description:** Token doesn't match expected format

**Example:**
```json
{
  "error_code": "AUTH_002",
  "detail": "Invalid token format. Expected: Bearer <token>"
}
```

**Solution:**
```bash
# Correct format
curl -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIs..." \
  http://localhost:8000/health

# Missing "Bearer " prefix ❌
curl -H "Authorization: eyJhbGciOiJIUzI1NiIs..." \
  http://localhost:8000/health
```

---

## Error Handling Best Practices

### 1. Implement Retry Logic

```python
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

session = requests.Session()
retry_strategy = Retry(
    total=3,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
)
adapter = HTTPAdapter(max_retries=retry_strategy)
session.mount("http://", adapter)
session.mount("https://", adapter)

# Use session
response = session.post(
    "http://localhost:8000/chemistry",
    json={"operation": "vqe_compute", "molecule": "H2O"}
)
```

### 2. Graceful Degradation

```python
def compute_with_fallback(molecule: str):
    """Try primary engine, fallback to simpler method."""
    try:
        # Try VQE (accurate but slow)
        return compute_vqe(molecule, basis_set="cc-pvdz")
    except TimeoutError:
        try:
            # Fallback to simpler basis set
            return compute_vqe(molecule, basis_set="sto-3g")
        except TimeoutError:
            # Last resort: use cached results
            return get_cached_result(molecule)
```

### 3. Error Logging

```python
import logging

logger = logging.getLogger(__name__)

async def safe_compute(operation: str, **kwargs):
    try:
        result = await compute(operation, **kwargs)
        return result
    except ValidationError as e:
        logger.warning(f"Validation error: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except EngineError as e:
        logger.error(f"Engine error: {e}", exc_info=True)
        raise HTTPException(status_code=503, detail="Service unavailable")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
```

### 4. Circuit Breaker Pattern

```python
from circuitbreaker import circuit

@circuit(failure_threshold=5, recovery_timeout=60)
async def call_external_service():
    """Automatically stops calling after 5 failures."""
    response = await http_client.post("http://service/api")
    return response.json()
```

---

## Monitoring Errors

### Prometheus Error Metrics

```python
from prometheus_client import Counter

ERROR_COUNTER = Counter(
    'absolute_errors_total',
    'Total errors',
    ['error_code', 'operation']
)

# Track errors
ERROR_COUNTER.labels(
    error_code="CHEM_001",
    operation="vqe_compute"
).inc()
```

### Error Rate Dashboard

```
# Grafana query
rate(absolute_errors_total[5m])

# Alert when error rate > 5%
rate(absolute_errors_total[5m]) / rate(http_requests_total[5m]) > 0.05
```

---

## Getting Help

### 1. Check Documentation

- [Troubleshooting Guide](../troubleshooting/common-issues.md)
- [API Reference](../api/pharma.md)
- [FAQ](../faq.md)

### 2. Collect Diagnostic Information

```bash
#!/bin/bash
# collect_error_info.sh

echo "=== System Info ==="
curl http://localhost:8000/health | jq

echo ""
echo "=== Recent Errors ==="
docker-compose logs --tail=100 api | grep ERROR

echo ""
echo "=== Error Metrics ==="
curl http://localhost:8000/metrics | grep absolute_errors
```

### 3. Contact Support

- **Email:** support@absolute-quantum.com
- **Status Page:** https://status.absolute-quantum.com
- **GitHub Issues:** https://github.com/your-org/A.B.S.O.L.U.T.E/issues

**Include in support request:**
- Error code and message
- Request payload
- Timestamp
- System health output
- Recent logs

---

**Last updated:** May 14, 2026  
**Version:** 1.0.0
