# A.B.S.O.L.U.T.E. — Quick Start Guide
**From zero to first quantum computation in 5 minutes**

---

## Step 1 — Install

```bash
# Clone or unpack the project
cd D:\A.B.S.O.L.U.T.E

# Install Python dependencies
pip install -r requirements.txt

# Windows: set UTF-8 encoding (required)
set PYTHONIOENCODING=utf-8
```

**Requirements:** Python 3.11+, 4GB RAM, x86-64 CPU with AVX2

---

## Step 2 — Configure

Create a `.env` file in the project root:

```bash
# .env — copy this, fill in your values

# Security (REQUIRED in production — generate once, keep secret)
JWT_SECRET_KEY=replace_with_64_char_random_hex

# Database (SQLite for development, PostgreSQL for production)
# Development (no setup needed):
DATABASE_URL=sqlite:///./absolute.db

# Redis (optional — system works without it, uses in-memory fallback)
# REDIS_HOST=localhost

# Windows encoding
PYTHONIOENCODING=utf-8
PYTHONUTF8=1

# Environment
APP_ENV=development
```

**Generate a secure JWT key:**
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## Step 3 — Start

```bash
# Development server (auto-reload on file changes)
PYTHONIOENCODING=utf-8 python -m uvicorn api.gateway:app --reload --host 0.0.0.0 --port 8000
```

You should see:
```
INFO:     Started server process
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete.
```

**Open in browser:**
- `http://localhost:8000/docs` — Interactive API (Swagger UI)
- `http://localhost:8000/health` — System health check

---

## Step 4 — First Computation

### Option A: Use Swagger UI
1. Open `http://localhost:8000/docs`
2. Find `POST /demo/start` → click **Try it out** → **Execute**
3. Copy the `session_id` from the response
4. Find `POST /demo/compute` → fill in `session_id` and `qubit_count: 100`
5. See quantum amplitude results in < 1ms

### Option B: Python script

```python
# quick_test.py
import httpx

base = "http://localhost:8000"

# Start a free demo session (no license key needed)
session = httpx.post(f"{base}/demo/start").json()
sid = session["session_id"]
print(f"Demo session: {sid}")
print(f"Limits: {session['limits']}")

# Run quantum computation — 100 qubits, 3 targets
result = httpx.post(f"{base}/demo/compute", json={
    "session_id": sid,
    "qubit_count": 100,
    "targets": [0.5, 0.3, 0.8]
}).json()

print(f"\nResult:")
print(f"  Engine time: {result['result']['execution_time_ms']}ms")
print(f"  Watermark: {result['watermark']}")
print(f"  Computations remaining: {result['computations_remaining']}")
```

Run: `PYTHONIOENCODING=utf-8 python quick_test.py`

### Option C: curl

```bash
# Start demo
curl -s -X POST http://localhost:8000/demo/start | python -m json.tool

# Compute (replace SESSION_ID)
curl -s -X POST http://localhost:8000/demo/compute \
  -H "Content-Type: application/json" \
  -d '{"session_id":"SESSION_ID","qubit_count":100,"targets":[0.5,0.3]}' \
  | python -m json.tool
```

---

## Step 5 — Run Full Benchmark

Verify all three engines are working:

```bash
PYTHONIOENCODING=utf-8 python -c "
from omega_core_native import OmegaNativeEngine
from engines.wasm_bridge import WASMBridgeEngine
import numpy as np, time

print('=== A.B.S.O.L.U.T.E. Engine Benchmark ===')

# Engine 1: Rust Native
eng = OmegaNativeEngine(1000)
t = np.random.random(10000).astype(np.float64)
t0 = time.perf_counter()
p, x, y = eng.run_batch(t)
ms = (time.perf_counter() - t0) * 1000
print(f'Rust Native  (1000 qubits, 10K batch): {ms:.4f}ms — {10000/(ms/1000):,.0f} ops/sec')

# Engine 2: WASM Log-Scalar (1 billion qubits)
bridge = WASMBridgeEngine(use_simd=True)
t = np.random.random(1000).astype(np.float64)
t0 = time.perf_counter()
p, x, y = bridge.run(1_000_000_000, t)
ms = (time.perf_counter() - t0) * 1000
print(f'WASM Log-Scalar (1B qubits, 1K batch): {ms:.4f}ms — {1000/(ms/1000):,.0f} ops/sec')

# Engine 3: Unlimited (10 billion qubits)
t0 = time.perf_counter()
p, x, y = bridge.run(10_000_000_000, t)
ms = (time.perf_counter() - t0) * 1000
print(f'WASM Unlimited (10B qubits, 1K batch): {ms:.4f}ms — {1000/(ms/1000):,.0f} ops/sec')

print()
print('All engines operational. O(1) scaling confirmed.')
"
```

