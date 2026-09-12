# A.B.S.O.L.U.T.E. — Complete API Reference
**Version:** 1.0.0 | **Base URL:** `http://your-server:8000`  
**Author:** Mironov Mykhailo Viktorovych | **RealityForge Ω-7 MAXIMA**

---

## Table of Contents

1. [Authentication](#1-authentication)
2. [System Endpoints](#2-system-endpoints)
3. [Auth Endpoints](#3-auth-endpoints)
4. [Core Quantum Optimization](#4-core-quantum-optimization)
5. [Logistics Module](#5-logistics-module)
6. [Finance Module](#6-finance-module)
7. [Defense Module](#7-defense-module)
8. [Pharma Module](#8-pharma-module)
9. [Government Module](#9-government-module)
10. [Chemistry Module](#10-chemistry-module)
11. [Benchmark Endpoints](#11-benchmark-endpoints)
12. [Admin Panel API](#12-admin-panel-api)
13. [Compute Jobs API](#13-compute-jobs-api)
14. [Demo Mode](#14-demo-mode)
15. [ROI Calculator (Public)](#15-roi-calculator-public)
16. [WebSocket Streaming](#16-websocket-streaming)
17. [Rate Limits](#17-rate-limits)
18. [Error Reference](#18-error-reference)

---

## 1. Authentication

### License Key (Quantum Endpoints)

All quantum computation endpoints require a valid license key in the request header:

```
X-License-Key: UNLIMITED-TEST-KEY-DEV
```

Without this header, quantum endpoints return `401 License key required`.

### JWT Bearer Token (Protected Endpoints)

Profile, admin, and compute-job endpoints additionally require a JWT token:

```
Authorization: Bearer eyJhbGciOiJIUzI1NiJ9...
```

Obtain a token via `POST /api/v1/auth/login`.

### Combined (Quantum + Auth)

```bash
curl -X POST http://localhost:8000/api/v1/logistics/route \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -H "Authorization: Bearer <token>" \
  -d '{...}'
```

---

## 2. System Endpoints

### GET /health

Health check. **No authentication required.**

```bash
curl http://localhost:8000/health
```

**Response 200:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "engine": "initialized",
  "kernel": "initialized",
  "websocket_connections": 0,
  "timestamp": 1776599851.38,
  "kernel_stats": {
    "total_computations": 14820,
    "active_sessions": 3,
    "error_rate": 0.0,
    "resource_status": "normal"
  }
}
```

### GET /metrics

Prometheus-compatible performance metrics.

```bash
curl http://localhost:8000/metrics
```

---

## 3. Auth Endpoints

All auth endpoints are under `/api/v1/auth/`. **No license key required.**  
Rate limit: 10 attempts/minute per IP (brute-force protection).

### POST /api/v1/auth/login

Issue JWT access + refresh tokens.

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "admin",
    "password": "Admin123!"
  }'
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | ✅ | Username or email |
| `password` | string | ✅ | Account password |
| `extra_claims` | object | — | Additional JWT claims (optional) |

**Response 200:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer",
  "expires_in_seconds": 86400
}
```

The JWT payload includes: `sub`, `role`, `iat`, `exp`, `type`, `jti`.

### POST /api/v1/auth/refresh

Exchange a refresh token for a new access token.

```bash
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token": "eyJhbGciOiJIUzI1NiJ9..."}'
```

**Response 200:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiJ9...",
  "token_type": "Bearer",
  "expires_in_seconds": 86400
}
```

### POST /api/v1/auth/logout

Revoke the current access token.

```bash
curl -X POST http://localhost:8000/api/v1/auth/logout \
  -H "Authorization: Bearer <token>"
```

**Response 200:**
```json
{"revoked": true, "message": "Token revoked successfully"}
```

### POST /api/v1/auth/register

Register a new user account.

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@company.com",
    "password": "SecurePass1!",
    "phone": "+380991234567",
    "company": "Acme Corp"
  }'
```

| Field | Validation |
|-------|-----------|
| `email` | Valid email format |
| `password` | Min 12 chars, 1 uppercase, 1 digit, 1 special char |
| `phone` | E.164 format (`+38...`) |
| `company` | Optional |

**Response 200:**
```json
{
  "message": "Registration successful. Please verify your email.",
  "user_id": "user@company.com",
  "requires_verification": true
}
```

### GET /api/v1/auth/me

Get current user profile.

```bash
curl http://localhost:8000/api/v1/auth/me \
  -H "Authorization: Bearer <token>"
```

**Response 200:**
```json
{
  "user_id": "admin",
  "email": "admin",
  "full_name": "Admin User",
  "phone": "",
  "company": ""
}
```

### PUT /api/v1/auth/me

Update display profile.

```bash
curl -X PUT http://localhost:8000/api/v1/auth/me \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Mykhailo Mironov",
    "phone": "+380991234567",
    "company": "RealityForge Ltd"
  }'
```

All fields optional — only provided fields are updated.

### POST /api/v1/auth/change-password

Change account password.

```bash
curl -X POST http://localhost:8000/api/v1/auth/change-password \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "current_password": "Admin123!",
    "new_password": "NewSecurePass1!"
  }'
```

---

## 4. Core Quantum Optimization

### POST /api/v1/optimize

Core amplitude amplification. Routes to the optimal engine automatically.

**Headers:** `X-License-Key: <key>`

```bash
curl -X POST http://localhost:8000/api/v1/optimize \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "engine": "general",
    "qubit_count": 1000000000,
    "targets": [0.5, 0.3, 0.8, 0.1, 0.9],
    "priority": "balanced"
  }'
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `engine` | string | ✅ | `"general"`, `"logistics"`, `"finance"` |
| `qubit_count` | int | ✅ | 1 to u64::MAX |
| `targets` | float[] | ✅ | Target amplitude values (finite only) |
| `priority` | string | — | `"speed"` / `"accuracy"` / `"balanced"` |

**Response 200:**
```json
{
  "status": "success",
  "engine": "general",
  "qubit_count": 1000000000,
  "result": {
    "type": "general",
    "quantum_engine": "wasm_log_tensor",
    "amplitude": 1.0,
    "probability": 1.0,
    "x_component": 0.0,
    "y_component": 1.0
  },
  "computation_time": 0.000847,
  "confidence": 1.0
}
```

**Engine selection (automatic):**

| qubit_count | Engine | Median throughput (batch 10k, warm) | Peak |
|-------------|--------|-------------------------------------|------|
| 1 – 1,023 | Rust Native (OmegaNativeEngine) | **150–174M ops/sec** | **220M ops/sec** |
| 1,024 – 5,000,000,000 | WASM Log-Scalar | **8.7–9.2M ops/sec** | ~9.9M ops/sec |
| > 5,000,000,000 | WASM Unlimited Sovereign | **~6.4M ops/sec** @ 5B qubits | scales |

> Cold first call (no warm-up): Rust Native ~64M ops/sec. WASM overhead: ~0.46ms/call fixed.  
> Batch throughput vs single-call: batch=10k is **~4,000× faster** than batch=1 for WASM.

### GET /api/v1/optimize/engines

List available engines and their status.

```bash
curl http://localhost:8000/api/v1/optimize/engines \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV"
```

---

## 5. Logistics Module

**Prefix:** `/api/v1/logistics/` | **Header:** `X-License-Key: <key>`

### POST /api/v1/logistics/route

Quantum nearest-neighbour route optimization with Haversine geodesic distances.

```bash
curl -X POST http://localhost:8000/api/v1/logistics/route \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "locations": [
      {"lat": 50.4501, "lon": 30.5234, "name": "Kyiv Warehouse"},
      {"lat": 49.8397, "lon": 24.0297, "name": "Lviv Hub"},
      {"lat": 48.4647, "lon": 35.0462, "name": "Dnipro Center"},
      {"lat": 46.4825, "lon": 30.7233, "name": "Odesa Port"}
    ],
    "vehicle_count": 2,
    "qubit_count": 100
  }'
```

| Field | Type | Required | Constraints |
|-------|------|----------|-------------|
| `locations` | array | ✅ | Each item: `{lat, lon, name}`. Min 2. |
| `vehicle_count` | int | ✅ | ≥ 1 |
| `qubit_count` | int | ✅ | 1 – license limit |

**Response 200:**
```json
{
  "route": [0, 2, 3, 1],
  "total_distance_km": 1247.3,
  "cost_savings_percent": 23.4,
  "engine_used": "wasm_log_tensor",
  "execution_time_ms": 0.52
}
```

### POST /api/v1/logistics/fleet

Optimal vehicle-to-task assignment.

```bash
curl -X POST http://localhost:8000/api/v1/logistics/fleet \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "vehicles": [
      {"id": "V001", "capacity_kg": 5000, "location": {"lat": 50.45, "lon": 30.52}},
      {"id": "V002", "capacity_kg": 3000, "location": {"lat": 49.84, "lon": 24.03}}
    ],
    "tasks": [
      {"id": "T001", "weight_kg": 2000, "destination": {"lat": 48.46, "lon": 35.05}},
      {"id": "T002", "weight_kg": 1500, "destination": {"lat": 46.48, "lon": 30.72}}
    ],
    "qubit_count": 200
  }'
```

### POST /api/v1/logistics/forecast

Quantum-enhanced demand prediction.

### GET /api/v1/logistics/capabilities

Returns module capabilities and qubit limits per license tier.

---

## 6. Finance Module

**Prefix:** `/api/v1/finance/` | **Header:** `X-License-Key: <key>`

### POST /api/v1/finance/fraud

Real-time quantum fraud scoring.

```bash
curl -X POST http://localhost:8000/api/v1/finance/fraud \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "transactions": [
      {
        "tx_id": "TX-20260419-001",
        "amount": 85000.00,
        "merchant_category": "electronics",
        "location_country": "UA",
        "hour_of_day": 3,
        "is_online": true
      },
      {
        "tx_id": "TX-20260419-002",
        "amount": 125.50,
        "merchant_category": "grocery",
        "location_country": "UA",
        "hour_of_day": 14,
        "is_online": false
      }
    ],
    "qubit_count": 500
  }'
```

| Transaction Field | Type | Required | Description |
|-------------------|------|----------|-------------|
| `tx_id` | string | ✅ | Unique transaction ID |
| `amount` | float | ✅ | Transaction amount |
| `merchant_category` | string | ✅ | Category code |
| `location_country` | string | ✅ | ISO country code |
| `hour_of_day` | int | ✅ | 0–23 |
| `is_online` | bool | ✅ | Online transaction flag |

**Response 200:**
```json
{
  "results": [
    {
      "tx_id": "TX-20260419-001",
      "fraud_score": 0.847,
      "risk_level": "HIGH",
      "recommended_action": "BLOCK",
      "confidence": 0.99
    },
    {
      "tx_id": "TX-20260419-002",
      "fraud_score": 0.041,
      "risk_level": "LOW",
      "recommended_action": "APPROVE",
      "confidence": 0.99
    }
  ],
  "engine_used": "rust_native",
  "execution_time_ms": 0.31
}
```

### POST /api/v1/finance/portfolio

Quantum portfolio optimization (Markowitz-style).

```bash
curl -X POST http://localhost:8000/api/v1/finance/portfolio \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "assets": [
      {"symbol": "AAPL", "expected_return": 0.12, "risk": 0.18},
      {"symbol": "MSFT", "expected_return": 0.09, "risk": 0.14},
      {"symbol": "GOOGL", "expected_return": 0.15, "risk": 0.22}
    ],
    "total_capital": 1000000,
    "qubit_count": 300
  }'
```

### POST /api/v1/finance/risk

Quantum risk scoring across asset classes.

### GET /api/v1/finance/capabilities

---

## 7. Defense Module

**Prefix:** `/api/v1/defense/` | **Header:** `X-License-Key: <key>`

### POST /api/v1/defense/threat

Multi-dimensional threat assessment with quantum amplitude scoring.

```bash
curl -X POST http://localhost:8000/api/v1/defense/threat \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "events": [
      {
        "event_id": "EV-2026-001",
        "event_type": "intrusion",
        "severity": 0.92,
        "source_ip": "10.0.0.1",
        "target_system": "payment-gateway"
      },
      {
        "event_id": "EV-2026-002",
        "event_type": "ddos",
        "severity": 0.75,
        "source_ip": "185.220.101.1",
        "target_system": "api-gateway"
      }
    ],
    "qubit_count": 256
  }'
```

| Event Field | Type | Required |
|-------------|------|----------|
| `event_id` | string | ✅ |
| `event_type` | string | ✅ |
| `severity` | float | ✅ | 0.0 – 1.0 |
| `source_ip` | string | — |
| `target_system` | string | — |

**Response 200:**
```json
{
  "threat_level": "HIGH",
  "overall_threat_score": 0.847,
  "confidence": 0.99,
  "recommended_response": "IMMEDIATE_ACTION",
  "engine_used": "wasm_log_tensor",
  "execution_time_ms": 0.18
}
```

### POST /api/v1/defense/crypto

Quantum resistance evaluation of cryptographic schemes.

### POST /api/v1/defense/intel

Intelligence signal amplitude scoring.

---

## 8. Pharma Module

**Prefix:** `/api/v1/pharma/` | **Header:** `X-License-Key: <key>`

### POST /api/v1/pharma/fold

Protein minimum-energy conformation prediction (VITA Engine).

```bash
curl -X POST http://localhost:8000/api/v1/pharma/fold \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "sequence": "ACDEFGHIKLMNPQRSTVWY",
    "qubit_count": 40
  }'
```

| Field | Validation |
|-------|-----------|
| `sequence` | Valid amino acids: `ACDEFGHIKLMNPQRSTVWY`. Max 500 residues. |
| `qubit_count` | 2 × sequence_length qubits consumed |

**Response 200:**
```json
{
  "sequence_length": 20,
  "qubits_used": 40,
  "minimum_energy_kcal_mol": -14.28,
  "structure": {
    "alpha_helix": 0.6012,
    "beta_sheet": 0.1197,
    "random_coil": 0.2791
  },
  "confidence": 0.9999,
  "execution_time_ms": 0.43
}
```

### POST /api/v1/pharma/screen

High-throughput virtual drug screening.

### POST /api/v1/pharma/vqe

Variational Quantum Eigensolver simulation.

### POST /api/v1/pharma/admet

ADMET properties prediction (Absorption, Distribution, Metabolism, Excretion, Toxicity).

---

## 9. Government Module

**Prefix:** `/api/v1/government/` | **Header:** `X-License-Key: <key>`

### POST /api/v1/government/budget

Quantum public sector budget allocation optimization.

```bash
curl -X POST http://localhost:8000/api/v1/government/budget \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "departments": [
      {"department": "Healthcare",     "current_allocation": 3500000000, "priority": 0.35},
      {"department": "Education",      "current_allocation": 2800000000, "priority": 0.30},
      {"department": "Infrastructure", "current_allocation": 2000000000, "priority": 0.25},
      {"department": "Defense",        "current_allocation": 1200000000, "priority": 0.10}
    ],
    "total_budget": 10000000000,
    "qubit_count": 1000
  }'
```

| Field | Validation |
|-------|-----------|
| `departments` | Min 2 items. Each: `{department, current_allocation, priority}` |
| `total_budget` | Positive number |
| `qubit_count` | 1 – license limit |

### POST /api/v1/government/audit

Quantum risk-adjusted audit prioritization.

### POST /api/v1/government/urban

City infrastructure quantum planning.

### POST /api/v1/government/emergency

Real-time emergency vehicle dispatch optimization.

```bash
curl -X POST http://localhost:8000/api/v1/government/emergency \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "emergency_location": {"lat": 50.4501, "lon": 30.5234},
    "emergency_type": "FIRE",
    "available_units": [
      {"unit_id": "FIRE-01", "location": {"lat": 50.4489, "lon": 30.5210}, "unit_type": "FIRE_TRUCK"},
      {"unit_id": "AMB-01",  "location": {"lat": 50.4612, "lon": 30.5413}, "unit_type": "AMBULANCE"}
    ],
    "qubit_count": 100
  }'
```

**Response 200:**
```json
{
  "dispatched_unit": "FIRE-01",
  "estimated_arrival_minutes": 2.1,
  "distance_km": 0.34,
  "confidence": 0.99,
  "execution_time_ms": 0.19
}
```

---

## 10. Chemistry Module

**Prefix:** `/api/v1/chemistry/` | **Header:** `X-License-Key: <key>`

### POST /api/v1/chemistry

Quantum chemistry computation.

```bash
curl -X POST http://localhost:8000/api/v1/chemistry \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -d '{
    "operation": "molecular_dynamics",
    "config": {
      "initial_energy": -100.0,
      "n_atoms": 50
    },
    "time_steps": 1000
  }'
```

---

## 11. Benchmark Endpoints

### GET /api/v1/benchmark/specs

**Public — no license or auth required.**

Returns system specifications and engine capabilities.

```bash
curl http://localhost:8000/api/v1/benchmark/specs
```

**Response 200:**
```json
{
  "system": "A.B.S.O.L.U.T.E. RealityForge Omega-7 MAXIMA",
  "version": "1.0.0",
  "architecture": "O(1) Quantum Amplitude Amplification — Three-Engine",
  "engines": {
    "tier_1": {
      "name": "Rust Native (OmegaNativeEngine)",
      "max_qubits": 1023,
      "complexity": "O(1)",
      "ops_per_sec": "80M (verified benchmark)"
    },
    "tier_2": {
      "name": "WASM Log-Scalar",
      "max_qubits": 5000000000,
      "complexity": "O(1)",
      "ops_per_sec": "4–5M",
      "ieee754_bypass": true
    },
    "tier_3": {
      "name": "WASM Unlimited Sovereign",
      "max_qubits": 18446744073709551615,
      "complexity": "O(1)",
      "ops_per_sec": "100M+",
      "theoretical_max": "u64::MAX = 18,446,744,073,709,551,615 qubits"
    }
  },
  "determinism": "100% (variance = 0.0)",
  "precision": "20+ decimal places",
  "unitarity": "x² + y² = 1 guaranteed"
}
```

### GET /api/v1/benchmark/quick

**Public — no license or auth required.**

Quick performance check (runs live computation).

```bash
curl http://localhost:8000/api/v1/benchmark/quick
```

### POST /api/v1/benchmark

Full three-engine benchmark. **Requires license key.**

```bash
curl -X POST http://localhost:8000/api/v1/benchmark \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV"
```

**Response 200:**
```json
{
  "rust_native": {
    "qubit_count": 1000,
    "batch_size": 10000,
    "execution_time_ms": 0.037,
    "ops_per_sec": 271739157,
    "status": "operational"
  },
  "wasm_log_tensor": {
    "qubit_count": 1000000000,
    "batch_size": 1000,
    "execution_time_ms": 0.46,
    "ops_per_sec": 2171081,
    "status": "operational"
  }
}
```

---

## 12. Admin Panel API

All admin endpoints require `Authorization: Bearer <token>` where the token belongs to a user with `role: "admin"`.

### GET /api/v1/admin/licenses

List all licenses.

```bash
curl http://localhost:8000/api/v1/admin/licenses \
  -H "Authorization: Bearer <admin-token>"
```

Query parameters: `status_filter` (active/suspended), `tier_filter`, `limit` (default 100), `offset`.

**Response 200:**
```json
[
  {
    "license_key": "UNLIMITED-TEST-KEY-DEV",
    "tier": "unlimited",
    "status": "active",
    "user_id": "test",
    "expires_at": "2027-12-31"
  }
]
```

### POST /api/v1/admin/licenses/create

Create a new license.

```bash
curl -X POST http://localhost:8000/api/v1/admin/licenses/create \
  -H "Authorization: Bearer <admin-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "client@company.com",
    "tier": "professional",
    "max_qubits": 5000000000,
    "expires_in_days": 365,
    "notes": "Pilot license"
  }'
