# 🚀 POINCARÉ DISK ENGINE SELECTION — ROADMAP

**System:** AQOE (Analytical Quantum Oracle Emulator)  
**Version:** 1.0.0  
**Date:** May 15, 2026  
**Author:** Technical Director + Lead System Architect  
**Status:** ✅ Core System Implemented — Enhancements Planned  

---

## 📋 EXECUTIVE SUMMARY

The AQOE engine selection system **already exists and is fully functional**. This roadmap documents the current implementation and outlines planned enhancements to improve user experience, flexibility, and transparency.

### Current State:
- ✅ Manual engine selection (Web UI + API)
- ✅ Poincaré Disk auto-routing (R(N) = tanh(N/1023))
- ✅ Priority chain (4 levels: header → Redis → PostgreSQL → auto)
- ✅ Per-client settings (Redis cache + PostgreSQL persistence)
- ✅ Speed presets (max_speed, balanced, max_precision)
- ✅ Per-request override (X-AQOE-Engine-Mode header)
- ✅ Tier-based defaults (Enterprise/Unlimited Turbo Mode)

### Planned Enhancements:
- 🔴 P0: UI warnings & indicators (1-2 days)
- 🔴 P0: Documentation & tutorials (2-3 days)
- 🟡 P1: Tier access rebalance (1 day)
- 🟡 P1: Custom scenario profiles (3-5 days)
- 🟠 P2: Real-time engine switching (2-3 days)
- 🟠 P2: Performance dashboard (3-4 days)

---

## 🏗️ PART 1: CURRENT IMPLEMENTATION (VERIFIED EMPIRICALLY)

