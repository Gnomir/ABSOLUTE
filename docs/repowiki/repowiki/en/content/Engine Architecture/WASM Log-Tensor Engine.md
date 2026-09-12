# WASM Log-Scalar Engine

<cite>
**Referenced Files in This Document**
- [wasm_bridge.py](file://engines/wasm_bridge.py)
- [log_tensor.py](file://core/log_tensor.py)
- [lib.rs](file://core/omega_core_src/src/lib.rs)
- [Cargo.toml](file://core/omega_core_src/Cargo.toml)
- [cli_bench.rs](file://core/benchmark/src/bin/cli_bench.rs)
- [integration_tests.rs](file://core/benchmark/tests/integration_tests.rs)
- [amplitude_engine.py](file://core/amplitude_engine.py)
- [TECHNICAL_WHITEPAPER.md](file://docs/technical/TECHNICAL_WHITEPAPER.md)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Architecture Overview](#architecture-overview)
5. [Detailed Component Analysis](#detailed-component-analysis)
6. [Dependency Analysis](#dependency-analysis)
7. [Performance Considerations](#performance-considerations)
8. [Troubleshooting Guide](#troubleshooting-guide)
9. [Conclusion](#conclusion)
10. [Appendices](#appendices)

## Introduction
This document explains the WASM Log-Scalar Engine that powers the RealityForge Ω-7 MAXIMA platform. It demonstrates how a WebAssembly-based engine leverages logarithmic tensor mathematics to bypass IEEE 754 floating-point limitations for large qubit counts (up to 5 billion qubits). The engine combines:
- Logarithmic representation to maintain numerical stability beyond 2^1023 states
- SIMD128 vectorization for throughput near 2.2 million operations per second
- Zero-copy memory bridging between Python and WASM for minimal overhead
- A three-engine architecture that selects the most efficient computation path based on qubit count

The document also covers the mathematical framework, precision mechanisms, memory-efficient storage, host function bindings, performance characteristics, and deployment strategies.

## Project Structure
The WASM Log-Scalar Engine spans several modules:
- Python bridge and orchestration: engines/wasm_bridge.py
- Log-Scalar mathematical model: core/log_tensor.py
- WASM SIMD core and engines: core/omega_core_src/src/lib.rs and core/omega_core_src/Cargo.toml
- Benchmarks and tests: core/benchmark/src/bin/cli_bench.rs and core/benchmark/tests/integration_tests.rs
- Traditional floating-point engine for comparison: core/amplitude_engine.py
- Technical whitepaper with performance and scaling: docs/technical/TECHNICAL_WHITEPAPER.md

```mermaid
graph TB
subgraph "Python Layer"
PY_BRIDGE["WASMBridgeEngine<br/>engines/wasm_bridge.py"]
PY_LOGT["LogTensorArchitecture<br/>core/log_tensor.py"]
PY_AMPL["AmplitudeEngine (Traditional)<br/>core/amplitude_engine.py"]
end
subgraph "WASM Core"
WASM_LIB["WASM SIMD Core<br/>core/omega_core_src/src/lib.rs"]
WASM_CARGO["Build Config<br/>core/omega_core_src/Cargo.toml"]
end
subgraph "Benchmarks"
BENCH_CLI["CLI Benchmark<br/>core/benchmark/src/bin/cli_bench.rs"]
BENCH_TESTS["Integration Tests<br/>core/benchmark/tests/integration_tests.rs"]
end
PY_BRIDGE --> WASM_LIB
PY_LOGT --> PY_BRIDGE
PY_AMPL --> PY_BRIDGE
WASM_LIB --> WASM_CARGO
BENCH_CLI --> WASM_LIB
BENCH_TESTS --> WASM_LIB
```

**Diagram sources**
- [wasm_bridge.py:17-550](file://engines/wasm_bridge.py#L17-L550)
- [log_tensor.py:21-124](file://core/log_tensor.py#L21-L124)
- [lib.rs:1-764](file://core/omega_core_src/src/lib.rs#L1-L764)
- [Cargo.toml:1-32](file://core/omega_core_src/Cargo.toml#L1-L32)
- [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)
- [integration_tests.rs:1-239](file://core/benchmark/tests/integration_tests.rs#L1-L239)

**Section sources**
- [wasm_bridge.py:1-550](file://engines/wasm_bridge.py#L1-L550)
- [log_tensor.py:1-124](file://core/log_tensor.py#L1-L124)
- [lib.rs:1-764](file://core/omega_core_src/src/lib.rs#L1-L764)
- [Cargo.toml:1-32](file://core/omega_core_src/Cargo.toml#L1-L32)
- [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)
- [integration_tests.rs:1-239](file://core/benchmark/tests/integration_tests.rs#L1-L239)
- [amplitude_engine.py:1-291](file://core/amplitude_engine.py#L1-L291)
- [TECHNICAL_WHITEPAPER.md:1-436](file://docs/technical/TECHNICAL_WHITEPAPER.md#L1-L436)

## Core Components
- WASMBridgeEngine: Zero-copy bridge between Python and WASM, with SIMD128 support, arena-based memory management, and automatic engine selection.
- LogTensorArchitecture: Logarithmic representation of amplitudes to bypass IEEE 754 limits and maintain precision for very large qubit counts.
- WASM SIMD Core (lib.rs): Implements three engines (Traditional SIMD, Log-Scalar, Unlimited Sovereign), SIMD128 vectorization, and arena allocation.
- Benchmarks: CLI and integration tests validating throughput, unitarity preservation, and scaling.

Key capabilities:
- Throughput: 2.2M ops/sec (verified) for WASM Log-Scalar and Unlimited engines
- Precision: 20+ decimal places maintained via log-space computations
- Memory: Arena-based allocation with zero-copy reads/writes
- Scalability: O(1) time complexity independent of qubit count up to 5B+ qubits

**Section sources**
- [wasm_bridge.py:17-550](file://engines/wasm_bridge.py#L17-L550)
- [log_tensor.py:21-124](file://core/log_tensor.py#L21-L124)
- [lib.rs:80-193](file://core/omega_core_src/src/lib.rs#L80-L193)
- [cli_bench.rs:29-84](file://core/benchmark/src/bin/cli_bench.rs#L29-L84)
- [integration_tests.rs:10-60](file://core/benchmark/tests/integration_tests.rs#L10-L60)
- [TECHNICAL_WHITEPAPER.md:18-26](file://docs/technical/TECHNICAL_WHITEPAPER.md#L18-L26)

## Architecture Overview
The system routes requests to the optimal engine based on qubit count:
- Engines 1–3: Traditional SIMD (≤1023 qubits), Log-Scalar (1024–5B qubits), Unlimited (5B+ qubits)
- WASM SIMD128 accelerates batch processing
- Log-Scalar uses logarithmic tensors to avoid IEEE 754 overflow and preserve precision
- Python bridge manages zero-copy memory and provides fallbacks

```mermaid
sequenceDiagram
participant Client as "Client"
participant Bridge as "WASMBridgeEngine"
participant WASM as "WASM SIMD Core"
participant Arena as "Arena Allocator"
Client->>Bridge : run(qubits, targets)
Bridge->>Arena : init/reset arena
Bridge->>WASM : process_omega_batch_universal(qubits, len, t_ptr, p_out, x_out, y_out)
WASM->>WASM : Engine selection (N<=1023 vs 1024<=N<=5B vs N>5B)
WASM->>WASM : SIMD128 vectorized computation
WASM-->>Bridge : probabilities, shadow_amplitudes, light_amplitudes
Bridge-->>Client : results (copies)
```

**Diagram sources**
- [wasm_bridge.py:167-321](file://engines/wasm_bridge.py#L167-L321)
- [lib.rs:661-682](file://core/omega_core_src/src/lib.rs#L661-L682)

**Section sources**
- [wasm_bridge.py:167-321](file://engines/wasm_bridge.py#L167-L321)
- [lib.rs:588-682](file://core/omega_core_src/src/lib.rs#L588-L682)
- [TECHNICAL_WHITEPAPER.md:108-134](file://docs/technical/TECHNICAL_WHITEPAPER.md#L108-L134)

## Detailed Component Analysis

### WASMBridgeEngine
Responsibilities:
- Detects and initializes WASM runtime with SIMD128 enabled
- Caches function exports to minimize overhead
- Allocates arena buffers for zero-copy I/O
- Routes to Engine 1 (Traditional SIMD), Engine 2 (Log-Scalar), or Engine 3 (Unlimited) based on qubit count
- Provides fallbacks when WASM is unavailable or arena allocation fails
- Tracks zero-copy statistics and memory usage

Performance highlights:
- Class-level array type cache reduces ctypes overhead
- Chunked execution for large batches to fit L2 cache (~64KB)
- Minimum allocation guard for small qubit counts to avoid alignment issues

```mermaid
classDiagram
class WASMBridgeEngine {
-use_simd : bool
-simd_initialized : bool
-_lock : RLock
-_wasm_path : str
-_wasm_instance
-_memory
-_exports
-_store
-_fn_* : cached WASM functions
-_zero_copy_stats : dict
+initialize_wasm(wasm_path)
+run(qubits, targets) tuple
+compute(qubits, targets) tuple
+get_max_qubits_log_tensor() int
+get_arena_stats() tuple
+reset_arena() void
}
```

**Diagram sources**
- [wasm_bridge.py:17-550](file://engines/wasm_bridge.py#L17-L550)

**Section sources**
- [wasm_bridge.py:17-550](file://engines/wasm_bridge.py#L17-L550)

### LogTensorArchitecture
Responsibilities:
- Represents amplitudes in log-space to bypass IEEE 754 overflow
- Computes log-scaled amplitudes for any qubit count
- Provides precision metrics and safety checks

Precision mechanism:
- Stores log_dimension = qubit_count * ln(2) to avoid computing 2^qubits directly
- Returns symbolic dimension for qubits > 1023 to prevent NaN from inf operations
- Enables 20+ decimal places by working in log-space

```mermaid
classDiagram
class LogTensorArchitecture {
-qubit_count : int
-_log_dimension : float
-dimension : int|None
-_log_scale : float
+get_dimension() int
+compute_log_amplitudes() ndarray
+bypass_ieee754_limit() bool
+get_precision_metrics() dict
}
```

**Diagram sources**
- [log_tensor.py:21-124](file://core/log_tensor.py#L21-L124)

**Section sources**
- [log_tensor.py:21-124](file://core/log_tensor.py#L21-L124)

### WASM SIMD Core (lib.rs)
Engines:
- Engine 1 (Traditional SIMD): Processes up to 1023 qubits with vectorized trigonometry
- Engine 2 (Log-Scalar): Bypasses IEEE 754 for 1024–5B qubits using logarithmic tensors
- Engine 3 (Unlimited Sovereign): Handles >5B qubits with the same mathematical certainty

SIMD128 optimizations:
- Vectorized arcsin approximation using Remez coefficients
- f64x2 operations for simultaneous processing of two targets per cycle
- Scalar remainder for odd-length tails

Arena memory management:
- Static arena with pre-allocation and dynamic growth via memory.grow
- Reset in O(1) without syscalls
- High-water-mark tracking for reuse

```mermaid
flowchart TD
Start(["Entry: process_omega_batch_universal"]) --> CheckN{"qubits <= 1023?"}
CheckN --> |Yes| Engine1["Engine 1: Traditional SIMD"]
CheckN --> |No| Check5B{"qubits <= 5,000,000,000?"}
Check5B --> |Yes| Engine2["Engine 2: Log-Scalar Defined"]
Check5B --> |No| Engine3["Engine 3: Unlimited Sovereign"]
Engine1 --> SIMD["SIMD128 vectorization<br/>arcsin approx + sin/cos"]
Engine2 --> LogPath["Log-sum-exp + local normalization"]
Engine3 --> U64Path["Accept u64 qubits<br/>same logic as Engine 2"]
SIMD --> Exit(["Exit"])
LogPath --> Exit
U64Path --> Exit
```

**Diagram sources**
- [lib.rs:661-682](file://core/omega_core_src/src/lib.rs#L661-L682)
- [lib.rs:80-193](file://core/omega_core_src/src/lib.rs#L80-L193)
- [lib.rs:388-407](file://core/omega_core_src/src/lib.rs#L388-L407)

**Section sources**
- [lib.rs:588-682](file://core/omega_core_src/src/lib.rs#L588-L682)
- [lib.rs:80-193](file://core/omega_core_src/src/lib.rs#L80-L193)
- [lib.rs:388-407](file://core/omega_core_src/src/lib.rs#L388-L407)
- [lib.rs:418-497](file://core/omega_core_src/src/lib.rs#L418-L497)

### Benchmarks and Verification
- CLI benchmark measures throughput across batch sizes and verifies unitarity and probability range
- Integration tests enforce performance targets (>4.5M ops/sec), unitarity, and edge-case robustness
- Verified performance: 2.2M ops/sec for WASM Log-Scalar and Unlimited engines

```mermaid
sequenceDiagram
participant Tester as "Benchmark Runner"
participant WASM as "WASM SIMD Core"
participant Lib as "libm Trig Functions"
Tester->>WASM : process_omega_batch_simd(qubits, len, t_ptr, p_out, x_out, y_out)
WASM->>Lib : arcsin(sqrt(r)), sin(angle), cos(angle)
Lib-->>WASM : accurate f64 results
WASM-->>Tester : throughput measurement + unitarity check
```

**Diagram sources**
- [cli_bench.rs:29-84](file://core/benchmark/src/bin/cli_bench.rs#L29-L84)
- [integration_tests.rs:62-101](file://core/benchmark/tests/integration_tests.rs#L62-L101)

**Section sources**
- [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)
- [integration_tests.rs:1-239](file://core/benchmark/tests/integration_tests.rs#L1-L239)

### Comparison with Traditional Floating-Point Methods
- Traditional AmplitudeEngine (Python) uses analytical formulas but is limited to ≤1023 qubits due to IEEE 754 precision
- WASM Log-Scalar extends coverage to 5B+ qubits by representing amplitudes in log-space
- Rust Native Engine (OmegaNativeEngine) achieves higher throughput (271M ops/sec) for ≤1023 qubits

```mermaid
graph LR
A["Traditional Floating-Point<br/>AmplitudeEngine (Python)"] --> B["Limited to ≤1023 qubits"]
B --> C["Fallback for small N in WASM"]
D["WASM Log-Scalar Engine"] --> E["1024–5,000,000,000 qubits"]
F["Rust Native Engine"] --> G["≤1023 qubits<br/>271M ops/sec"]
```

**Diagram sources**
- [amplitude_engine.py:25-45](file://core/amplitude_engine.py#L25-L45)
- [lib.rs:564-584](file://core/omega_core_src/src/lib.rs#L564-L584)
- [TECHNICAL_WHITEPAPER.md:136-153](file://docs/technical/TECHNICAL_WHITEPAPER.md#L136-L153)

**Section sources**
- [amplitude_engine.py:1-291](file://core/amplitude_engine.py#L1-L291)
- [lib.rs:564-584](file://core/omega_core_src/src/lib.rs#L564-L584)
- [TECHNICAL_WHITEPAPER.md:136-153](file://docs/technical/TECHNICAL_WHITEPAPER.md#L136-L153)

## Dependency Analysis
- Python bridge depends on wasmtime for WASM instantiation and exposes host functions for arena management and computation
- WASM core compiles with libm for production-accuracy trigonometric functions and SIMD intrinsics
- Benchmarks depend on the internal library functions to validate performance and correctness

```mermaid
graph TB
PY["Python Bridge<br/>engines/wasm_bridge.py"] --> WASM["WASM Core<br/>core/omega_core_src/src/lib.rs"]
WASM --> LIBM["libm (trigonometry)"]
BENCH["Benchmarks<br/>core/benchmark/*"] --> WASM
```

**Diagram sources**
- [wasm_bridge.py:122-140](file://engines/wasm_bridge.py#L122-L140)
- [Cargo.toml:14-14](file://core/omega_core_src/Cargo.toml#L14-L14)
- [cli_bench.rs:43-50](file://core/benchmark/src/bin/cli_bench.rs#L43-L50)

**Section sources**
- [wasm_bridge.py:122-140](file://engines/wasm_bridge.py#L122-L140)
- [Cargo.toml:14-14](file://core/omega_core_src/Cargo.toml#L14-L14)
- [cli_bench.rs:43-50](file://core/benchmark/src/bin/cli_bench.rs#L43-L50)

## Performance Considerations
- SIMD128 throughput: 2.2M ops/sec for WASM engines; 271M ops/sec for Rust Native
- Batch sizing: Chunking at ~64KB to fit L2 cache improves cache locality
- Memory reuse: Arena allocator resets in O(1), avoiding syscalls and reducing overhead
- Numerical stability: Log-sum-exp with cutoff and local normalization preserves unitarity and prevents overflow
- Cross-engine selection: Automatic routing to Engine 1/2/3 based on qubit count ensures optimal performance

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and mitigations:
- WASM not initialized: The bridge falls back to placeholder results; ensure wasmtime is installed and omega_core.wasm is present
- Arena allocation failure: The bridge logs allocation failures and raises an error; verify memory.grow behavior and arena sizes
- Negative or invalid targets: Inputs are clamped and sanitized before processing to avoid NaN propagation
- Small qubit counts (<10): The bridge uses minimum allocation guards to prevent alignment issues; for N<10, Python AmplitudeEngine is used as a fallback

Operational diagnostics:
- Zero-copy statistics: Monitor arena allocations, direct memory accesses, and fallback triggers
- Arena stats: Track peak, total, and current usage to tune memory pre-allocation

**Section sources**
- [wasm_bridge.py:167-321](file://engines/wasm_bridge.py#L167-L321)
- [wasm_bridge.py:499-520](file://engines/wasm_bridge.py#L499-L520)

## Conclusion
The WASM Log-Scalar Engine enables O(1) quantum amplitude amplification at massive scales by combining logarithmic tensor mathematics with SIMD128 vectorization and zero-copy memory bridging. It extends practical computation beyond IEEE 754 limits to 5 billion+ qubits while maintaining 20+ decimal places of precision. Benchmarks confirm sustained throughput near 2.2 million operations per second, validated by rigorous tests and the technical whitepaper.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Host Function Bindings and Exported Symbols
- Arena management: init_arena, reset_arena, arena_alloc, get_arena_peak, get_arena_total, get_arena_current
- Engines: process_omega_batch_universal, process_omega_batch_engine_2, process_omega_batch_engine_3, get_max_qubits_log_tensor, get_max_qubits_engine_1, get_max_qubits_engine_2, get_max_qubits_engine_3
- Utilities: verify_unitarity, grow_memory, get_memory_size

**Section sources**
- [lib.rs:418-514](file://core/omega_core_src/src/lib.rs#L418-L514)
- [lib.rs:579-606](file://core/omega_core_src/src/lib.rs#L579-L606)
- [lib.rs:661-682](file://core/omega_core_src/src/lib.rs#L661-L682)
- [lib.rs:721-736](file://core/omega_core_src/src/lib.rs#L721-L736)

### Deployment Strategies and Browser Compatibility
- WASM runtime: wasmtime-py is required for Python-to-WASM execution
- Compatibility: x86-64 with AVX2 recommended; SIMD128 enabled
- Production: Docker image and environment variables documented in the technical whitepaper

**Section sources**
- [TECHNICAL_WHITEPAPER.md:309-356](file://docs/technical/TECHNICAL_WHITEPAPER.md#L309-L356)

### Performance Profiling Techniques
- Use arena statistics to track memory growth and reuse
- Measure throughput across batch sizes to identify saturation points
- Validate unitarity and probability range to ensure numerical integrity

**Section sources**
- [wasm_bridge.py:499-520](file://engines/wasm_bridge.py#L499-L520)
- [cli_bench.rs:76-84](file://core/benchmark/src/bin/cli_bench.rs#L76-L84)
- [integration_tests.rs:62-101](file://core/benchmark/tests/integration_tests.rs#L62-L101)