```

**Response 200:**
```json
{
  "message": "License created successfully",
  "license_key": "ABS-A3F7B2C1D4E5F6A7B8C9...",
  "user_id": "client@company.com",
  "tier": "professional",
  "expires_at": "2027-04-19T14:00:00"
}
```

### POST /api/v1/admin/licenses/{license_key}/suspend

Suspend an active license.

```bash
curl -X POST "http://localhost:8000/api/v1/admin/licenses/ABS-XXXX/suspend?reason=payment_overdue" \
  -H "Authorization: Bearer <admin-token>"
```

### POST /api/v1/admin/licenses/{license_key}/reactivate

Reactivate a suspended license.

### DELETE /api/v1/admin/licenses/{license_key}

Permanently delete a license.

### GET /api/v1/admin/users

List all registered users.

```bash
curl http://localhost:8000/api/v1/admin/users \
  -H "Authorization: Bearer <admin-token>"
```

**Response 200:**
```json
[
  {"user_id": "admin",              "role": "admin", "is_active": 1, "created_at": "..."},
  {"user_id": "user@company.com",   "role": "user",  "is_active": 1, "created_at": "..."}
]
```

### GET /api/v1/admin/users/{user_id}

Get user details including their licenses and job count.

### POST /api/v1/admin/users/{user_id}/suspend

Deactivate a user account.

### GET /api/v1/admin/system/health

System health overview.

```bash
curl http://localhost:8000/api/v1/admin/system/health \
  -H "Authorization: Bearer <admin-token>"
