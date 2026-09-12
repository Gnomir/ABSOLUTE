# Omni-Compiler Architecture

<cite>
**Referenced Files in This Document**
- [frontend.py](file://core/omni_compiler/frontend.py)
- [ir.py](file://core/omni_compiler/ir.py)
- [optimizer.py](file://core/omni_compiler/optimizer.py)
- [backend.py](file://core/omni_compiler/backend.py)
- [amplitude_engine.py](file://core/amplitude_engine.py)
- [log_tensor.py](file://core/log_tensor.py)
- [gateway.py](file://api/gateway.py)
- [optimize.py](file://api/routes/optimize.py)
- [_engine_shared.py](file://api/routes/_engine_shared.py)
- [core_processor.py](file://kernel/core_processor.py)
- [error_handler.py](file://kernel/error_handler.py)
- [unified_exceptions.py](file://api/middleware/unified_exceptions.py)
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
This document describes the omni-compiler architecture that extends the mathematical language in the A.B.S.O.L.U.T.E. platform. It explains how the compiler transforms natural-language or structured descriptions of quantum algorithms into optimized, target-specific firmware and code. The pipeline consists of:
- Frontend parsing and classification of quantum algorithms
- An intermediate representation (IR) graph of quantum instructions
- A tensor-network optimizer that folds the IR into cache-friendly tiles
- A backend that emits target-specific firmware/code for bare-metal and virtual environments

The document also provides guidance for extending the compiler: adding new operators, extending syntax, creating custom optimization passes, and generating optimized code for diverse execution environments. It includes examples for implementing new mathematical functions, defining operator precedence, and handling error validation and debugging.

## Project Structure
The omni-compiler resides in the core package and integrates with the broader A.B.S.O.L.U.T.E. system via the API gateway and kernel orchestration.

```mermaid
graph TB
subgraph "API Layer"
GW["Gateway (FastAPI)"]
OPT["Optimize Routes"]
UE["Unified Exceptions Middleware"]
end
subgraph "Kernel Orchestration"
CP["CoreProcessor"]
EH["ErrorHandler"]
end
subgraph "Math Engines"
AE["AmplitudeEngine"]
LT["LogTensorArchitecture"]
end
subgraph "Omni-Compiler"
FE["Frontend Parser"]
IR["IR Builder"]
OT["Optimizer (O.R.I.G.A.M.I.)"]
BE["Backend Emitter"]
end
GW --> OPT
OPT --> CP
CP --> AE
CP --> LT
CP --> FE
FE --> IR
IR --> OT
OT --> BE
BE --> GW
UE -.-> GW
EH -.-> CP
```

**Diagram sources**
- [gateway.py:163-576](file://api/gateway.py#L163-L576)
- [optimize.py:92-221](file://api/routes/optimize.py#L92-L221)
- [core_processor.py:124-327](file://kernel/core_processor.py#L124-L327)
- [amplitude_engine.py:25-134](file://core/amplitude_engine.py#L25-L134)
- [log_tensor.py:21-124](file://core/log_tensor.py#L21-L124)
- [frontend.py:128-164](file://core/omni_compiler/frontend.py#L128-L164)
- [ir.py:92-123](file://core/omni_compiler/ir.py#L92-L123)
- [optimizer.py:137-171](file://core/omni_compiler/optimizer.py#L137-L171)
- [backend.py:261-341](file://core/omni_compiler/backend.py#L261-L341)

**Section sources**
- [gateway.py:163-576](file://api/gateway.py#L163-L576)
- [optimize.py:92-221](file://api/routes/optimize.py#L92-L221)
- [core_processor.py:124-327](file://kernel/core_processor.py#L124-L327)

## Core Components
- Frontend: Parses textual descriptions and builds a quantum IR graph with instruction sequences and metadata.
- IR: Defines the instruction set, algorithm families, and graph structure for tensor networks.
- Optimizer: Applies cache-aware folding and reordering to produce tiled instruction sequences.
- Backend: Emits target-specific firmware/source code for bare-metal and virtual environments.

**Section sources**
- [frontend.py:128-164](file://core/omni_compiler/frontend.py#L128-L164)
- [ir.py:17-123](file://core/omni_compiler/ir.py#L17-L123)
- [optimizer.py:137-189](file://core/omni_compiler/optimizer.py#L137-L189)
- [backend.py:261-401](file://core/omni_compiler/backend.py#L261-L401)

## Architecture Overview
The omni-compiler pipeline transforms a high-level description into optimized code for a chosen target architecture.

```mermaid
sequenceDiagram
participant Client as "Client"
participant API as "Optimize Route"
participant Kernel as "CoreProcessor"
participant FE as "Frontend"
participant IR as "QIR"
participant OT as "Optimizer"
participant BE as "Backend"
Client->>API : POST /api/v1/optimize
API->>Kernel : process(qubits, targets, license)
Kernel->>FE : parse(description, qubits, params)
FE->>IR : build QIR (instructions + metadata)
Kernel->>OT : optimize(QIR, arch)
OT->>IR : attach tensor_graph + metadata
Kernel->>BE : emit(QIR, target)
BE-->>Kernel : generated_code
Kernel-->>API : ComputationResult
API-->>Client : OptimizeResponse
```

**Diagram sources**
- [optimize.py:92-221](file://api/routes/optimize.py#L92-L221)
- [core_processor.py:124-327](file://kernel/core_processor.py#L124-L327)
- [frontend.py:128-164](file://core/omni_compiler/frontend.py#L128-L164)
- [ir.py:92-123](file://core/omni_compiler/ir.py#L92-L123)
- [optimizer.py:137-171](file://core/omni_compiler/optimizer.py#L137-L171)
- [backend.py:261-341](file://core/omni_compiler/backend.py#L261-L341)

## Detailed Component Analysis

### Frontend: Parsing and Algorithm Classification
The frontend classifies algorithms by keywords and constructs a QIR for known templates. It supports Grover search, QFT, QPE, Shor’s algorithm, and Givens rotations. Unknown descriptions fall back to Grover IR.

Key responsibilities:
- Keyword-based classification into AlgorithmFamily
- Template-based IR construction for standard algorithms
- Parameter extraction and validation for template arguments

Extending the frontend:
- Add new algorithm keywords and templates in the classification and builder functions
- Introduce new instruction mappings in the gate map
- Extend parameter parsing to support new templates

```mermaid
flowchart TD
Start(["parse(description, n_qubits, params)"]) --> Classify["classify_algorithm(description, n_qubits)"]
Classify --> Decision{"Known algorithm?"}
Decision --> |Shor/QPE/QFT/Givens| BuildTemplate["build_*_ir(...)"]
Decision --> |Grover fallback| BuildGrover["build_grover_ir(...)"]
BuildTemplate --> ReturnIR["return QIR"]
BuildGrover --> ReturnIR
```

**Diagram sources**
- [frontend.py:53-164](file://core/omni_compiler/frontend.py#L53-L164)

**Section sources**
- [frontend.py:21-164](file://core/omni_compiler/frontend.py#L21-L164)

### IR: Instruction Set and Graph Model
The IR defines:
- AlgorithmFamily: AMPLITUDE, PHASE, HYBRID
- TargetArch: supported bare-metal and virtual targets
- InstructionType: AQPU opcodes for amplitude, phase, and common operations
- QInstruction: single instruction node with opcode, qubits, and params
- QIR: instruction list plus tensor_graph and metadata
- TensorNode: dependency graph node for optimizer

Extending the IR:
- Add new InstructionType values for new AQPU opcodes
- Extend QIR metadata to carry new optimization hints
- Add new TargetArch entries for additional backends

```mermaid
classDiagram
class AlgorithmFamily {
+AMPLITUDE
+PHASE
+HYBRID
}
class TargetArch {
+STM32_M4
+STM32_M7
+X86_64
+RISCV32
+WASM32
+FPGA_VERILOG
+GENERIC_C
}
class InstructionType {
+COLLAPSE
+MASK_SEARCH
+LOG_REDUCE
+QFT
+IQFT
+PHASE_SHIFT
+GIVENS
+PHASE_EST
+PERIOD_FIND
+FMA_CPLX
+BITREV_SWAP
+HADAMARD
+MEASURE
+MEASURE_PHASE
+INIT_UNIFORM
+RESET
}
class QInstruction {
+opcode
+qubits
+params
+comment
}
class TensorNode {
+node_id
+instruction
+inputs
+outputs
+tile_id
+memory_bytes
}
class QIR {
+name
+family
+n_qubits
+instructions
+tensor_graph
+metadata
+target_arch
+generated_code
+estimated_cycles
+add(opcode, qubits?, params?)
}
QIR --> QInstruction : "contains"
QIR --> TensorNode : "builds"
QInstruction --> InstructionType : "uses"
QIR --> AlgorithmFamily : "classified as"
QIR --> TargetArch : "emitted for"
```

**Diagram sources**
- [ir.py:17-123](file://core/omni_compiler/ir.py#L17-L123)

**Section sources**
- [ir.py:17-123](file://core/omni_compiler/ir.py#L17-L123)

### Optimizer: Tensor Network Folding and Tiling
The optimizer converts the linear instruction list into a dependency graph and applies:
- Memory estimation per instruction
- Bit-reversal reordering for QFT locality
- L1-cache-aware tiling to minimize memory traffic
- Metadata updates for reporting and backend consumption

Extending the optimizer:
- Add memory estimates for new instructions
- Introduce new reordering heuristics
- Implement custom tiling strategies for specialized architectures

```mermaid
flowchart TD
Start(["optimize(QIR, arch)"]) --> Profile["Select cache profile by arch"]
Profile --> BuildGraph["Build TensorGraph (nodes with memory)"]
BuildGraph --> Reorder["Reorder for locality (e.g., QFT + BITREV)"]
Reorder --> AssignTiles["Assign tiles to respect L1 budget"]
AssignTiles --> Metadata["Update metadata (n_tiles, sizes, fits)"]
Metadata --> ReturnIR["Return optimized QIR"]
```

**Diagram sources**
- [optimizer.py:137-171](file://core/omni_compiler/optimizer.py#L137-L171)

**Section sources**
- [optimizer.py:21-189](file://core/omni_compiler/optimizer.py#L21-L189)

### Backend: Target-Specific Code Generation
The backend emits firmware/source code for:
- STM32 Cortex-M4/M7 (Rust, PUF armor)
- x86_64 (Rust std)
- RISC-V 32 (C99)
- WASM32 (Rust → wasm32-unknown-unknown)
- Generic C (portable C99)
- FPGA Verilog (structural RTL stub)

Extending the backend:
- Add new instruction emitters for new AQPU opcodes
- Implement new target wrappers and prologues/epilogues
- Integrate new PUF or security mechanisms per target

```mermaid
sequenceDiagram
participant OT as "Optimizer"
participant IR as "QIR"
participant BE as "Backend.emit"
participant Target as "Target Arch"
OT-->>IR : optimized tensor_graph + metadata
BE->>IR : read instructions + metadata
BE->>Target : emit code (template + instruction emitters)
Target-->>BE : compiled artifact
BE-->>IR : generated_code + target_arch
```

**Diagram sources**
- [backend.py:261-341](file://core/omni_compiler/backend.py#L261-L341)

**Section sources**
- [backend.py:28-401](file://core/omni_compiler/backend.py#L28-L401)

### Integration with Math Engines and Kernel
The API routes integrate the omni-compiler with the three-engine architecture:
- Rust Native (up to 1,023 qubits)
- WASM Log-Scalar (up to 5 billion qubits)
- WASM Unlimited Sovereign (arbitrary qubits)

CoreProcessor orchestrates license validation, resource checks, engine selection, execution, and monitoring.

```mermaid
graph TB
subgraph "API"
OPT["/api/v1/optimize"]
ES["_engine_shared"]
end
subgraph "Kernel"
CP["CoreProcessor"]
EH["ErrorHandler"]
end
subgraph "Engines"
RN["Rust Native"]
WT["WASM Log-Scalar"]
WU["WASM Unlimited"]
end
OPT --> ES
ES --> CP
CP --> RN
CP --> WT
CP --> WU
CP --> EH
```

**Diagram sources**
- [optimize.py:92-221](file://api/routes/optimize.py#L92-L221)
- [_engine_shared.py:235-312](file://api/routes/_engine_shared.py#L235-L312)
- [core_processor.py:124-327](file://kernel/core_processor.py#L124-L327)
- [error_handler.py:206-311](file://kernel/error_handler.py#L206-L311)

**Section sources**
- [optimize.py:92-221](file://api/routes/optimize.py#L92-L221)
- [_engine_shared.py:235-312](file://api/routes/_engine_shared.py#L235-L312)
- [core_processor.py:124-327](file://kernel/core_processor.py#L124-L327)
- [error_handler.py:206-311](file://kernel/error_handler.py#L206-L311)

## Dependency Analysis
The omni-compiler components depend on each other in a strict pipeline. The frontend depends on the IR definitions, the optimizer consumes the IR and produces a modified IR, and the backend consumes the optimized IR to produce code.

```mermaid
graph LR
FE["frontend.py"] --> IR["ir.py"]
IR --> OT["optimizer.py"]
OT --> BE["backend.py"]
BE --> FE
```

**Diagram sources**
- [frontend.py:16-18](file://core/omni_compiler/frontend.py#L16-L18)
- [ir.py:16-18](file://core/omni_compiler/ir.py#L16-L18)
- [optimizer.py:18-18](file://core/omni_compiler/optimizer.py#L18-L18)
- [backend.py:25-25](file://core/omni_compiler/backend.py#L25-L25)

**Section sources**
- [frontend.py:16-18](file://core/omni_compiler/frontend.py#L16-L18)
- [ir.py:16-18](file://core/omni_compiler/ir.py#L16-L18)
- [optimizer.py:18-18](file://core/omni_compiler/optimizer.py#L18-L18)
- [backend.py:25-25](file://core/omni_compiler/backend.py#L25-L25)

## Performance Considerations
- Cache-aware tiling: The optimizer assigns tiles to respect L1 cache budgets, minimizing memory bandwidth and improving throughput.
- Instruction locality: Reordering QFT with BITREV reduces cache misses.
- Engine selection: The kernel selects the most efficient engine for the qubit count and license tier.
- Circuit breaker: Prevents cascading failures by temporarily blocking requests after repeated engine failures.
- Threading and caching: Module-level caches for WASM and Rust engines reduce initialization overhead.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Error handling middleware: Centralized exception handling sanitizes messages and logs with severity levels.
- Kernel error categories: License, resource, engine, validation, and system errors are categorized and tracked.
- Graceful degradation: The system can return fallback results when engines fail.
- Circuit breaker: Temporarily blocks requests to protect the system during engine degradation.

**Section sources**
- [unified_exceptions.py:23-298](file://api/middleware/unified_exceptions.py#L23-L298)
- [error_handler.py:206-625](file://kernel/error_handler.py#L206-L625)
- [_engine_shared.py:47-121](file://api/routes/_engine_shared.py#L47-L121)

## Conclusion
The omni-compiler architecture in A.B.S.O.L.U.T.E. provides a robust pipeline from high-level quantum descriptions to optimized, target-specific code. Its modular design enables straightforward extensions: adding new operators, expanding syntax, introducing custom optimization passes, and supporting new execution environments. The integration with math engines and the kernel ensures scalable, secure, and monitored execution across diverse qubit scales.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### How to Add New Mathematical Operators
- Define a new InstructionType in the IR and map it to a backend emitter.
- Extend the frontend to recognize new operator syntax and construct QIR nodes.
- Update the optimizer with memory estimates and reordering rules if applicable.
- Add target-specific instruction emission in the backend.

**Section sources**
- [ir.py:35-64](file://core/omni_compiler/ir.py#L35-L64)
- [frontend.py:38-48](file://core/omni_compiler/frontend.py#L38-L48)
- [optimizer.py:50-80](file://core/omni_compiler/optimizer.py#L50-L80)
- [backend.py:65-154](file://core/omni_compiler/backend.py#L65-L154)

### How to Extend Syntax Grammar
- Add keyword or pattern recognition in the frontend classification and template builders.
- Extend parameter parsing to support new operator parameters.
- Ensure validation and fallback behavior for unknown inputs.

**Section sources**
- [frontend.py:21-164](file://core/omni_compiler/frontend.py#L21-L164)

### How to Define Operator Precedence
- The frontend currently recognizes operators via keyword matching and template dispatch. To introduce precedence, define a parser that tokenizes and applies operator precedence rules before building QIR nodes.
- Maintain backward compatibility by keeping recognized keywords intact.

[No sources needed since this section provides general guidance]

### How to Create Custom Optimization Passes
- Add new passes in the optimizer module that transform the tensor graph or instruction ordering.
- Ensure passes update QIR metadata and preserve correctness.
- Integrate passes into the optimize() pipeline in the correct order.

**Section sources**
- [optimizer.py:83-133](file://core/omni_compiler/optimizer.py#L83-L133)

### Examples: Implementing New Functions and Generating Optimized Code
- Implement a new AQPU instruction in the backend emitters and map it to IR instructions.
- Add a new algorithm template in the frontend that builds the corresponding QIR.
- Run the optimizer to fold and tile the IR, then emit code for the desired target.

**Section sources**
- [backend.py:65-154](file://core/omni_compiler/backend.py#L65-L154)
- [frontend.py:72-124](file://core/omni_compiler/frontend.py#L72-L124)
- [optimizer.py:137-171](file://core/omni_compiler/optimizer.py#L137-L171)
- [backend.py:261-341](file://core/omni_compiler/backend.py#L261-L341)

### Compilation Pipeline: From Source to Executable
- Frontend parses and classifies the algorithm description into QIR.
- Optimizer folds the IR into cache-friendly tiles and updates metadata.
- Backend emits target-specific firmware/source code.
- The API routes orchestrate engine execution and return results.

**Section sources**
- [frontend.py:128-164](file://core/omni_compiler/frontend.py#L128-L164)
- [optimizer.py:137-171](file://core/omni_compiler/optimizer.py#L137-L171)
- [backend.py:261-341](file://core/omni_compiler/backend.py#L261-L341)
- [optimize.py:92-221](file://api/routes/optimize.py#L92-L221)
- [core_processor.py:124-327](file://kernel/core_processor.py#L124-L327)