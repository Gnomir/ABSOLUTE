# A.B.S.O.L.U.T.E. Deployment Guide

**Version:** 1.0.0  
**Last Updated:** April 26, 2026  
**Audience:** DevOps Engineers, System Administrators

---

## Table of Contents

1. [Overview](#overview)
2. [Deployment Environments](#deployment-environments)
3. [Prerequisites](#prerequisites)
4. [Deployment Scripts](#deployment-scripts)
5. [Deployment Phases](#deployment-phases)
6. [Production Deployment](#production-deployment)
7. [Rollback Procedures](#rollback-procedures)
8. [Verification](#verification)
9. [Troubleshooting](#troubleshooting)

---

## Overview

A.B.S.O.L.U.T.E. provides automated deployment scripts for both Linux/macOS (Bash) and Windows (PowerShell) with integrated performance validation via O(1) Sentinel.

### Deployment Philosophy

- **Automated:** Minimal manual intervention required
- **Safe:** Multiple validation phases prevent bad deployments
- **Fast:** Complete deployment in under 5 minutes
- **Reversible:** Easy rollback procedures
- **Verified:** O(1) Sentinel ensures performance quality

### Quick Reference

**Bash (Linux/macOS):**
```bash
# Show help
bash deploy_int05.sh --help

# Dry run (test without changes)
bash deploy_int05.sh --dry-run

# Standard deployment
bash deploy_int05.sh

# Skip tests (NOT recommended)
bash deploy_int05.sh --skip-tests

# Rollback to previous version
bash deploy_int05.sh --rollback
```

**PowerShell (Windows):**
```powershell
# Dry run (test without changes)
.\deploy_int05.ps1 -DryRun

# Standard deployment
.\deploy_int05.ps1

# Skip tests (NOT recommended)
.\deploy_int05.ps1 -SkipTests

# Rollback to previous version
.\deploy_int05.ps1 -Rollback
```

---

## Deployment Environments

### Development

**Purpose:** Local development and testing

**Configuration:**
- Database: SQLite
- Engine: Python AmplitudeEngine
- Cache: None
- Port: 8000

**Deploy:**
```bash
python main.py
```

### Staging

**Purpose:** Pre-production testing

**Configuration:**
- Database: PostgreSQL (single instance)
- Engine: WASM Log-Scalar or Rust Native
- Cache: Redis (optional)
- Port: 8000

**Deploy:**
```bash
# Set staging environment variables
export DEPLOYMENT_ENV=staging
bash deploy_int05.sh
```

### Production

**Purpose:** Live production environment

**Configuration:**
- Database: PostgreSQL (HA with replicas)
- Engine: Rust Native (primary), WASM (fallback)
- Cache: Redis (required)
- Port: 443 (HTTPS)
- Load Balancer: Required

**Deploy:**
```bash
# Set production environment variables
export DEPLOYMENT_ENV=production
bash deploy_int05.sh
```

---

## Prerequisites

### System Requirements

**Minimum:**
- Python 3.11+
- 4 GB RAM
- 2 GB disk space
- Ubuntu 20.04+ / Windows 10+ / macOS 11+

**Recommended (Production):**
- Python 3.11+
- 16 GB RAM
- 10 GB SSD
- Ubuntu 22.04 LTS
- PostgreSQL 15+
- Redis 7+

### Software Dependencies

```bash
# Ubuntu/Debian
sudo apt update
sudo apt install python3.11 python3.11-venv postgresql redis-server

# RHEL/CentOS
sudo dnf install python3.11 postgresql-server redis

# Windows (Chocolatey)
choco install python postgresql redis
```

### Environment Variables

Create `.env` file:

```bash
# Database
DATABASE_URL=sqlite:///data/realityforge.db
# Or for production:
# DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/absolute

# Redis (optional)
REDIS_HOST=localhost
REDIS_PORT=6379

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_WORKERS=4

# Security
JWT_SECRET_KEY=your-secret-key-here
CSRF_SECRET_KEY=your-csrf-secret-here

# Logging
LOG_LEVEL=INFO
```

---

## Deployment Scripts

### Bash Script (Linux/macOS)

**File:** `deploy_int05.sh`

**Usage:**
```bash
# Standard deployment
bash deploy_int05.sh

# Dry run (no changes)
bash deploy_int05.sh --dry-run

# Skip tests (not recommended)
bash deploy_int05.sh --skip-tests

# Rollback to previous version
bash deploy_int05.sh --rollback

# Show help
bash deploy_int05.sh --help
```

**Options:**
- `--dry-run`: Simulate deployment without making changes
- `--skip-tests`: Skip test execution (NOT RECOMMENDED)
- `--rollback`: Rollback to previous deployment version
- `--help`: Show help message

### PowerShell Script (Windows)

**File:** `deploy_int05.ps1`

**Usage:**
```powershell
# Standard deployment
powershell -ExecutionPolicy Bypass -File deploy_int05.ps1

# Dry run
powershell -ExecutionPolicy Bypass -File deploy_int05.ps1 -DryRun

# Skip tests
powershell -ExecutionPolicy Bypass -File deploy_int05.ps1 -SkipTests

# Rollback
powershell -ExecutionPolicy Bypass -File deploy_int05.ps1 -Rollback
```

**Parameters:**
- `-DryRun`: Simulate deployment without making changes
- `-SkipTests`: Skip test execution (NOT RECOMMENDED)
- `-Rollback`: Rollback to previous deployment version

---

## Deployment Environments

A.B.S.O.L.U.T.E. supports three deployment environments. The deployment scripts are **environment-agnostic** - they detect the environment through configuration rather than command-line flags.

### Environment Detection

The deployment scripts automatically detect the target environment based on:

1. **Environment Variables:** `DEPLOYMENT_ENV` (staging, production, development)
2. **Configuration Files:** `.env` file settings
3. **Database URL:** SQLite (development), PostgreSQL single (staging), PostgreSQL HA (production)
4. **API Port:** 8000 (development/staging), 443 (production)

### Setting Deployment Environment

**Linux/macOS (Bash):**
```bash
# Development (default)
bash deploy_int05.sh

# Staging
export DEPLOYMENT_ENV=staging
bash deploy_int05.sh

# Production
export DEPLOYMENT_ENV=production
bash deploy_int05.sh
```

**Windows (PowerShell):**
```powershell
# Development (default)
.\deploy_int05.ps1

# Staging
$env:DEPLOYMENT_ENV="staging"
.\deploy_int05.ps1

# Production
$env:DEPLOYMENT_ENV="production"
.\deploy_int05.ps1
```

### Environment-Specific Configuration

| Setting | Development | Staging | Production |
|---------|-------------|---------|------------|
| **Database** | SQLite | PostgreSQL (1 instance) | PostgreSQL (HA + replicas) |
| **Engine** | WASM or Python | WASM or Rust Native | Rust Native (primary), WASM (fallback) |
| **Cache** | None | Redis (optional) | Redis (required) |
| **Port** | 8000 | 8000 | 443 (HTTPS) |
| **Workers** | 1 | 4 | 8+ |
| **Load Balancer** | No | No | Yes |
| **Monitoring** | Basic | Standard | Full O(1) Sentinel |

---

## Deployment Phases

Both scripts follow the same 6-phase deployment process:

### Phase 1: Pre-flight Checks

**Duration:** ~10 seconds

**Checks:**
- Python version (3.11+)
- Required files exist
- Environment variables set
- Database connectivity
- Port availability

**Output:**
```
=== PHASE 1: Pre-flight Checks ===
[PASS] Python version: 3.11.9
[PASS] Required files present
[PASS] Environment configured
[PASS] Database connectivity OK
[PASS] Port 8000 available
Phase 1 complete - All checks passed
```

### Phase 2: Build Application

**Duration:** ~30 seconds

**Actions:**
- Install dependencies
- Compile Cython extensions (if applicable)
- Build WASM modules
- Create necessary directories

**Output:**
```
=== PHASE 2: Build Application ===
[INFO] Installing dependencies...
[INFO] Compiling Cython extensions...
[INFO] Building WASM modules...
[INFO] Creating directories...
Phase 2 complete - Build successful
```

### Phase 3: Run Unit Tests

**Duration:** ~1-2 minutes

**Actions:**
- Run unit test suite
- Generate coverage report
- Validate test results

**Output:**
```
=== PHASE 3: Unit Tests ===
[INFO] Running unit tests...
tests/unit/test_amplitude_engine.py::test_o1_search PASSED
tests/unit/test_o1_sentinel.py::test_regression_detection PASSED
...
[INFO] 150 passed, 0 failed, 2 skipped
Phase 3 complete - All tests passed
```

### Phase 4: Integration Tests

**Duration:** ~1 minute

**Actions:**
- Test API endpoints
- Validate database operations
- Test WebSocket connections
- Verify authentication flow

**Output:**
```
=== PHASE 4: Integration Tests ===
[INFO] Running integration tests...
tests/integration/test_api.py::test_health_check PASSED
tests/integration/test_auth.py::test_login_flow PASSED
...
[INFO] 45 passed, 0 failed
Phase 4 complete - Integration tests passed
```

### Phase 4.5: O(1) Sentinel Performance Validation

**Duration:** ~2-3 minutes

**Actions:**
- Check O(1) Sentinel module exists
- Run `check-regressions` command
- Validate performance baselines
- Block deployment if regression detected

**Output (Success):**
```
=== PHASE 4.5: O(1) Sentinel Performance Validation ===
[INFO] Running O(1) Sentinel performance validation...
[PASS] O(1) Sentinel: No performance regressions detected
[INFO] Performance metrics validated
Phase 4.5 complete - O(1) Sentinel validation passed
```

**Output (Failure - Deployment Blocked):**
```
=== PHASE 4.5: O(1) Sentinel Performance Validation ===
[INFO] Running O(1) Sentinel performance validation...
[ERROR] O(1) Sentinel BLOCKED: Performance regression detected!

[CRITICAL] rust_native_o1_search
  Performance degraded by 45.23% (157,224 -> 86,102 ops/sec)

[ERROR] Deployment BLOCKED to protect O(1) performance guarantee
[ERROR] Run manual investigation before proceeding
```

**First Deployment:**
```
=== PHASE 4.5: O(1) Sentinel Performance Validation ===
[INFO] Creating initial O(1) performance baseline...
[PASS] Baseline created successfully
Phase 4.5 complete - O(1) Sentinel validation passed
```

### Phase 5: Restart Application

**Duration:** ~10 seconds

**Actions:**
- Stop current application
- Apply database migrations
- Start new application
- Verify startup

**Output:**
```
=== PHASE 5: Restart Application ===
[INFO] Stopping current application...
[INFO] Applying database migrations...
[INFO] Starting new application...
[INFO] Application started on port 8000
Phase 5 complete - Application restarted
```

### Phase 6: Post-deployment Validation

**Duration:** ~30 seconds

**Actions:**
- Health check endpoint
- Smoke tests
- Performance verification
- Log validation

**Output:**
```
=== PHASE 6: Post-deployment Validation ===
[INFO] Running health checks...
[PASS] Health check: /api/v1/health
[PASS] Smoke test: GET /api/v1/engines
[PASS] Performance check: O(1) response time
[PASS] Logs: No errors detected
Phase 6 complete - Deployment successful

====================================
DEPLOYMENT COMPLETE
====================================
Version: 1.0.0
Time: 4m 23s
Status: SUCCESS
```

---

## Production Deployment

### Pre-deployment Checklist

- [ ] Backup database
- [ ] Notify stakeholders
- [ ] Verify rollback procedure
- [ ] Check monitoring systems
- [ ] Review deployment changes
- [ ] Confirm off-hours window (if required)

### Deployment Steps

```bash
# 1. SSH to production server
ssh deploy@production-server

# 2. Navigate to application directory
cd /opt/absolute

# 3. Pull latest code
git pull origin main

# 4. Run deployment script
bash deploy_int05.sh

# 5. Monitor logs
tail -f logs/deployment.log

# 6. Verify deployment
curl https://production-server/api/v1/health
```

### Production Configuration

**Environment Variables:**
```bash
# Production database
DATABASE_URL=postgresql+asyncpg://absolute:secure-password@localhost:5432/absolute_prod

# Redis (required for production)
REDIS_HOST=localhost
REDIS_PORT=6379

# Production workers
API_WORKERS=8

# Security (use strong secrets)
JWT_SECRET_KEY=<generate with: python -c "import secrets; print(secrets.token_hex(32))">
CSRF_SECRET_KEY=<generate similarly>

# Production logging
LOG_LEVEL=WARNING
LOG_FILE=logs/production.log
```

**Systemd Service (Linux):**
```ini
[Unit]
Description=A.B.S.O.L.U.T.E. Platform
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=absolute
WorkingDirectory=/opt/absolute
Environment=PATH=/opt/absolute/venv/bin
ExecStart=/opt/absolute/venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 8
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Enable Service:**
```bash
sudo systemctl enable absolute
sudo systemctl start absolute
sudo systemctl status absolute
```

---

## Rollback Procedures

### Automatic Rollback (Failed Deployment)

If deployment fails at any phase:

1. **Phase 1-4.5 Failure:** No changes made, safe to retry
2. **Phase 5 Failure:** Application may be stopped, requires manual restart
3. **Phase 6 Failure:** Application running but validation failed

### Manual Rollback

**Step 1: Stop Current Application**
```bash
sudo systemctl stop absolute
```

**Step 2: Restore Previous Version**
```bash
# Find previous deployment
ls -la deployments/

# Checkout previous version
git checkout <previous-commit-hash>
```

**Step 3: Restore Database (if needed)**
```bash
# List backups
ls -la backups/

# Restore latest backup
python -m core.backup_manager restore --backup backups/latest.tar.gz
```

**Step 4: Restart Application**
```bash
# Start previous version
sudo systemctl start absolute

# Verify
curl http://localhost:8000/api/v1/health
```

**Step 5: Verify Rollback**
```bash
# Check logs
tail -f logs/production.log

# Run health checks
python -m scripts.health_check

# Verify performance
python -m core.o1_sentinel check-regressions
```

---

## Verification

### Post-deployment Verification

```bash
# 1. Health check
curl http://localhost:8000/api/v1/health
# Expected: {"status": "healthy", "version": "1.0.0"}

# 2. Engine check
curl http://localhost:8000/api/v1/engines/status
# Expected: {"tier1": "available", "tier2": "available", "tier3": "available"}

# 3. Performance check
python -m core.o1_sentinel check-regressions
# Expected: [PASS] No regressions detected

# 4. Database check
python -c "from business.db_handler import DBHandler; db = DBHandler(); print('Database OK')"

# 5. Redis check (if configured)
python -c "import redis; r = redis.Redis(); print('Redis OK' if r.ping() else 'Redis FAIL')"
```

### Monitoring

**Logs:**
```bash
# Application logs
tail -f logs/production.log

# Deployment logs
tail -f logs/deployment.log

# Error logs only
tail -f logs/production.log | grep ERROR
```

**Metrics:**
```bash
# Check response times
curl -w "@curl-format.txt" -o /dev/null -s http://localhost:8000/api/v1/health

# Check throughput
python -m core.o1_sentinel benchmark
```

---

## Troubleshooting

### Deployment Fails at Phase 4.5

**Symptom:**
```
[ERROR] O(1) Sentinel BLOCKED: Performance regression detected!
```

**Solution:**
1. Review regression details in log
2. Investigate root cause
3. Fix performance issue
4. Recreate baseline if needed
5. Retry deployment

```bash
# View regression details
cat logs/deployment.log | grep -A 10 "REGRESSION"

# Recreate baseline (if hardware changed)
python -m core.o1_sentinel create-baseline

# Retry deployment
bash deploy_int05.sh
```

### Database Migration Fails

**Symptom:**
```
ERROR: alembic.util.exc.CommandError: Target database is not up to date
```

**Solution:**
```bash
# Check migration status
alembic current

# Upgrade to latest
alembic upgrade head

# If stuck, downgrade and retry
alembic downgrade -1
alembic upgrade head
```

### Application Won't Start

**Symptom:**
```
Job for absolute.service failed because the control process exited with error code
```

**Solution:**
```bash
# Check status
sudo systemctl status absolute

# View logs
sudo journalctl -u absolute -n 50

# Common fixes:
# 1. Fix permissions
sudo chown -R absolute:absolute /opt/absolute

# 2. Check port
sudo lsof -i :8000

# 3. Test manually
cd /opt/absolute
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

---

## Related Documentation

- [Architecture Guide](ARCHITECTURE.md)
- [O(1) Sentinel Guide](O1_SENTINEL_GUIDE.md)
- [Troubleshooting Guide](../ops/TROUBLESHOOTING.md)
- [Monitoring Guide](../ops/MONITORING.md)

---

**Maintained by:** Chief Architect Team  
**Last Review:** April 26, 2026  
**Next Review:** May 26, 2026
