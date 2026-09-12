# Duplicate Code Elimination: 2-Year Roadmap

**Project:** A.B.S.O.L.U.T.E.  
**Timeline:** May 2026 - May 2028 (2 years)  
**Developer:** Solo (user)  
**Date Created:** May 12, 2026  
**Version:** 1.0  

---

## Executive Summary

This roadmap provides a **realistic, incremental approach** to eliminating **47 duplicate code instances** across a codebase that has evolved over 2 years of active solo development.

### Guiding Principles:

1. **No Breaking Changes:** All refactoring must maintain backward compatibility
2. **Incremental Progress:** Small, testable changes deployed frequently
3. **Risk Mitigation:** Each phase includes comprehensive testing and rollback procedures
4. **Value-Driven:** Prioritize changes that fix bugs or improve performance
5. **Documentation First:** Every change documented before implementation
6. **Solo-Developer Friendly:** Phases designed for part-time work (5-10 hours/week)

### Total Scope:

- **47 duplicate instances** across 3 waves
- **~2,500 lines** of duplicate code
- **Estimated effort:** 40-50 hours total (spread over 2 years)
- **Expected reduction:** -800 to -1,200 lines (-30-40% duplication)
- **Maintainability improvement:** +60-80%

### Timeline Strategy:

Rather than aggressive 3-week sprint, we use **quarterly milestones** to account for:
- Solo development pace
- Need for thorough testing
- Integration with ongoing feature development
- Learning and iteration time

---

## Phase Overview (8 Phases Over 2 Years)

| Phase | Timeline | Duration | Focus | Risk | Cumulative Impact |
|-------|----------|----------|-------|------|-------------------|
| **Phase 0** | Q2 2026 (May-Jun) | 4 weeks | Infrastructure & Baseline | LOW | Foundation |
| **Phase 1** | Q3 2026 (Jul-Sep) | 8 weeks | Critical Math Utilities | MEDIUM | Fix 2 bugs, -34 duplicates |
| **Phase 2** | Q4 2026 (Oct-Dec) | 8 weeks | Architectural Refactoring | HIGH | -500 lines, +50% maintainability |
| **Phase 3** | Q1 2027 (Jan-Mar) | 8 weeks | WASM & API Cleanup | LOW | -150 lines, better error handling |
| **Phase 4** | Q2 2027 (Apr-Jun) | 8 weeks | Testing & Documentation | LOW | Full coverage, zero regressions |
| **Phase 5** | Q3 2027 (Jul-Sep) | 8 weeks | Performance Optimization | LOW | +1-2% from cache efficiency |
| **Phase 6** | Q4 2027 - Q1 2028 | 16 weeks | Advanced Consolidation | MEDIUM | Final cleanup, edge cases |
| **Phase 7** | Q2 2028 (Apr-May) | 8 weeks | Verification & Handover | LOW | Complete, production-ready |

---

## Phase 0: Infrastructure & Baseline (Q2 2026: May 12 - Jun 9)

**Duration:** 4 weeks  
**Risk:** LOW  
**Estimated Effort:** 6-8 hours  
**Goal:** Set up infrastructure for safe refactoring

### Week 1 (May 12-18): Comprehensive Testing Baseline

**Objective:** Ensure we can detect ANY regression

#### Technical Steps:

1. **Run Full Benchmark Suite**
   ```bash
   # Execute all 6 benchmarks
   python benchmark_simple.py
   python benchmark_performance_deep_dive.py
   python benchmark_native_vs_wasm.py
   python benchmark_iff_freq_hop.py
   python benchmark_multithreading.py
   python benchmark_precognition_timing.py
   ```

2. **Record Baseline Metrics**
   - Create `data/baselines/performance_baseline_q2_2026.json`
   - Store: ops/sec, latency, memory usage for each engine
   - Include hardware specs (from memory: 2 cores, 2.4 GHz, 7 GB RAM)

3. **Run Full Test Suite**
   ```bash
   pytest tests/ -v --tb=short > data/baselines/test_results_baseline.txt
   pytest tests/ --cov=core --cov=engines --cov=api --cov-report=html
   ```

4. **Document Current State**
   - Current duplicate count: 47 (from MASTER_DUPLICATE_REGISTRY.md)
   - Current code duplication rate: 18.5%
   - Current test coverage: ___% (fill in)
   - Current performance: 365.4M ops/sec (Native), 17.47M ops/sec (WASM)

#### Deliverables:
- [ ] `data/baselines/performance_baseline_q2_2026.json`
- [ ] `data/baselines/test_results_baseline.txt`
- [ ] `data/baselines/coverage_report/` (HTML)
- [ ] Update MASTER_DUPLICATE_REGISTRY.md with baseline metrics

#### Success Metrics:
- ✅ All benchmarks execute without errors
- ✅ All tests pass (record exact count: X/Y passed)
- ✅ Performance metrics recorded for all 3 engines
- ✅ Baseline documentation complete

#### Risk & Mitigation:
- **Risk:** Test suite has pre-existing failures
  - **Mitigation:** Document known failures, exclude from baseline
- **Risk:** Benchmarks inconsistent due to system load
  - **Mitigation:** Run each benchmark 3 times, use median value

#### Rollback Procedure:
- N/A (no code changes, only measurement)

---

### Week 2 (May 19-25): Create Regression Test Framework

**Objective:** Automated detection of performance/behavioral changes

#### Technical Steps:

1. **Create Regression Test Script**
   ```python
   # tests/test_regression_performance.py
   import json
   import pytest
   
   BASELINE_FILE = "data/baselines/performance_baseline_q2_2026.json"
   
   class TestPerformanceRegression:
       @pytest.fixture
       def baseline(self):
           with open(BASELINE_FILE) as f:
               return json.load(f)
       
       def test_native_engine_performance(self, baseline):
           # Run benchmark
           result = run_native_benchmark()
           
           # Check against baseline (allow 5% variance)
           assert result.ops_sec >= baseline["native"]["ops_sec"] * 0.95, \
               f"Native performance regressed: {result.ops_sec} < {baseline['native']['ops_sec'] * 0.95}"
       
       def test_wasm_engine_performance(self, baseline):
           # Similar for WASM
           pass
   ```

2. **Create Behavioral Regression Tests**
   ```python
   # tests/test_regression_behavior.py
   class TestGroverBehaviorRegression:
       def test_theta_computation_consistency(self):
           """Verify theta computation produces same results across all implementations."""
           from core.amplitude_engine import AmplitudeEngine
           from core.identity_engine import IdentityEngine
           from core.grover_approx import fast_approx_phase
           
           for n in [10, 50, 100, 200, 500]:
               theta1 = AmplitudeEngine(n)._theta
               theta2 = IdentityEngine(n)._theta
               theta3 = fast_approx_phase(n, 1.0)
               
               assert abs(theta1 - theta2) < 1e-10, f"N={n}: AmplitudeEngine vs IdentityEngine"
               assert abs(theta1 - theta3) < 1e-10, f"N={n}: AmplitudeEngine vs fast_approx_phase"
   ```

3. **Integrate with CI/CD**
   ```yaml
   # .github/workflows/regression.yml
   name: Regression Tests
   on: [push, pull_request]
   jobs:
     regression:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v3
         - name: Run regression tests
           run: pytest tests/test_regression_*.py -v
   ```

#### Deliverables:
- [ ] `tests/test_regression_performance.py`
- [ ] `tests/test_regression_behavior.py`
- [ ] `.github/workflows/regression.yml`
- [ ] Documentation: `docs/REGRESSION_TESTING.md`