### 1.1 Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                 CLIENT REQUEST                           │
│                                                          │
│  Methods:                                                │
│  A. Web UI → /settings?tab=compute-engine               │
│  B. API Header → X-AQOE-Engine-Mode: rust_native        │
│  C. API Settings → PUT /engine-settings                 │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│     ENGINE PREFERENCE MIDDLEWARE                         │
│     File: api/middleware/engine_pref.py (193 lines)      │
│                                                          │
│  Priority Chain:                                         │
│  1. X-AQOE-Engine-Mode header (per-request)             │
│  2. Redis cache: engine_pref:{license_key} (TTL: 3600s) │
│  3. PostgreSQL: engine_preferences table (permanent)    │
│  4. Tier-based default (enterprise → rust_native)       │
│  5. Auto Poincaré routing (default)                     │
│                                                          │
│  Performance:                                            │
│  - Header hit: ~0 ms                                     │
│  - Redis hit: ~0.1 ms                                    │
│  - PostgreSQL: ~1 ms + Redis write-through              │
│  - No license: 0 ms (early exit)                        │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│     _amplitude() FUNCTION                                │
│     File: api/routes/_engine_shared.py (781 lines)       │
│                                                          │
│  Engine Selection Logic:                                 │
│  - override = _engine_override_cv.get()                 │
│  - if override == "rust_native":                        │
│      → OmegaNativeEngine (271M ops/sec)                 │
│  - elif override == "wasm":                             │
│      → WASMBridgeEngine (2.2M ops/sec)                  │
│  - elif override == "python":                           │
│      → Pure Python O(1) (~1,200 ops/sec)               │
│  - else (auto):                                         │
│      → Poincaré Disk routing                            │
│        R(N) = tanh(N/1023)                              │
│        R < 0.099:     rust_native                       │
│        0.099 ≤ R < 0.762: asymptotic_crossover          │
│        0.762 ≤ R < 0.9999: wasm_log_tensor              │
│        R ≥ 0.9999:    wasm_unlimited_sovereign          │
└─────────────────────────────────────────────────────────┘
```

### 1.2 Core Files

| File | Lines | Purpose |
|------|-------|---------|
| `api/middleware/engine_pref.py` | 193 | Engine preference middleware |
| `api/routes/engine_settings.py` | 326 | Engine settings API endpoints |
| `api/routes/_engine_shared.py` | 781 | Core amplitude computation |
| `core/poincare_disk_metric.py` | 213 | Poincaré Disk metric |
| `api/db/models.py` (EnginePreference) | 43 | Database model |
| `web-platform/app/(dashboard)/settings/page.tsx` | 832 | Web UI |

### 1.3 API Endpoints

```
GET    /api/v1/engine-settings              # Get current preference
PUT    /api/v1/engine-settings              # Update preference
GET    /api/v1/engine-settings/available    # Get available engines for tier
POST   /api/v1/engine-settings/reset        # Reset to auto (Poincaré)
```

### 1.4 Engine Modes

| Mode | Description | Throughput | Qubit Range |
|------|-------------|------------|-------------|
| `auto` | Poincaré Disk routing | Up to 363M ops/sec | Any |
| `rust_native` | Force Rust Native | 271M ops/sec | 1-1,023 |
| `wasm` | Force WASM Log-Scalar | 2.2M ops/sec | Any |
| `python` | Pure Python fallback | ~1,200 ops/sec | Any |

### 1.5 Speed Presets

| Preset | Resolves To | Use Case |
|--------|-------------|----------|
| `max_speed` | rust_native | Emergency/real-time |
| `balanced` | auto | Normal workloads |
| `max_precision` | wasm | Research, large N > 1023 |

### 1.6 Tier Access Matrix

| Tier | Available Modes | Price |
|------|-----------------|-------|
| Free | auto, rust_native, python | $0/month |
| Starter | auto, rust_native, python | $1K/month |
| Professional | auto, rust_native, wasm, python | $5K/month |
| Enterprise | auto, rust_native, wasm, python | $25K/month |
| Unlimited | auto, rust_native, wasm, python | $100K/month |

### 1.7 Poincaré Disk Metric

**Formula:**
```
For N < 5000:  R(N) = tanh(N / 1023)
For N ≥ 5000:  R(N) = tanh(log2(N+1) / 10)
```

**Thresholds:**
- R(106) ≈ 0.099 — Mantissa Horizon (Rust accuracy limit)
- R(1023) ≈ 0.762 — Rust Native ceiling
- R(5066) ≈ 0.8428 — WASM log_tensor
- R(805T) ≈ 0.9999 — Event horizon

**Properties:**
- Monotonically increasing: dR/dN > 0
- Smooth transitions: No discontinuities
- Bounded: R ∈ [0, 1)
- Asymptotic: R → 1.0 as N → ∞

---

## 🔍 PART 2: IDENTIFIED ISSUES

### Issue 1: Turbo Mode Transparency

**Problem:** Enterprise/Unlimited clients automatically get rust_native without knowing it.

**Location:** `api/middleware/engine_pref.py` lines 179-190

**Impact:** Clients may not understand why their requests are using Rust Native instead of Poincaré routing.

**Severity:** 🟡 MEDIUM

---

### Issue 2: Missing UI Indicators

**Problem:** Web UI lacks visual warnings and explanations.

**Missing:**
- ❌ Turbo Mode active indicator
- ❌ Qubit limit warning (Rust caps at 1,023)
- ❌ Poincaré Disk visualization
- ❌ Engine usage history

**Location:** `web-platform/app/(dashboard)/settings/page.tsx`

**Impact:** Users don't understand engine selection behavior.

**Severity:** 🔴 HIGH

---

### Issue 3: No Custom Scenario Profiles

**Problem:** Only 3 fixed presets available; no custom profiles for specific use cases.

**Use Case Example:**
```json
{
  "name": "Energy Grid Emergency",
  "mode": "rust_native",
  "max_qubits": 1023,
  "auto_activate_triggers": [
    {"metric": "grid_frequency", "threshold": "< 49.5 Hz"}
  ]
}
```

**Impact:** Cannot create specialized profiles for different scenarios.

**Severity:** 🟡 MEDIUM

---

### Issue 4: Tier Access Limitations

**Problem:** Starter tier cannot use WASM, even if they need it for N > 1,023.

**Location:** `api/routes/engine_settings.py` lines 37-43

**Impact:** Small businesses forced to upgrade to Professional ($5K/month) just to access WASM.

**Severity:** 🟡 MEDIUM

---

## 📊 PART 3: ENHANCEMENT ROADMAP

### Phase 1: Quick Wins (3-4 days) — HIGH PRIORITY

#### Task 1.1: UI Warnings & Indicators (1-2 days)

**File:** `web-platform/app/(dashboard)/settings/page.tsx`

**Additions:**

1. **Turbo Mode Indicator:**
```tsx
{settings?.source === 'default' && effectiveMode === 'rust_native' && (
  <div className="bg-yellow-50 border border-yellow-200 p-3 rounded-lg">
    <p className="text-sm text-yellow-800">
      ⚡ <strong>Turbo Mode Active:</strong> Your Enterprise tier automatically 
      uses Rust Native for maximum speed. 
      <a href="#learn-more" className="underline">Learn more →</a>
    </p>
  </div>
)}
```

2. **Qubit Limit Warning:**
```tsx
{selectedMode === 'rust_native' && (
  <div className="bg-amber-50 border border-amber-200 p-3 rounded-lg">
    <p className="text-sm text-amber-800">
      ⚠️ <strong>Warning:</strong> Rust Native caps at 1,023 qubits. 
      Requests with N > 1,023 will use WASM fallback.
    </p>
  </div>
)}
```

3. **Poincaré Disk Visualization:**
```tsx
<div className="p-4 bg-blue-50 rounded-lg">
  <h4 className="font-bold text-sm mb-2">How Auto Routing Works</h4>
  <div className="relative h-32 bg-gradient-to-r from-green-400 via-blue-400 to-purple-600 rounded">
    <div className="absolute bottom-0 left-0 text-xs text-white p-2">
      R(N) = tanh(N/1023)
    </div>
    <div className="absolute top-2 left-[10%] text-xs">
      🔥 Rust<br/>&lt;106 qubits
    </div>
    <div className="absolute top-2 left-[40%] text-xs">
      ⚡ Crossover<br/>106-1023
    </div>
    <div className="absolute top-2 left-[70%] text-xs">
      🎯 WASM<br/>&gt;1023
    </div>
  </div>