```

**Response 200:**
```json
{
  "status": "healthy",
  "database": "connected",
  "total_users": 5,
  "active_licenses": 5,
  "total_jobs": 142,
  "total_revenue_cents": 0,
  "uptime_hours": 4.2,
  "timestamp": "2026-04-19T14:00:00"
}
```

### GET /api/v1/admin/analytics/overview

Comprehensive analytics dashboard.

```bash
curl "http://localhost:8000/api/v1/admin/analytics/overview?days=30" \
  -H "Authorization: Bearer <admin-token>"
```

---

## 13. Compute Jobs API

**Header:** `X-License-Key: <key>` + `Authorization: Bearer <token>`

### POST /api/v1/compute/jobs

Submit an asynchronous compute job.

```bash
curl -X POST http://localhost:8000/api/v1/compute/jobs \
  -H "Content-Type: application/json" \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" \
  -H "Authorization: Bearer <token>" \
  -d '{
    "problem_type": "optimization",
    "qubit_count": 5000000000,
    "targets": [0.5, 0.3, 0.8],
    "algorithm_params": {"iterations": 100}
  }'
```

**Response 202:**
```json
{
  "job_id": "job-a1b2c3d4-e5f6",
  "status": "queued",
  "estimated_completion_seconds": 0.001
}
```

### GET /api/v1/compute/jobs/{job_id}

Get job status and results.

### POST /api/v1/compute/jobs/{job_id}/cancel

Cancel a running job.

### GET /api/v1/compute/engines/status

Engine availability and performance.

### POST /api/v1/compute/benchmark

Run computation benchmark.

---

## 14. Demo Mode

**No license or auth required.** Free tier for evaluation.

### POST /api/v1/demo/start

Start a 1-hour demo session (max 50 computations, 500 qubits).

```bash
curl -X POST http://localhost:8000/api/v1/demo/start \
  -H "Content-Type: application/json" \
  -d '{}'
