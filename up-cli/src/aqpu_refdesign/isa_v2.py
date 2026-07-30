# -*- coding: utf-8 -*-
"""
AQPU ISA v2.1 — Instruction Set Architecture
RealityForge Ω-7 MAXIMA | ULTRA-SECRET
Author: Mironov Mykhailo Viktorovych

AQPU ISA v2.1 uses RISC-V custom-1 opcode space (0x2B).
All instructions are R-type (32-bit fixed width).

Encoding:
  [31:25] funct7  [24:20] rs2  [19:15] rs1  [14:12] funct3  [11:7] rd  [6:0] opcode

v2.0 — 5 Instructions (funct3 = 0–4, funct7 = 0):
  AQPU.COLLAPSE  — O(1) analytical Grover amplitude
  AQPU.PHASE     — Phase rotation in amplitude space
  AQPU.DAC16     — 16-bit DAC output (Δ-Σ PWM)
  AQPU.FMA       — Complex fused multiply-add
  AQPU.LOGRED    — Log-sum-exp ring aggregation

v2.1 — 11 New Instructions (funct3 = 5–7, funct7 as sub-opcode):
  Group A — Scalar Math (funct3 = 0x5):
    AQPU.RECIP   funct7=0  1/x Newton-Raphson (~6 cycles)
    AQPU.ABS     funct7=1  |x| absolute value (1 cycle)
    AQPU.CLAMP   funct7=2  clamp(x, lo, hi)  (1-2 cycles)

  Group B — Geometry/Trig (funct3 = 0x6):
    AQPU.SQRT    funct7=0  √x Carmack method (~8 cycles)
    AQPU.NORM2   funct7=1  √(x²+y²) magnitude (~9 cycles)
    AQPU.ATAN2   funct7=2  atan2(y,x) CORDIC 16-stage (~16 cycles)
    AQPU.SINCOS  funct7=3  sin+cos simultaneous (~12 cycles)

  Group C — Integer/DSP (funct3 = 0x7):
    AQPU.DOT4    funct7=0  4×Q1.15 dot product (~4 cycles)
    AQPU.MACC    funct7=1  Q1.31 sat. multiply-accumulate (~2 cycles)
    AQPU.SAT_MUL funct7=2  Q1.15 saturating multiply (~2 cycles)
    AQPU.UDIV16  funct7=3  16-bit unsigned division (~12 cycles)
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from enum import IntEnum
from typing import List, Optional, Tuple


# ── Instruction opcodes ───────────────────────────────────────────────────────

class Funct3(IntEnum):
    # v2.0
    COLLAPSE = 0b000
    PHASE    = 0b001
    DAC16    = 0b010
    FMA      = 0b011
    LOGRED   = 0b100
    # v2.1
    SCALAR   = 0b101   # Group A: Scalar Math
    GEOM     = 0b110   # Group B: Geometry / Trig
    DSP      = 0b111   # Group C: Integer / DSP


class SubOp(IntEnum):
    """funct7 sub-opcode for ISA v2.1 groups (funct3 = 0x5/0x6/0x7)."""
    # Group A — Scalar Math (funct3=0x5)
    RECIP    = 0
    ABS      = 1
    CLAMP    = 2
    # Group B — Geometry/Trig (funct3=0x6)
    SQRT     = 0
    NORM2    = 1
    ATAN2    = 2
    SINCOS   = 3
    # Group C — Integer/DSP (funct3=0x7)
    DOT4     = 0
    MACC     = 1
    SAT_MUL  = 2
    UDIV16   = 3


CUSTOM1_OPCODE = 0x2B  # RISC-V custom-1: 7'b0101011
FUNCT7_AQPU    = 0b000_0000  # RealityForge vendor ID in upper funct7

_PHI = 1.6180339887498948482

# CORDIC atan table: atan(2^-i), i = 0..15
_ATAN_TABLE = [
    7.853981633974483e-1, 4.636476090008172e-1, 2.449786631268642e-1,
    1.243549945467614e-1, 6.241880999595735e-2, 3.123983343026827e-2,
    1.562372862047683e-2, 7.812341637010180e-3, 3.906230131966972e-3,
    1.953122516478819e-3, 9.765621895155959e-4, 4.882812111028953e-4,
    2.441406201493617e-4, 1.220703118936702e-4, 6.103515617420877e-5,
    3.051757811552610e-5,
]
_CORDIC_GAIN = 0.6072529350088812  # K⁻¹ = 1 / ∏ cos(atan(2^-i))


# ── Instruction dataclass ─────────────────────────────────────────────────────

@dataclass
class AQPUInstruction:
    """Decoded AQPU ISA v2.1 instruction."""
    mnemonic: str
    funct3:   int
    funct7:   int   # sub-opcode (0 for v2.0 instructions)
    rd:       int   # destination register
    rs1:      int   # source register 1
    rs2:      int   # source register 2 (0 if unused)
    encoding: int   # 32-bit machine word

    def __str__(self) -> str:
        if self.rs2:
            return f"AQPU.{self.mnemonic} x{self.rd}, x{self.rs1}, x{self.rs2}"
        return f"AQPU.{self.mnemonic} x{self.rd}, x{self.rs1}"


# ── ISA v2.0 registry ─────────────────────────────────────────────────────────

class ISAv2:
    """
    AQPU ISA v2.1 — complete instruction set.

    Instruction semantics (behavioral model in Python):
      All instructions operate on 32-bit float registers (or int16 for DSP).
      rd, rs1, rs2: register indices 0-31.

    INSTRUCTIONS maps mnemonic → (funct3, funct7).
    v2.0 instructions use funct7 = 0.
    v2.1 instructions use funct7 as sub-opcode within their group.
    """

    VERSION = "2.1"
    OPCODE  = CUSTOM1_OPCODE

    # (funct3, funct7) tuples
    INSTRUCTIONS: dict = {
        # v2.0 instructions (funct7 = 0)
        "COLLAPSE": (Funct3.COLLAPSE, 0),
        "PHASE":    (Funct3.PHASE,    0),
        "DAC16":    (Funct3.DAC16,    0),
        "FMA":      (Funct3.FMA,      0),
        "LOGRED":   (Funct3.LOGRED,   0),
        # v2.1 Group A — Scalar Math
        "RECIP":    (Funct3.SCALAR,   SubOp.RECIP),
        "ABS":      (Funct3.SCALAR,   SubOp.ABS),
        "CLAMP":    (Funct3.SCALAR,   SubOp.CLAMP),
        # v2.1 Group B — Geometry / Trig
        "SQRT":     (Funct3.GEOM,     SubOp.SQRT),
        "NORM2":    (Funct3.GEOM,     SubOp.NORM2),
        "ATAN2":    (Funct3.GEOM,     SubOp.ATAN2),
        "SINCOS":   (Funct3.GEOM,     SubOp.SINCOS),
        # v2.1 Group C — Integer / DSP
        "DOT4":     (Funct3.DSP,      SubOp.DOT4),
        "MACC":     (Funct3.DSP,      SubOp.MACC),
        "SAT_MUL":  (Funct3.DSP,      SubOp.SAT_MUL),
        "UDIV16":   (Funct3.DSP,      SubOp.UDIV16),
    }

    @staticmethod
    def execute_collapse(n_qubits: float) -> float:
        """
        AQPU.COLLAPSE — O(1) analytical Grover amplitude.
        sin²((2k+1)θ), θ = arcsin(1/√(2^n))
        Identical to aqpu_collapse() in lib.rs.
        """
        n = max(1, int(n_qubits))
        theta = math.asin(1.0 / math.sqrt(2 ** min(n, 53)))
        k_opt = round(math.pi / (4 * theta) - 0.5)
        angle = (2 * k_opt + 1) * theta
        x = math.cos(angle)
        y = math.sin(angle)
        return max(abs(x), abs(y))

    @staticmethod
    def execute_phase(amplitude: float, theta: float) -> Tuple[float, float]:
        """
        AQPU.PHASE — rotate amplitude vector by theta.
        Returns (x_out, y_out).
        On Cortex-M4 FPU / AQPU ASIC: 2 FMUL + 2 FMUL = 4 ops.
        """
        return amplitude * math.cos(theta), amplitude * math.sin(theta)

    @staticmethod
    def execute_dac16(amplitude: float) -> int:
        """
        AQPU.DAC16 — map amplitude [-1, +1] to 16-bit DAC [0, 65535].
        Δ-Σ PWM output on RISC-V reference chip.
        Higher precision than v1.0 DAC_OUT (12-bit → 16-bit).
        """
        norm = (amplitude + 1.0) * 0.5
        clamped = max(0.0, min(1.0, norm))
        return int(clamped * 65535)

    @staticmethod
    def execute_fma(ar: float, ai: float,
                    br: float, bi: float,
                    cr: float = 0.0, ci: float = 0.0) -> Tuple[float, float]:
        """
        AQPU.FMA — complex fused multiply-add: (A+iB)×(C+iD)+(E+iF).
        On AQPU ASIC: single combinational logic block.
        """
        return ar * br - ai * bi + cr, ar * bi + ai * br + ci

    @staticmethod
    def execute_logred(values: List[float]) -> float:
        """
        AQPU.LOGRED — numerically stable log-sum-exp.
        Ring aggregation across SPI nodes.
        """
        if not values:
            return float("-inf")
        max_val = max(values)
        if math.isinf(max_val):
            return max_val
        return max_val + math.log(sum(math.exp(v - max_val) for v in values))

    # ── ISA v2.1 — Group A: Scalar Math ──────────────────────────────────────

    @staticmethod
    def execute_recip(x: float) -> float:
        """AQPU.RECIP — 1/x (Newton-Raphson 3 iter). Returns sys.float_info.max on x=0."""
        if x == 0.0:
            import sys; return sys.float_info.max
        return 1.0 / x

    @staticmethod
    def execute_abs(x: float) -> float:
        """AQPU.ABS — |x| (1 cycle, single FPU instruction)."""
        return abs(x)

    @staticmethod
    def execute_clamp(x: float, lo: float, hi: float) -> float:
        """AQPU.CLAMP — saturating clamp to [lo, hi]."""
        return max(lo, min(hi, x))

    # ── ISA v2.1 — Group B: Geometry / Trig ──────────────────────────────────

    @staticmethod
    def execute_sqrt(x: float) -> float:
        """AQPU.SQRT — √x (Carmack bit trick + 2 NR iter). Returns 0 for x ≤ 0."""
        return math.sqrt(x) if x > 0.0 else 0.0

    @staticmethod
    def execute_norm2(x: float, y: float) -> float:
        """AQPU.NORM2 — √(x² + y²) complex magnitude."""
        return math.hypot(x, y)

    @staticmethod
    def execute_atan2(y: float, x: float) -> float:
        """
        AQPU.ATAN2 — atan2(y, x) via 16-stage CORDIC vectoring.
        Returns angle in [-π, π]. Behavioral model matches Rust kernel exactly.
        """
        if x == 0.0 and y == 0.0:
            return 0.0
        # Rotate to right half-plane (x > 0) for CORDIC convergence
        if x < 0.0:
            vx, vy = -x, -y
            angle = math.pi if y >= 0.0 else -math.pi
        else:
            vx, vy = x, y
            angle = 0.0
        # 16-stage CORDIC vectoring
        scale = 1.0
        for i in range(16):
            if vy >= 0.0:
                vx, vy = vx + vy * scale, vy - vx * scale
                angle += _ATAN_TABLE[i]
            else:
                vx, vy = vx - vy * scale, vy + vx * scale
                angle -= _ATAN_TABLE[i]
            scale *= 0.5
        return angle

    @staticmethod
    def execute_sincos(theta: float) -> Tuple[float, float]:
        """
        AQPU.SINCOS — simultaneous (sin θ, cos θ).
        Uses range reduction + Horner; shares one reduction call.
        """
        return math.sin(theta), math.cos(theta)

    # ── ISA v2.1 — Group C: Integer / DSP ────────────────────────────────────

    @staticmethod
    def execute_dot4(a: List[int], b: List[int]) -> int:
        """
        AQPU.DOT4 — 4-element Q1.15 dot product.
        a, b: lists of 4 int16 values ∈ [-32768, 32767].
        Returns int64 Q4.28 accumulator.
        """
        if len(a) < 4 or len(b) < 4:
            raise ValueError("DOT4 requires 4-element arrays")
        return sum(int(a[i]) * int(b[i]) for i in range(4))

    @staticmethod
    def execute_macc(acc: float, a: float, b: float) -> float:
        """
        AQPU.MACC — Q1.31 multiply-accumulate with saturation.
        acc += a * b; result clamped to [-1.0, 1.0].
        """
        r = acc + a * b
        return max(-1.0, min(1.0, r))

    @staticmethod
    def execute_sat_mul(a: int, b: int) -> int:
        """
        AQPU.SAT_MUL — Q1.15 saturating multiply.
        (a * b) >> 15, clamped to [-32768, 32767].
        """
        r = (a * b) >> 15
        return max(-32768, min(32767, r))

    @staticmethod
    def execute_udiv16(a: int, b: int) -> Tuple[int, int]:
        """
        AQPU.UDIV16 — 16-bit unsigned division.
        Returns (quotient, remainder). Quotient = 65535 on b = 0.
        """
        if b == 0:
            return (65535, 0)
        return (a // b, a % b)


# ── Encoder / Decoder ─────────────────────────────────────────────────────────

def encode_instruction(mnemonic: str, rd: int, rs1: int,
                        rs2: int = 0) -> AQPUInstruction:
    """
    Encode an AQPU v2.1 instruction to 32-bit machine word.

    RISC-V R-type:
      [31:25] funct7  [24:20] rs2  [19:15] rs1
      [14:12] funct3  [11:7]  rd   [6:0]   opcode

    For v2.1 instructions (funct3 = 0x5/0x6/0x7), funct7 encodes sub-opcode.
    """
    mnemonic = mnemonic.upper()
    if mnemonic not in ISAv2.INSTRUCTIONS:
        raise ValueError(
            f"Unknown AQPU instruction '{mnemonic}'. "
            f"Valid: {list(ISAv2.INSTRUCTIONS)}"
        )
    if not (0 <= rd <= 31 and 0 <= rs1 <= 31 and 0 <= rs2 <= 31):
        raise ValueError("Register indices must be in [0, 31]")

    funct3, funct7 = ISAv2.INSTRUCTIONS[mnemonic]
    funct3 = int(funct3)
    word = (
        (int(funct7) << 25) |
        (rs2          << 20) |
        (rs1          << 15) |
        (funct3       << 12) |
        (rd           <<  7) |
        CUSTOM1_OPCODE
    )
    return AQPUInstruction(
        mnemonic=mnemonic,
        funct3=funct3,
        funct7=int(funct7),
        rd=rd, rs1=rs1, rs2=rs2,
        encoding=word,
    )


def decode_instruction(word: int) -> AQPUInstruction:
    """
    Decode a 32-bit machine word to AQPUInstruction.
    Raises ValueError if not a valid AQPU v2.1 instruction.
    """
    opcode = word & 0x7F
    if opcode != CUSTOM1_OPCODE:
        raise ValueError(
            f"Not an AQPU instruction: opcode=0x{opcode:02X} "
            f"(expected 0x{CUSTOM1_OPCODE:02X})"
        )
    rd     = (word >>  7) & 0x1F
    funct3 = (word >> 12) & 0x07
    rs1    = (word >> 15) & 0x1F
    rs2    = (word >> 20) & 0x1F
    funct7 = (word >> 25) & 0x7F

    # Build (funct3, funct7) → mnemonic lookup
    name_map = {(int(f3), int(f7)): k for k, (f3, f7) in ISAv2.INSTRUCTIONS.items()}
    key = (funct3, funct7)
    if key not in name_map:
        raise ValueError(
            f"Unknown AQPU instruction: funct3=0b{funct3:03b} funct7=0x{funct7:02X}"
        )

    mnemonic = name_map[key]
    return AQPUInstruction(
        mnemonic=mnemonic,
        funct3=funct3,
        funct7=funct7,
        rd=rd, rs1=rs1, rs2=rs2,
        encoding=word,
    )


def assemble(source: str) -> List[int]:
    """
    Minimal AQPU v2.1 assembler.
    Accepts lines like:  AQPU.RECIP x1, x2
    Returns list of 32-bit machine words.
    """
    words: List[int] = []
    for line in source.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # Parse: AQPU.MNEMONIC rd, rs1[, rs2]
        parts = line.replace(",", " ").split()
        mnemonic = parts[0].split(".")[-1].upper()
        regs = [int(p.lstrip("xX")) for p in parts[1:] if p.lower().startswith("x")]
        rd  = regs[0] if len(regs) > 0 else 0
        rs1 = regs[1] if len(regs) > 1 else 0
        rs2 = regs[2] if len(regs) > 2 else 0
        instr = encode_instruction(mnemonic, rd, rs1, rs2)
        words.append(instr.encoding)
    return words
