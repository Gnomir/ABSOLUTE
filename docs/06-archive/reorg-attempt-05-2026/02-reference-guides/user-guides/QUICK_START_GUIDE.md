# A.B.S.O.L.U.T.E. Quick Start Guide

**Time to Complete:** 15 minutes  
**Prerequisites:** Python 3.11, Git  
**Goal:** Running A.B.S.O.L.U.T.E. API server with climate prediction module

---

## 🚀 Quick Start (Development)

### Step 1: Clone Repository (2 minutes)

```bash
git clone <repository-url> A.B.S.O.L.U.T.E
cd A.B.S.O.L.U.T.E
```

### Step 2: Setup Python Environment (3 minutes)

```bash
# Create virtual environment
python3.11 -m venv venv

# Activate (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Activate (Linux/macOS)
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 3: Configure Environment (2 minutes)

```bash
# Copy template
cp .env.example .env

# Generate secrets (Windows)
python -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_hex(64))" >> .env
python -c "import secrets; print('CSRF_SECRET_KEY=' + secrets.token_hex(32))" >> .env

# Generate secrets (Linux/macOS)
echo "JWT_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(64))')" >> .env
echo "CSRF_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')" >> .env
```

### Step 4: Launch Server (1 minute)

```bash
# Windows
set PYTHONIOENCODING=utf-8
python -m uvicorn api.gateway:app --reload --host 0.0.0.0 --port 8000

# Linux/macOS
PYTHONIOENCODING=utf-8 python -m uvicorn api.gateway:app --reload --host 0.0.0.0 --port 8000
```

### Step 5: Verify Installation (2 minutes)

Open browser and visit:
- **Swagger UI:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health
- **Metrics:** http://localhost:8000/metrics

**Expected Response from /health:**
```json
{
  "status": "healthy",
  "engine": "initialized",
  "kernel": "initialized"
}
```

---

## 🧪 Test the Climate Module (5 minutes)

### Test 1: Disaster Risk Assessment

```bash
curl -X POST http://localhost:8000/api/v1/climate/predict \
  -H "Content-Type: application/json" \
  -d '{
    "region": "gulf_stream",
    "horizon_hours": 72,
    "disaster_types": ["hurricane"],
    "resolution_km": 5.0,
    "confidence_threshold": 0.95
  }'
```

**Expected Response:**
```json
{
  "request_id": "550e8400-...",
  "assessments": [{
    "disaster_type": "hurricane",
    "probability": 0.89,
    "confidence": 0.94,
    "risk_level": "high",
    "early_warning_hours": 48
  }],
  "latency_ms": 0.23
}
```

### Test 2: Ocean Turbulence Analysis

```bash
curl -X POST http://localhost:8000/api/v1/climate/ocean_turbulence \
  -H "Content-Type: application/json" \
  -d '{
    "region": "gulf_stream",
    "sensor_count": 1000,
    "analysis_depth_km": 100.0
  }'
```

**Expected Response:**
```json
{
  "region": "gulf_stream",
  "spiral_deviation": 2.8184,
  "phi_resonance": 0.3705,
  "turbulence_level": "moderate"
}
```

### Test 3: Urban Heat Island Mitigation

```bash
curl -X POST http://localhost:8000/api/v1/climate/urban_heat \
  -H "Content-Type: application/json" \
  -d '{
    "city_name": "Kyiv",
    "city_area_km2": 839.0,
    "population": 2950000,
    "existing_green_zones": 150,
    "budget_usd": 10000000
  }'
```

**Expected Response:**
```json
{
  "city_name": "Kyiv",
  "heat_index_before": 0.75,
  "heat_index_after": 0.50,
  "heat_reduction_pct": 33.3,
  "estimated_trees": 5000
}
```

---

## 🐳 Quick Start (Production with Docker)

### Step 1: Install Docker (5 minutes)

```bash
# Ubuntu
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER
newgrp docker

# Verify
docker --version
docker compose version
```

### Step 2: Configure Production .env (3 minutes)

```bash
cp .env.example .env

# Generate all secrets
python3 - << 'EOF'
import secrets, string

