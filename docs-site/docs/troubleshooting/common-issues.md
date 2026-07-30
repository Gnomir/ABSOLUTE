# Troubleshooting Guide

Common issues and solutions for A.B.S.O.L.U.T.E. system.

---

## Quick Diagnostic

### Health Check Script

```bash
#!/bin/bash
# diagnose.sh - Quick system diagnostic

echo "=== A.B.S.O.L.U.T.E. System Diagnostic ==="
echo ""

# Check API
echo "1. API Health Check..."
curl -s http://localhost:8000/health | jq || echo "   ❌ API unreachable"

# Check Redis
echo ""
echo "2. Redis Connection..."
redis-cli ping 2>/dev/null || echo "   ❌ Redis not responding"

# Check PostgreSQL
echo ""
echo "3. PostgreSQL Connection..."
pg_isready -h localhost -U absolute 2>/dev/null || echo "   ❌ PostgreSQL not responding"

# Check disk space
echo ""
echo "4. Disk Space..."
df -h / | tail -1 | awk '{print "   Disk usage: " $5}'

# Check memory
echo ""
echo "5. Memory Usage..."
free -h | grep Mem | awk '{print "   Memory usage: " $3 "/" $2 " (" int($3/$2*100) "%)"}'

echo ""
echo "=== Diagnostic Complete ==="
```

---

## Common Issues

### 1. API Won't Start

**Symptom:**
```
docker-compose up
Starting absolute_api_1 ... error
ERROR: for absolute_api_1  Cannot start service api
```

**Possible Causes & Solutions:**

#### Port Already in Use

```bash
# Check what's using port 8000
lsof -i :8000
# or
netstat -tulpn | grep :8000

# Kill process (if safe)
kill -9 <PID>

# Or change port in docker-compose.yml
# ports:
#   - "8001:8000"
```

#### Missing Environment Variables

```bash
# Check configuration
docker-compose config

# Look for missing variables
docker-compose up 2>&1 | grep -i "error\|missing\|required"

# Set required variables
export DATABASE_URL="postgresql+asyncpg://absolute:password@postgres:5432/absolute_db"
export REDIS_URL="redis://redis:6379/0"
export SECRET_KEY="your-secret-key"
```

#### Build Errors

```bash
# Clean build
docker-compose down
docker-compose build --no-cache
docker-compose up -d

# Check build logs
docker-compose build 2>&1 | tail -50
```

#### Database Migration Issues

```bash
# Check migration status
docker-compose exec api alembic current

# Run migrations
docker-compose exec api alembic upgrade head

# If migration fails, check logs
docker-compose exec api cat logs/alembic.log
```

---

### 2. Redis Connection Failed

**Symptom:**
```json
{
  "redis": {
    "status": "error",
    "error": "Connection refused"
  }
}
```

**Solutions:**

#### Redis Not Running

```bash
# Check Redis container
docker-compose ps redis

# Start Redis
docker-compose up -d redis

# Check Redis logs
docker-compose logs redis
```

#### Wrong Redis URL

```bash
# Check environment variable
docker-compose exec api env | grep REDIS

# Should be:
# REDIS_URL=redis://redis:6379/0  (Docker)
# REDIS_URL=redis://localhost:6379/0  (Local)

# Test connection
docker-compose exec redis redis-cli ping
# Expected: PONG
```

#### Redis Memory Full

```bash
# Check Redis memory
docker-compose exec redis redis-cli INFO memory

# Clear cache if needed
docker-compose exec redis redis-cli FLUSHDB

# Configure max memory in docker-compose.yml
# redis:
#   command: redis-server --maxmemory 512mb --maxmemory-policy allkeys-lru
```

#### Redis Persistence Issues

```bash
# Check if RDB file is corrupted
docker-compose exec redis ls -la /data

# Remove corrupted dump (will lose data)
docker-compose exec redis rm -f /data/dump.rdb
docker-compose restart redis
```

---

### 3. Database Connection Errors

**Symptom:**
```
sqlalchemy.exc.OperationalError: (psycopg2.OperationalError)
could not connect to server: Connection refused
```

**Solutions:**

#### PostgreSQL Not Running