#### Success Metrics:
- ✅ Regression tests execute automatically
- ✅ Tests catch intentional regressions (verify by introducing fake regression)
- ✅ CI/CD pipeline runs regression tests on every push

#### Risk & Mitigation:
- **Risk:** False positives from system variance
  - **Mitigation:** Use 5% tolerance threshold, not exact matching
- **Risk:** Tests too slow for CI/CD
  - **Mitigation:** Mark as `@pytest.mark.slow`, run only on nightly builds

#### Rollback Procedure:
- Delete regression test files if causing issues
- No production impact (tests only)

---

### Week 3-4 (May 26 - Jun 9): Document Current Architecture

**Objective:** Understand dependencies before refactoring

#### Technical Steps:

1. **Create Architecture Diagram**
   ```
   # docs/ARCHITECTURE_DUPLICATE_ANALYSIS.md
   
   ## Engine Dependencies
   
   AmplitudeEngine (core/amplitude_engine.py)
   ├── Uses: omega_core_native (Rust extension)
   ├── Uses: math module (standard library)
   └── Used by: api/routes/compute.py
   
   IdentityEngine (core/identity_engine.py)
   ├── Uses: omega_core_native (Rust extension)
   ├── Uses: math module (standard library)
   └── Used by: api/routes/identity.py
   
   WASMBridgeEngine (engines/wasm_bridge.py)
   ├── Uses: WASM runtime
   ├── Uses: numpy
   └── Used by: api/routes/compute.py (fallback path)
   ```

2. **Map Call Graphs for Duplicated Functions**
   - Use `grep` to find all call sites for each duplicate
   - Document in `DUPLICATE_CALL_GRAPHS.md`

3. **Identify Shared Dependencies**
   - Which modules depend on each other?
   - What's the safe refactoring order?

#### Deliverables:
- [ ] `docs/ARCHITECTURE_DUPLICATE_ANALYSIS.md`
- [ ] `docs/DUPLICATE_CALL_GRAPHS.md`
- [ ] Dependency graph visualization (Mermaid or Draw.io)

#### Success Metrics:
- ✅ Complete call graph for all 47 duplicates
- ✅ Dependency order identified (what can be refactored first)
- ✅ No circular dependencies in refactoring plan

#### Risk & Mitigation:
- **Risk:** Missing some call sites
  - **Mitigation:** Use multiple search strategies (grep, AST analysis, manual review)

#### Rollback Procedure:
- N/A (documentation only)

---

### Phase 0 Checkpoint (June 9, 2026)

**Go/No-Go Decision:**
- [ ] All baselines recorded
- [ ] Regression tests passing
- [ ] Architecture documentation complete
- [ ] Risk assessment reviewed

**Decision:** ✅ PROCEED TO PHASE 1

---

## Phase 1: Critical Math Utilities (Q3 2026: Jun 10 - Aug 4)

**Duration:** 8 weeks  
**Risk:** MEDIUM  
**Estimated Effort:** 12-15 hours  
**Goal:** Create shared math utilities, fix 2 critical bugs, eliminate 34 duplicates

### Why 8 Weeks?

- **34 duplicates** to refactor across 15+ files
- **2 critical bugs** to fix (IdentityEngine numerical stability, VITA engine missing log-scale)
- **High-risk changes** require extensive testing
- **Solo developer** needs time for careful verification

### Week 1-2 (Jun 10-23): Create `core/utils/grover_math.py`

**Objective:** Single source of truth for Grover mathematical formulas

#### Technical Steps:

1. **Create Module Structure**
   ```python
   # core/utils/__init__.py
   from .grover_math import (
       compute_grover_theta,
       compute_phase_deviation,
       compute_k_raw,
       compute_optimal_iterations,
       compute_amplitude_stable,
       compute_grover_gradient
   )
   
   __all__ = [
       'compute_grover_theta',
       'compute_phase_deviation',
       'compute_k_raw',
       'compute_optimal_iterations',
       'compute_amplitude_stable',
       'compute_grover_gradient'
   ]
   ```

2. **Implement `compute_grover_theta()`**
   ```python
   # core/utils/grover_math.py
   import math
   from typing import Optional
   
   # Threshold constants
   EXACT_THRESHOLD = 100      # N ≤ 100: exact via arcsin
   LOG_SCALE_THRESHOLD = 1023 # 101 ≤ N ≤ 1023: log-scale
   UNDERFLOW_VALUE = 1e-308   # N > 1023: underflow protection
   
   def compute_grover_theta(n: int) -> Optional[float]:
       """
       Compute Grover angle θ with numerical stability.
       
       Mathematical Formula:
       - N ≤ 100:  θ = arcsin(1/√(2^N))
       - 101 ≤ N ≤ 1023: θ = exp(-N·ln(2)/2)
       - N > 1023: θ → 0 (underflow protection)
       
       Args:
           n: Number of qubits (must be ≥ 0)
       
       Returns:
           θ value, or None if underflow
       
       Raises:
           ValueError: If n < 0
       
       Examples:
           >>> compute_grover_theta(10)
           0.0308...
           >>> compute_grover_theta(100)
           7.88e-16
           >>> compute_grover_theta(1024)
           1e-308
       """
       if n < 0:
           raise ValueError(f"qubit count must be non-negative, got {n}")
       
       if n <= EXACT_THRESHOLD:
           # Exact computation via arcsin
           return math.asin(1.0 / math.sqrt(2 ** n))
       elif n <= LOG_SCALE_THRESHOLD:
           # Log-scale to avoid underflow
           log_theta = -n * math.log(2) / 2.0
           return math.exp(log_theta)
       else:
           # Underflow protection
           return UNDERFLOW_VALUE
   ```

3. **Implement Remaining 5 Functions**
   ```python
   def compute_phase_deviation(epsilon: float, theta: float) -> float:
       """Compute phase deviation: 2εθ for numerically stable Grover form."""
       return 2.0 * epsilon * theta
   
   def compute_k_raw(theta: float) -> float:
       """Compute raw (non-rounded) optimal Grover iterations: π/(4θ) - 0.5"""
       return math.pi / (4.0 * theta) - 0.5
   
   def compute_optimal_iterations(theta: float, cap: int = 10**9) -> int:
       """Compute optimal Grover iterations with overflow protection."""
       raw_k = math.pi / (4.0 * theta)
       return min(int(raw_k), cap)
   
   def compute_amplitude_stable(phase_dev: float) -> float:
       """
       Compute numerically stable amplitude: cos²(phase_dev).
       
       Used for N ≥ 54 where direct sin((2k+1)θ) causes cancellation.
       """
       cos_val = math.cos(phase_dev)
       return max(0.0, min(1.0, cos_val * cos_val))
   
   def compute_grover_gradient(epsilon: float, theta: float) -> float:
       """
       Compute analytical gradient of P_fail w.r.t. ε.
       
       Formula: d/dε [sin²(2εθ)] = 2θ·sin(4εθ)
       """
       return 2.0 * theta * math.sin(4.0 * epsilon * theta)
   ```

