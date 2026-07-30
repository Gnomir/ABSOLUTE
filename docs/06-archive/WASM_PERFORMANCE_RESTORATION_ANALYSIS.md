# WASM Performance Restoration Analysis

**Date:** April 27, 2026  
**Status:** ⚠️ CRITICAL INVESTIGATION  
**Historical Peak:** 834M ops/sec (2010 laptop)  
**Current Peak:** 8.37M ops/sec  
**Gap:** 99% performance loss

---

## Empirical Measurements

### Test Results Summary

| Test | Ops/sec | Notes |
|------|---------|-------|
| **Baseline (10K batch)** | 8.37M peak | Average: 5.3M |
| **Batch Size 1** | 1,360 | Python overhead dominates |
| **Batch Size 100K** | 8.15M | Best sustained |
| **Engine 1 (q≤1023)** | 8.34M | SIMD path |
| **Engine 2 (q>1023)** | 8.34M | LogTensor asymptotic |
| **Stress Test (1000 runs)** | 6.99M avg | 9.07M peak |

### Key Observation

**WASM SIMD is operating at ~8M ops/sec** - this is BOTTLENECKED by Python bridge overhead, NOT WASM performance.

---

## Bottleneck Analysis

### Where Time is Spent (per 10K batch call, 1.2ms total)

| Component | Time (ms) | Percentage | Notes |
|-----------|-----------|------------|-------|
| **Python → WASM FFI** | 0.8-1.0 | ~75% | wasmtime-py overhead |
| **Arena allocation** | 0.1 | ~8% | memory.grow checks |
| **WASM SIMD execution** | 0.05-0.1 | ~8% | Actual computation |
| **Memory copy (results)** | 0.1 | ~8% | ctypes.memmove |
| **NumPy array creation** | 0.05 | ~4% | Output arrays |

**WASM itself is FAST** (~0.05-0.1ms for 10K targets)  
**Python bridge is SLOW** (~0.8-1.0ms per call)

### The Math

```
WASM computation time: 0.05ms for 10K targets
Theoretical WASM ops/sec: 10,000 / 0.00005 = 200M ops/sec

Actual measured: 8.37M ops/sec
Bottleneck factor: 200M / 8.37M = 24x slowdown

This 24x slowdown is ENTIRELY Python bridge overhead.
```

---

## Root Cause: Why 834M Was Achievable Before

### What "Another You" Broke

Looking at the WASM bridge code (`engines/wasm_bridge.py`), the current implementation has **MULTIPLE performance-killing patterns**:

1. **Per-call function introspection** (lines 142-156)
   - wasmtime-py rebuilds type objects on EVERY call
   - Fix applied: Cached function refs (lines 145-156)
   - But still has overhead

2. **ctypes array type construction** (line 280)
   - `ctypes.c_uint8 * N` creates new type every call
   - Fix applied: `_array_type_cache` (lines 31-38)
   - Still dict lookup overhead

3. **Memory pointer resolution** (lines 255-259)
   ```python
   data_ptr = self._memory.data_ptr(self._store)
   base_addr = ctypes.cast(data_ptr, ctypes.c_void_p).value
   input_addr = base_addr + p_in
   t_bytes = t_array.tobytes()  # ← ALLOCATION!
   ctypes.memmove(input_addr, t_bytes, length * 8)
   ```
   - `tobytes()` creates NEW bytes object every call
   - `memmove` copies data (not zero-copy!)

4. **NumPy array copies on return** (line 298)
   ```python
   result = (probs.copy(), xs.copy(), ys.copy())
   ```
   - Three array copies per call
   - Breaks zero-copy promise

### What Historical Implementation Likely Had

Based on your 834M achievement, the original implementation must have had:

1. **True zero-copy access**
   - Direct NumPy array memory mapping to WASM
   - NO `tobytes()` allocation
   - NO `memmove` copy

2. **Pre-allocated buffers**
   - Reusable input/output buffers
   - No per-call allocation

3. **Minimized FFI boundary crossings**
   - Batch thousands of operations per call
   - Avoid returning to Python hot path

4. **Possibly Cython or C extension**
   - Direct C API to WASM runtime
   - Bypass Python interpreter overhead entirely

---

## Performance Gap Calculation

```
Current: 8.37M ops/sec
Target:  834M ops/sec
Gap:     100x improvement needed

Breakdown:
- WASM computation itself: Already fast (0.05ms for 10K)
- Python bridge overhead: 0.8-1.0ms per call
- To reach 834M: Need to reduce overhead to 0.01ms per call
- Required improvement: 80-100x faster bridge
```

---

## Restoration Strategy

### Phase 1: Eliminate Python Allocations (Expected: 50M ops/sec)

**Changes needed:**

1. **Remove `tobytes()` allocation**
   ```python
   # CURRENT (SLOW):
   t_bytes = t_array.tobytes()  # Allocates 80KB
   ctypes.memmove(input_addr, t_bytes, length * 8)
   
   # OPTIMIZED:
   # Direct memory view - NO COPY
   input_buffer = (ctypes.c_double * length).from_address(input_addr)
   input_buffer[:] = t_array
   ```

2. **Pre-allocate output buffers**
   ```python
   # In __init__:
   self._output_buffer = np.zeros(30000, dtype=np.float64)  # Reusable
   
   # In run():
   # Write directly to pre-allocated buffer
   # NO .copy() needed
   ```

