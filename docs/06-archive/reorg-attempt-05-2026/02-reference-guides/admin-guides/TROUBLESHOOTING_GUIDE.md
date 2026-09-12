# A.B.S.O.L.U.T.E. Troubleshooting Guide

**Version:** 1.0.0  
**Last Updated:** April 29, 2026  
**Audience:** System Administrators, DevOps Engineers  
**Classification:** INTERNAL USE

---

## Table of Contents

1. [Common Issues](#common-issues)
2. [Engine Problems](#engine-problems)
3. [Database Issues](#database-issues)
4. [Authentication & Authorization](#authentication--authorization)
5. [Performance Problems](#performance-problems)
6. [Deployment Failures](#deployment-failures)
7. [License System Errors](#license-system-errors)
8. [WebSocket Connection Issues](#websocket-connection-issues)
9. [Industry Module Errors](#industry-module-errors)
10. [Diagnostic Tools](#diagnostic-tools)

---

## Common Issues

### Application Won't Start

**Symptom:** `python main.py` fails with error

**Diagnosis:**
```bash
# Check Python version
python --version  # Must be 3.11+

# Check dependencies
pip list | grep -E "fastapi|uvicorn|numpy"

# Check environment
echo $DATABASE_URL
echo $JWT_SECRET_KEY
```

**Solutions:**

| Error | Cause | Solution |
|-------|-------|----------|
| `ImportError: fastapi` | Missing dependencies | `pip install -r requirements.txt` |
| `JWT_SECRET_KEY not set` | Environment not configured | Add to `.env` file |
| `Address already in use` | Port 8000 occupied | Use `--port 8001` or kill existing process |
| `UnicodeEncodeError` | Windows encoding issue | Set `PYTHONIOENCODING=utf-8` |

### Slow Startup Time

**Symptom:** Application takes >30 seconds to start

**Causes:**
1. Rust engine initialization
2. WASM bridge loading
3. Database migrations
4. Redis connection timeout

**Solution:**
```bash
# Enable startup logging
PYTHONIOENCODING=utf-8 python -m uvicorn api.gateway:app --log-level debug

# Check each component initialization time
# Look for these log lines:
# "Rust Native Engine initialized: 2.3s"
# "WASM Bridge initialized: 1.1s"
# "Database migrations complete: 0.8s"
```

---

## Engine Problems

### Rust Native Engine Not Loading

**Symptom:**
```
WARNING: Rust Native Engine not available, falling back to WASM
```

**Diagnosis:**
```bash
# Check if .pyd/.so file exists
ls -la omega_core_native*.pyd  # Windows
ls -la omega_core_native*.so   # Linux

# Check Python architecture
python -c "import struct; print(struct.calcsize('P') * 8)"  # Must be 64
```

**Solutions:**

1. **File Missing:**
   ```bash
   # Rebuild from source
   cd core/native_extension
   python setup_cython_build.py build_ext --inplace
   ```

2. **Architecture Mismatch:**
   ```bash
   # Check file type
   file omega_core_native*.pyd
   
   # Expected: PE32+ executable (64-bit)
   # If 32-bit: rebuild with 64-bit Python
   ```

3. **Missing Dependencies:**
   ```bash
   # Windows: Install Visual C++ Redistributable
   # Download: https://aka.ms/vs/17/release/vc_redist.x64.exe
   
   # Linux: Install build tools
   sudo apt install build-essential python3-dev
   ```

### WASM Engine Initialization Failure

**Symptom:**
```
ERROR: WASM Bridge initialization failed
```

**Diagnosis:**
```bash
# Check WASM file exists
ls -la core/omega_core.wasm

# Verify file integrity
sha256sum core/omega_core.wasm
# Compare with expected hash in docs
```

**Solutions:**

1. **File Corrupted:**
   ```bash
   # Rebuild WASM
   cd core/omega_core_src
   wasm-pack build --release
   cp pkg/omega_core_bg.wasm ../omega_core.wasm
   ```

2. **Memory Allocation Failure:**
   ```python
   # Check available memory
   import psutil
   print(f"Available RAM: {psutil.virtual_memory().available / 1e9:.1f} GB")
   
   # Minimum required: 2 GB
   ```

3. **SIMD Not Supported:**
   ```python
   # Disable SIMD in wasm_bridge.py
   bridge = WASMBridgeEngine(use_simd=False)
   ```

### Engine Performance Degradation

**Symptom:** Computation times increased by >15%

**Diagnosis:**
```bash
# Run O(1) Sentinel benchmark
python -m core.o1_sentinel check-regressions

# Check baselines
cat core/benchmark/baselines.json
```

**Solutions:**

1. **Baseline Drift:**
   ```bash
   # Recalibrate baselines
   python -m core.o1_sentinel recalibrate
   ```

2. **Resource Contention:**
   ```bash
   # Check CPU usage
   top -p $(pgrep -f uvicorn)
   
   # Check memory
   ps aux | grep uvicorn
   ```

3. **Engine Fallback:**
   ```python
   # Verify which engine is being used
   from core.orchestrator import Orchestrator
   orch = Orchestrator()
   print(f"Active engine: {orch.active_engine}")
   ```

---

## Database Issues

### SQLite Database Locked

**Symptom:**
```
sqlite3.OperationalError: database is locked
```

**Causes:**
- Multiple write processes
- Long-running transactions
- Connection pool exhaustion

**Solutions:**

1. **Increase Timeout:**
   ```python
   # In business/db_handler.py
   SQLiteHandler(
       database_url="sqlite:///realityforge.db",
       connect_args={"timeout": 30}  # 30 seconds
   )
   ```

2. **Enable WAL Mode:**
   ```sql
   PRAGMA journal_mode=WAL;
   PRAGMA busy_timeout=30000;
   ```

3. **Check Active Connections:**
   ```bash
   # Find processes using database
   lsof realityforge.db
   ```

### PostgreSQL Connection Failed

**Symptom:**
```
sqlalchemy.exc.OperationalError: could not connect to server
```

**Diagnosis:**
```bash
# Test PostgreSQL connectivity
psql -h localhost -U absolute -d realityforge

# Check PostgreSQL status
sudo systemctl status postgresql
```

**Solutions:**

1. **Service Not Running:**
   ```bash
   sudo systemctl start postgresql
   sudo systemctl enable postgresql
   ```

2. **Wrong Credentials:**
   ```bash
   # Verify DATABASE_URL
   echo $DATABASE_URL
   # Format: postgresql://user:password@host:port/dbname
   ```

3. **Connection Limit Reached:**
   ```sql
   -- Check active connections
   SELECT count(*) FROM pg_stat_activity;
   
   -- Increase max_connections in postgresql.conf
   -- max_connections = 200
   ```

### Migration Failures

**Symptom:**
```
alembic.util.exc.CommandError: Target database is not up to date
```

**Solutions:**

1. **Check Migration Status:**
   ```bash
   alembic current
   alembic history
   ```

2. **Apply Pending Migrations:**
   ```bash
   alembic upgrade head
   ```

3. **Fix Broken Migration:**
   ```bash
   # Rollback last migration
   alembic downgrade -1
   
   # Edit migration file in alembic/versions/
   # Re-apply
   alembic upgrade head
   ```

---

## Authentication & Authorization

### JWT Token Validation Failed

**Symptom:**
```
401 Unauthorized: Invalid token
```

**Diagnosis:**
```python
# Decode token manually
import jwt
token = "eyJ..."
decoded = jwt.decode(token, options={"verify_signature": False})
print(decoded)
# Check 'exp' field
```

**Solutions:**

1. **Token Expired:**
   ```python
   # Increase token lifetime in .env
   JWT_EXPIRATION_HOURS=24
   ```

2. **Wrong Secret Key:**
   ```bash
   # Verify JWT_SECRET_KEY matches across services
   grep JWT_SECRET_KEY .env
   grep JWT_SECRET_KEY docker-compose.yml
   ```

3. **Clock Skew:**
   ```python
   # Allow 60-second clock skew
   jwt.decode(token, secret, algorithms=["HS256"], leeway=60)
   ```

### CSRF Token Validation Failed

**Symptom:**
```
403 Forbidden: CSRF validation failed
```

**Solutions:**

1. **Missing Header:**
   ```javascript
   // Include CSRF token in requests
   const csrfToken = document.cookie.match(/csrf_token=([^;]+)/)[1];
   fetch('/api/v1/compute', {
     headers: {
       'X-CSRF-Token': csrfToken
     }
   });
   ```

2. **Cookie Not Set:**
   ```bash
   # Check cookie in response
   curl -I https://your-domain.com/auth/login
   # Look for: Set-Cookie: csrf_token=...
   ```

3. **Disable for API (if needed):**
   ```python
   # Exempt API routes from CSRF
   CSRF_EXEMPT_ROUTES = ["/api/v1/*"]
   ```

### Role-Based Access Denied

**Symptom:**
```
403 Forbidden: Insufficient permissions
```

**Diagnosis:**
```python
# Check user roles
from business.db_handler import DatabaseHandler
db = DatabaseHandler()
user = db.get_user(user_id="usr_123")
print(f"User roles: {user.roles}")
```

**Solutions:**

1. **Assign Admin Role:**
   ```sql
   UPDATE users SET roles = '["user", "admin"]' WHERE id = 'usr_123';
   ```

2. **Check Endpoint Requirements:**
   ```python
   # In route definition
   @router.post("/admin/users", roles=["admin"])
   async def create_user():
       ...
   ```

---

## Performance Problems

### Slow API Response Times

**Symptom:** API responses take >5 seconds

**Diagnosis:**
```bash
# Enable performance monitoring
export ENABLE_PERFORMANCE_MONITOR=true

# Check response times
curl -w "@curl-format.txt" -o /dev/null -s https://your-domain.com/api/v1/compute/start
```

**curl-format.txt:**
```
time_namelookup:  %{time_namelookup}\n
time_connect:     %{time_connect}\n
time_starttransfer: %{time_starttransfer}\n
time_total:       %{time_total}\n
```

**Solutions:**

1. **Database Query Optimization:**
   ```python
   # Add database indexes
   CREATE INDEX idx_compute_jobs_user_id ON compute_jobs(user_id);
   CREATE INDEX idx_licenses_status ON licenses(status);
   ```

2. **Enable Redis Caching:**
   ```bash
   # Install Redis
   sudo apt install redis-server
   
   # Configure in .env
   REDIS_HOST=localhost
   REDIS_PORT=6379
   ```

3. **Increase Worker Count:**
   ```bash
   # Production with Gunicorn
   gunicorn api.gateway:app \
     --workers 4 \
     --worker-class uvicorn.workers.UvicornWorker
   ```

### High Memory Usage

**Symptom:** Process uses >4 GB RAM

**Diagnosis:**
```bash
# Monitor memory
watch -n 1 "ps aux | grep uvicorn"

# Python memory profiler
pip install memory-profiler
python -m memory_profiler main.py
```

**Solutions:**

1. **Connection Pool Limits:**
   ```python
   # Reduce pool size in config
   DB_POOL_SIZE=10  # Default: 20
   DB_MAX_OVERFLOW=5  # Default: 10
   ```

2. **Batch Processing:**
   ```python
   # Process large datasets in chunks
   BATCH_SIZE = 1000
   for i in range(0, len(data), BATCH_SIZE):
       batch = data[i:i+BATCH_SIZE]
       process(batch)
   ```

3. **Memory Leak Detection:**
   ```python
   # Track object creation
   import tracemalloc
   tracemalloc.start()
   
   # After processing
   snapshot = tracemalloc.take_snapshot()
   for stat in snapshot.statistics('lineno')[:10]:
       print(stat)
   ```

---

## Deployment Failures

### Docker Build Fails

**Symptom:**
```
ERROR: failed to solve: process "/bin/sh -c pip install -r requirements.txt" did not complete successfully
```

**Solutions:**

1. **Check Dockerfile:**
   ```dockerfile
   # Ensure correct base image
   FROM python:3.11-slim
   
   # Install system dependencies first
   RUN apt-get update && apt-get install -y \
       build-essential \
       && rm -rf /var/lib/apt/lists/*
   ```

2. **Clear Docker Cache:**
   ```bash
   docker build --no-cache -f Dockerfile.prod -t absolute-quantum:latest .
   ```

3. **Check Disk Space:**
   ```bash
   df -h
   docker system prune -a
   ```

### Deployment Script Fails

**Symptom:** `deploy_int05.sh` exits with error

**Diagnosis:**
```bash
# Run with verbose output
bash -x deploy_int05.sh

# Check prerequisites
python -m pytest tests/ -q
```

**Common Issues:**

| Phase | Error | Solution |
|-------|-------|----------|
| Pre-flight | Tests failing | Fix tests before deployment |
| Build | Compilation error | Check Rust toolchain |
| Phase 4.5 | O(1) regression | Investigate performance issue |
| Restart | Port in use | Kill old process |

### Health Check Fails

**Symptom:**
```bash
curl http://localhost:8000/health
# Returns 503 or timeout
```

**Diagnosis:**
```python
# Check health endpoint logic
# GET /health checks:
# 1. Database connectivity
# 2. Engine availability
# 3. Redis connection (if configured)
```

**Solutions:**

1. **Database Not Connected:**
   ```bash
   # Check DATABASE_URL
   python -c "from business.db_handler import DatabaseHandler; DatabaseHandler().check_connection()"
   ```

2. **All Engines Failed:**
   ```bash
   # Verify at least one engine available
   python -c "
   from core.amplitude_engine import AmplitudeEngine
   AmplitudeEngine(100).run()
   print('Python engine OK')
   "
   ```

---

## License System Errors

### License Validation Failed

**Symptom:**
```
401 Unauthorized: License validation failed
```

**Diagnosis:**
```bash
# Check license in database
sqlite3 realityforge.db "SELECT * FROM licenses WHERE key = 'ABS-ENT-XXXX-XXXX';"
```

**Solutions:**

1. **Expired License:**
   ```sql
   UPDATE licenses 
   SET expires_at = '2027-12-31', status = 'active'
   WHERE key = 'ABS-ENT-XXXX-XXXX';
   ```

2. **Usage Limit Reached:**
   ```sql
   -- Check usage
   SELECT COUNT(*) FROM compute_jobs 
   WHERE license_key = 'ABS-ENT-XXXX-XXXX'
   AND created_at > date('now', '-30 days');
   
   -- Reset counter (if allowed by license type)
   UPDATE licenses SET monthly_usage = 0 WHERE key = 'ABS-ENT-XXXX-XXXX';
   ```

3. **License Server Unreachable:**
   ```bash
   # Check license server connectivity
   curl https://license.absolute-platform.com/health
   
   # Fallback to local validation
   export LICENSE_SERVER_FALLBACK=true
   ```

### Credits Insufficient

**Symptom:**
```
402 Payment Required: Insufficient credits
```

**Solutions:**

1. **Check Balance:**
   ```bash
   curl https://your-domain.com/api/v1/billing/credits/balance \
     -H "X-License-Key: ABS-QC-XXXX-XXXX"
   ```

2. **Purchase Credits:**
   ```bash
   curl -X POST https://your-domain.com/api/v1/billing/credits/purchase \
     -H "Content-Type: application/json" \
     -d '{"package_id": "starter_1000", "payment_method": "stripe"}'
   ```

3. **Admin Grant:**
   ```bash
   curl -X POST https://your-domain.com/api/v1/admin/credits/grant \
     -H "Authorization: Bearer ADMIN_TOKEN" \
     -d '{"user_id": "usr_123", "amount": 5000}'
   ```

---

## WebSocket Connection Issues

### Connection Refused

**Symptom:**
```
WebSocket connection to 'ws://localhost:8000/ws' failed
```

**Diagnosis:**
```bash
# Check WebSocket endpoint
curl -i -N \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  http://localhost:8000/ws
```

**Solutions:**

1. **Authentication Required:**
   ```javascript
   // Include JWT token in connection
   const ws = new WebSocket('ws://localhost:8000/ws?token=JWT_TOKEN');
   ```

2. **CORS Blocking:**
   ```python
   # In api/websocket.py
   origins = ["http://localhost:3000", "https://app.absolute-platform.com"]
   ```

3. **Server Not Listening:**
   ```bash
   # Check if WebSocket route registered
   python -c "from api.gateway import app; print([r.path for r in app.routes])"
   ```

### Connection Drops Frequently

**Symptom:** WebSocket disconnects every 30-60 seconds

**Solutions:**

1. **Increase Timeout:**
   ```python
   # In api/websocket.py
   PING_INTERVAL = 300  # 5 minutes
   PING_TIMEOUT = 60    # 1 minute
   ```

2. **Client Reconnection Logic:**
   ```javascript
   function connect() {
     const ws = new WebSocket(url);
     
     ws.onclose = () => {
       console.log('Disconnected, reconnecting...');
       setTimeout(connect, 3000);
     };
   }
   ```

3. **Load Balancer Configuration:**
   ```nginx
   # nginx.conf
   location /ws {
     proxy_read_timeout 86400s;
     proxy_send_timeout 86400s;
   }
   ```

---

## Industry Module Errors

### Module Not Found

**Symptom:**
```
404 Not Found: /api/v1/finance/optimize-portfolio
```

**Diagnosis:**
```bash
# Check if module registered
python -c "
from api.gateway import app
routes = [r.path for r in app.routes]
print([r for r in routes if 'finance' in r])
"
```

**Solutions:**

1. **Module Disabled:**
   ```bash
   # Enable in .env
   ENABLE_FINANCE_MODULE=true
   ```

2. **Import Error:**
   ```bash
   # Check module dependencies
   python -c "from api.routes import finance"
   ```

### Module Returns 500 Error

**Symptom:**
```
500 Internal Server Error: Module computation failed
```

**Diagnosis:**
```bash
# Check logs
tail -f logs/absolute.log | grep finance

# Enable debug mode
export DEBUG=true
```

**Common Module Issues:**

| Module | Error | Solution |
|--------|-------|----------|
| Finance | Invalid portfolio data | Validate input format |
| Logistics | Route calculation timeout | Increase timeout to 60s |
| Pharma | Invalid protein sequence | Check amino acid codes |
| Defense | Classification level insufficient | Verify user clearance |

---

## Diagnostic Tools

### Built-in Diagnostics

```bash
# System health check
python -m api.utils.diagnostics

# Engine benchmark
python -c "
from core.o1_sentinel import O1Sentinel
sentinel = O1Sentinel()
sentinel.run_benchmarks()
"

# Database integrity
python -c "
from business.db_handler import DatabaseHandler
db = DatabaseHandler()
db.run_integrity_check()
"
```

### Performance Profiling

```bash
# cProfile
python -m cProfile -o profile.stats main.py
snakeviz profile.stats

# Line profiler
pip install line-profiler
kernprof -l -v api/routes/compute.py
```

### Log Analysis

```bash
# Error logs
grep ERROR logs/absolute.log | tail -50

# Slow queries
grep "duration_ms=[0-9]{4,}" logs/absolute.log

# Authentication failures
grep "401 Unauthorized" logs/absolute.log | awk '{print $NF}' | sort | uniq -c | sort -rn
```

---

## Related Documentation

- [System Architecture](ARCHITECTURE.md)
- [Security Guide](SECURITY_GUIDE.md)
- [Deployment Guide](../for-admin/SYSADMIN_COMPLETE.md)
- [Incident Runbooks](../for-admin/INCIDENT_RUNBOOKS.md)

---

**Maintained by:** Chief Architect Team  
**Last Review:** April 29, 2026  
**Next Review:** May 29, 2026