```bash
# Check PostgreSQL container
docker-compose ps postgres

# Start PostgreSQL
docker-compose up -d postgres

# Check PostgreSQL logs
docker-compose logs postgres
```

#### Wrong Connection String

```bash
# Verify DATABASE_URL
docker-compose exec api env | grep DATABASE_URL

# Format:
# postgresql+asyncpg://user:password@host:port/database

# Test connection
docker-compose exec postgres pg_isready -U absolute
```

#### Database Doesn't Exist

```bash
# Create database
docker-compose exec postgres psql -U absolute -c "CREATE DATABASE absolute_db;"

# Or run all migrations
docker-compose exec api alembic upgrade head
```

#### Permission Denied

```bash
# Check PostgreSQL user
docker-compose exec postgres psql -U postgres -c "\du"

# Grant permissions
docker-compose exec postgres psql -U postgres -c "
  GRANT ALL PRIVILEGES ON DATABASE absolute_db TO absolute;
"
```

---

### 4. High Memory Usage

**Symptom:**
```
Container using > 90% memory
OOM Killer terminates processes
```

**Solutions:**

#### Check Memory Usage

```bash
# Container stats
docker stats

# Detailed breakdown
docker stats --no-stream

# Check individual containers
docker stats $(docker ps --format '{{.Names}}')
```

#### Clear Redis Cache

```bash
# Check Redis memory
docker-compose exec redis redis-cli INFO memory | grep used_memory_human

# Clear all keys
docker-compose exec redis redis-cli FLUSHDB

# Or delete specific patterns
docker-compose exec redis redis-cli KEYS "temp:*" | xargs docker-compose exec redis redis-cli DEL
```

#### Optimize Database

```bash
# Vacuum database
docker-compose exec postgres psql -U absolute -c "VACUUM FULL;"

# Analyze tables
docker-compose exec postgres psql -U absolute -c "ANALYZE;"

# Check table sizes
docker-compose exec postgres psql -U absolute -c "
  SELECT relname, pg_size_pretty(pg_total_relation_size(relid))
  FROM pg_catalog.pg_statio_user_tables
  ORDER BY pg_total_relation_size(relid) DESC;
"
```

#### Limit Container Memory

```yaml
# docker-compose.yml
services:
  api:
    deploy:
      resources:
        limits:
          memory: 2G
        reservations:
          memory: 512M
```

---

### 5. Slow API Response Times

**Symptom:**
```
p95 latency > 500ms
Health check shows high computation_time
```

**Solutions:**

#### Check Database Queries

```bash
# Enable slow query log
docker-compose exec postgres psql -U absolute -c "
  ALTER SYSTEM SET log_min_duration_statement = 1000;
  SELECT pg_reload_conf();
"

# View slow queries
docker-compose logs postgres | grep "duration:"
```

#### Optimize Database Indexes

```bash
# Check missing indexes
docker-compose exec postgres psql -U absolute -c "
  SELECT schemaname, tablename, attname, n_distinct, correlation
  FROM pg_stats
  WHERE schemaname = 'public'
  ORDER BY n_distinct DESC
  LIMIT 20;
"

# Add indexes (example)
docker-compose exec postgres psql -U absolute -c "
  CREATE INDEX CONCURRENTLY idx_compounds_smiles ON compounds(smiles);
"
```

#### Increase Worker Count

```bash
# Formula: 2 × CPU cores + 1
# Check current workers
docker-compose exec api ps aux | grep gunicorn

# Update docker-compose.yml
# api:
#   environment:
#     - WORKERS=9

# Restart
docker-compose up -d api
```

#### Enable Caching

```python
# Verify Redis caching is enabled
curl http://localhost:8000/health | jq .redis

# Should show:
# {
#   "status": "healthy",
#   "mode": "production",
#   "fallback_enabled": false
# }
```

---

### 6. Authentication Errors

**Symptom:**
```json
{
  "detail": "Invalid authentication credentials"
}
```

**Solutions:**

#### Check License Token

```bash
# Verify token format
echo $LICENSE_TOKEN | base64 -d 2>/dev/null || echo "Invalid base64"

# Test with curl
curl -H "Authorization: Bearer $LICENSE_TOKEN" \
  http://localhost:8000/health
```