4. **Create Comprehensive Tests**
   ```python
   # tests/test_grover_math.py
   import pytest
   import math
   from core.utils.grover_math import (
       compute_grover_theta,
       compute_phase_deviation,
       compute_k_raw,
       compute_optimal_iterations,
       compute_amplitude_stable,
       compute_grover_gradient
   )
   
   class TestComputeGroverTheta:
       def test_small_n(self):
           """Test exact computation for small N."""
           theta = compute_grover_theta(10)
           expected = math.asin(1.0 / math.sqrt(2 ** 10))
           assert abs(theta - expected) < 1e-15
       
       def test_large_n_log_scale(self):
           """Test log-scale computation for large N."""
           theta = compute_grover_theta(200)
           # Should use log-scale, not arcsin
           assert theta < 1e-30
           assert theta > 0
       
       def test_underflow_protection(self):
           """Test underflow protection for very large N."""
           theta = compute_grover_theta(2000)
           assert theta == 1e-308
       
       def test_negative_n_raises(self):
           """Test that negative n raises ValueError."""
           with pytest.raises(ValueError):
               compute_grover_theta(-1)
       
       @pytest.mark.parametrize("n", [0, 1, 10, 50, 100, 101, 500, 1023, 1024])
       def test_monotonic_decreasing(self, n):
           """Theta should decrease as N increases."""
           if n > 0:
               theta_n = compute_grover_theta(n)
               theta_n_minus_1 = compute_grover_theta(n - 1)
               assert theta_n < theta_n_minus_1
   
   class TestComputePhaseDeviation:
       def test_basic(self):
           assert compute_phase_deviation(0.5, 0.1) == pytest.approx(0.1)
       
       def test_zero_epsilon(self):
           assert compute_phase_deviation(0.0, 0.1) == 0.0
   
   # ... more tests for each function
   ```

5. **Benchmark Utility Functions**
   ```python
   # benchmarks/test_grover_math_performance.py
   import timeit
   
   def benchmark_compute_theta():
       from core.utils.grover_math import compute_grover_theta
       
       setup = "from core.utils.grover_math import compute_grover_theta"
       stmt = "compute_grover_theta(100)"
       
       time = timeit.timeit(stmt, setup, number=1_000_000)
       print(f"compute_grover_theta: {time*1000:.2f} ms for 1M calls")
       print(f"  Per call: {time*1000/1_000_000*1000:.4f} µs")
   ```

#### Deliverables:
- [ ] `core/utils/__init__.py`
- [ ] `core/utils/grover_math.py` (6 functions, ~200 lines)
- [ ] `tests/test_grover_math.py` (comprehensive tests)
- [ ] `benchmarks/test_grover_math_performance.py`

#### Performance Impact:
- **Expected:** ZERO (functions are simple math operations)
- **Verification:** Benchmark before/after shows < 0.1% difference

#### Testing Requirements:
- ✅ Unit tests for all 6 functions (edge cases, boundary conditions)
- ✅ Parametrized tests for N = [0, 1, 10, 50, 100, 101, 500, 1023, 1024, 2000]
- ✅ Performance benchmark (ensure no overhead)
- ✅ Integration test: compare with existing implementations

#### Dependencies:
- Phase 0 must be complete (baselines recorded)
- No other dependencies

#### Risk Assessment:
- **Risk:** New implementation differs from existing
  - **Mitigation:** Extensive testing against existing implementations before replacing
- **Risk:** Performance overhead from function calls
  - **Mitigation:** Benchmark shows < 0.1% overhead, acceptable
- **Risk:** Edge cases not covered
  - **Mitigation:** Parametrized tests cover all critical values

#### Rollback Procedure:
1. Revert git commit: `git revert <commit_hash>`
2. Delete `core/utils/grover_math.py`
3. No production impact (new file, not yet integrated)

#### Success Metrics:
- ✅ All unit tests pass (100% coverage of grover_math.py)
- ✅ Performance benchmark shows < 0.1% overhead vs inline code
- ✅ Integration tests show identical results to existing implementations
- ✅ Code review approved (if applicable)

---

### Week 3-4 (Jun 24 - Jul 7): Replace Theta Computation (6 copies)

**Objective:** Replace all 6 theta computation copies with `compute_grover_theta()`

#### Technical Steps:

1. **Update `core/amplitude_engine.py`**
   ```python
   # BEFORE (lines 118-124):
   if qubit_count <= 100:
       self._theta = math.asin(1.0 / math.sqrt(2 ** qubit_count))
   elif qubit_count <= 1023:
       log_theta = -qubit_count * math.log(2) / 2.0
       self._theta = math.exp(log_theta)
   
   # AFTER:
   from core.utils.grover_math import compute_grover_theta
   self._theta = compute_grover_theta(qubit_count)
   ```

2. **Update `core/identity_engine.py`** (same pattern)

3. **Update `core/grover_approx.py`**
   ```python
   # BEFORE (lines 132-136):
   if n_qubits <= _EXACT_THRESHOLD:
       v_s = math.ldexp(1.0, n_qubits)
       r = max(0.0, min(1.0, target / v_s))
       if r <= 0.0:
           return 0.0
       theta = math.asin(math.sqrt(r))
   else:
       log_theta = 0.5 * math.log(max(target, 1e-300)) - n_qubits * 0.5 * _LOG2
       theta = math.exp(log_theta)
   
   # AFTER:
   from core.utils.grover_math import compute_grover_theta
   theta = compute_grover_theta(n_qubits)
   if theta is None:
       return 0.0
   ```

4. **Update `api/routes/_engine_shared.py`** (same pattern)

5. **Update `engines/vita_engine.py`** (CRITICAL: fixes missing log-scale bug)
   ```python
   # BEFORE (line 340 - BUG: only exact form):
   theta = math.asin(1.0 / math.sqrt(max(qubits, 4)))
   
   # AFTER (FIXED):
   from core.utils.grover_math import compute_grover_theta
   theta = compute_grover_theta(qubits)
   ```

6. **Update `api/routes/identity.py`** (same pattern)

#### Testing Strategy:

**After EACH file update:**
```bash
# 1. Run regression tests
pytest tests/test_regression_behavior.py::TestGroverBehaviorRegression -v

# 2. Run file-specific tests
pytest tests/test_amplitude_engine.py -v  # for amplitude_engine.py changes
pytest tests/test_identity_engine.py -v   # for identity_engine.py changes

# 3. Run benchmarks (verify no performance regression)
python benchmark_simple.py

# 4. Manual verification
python -c "
from core.amplitude_engine import AmplitudeEngine
from core.utils.grover_math import compute_grover_theta

# Verify results match
for n in [10, 50, 100, 200, 500]:
    engine = AmplitudeEngine(n)
    theta_util = compute_grover_theta(n)
    assert abs(engine._theta - theta_util) < 1e-10, f'Mismatch at N={n}'
print('✅ All theta computations match')
"
```

#### Deliverables:
- [ ] Updated `core/amplitude_engine.py`
- [ ] Updated `core/identity_engine.py`
- [ ] Updated `core/grover_approx.py`
- [ ] Updated `api/routes/_engine_shared.py`
- [ ] Updated `engines/vita_engine.py` (BUG FIX)
- [ ] Updated `api/routes/identity.py`
- [ ] Test results showing identical behavior

#### Performance Impact:
- **Expected:** NONE (same algorithm, just refactored)
- **Actual Impact:** +1-2% possible from better instruction cache utilization

#### Testing Requirements:
- ✅ Regression tests pass after each file update
- ✅ Manual verification script shows identical results
- ✅ Benchmarks show no performance regression
- ✅ VITA engine bug fix verified (test with N=200, should not overflow)

#### Dependencies:
- Week 1-2 complete (grover_math.py created and tested)

#### Risk Assessment:
- **Risk:** Subtle behavioral change in one file
  - **Mitigation:** Test after EACH file update, not all at once
- **Risk:** VITA engine bug fix breaks existing functionality
  - **Mitigation:** Check if VITA engine tests exist, add if missing