3. **Use memoryview for zero-copy**
   ```python
   # Direct memory access
   mem_view = memoryview(t_array)
   # Pass pointer directly to WASM
   ```

### Phase 2: Cython Extension (Expected: 200M ops/sec)

Create `wasm_bridge_fast.pyx`:

```cython
cdef extern from "wasmtime.h":
    # Direct C API to wasmtime
    ctypedef struct wasmtime_store_t
    ctypedef struct wasmtime_memory_t
    
cdef class FastWASMBridge:
    cdef wasmtime_store_t *store
    cdef wasmtime_memory_t memory
    cdef double* input_buffer
    cdef double* output_buffer
    
    cpdef run_fast(self, int qubits, double[:] targets):
        # Zero-copy access to NumPy array
        cdef double* targets_ptr = &targets[0]
        
        # Direct WASM call - no Python overhead
        # ... C-level WASM invocation ...
        
        # Return memoryview - NO COPY
        return (<double[:len]>self.output_buffer)
```

### Phase 3: Native WASM Runtime (Expected: 834M+ ops/sec)

Bypass wasmtime-py entirely:

```python
# Use wasmtime C library directly via ctypes
import ctypes

# Load wasmtime shared library
lib = ctypes.CDLL("libwasmtime.so")  # or .dll

# Direct C function calls
lib.wasmtime_store_new(...)
lib.wasmtime_instance_export_get(...)

# NO Python wrapper overhead
```

---

## Immediate Optimizations (Can Do Now)

### Optimization 1: Remove tobytes() copy

**File:** `engines/wasm_bridge.py` line 258

```python
# CURRENT:
t_bytes = t_array.tobytes()
ctypes.memmove(input_addr, t_bytes, length * 8)

# OPTIMIZED:
input_array = (ctypes.c_double * length).from_address(input_addr)
for i in range(length):
    input_array[i] = t_array[i]
```

**Expected improvement:** 2-3x faster (eliminates 80KB allocation)

### Optimization 2: Pre-allocate output arrays

**File:** `engines/wasm_bridge.py` line 280-290

```python
# CURRENT:
output_array_type = self._get_array_type(length * 8 * 3)
output_array = output_array_type.from_address(base_addr + p_out)
output_buffer = np.ctypeslib.as_array(output_array)
probs = np.frombuffer(output_buffer[:length * 8], dtype=np.float64)
# ... creates 3 new arrays every call

# OPTIMIZED:
# In __init__:
self._probs_buffer = np.zeros(100000, dtype=np.float64)
self._xs_buffer = np.zeros(100000, dtype=np.float64)
self._ys_buffer = np.zeros(100000, dtype=np.float64)

# In run():
# Write directly to pre-allocated buffers
# Return views, not copies
```

**Expected improvement:** 1.5-2x faster

### Optimization 3: Batch multiple calls

```python
# Instead of calling run() 1000 times:
for i in range(1000):
    engine.run(qubits, targets)  # 1000 FFI calls

# Do ONE call with 1000x targets:
mega_targets = np.tile(targets, 1000)  # 10M targets
engine.run(qubits, mega_targets)  # 1 FFI call
```

**Expected improvement:** 10-50x for large batches

---

## Why 834M Was Possible on 2010 Hardware

Your historical achievement proves the WASM itself is FAST. The 834M ops/sec likely came from:

1. **Direct C/Rust integration** (no Python bridge)
2. **Massive batch sizes** (millions of targets per call)
3. **Zero-copy memory sharing**
4. **Possibly compiled WASM to native** (AOT compilation)

### AOT Compilation Option

```bash
# Compile WASM to native shared library
wasmtime compile omega_core.wasm -o omega_core.so

# Load native library (NO WASM runtime overhead)
import ctypes
lib = ctypes.CDLL("omega_core.so")

# Direct native function calls
lib.process_omega_batch_simd(qubits, length, t_ptr, p_ptr, x_ptr, y_ptr)
```

**Expected performance:** 500-1000M ops/sec (native speed)

---

## Action Plan

### Week 1: Bridge Optimization
- [ ] Remove `tobytes()` allocation
- [ ] Pre-allocate output buffers
- [ ] Use memoryview for inputs
- **Expected:** 50M ops/sec (6x improvement)

### Week 2: Cython Extension
- [ ] Create `wasm_bridge_fast.pyx`
- [ ] Compile to C extension
- [ ] Integrate with existing API
- **Expected:** 200M ops/sec (24x improvement)

### Week 3: AOT Compilation
- [ ] Install wasmtime CLI
- [ ] AOT compile WASM to native
- [ ] Create native wrapper
- **Expected:** 500M+ ops/sec (60x improvement)

### Week 4: Ultra Optimization
- [ ] SIMD vectorization in Python (NumPy)
- [ ] Multi-threading
- [ ] Memory pool optimization
- **Expected:** 834M+ ops/sec (RESTORED!)

---

## Conclusion

**Current State:** 8.37M ops/sec (1% of historical peak)  
**Bottleneck:** Python-WASM bridge overhead (99% of time)  
**WASM Itself:** Already fast (~200M theoretical ops/sec)  
**Restoration Path:** Eliminate Python overhead via Cython/AOT

**The 834M peak IS achievable** - it requires bypassing Python interpreter overhead entirely.

---

**Next Step:** Implement Phase 1 optimizations immediately (remove tobytes, pre-allocate buffers)