#### CSRF Token Issues

```bash
# Check CSRF_SECRET_KEY is set
docker-compose exec api env | grep CSRF

# If missing, set it
export CSRF_SECRET_KEY=$(openssl rand -hex 32)

# Restart API
docker-compose restart api
```

#### CORS Errors

```javascript
// Browser console error:
// Access to fetch at 'http://localhost:8000' from origin 'http://localhost:3000'
// has been blocked by CORS policy

// Solution: Check CORS configuration in api/gateway.py
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["http://localhost:3000"],
#     allow_credentials=True,
# )
```

---

### 7. Engine Initialization Failed

**Symptom:**
```json
{
  "engine": "not_initialized"
}
```

**Solutions:**

#### Check Rust Extension

```bash
# Verify omega_core_native is built
docker-compose exec api python -c "
try:
    import omega_core_native
    print('✅ Rust extension loaded')
except ImportError as e:
    print(f'❌ Rust extension missing: {e}')
"

# Rebuild if needed
docker-compose exec api python setup.py build_ext --inplace
```

#### Check VITAEngine

```bash
# Test VITAEngine directly
docker-compose exec api python -c "
from engines.vita_engine import VITAEngine
engine = VITAEngine()
print('✅ VITAEngine initialized')
result = engine.fold_protein('MKWVTFISLLFILFFLFIFFI')
print(f'✅ Protein folding works: {result[\"sequence_length\"]} residues')
"
```

#### Memory Allocation Issues

```bash
# Check available memory
docker-compose exec api free -h

# If low memory, reduce cache size
# In engines/vita_engine.py:
# engine = VITAEngine(cache_size=128)  # Default: 256
```

---

### 8. Poincaré Routing Issues

**Symptom:**
```
All requests route to WASM Unlimited engine
Expected routing: Rust → Asymptotic → WASM Log → WASM Unlimited
```

**Solutions:**

#### Verify Hybrid Router

```bash
# Test Poincaré metric
docker-compose exec api python -c "
from core.poincare_disk_metric import PoincareDiskMetric
metric = PoincareDiskMetric()

test_cases = [100, 1023, 5000, 10000, 1000000]
for n in test_cases:
    R = metric.hyperbolic_radius(n)
    print(f'N={n:>10,} -> R={R:.6f}')
"

# Expected:
# N=       100 -> R=0.097442  (Linear router)
# N=     1,023 -> R=0.761594  (Linear router)
# N=     5,000 -> R=0.842231  (Logarithmic router)
# N=    10,000 -> R=0.868952  (Logarithmic router)
# N= 1,000,000 -> R=0.963541  (Logarithmic router)
```

#### Clear Router Cache

```bash
# Restart API to clear cache
docker-compose restart api

# Or programmatically
docker-compose exec api python -c "
from core.poincare_disk_metric import PoincareDiskMetric
metric = PoincareDiskMetric()
metric._cache.clear()
print('✅ Cache cleared')
"
```

---

### 9. Determinism Issues

**Symptom:**
```
Same input produces different outputs
Non-deterministic behavior in amplitude calculations
```

**Solutions:**

#### Verify Determinism

```bash
# Test amplitude engine
docker-compose exec api python -c "
from core.amplitude_engine import AmplitudeEngine
engine = AmplitudeEngine()

results = []
for i in range(10):
    prob = engine.calculate_amplitude_high_precision(1000)
    results.append(prob)

if all(r == results[0] for r in results):
    print('✅ Deterministic: All 10 runs identical')
else:
    print('❌ Non-deterministic: Results vary')
    print(f'   First: {results[0]}')
    print(f'   Last:  {results[-1]}')
"
```

#### Check Random Seeds

```python
# Ensure fixed seeds in tests
import random
import numpy as np

random.seed(42)
np.random.seed(42)
```

#### Floating-Point Precision

```bash
# Test IEEE 754 behavior
docker-compose exec api python -c "
# This is NORMAL - IEEE 754 non-associativity
a, b, c = 0.1, 0.2, 0.3
left = (a + b) + c
right = a + (b + c)
print(f'(a+b)+c = {left}')
print(f'a+(b+c) = {right}')
print(f'Equal? {left == right}')

# A.B.S.O.L.U.T.E. uses closed-form analytical formulas
# which avoid this issue
"
```

