# Rust Native Engine

<cite>
**Referenced Files in This Document**
- [lib.rs](file://core/native_extension/src/lib.rs)
- [Cargo.toml](file://core/native_extension/Cargo.toml)
- [pyproject.toml](file://core/native_extension/pyproject.toml)
- [benchmark_native.py](file://core/native_extension/benchmark_native.py)
- [benchmark_phase1.py](file://core/native_extension/benchmark_phase1.py)
- [lib.rs](file://core/omega_core_src/src/lib.rs)
- [Cargo.toml](file://core/omega_core_src/Cargo.toml)
- [Cargo.toml](file://core/benchmark/Cargo.toml)
- [pure_rust_bench.rs](file://core/benchmark/src/bin/pure_rust_bench.rs)
- [simd_bench.rs](file://core/benchmark/src/bin/simd_bench.rs)
- [cli_bench.rs](file://core/benchmark/src/bin/cli_bench.rs)
- [amplitude_engine.py](file://core/amplitude_engine.py)
- [omega_core_native_fallback.py](file://core/omega_core_native_fallback.py)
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
This document describes the Rust Native Engine (OmegaNativeEngine), a high-performance native implementation designed for small to medium qubit counts (N ≤ 1,023). It provides maximum computational speed through direct Rust-to-Python bindings, zero-copy NumPy array access, SIMD vectorization, and optimized memory management. The engine integrates with the broader A.B.S.O.L.U.T.E. system, including the amplitude engine and WASM-based engines for larger scales. It also includes fallback mechanisms, robust error handling, and a streamlined compilation and deployment pipeline.

## Project Structure
The OmegaNativeEngine resides in the core native extension module and integrates with the broader system’s benchmarking and WASM SIMD core.

```mermaid
graph TB
subgraph "Python Layer"
AE["AmplitudeEngine<br/>amplitude_engine.py"]
BN["Native Extension Benchmarks<br/>benchmark_native.py"]
BP1["Phase 1 Benchmarks<br/>benchmark_phase1.py"]
end
subgraph "Rust Native Extension"
LIBRS["Native Engine Library<br/>core/native_extension/src/lib.rs"]
CTOML["Cargo.toml<br/>core/native_extension/Cargo.toml"]
PTOML["pyproject.toml<br/>core/native_extension/pyproject.toml"]
end
subgraph "WASM SIMD Core"
WLIBRS["WASM SIMD Core<br/>core/omega_core_src/src/lib.rs"]
WCRTOML["Cargo.toml<br/>core/omega_core_src/Cargo.toml"]
end
subgraph "Benchmarks"
PRB["pure_rust_bench.rs"]
SBB["simd_bench.rs"]
CLB["cli_bench.rs"]
BCRTOML["Cargo.toml<br/>core/benchmark/Cargo.toml"]
end
AE --> LIBRS
BN --> LIBRS
BP1 --> LIBRS
LIBRS --> WLIBRS
CTOML --> LIBRS
PTOML --> LIBRS
WCRTOML --> WLIBRS
BCRTOML --> PRB
BCRTOML --> SBB
BCRTOML --> CLB
```

**Diagram sources**
- [lib.rs:1-467](file://core/native_extension/src/lib.rs#L1-L467)
- [Cargo.toml:1-30](file://core/native_extension/Cargo.toml#L1-L30)
- [pyproject.toml:1-12](file://core/native_extension/pyproject.toml#L1-L12)
- [lib.rs:1-764](file://core/omega_core_src/src/lib.rs#L1-L764)
- [Cargo.toml:1-32](file://core/omega_core_src/Cargo.toml#L1-L32)
- [Cargo.toml:1-20](file://core/benchmark/Cargo.toml#L1-L20)
- [pure_rust_bench.rs:1-122](file://core/benchmark/src/bin/pure_rust_bench.rs#L1-L122)
- [simd_bench.rs:1-70](file://core/benchmark/src/bin/simd_bench.rs#L1-L70)
- [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)

**Section sources**
- [lib.rs:1-467](file://core/native_extension/src/lib.rs#L1-L467)
- [Cargo.toml:1-30](file://core/native_extension/Cargo.toml#L1-L30)
- [pyproject.toml:1-12](file://core/native_extension/pyproject.toml#L1-L12)
- [lib.rs:1-764](file://core/omega_core_src/src/lib.rs#L1-L764)
- [Cargo.toml:1-32](file://core/omega_core_src/Cargo.toml#L1-L32)
- [Cargo.toml:1-20](file://core/benchmark/Cargo.toml#L1-L20)

## Core Components
- OmegaNativeEngine: A PyO3-backed Python class exposing high-throughput batch processing APIs for amplitude amplification. It supports zero-copy NumPy array access, batch processing, and an ultra-fast unsafe variant for known-good data.
- High-precision amplitude calculation: A BigDecimal-based API for arbitrary precision amplitude computation beyond typical f64 limits.
- SIMD and scalar math: Fast approximations and production-accuracy libm functions for trigonometric operations.
- Memory management: Arena allocation with growth and high-water-mark tracking for efficient memory usage.

Key implementation references:
- Engine class and methods: [lib.rs:297-467](file://core/native_extension/src/lib.rs#L297-L467)
- High-precision calculation: [lib.rs:33-132](file://core/native_extension/src/lib.rs#L33-L132)
- Fast math helpers: [lib.rs:138-162](file://core/native_extension/src/lib.rs#L138-L162)
- Batch processing: [lib.rs:236-254](file://core/native_extension/src/lib.rs#L236-L254)

**Section sources**
- [lib.rs:297-467](file://core/native_extension/src/lib.rs#L297-L467)
- [lib.rs:33-132](file://core/native_extension/src/lib.rs#L33-L132)
- [lib.rs:138-162](file://core/native_extension/src/lib.rs#L138-L162)
- [lib.rs:236-254](file://core/native_extension/src/lib.rs#L236-L254)

## Architecture Overview
The OmegaNativeEngine sits between Python and the WASM SIMD core, enabling native performance for N ≤ 1,023 qubits. It exposes:
- Python-facing APIs via PyO3 for zero-copy NumPy array processing.
- High-precision arithmetic for extreme qubit counts.
- Batch and unsafe batch modes to minimize Python-Rust overhead.

```mermaid
sequenceDiagram
participant Py as "Python"
participant Eng as "OmegaNativeEngine"
participant N as "NumPy Array"
participant Rust as "Rust Engine"
Py->>Eng : "run(targets)"
Eng->>N : "as_slice() (zero-copy)"
N-->>Eng : "f64 slice"
Eng->>Rust : "process_amplification_native(qubits, targets, out)"
Rust-->>Eng : "probabilities, shadows, lights"
Eng-->>Py : "return arrays"
```

**Diagram sources**
- [lib.rs:317-360](file://core/native_extension/src/lib.rs#L317-L360)

**Section sources**
- [lib.rs:317-360](file://core/native_extension/src/lib.rs#L317-L360)

## Detailed Component Analysis

### OmegaNativeEngine Class
The engine encapsulates qubit count and batch size, and exposes:
- Initialization with qubit_count and batch_size.
- run: Processes a single batch with zero-copy NumPy access.
- run_batch: Batch processing to amortize Python-Rust overhead.
- run_batch_unsafe: Ultra-fast variant for validated inputs.
- Properties: qubit_count and batch_size getters.

```mermaid
classDiagram
class OmegaNativeEngine {
+uint32 qubit_count
+usize batch_size
+new(qubit_count, batch_size)
+run(targets) -> (probs, shadows, lights)
+run_batch(targets) -> (probs, shadows, lights)
+run_batch_unsafe(targets) -> (probs, shadows, lights)
+qubit_count() uint32
+batch_size() usize
}
```

**Diagram sources**
- [lib.rs:297-467](file://core/native_extension/src/lib.rs#L297-L467)

**Section sources**
- [lib.rs:297-467](file://core/native_extension/src/lib.rs#L297-L467)

### High-Precision Amplitude Calculation
The engine provides a high-precision API using BigDecimal to maintain accuracy for extremely large qubit counts. It includes a Newton’s method square root routine and a backward-compatible fallback.

```mermaid
flowchart TD
Start(["Entry"]) --> Validate["Validate num_qubits > 0"]
Validate --> |Invalid| Err["Return Error"]
Validate --> |Valid| BuildDecimal["Build BigDecimal from num_qubits"]
BuildDecimal --> SqrtNewton["Compute sqrt using Newton's method"]
SqrtNewton --> OneOverSqrt["Compute 1/sqrt(n)"]
OneOverSqrt --> Scale["Scale to precision"]
Scale --> Done(["Return String"])
Err --> Done
```

**Diagram sources**
- [lib.rs:48-119](file://core/native_extension/src/lib.rs#L48-L119)

**Section sources**
- [lib.rs:48-119](file://core/native_extension/src/lib.rs#L48-L119)

### Processing Logic and SIMD Integration
The native engine computes amplitude amplification using fast approximations for small qubits and log-scale approximations for larger qubits. It integrates with libm for production-grade accuracy and supports a WASM SIMD core for larger scales.

```mermaid
flowchart TD
Enter(["process_amplification_native"]) --> CheckQubits["Check qubits <= 1023"]
CheckQubits --> |> 1023| Fallback["Set defaults and return"]
CheckQubits --> |<= 1023| Branch{"qubits <= 53?"}
Branch --> |Yes| Direct["Direct computation with fast_asin"]
Branch --> |No| LogApprox["Log-scale approximation"]
Direct --> ComputeK["Compute k and angle"]
LogApprox --> ComputeK
ComputeK --> LibmCalls["Call libm sin/cos"]
LibmCalls --> WriteOut["Write probabilities, shadows, lights"]
WriteOut --> Exit(["Exit"])
```

**Diagram sources**
- [lib.rs:167-234](file://core/native_extension/src/lib.rs#L167-L234)

**Section sources**
- [lib.rs:167-234](file://core/native_extension/src/lib.rs#L167-L234)

### Integration with the Amplitude Engine
The Python AmplitudeEngine coordinates among Python, WASM, and Rust engines. It validates qubit counts and delegates to the Rust native extension for maximum performance.

```mermaid
sequenceDiagram
participant Py as "Python AmplitudeEngine"
participant Ext as "omega_core_native"
participant Eng as "OmegaNativeEngine"
Py->>Ext : "calculate_amplitude_precise(num_qubits, precision)"
Ext-->>Py : "String amplitude"
Py->>Eng : "initialize with qubits"
Py->>Eng : "run(targets)"
Eng-->>Py : "probabilities, shadows, lights"
```

**Diagram sources**
- [amplitude_engine.py:192-234](file://core/amplitude_engine.py#L192-L234)
- [lib.rs:278-295](file://core/native_extension/src/lib.rs#L278-L295)
- [lib.rs:317-360](file://core/native_extension/src/lib.rs#L317-L360)

**Section sources**
- [amplitude_engine.py:192-234](file://core/amplitude_engine.py#L192-L234)
- [lib.rs:278-295](file://core/native_extension/src/lib.rs#L278-L295)
- [lib.rs:317-360](file://core/native_extension/src/lib.rs#L317-L360)

## Dependency Analysis
The native extension depends on PyO3 for Python bindings, numpy for zero-copy array access, libm for math functions, and bigdecimal for high-precision arithmetic. The WASM SIMD core depends on libm and targets wasm32 with SIMD features.

```mermaid
graph TB
NE["OmegaNativeEngine<br/>core/native_extension/src/lib.rs"]
PY["PyO3<br/>extension-module"]
NP["numpy"]
LM["libm"]
BD["bigdecimal"]
NE --> PY
NE --> NP
NE --> LM
NE --> BD
```

**Diagram sources**
- [Cargo.toml:11-19](file://core/native_extension/Cargo.toml#L11-L19)

**Section sources**
- [Cargo.toml:11-19](file://core/native_extension/Cargo.toml#L11-L19)

## Performance Considerations
- Throughput targets: The native engine aims for 1.5M ops/sec in Phase 1 and 271.7M ops/sec as documented in the amplitude engine.
- Measurement techniques: Benchmarks use warmup loops, perf_counter timing, and scaling tests across batch sizes.
- SIMD and math accuracy: The WASM SIMD core uses production-accuracy libm functions and vectorized operations for throughput.
- Memory management: Arena allocation minimizes GC pressure and supports dynamic growth with high-water-mark tracking.

Practical references:
- Native benchmark script: [benchmark_native.py:1-59](file://core/native_extension/benchmark_native.py#L1-L59)
- Phase 1 validation: [benchmark_phase1.py:1-266](file://core/native_extension/benchmark_phase1.py#L1-L266)
- Pure Rust benchmark: [pure_rust_bench.rs:1-122](file://core/benchmark/src/bin/pure_rust_bench.rs#L1-L122)
- SIMD benchmark: [simd_bench.rs:1-70](file://core/benchmark/src/bin/simd_bench.rs#L1-L70)
- CLI benchmark: [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)

**Section sources**
- [benchmark_native.py:1-59](file://core/native_extension/benchmark_native.py#L1-L59)
- [benchmark_phase1.py:1-266](file://core/native_extension/benchmark_phase1.py#L1-L266)
- [pure_rust_bench.rs:1-122](file://core/benchmark/src/bin/pure_rust_bench.rs#L1-L122)
- [simd_bench.rs:1-70](file://core/benchmark/src/bin/simd_bench.rs#L1-L70)
- [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)

## Fallback Intelligence (HES Etap 4)

When a client forces `rust_native` via the `X-AQOE-Engine-Mode` header or the CLI `--engine rust` flag, but requests N > 1,023 qubits, the engine applies **Fallback Intelligence** instead of silently capping to 1,023:

```
rust_native override + N > 1,023
    ↓
WASM SIMD128 (if available)
    → engine_label: "rust_native_fallback_wasm"           (R < 0.9999)
    → engine_label: "rust_native_fallback_wasm_sovereign"  (R ≥ 0.9999)
    ↓ (WASM unavailable)
Poincaré routing baseline
```

**Why not cap?** Silently capping would compute an incorrect result (wrong qubit count). The fallback transparently serves the correct N using WASM SIMD128 and reports the actual path via `engine_label`. The client can detect and log the fallback without server log access.

**When does N > 1,023 happen with rust_native?** Only via explicit override (header or CLI). Automatic Poincaré routing never sends N > 1,023 to the Rust engine.

**Implementation:** `api/routes/_engine_shared.py` — the `_amplitude()` helper, `rust_native` branch.

## Troubleshooting Guide
- Import failures: If the native extension is unavailable, rebuild using the maturin build backend.
- Array layout errors: Non-contiguous arrays cause validation errors; ensure arrays are contiguous before passing to run/run_batch.
- Qubit limits: N > 1,023 with a `rust_native` override triggers Fallback Intelligence (WASM SIMD128), not a silent cap. Check `engine_label` in the response to confirm which path was taken.
- Precision fallback: If high-precision calculation fails, the engine falls back to f64 or Python Decimal fallback.

References:
- Build configuration: [pyproject.toml:1-12](file://core/native_extension/pyproject.toml#L1-L12)
- Import and fallback behavior: [benchmark_native.py:12-56](file://core/native_extension/benchmark_native.py#L12-L56)
- Array validation and errors: [lib.rs:322-347](file://core/native_extension/src/lib.rs#L322-L347)
- Fallback implementation: [omega_core_native_fallback.py:57-67](file://core/omega_core_native_fallback.py#L57-L67)

**Section sources**
- [pyproject.toml:1-12](file://core/native_extension/pyproject.toml#L1-L12)
- [benchmark_native.py:12-56](file://core/native_extension/benchmark_native.py#L12-L56)
- [lib.rs:322-347](file://core/native_extension/src/lib.rs#L322-L347)
- [omega_core_native_fallback.py:57-67](file://core/omega_core_native_fallback.py#L57-L67)

## Compilation and Deployment
- Build system: maturin is used as the build backend with Python 3.8+ support.
- Release profile: Opt-level 3, LTO fat, single codegen unit, panic abort, and symbol stripping for maximum performance.
- WASM SIMD core: Separate crate with SIMD-enabled functions and memory growth utilities.

References:
- Build backend and Python requirement: [pyproject.toml:1-12](file://core/native_extension/pyproject.toml#L1-L12)
- Release profile: [Cargo.toml:22-29](file://core/native_extension/Cargo.toml#L22-L29)
- WASM SIMD core: [Cargo.toml:1-32](file://core/omega_core_src/Cargo.toml#L1-L32), [lib.rs:80-193](file://core/omega_core_src/src/lib.rs#L80-L193)

**Section sources**
- [pyproject.toml:1-12](file://core/native_extension/pyproject.toml#L1-L12)
- [Cargo.toml:22-29](file://core/native_extension/Cargo.toml#L22-L29)
- [Cargo.toml:1-32](file://core/omega_core_src/Cargo.toml#L1-L32)
- [lib.rs:80-193](file://core/omega_core_src/src/lib.rs#L80-L193)

## Conclusion
The OmegaNativeEngine delivers high-performance amplitude amplification for small to medium qubit counts through direct Rust-to-Python bindings, zero-copy NumPy access, SIMD-ready math, and careful memory management. It integrates seamlessly with the amplitude engine and serves as the fastest path for N ≤ 1,023 qubits, while the WASM SIMD core handles larger scales. Robust benchmarks, fallback mechanisms, and a streamlined build pipeline ensure reliable deployment and operation.

## Appendices

### Practical Examples
- Engine initialization and batch processing: [benchmark_phase1.py:34-100](file://core/native_extension/benchmark_phase1.py#L34-L100)
- Performance measurement techniques: [benchmark_native.py:20-52](file://core/native_extension/benchmark_native.py#L20-L52)
- High-precision amplitude calculation: [amplitude_engine.py:192-234](file://core/amplitude_engine.py#L192-L234)

**Section sources**
- [benchmark_phase1.py:34-100](file://core/native_extension/benchmark_phase1.py#L34-L100)
- [benchmark_native.py:20-52](file://core/native_extension/benchmark_native.py#L20-L52)
- [amplitude_engine.py:192-234](file://core/amplitude_engine.py#L192-L234)