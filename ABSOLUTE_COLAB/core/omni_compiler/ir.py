"""
T.A.I.L. — Tensor Algebraic Intermediate Language
Quantum Intermediate Representation (Q-IR) for O.M.N.I. Compiler.

Every quantum algorithm is parsed into a QIR graph of QInstructions.
The O.R.I.G.A.M.I. optimizer folds this graph; the backend emits code.

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, List, Optional


class AlgorithmFamily(Enum):
    """Top-level classification of quantum algorithm family."""
    AMPLITUDE = "amplitude"   # Grover-type — existing O(1) engine
    PHASE     = "phase"       # QFT-type    — new Phase Engine
    HYBRID    = "hybrid"      # Both families present


class TargetArch(Enum):
    """Supported bare-metal compilation targets."""
    STM32_M4    = "stm32_cortex_m4"   # ARM Cortex-M4, 128–512 KB SRAM, DAC
    STM32_M7    = "stm32_cortex_m7"   # ARM Cortex-M7, FPU, 512 KB SRAM
    X86_64      = "x86_64"            # Server / laptop (AVX2/AVX-512)
    RISCV32     = "riscv32"           # Embedded RISC-V (ESP32-S3, etc.)
    WASM32      = "wasm32"            # WebAssembly (browser / edge)
    FPGA_VERILOG = "fpga_verilog"     # Verilog RTL for FPGA synthesis
    GENERIC_C   = "generic_c"         # Portable C99 (any target)


class InstructionType(Enum):
    """
    AQPU Instruction Set Architecture (ISA) opcodes.

    Amplitude branch  — routes to existing O(1) engine
    Phase branch      — routes to PhaseEngine
    Common            — both branches
    """
    # ── Amplitude branch ──────────────────────────────────────────────────
    COLLAPSE        = auto()  # AQPU_COLLAPSE  — O(1) amplitude collapse
    MASK_SEARCH     = auto()  # AQPU_MASK      — bitwise target search
    LOG_REDUCE      = auto()  # AQPU_LOG_REDUCE — LogSumExp in log-space

    # ── Phase branch ──────────────────────────────────────────────────────
    QFT             = auto()  # AQPU_QFT       — Quantum Fourier Transform
    IQFT            = auto()  # AQPU_IQFT      — Inverse QFT
    PHASE_SHIFT     = auto()  # AQPU_PHASE     — diagonal phase shift
    GIVENS          = auto()  # AQPU_GIVENS    — Givens rotation G(i,j,θ,φ)
    PHASE_EST       = auto()  # AQPU_QPE       — phase estimation
    PERIOD_FIND     = auto()  # AQPU_SHOR      — Shor period finding

    # ── Common ────────────────────────────────────────────────────────────
    FMA_CPLX        = auto()  # AQPU_FMA_CPLX  — complex FMA: (A+iB)*(C+iD)+(E+iF)
    BITREV_SWAP     = auto()  # AQPU_BITREV    — bit-reversal permutation (QFT helper)
    HADAMARD        = auto()  # AQPU_H         — single-qubit Hadamard
    MEASURE         = auto()  # AQPU_MEASURE   — measure + collapse
    MEASURE_PHASE   = auto()  # AQPU_MPHASE    — measure dominant phase
    INIT_UNIFORM    = auto()  # AQPU_UNIFORM   — set uniform superposition
    RESET           = auto()  # AQPU_RESET     — reset to |0⟩


@dataclass
class QInstruction:
    """Single AQPU instruction node in the Q-IR graph."""
    opcode: InstructionType
    qubits: List[int] = field(default_factory=list)   # qubit indices involved
    params: Dict[str, Any] = field(default_factory=dict)  # e.g. {"theta": 1.57}
    comment: str = ""

    def __str__(self) -> str:
        p = ", ".join(f"{k}={v}" for k, v in self.params.items())
        q = str(self.qubits) if self.qubits else "[]"
        return f"{self.opcode.name}  qubits={q}  {p}"


@dataclass
class TensorNode:
    """Node in the O.R.I.G.A.M.I. tensor network graph."""
    node_id: int
    instruction: QInstruction
    inputs: List[int] = field(default_factory=list)   # predecessor node IDs
    outputs: List[int] = field(default_factory=list)  # successor node IDs
    tile_id: Optional[int] = None    # assigned cache tile after folding
    memory_bytes: int = 0            # estimated working set size


@dataclass
class QIR:
    """
    Quantum Intermediate Representation — T.A.I.L. graph.
    Produced by the frontend; consumed by O.R.I.G.A.M.I. optimizer and backend.
    """
    name: str
    family: AlgorithmFamily
    n_qubits: int
    instructions: List[QInstruction] = field(default_factory=list)
    tensor_graph: List[TensorNode] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # Compilation artifacts (filled by backend)
    target_arch: Optional[TargetArch] = None
    generated_code: Optional[str] = None
    estimated_cycles: Optional[int] = None

    def add(self, opcode: InstructionType,
            qubits: List[int] | None = None,
            **params: Any) -> QIR:
        """Fluent instruction builder."""
        self.instructions.append(
            QInstruction(opcode=opcode, qubits=qubits or [], params=params)
        )
        return self

    def __repr__(self) -> str:
        return (
            f"QIR(name={self.name!r}, family={self.family.value}, "
            f"n_qubits={self.n_qubits}, instructions={len(self.instructions)})"
        )
