# A.B.S.O.L.U.T.E. API Documentation

**Version:** 3.0.0  
**Status:** PRODUCTION READY  
**Classification:** SECRET PROJECT

---

## 📋 OVERVIEW

A.B.S.O.L.U.T.E. (Autonomous Bayesian System for Optimized Learning with Uncertainty Quantification and Temporal Evolution)

### Base URL:
```
http://localhost:8000
```

### Authentication:
- JWT tokens in HttpOnly cookies
- API key via `X-License-Key` header
- CSRF token for state-changing operations

---

## 🔐 AUTHENTICATION

### POST `/auth/login`

Login and receive JWT tokens.

**Request:**
```json
{
  "email": "user@example.com",
  "password": "securepassword"
}
```

**Response:**
```json
{
  "access_token": "eyJ...",
  "token_type": "Bearer",
  "csrf_token": "abc123..."
}
```

**Rate Limit:** 10 attempts/minute

---

### POST `/auth/refresh`

Refresh access token using refresh token.

**Response:**
```json
{
  "access_token": "eyJ...",
  "token_type": "Bearer"
}
```

---

### POST `/auth/logout`

Revoke current access token.

---

## 🧪 CHEMISTRY MODULE

### POST `/chemistry`

Perform quantum chemistry computations.

**Request:**
```json
{
  "operation": "vqe_compute",
  "molecule": "H2O",
  "geometry": "O 0 0 0; H 0 0 1; H 0 1 0",
  "basis_set": "sto-3g"
}
```

**Operations:**
- `vqe_compute` - Variational Quantum Eigensolver
- `energy_calculation` - Single point energy
- `optimization` - Geometry optimization

**Response:**
```json
{
  "energy": -74.982,
  "unit": "hartree",
  "converged": true,
  "iterations": 15,
  "computation_time_ms": 234.5
}
```

**Performance:**
- Mean: 43 ms
- P95: 69 ms

---

## 💊 PHARMACEUTICAL MODULE

### POST `/pharma/screen`

Screen compounds for drug discovery.

**Request:**
```json
{
  "compounds": [
    {
      "smiles": "CCO",
      "name": "Ethanol"
    },
    {
      "smiles": "CC(=O)O",
      "name": "Acetic acid"
    }
  ],
  "target_protein": "protein_xyz"
}
```

**Response:**
```json
{
  "results": [
    {
      "compound": "Ethanol",
      "binding_energy_kcal_mol": -5.2,
      "affinity": "moderate",
      "rank": 1
    }
  ],
  "total_screened": 2,
  "computation_time_ms": 145.3
}
```

**Complexity:** O(M log M) where M = number of compounds

**Performance:**
- Mean: 44 ms
- P95: 52 ms

---

## 🏥 MEDICAL MODULE

### POST `/medical/triage`

Medical triage and diagnosis assistance.

**Request:**
```json
{
  "patient_data": {
    "age": 45,
    "symptoms": ["fever", "cough", "fatigue"],
    "medical_history": ["hypertension"]
  }
}
```

**Response:**
```json
{
  "triage_level": "urgent",
  "possible_conditions": [
    {
      "condition": "Influenza",
      "probability": 0.75,
      "severity": "moderate"
    }
  ],
  "recommendations": [
    "Seek medical attention within 24 hours",
    "Monitor temperature"
  ]
}
```

**Performance:**
- Mean: 36 ms
- P95: 48 ms

---

## 🌍 CLIMATE MODULE

### POST `/climate/simulation`

Run climate simulations.

**Request:**
```json
{
  "region": "europe",
  "scenario": "RCP4.5",
  "time_horizon": 2050,
  "parameters": {
    "resolution_km": 50,
    "ensemble_size": 10
  }
}
```

**Response:**
```json
{
  "temperature_change_c": 2.1,
  "precipitation_change_percent": -5.3,
  "confidence_interval": [1.8, 2.4],
  "simulation_time_ms": 567.8
}
```

---

## 💰 FINANCE MODULE

### POST `/finance/portfolio`

Portfolio optimization.

**Request:**
```json
{
  "assets": ["AAPL", "GOOGL", "MSFT"],
  "budget": 100000,
  "risk_tolerance": 0.5,
  "time_horizon_years": 5
}
```