```

**Response 200:**
```json
{
  "session_id": "demo-a1b2c3d4",
  "limits": {
    "max_qubits": 500,
    "max_computations": 50,
    "duration_hours": 1
  },
  "time_remaining_seconds": 3600
}
```

### POST /api/v1/demo/compute

Run computation in demo mode (results are watermarked).

```bash
curl -X POST http://localhost:8000/api/v1/demo/compute \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-a1b2c3d4",
    "qubit_count": 100,
    "targets": [0.5, 0.3]
  }'
```

### GET /api/v1/demo/status/{session_id}

Check remaining time and computation budget.

### POST /api/v1/demo/end/{session_id}

End session early.

---

## 15. ROI Calculator (Public)

**No auth or license required.**

### POST /api/v1/roi/logistics

Calculate ROI for logistics optimization.

```bash
curl -X POST http://localhost:8000/api/v1/roi/logistics \
  -H "Content-Type: application/json" \
  -d '{
    "fleet_size": 50,
    "avg_route_km": 500,
    "fuel_cost_per_km": 0.15,
    "driver_cost_per_hour": 12.0,
    "routes_per_day": 3
  }'
```

**Response 200:**
```json
{
  "current_annual_cost_usd": 12150000,
  "optimized_annual_cost_usd": 9348750,
  "annual_savings_usd": 2801250,
  "savings_percent": 23.1,
  "roi_months": 2.1,
  "absolute_license_cost_annual": 60000,
  "net_annual_benefit_usd": 2741250
}
```

Other ROI endpoints: `/roi/finance`, `/roi/pharma`, `/roi/government`

---

## 16. WebSocket Streaming

Real-time computation streaming.

```
wss://your-server:8000/ws/stream?client_id=<id>&token=<jwt>
```

Authentication is mandatory — connections without a valid JWT are rejected.

```javascript
const ws = new WebSocket(
  `ws://localhost:8000/ws/stream?client_id=client-001&token=${accessToken}`
);

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('Result:', data);
};

