# 🚀 Quick Start: Deploy & Validate Redis Health Fix

**Estimated Time:** 15 minutes  
**Difficulty:** Easy (automated script)

---

## ⚡ One-Command Deployment

```powershell
cd d:\A.B.S.O.L.U.T.E
.\deploy_staging_redis_health.ps1
```

That's it! The script will:
1. ✅ Verify prerequisites (Python, Redis, cURL)
2. ✅ Backup current files
3. ✅ Verify Redis health fix is applied
4. ✅ Run validation tests (10/10 must pass)
5. ✅ Start staging server
6. ✅ Validate /health endpoint
7. ✅ Monitor for 5 minutes (configurable)

---

## 📋 Prerequisites

Before running the deployment script, ensure:

### 1. Redis is Running

```powershell
redis-cli ping
# Expected: PONG
```

If Redis is NOT running:
```powershell
# Start Redis server
redis-server
```

### 2. Python Environment Ready

```powershell
python --version
# Expected: Python 3.11.9

python -m pytest --version
# Expected: pytest 9.0.2
```

### 3. Environment Variables (Optional)

Create `.env` file if it doesn't exist:

```bash
# .env file (optional - defaults will be used)
APP_ENV=staging
REDIS_HOST=localhost
REDIS_PORT=6379
JWT_SECRET_KEY=your_secret_key_here
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/absolute_db
```

---

## 🎯 What the Script Validates

### Redis Health Endpoint Fix

The script verifies that [gateway.py](file:///d:/A.B.S.O.L.U.T.E/api/gateway.py#L453-L466) contains:

**✅ CORRECT Code (After Fix):**
```python
redis_health = cache.health_check()  # ✓ Uses existing method
```

**❌ BUGGY Code (Before Fix - Should NOT be present):**
```python
await cache.ping()  # ✗ AttributeError: no 'ping' method
```

### Expected Health Endpoint Response

**When Redis is Connected:**
```json
{
  "status": "healthy",
  "engine": "initialized",
  "kernel": "initialized",
  "redis": {
    "status": "healthy",
    "mode": "redis",
    "fallback_enabled": false,
    "connected_clients": 5,
    "used_memory": "2.5M",
    "total_keys": 150
  }
}
```

**When Redis is Unavailable (Fallback Mode):**
```json
{
  "status": "healthy",
  "engine": "initialized",
  "kernel": "initialized",
  "redis": {
    "status": "degraded",
    "mode": "in-memory fallback",
    "fallback_enabled": true
  }
}
```

---

## 🔍 Manual Verification Steps

If you want to manually verify the fix:

### Step 1: Check the Code

```powershell
# Verify fix is present
Select-String -Path "api\gateway.py" -Pattern "cache\.health_check\(\)"

# Verify old bug is removed
Select-String -Path "api\gateway.py" -Pattern "await cache\.ping\(\)"
# Expected: NO MATCHES
```

### Step 2: Start Server Manually

```powershell
cd d:\A.B.S.O.L.U.T.E
$env:APP_ENV = "staging"
python -m uvicorn api.gateway:app --host 0.0.0.0 --port 8000 --reload
```

### Step 3: Test Health Endpoint

```powershell
# Basic health check
curl http://localhost:8000/health | ConvertFrom-Json | ConvertTo-Json -Depth 5

# Or using PowerShell
$response = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
$response.redis | Format-List
```

### Step 4: Test Redis Fallback Mode

```powershell
# 1. Stop Redis
redis-cli shutdown

# 2. Restart API server (Ctrl+C, then start again)

# 3. Check health endpoint
$response = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
$response.redis.status
# Expected: "degraded"

# 4. Start Redis again
redis-server

# 5. Restart API server

# 6. Verify recovery
$response = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
$response.redis.status
# Expected: "healthy"
```

---

## 📊 Monitoring Commands

### Quick Health Check (One-Liner)

```powershell
while($true) { (Invoke-RestMethod http://localhost:8000/health).redis.status; Start-Sleep 5 }
```

### Detailed Monitoring

```powershell
.\monitor_health.ps1 -Duration 10 -Interval 5
```

### View Logs

```powershell
Get-Content logs\*.log -Tail 50
```

---

## ✅ Success Criteria

Deployment is successful if:

1. ✅ Script completes without errors
2. ✅ All 10 Redis health tests pass
3. ✅ Server starts successfully
4. ✅ `/health` endpoint returns 200 OK
5. ✅ Redis status shows "healthy" (or "degraded" if Redis unavailable)
6. ✅ Engine status: "initialized"
7. ✅ Kernel status: "initialized"
8. ✅ Monitoring shows ≥95% success rate

---

## 🚨 Troubleshooting

### Issue: Redis Not Running

**Symptom:** Health endpoint shows `redis.status: "degraded"`

**Solution:**
```powershell
redis-server
# Then restart API server
```

### Issue: Port 8000 Already in Use

**Symptom:** Server fails to start

**Solution:**
```powershell
# Find process using port 8000
Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object OwningProcess

# Kill the process
Stop-Process -Id <PROCESS_ID> -Force
```

### Issue: Tests Fail

**Symptom:** Redis health tests fail

**Solution:**
```powershell
# Run tests with verbose output
python -m pytest tests/test_health_endpoint_redis.py -v --tb=long

# Check if fix is applied
Select-String -Path "api\gateway.py" -Pattern "health_check\(\)"
```

### Issue: Import Errors

**Symptom:** `ModuleNotFoundError` when starting server

**Solution:**
```powershell
# Install dependencies
pip install -r requirements.txt
```

---

## 📝 Script Options

```powershell
# Dry run (no changes made)
.\deploy_staging_redis_health.ps1 -DryRun

# Skip tests (faster deployment)
.\deploy_staging_redis_health.ps1 -SkipTests

# Monitor for 10 minutes instead of 5
.\deploy_staging_redis_health.ps1 -MonitorDuration 10

# Combine options
.\deploy_staging_redis_health.ps1 -DryRun -SkipTests -MonitorDuration 15
```

---

## 📚 Additional Resources

- **Full Deployment Plan:** [STAGING_DEPLOYMENT_PLAN.md](file:///d:/A.B.S.O.L.U.T.E/STAGING_DEPLOYMENT_PLAN.md)
- **Code Review Report:** [FINAL_CODE_REVIEW_AND_DEPLOYMENT_REPORT.md](file:///d:/A.B.S.O.L.U.T.E/FINAL_CODE_REVIEW_AND_DEPLOYMENT_REPORT.md)
- **Redis Fix Verification:** [REDIS_HEALTH_ENDPOINT_FIX_VERIFICATION.md](file:///d:/A.B.S.O.L.U.T.E/REDIS_HEALTH_ENDPOINT_FIX_VERIFICATION.md)
- **Health Monitoring Script:** [monitor_health.ps1](file:///d:/A.B.S.O.L.U.T.E/monitor_health.ps1)

---

## 🎯 What Happens After Deployment

1. **Server runs in background** - Monitor the new PowerShell window
2. **Health endpoint is accessible** at `http://localhost:8000/health`
3. **Monitoring runs for 5 minutes** - Shows real-time Redis status
4. **Logs are saved** to `logs/redis_health_deployment_TIMESTAMP.log`
5. **Backup created** in `backups/redis_health_staging_TIMESTAMP/`

---

## 🚀 Ready to Deploy?

```powershell
cd d:\A.B.S.O.L.U.T.E
.\deploy_staging_redis_health.ps1
```

**Good luck! 🎉**

---

**Created By:** Chief Architect AI Agent  
**Date:** May 7, 2026  
**Status:** Ready for Execution
