# Redis Installation Action Plan for A.B.S.O.L.U.T.E.

**Date**: May 7, 2026  
**Current Status**: ⚠️ Redis Not Installed - System Running on In-Memory Fallback  
**Priority**: Medium (Required before production deployment)

---

## Executive Summary

Redis is **NOT installed** on this Windows system. The A.B.S.O.L.U.T.E. system is currently operating correctly with **in-memory fallback cache** (BoundedDict, max 10,000 entries).

**For development**: Current setup is FINE - no immediate action required.  
**For production**: Redis MUST be installed before multi-worker deployment.

---

## Current System Diagnostics

### What We Know from Server Logs

```
Error 10061 connecting to localhost:6379
Подключение не установлено, т.к. конечный компьютер отверг запрос на подключение
```

**Error 10061** = "Connection refused" means:
- ❌ No process is listening on port 6379
- ❌ Redis server is NOT installed or NOT running
- ✅ System correctly detected this and switched to fallback mode

### System Status

| Component | Status | Details |
|-----------|--------|---------|
| API Gateway | ✅ Running | Port 8000 |
| AmplitudeEngine | ✅ Running | 1000 qubits |
| KERNEL | ✅ Running | Initialized |
| PostgreSQL | ✅ Connected | Working |
| **Redis** | ⚠️ **Not Installed** | Using in-memory fallback |
| Health Endpoint | ✅ Working | Reports "degraded" correctly |

---

## Installation Options

### Option 1: Docker Redis (⭐ RECOMMENDED for Dev/Staging)

**Why Docker?**
- ✅ Free and officially supported
- ✅ 5-minute setup
- ✅ Easy to start/stop
- ✅ Matches production containerized deployments
- ✅ No Windows registry changes

**Installation Steps**:

#### Step 1: Install Docker Desktop
```powershell
# Download from:
https://www.docker.com/products/docker-desktop/

# Or use winget:
winget install Docker.DockerDesktop
```

#### Step 2: Start Redis Container
```powershell
# Simple (no password):
docker run -d --name redis-absolute `
  -p 6379:6379 `
  --restart unless-stopped `
  redis:latest

# With password (recommended):
docker run -d --name redis-absolute `
  -p 6379:6379 `
  -v redis-data:/data `
  --restart unless-stopped `
  redis:latest `
  redis-server --requirepass "YourSecurePassword123!"
```

#### Step 3: Verify Installation
```powershell
# Check container is running:
docker ps

# Test Redis:
docker exec -it redis-absolute redis-cli ping
# Should return: PONG

# If using password:
docker exec -it redis-absolute redis-cli -a "YourSecurePassword123!" ping
```

#### Step 4: Update A.B.S.O.L.U.T.E. Configuration

If you used a password, update `.env` file:
```env
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=YourSecurePassword123!
```

If no password, no changes needed - system will auto-detect Redis!

#### Step 5: Test Integration
```powershell
# Restart A.B.S.O.L.U.T.E. server (if running)
# It will automatically detect Redis

# Check health endpoint:
curl http://localhost:8000/health | ConvertFrom-Json | Select-Object -ExpandProperty redis
```

**Expected Output** (with Redis):
```json
{
  "status": "healthy",
  "mode": "redis",
  "fallback_enabled": false,
  "connected_clients": 4,
  "used_memory": "1.30M",
  "total_keys": 24
}
```

---

### Option 2: WSL2 Redis (Free, Linux-Native)

**Why WSL2?**
- ✅ Free (open source Redis)
- ✅ Native Linux performance
- ✅ No Docker overhead
- ✅ Good for development

**Installation Steps**:

#### Step 1: Install WSL2
```powershell
# Run as Administrator:
wsl --install

# Restart computer when prompted
```

#### Step 2: Install Redis in WSL
```bash
# Open Ubuntu terminal from Start menu

# Add Redis repository:
curl -fsSL https://packages.redis.io/gpg | sudo gpg --dearmor -o /usr/share/keyrings/redis-archive-keyring.gpg

echo "deb [signed-by=/usr/share/keyrings/redis-archive-keyring.gpg] https://packages.redis.io/deb $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/redis.list

# Install Redis:
sudo apt-get update
sudo apt-get install redis

# Start Redis:
sudo service redis-server start

# Enable auto-start:
sudo systemctl enable redis-server

# Test:
redis-cli ping
# Should return: PONG
```

#### Step 3: Access from Windows
Redis will be available at `localhost:6379` from Windows automatically.

---

### Option 3: Memurai (Native Windows, Production)

**Why Memurai?**
- ✅ Native Windows application
- ✅ Installs as Windows Service
- ✅ Redis-compatible
- ✅ Production-ready

**Limitations**:
- ⚠️ Free for development only
- ⚠️ Requires commercial license for production

**Installation Steps**:

#### Step 1: Download
```
https://www.memurai.com/get-memurai
→ Download Memurai Developer (free for dev)
```

#### Step 2: Install
1. Run installer as Administrator
2. Follow installation wizard
3. Memurai auto-installs as Windows Service
4. Service starts automatically

#### Step 3: Verify
```powershell
# Check service:
Get-Service Memurai

# Test connection:
& "C:\Program Files\Memurai\redis-cli.exe" ping
# Should return: PONG
```

---

## Recommendation Matrix

