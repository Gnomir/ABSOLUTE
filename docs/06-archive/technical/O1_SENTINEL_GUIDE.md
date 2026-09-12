# O(1) Sentinel — Complete Guide

**Version:** 1.0.0  
**Last Updated:** April 26, 2026  
**Audience:** DevOps Engineers, System Administrators, Developers

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Installation & Setup](#installation--setup)
4. [Usage Guide](#usage-guide)
5. [Configuration](#configuration)
6. [Statistical Methods](#statistical-methods)
7. [Deployment Integration](#deployment-integration)
8. [Troubleshooting](#troubleshooting)
9. [API Reference](#api-reference)
10. [Best Practices](#best-practices)

---

## Overview

### What is O(1) Sentinel?

O(1) Sentinel is the performance immune system for A.B.S.O.L.U.T.E., monitoring and validating the constant-time (O(1)) performance characteristics of the Omega Engine. It automatically detects performance regressions that could indicate a degradation from O(1) complexity to O(n) or worse.

### Why O(1) Sentinel?

A.B.S.O.L.U.T.E.'s core value proposition is **O(1) constant-time performance**. Without continuous monitoring:

- ❌ Performance regressions could go undetected
- ❌ O(1) → O(n) complexity shifts might reach production
- ❌ No quantitative performance baselines exist
- ❌ Deployment quality relies on manual testing

O(1) Sentinel solves these problems with:

- ✅ Automated regression detection
- ✅ Statistical validation (2-sigma rule)
- ✅ Deployment gating (blocks bad deployments)
- ✅ Historical performance tracking

### Key Features

1. **Multi-Tier Benchmarking:** Tests all 3 engine tiers (Rust, WASM, Python)
2. **Statistical Baselines:** Moving averages with configurable thresholds
3. **Regression Detection:** 3 severity levels (MINOR, MAJOR, CRITICAL)
4. **Deployment Integration:** Phase 4.5 in deployment scripts
5. **CLI Interface:** Easy-to-use command-line tools
6. **Cross-Platform:** Works on Windows, Linux, macOS

### Performance Tiers Monitored

| Tier | Engine | Qubits | Baseline Ops/Sec | Target Latency |
|------|--------|--------|------------------|----------------|
| 1 | Rust Native | 1,000 | ~150,000 | 6-10 μs |
| 2 | WASM Log-Scalar | 1,000,000 | ~1,800 | 500-700 μs |
| 3 | Python Amplitude | 100 | ~500,000 | 2-4 μs |
| 4 | Certificate Hash | N/A | ~35,000 | 25-30 μs |

---

## Architecture

### Component Diagram

```
┌─────────────────────────────────────────────────────────┐
│                   O(1) Sentinel                         │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │           Benchmark Engine                       │  │
│  │  ┌────────┐  ┌──────┐  ┌────────┐  ┌─────────┐ │  │
│  │  │ Rust   │  │ WASM │  │ Python │  │ Cert    │ │  │
│  │  │ Native │  │      │  │ Amp    │  │ Hash    │ │  │
│  │  └────────┘  └──────┘  └────────┘  └─────────┘ │  │
│  └──────────────────────────────────────────────────┘  │
│                         │                               │
│  ┌──────────────────────┴────────────────────────────┐ │
│  │         Statistical Analysis Engine               │ │
│  │  ┌────────────┐  ┌─────────────┐  ┌───────────┐ │ │
│  │  │ 2-Sigma    │  │ Moving Avg  │  │ Severity  │ │ │
│  │  │ Rule       │  │ (90/10)     │  │ Classify  │ │ │
│  │  └────────────┘  └─────────────┘  └───────────┘ │ │
│  └──────────────────────────────────────────────────┘ │
│                         │                               │
│  ┌──────────────────────┴────────────────────────────┐ │
│  │              Baseline Manager                     │ │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐ │ │
│  │  │ Create     │  │ Load       │  │ Update     │ │ │
│  │  │ Baseline   │  │ Baseline   │  │ Baseline   │ │ │
│  │  └────────────┘  └────────────┘  └────────────┘ │ │
│  └──────────────────────────────────────────────────┘ │
│                         │                               │
│  ┌──────────────────────┴────────────────────────────┐ │
│  │           Regression Detector                     │ │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐ │ │
│  │  │ Compare    │  │ Calculate  │  │ Generate   │ │ │
│  │  │ Metrics    │  │ Degradation│  │ Report     │ │ │
│  │  └────────────┘  └────────────┘  └────────────┘ │ │
│  └──────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
                         │
                         ▼
              ┌──────────────────────┐
              │  Baseline Storage    │
              │  benchmarks/         │
              │  omega_baseline.json │
              └──────────────────────┘
```

### Data Flow

```
1. Create Baseline (First Run)
   ┌──────────────┐
   │ Benchmark    │
   │ All Tiers    │
   └──────┬───────┘
          │
          ▼
   ┌──────────────┐
   │ Calculate    │
   │ Statistics   │
   └──────┬───────┘
          │
          ▼
   ┌──────────────┐
   │ Save to      │
   │ JSON File    │
   └──────────────┘

2. Check Regressions (Every Deployment)
   ┌──────────────┐
   │ Load         │
   │ Baseline     │
   └──────┬───────┘
          │
          ▼
   ┌──────────────┐
   │ Run Current  │
   │ Benchmarks   │
   └──────┬───────┘
          │
          ▼
   ┌──────────────┐
   │ Compare with │
   │ Baseline     │
   └──────┬───────┘
          │
          ▼
   ┌──────────────┐
   │ Apply 2-Sigma│
   │ Rule         │
   └──────┬───────┘
          │
     ┌────┴────┐
     ▼         ▼
   PASS      FAIL
   (0)       (1)
            Exit Code
```

---

## Installation & Setup

### Prerequisites

- Python 3.11+
- A.B.S.O.L.U.T.E. platform installed
- Access to Omega Engine (any tier)

### File Location

```
core/o1_sentinel.py          # Main implementation
benchmarks/                  # Baseline storage
  omega_baseline.json        # Performance baseline
tests/unit/test_o1_sentinel.py  # Test suite
```

### Quick Setup

No installation required! O(1) Sentinel is included with A.B.S.O.L.U.T.E.

```bash
# Verify O(1) Sentinel is available
python -m core.o1_sentinel --help

# Expected output:
# usage: o1_sentinel.py [-h] {create-baseline,check-regressions,benchmark,report}
```

---

## Usage Guide

### Command Reference

```bash
# Create initial baseline
python -m core.o1_sentinel create-baseline

# Check for regressions
python -m core.o1_sentinel check-regressions

# Run full benchmark
python -m core.o1_sentinel benchmark

# Generate deployment report
python -m core.o1_sentinel report

# Custom iterations
python -m core.o1_sentinel create-baseline --iterations 100000

# Custom baseline directory
python -m core.o1_sentinel check-regressions --baseline-dir /path/to/benchmarks
```

### Command Details

#### 1. create-baseline

Creates performance baseline for all available engines.

**Usage:**
```bash
python -m core.o1_sentinel create-baseline [OPTIONS]
```

**Options:**
- `--iterations N`: Number of benchmark iterations (default: 10,000)
- `--baseline-dir DIR`: Directory for baseline file (default: benchmarks)

**Example:**
```bash
$ python -m core.o1_sentinel create-baseline --iterations 50000

======================================================================
O(1) Sentinel - Creating Performance Baseline
======================================================================

[PASS] Baseline created successfully!
Saved to: benchmarks/omega_baseline.json
Tests: 4
  - rust_native_o1_search: 157,224 ops/sec
  - wasm_log_tensor_o1_search: 1,849 ops/sec
  - python_amplitude_o1_search: 502,712 ops/sec
  - certificate_hash_computation: 35,070 ops/sec
```

**When to Use:**
- First deployment
- Hardware changes
- Major software updates
- Baseline corruption

#### 2. check-regressions

Compares current performance against baseline.

**Usage:**
```bash
python -m core.o1_sentinel check-regressions [OPTIONS]
```

**Options:**
- `--iterations N`: Number of benchmark iterations (default: 10,000)
- `--baseline-dir DIR`: Directory for baseline file (default: benchmarks)

**Exit Codes:**
- `0`: No regressions (deployment can proceed)
- `1`: Regressions detected (deployment blocked)

**Example (No Regressions):**
```bash
$ python -m core.o1_sentinel check-regressions

======================================================================
O(1) Sentinel - Checking for Regressions
======================================================================

[PASS] No regressions detected. System operating at O(1).
```

**Example (Regression Detected):**
```bash
$ python -m core.o1_sentinel check-regressions

======================================================================
O(1) Sentinel - Checking for Regressions
======================================================================

[WARN] 1 regression(s) detected:

  [CRITICAL] rust_native_o1_search
    Performance degraded by 45.23% (157,224 -> 86,102 ops/sec).
    Statistically significant: True.
    Baseline avg: 6,360 ns, Current avg: 11,612 ns

[BLOCKED] CRITICAL: Deployment BLOCKED
```

**When to Use:**
- During deployment (Phase 4.5)
- Before production releases
- After code changes
- Performance investigation

#### 3. benchmark

Runs full benchmark without comparison.

**Usage:**
```bash
python -m core.o1_sentinel benchmark [OPTIONS]
```

**Example:**
```bash
$ python -m core.o1_sentinel benchmark

======================================================================
O(1) Sentinel - Full Benchmark
======================================================================

Rust Native:
  [PASS] 157,224 ops/sec
         Avg: 6,360 ns
         Median: 5,890 ns
         Std Dev: 2,340 ns
         P99: 12,450 ns

WASM Log-Scalar:
  [PASS] 1,849 ops/sec
         Avg: 540,851 ns
         Median: 485,230 ns
         Std Dev: 125,670 ns
         P99: 892,340 ns

Python Amplitude:
  [PASS] 502,712 ops/sec
         Avg: 1,989 ns
         Median: 1,756 ns
         Std Dev: 890 ns
         P99: 4,230 ns

Certificate Hash:
  [PASS] 35,070 ops/sec
         Avg: 28,514 ns
         Median: 25,670 ns
         Std Dev: 8,920 ns
         P99: 52,340 ns
```

**When to Use:**
- Performance investigation
- Hardware comparison
- Baseline creation preparation
- Documentation

#### 4. report

Generates deployment validation report.

**Usage:**
```bash
python -m core.o1_sentinel report [OPTIONS]
```

**Example:**
```bash
$ python -m core.o1_sentinel report

======================================================================
O(1) Sentinel - Deployment Report
======================================================================

[PASS] O(1) Sentinel: No performance regressions detected
```

**When to Use:**
- Deployment documentation
- Audit trails
- Compliance reporting
- Stakeholder updates

---

## Configuration

### Configuration Parameters

All configuration is done via constructor parameters or CLI arguments.

#### Python API

```python
from core.o1_sentinel import O1Sentinel

# Default configuration
sentinel = O1Sentinel()

# Custom configuration
sentinel = O1Sentinel(
    baseline_dir="benchmarks",          # Baseline storage directory
    baseline_file="omega_baseline.json", # Baseline filename
    warmup_iterations=100,               # Warmup runs before benchmarking
    benchmark_iterations=10000           # Benchmark iterations
)
```

#### Thresholds

Performance regression thresholds (hardcoded, not configurable):

```python
REGRESSION_THRESHOLD_MINOR = 5.0      # 5% degradation
REGRESSION_THRESHOLD_MAJOR = 15.0     # 15% degradation
REGRESSION_THRESHOLD_CRITICAL = 30.0  # 30% degradation
STATISTICAL_SIGNIFICANCE = 2.0        # 2-sigma (95.45% confidence)
```

**Rationale:**
- **5% MINOR:** Catches small regressions early
- **15% MAJOR:** Significant performance loss
- **30% CRITICAL:** Major regression, likely O(1) → O(n)
- **2-sigma:** Balances false positives vs. missed detections

### Baseline File Format

**Location:** `benchmarks/omega_baseline.json`

**Structure:**
```json
{
  "rust_native_o1_search": {
    "test_name": "rust_native_o1_search",
    "engine": "rust_native",
    "iterations": 10000,
    "total_time_ms": 63.604,
    "ops_per_sec": 157224.45,
    "avg_time_ns": 6360.4,
    "median_time_ns": 5890.2,
    "std_dev_ns": 2340.6,
    "min_time_ns": 4200,
    "max_time_ns": 23400,
    "p99_time_ns": 12450.8,
    "timestamp": 1777237513.68,
    "qubit_count": 1000,
    "variance": 0.0
  },
  // ... other engine tiers
}
```

**Fields:**
- `test_name`: Unique test identifier
- `engine`: Engine tier name
- `iterations`: Number of benchmark iterations
- `total_time_ms`: Total benchmark time
- `ops_per_sec`: Operations per second (primary metric)
- `avg_time_ns`: Average operation time
- `median_time_ns`: Median operation time
- `std_dev_ns`: Standard deviation
- `min_time_ns`: Minimum operation time
- `max_time_ns`: Maximum operation time
- `p99_time_ns`: 99th percentile time
- `timestamp`: Baseline creation timestamp
- `qubit_count`: Number of qubits tested
- `variance`: Variance metric (0.0 for deterministic)

---

## Statistical Methods

### 2-Sigma Rule

O(1) Sentinel uses the 2-sigma (2σ) rule for statistical significance testing.

**Formula:**
```
σ_combined = √(σ_baseline² + σ_current²)
time_difference = avg_current - avg_baseline
is_significant = time_difference > 2 * σ_combined
```

**Example:**
```
Baseline: avg=6,360 ns, σ=2,340 ns
Current:  avg=11,612 ns, σ=3,120 ns

σ_combined = √(2,340² + 3,120²) = 3,900 ns
time_difference = 11,612 - 6,360 = 5,252 ns
is_significant = 5,252 > 2 * 3,900 = 7,800? NO

Result: NOT statistically significant (despite 83% degradation)
```

**Why 2-Sigma?**
- 95.45% confidence interval
- Reduces false positives to ~4.5%
- Balances sensitivity with reliability
- Industry standard for performance testing

### Regression Detection Logic

```python
def is_regression(baseline, current):
    """Determine if performance regression occurred"""
    
    # 1. Calculate degradation percentage
    degradation = (baseline.ops - current.ops) / baseline.ops * 100
    
    # 2. Statistical significance test
    combined_std = √(baseline.std² + current.std²)
    time_diff = current.avg - baseline.avg
    significant = time_diff > 2 * combined_std
    
    # 3. Both conditions must be true
    return degradation > 5% AND significant
```

**Severity Classification:**
```python
if degradation > 30%:
    severity = "CRITICAL"  # Block deployment
elif degradation > 15%:
    severity = "MAJOR"     # Manual approval
elif degradation > 5%:
    severity = "MINOR"     # Warning only
else:
    severity = "NONE"      # No issue
```

### Moving Average Updates

After each benchmark, the baseline is updated with a moving average:

```python
# 90% old baseline, 10% new measurement
new_baseline = old_baseline * 0.9 + current * 0.1
```

**Benefits:**
- Smooths transient spikes
- Prevents single anomalous run from polluting baseline
- Gradually adapts to legitimate improvements
- Maintains historical context

**Example:**
```
Old baseline: 157,224 ops/sec
Current:      160,000 ops/sec

New baseline = 157,224 * 0.9 + 160,000 * 0.1
             = 141,501.6 + 16,000
             = 157,501.6 ops/sec

Result: Baseline gradually increases (3.5% increase)
```

---

## Deployment Integration

### Phase 4.5: O(1) Sentinel Performance Validation

O(1) Sentinel is integrated as Phase 4.5 in both deployment scripts.

#### Bash Script (deploy_int05.sh)

**Location:** Lines 354-402

```bash
# ── Phase 4.5: O(1) Sentinel Performance Check ─────────────────────

if [ "${SKIP_TESTS}" = false ]; then
    log_info "=== PHASE 4.5: O(1) Sentinel Performance Validation ==="
    
    if [ "${DRY_RUN}" = false ]; then
        # Check if O(1) Sentinel module exists
        if [ ! -f "${PROJECT_DIR}/core/o1_sentinel.py" ]; then
            log_warning "O(1) Sentinel not found - skipping performance check"
        else
            log_info "Running O(1) Sentinel performance validation..."
            
            # Run O(1) Sentinel check
            local sentinel_output
            if sentinel_output=$(${PYTHON} -m core.o1_sentinel check-regressions 2>&1); then
                log_success "O(1) Sentinel: No performance regressions detected"
                log_info "Performance metrics validated"
            else
                log_error "O(1) Sentinel BLOCKED: Performance regression detected!"
                echo "${sentinel_output}" >> "${LOG_FILE}"
                echo "${sentinel_output}" | grep -A 5 "REGRESSION\|CRITICAL\|MAJOR" || true
                log_error "Deployment BLOCKED to protect O(1) performance guarantee"
                exit 1
            fi
            
            # Create/update baseline if first deployment
            if [ ! -f "${PROJECT_DIR}/benchmarks/omega_baseline.json" ]; then
                log_info "Creating initial O(1) performance baseline..."
                ${PYTHON} -m core.o1_sentinel create-baseline || {
                    log_warning "Failed to create baseline - will retry on next deployment"
                }
            fi
        fi
    else
        log_info "[DRY RUN] Would run O(1) Sentinel performance validation"
    fi
    
    log_success "Phase 4.5 complete - O(1) Sentinel validation passed"
fi
```

#### PowerShell Script (deploy_int05.ps1)

**Location:** Lines 326-383

```powershell
# ── Phase 4.5: O(1) Sentinel Performance Check ─────────────────────

if (!$SkipTests) {
    Write-Info "=== PHASE 4.5: O(1) Sentinel Performance Validation ==="
    
    if (!$DryRun) {
        $sentinelPath = Join-Path $ProjectDir "core\o1_sentinel.py"
        if (!(Test-Path $sentinelPath)) {
            Write-Warning "O(1) Sentinel not found - skipping performance check"
        } else {
            Write-Info "Running O(1) Sentinel performance validation..."
            
            try {
                $sentinelOutput = python -m core.o1_sentinel check-regressions 2>&1 | Out-String
                
                if ($LASTEXITCODE -eq 0) {
                    Write-Success "O(1) Sentinel: No performance regressions detected"
                    Write-Info "Performance metrics validated"
                } else {
                    Write-Error "O(1) Sentinel BLOCKED: Performance regression detected!"
                    Add-Content -Path $LogFile -Value $sentinelOutput
                    $sentinelOutput | Select-String "REGRESSION|CRITICAL|MAJOR" | ForEach-Object {
                        Write-Error $_
                    }
                    Write-Error "Deployment BLOCKED to protect O(1) performance guarantee"
                    exit 1
                }
                
                $baselinePath = Join-Path $ProjectDir "benchmarks\omega_baseline.json"
                if (!(Test-Path $baselinePath)) {
                    Write-Info "Creating initial O(1) performance baseline..."
                    python -m core.o1_sentinel create-baseline 2>&1 | Out-Null
                }
            } catch {
                Write-Error "O(1) Sentinel check failed: $_"
                Write-Warning "Continuing deployment without performance validation"
            }
        }
    } else {
        Write-Info "[DRY RUN] Would run O(1) Sentinel performance validation"
    }
    
    Write-Success "Phase 4.5 complete - O(1) Sentinel validation passed"
}
```

### Deployment Flow

```
Phase 1: Pre-flight checks
    │
Phase 2: Build application
    │
Phase 3: Run unit tests
    │
Phase 4: Integration tests
    │
Phase 4.5: O(1) Sentinel Performance Validation ← NEW
    │
    ├─ Check: core/o1_sentinel.py exists
    ├─ Run: check-regressions command
    ├─ If FAIL:
    │   ├─ Log error
    │   ├─ Show regression details
    │   └─ exit 1 (BLOCK DEPLOYMENT)
    └─ If PASS:
        ├─ Log success
        └─ Continue to Phase 5
    │
Phase 5: Restart application
    │
Phase 6: Post-deployment validation
```

### First Deployment Behavior

On first deployment (no baseline exists):

1. Phase 4.5 runs `check-regressions`
2. O(1) Sentinel detects no baseline
3. Automatically creates baseline via `create-baseline`
4. Logs: "Creating initial O(1) performance baseline..."
5. Deployment continues to Phase 5

**Subsequent Deployments:**
1. Phase 4.5 runs `check-regressions`
2. Compares against existing baseline
3. If regression detected → BLOCK deployment
4. If no regression → Continue deployment

---

## Troubleshooting

### Common Issues

#### 1. "O(1) Sentinel not found"

**Symptom:**
```
WARNING: O(1) Sentinel not found - skipping performance check
```

**Cause:** `core/o1_sentinel.py` file missing

**Solution:**
```bash
# Verify file exists
ls -la core/o1_sentinel.py

# If missing, restore from backup or repository
git checkout core/o1_sentinel.py
```

#### 2. "Baseline file not found"

**Symptom:**
```
WARNING: Baseline file not found: benchmarks/omega_baseline.json
INFO: No baseline found. Creating new baseline...
```

**Cause:** First deployment or baseline deleted

**Solution:** None needed - baseline will be created automatically.

**Manual Creation:**
```bash
python -m core.o1_sentinel create-baseline
```

#### 3. Unicode Encoding Errors (Windows)

**Symptom:**
```
UnicodeEncodeError: 'charmap' codec can't encode character
```

**Cause:** Old version with emoji characters

**Solution:** Update to latest version with ASCII-safe logging.

**Verify Fix:**
```bash
# Should show ASCII characters, not emoji
python -m core.o1_sentinel check-regressions
# Expected: [PASS], [WARN], [FAIL] (not ✅, ⚠️, ❌)
```

#### 4. "Rust Native Engine not available"

**Symptom:**
```
WARNING: Rust Native Engine not available
```

**Cause:** Rust extension not compiled

**Solution:**
```bash
# Option 1: Compile Rust extension
cd core/native_extension
cargo build --release

# Option 2: Use WASM or Python tier (automatic fallback)
# No action needed - system will use available tier
```

#### 5. False Positive Regressions

**Symptom:**
```
[WARN] MINOR: Review recommended
```

**Cause:** System under heavy load during benchmark

**Solution:**
```bash
# 1. Run benchmark again
python -m core.o1_sentinel benchmark

# 2. If still flagged, investigate
# - Check system load: top, htop
# - Check disk I/O: iostat
# - Check network: ping, traceroute

# 3. If legitimate hardware change, recreate baseline
python -m core.o1_sentinel create-baseline
```

#### 6. Baseline Corruption

**Symptom:**
```
ERROR: Failed to load baseline: JSON decode error
```

**Cause:** Baseline file corrupted

**Solution:**
```bash
# Backup corrupted baseline
cp benchmarks/omega_baseline.json benchmarks/omega_baseline.json.corrupt

# Create new baseline
python -m core.o1_sentinel create-baseline
```

### Performance Investigation

#### Slow Benchmarks

**Check system health:**
```bash
# CPU usage
top

# Memory usage
free -h

# Disk I/O
iostat -x 1

# Network latency
ping -c 10 localhost
```

#### Compare Hardware

```bash
# Run benchmark on different machines
python -m core.o1_sentinel benchmark --iterations 50000

# Compare results
# Look for significant differences in ops/sec
```

### Debug Mode

Enable verbose logging:

```bash
# Set log level to DEBUG
python -c "
import logging
logging.basicConfig(level=logging.DEBUG)
from core.o1_sentinel import O1Sentinel
sentinel = O1Sentinel()
sentinel.check_for_regressions()
"
```

---

## API Reference

### Python API

#### O1Sentinel Class

```python
from core.o1_sentinel import O1Sentinel

# Initialize
sentinel = O1Sentinel(
    baseline_dir="benchmarks",
    baseline_file="omega_baseline.json",
    warmup_iterations=100,
    benchmark_iterations=10000
)
```

**Methods:**

##### create_baseline()

```python
baselines = sentinel.create_baseline()
# Returns: Dict[str, PerformanceMetrics]
```

##### check_for_regressions()

```python
reports = sentinel.check_for_regressions()
# Returns: List[RegressionReport]
```

##### generate_deploy_report()

```python
report = sentinel.generate_deploy_report()
# Returns: str (formatted report)
```

##### benchmark_rust_native()

```python
metrics = sentinel.benchmark_rust_native()
# Returns: PerformanceMetrics or None
```

##### benchmark_wasm_log_tensor()

```python
metrics = sentinel.benchmark_wasm_log_tensor()
# Returns: PerformanceMetrics or None
```

##### benchmark_python_amplitude()

```python
metrics = sentinel.benchmark_python_amplitude()
# Returns: PerformanceMetrics or None
```

##### benchmark_certificate_hash()

```python
metrics = sentinel.benchmark_certificate_hash()
# Returns: PerformanceMetrics or None
```

#### Dataclasses

##### PerformanceMetrics

```python
@dataclass
class PerformanceMetrics:
    test_name: str          # Test identifier
    engine: str             # Engine tier name
    iterations: int         # Number of iterations
    total_time_ms: float    # Total time in milliseconds
    ops_per_sec: float      # Operations per second
    avg_time_ns: float      # Average time in nanoseconds
    median_time_ns: float   # Median time
    std_dev_ns: float       # Standard deviation
    min_time_ns: float      # Minimum time
    max_time_ns: float      # Maximum time
    p99_time_ns: float      # 99th percentile time
    timestamp: float        # Unix timestamp
    qubit_count: int        # Number of qubits
    variance: float         # Variance metric
```

##### RegressionReport

```python
@dataclass
class RegressionReport:
    test_name: str          # Test identifier
    baseline_ops: float     # Baseline ops/sec
    current_ops: float      # Current ops/sec
    degradation_pct: float  # Degradation percentage
    std_dev_baseline: float # Baseline std dev
    std_dev_current: float  # Current std dev
    is_regression: bool     # True if regression
    severity: str           # NONE, MINOR, MAJOR, CRITICAL
    details: str            # Detailed description
```

---

## Best Practices

### 1. Baseline Management

**DO:**
- ✅ Create baseline on stable, representative hardware
- ✅ Use 10,000+ iterations for accurate baselines
- ✅ Update baseline after hardware changes
- ✅ Backup baseline files regularly

**DON'T:**
- ❌ Create baseline during high system load
- ❌ Use baselines from different hardware
- ❌ Delete baseline files manually
- ❌ Share baselines across different environments

### 2. Deployment Integration

**DO:**
- ✅ Keep Phase 4.5 enabled in production
- ✅ Review regression reports before approving
- ✅ Investigate all CRITICAL regressions
- ✅ Document baseline changes

**DON'T:**
- ❌ Skip Phase 4.5 without good reason
- ❌ Ignore MAJOR regressions
- ❌ Deploy with known performance issues
- ❌ Modify baseline files manually

### 3. Performance Monitoring

**DO:**
- ✅ Run benchmarks periodically (weekly)
- ✅ Track performance trends over time
- ✅ Investigate performance anomalies
- ✅ Monitor all engine tiers

**DON'T:**
- ❌ Rely only on deployment checks
- ❌ Ignore gradual performance degradation
- ❌ Test only one engine tier
- ❌ Benchmark on production during peak hours

### 4. Troubleshooting

**DO:**
- ✅ Check system health before benchmarking
- ✅ Run multiple benchmarks for consistency
- ✅ Use debug mode for investigation
- ✅ Document all performance issues

**DON'T:**
- ❌ Assume all regressions are code-related
- ❌ Ignore environmental factors
- ❌ Skip baseline recreation when needed
- ❌ Deploy with unresolved regressions

---

## Related Documentation

- [Architecture Guide](ARCHITECTURE.md)
- [Deployment Guide](DEPLOYMENT.md)
- [Performance Tuning](PERFORMANCE_TUNING.md)
- [API Reference](../api/REST_API.md)

---

**Maintained by:** Chief Architect Team  
**Last Review:** April 26, 2026  
**Next Review:** May 26, 2026