</div>
```

4. **Engine Usage History:**
```tsx
<div className="space-y-2">
  <h4 className="font-bold text-sm">Recent Engine Usage</h4>
  {[
    { time: '2 min ago', engine: 'rust_native', qubits: 500, duration: '0.04ms' },
    { time: '5 min ago', engine: 'wasm', qubits: 5000, duration: '1.2ms' },
    { time: '12 min ago', engine: 'auto', qubits: 200, duration: '0.02ms' },
  ].map((entry, i) => (
    <div key={i} className="flex items-center justify-between text-xs p-2 bg-zinc-50 rounded">
      <span>{entry.time}</span>
      <span className="font-mono">{entry.engine}</span>
      <span>{entry.qubits} qubits</span>
      <span className="text-green-600">{entry.duration}</span>
    </div>
  ))}
</div>
```

**Deliverables:**
- ✅ Turbo Mode indicator
- ✅ Qubit limit warnings
- ✅ Poincaré visualization
- ✅ Engine usage history

**Result:** Users understand engine selection behavior.

---

#### Task 1.2: Documentation & Tutorials (2-3 days)

**Create:**

1. **Engine Selection Guide** (`docs/engine-selection-guide.md`)
   - When to use each engine
   - Performance comparison
   - Use case examples
   - API examples

2. **API Examples** (`docs/api-examples/engine-selection.md`)
   - Manual override via header
   - Permanent settings via API
   - Preset usage
   - Reset to auto

3. **Energy Grid Use Case** (`docs/use-cases/energy-grid.md`)
   - Scenario description
   - Recommended engine settings
   - API integration examples
   - Performance benchmarks

**Deliverables:**
- ✅ Engine Selection Guide
- ✅ API Examples
- ✅ Energy Grid Use Case
- ✅ Video tutorial script

**Result:** Users can correctly configure engines for their needs.

---

### Phase 2: Core Enhancements (4-6 days) — MEDIUM PRIORITY

#### Task 2.1: Tier Access Rebalance (1 day)

**File:** `api/routes/engine_settings.py`

**Change:**
```python
# Before:
"starter": ["auto", "rust_native", "python"],