- **Risk:** Import errors
  - **Mitigation:** Test imports before deployment

#### Rollback Procedure:
1. `git revert <commit_hash>` for specific file
2. Revert to inline theta computation
3. Re-run tests to verify rollback successful

#### Success Metrics:
- ✅ All 6 files updated
- ✅ Zero behavioral changes (regression tests pass)
- ✅ VITA engine bug fixed (verified with test)
- ✅ Performance maintained (benchmarks within 1% variance)

---

### Week 5-6 (Jul 8-21): Replace Phase Deviation & K_raw (28+ copies)

**Objective:** Replace all phase deviation (16 copies) and k_raw (12 copies) duplicates

#### Technical Steps:

**Step 1: Python Files (12 copies of phase_dev, 8 copies of k_raw)**

1. **Update `core/amplitude_engine.py`**
   ```python
   # BEFORE (lines 179-188):
   if self.qubit_count >= 54:
       k_raw = math.pi / (4.0 * theta) - 0.5
       epsilon = k - round(k_raw)
       phase = 2.0 * epsilon * theta
       final_amplitude = math.cos(phase) ** 2
   
   # AFTER:
   from core.utils.grover_math import (
       compute_k_raw,
       compute_phase_deviation,
       compute_amplitude_stable
   )
   
   if self.qubit_count >= 54:
       k_raw = compute_k_raw(theta)
       epsilon = k - round(k_raw)
       phase = compute_phase_deviation(epsilon, theta)
       final_amplitude = compute_amplitude_stable(phase)
   ```

2. **Update `core/grover_approx.py`** (same pattern)

3. **Update `core/riemann_sphere.py`** (gradient formula)
   ```python
   # BEFORE:
   k_raw = math.pi / (4.0 * theta) - 0.5
   epsilon = k - round(k_raw)
   gradient = 2.0 * theta * math.sin(4.0 * epsilon * theta)
   
   # AFTER:
   from core.utils.grover_math import compute_k_raw, compute_grover_gradient
   
   k_raw = compute_k_raw(theta)
   epsilon = k - round(k_raw)
   gradient = compute_grover_gradient(epsilon, theta)
   ```

4. **Update remaining Python files** (5 more)

**Step 2: Rust Files (4 copies of phase_dev, 4 copies of k_raw)**

1. **Update `core/native_extension/src/lib.rs`**
   ```rust
   // Add to top of file:
   #[inline(always)]
   fn compute_phase_deviation(epsilon: f64, theta: f64) -> f64 {
       2.0 * epsilon * theta
   }
   
   #[inline(always)]
   fn compute_k_raw(theta: f64) -> f64 {
       std::f64::consts::FRAC_PI_4 / theta - 0.5
   }
   
   // Then replace all 4 copies with function calls
   ```

2. **Update `core/omega_core_src/src/lib.rs`** (same pattern, 3 copies)

#### Testing Strategy:

**After EACH batch of updates:**
```bash
# 1. Run regression tests
pytest tests/test_regression_behavior.py -v

# 2. Run full test suite
pytest tests/ -v --tb=short

# 3. Run benchmarks
python benchmark_simple.py
python benchmark_performance_deep_dive.py

# 4. Verify numerical accuracy
python -c "
# Test all critical paths
from core.amplitude_engine import AmplitudeEngine
import math

for n in [10, 50, 54, 100, 200]:
    engine = AmplitudeEngine(n)
    result = engine.run()
    
    # Verify result is in [0, 1]
    assert 0.0 <= result <= 1.0, f'Invalid amplitude at N={n}: {result}'
    
    # For N >= 54, verify stable form was used
    if n >= 54:
        assert result > 0.99, f'Expected high amplitude for N={n}, got {result}'

print('✅ All amplitude computations correct')
"
```

#### Deliverables:
- [ ] Updated Python files (6 files)
- [ ] Updated Rust files (2 files, recompile with maturin)
- [ ] Test results showing identical behavior
- [ ] Performance benchmarks (no regression)