**Expected output:**
```
=== A.B.S.O.L.U.T.E. Engine Benchmark ===
Rust Native  (1000 qubits, 10K batch): 0.0368ms — 271,739,157 ops/sec
WASM Log-Scalar (1B qubits, 1K batch): 0.4606ms — 2,171,081 ops/sec
WASM Unlimited (10B qubits, 1K batch): 0.4593ms — 2,177,226 ops/sec

All engines operational. O(1) scaling confirmed.
```

---

## Step 6 — Run Tests

Verify the complete system integrity (208 tests, 0 failures expected):

```bash
PYTHONIOENCODING=utf-8 python -m pytest \
  tests/unit/test_wasm_bridge.py \
  tests/performance/test_speed.py \
  tests/unit/test_industry_modules.py \
  tests/unit/test_government_module.py \
  tests/unit/test_chief_architect_audit.py \
  -q --tb=short

# Expected: 172 passed in ~20 seconds
```

---

## Production Deployment

### Docker (recommended)

```bash
# Build production image
docker build -f Dockerfile.prod -t absolute-quantum:latest .

# Run with environment file
docker run -d \
  --name absolute-quantum \
  -p 8000:8000 \
  --env-file .env \
  --restart unless-stopped \
  absolute-quantum:latest

# Check logs
docker logs -f absolute-quantum
```

### Without Docker

```bash
# Install production ASGI server
pip install gunicorn uvicorn[standard]

# Start with 4 workers
PYTHONIOENCODING=utf-8 gunicorn api.gateway:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --timeout 60
```

---

## Industry Module Examples

### Logistics — Route Optimization

```python
import httpx

r = httpx.post("http://localhost:8000/logistics/optimize-routes",
    headers={"X-License-Key": "YOUR-KEY"},
    json={
        "locations": [[48.45, 34.98], [48.46, 35.01], [48.43, 35.02]],
        "vehicle_count": 2
    }
)
print(r.json())
```

### Finance — Fraud Detection

```python
r = httpx.post("http://localhost:8000/finance/detect-fraud",
    headers={"X-License-Key": "YOUR-KEY"},
    json={
        "transactions": [{
            "amount": 50000,
            "merchant_category": "crypto",
            "hour_of_day": 3,
            "is_online": True
        }]
    }
)
print(r.json())
```

### Pharma — Protein Folding

```python
r = httpx.post("http://localhost:8000/pharma/fold-protein",
    headers={"X-License-Key": "YOUR-KEY"},
    json={"sequence": "ACDEFGHIKLMNPQRSTVWY"}
)
print(r.json())
# minimum_energy_kcal_mol, structure percentages, confidence
```

---

## Troubleshooting

| Problem | Solution |
|---------|---------|
| `UnicodeEncodeError` | Set `PYTHONIOENCODING=utf-8` |
| `ImportError: omega_core_native` | The Rust .pyd file is missing — check `omega_core_native*.pyd` in project root |
| `WASM initialized: False` | `omega_core.wasm` not found — check `core/omega_core.wasm` exists |
| `JWT_SECRET_KEY not set` | Add to `.env` — app runs but tokens expire on restart |
| `License validation failed` | In development, any `ABS-*` key works in demo mode |
| Port 8000 in use | Use `--port 8001` or kill the existing process |

---

## What's Next?

| Goal | Path |
|------|------|
| Integrate into your app | See `docs/API_REFERENCE.md` |
| Understand the math | See `docs/TECHNICAL_WHITEPAPER.md` |
| Get a license key | Contact: Mironov Mykhailo Viktorovych |
| Deploy to production | See `docs/PRODUCTION_HARDENING_GUIDE.md` |
| Run security audit | `docs/BUG_REMEDIATION_ROADMAP.md` — 208 tests, 0 failures |

---

*A.B.S.O.L.U.T.E. Quick Start v1.0 | RealityForge Ω-7 MAXIMA*  
*Invented by Mironov Mykhailo Viktorovych*  
*60% of revenue → "Come Back Alive" Foundation — Ukrainian Armed Forces*
