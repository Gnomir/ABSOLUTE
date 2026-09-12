# Research and Framework Extensions

<cite>
**Referenced Files in This Document**
- [adjoint_state.py](file://core/adjoint_state.py)
- [hardware_collapse.py](file://core/hardware_collapse.py)
- [log_tensor.py](file://core/log_tensor.py)
- [amplitude_engine.py](file://core/amplitude_engine.py)
- [test_full_amplification.py](file://core/test_full_amplification.py)
- [frontend.py](file://core/omni_compiler/frontend.py)
- [ir.py](file://core/omni_compiler/ir.py)
- [optimizer.py](file://core/omni_compiler/optimizer.py)
- [backend.py](file://core/omni_compiler/backend.py)
- [orchestrator.py](file://core/orchestrator.py)
- [lib.rs (native extension)](file://core/native_extension/src/lib.rs)
- [lib.rs (omega core wasm)](file://core/omega_core_src/src/lib.rs)
- [bridge_cython.pyx](file://core/bridge_cython.pyx)
- [setup_cython_build.py](file://core/setup_cython_build.py)
- [profile_cython.py](file://core/profile_cython.py)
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
This document provides comprehensive technical documentation for research and framework extensions within the A.B.S.O.L.U.T.E. platform. It covers:
- Mathematical framework extensions: adjoint state calculations with √N fractal anchors, hardware collapse using CPU trailing_zeros, and log-scalar mathematics for bypassing IEEE 754 precision limits.
- Omnidirectional compiler architecture: frontend parsing, intermediate representation (Q-IR), optimizer (O.R.I.G.A.M.I.), and backend code generation across multiple targets.
- Research methodologies for extending quantum amplitude amplification algorithms, including theoretical foundations, experimental validation, and performance analysis.
- Extensibility mechanisms for adding new mathematical operators, optimization algorithms, and computational primitives.
- Guidance for contributing research findings, validating mathematical proofs, and integrating experimental features.
- The relationship between theory and implementation, including performance implications and computational complexity analysis.

## Project Structure
The A.B.S.O.L.U.T.E. platform organizes its research and engineering capabilities into layered modules:
- Core mathematical engines: adjoint state, hardware collapse, log-scalar, and amplitude amplification.
- Omnidirectional compiler: frontend, IR, optimizer, and backend.
- Runtime orchestration and WASM bridges for high-performance execution.
- Native extensions for high-precision arithmetic and ultra-fast batch processing.

```mermaid
graph TB
subgraph "Mathematical Engines"
AS["Adjoint State<br/>adjoint_state.py"]
HC["Hardware Collapse<br/>hardware_collapse.py"]
LT["Log-Scalar<br/>log_tensor.py"]
AE["Amplitude Engine<br/>amplitude_engine.py"]
end
subgraph "Compiler Pipeline"
FE["Frontend<br/>frontend.py"]
IR["IR (QIR)<br/>ir.py"]
OPT["Optimizer (O.R.I.G.A.M.I.)<br/>optimizer.py"]
BE["Backend<br/>backend.py"]
end
subgraph "Runtime and Bridges"
ORCH["Orchestrator<br/>orchestrator.py"]
CYBR["Cython Bridge<br/>bridge_cython.pyx"]
NAT["Native Extension<br/>native_extension/src/lib.rs"]
WASM["WASM Core<br/>omega_core_src/src/lib.rs"]
end
AS --> ORCH
HC --> ORCH
LT --> ORCH
AE --> ORCH
FE --> IR
IR --> OPT
OPT --> BE
ORCH --> CYBR
CYBR --> WASM
NAT -. "High-precision arithmetic" .-> AE
```

**Diagram sources**
- [adjoint_state.py:1-175](file://core/adjoint_state.py#L1-L175)
- [hardware_collapse.py:1-106](file://core/hardware_collapse.py#L1-L106)
- [log_tensor.py:1-124](file://core/log_tensor.py#L1-L124)
- [amplitude_engine.py:1-291](file://core/amplitude_engine.py#L1-L291)
- [frontend.py:1-164](file://core/omni_compiler/frontend.py#L1-L164)
- [ir.py:1-123](file://core/omni_compiler/ir.py#L1-L123)
- [optimizer.py:1-189](file://core/omni_compiler/optimizer.py#L1-L189)
- [backend.py:1-401](file://core/omni_compiler/backend.py#L1-L401)
- [orchestrator.py:1-235](file://core/orchestrator.py#L1-L235)
- [bridge_cython.pyx:1-336](file://core/bridge_cython.pyx#L1-L336)
- [lib.rs (native extension):1-467](file://core/native_extension/src/lib.rs#L1-L467)
- [lib.rs (omega core wasm):1-764](file://core/omega_core_src/src/lib.rs#L1-L764)

**Section sources**
- [adjoint_state.py:1-175](file://core/adjoint_state.py#L1-L175)
- [hardware_collapse.py:1-106](file://core/hardware_collapse.py#L1-L106)
- [log_tensor.py:1-124](file://core/log_tensor.py#L1-L124)
- [amplitude_engine.py:1-291](file://core/amplitude_engine.py#L1-L291)
- [frontend.py:1-164](file://core/omni_compiler/frontend.py#L1-L164)
- [ir.py:1-123](file://core/omni_compiler/ir.py#L1-L123)
- [optimizer.py:1-189](file://core/omni_compiler/optimizer.py#L1-L189)
- [backend.py:1-401](file://core/omni_compiler/backend.py#L1-L401)
- [orchestrator.py:1-235](file://core/orchestrator.py#L1-L235)
- [bridge_cython.pyx:1-336](file://core/bridge_cython.pyx#L1-L336)
- [lib.rs (native extension):1-467](file://core/native_extension/src/lib.rs#L1-L467)
- [lib.rs (omega core wasm):1-764](file://core/omega_core_src/src/lib.rs#L1-L764)

## Core Components
This section documents the core mathematical and compiler components that underpin research and framework extensions.

- Adjoint State Method with √N Fractal Anchors
  - Implements memory-efficient gradient computation by sampling a subset of anchor points and interpolating gradients.
  - Provides efficiency metrics comparing full gradient computations versus reduced sampling.
  - Complexity reduction from O(N) to O(√N) for gradient estimation.

- Hardware Quantum Collapse
  - Uses CPU trailing_zeros instruction semantics to achieve deterministic O(1) collapse.
  - Includes determinism verification across repeated runs.
  - Designed for reproducible, hardware-verified outcomes.

- Log-Scalar Mathematics
  - Bypasses IEEE 754 F64 precision limits by representing amplitudes in log-space.
  - Supports systems with 10M+ qubits and maintains 20+ decimal places of precision.
  - Provides precision metrics and safe dimension access patterns.

- Amplitude Engine (O(1) Quantum Amplitude Amplification)
  - Analytical computation replacing iterative approximation.
  - Three-engine architecture: traditional SIMD (≤1023 qubits), WASM Log-Scalar (up to 5B qubits), and sovereign unlimited (Rust).
  - Deterministic results with variance = 0.0 and high operational throughput.

- Omnidirectional Compiler (O.M.N.I.)
  - Frontend: parses descriptions and maps to Q-IR with algorithm family classification.
  - IR: T.A.I.L. (Tensor Algebraic Intermediate Language) with AQPU instruction set.
  - Optimizer: O.R.I.G.A.M.I. spatial folding to fit processing within L1 cache.
  - Backend: emits target-specific firmware for bare-metal deployment.

- Runtime Orchestration and Bridges
  - Orchestrator coordinates Bit-Space, Log-Scalar, and SIMD execution via WASM.
  - Cython bridge enables zero-copy streaming and L2 cache blocking for high throughput.
  - Native extension exposes high-precision arithmetic and optimized batch APIs.

**Section sources**
- [adjoint_state.py:22-175](file://core/adjoint_state.py#L22-L175)
- [hardware_collapse.py:20-106](file://core/hardware_collapse.py#L20-L106)
- [log_tensor.py:21-124](file://core/log_tensor.py#L21-L124)
- [amplitude_engine.py:25-291](file://core/amplitude_engine.py#L25-L291)
- [frontend.py:53-164](file://core/omni_compiler/frontend.py#L53-L164)
- [ir.py:17-123](file://core/omni_compiler/ir.py#L17-L123)
- [optimizer.py:137-189](file://core/omni_compiler/optimizer.py#L137-L189)
- [backend.py:261-401](file://core/omni_compiler/backend.py#L261-L401)
- [orchestrator.py:19-235](file://core/orchestrator.py#L19-L235)
- [bridge_cython.pyx:65-336](file://core/bridge_cython.pyx#L65-L336)
- [lib.rs (native extension):48-467](file://core/native_extension/src/lib.rs#L48-L467)
- [lib.rs (omega core wasm):83-764](file://core/omega_core_src/src/lib.rs#L83-L764)

## Architecture Overview
The A.B.S.O.L.U.T.E. architecture integrates mathematical engines, compiler pipeline, and runtime bridges to enable high-performance, reproducible quantum computations.

```mermaid
graph TB
subgraph "Compiler Frontend"
FE["frontend.parse()<br/>classify + build QIR"]
end
subgraph "Intermediate Representation"
IR["QIR (instructions + metadata)"]
end
subgraph "Optimizer"
OPT["O.R.I.G.A.M.I.<br/>tensor graph + tiling"]
end
subgraph "Backend"
BE["Target-specific emission<br/>Rust/C/Verilog"]
end
subgraph "Runtime"
ORCH["AbsoluteOrchestrator<br/>WASM control plane"]
CYBR["Cython Bridge<br/>zero-copy streaming"]
WASM["WASM SIMD Core<br/>process_omega_batch_simd"]
NAT["Native Extension<br/>high-precision APIs"]
end
FE --> IR --> OPT --> BE
BE --> ORCH
ORCH --> CYBR --> WASM
NAT -. "precision + batch APIs" .-> ORCH
```

**Diagram sources**
- [frontend.py:128-164](file://core/omni_compiler/frontend.py#L128-L164)
- [ir.py:92-123](file://core/omni_compiler/ir.py#L92-L123)
- [optimizer.py:137-189](file://core/omni_compiler/optimizer.py#L137-L189)
- [backend.py:261-401](file://core/omni_compiler/backend.py#L261-L401)
- [orchestrator.py:35-235](file://core/orchestrator.py#L35-L235)
- [bridge_cython.pyx:134-273](file://core/bridge_cython.pyx#L134-L273)
- [lib.rs (omega core wasm):83-193](file://core/omega_core_src/src/lib.rs#L83-L193)
- [lib.rs (native extension):257-467](file://core/native_extension/src/lib.rs#L257-L467)

## Detailed Component Analysis

### Adjoint State Method with √N Fractal Anchors
- Purpose: Reduce gradient computation cost from O(N) to O(√N) by selecting representative anchor points and interpolating.
- Implementation highlights:
  - Fractal anchor distribution across problem dimension.
  - Finite-difference gradient approximation at anchors.
  - Linear interpolation to nearby points for smooth gradient field.
  - Efficiency metrics reporting computation savings and complexity notation.

```mermaid
flowchart TD
Start(["Start"]) --> Dim["Compute dimension N"]
Dim --> Anchors["Compute √N fractal anchors"]
Anchors --> LoopAnchors{"For each anchor"}
LoopAnchors --> GradAnchor["Finite-diff gradient at anchor"]
GradAnchor --> Interp["Interpolate to nearby points"]
Interp --> LoopAnchors
LoopAnchors --> |Done| End(["Return gradient vector"])
```

**Diagram sources**
- [adjoint_state.py:39-95](file://core/adjoint_state.py#L39-L95)

**Section sources**
- [adjoint_state.py:22-175](file://core/adjoint_state.py#L22-L175)

### Hardware Quantum Collapse (O(1) Deterministic)
- Purpose: Achieve deterministic collapse using CPU trailing_zeros semantics for reproducible, hardware-backed outcomes.
- Implementation highlights:
  - Hash-based state vector mapping to integer for trailing_zeros computation.
  - Deterministic collapse index selection.
  - Determinism verification across multiple runs.

```mermaid
flowchart TD
Start(["Start"]) --> Hash["Hash state vector to integer"]
Hash --> TZ["Count trailing zeros"]
TZ --> CollapseIdx["Collapsed index"]
CollapseIdx --> End(["Return index"])
```

**Diagram sources**
- [hardware_collapse.py:56-79](file://core/hardware_collapse.py#L56-L79)

**Section sources**
- [hardware_collapse.py:20-106](file://core/hardware_collapse.py#L20-L106)

### Log-Scalar Mathematics (IEEE 754 Bypass)
- Purpose: Represent amplitudes in log-space to bypass 2^53 precision limits and support 10M+ qubits.
- Implementation highlights:
  - Log-scaled amplitude computation and safe dimension access.
  - Precision metrics and bypass verification.
  - LogSumExp reductions and local normalization for numerical stability.

```mermaid
flowchart TD
Start(["Start"]) --> Init["Initialize log dimension"]
Init --> CheckOverflow{"Dimension finite?"}
CheckOverflow --> |Yes| LogAmp["Compute log amplitudes"]
CheckOverflow --> |No| Symbolic["Use symbolic log dimension"]
LogAmp --> Metrics["Precision metrics"]
Symbolic --> Metrics
Metrics --> End(["Return results"])
```

**Diagram sources**
- [log_tensor.py:29-124](file://core/log_tensor.py#L29-L124)

**Section sources**
- [log_tensor.py:21-124](file://core/log_tensor.py#L21-L124)

### Amplitude Engine (O(1) Quantum Amplitude Amplification)
- Purpose: Analytical computation of Grover-type amplification with O(1) complexity and 100% determinism.
- Implementation highlights:
  - Three-engine architecture: SIMD (≤1023), WASM Log-Scalar (≤5B), and sovereign unlimited (Rust).
  - High-precision arithmetic via native extension for >5B qubits.
  - Determinism verification and performance benchmarking.

```mermaid
classDiagram
class AmplitudeEngine {
+int qubit_count
+bool enable_simd
+int precision
+float run()
+dict get_performance_metrics()
+dict verify_determinism(runs)
+static str calculate_amplitude_high_precision(num_qubits, precision)
}
```

**Diagram sources**
- [amplitude_engine.py:25-291](file://core/amplitude_engine.py#L25-L291)

**Section sources**
- [amplitude_engine.py:25-291](file://core/amplitude_engine.py#L25-L291)

### Omnidirectional Compiler (O.M.N.I.)
- Frontend: Parses natural-language descriptions and maps to Q-IR with algorithm family classification (Amplitude, Phase, Hybrid).
- IR: T.A.I.L. graph of AQPU instructions with metadata for optimization.
- Optimizer: O.R.I.G.A.M.I. builds tensor graph, reorders for locality, assigns tiles to fit L1 cache.
- Backend: Emits target-specific firmware (Rust, C, Verilog) with PUF armor for STM32.

```mermaid
sequenceDiagram
participant User as "User"
participant FE as "Frontend"
participant IR as "QIR"
participant OPT as "O.R.I.G.A.M.I."
participant BE as "Backend"
User->>FE : "Parse description + params"
FE-->>IR : "QIR graph"
User->>OPT : "optimize(QIR, arch)"
OPT-->>IR : "tensor_graph + metadata"
User->>BE : "emit(QIR, target)"
BE-->>User : "Generated source code"
```

**Diagram sources**
- [frontend.py:128-164](file://core/omni_compiler/frontend.py#L128-L164)
- [ir.py:92-123](file://core/omni_compiler/ir.py#L92-L123)
- [optimizer.py:137-189](file://core/omni_compiler/optimizer.py#L137-L189)
- [backend.py:261-401](file://core/omni_compiler/backend.py#L261-L401)

**Section sources**
- [frontend.py:53-164](file://core/omni_compiler/frontend.py#L53-L164)
- [ir.py:17-123](file://core/omni_compiler/ir.py#L17-L123)
- [optimizer.py:137-189](file://core/omni_compiler/optimizer.py#L137-L189)
- [backend.py:261-401](file://core/omni_compiler/backend.py#L261-L401)

### Runtime Orchestration and Bridges
- Orchestrator: Manages WASM memory limits, executes hardware collapse, and demonstrates high-dimensional computation via Log-Scalar.
- Cython Bridge: Zero-copy streaming, L2 cache blocking, and arena allocation for 5–7M ops/sec throughput.
- Native Extension: High-precision arithmetic using BigDecimal and optimized batch APIs.
- WASM Core: SIMD acceleration, analytical crossover at N > 106, and arena-based memory management.

```mermaid
sequenceDiagram
participant Py as "Python"
participant ORCH as "Orchestrator"
participant CYBR as "Cython Bridge"
participant WASM as "WASM SIMD Core"
Py->>ORCH : "execute_hardware_collapse(...)"
ORCH->>CYBR : "run(qubits, targets)"
CYBR->>WASM : "process_omega_batch_simd(...)"
WASM-->>CYBR : "results"
CYBR-->>ORCH : "results"
ORCH-->>Py : "final results"
```

**Diagram sources**
- [orchestrator.py:64-138](file://core/orchestrator.py#L64-L138)
- [bridge_cython.pyx:134-273](file://core/bridge_cython.pyx#L134-L273)
- [lib.rs (omega core wasm):83-193](file://core/omega_core_src/src/lib.rs#L83-L193)

**Section sources**
- [orchestrator.py:19-235](file://core/orchestrator.py#L19-L235)
- [bridge_cython.pyx:65-336](file://core/bridge_cython.pyx#L65-L336)
- [lib.rs (native extension):48-467](file://core/native_extension/src/lib.rs#L48-L467)
- [lib.rs (omega core wasm):83-764](file://core/omega_core_src/src/lib.rs#L83-L764)

## Dependency Analysis
The following diagram shows key dependencies among core modules:

```mermaid
graph TB
FE["frontend.py"] --> IR["ir.py"]
IR --> OPT["optimizer.py"]
OPT --> BE["backend.py"]
ORCH["orchestrator.py"] --> CYBR["bridge_cython.pyx"]
CYBR --> WASM["omega_core_src/lib.rs"]
ORCH --> NAT["native_extension/lib.rs"]
AE["amplitude_engine.py"] --> NAT
HC["hardware_collapse.py"] --> ORCH
LT["log_tensor.py"] --> ORCH
AS["adjoint_state.py"] --> ORCH
```

**Diagram sources**
- [frontend.py:16-18](file://core/omni_compiler/frontend.py#L16-L18)
- [ir.py:16-18](file://core/omni_compiler/ir.py#L16-L18)
- [optimizer.py:18](file://core/omni_compiler/optimizer.py#L18)
- [backend.py:25](file://core/omni_compiler/backend.py#L25)
- [orchestrator.py:16](file://core/orchestrator.py#L16)
- [bridge_cython.pyx:57](file://core/bridge_cython.pyx#L57)
- [lib.rs (omega core wasm):13-22](file://core/omega_core_src/src/lib.rs#L13-L22)
- [lib.rs (native extension):17-26](file://core/native_extension/src/lib.rs#L17-L26)
- [amplitude_engine.py:219](file://core/amplitude_engine.py#L219)

**Section sources**
- [frontend.py:16-18](file://core/omni_compiler/frontend.py#L16-L18)
- [ir.py:16-18](file://core/omni_compiler/ir.py#L16-L18)
- [optimizer.py:18](file://core/omni_compiler/optimizer.py#L18)
- [backend.py:25](file://core/omni_compiler/backend.py#L25)
- [orchestrator.py:16](file://core/orchestrator.py#L16)
- [bridge_cython.pyx:57](file://core/bridge_cython.pyx#L57)
- [lib.rs (omega core wasm):13-22](file://core/omega_core_src/src/lib.rs#L13-L22)
- [lib.rs (native extension):17-26](file://core/native_extension/src/lib.rs#L17-L26)
- [amplitude_engine.py:219](file://core/amplitude_engine.py#L219)

## Performance Considerations
- Adjoint State Method: Reduces gradient computation from O(N) to O(√N) by sampling anchors and interpolating, lowering memory and compute costs.
- Hardware Collapse: O(1) deterministic collapse using CPU trailing_zeros semantics ensures reproducible outcomes with minimal latency.
- Log-Scalar: Enables 10M+ qubits with 20+ decimal precision by operating in log-space, avoiding IEEE 754 overflow and precision loss.
- Amplitude Engine: Three-engine design balances performance and precision; native extension provides high-precision arithmetic for >5B qubits.
- Compiler Optimizer: O.R.I.G.A.M.I. spatial folding minimizes cache misses by grouping operations into L1-fitting tiles.
- Runtime Bridges: Cython bridge achieves 5–7M ops/sec via zero-copy streaming, arena allocation, and L2 cache blocking; WASM SIMD accelerates batch processing.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- WASM Memory Limits: The Orchestrator enforces maximum memory pages to prevent denial-of-service; exceeding limits raises explicit errors with requested and allowed gigabyte values.
- Unitarity Validation: The Cython bridge includes a verification routine to check X² + Y² = 1, phase winding behavior, and shadow amplitude decay.
- Precision Loss: For >5B qubits, use the native extension’s high-precision APIs; fallback to f64 is handled gracefully with warnings.
- Profiling Bottlenecks: Use the Cython profiler to isolate overhead from arena resets, memory moves, and WASM function calls.

**Section sources**
- [orchestrator.py:31-115](file://core/orchestrator.py#L31-L115)
- [bridge_cython.pyx:275-325](file://core/bridge_cython.pyx#L275-L325)
- [lib.rs (native extension):280-295](file://core/native_extension/src/lib.rs#L280-L295)
- [profile_cython.py:1-72](file://core/profile_cython.py#L1-L72)

## Conclusion
A.B.S.O.L.U.T.E. provides a robust research and framework extension platform combining:
- Advanced mathematical frameworks (adjoint state, hardware collapse, log-scalar) with rigorous performance and precision guarantees.
- A compiler pipeline enabling expressive algorithm descriptions to efficient, target-specific code.
- High-performance runtime bridges and native extensions supporting experimental features and scalability.
Researchers and contributors can extend the platform by adding new operators, optimizing tensor folding, and integrating novel mathematical primitives while maintaining theoretical soundness and practical performance.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Extensibility Mechanisms
- Adding New Operators:
  - Extend the AQPU instruction set in the IR and add emitters in the backend.
  - Implement algorithm templates in the frontend and update classification logic.
- Optimization Algorithms:
  - Integrate new folding heuristics in the optimizer; define cache profiles and tile assignment strategies.
- Computational Primitives:
  - Expose high-precision APIs via the native extension and integrate with the WASM core for cross-language interoperability.

**Section sources**
- [ir.py:35-64](file://core/omni_compiler/ir.py#L35-L64)
- [backend.py:65-154](file://core/omni_compiler/backend.py#L65-L154)
- [frontend.py:53-164](file://core/omni_compiler/frontend.py#L53-L164)
- [optimizer.py:23-101](file://core/omni_compiler/optimizer.py#L23-L101)
- [lib.rs (native extension):257-467](file://core/native_extension/src/lib.rs#L257-L467)
- [lib.rs (omega core wasm):83-193](file://core/omega_core_src/src/lib.rs#L83-L193)

### Research Methodologies and Validation
- Theoretical Foundations:
  - Establish mathematical invariants (e.g., unitarity, O(1) collapse) and asymptotic complexity.
- Experimental Validation:
  - Use the amplitude engine’s determinism checks and precision verification routines.
  - Validate compiler optimizations with tile reports and cache-friendliness metrics.
- Performance Analysis:
  - Benchmark throughput using the amplitude engine and Cython bridge profiling utilities.
  - Analyze memory usage via arena statistics and WASM memory growth logs.

**Section sources**
- [amplitude_engine.py:164-186](file://core/amplitude_engine.py#L164-L186)
- [amplitude_engine.py:236-291](file://core/amplitude_engine.py#L236-L291)
- [optimizer.py:174-189](file://core/omni_compiler/optimizer.py#L174-L189)
- [profile_cython.py:18-72](file://core/profile_cython.py#L18-L72)
- [lib.rs (omega core wasm):446-497](file://core/omega_core_src/src/lib.rs#L446-L497)

### Contributing Research Findings
- Document theoretical contributions with complexity and correctness proofs.
- Provide empirical validation using existing test harnesses and benchmark suites.
- Integrate experimental features through the omni-compiler and runtime bridges, ensuring reproducibility and performance transparency.

**Section sources**
- [test_full_amplification.py:1-48](file://core/test_full_amplification.py#L1-L48)
- [setup_cython_build.py:1-36](file://core/setup_cython_build.py#L1-L36)