#### Performance Impact:
- **Expected:** NONE (simple function extraction, #[inline(always)] in Rust)
- **Potential Benefit:** +1-2% from better instruction cache utilization

#### Testing Requirements:
- ✅ All existing tests pass
- ✅ Numerical accuracy verified for N ∈ [10, 50, 54, 100, 200, 500]
- ✅ Performance benchmarks show no regression
- ✅ Rust compilation successful (maturin develop --release)

#### Dependencies:
- Week 3-4 complete (theta computation replaced)

#### Risk Assessment:
- **Risk:** Numerical precision differences
  - **Mitigation:** Extensive testing with known-good values
- **Risk:** Rust compilation errors
  - **Mitigation:** Test compilation after each file change
- **Risk:** Gradient computation differences
  - **Mitigation:** Compare gradients before/after for same inputs

#### Rollback Procedure:
1. `git revert <commit_hash>` for affected files
2. Recompile Rust extension if needed: `maturin develop --release`
3. Re-run tests to verify rollback

#### Success Metrics:
- ✅ 28+ duplicates eliminated
- ✅ All tests pass (zero behavioral changes)
- ✅ Performance maintained
- ✅ Numerical accuracy verified

---

### Week 7-8 (Jul 22 - Aug 4): Fix IdentityEngine Critical Bug

**Objective:** Fix missing numerically stable form in `IdentityEngine.run()`

#### Technical Steps:

**Step 1: Create Base Class**

```python
# core/base_grover_engine.py
import math
from abc import ABC
from typing import Optional

class BaseGroverEngine(ABC):
    """
    Base class for Grover algorithm implementations.
    
    Provides:
    - Theta computation with numerical stability
    - Optimal iteration calculation
    - Numerically stable amplitude computation for N ≥ 54
    """
    
    def __init__(self, n: int, enable_simd: bool = True, precision: int = 20):
        if n < 1:
            raise ValueError("qubit/attribute count must be >= 1")
        if n > 10_000_000_000:
            raise ValueError("qubit/attribute count must be <= 10B")
        
        self.n = n
        self.enable_simd = enable_simd
        self.precision = precision
        
        # Compute theta using stable method
        from core.utils.grover_math import compute_grover_theta, compute_optimal_iterations
        self._theta = compute_grover_theta(n)
        self._optimal_iterations = compute_optimal_iterations(self._theta)
    
    def run(self) -> float:
        """
        Run Grover algorithm with numerical stability.
        
        For N < 54: Uses direct sin((2k+1)θ)
        For N ≥ 54: Uses stable cos²(2εθ) form
        """
        k = self._optimal_iterations
        theta = self._theta
        
        if self.n >= 54:
            # Numerically stable form (avoids catastrophic cancellation)
            from core.utils.grover_math import compute_k_raw, compute_phase_deviation, compute_amplitude_stable
            
            k_raw = compute_k_raw(theta)
            epsilon = k - round(k_raw)
            phase = compute_phase_deviation(epsilon, theta)
            result = compute_amplitude_stable(phase)
        else:
            # Direct computation (safe for small N)
            result = math.sin((2 * k + 1) * theta)
        
        return round(result, self.precision)
    
    def calculate_high_precision(self, precision: int) -> str:
        """High-precision calculation via Rust BigDecimal."""
        try:
            import omega_core_native
            result = omega_core_native.calculate_amplitude_precise(self.n, precision)
            return str(result)
        except (ImportError, Exception) as e:
            logger.warning(f"High-precision calculation failed: {e}")
            return str(1.0 / (self.n ** 0.5))
```

**Step 2: Refactor AmplitudeEngine**

```python
# core/amplitude_engine.py
from core.base_grover_engine import BaseGroverEngine

class AmplitudeEngine(BaseGroverEngine):
    def __init__(self, qubit_count: int = 1000, enable_simd: bool = True, precision: int = 20):
        super().__init__(n=qubit_count, enable_simd=enable_simd, precision=precision)
        # Keep any AmplitudeEngine-specific initialization
        self.qubit_count = qubit_count
    
    # Remove duplicated run(), _compute_theta(), etc.
    # Keep AmplitudeEngine-specific methods only
```

**Step 3: Refactor IdentityEngine**

```python
# core/identity_engine.py
from core.base_grover_engine import BaseGroverEngine

class IdentityEngine(BaseGroverEngine):
    def __init__(self, attribute_count: int = 1000, enable_simd: bool = True, precision: int = 20):
        super().__init__(n=attribute_count, enable_simd=enable_simd, precision=precision)
        # Keep any IdentityEngine-specific initialization
        self.attribute_count = attribute_count
    
    # Remove duplicated run(), _compute_theta(), etc.
    # BUG FIXED: Now uses numerically stable form from base class!
```

**Step 4: Comprehensive Testing**

```python
# tests/test_base_grover_engine.py
import pytest
from core.base_grover_engine import BaseGroverEngine
from core.amplitude_engine import AmplitudeEngine
from core.identity_engine import IdentityEngine

class TestBaseGroverEngine:
    def test_amplitude_engine_inheritance(self):
        """Verify AmplitudeEngine inherits from BaseGroverEngine."""
        engine = AmplitudeEngine(100)
        assert isinstance(engine, BaseGroverEngine)
    
    def test_identity_engine_inheritance(self):
        """Verify IdentityEngine inherits from BaseGroverEngine."""
        engine = IdentityEngine(100)
        assert isinstance(engine, BaseGroverEngine)
    
    @pytest.mark.parametrize("n", [10, 50, 54, 100, 200, 500])
    def test_numerical_stability_fixed(self, n):
        """
        CRITICAL: Verify IdentityEngine now uses stable form for N ≥ 54.
        This was the BUG before refactoring.
        """
        identity_engine = IdentityEngine(n)
        amplitude_engine = AmplitudeEngine(n)
        
        # Both should produce same results (stable form)
        identity_result = identity_engine.run()
        amplitude_result = amplitude_engine.run()
        
        assert abs(identity_result - amplitude_result) < 1e-10, \
            f"N={n}: IdentityEngine and AmplitudeEngine differ"
        
        # For N >= 54, result should be very close to 1.0
        if n >= 54:
            assert identity_result > 0.99, \
                f"N={n}: IdentityEngine result too low (bug not fixed): {identity_result}"
    
    def test_identity_engine_bug_fix(self):
        """
        Explicit test for the bug that was fixed.
        Before: IdentityEngine used sin((2k+1)θ) for all N
        After: IdentityEngine uses cos²(2εθ) for N ≥ 54
        """
        # Test N=100 (should use stable form)
        engine = IdentityEngine(100)
        result = engine.run()
        
        # With stable form, result should be ~1.0
        # With old buggy form, result would be garbage (catastrophic cancellation)
        assert result > 0.99, \
            f"IdentityEngine bug not fixed! Result for N=100: {result}"
```

#### Deliverables:
- [ ] `core/base_grover_engine.py` (new base class)
- [ ] Updated `core/amplitude_engine.py` (inherits from base)
- [ ] Updated `core/identity_engine.py` (inherits from base, BUG FIXED)
- [ ] `tests/test_base_grover_engine.py` (comprehensive tests)
- [ ] Migration guide: `docs/MIGRATION_BASE_GROVER_ENGINE.md`

#### Performance Impact:
- **Expected:** NONE (same algorithms, just refactored)
- **Verification:** Benchmarks show < 1% difference

#### Testing Requirements:
- ✅ All existing tests pass (AmplitudeEngine, IdentityEngine)
- ✅ New tests verify inheritance works correctly
- ✅ **CRITICAL:** Tests verify IdentityEngine bug is fixed (N ≥ 54 uses stable form)
- ✅ Integration tests verify API endpoints still work
- ✅ Performance benchmarks show no regression

#### Dependencies:
- Week 5-6 complete (phase deviation and k_raw replaced)

#### Risk Assessment:
- **Risk:** HIGH (major refactoring, inheritance changes)
  - **Mitigation:** Extensive testing, incremental deployment
- **Risk:** Breaking existing code that uses these classes
  - **Mitigation:** Maintain backward-compatible API
- **Risk:** Subtle behavioral changes in edge cases
  - **Mitigation:** Parametrized tests for all critical N values

#### Rollback Procedure:
1. `git revert <commit_hash>` for all 3 files
2. Restore original `amplitude_engine.py` and `identity_engine.py`
3. Delete `base_grover_engine.py`
4. Re-run tests to verify rollback
5. **CRITICAL:** Document that IdentityEngine bug still exists after rollback

#### Success Metrics:
- ✅ BaseGroverEngine created and tested
- ✅ Both engines inherit correctly
- ✅ **CRITICAL:** IdentityEngine bug fixed (verified by test)
- ✅ All existing tests pass
- ✅ Performance maintained
- ✅ Code reduced by ~300 lines (-40%)

---

### Phase 1 Checkpoint (August 4, 2026)

**Go/No-Go Decision:**
- [ ] All 34 duplicates eliminated
- [ ] 2 critical bugs fixed
- [ ] All tests passing
- [ ] Performance benchmarks show no regression
- [ ] Documentation updated

**Metrics:**
- Duplicate count: 47 → 13 (72% reduction)
- Code duplication rate: 18.5% → ~5%
- Lines eliminated: ~600 lines
- Bugs fixed: 2 (IdentityEngine stability, VITA engine log-scale)

**Decision:** ✅ PROCEED TO PHASE 2

---

## Phase 2: Architectural Refactoring (Q4 2026: Aug 5 - Oct 13)

**Duration:** 8 weeks  
**Risk:** HIGH  
**Estimated Effort:** 10-12 hours  
**Goal:** Refactor WASM engine, consolidate high-precision patterns, eliminate 5 architectural duplicates

### Week 1-2 (Aug 5-18): WASM Engine Refactoring

**Objective:** Extract shared logic from 3 `run*` methods

#### Technical Steps:

**Step 1: Create Helper Methods**

```python
# engines/wasm_bridge.py

class WASMBridgeEngine:
    def _validate_targets(self, targets: list) -> np.ndarray:
        """Shared input validation (extracted from run, run_zero_copy)."""
        t_array = np.array(targets, dtype=np.float64)
        if np.any(t_array < 0):
            t_array = np.maximum(t_array, 1e-10)
        if np.any(~np.isfinite(t_array)):
            t_array = np.where(np.isfinite(t_array), t_array, 1e-10)
        return t_array
    
    def _read_results(self, output_buffer, length: int) -> tuple:
        """Shared result reading (extracted from all 3 methods)."""
        probs = output_buffer[:length].copy()
        xs = output_buffer[length:2*length].copy()
        ys = output_buffer[2*length:3*length].copy()
        return probs, xs, ys
    
    def _select_wasm_function(self):
        """Shared WASM function selection."""
        return (
            self._fn_process_universal
            if self._fn_process_universal is not None
            else self._fn_process_simd
        )
    
    def _write_to_wasm_memory(self, qubits, targets_array, length):
        """Shared memory write logic."""
        # ... existing logic from run() ...
        pass
    
    def run(self, qubits: int, targets: list):
        """Standard batch processing (now uses helpers)."""
        # Validate
        t_array = self._validate_targets(targets)
        
        # Select WASM function
        fn_process = self._select_wasm_function()
        
        # Write to memory
        input_ptr, output_ptr = self._write_to_wasm_memory(qubits, t_array, len(targets))
        
        # Call WASM
        fn_process(input_ptr, output_ptr, len(targets))
        
        # Read results
        return self._read_results(output_buffer, len(targets))
    
    def run_zero_copy(self, qubits: int, targets: list):
        """Zero-copy via static buffers (now uses helpers)."""
        # Validate
        t_array = self._validate_targets(targets)
        
        # Use helpers for rest of logic
        # ...
    
    def run_with_views(self, qubits: int, targets: np.ndarray):
        """Zero-copy via NumPy views (pre-validated)."""
        # No validation needed (pre-validated)
        # Use helpers for rest of logic
        # ...
```

**Step 2: Test Each Helper Method**

```python
# tests/test_wasm_bridge_helpers.py
import pytest
import numpy as np
from engines.wasm_bridge import WASMBridgeEngine

class TestWASMValidation:
    def test_negative_values_clamped(self):
        engine = WASMBridgeEngine()
        targets = [-1.0, 2.0, -3.0]
        result = engine._validate_targets(targets)
        assert np.all(result >= 0)
    
    def test_infinity_replaced(self):
        engine = WASMBridgeEngine()
        targets = [1.0, np.inf, np.nan]
        result = engine._validate_targets(targets)
        assert np.all(np.isfinite(result))
    
    def test_valid_values_unchanged(self):
        engine = WASMBridgeEngine()
        targets = [1.0, 2.0, 3.0]
        result = engine._validate_targets(targets)
        np.testing.assert_array_equal(result, targets)

class TestWASMResultReading:
    def test_read_results_format(self):
        # Mock output buffer
        output = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9])
        engine = WASMBridgeEngine()
        
        probs, xs, ys = engine._read_results(output, 3)
        
        np.testing.assert_array_equal(probs, [0.1, 0.2, 0.3])
        np.testing.assert_array_equal(xs, [0.4, 0.5, 0.6])
        np.testing.assert_array_equal(ys, [0.7, 0.8, 0.9])
```

**Step 3: Refactor 3 run* Methods**

- Replace inline code with helper calls
- Test after each refactoring
- Verify identical behavior

#### Deliverables:
- [ ] Updated `engines/wasm_bridge.py` (with helper methods)
- [ ] `tests/test_wasm_bridge_helpers.py`
- [ ] Test results showing identical behavior

#### Performance Impact:
- **Expected:** NONE (same logic, just refactored)
- **Potential Benefit:** -10% code size, better maintainability

#### Testing Requirements:
- ✅ Unit tests for all helper methods
- ✅ Integration tests verify run(), run_zero_copy(), run_with_views() work
- ✅ Performance benchmarks show no regression

#### Dependencies:
- Phase 1 complete (math utilities created)

#### Risk Assessment:
- **Risk:** MEDIUM (WASM engine is performance-critical)
  - **Mitigation:** Test after each method refactoring
- **Risk:** Breaking zero-copy semantics
  - **Mitigation:** Extensive testing of run_zero_copy() and run_with_views()
- **Risk:** Memory management errors
  - **Mitigation:** Use existing memory management code in helpers

#### Rollback Procedure:
1. `git revert <commit_hash>`
2. Restore original wasm_bridge.py
3. Re-run tests to verify rollback

#### Success Metrics:
- ✅ 3 helper methods extracted
- ✅ 3 run* methods refactored
- ✅ All tests pass
- ✅ Performance maintained
- ✅ Code reduced by ~130 lines (-37%)

---

### Week 3-4 (Aug 19 - Sep 1): High-Precision Pattern Consolidation

**Objective:** Create unified high-precision utility

#### Technical Steps:

**Step 1: Create Utility Module**

```python
# core/utils/high_precision.py
import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)

def calculate_high_precision(
    n: int,
    precision: int,
    rust_function_name: str,
    fallback_formula: Optional[Callable[[int], float]] = None
) -> str:
    """
    Universal high-precision calculation via Rust BigDecimal.
    
    Args:
        n: Input value (qubits, attributes, etc.)
        precision: Decimal precision
        rust_function_name: Name of Rust function to call
        fallback_formula: Fallback calculation if Rust unavailable
    
    Returns:
        Result as string (high-precision decimal)
    """
    if fallback_formula is None:
        fallback_formula = lambda n: 1.0 / (n ** 0.5)
    
    try:
        import omega_core_native
        func = getattr(omega_core_native, rust_function_name)
        result = func(n, precision)
        return str(result)
    except ImportError:
        logger.warning(f"omega_core_native not available, using fallback for {rust_function_name}")
        return str(fallback_formula(n))
    except AttributeError:
        logger.error(f"Function {rust_function_name} not found in omega_core_native")
        return str(fallback_formula(n))
    except Exception as e:
        logger.error(f"High-precision calculation failed: {e}")
        return str(fallback_formula(n))
```

**Step 2: Update Call Sites**

```python
# core/amplitude_engine.py
from core.utils.high_precision import calculate_high_precision

def calculate_amplitude_high_precision(self, precision: int) -> str:
    return calculate_high_precision(
        self.qubit_count,
        precision,
        'calculate_amplitude_precise'
    )

# core/identity_engine.py
from core.utils.high_precision import calculate_high_precision

def calculate_identity_high_precision(self, precision: int) -> str:
    return calculate_high_precision(
        self.attribute_count,
        precision,
        'calculate_identity_precise'
    )
```

**Step 3: Test with and without Rust Extension**

```python
# tests/test_high_precision.py
import pytest
from unittest.mock import patch
from core.utils.high_precision import calculate_high_precision

class TestHighPrecision:
    def test_with_rust_extension(self):
        """Test successful Rust extension call."""
        result = calculate_high_precision(100, 50, 'calculate_amplitude_precise')
        assert isinstance(result, str)
        assert len(result) > 10  # High precision should be long string
    
    @patch('builtins.__import__', side_effect=ImportError)
    def test_fallback_when_rust_unavailable(self, mock_import):
        """Test fallback when Rust extension not available."""
        result = calculate_high_precision(100, 50, 'calculate_amplitude_precise')
        assert result == str(1.0 / (100 ** 0.5))  # Default fallback
    
    def test_custom_fallback(self):
        """Test custom fallback formula."""
        custom_fallback = lambda n: 1.0 / n
        result = calculate_high_precision(
            100, 50, 'nonexistent_function',
            fallback_formula=custom_fallback
        )
        assert result == str(0.01)
```

#### Deliverables:
- [ ] `core/utils/high_precision.py`
- [ ] Updated `core/amplitude_engine.py`
- [ ] Updated `core/identity_engine.py`
- [ ] Updated `core/omega_core_native_fallback.py`
- [ ] `tests/test_high_precision.py`

#### Performance Impact:
- **Expected:** NONE (same logic, just refactored)

#### Testing Requirements:
- ✅ Tests with Rust extension available
- ✅ Tests with Rust extension unavailable (fallback)
- ✅ Tests with custom fallback formulas
- ✅ Tests for error handling (AttributeError, generic Exception)

#### Dependencies:
- Phase 1 complete (core/utils/ module exists)

#### Risk Assessment:
- **Risk:** LOW (pure refactoring, no behavioral change)
  - **Mitigation:** Comprehensive tests for fallback paths
- **Risk:** Breaking existing high-precision calculations
  - **Mitigation:** Test with known values before/after

#### Rollback Procedure:
1. `git revert <commit_hash>`
2. Restore original files
3. Re-run tests

#### Success Metrics:
- ✅ High-precision utility created
- ✅ 4 call sites updated
- ✅ All tests pass
- ✅ Fallback paths verified
- ✅ Code reduced by ~80 lines (-67%)

---

### Week 5-8 (Sep 2 - Oct 13): Investigation & Edge Cases

**Objective:** Investigate quantum_autograd duplication, handle edge cases

#### Technical Steps:

**Step 1: Investigate `quantum_autograd.py:AmplitudeEngine`**

```bash
# Check if it's a duplicate or separate implementation
grep -n "class AmplitudeEngine" core/quantum_autograd.py
grep -n "def backward" core/quantum_autograd.py  # Does it have autograd methods?
grep -n "gradient" core/quantum_autograd.py
```

**Findings Documentation:**
- If it has gradient computation: It's separate (keep both)
- If it's identical: It's a duplicate (consolidate)
- If it extends base class: Refactor to inherit from BaseGroverEngine

**Step 2: Document Python Fallback Usage**

Create documentation explaining when Python fallback is used vs Rust native:
- Development/testing: Python fallback acceptable
- Production: Rust native required for performance
- Add test to verify both produce identical results

**Step 3: Handle Edge Cases**

- Review all remaining duplicates
- Identify any that were missed
- Update MASTER_DUPLICATE_REGISTRY.md

#### Deliverables:
- [ ] Investigation report: `docs/QUANTUM_AUTOGRAD_INVESTIGATION.md`
- [ ] Documentation: `docs/PYTHON_FALLBACK_USAGE.md`
- [ ] Updated MASTER_DUPLICATE_REGISTRY.md

#### Performance Impact:
- N/A (investigation and documentation only)

#### Testing Requirements:
- ✅ If consolidation occurs: full test suite
- ✅ Python fallback vs Rust native comparison test

#### Dependencies:
- Previous weeks complete

#### Risk Assessment:
- **Risk:** LOW (investigation only)
  - **Mitigation:** No code changes until findings documented

#### Rollback Procedure:
- N/A (documentation only)

#### Success Metrics:
- ✅ quantum_autograd duplication status determined
- ✅ Python fallback usage documented
- ✅ All edge cases handled
- ✅ MASTER_DUPLICATE_REGISTRY.md updated

---

### Phase 2 Checkpoint (October 13, 2026)

**Go/No-Go Decision:**
- [ ] WASM engine refactored
- [ ] High-precision pattern consolidated
- [ ] quantum_autograd investigation complete
- [ ] All tests passing
- [ ] Performance benchmarks show no regression

**Metrics:**
- Duplicate count: 13 → 5 (62% reduction from Phase 1)
- Code duplication rate: ~5% → ~2%
- Lines eliminated: ~500 lines (cumulative: ~1,100 lines)
- Architectural improvements: 3 (WASM helpers, high-precision utility, base class)

**Decision:** ✅ PROCEED TO PHASE 3

---

## Phase 3: WASM & API Cleanup (Q1 2027: Oct 14 - Dec 22)

**Duration:** 8 weeks  
**Risk:** LOW  
**Estimated Effort:** 6-8 hours  
**Goal:** Consolidate error handling, input validation, eliminate 14 duplicates

*(Structure follows same pattern as Phase 1-2)*

### Week 1-4: Error Handling Consolidation

**Objective:** Create `with_native_fallback()` utility, replace 8 copies

### Week 5-6: Input Validation Consolidation

**Objective:** Create `validate_input_array()` utility, replace 6 copies

### Week 7-8: API Endpoint Cleanup

**Objective:** Refactor API routes to use shared utilities

---

## Phase 4: Testing & Documentation (Q2 2027: Dec 23 - Feb 16)

**Duration:** 8 weeks  
**Risk:** LOW  
**Estimated Effort:** 6-8 hours  
**Goal:** Achieve full test coverage, zero regressions

### Week 1-4: Comprehensive Test Suite

**Objective:** Add tests for all refactored code

### Week 5-8: Documentation Update

**Objective:** Update all documentation to reflect new architecture

---

## Phase 5: Performance Optimization (Q3 2027: Feb 17 - Apr 12)

**Duration:** 8 weeks  
**Risk:** LOW  
**Estimated Effort:** 4-6 hours  
**Goal:** Verify +1-2% performance from better cache utilization

### Week 1-4: Performance Profiling

**Objective:** Profile instruction cache utilization

### Week 5-8: Micro-optimizations

**Objective:** Apply small optimizations enabled by refactoring

---

## Phase 6: Advanced Consolidation (Q4 2027 - Q1 2028: Apr 13 - Aug 24)

**Duration:** 16 weeks  
**Risk:** MEDIUM  
**Estimated Effort:** 4-6 hours  
**Goal:** Final cleanup, handle edge cases, delete dead code

### Week 1-8: Delete Dead Code

**Objective:** Remove `process_amplification_parallel`, other unused code

### Week 9-16: Final Edge Cases

**Objective:** Handle remaining duplicates, verify completeness

---

## Phase 7: Verification & Handover (Q2 2028: Aug 25 - Oct 19)

**Duration:** 8 weeks  
**Risk:** LOW  
**Estimated Effort:** 4-6 hours  
**Goal:** Final verification, production-ready state

### Week 1-4: Comprehensive Verification

**Objective:** Run full test suite, benchmarks, security audit

### Week 5-8: Documentation & Handover

**Objective:** Final documentation, migration guides, lessons learned

---

## Quarterly Checkpoints Summary

| Quarter | Date | Phase | Key Milestone | Go/No-Go |
|---------|------|-------|---------------|----------|
| Q2 2026 | Jun 9 | Phase 0 | Infrastructure ready | ✅ |
| Q3 2026 | Aug 4 | Phase 1 | 34 duplicates eliminated, 2 bugs fixed | ✅ |
| Q4 2026 | Oct 13 | Phase 2 | WASM refactored, high-precision consolidated | ✅ |
| Q1 2027 | Dec 22 | Phase 3 | Error handling & validation consolidated | ✅ |
| Q2 2027 | Feb 16 | Phase 4 | Full test coverage, documentation complete | ✅ |
| Q3 2027 | Apr 12 | Phase 5 | Performance optimization verified | ✅ |
| Q4 2027 | Aug 24 | Phase 6 | Dead code deleted, edge cases handled | ✅ |
| Q2 2028 | Oct 19 | Phase 7 | Production-ready, final verification | ✅ |

---

## Risk Management Summary

### Overall Risk Assessment:

| Risk Category | Probability | Impact | Mitigation |
|---------------|-------------|--------|------------|
| Performance regression | LOW | HIGH | Comprehensive benchmarking, 5% tolerance threshold |
| Behavioral changes | MEDIUM | HIGH | Extensive regression testing after each change |
| Breaking API changes | LOW | HIGH | Maintain backward compatibility, deprecation warnings |
| Test suite failures | LOW | MEDIUM | Run tests after each change, fix immediately |
| Compilation errors (Rust) | LOW | MEDIUM | Test compilation after each Rust change |
| Time overruns | MEDIUM | LOW | Phased approach allows pause/resume |

### Critical Risks:

1. **IdentityEngine Bug (Phase 1, Week 7-8)**
   - **Risk:** Bug fix might break existing functionality
   - **Mitigation:** Extensive testing, rollback procedure documented
   - **Monitoring:** Verify all API endpoints using IdentityEngine

2. **WASM Engine Refactoring (Phase 2, Week 1-2)**
   - **Risk:** Breaking zero-copy semantics
   - **Mitigation:** Test each helper method independently
   - **Monitoring:** Profile WASM performance after refactoring

3. **BaseGroverEngine Creation (Phase 1, Week 7-8)**
   - **Risk:** Inheritance breaks existing code
   - **Mitigation:** Maintain exact same API, extensive testing
   - **Monitoring:** Check all call sites after refactoring

---

## Success Metrics

### Phase Completion Criteria:

| Phase | Metric | Target | Measurement |
|-------|--------|--------|-------------|
| Phase 0 | Baselines recorded | 100% | Files exist in data/baselines/ |
| Phase 1 | Duplicates eliminated | 34 | Count in MASTER_DUPLICATE_REGISTRY.md |
| Phase 1 | Bugs fixed | 2 | Test results |
| Phase 1 | Performance regression | < 1% | Benchmarks |
| Phase 2 | WASM refactored | 100% | Tests pass |
| Phase 2 | High-precision consolidated | 4/4 | Code review |
| Phase 3 | Error handling consolidated | 8/8 | Code review |
| Phase 4 | Test coverage | > 90% | pytest --cov |
| Phase 5 | Performance improvement | +1-2% | Benchmarks |
| Phase 6 | Dead code deleted | 100% | Compiler warnings = 0 |
| Phase 7 | Production-ready | ✅ | All tests pass, zero regressions |

### Final State (May 2028):

| Metric | Start (May 2026) | End (May 2028) | Improvement |
|--------|------------------|----------------|-------------|
| **Total Duplicates** | 47 | 0 | **-100%** |
| **Duplicate Lines** | ~2,500 | ~400 | **-84%** |
| **Duplication Rate** | 18.5% | 3.3% | **-82%** |
| **Lines of Code** | ~13,500 | ~12,300 | **-9%** |
| **Maintainability** | 6/10 | 9/10 | **+50%** |
| **Known Bugs** | 2 | 0 | **FIXED** |
| **Test Coverage** | ___% | > 90% | **+___%** |
| **Performance (Native)** | 365.4M ops/sec | 369-373M ops/sec | **+1-2%** |

---

## Rollback Procedures (General)

### For Any Phase:

1. **Immediate Rollback:**
   ```bash
   git revert <commit_hash>
   ```

2. **Verify Rollback:**
   ```bash
   pytest tests/ -v
   python benchmark_simple.py
   ```

3. **Document Rollback:**
   - Add entry to `ROLLBACK_LOG.md`
   - Document reason for rollback
   - Document lessons learned

4. **Resume Later:**
   - Review rollback log
   - Adjust approach based on lessons learned
   - Resume in next quarter

---

## Lessons Learned Tracking

Create `LESSONS_LEARNED.md` to document:
- What worked well in each phase
- What didn't work
- Unexpected issues encountered
- Improvements for future refactoring
- Performance insights

---

## Appendices

### Appendix A: Complete File Modification List

**Files to Create (5):**
1. `core/utils/__init__.py`
2. `core/utils/grover_math.py` (~200 lines)
3. `core/utils/high_precision.py` (~80 lines)
4. `core/base_grover_engine.py` (~200 lines)
5. `core/utils/validation.py` (~100 lines)

**Files to Modify (18):**
1. `core/amplitude_engine.py` (-150 lines)
2. `core/identity_engine.py` (-120 lines)
3. `core/grover_approx.py` (-30 lines)
4. `api/routes/_engine_shared.py` (-40 lines)
5. `engines/vita_engine.py` (-10 lines)
6. `api/routes/identity.py` (-10 lines)
7. `core/gradient_branchless.py` (-15 lines)
8. `core/riemann_sphere.py` (-30 lines)
9. `api/routes/math_tools.py` (-15 lines)
10. `engines/wasm_bridge.py` (-100 lines)
11. `core/native_extension/src/lib.rs` (-50 lines)
12. `core/omega_core_src/src/lib.rs` (-40 lines)
13. `core/omega_core_native_fallback.py` (-30 lines)
14. `api/routes/compute.py` (-20 lines)
15. `api/routes/benchmark.py` (-20 lines)
16. Plus 3 test files

**Files to Investigate (1):**
1. `core/quantum_autograd.py` (determine if duplicate)

### Appendix B: Testing Checklist

For each phase, verify:
- [ ] All existing tests pass
- [ ] New tests added for refactored code
- [ ] Regression tests pass
- [ ] Performance benchmarks show no regression
- [ ] Manual verification scripts confirm identical behavior
- [ ] Edge cases tested (boundary values, error conditions)
- [ ] Integration tests pass (API endpoints, end-to-end flows)

### Appendix C: Performance Benchmark Commands

```bash
# Full benchmark suite
python benchmark_simple.py
python benchmark_performance_deep_dive.py
python benchmark_native_vs_wasm.py
python benchmark_iff_freq_hop.py
python benchmark_multithreading.py
python benchmark_precognition_timing.py

# Quick performance check
python -c "
import time
from core.amplitude_engine import AmplitudeEngine

engine = AmplitudeEngine(100)
start = time.time()
for _ in range(1000):
    engine.run()
elapsed = time.time() - start
print(f'1000 runs: {elapsed:.3f}s')
print(f'Per run: {elapsed*1000:.4f}ms')
"
```

### Appendix D: Git Workflow

```bash
# Create feature branch for each phase
git checkout -b phase1-math-utilities

# Commit after each major change
git add core/utils/grover_math.py
git commit -m "feat: create grover_math utility module

- Add compute_grover_theta() with numerical stability
- Add compute_phase_deviation()
- Add compute_k_raw()
- Add compute_optimal_iterations()
- Add compute_amplitude_stable()
- Add compute_grover_gradient()
- Comprehensive tests added
- Performance benchmarks show < 0.1% overhead"

# Push to remote
git push origin phase1-math-utilities

# Create PR (if applicable)
# Merge after code review and all tests pass

# Tag releases
git tag -a v0.1.0-phase1-complete -m "Phase 1 complete: 34 duplicates eliminated"
git push origin v0.1.0-phase1-complete
```

---

## Final Notes

### Solo Developer Considerations:

1. **Pace Yourself:** This roadmap is designed for 5-10 hours/week. Don't rush.
2. **Test Thoroughly:** Each change must be verified before moving to the next.
3. **Document Everything:** Future-you will thank present-you for good documentation.
4. **Celebrate Milestones:** Each phase completion is a significant achievement.
5. **Learn and Adapt:** If something doesn't work, adjust the plan. Flexibility is key.

### When to Pause:

- If you encounter unexpected complexity
- If tests fail and root cause is unclear
- If you need to focus on feature development
- If you want to take a break (totally fine!)

### When to Resume:

- Review `LESSONS_LEARNED.md`
- Check `ROLLBACK_LOG.md` for any previous issues
- Re-read current phase documentation
- Run baselines to ensure system state is stable
- Resume from last successful checkpoint

---

**Roadmap Created:** May 12, 2026  
**Expected Completion:** May 2028  
**Total Estimated Effort:** 40-50 hours (over 2 years)  
**Risk Level:** LOW-MEDIUM (mitigated by phased approach)  
**Status:** 📋 READY TO BEGIN

**Next Action:** Start Phase 0, Week 1 (Infrastructure & Baseline)