keys = {
    "JWT_SECRET_KEY": secrets.token_hex(64),
    "LICENSE_SECRET_KEY": secrets.token_hex(32),
    "CSRF_SECRET_KEY": secrets.token_hex(32),
    "REDIS_PASSWORD": secrets.token_hex(32),
    "DB_PASSWORD": ''.join(secrets.choice(
        string.ascii_letters + string.digits + '!@#$%^&*'
    ) for _ in range(24)),
}

for k, v in keys.items():
    print(f"{k}={v}")
EOF
```

Copy generated values into `.env` and set:
```ini
ABSOLUTE_ENV=production
DEBUG=false
ENABLE_LICENSE_VALIDATION=false  # Temporarily disable for testing
```

### Step 3: Launch Production Stack (2 minutes)

```bash
docker compose -f docker-compose.prod.yml up -d

# Verify
docker compose -f docker-compose.prod.yml ps
```

**Expected Output:**
```
NAME                      STATUS         PORTS
absolute-api-gateway      Up (healthy)   0.0.0.0:8000->8000/tcp
absolute-postgres         Up (healthy)   localhost:5432
absolute-redis            Up (healthy)   localhost:6379
```

### Step 4: Test Production Deployment (1 minute)

```bash
curl http://localhost:8000/health
```

---

## 📚 Next Steps

After completing quick start, continue with:

### For Users
→ [USER_GUIDE_UA.md](for-clients/USER_GUIDE_UA.md) — Learn what A.B.S.O.L.U.T.E. can do for you

### For Administrators
→ [SYSADMIN_COMPLETE.md](for-admin/SYSADMIN_COMPLETE.md) — Complete operational guide

### For Developers
→ [COMPLETE_TECHNICAL_REFERENCE.md](technical/COMPLETE_TECHNICAL_REFERENCE.md) — API reference, math, integration

### For Climate Module Users
→ [COMPLETE_TECHNICAL_REFERENCE.md](technical/COMPLETE_TECHNICAL_REFERENCE.md) Part III, Section 9 — Climate API details

---

## 🆘 Common Issues

### "ModuleNotFoundError: No module named 'fastapi'"

**Solution:** Activate virtual environment and install dependencies
```bash
.\venv\Scripts\Activate.ps1  # Windows
source venv/bin/activate      # Linux/macOS
pip install -r requirements.txt
```

### "UnicodeEncodeError" on Windows

**Solution:** Set UTF-8 encoding
```bash
set PYTHONIOENCODING=utf-8
```

### "Address already in use (port 8000)"

**Solution:** Kill existing process
```bash
# Windows
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# Linux/macOS
lsof -i :8000
kill -9 <PID>
```

### "All API requests return 403"

**Solution:** Disable license validation for testing
```ini
# In .env
ENABLE_LICENSE_VALIDATION=false
```

---

## 📊 Verification Checklist

- [ ] Python 3.11 installed (`python --version`)
- [ ] Dependencies installed (`pip list | grep fastapi`)
- [ ] `.env` file created with secrets
- [ ] Server starts without errors
- [ ] `/health` returns `{"status": "healthy"}`
- [ ] Climate prediction endpoint works
- [ ] Ocean turbulence endpoint works
- [ ] Urban heat endpoint works

---

## 💡 Pro Tips

1. **Use Swagger UI** for interactive testing: http://localhost:8000/docs
2. **Check logs** for troubleshooting: `docker compose logs -f api-gateway`
3. **Monitor performance** at: http://localhost:8000/metrics
4. **Batch WASM requests** for 100× performance improvement
5. **Enable Redis** in production for session persistence

---

## 📞 Need Help?

- **Documentation:** [DOCUMENTATION_MASTER_INDEX.md](DOCUMENTATION_MASTER_INDEX.md)
- **GitHub Issues:** https://github.com/realityforge/absolute/issues
- **Email:** support@realityforge.com
- **Telegram:** @absolute_support

---

**Ready to dive deeper?** Continue with [COMPLETE_TECHNICAL_REFERENCE.md](technical/COMPLETE_TECHNICAL_REFERENCE.md)