| Criteria | Docker | WSL2 | Memurai |
|----------|--------|------|---------|
| **Cost** | ✅ Free | ✅ Free | ⚠️ Free dev / $ production |
| **Setup Time** | 5 min | 15 min | 10 min |
| **Complexity** | Low | Medium | Low |
| **Performance** | Excellent | Excellent | Excellent |
| **Production Ready** | ✅ Yes | ✅ Yes | ✅ Yes (licensed) |
| **Easy to Remove** | ✅ Yes | ⚠️ Moderate | ⚠️ Uninstall needed |
| **Best For** | **Dev/Staging** | Development | Production |

---

## My Recommendation: **Docker Redis**

For your current development/staging environment, **Docker is the best choice** because:

1. ✅ **Fastest setup** (5 minutes)
2. ✅ **Free forever** (no licensing issues)
3. ✅ **Easy to test recovery scenarios**:
   ```powershell
   docker stop redis-absolute   # Simulate Redis failure
   docker start redis-absolute  # Test recovery
   ```
4. ✅ **Matches production** (if you containerize later)
5. ✅ **Clean isolation** (no Windows registry changes)
6. ✅ **Easy to remove** when done:
   ```powershell
   docker stop redis-absolute
   docker rm redis-absolute
   ```

---

## Action Plan

### Phase 1: Install Docker (If Not Already Installed)

```powershell
# Check if Docker is installed:
docker --version

# If not installed:
winget install Docker.DockerDesktop

# Restart computer when prompted
```

### Phase 2: Start Redis Container

```powershell
# Start Redis:
docker run -d --name redis-absolute `
  -p 6379:6379 `
  --restart unless-stopped `
  redis:latest

# Verify:
docker ps
docker exec -it redis-absolute redis-cli ping
```

### Phase 3: Test A.B.S.O.L.U.T.E. Integration

```powershell
# Server should auto-detect Redis (no restart needed!)

# Check health endpoint:
curl http://localhost:8000/health | ConvertFrom-Json

# You should see:
# "redis": {
#   "status": "healthy",
#   "mode": "redis",
#   "fallback_enabled": false,
#   ...
# }
```

### Phase 4: Test Recovery Scenario

```powershell
# 1. Stop Redis (simulate failure):
docker stop redis-absolute

# 2. Check health endpoint (should show degraded):
curl http://localhost:8000/health | ConvertFrom-Json | Select-Object -ExpandProperty redis
# Expected: "status": "degraded"

# 3. Start Redis (simulate recovery):
docker start redis-absolute

# 4. Check health endpoint again (should recover automatically!):
curl http://localhost:8000/health | ConvertFrom-Json | Select-Object -ExpandProperty redis
# Expected: "status": "healthy"
```

---

## Estimated Timeline

| Phase | Duration | Status |
|-------|----------|--------|
| Install Docker | 10-15 min | ⏳ Pending |
| Start Redis Container | 2 min | ⏳ Pending |
| Verify Integration | 5 min | ⏳ Pending |
| Test Recovery | 5 min | ⏳ Pending |
| **Total** | **~25 minutes** | ⏳ **Not Started** |

---

## Troubleshooting

### Docker Won't Start
```powershell
# Check virtualization is enabled:
systeminfo | Select-String "Virtualization"

# Enable WSL2 (required for Docker):
wsl --update
```

### Port 6379 Already in Use
```powershell
# Find what's using port 6379:
netstat -ano | findstr 6379

# Kill the process:
taskkill /PID <PID> /F

# Or use different port:
docker run -d --name redis-absolute -p 6380:6379 redis:latest
```

### Redis Container Crashes
```powershell
# Check logs:
docker logs redis-absolute

# Remove and recreate:
docker rm -f redis-absolute
docker run -d --name redis-absolute -p 6379:6379 redis:latest
```

### A.B.S.O.L.U.T.E. Still Shows "degraded"
```powershell
# The system checks Redis on every /health request
# Just wait 10-20 seconds and check again

# Or restart the server:
# Stop server (Ctrl+C)
# Restart:
uvicorn api.gateway:app --reload
```

---

## Next Steps

1. ✅ **Decide on installation method** (Docker recommended)
2. ⏳ **Install Docker** (if needed)
3. ⏳ **Start Redis container**
4. ⏳ **Verify integration** with A.B.S.O.L.U.T.E.
5. ⏳ **Test recovery scenario** (stop/start Redis)
6. ⏳ **Document the process** for production deployment

---

## Production Considerations

Before deploying to production with Redis:

### Security
```env
# .env file:
REDIS_PASSWORD=<strong-password>
REDIS_HOST=<production-redis-host>
REDIS_PORT=6379
```

### Docker Compose (Production)
```yaml
version: '3.8'

services:
  redis:
    image: redis:latest
    ports:
      - "6379:6379"
    volumes:
      - redis-data:/data
    command: redis-server --requirepass ${REDIS_PASSWORD} --appendonly yes
    restart: unless-stopped

volumes:
  redis-data:
```

### Monitoring
- Monitor Redis memory usage
- Set up alerts for Redis failures
- Track cache hit/miss rates
- Monitor fallback activations

---

## Conclusion

**Current State**: ✅ System working correctly with in-memory fallback  
**Action Needed**: ❌ None for development  
**Action Needed**: ✅ Install Redis before production deployment  

**Recommended Approach**: Docker Redis (free, fast, easy)  
**Estimated Time**: 25 minutes total  
**Difficulty**: Easy

---

**Prepared by**: Chief Architect  
**Date**: May 7, 2026  
**Status**: ⏳ Awaiting decision on installation method  
**Priority**: Medium (required before production)