**Response:**
```json
{
  "allocation": {
    "AAPL": 0.40,
    "GOOGL": 0.35,
    "MSFT": 0.25
  },
  "expected_return": 0.12,
  "risk": 0.08,
  "sharpe_ratio": 1.5
}
```

---

## 📊 MONITORING

### GET `/health`

Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "database": "connected",
  "redis": "connected",
  "timestamp": 1620000000
}
```

**Performance:**
- Mean: 161 ms
- P95: 187 ms

---

### GET `/metrics`

Prometheus metrics endpoint.

**Response:** Prometheus text format (1,209 metrics)

**Example:**
```
# HELP http_requests_total Total HTTP requests
# TYPE http_requests_total counter
http_requests_total{method="GET",endpoint="/health",status="200"} 1234
```

---

### GET `/metrics/performance`

Performance metrics (JSON format).

**Response:**
```json
{
  "timestamp": 1620000000,
  "metrics": {
    "requests_total": 12345,
    "errors_total": 123,
    "avg_response_time_ms": 45.6,
    "p95_response_time_ms": 120.3
  }
}
```

---

## 🔧 ENGINE ROUTING

### Poincaré Disk Geometric Routing

The system automatically routes computations to optimal engines based on qubit count:

| Qubits | R(N) | Regime | Engine |
|--------|------|--------|--------|
| < 106 | < 0.099 | exact | Rust Native |
| 106-1023 | 0.099-0.762 | log_scalar | Rust Native |
| 1024-5000 | 0.762-0.842 | hyperbolic | WASM Log-Scalar |
| 5000+ | > 0.842 | hyperbolic | WASM Unlimited |

**Routing Performance:** 0.001-0.002 ms per decision

---

## 📈 RATE LIMITS

| Tier | Requests/Minute | Concurrent Users |
|------|----------------|------------------|
| Free | 20 | 1-2 |
| Starter | 60 | 5-10 |
| Professional | 100 | 10-20 |
| Enterprise | 500 | 50-100 |
| Unlimited | 10,000 | 1000+ |

**Rate Limit Response:**
```json
{
  "error": "Rate limit exceeded",
  "detail": "Too many requests. Please try again later.",
  "retry_after_seconds": 1
}
```

---

## 🔒 SECURITY

### Headers:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `X-XSS-Protection: 1; mode=block`
- `Strict-Transport-Security: max-age=31536000`

### Authentication:
- JWT in HttpOnly cookies (not accessible via JavaScript)
- CSRF token protection
- Token rotation on refresh
- Token revocation on logout

### Password Security:
- SHA3-512 + bcrypt hybrid
- 2^12 iterations (4096 rounds)
- Automatic salt generation

---

## 📊 ERROR CODES

| Code | Meaning | Action |
|------|---------|--------|
| 400 | Bad Request | Check request format |
| 401 | Unauthorized | Provide valid JWT |
| 403 | Forbidden | Insufficient permissions |
| 429 | Too Many Requests | Wait and retry |
| 500 | Internal Server Error | Check logs |
| 503 | Service Unavailable | Service down, retry later |

---

## 🔧 SDK USAGE

### Python:
```python
import requests

# Login
resp = requests.post("http://localhost:8000/auth/login", json={
    "email": "user@example.com",
    "password": "password"
})

# Use chemistry
resp = requests.post("http://localhost:8000/chemistry", json={
    "operation": "vqe_compute",
    "molecule": "H2O"
})
```

### JavaScript:
```javascript
// Login
const loginResp = await fetch('http://localhost:8000/auth/login', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    email: 'user@example.com',
    password: 'password'
  })
});

// Use chemistry
const result = await fetch('http://localhost:8000/chemistry', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    operation: 'vqe_compute',
    molecule: 'H2O'
  })
});
```

---

## 📞 SUPPORT

**For internal use only - SECRET PROJECT**

Contact: Technical Director  
Documentation: `/docs` endpoint  
Health Check: `/health` endpoint  
Metrics: `/metrics` endpoint

---

**API Version:** 3.0.0  
**Last Updated:** May 15, 2026  
**Status:** PRODUCTION READY