---

### 10. WebSocket Connection Drops

**Symptom:**
```
WebSocket connections disconnect after 30-60 seconds
Real-time updates stop working
```

**Solutions:**

#### Check Nginx Timeout

```nginx
# nginx.conf
location /ws {
    proxy_pass http://api:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    
    # Increase timeout
    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;
}
```

#### Check WebSocket Manager

```bash
# View active connections
curl http://localhost:8000/health | jq .websocket_connections

# Test WebSocket
wscat -c ws://localhost:8000/ws
# Expected: Connected (press Ctrl+C to exit)
```

#### Firewall Issues

```bash
# Check if WebSocket port is open
nmap -p 8000 localhost

# Should show:
# 8000/tcp open  http-alt
```

---

## Log Analysis

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service (last 100 lines)
docker-compose logs --tail=100 api

# Filter by level
docker-compose logs api | grep -i "error\|warning\|critical"

# JSON format
docker-compose logs --no-color api | jq
```

### Common Log Patterns

#### Successful Request
```
INFO: 127.0.0.1:54321 - "POST /chemistry HTTP/1.1" 200 OK
```

#### Failed Authentication
```
WARNING: Authentication failed: Invalid license token
INFO: 127.0.0.1:54321 - "POST /chemistry HTTP/1.1" 401 Unauthorized
```

#### Database Error
```
ERROR: Database connection failed: could not connect to server
```

#### Engine Error
```
ERROR: Chemistry engine error (vqe_compute): Invalid molecule formula
```

---

## Emergency Procedures

### 1. System Crash Recovery

```bash
# 1. Stop all services
docker-compose down

# 2. Check disk space
df -h

# 3. Clear old logs
docker-compose down -v  # WARNING: Removes volumes

# 4. Restart
docker-compose up -d

# 5. Verify health
curl http://localhost:8000/health
```

### 2. Data Recovery from Backup

```bash
# 1. Stop services
docker-compose down

# 2. Restore PostgreSQL
gunzip < backups/20260514_020000/postgres.sql.gz | \
  docker-compose exec -T postgres psql -U absolute absolute_db

# 3. Restore Redis
docker-compose up -d redis
sleep 5
docker cp backups/20260514_020000/redis.rdb \
  $(docker-compose ps -q redis):/data/dump.rdb
docker-compose restart redis

# 4. Restart all services
docker-compose up -d

# 5. Verify
curl http://localhost:8000/health
```

### 3. Rollback to Previous Version

```bash
# 1. List images
docker images | grep absolute

# 2. Stop current
docker-compose down

# 3. Use previous image
# Update docker-compose.yml:
# image: absolute-quantum:previous-sha

# 4. Start with previous version
docker-compose up -d

# 5. Verify
curl http://localhost:8000/health
```

---

## Getting Help

### 1. Collect Diagnostic Information

```bash
#!/bin/bash
# collect_diagnostics.sh

echo "=== System Information ==="
uname -a

echo ""
echo "=== Docker Version ==="
docker --version
docker-compose --version

echo ""
echo "=== Disk Space ==="
df -h

echo ""
echo "=== Memory ==="
free -h

echo ""
echo "=== Docker Stats ==="
docker stats --no-stream

echo ""
echo "=== Health Check ==="
curl -s http://localhost:8000/health | jq

echo ""
echo "=== Recent Logs ==="
docker-compose logs --tail=50 api

echo ""
echo "=== Environment ==="
docker-compose config
```

### 2. Contact Support

- **Email:** support@absolute-quantum.com
- **Documentation:** https://docs.absolute-quantum.com
- **Status Page:** https://status.absolute-quantum.com
- **GitHub Issues:** https://github.com/your-org/A.B.S.O.L.U.T.E/issues

---

## Related Documentation

- [Docker Deployment](docker.md) - Container setup
- [Monitoring](monitoring.md) - Health checks and metrics
- [Production Guide](production.md) - Full production setup

---

**Last updated:** May 14, 2026  
**Version:** 1.0.0