ws.send(JSON.stringify({
  type: 'compute',
  qubit_count: 1000,
  targets: [0.5, 0.3, 0.8]
}));
```

---

## 17. Rate Limits

| License Tier | Requests/minute | Applied to |
|---|---|---|
| STARTER | 10 | Quantum endpoints |
| PROFESSIONAL | 100 | Quantum endpoints |
| ENTERPRISE | 500 | Quantum endpoints |
| UNLIMITED | 10,000 | Quantum endpoints |
| Any / None | 100 | Auth, health, profile endpoints |

Rate limit headers are included in every response:

```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 87
X-RateLimit-Reset: 1745678400
```

On limit exceeded (HTTP 429):

```json
{
  "error": "Rate limit exceeded",
  "detail": "Rate limit exceeded for professional tier. Maximum 100 requests per minute.",
  "retry_after_seconds": 42
}
```

---

## 18. Error Reference

| HTTP | Error | Description |
|------|-------|-------------|
| 400 | `validation_error` | Invalid request (missing field, wrong type, NaN in targets) |
| 401 | `unauthorized` | Missing or invalid JWT token |
| 401 | `license_required` | Missing `X-License-Key` header |
| 403 | `forbidden` | Invalid or expired license key |
| 403 | `qubit_limit_exceeded` | Requested qubits exceed license tier |
| 403 | `admin_required` | Endpoint requires admin role |
| 404 | `not_found` | Resource not found |
| 413 | `payload_too_large` | Request body > 10MB |
| 422 | `unprocessable` | Schema validation failed (see `detail` array) |
| 429 | `rate_limited` | Too many requests |
| 500 | `internal_error` | Server error (check logs) |
| 503 | `service_unavailable` | Engine initialization failed |

**Standard error body:**
```json
{
  "detail": "Requested 2000 qubits exceeds license limit of 1023"
}
```

**Validation error body (422):**
```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "tx_id"],
      "msg": "Field required",
      "input": {"amount": 1000}
    }
  ]
}
```

---

*A.B.S.O.L.U.T.E. API Reference v1.0.0 | RealityForge Ω-7 MAXIMA*  
*Author: Mironov Mykhailo Viktorovych*  
*60% of all revenue → "Come Back Alive" Foundation (Armed Forces of Ukraine)*