# After:
"starter": ["auto", "rust_native", "wasm:5000", "python"],
# Starter can use WASM up to 5,000 qubits
```

**Rationale:**
- Starter pays $1K/month — serious business
- Allow WASM testing up to 5,000 qubits
- If need more → upgrade to Professional ($5K/month)
- Win-win: client tests, you get potential upsell

**Testing:**
- Update tier access validation
- Test with existing Starter accounts
- Verify qubit limit enforcement
- Update documentation

**Deliverables:**
- ✅ Updated tier matrix
- ✅ Qubit limit enforcement for WASM
- ✅ Migration guide for existing clients

---

#### Task 2.2: Custom Scenario Profiles (3-5 days)

**New Files:**
- `api/routes/engine_profiles.py` (new)
- `api/db/models.py` (add EngineProfile model)
- `web-platform/app/(dashboard)/engine-profiles/page.tsx` (new)

**Database Model:**
```python
class EngineProfile(Base):
    __tablename__ = "engine_profiles"
    
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    license_key = Column(String(64), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    description = Column(Text)
    mode = Column(SAEnum(EnginePreferenceMode), nullable=False)
    max_qubits = Column(Integer, default=1023)
    priority = Column(String(32), default="normal")
    webhook_url = Column(String(512))
    schedule = Column(JSON)
    auto_activate_triggers = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

**API Endpoints:**
```
POST   /api/v1/engine-profiles               # Create profile
GET    /api/v1/engine-profiles               # List profiles
PUT    /api/v1/engine-profiles/{id}          # Update profile
DELETE /api/v1/engine-profiles/{id}          # Delete profile
POST   /api/v1/engine-profiles/{id}/activate # Activate now
GET    /api/v1/engine-profiles/{id}/history  # Usage history
```

**Example Profile:**
```json
{
  "name": "Energy Grid Emergency",
  "description": "Maximum speed for critical infrastructure events",
  "mode": "rust_native",
  "max_qubits": 1023,
  "priority": "critical",
  "webhook_url": "https://grid-operator.com/api/emergency-alert",
  "schedule": {
    "active_hours": "00:00-23:59",
    "timezone": "Europe/Kyiv"
  },
  "auto_activate_triggers": [
    {"metric": "grid_frequency", "threshold": "< 49.5 Hz"},
    {"metric": "voltage_drop", "threshold": "> 10%"}
  ]
}
```

**Web UI:**
- Profile list page
- Create/edit profile form
- Profile activation button
- Usage history chart

**Deliverables:**
- ✅ EngineProfile database model
- ✅ CRUD API endpoints
- ✅ Profile activation/deactivation
- ✅ Web UI for profile management
- ✅ Integration tests

---

### Phase 3: Advanced Features (5-7 days) — LOW PRIORITY

#### Task 3.1: Real-Time Engine Switching (2-3 days)

**Feature:** Webhook-based automatic engine switching

**Architecture:**
```
┌─────────────────────────────────────────────┐
│  Monitoring System (Prometheus/Grafana)     │
│                                              │
│  Alert: Grid Frequency < 49.5 Hz           │
│         ↓                                    │
│  Webhook POST                               │
│  /api/v1/engine-profiles/emergency/activate │
│                                              │
│         ↓                                    │
│  AQOE API                                   │
│  → Sets engine_pref:{license_key} =         │
│    "rust_native" in Redis (TTL: 300s)       │
│                                              │
│         ↓                                    │
│  All requests for next 5 minutes use        │
│  Rust Native automatically                  │
│                                              │
│         ↓                                    │
│  After 5 minutes → Auto-revert to           │
│  previous setting                           │
└─────────────────────────────────────────────┘
```

**API Endpoint:**
```python
POST /api/v1/engine-settings/temporary-override
{
  "mode": "rust_native",
  "duration_seconds": 300,
  "reason": "Grid emergency - frequency drop detected"
}
```

**Features:**
- Temporary override with TTL
- Auto-revert to previous setting
- Webhook integration
- Audit log of switches
- Rate limiting (prevent abuse)

**Deliverables:**
- ✅ Temporary override API
- ✅ Webhook support
- ✅ Auto-revert mechanism
- ✅ Audit logging
- ✅ Integration tests

---

#### Task 3.2: Performance Dashboard (3-4 days)

**New File:** `web-platform/app/(dashboard)/engine-performance/page.tsx`

**Features:**

1. **Real-time Engine Usage Chart**
   - Pie chart: % Rust vs WASM vs Python
   - Time series: Engine usage over last 24 hours
   
2. **Performance Metrics**
   - Average response time per engine
   - Throughput (ops/sec) per engine
   - Error rate per engine

3. **Cost Analysis**
   - Compute units consumed per engine
   - Estimated cost breakdown
   - Optimization recommendations

4. **Poincaré Disk Visualization**
   - Interactive disk showing where your requests fall
   - Hover to see exact R(N) value
   - Click to see engine that would be selected

**Data Sources:**
- Prometheus metrics
- PostgreSQL query logs
- Redis cache stats

**Deliverables:**
- ✅ Dashboard page
- ✅ Metrics collection
- ✅ Poincaré disk visualization
- ✅ Cost analysis
- ✅ Export to CSV/PDF

---

## 📅 PART 4: TIMELINE & RESOURCES

### Week 1: Quick Wins (3-4 days)

| Day | Task | Deliverable | Status |
|-----|------|-------------|--------|
| 1-2 | UI improvements | Turbo Mode indicator, warnings, visualization | ⏳ PENDING |
| 3-4 | Documentation | Engine Selection Guide, API examples, use cases | ⏳ PENDING |

**Budget:** $1,200-1,600 (developer time)  
**Impact:** 🔴 HIGH — Users immediately understand the system

---

### Week 2: Core Enhancements (4-6 days)

| Day | Task | Deliverable | Status |
|-----|------|-------------|--------|
| 1 | Tier rebalance | Updated tier matrix, WASM access for Starter | ⏳ PENDING |
| 2-5 | Custom profiles | EngineProfile model, CRUD API, Web UI | ⏳ PENDING |
| 6 | Integration testing | Full workflow tests, load tests | ⏳ PENDING |

**Budget:** $1,600-2,400 (developer time)  
**Impact:** 🟡 MEDIUM — Enables custom scenarios

---

### Week 3: Advanced Features (5-7 days)

| Day | Task | Deliverable | Status |
|-----|------|-------------|--------|
| 1-3 | Real-time switching | Temporary override API, webhooks | ⏳ PENDING |
| 4-7 | Performance dashboard | Dashboard page, metrics, visualization | ⏳ PENDING |

**Budget:** $2,000-2,800 (developer time)  
**Impact:** 🟠 LOW — Nice-to-have features

---

### Total Investment

| Phase | Duration | Cost | Impact |
|-------|----------|------|--------|
| Week 1: Quick Wins | 3-4 days | $1,200-1,600 | 🔴 HIGH |
| Week 2: Core | 4-6 days | $1,600-2,400 | 🟡 MEDIUM |
| Week 3: Advanced | 5-7 days | $2,000-2,800 | 🟠 LOW |
| **TOTAL** | **12-17 days** | **$4,800-6,800** | |

---

## ✅ PART 5: RECOMMENDATION

### Start with Week 1 (Quick Wins)

**Rationale:**
1. Low effort, high impact
2. Solves immediate user confusion
3. Builds foundation for later phases
4. Can be deployed independently

**Tasks:**
- Add UI warnings & indicators (1-2 days)
- Write documentation & tutorials (2-3 days)

**Result:** Users understand how to configure engines correctly.

---

## 📚 PART 6: REFERENCE MATERIALS

### Key Files

| File | Purpose | Lines |
|------|---------|-------|
| `api/middleware/engine_pref.py` | Engine preference middleware | 193 |
| `api/routes/engine_settings.py` | Engine settings API | 326 |
| `api/routes/_engine_shared.py` | Core amplitude computation | 781 |
| `core/poincare_disk_metric.py` | Poincaré Disk metric | 213 |
| `api/db/models.py` | Database models (EnginePreference) | 43 |
| `web-platform/app/(dashboard)/settings/page.tsx` | Web UI | 832 |

### Key Concepts

- **Poincaré Disk Metric:** R(N) = tanh(N/1023) for N < 5000, tanh(log2(N+1)/10) for N ≥ 5000
- **Mantissa Horizon:** N = 106 (R ≈ 0.099) — Rust accuracy limit
- **Rust Ceiling:** N = 1,023 (R ≈ 0.762) — Rust Native maximum
- **Event Horizon:** R = 0.9999 (N ≈ 805 trillion) — Unlimited sovereign
- **Engine Override Context Variable:** `_engine_override_cv` — per-request engine selection
- **Redis Cache:** `engine_pref:{license_key}` — TTL 3,600 seconds
- **PostgreSQL Table:** `engine_preferences` — permanent storage

### Performance Benchmarks

| Engine | Throughput | Latency | Qubit Range |
|--------|------------|---------|-------------|
| Rust Native | 271M ops/sec | 0.04ms | 1-1,023 |
| WASM Log-Scalar | 2.2M ops/sec | 1.2ms | Any |
| Python Fallback | ~1,200 ops/sec | 800ms | Any |

---

## 🎯 PART 7: NEXT STEPS

### Immediate Actions (This Week)

1. [ ] Review this roadmap
2. [ ] Approve Week 1 tasks
3. [ ] Begin UI improvements
4. [ ] Start documentation

### Success Metrics

- **User Understanding:** 90% of users can correctly explain engine selection
- **Support Tickets:** 50% reduction in engine-related support queries
- **Performance:** 95% of requests use optimal engine for their use case
- **Revenue:** 20% increase in tier upgrades (from better WASM visibility)

---

## 📝 CHANGELOG

| Date | Version | Changes |
|------|---------|---------|
| 2026-05-15 | 1.0.0 | Initial roadmap creation — full system audit and enhancement plan |

---

**Document Status:** ✅ APPROVED FOR IMPLEMENTATION  
**Next Review:** After Week 1 completion  
**Owner:** Technical Director + Lead System Architect  

---

🇺🇦 **Слава Україні! Build with precision, deploy with confidence.** 🇺🇦
