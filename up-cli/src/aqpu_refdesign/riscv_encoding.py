# -*- coding: utf-8 -*-
"""
RISC-V RV32IMFC + AQPU Extension — Opcode Encoding
RealityForge Ω-7 MAXIMA | ULTRA-SECRET
Author: Mironov Mykhailo Viktorovych

RISC-V opcode space allocation:
  custom-0: opcode=0x0B — reserved future
  custom-1: opcode=0x2B — AQPU ISA v2.0 (this module)
  custom-2: opcode=0x5B — reserved future
  custom-3: opcode=0x7B — reserved future

RV32IMFC baseline ISA:
  I = Integer base
  M = Multiply/Divide (MUL, DIV, REM)
  F = Single-precision Float (FPU) — critical for AQPU on Cortex-M4F
  C = Compressed 16-bit instructions (code density for 8MB Flash)
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Optional


# ── RISC-V standard opcodes (RV32I subset relevant to AQPU) ──────────────────

class RV32Opcode(IntEnum):
    LOAD    = 0x03
    STORE   = 0x23
    BRANCH  = 0x63
    JAL     = 0x6F
    JALR    = 0x67
    LUI     = 0x37
    AUIPC   = 0x17
    OP      = 0x33   # R-type arithmetic
    OP_IMM  = 0x13   # I-type arithmetic
    OP_FP   = 0x53   # F-extension floating point
    CUSTOM1 = 0x2B   # ← AQPU ISA v2.0


class AQPUOpcode(IntEnum):
    """AQPU instruction opcodes within custom-1 space (funct3 field)."""
    COLLAPSE = 0b000
    PHASE    = 0b001
    DAC16    = 0b010
    FMA      = 0b011
    LOGRED   = 0b100


# ── RISC-V register file (ABI names) ─────────────────────────────────────────

ABI_NAMES = {
    0: "zero", 1: "ra",  2: "sp",  3: "gp",
    4: "tp",   5: "t0",  6: "t1",  7: "t2",
    8: "s0",   9: "s1",  10: "a0", 11: "a1",
    12: "a2",  13: "a3", 14: "a4", 15: "a5",
    16: "a6",  17: "a7", 18: "s2", 19: "s3",
    20: "s4",  21: "s5", 22: "s6", 23: "s7",
    24: "s8",  25: "s9", 26: "s10",27: "s11",
    28: "t3",  29: "t4", 30: "t5", 31: "t6",
}

# AQPU register convention (soft ABI):
#   a0-a7  (x10-x17) — AQPU operands and results
#   t0-t6  (x5-x7, x28-x31) — AQPU temporaries
#   s0-s11 (x8-x9, x18-x27) — caller-saved AQPU state


# ── Encoder ───────────────────────────────────────────────────────────────────

@dataclass
class EncodedInstruction:
    word:     int    # 32-bit machine word
    mnemonic: str
    rd:       int
    rs1:      int
    rs2:      int
    asm:      str    # assembly text

    def hex(self) -> str:
        return f"0x{self.word:08X}"

    def binary(self) -> str:
        b = f"{self.word:032b}"
        # Pretty print with field separators
        return f"{b[0:7]}_{b[7:12]}_{b[12:17]}_{b[17:20]}_{b[20:27]}_{b[27:32]}"


class RISCVAQPUEncoder:
    """
    Encodes AQPU ISA v2.0 instructions as RISC-V custom-1 machine words.
    Also generates GAS (GNU Assembler) .insn directives for toolchain integration.
    """

    OPCODE = int(RV32Opcode.CUSTOM1)
    FUNCT7 = 0b000_0000  # RealityForge vendor reserved

    @classmethod
    def encode(cls, op: AQPUOpcode, rd: int, rs1: int,
               rs2: int = 0) -> EncodedInstruction:
        """Encode a single AQPU instruction."""
        cls._validate_regs(rd, rs1, rs2)
        word = (
            (cls.FUNCT7 << 25) |
            (rs2        << 20) |
            (rs1        << 15) |
            (int(op)    << 12) |
            (rd         <<  7) |
            cls.OPCODE
        )
        name = op.name
        if rs2:
            asm = f"AQPU.{name} {ABI_NAMES[rd]}, {ABI_NAMES[rs1]}, {ABI_NAMES[rs2]}"
        else:
            asm = f"AQPU.{name} {ABI_NAMES[rd]}, {ABI_NAMES[rs1]}"
        return EncodedInstruction(word=word, mnemonic=name,
                                   rd=rd, rs1=rs1, rs2=rs2, asm=asm)

    @classmethod
    def collapse(cls, rd: int = 10, rs1: int = 10) -> EncodedInstruction:
        """AQPU.COLLAPSE rd, rs1  — rs1=n_qubits → rd=dominant_amplitude"""
        return cls.encode(AQPUOpcode.COLLAPSE, rd, rs1)

    @classmethod
    def phase(cls, rd: int = 10, rs1: int = 10,
              rs2: int = 11) -> EncodedInstruction:
        """AQPU.PHASE rd, rs1, rs2  — rs1=amplitude, rs2=theta → rd=x, [rd+1]=y"""
        return cls.encode(AQPUOpcode.PHASE, rd, rs1, rs2)

    @classmethod
    def dac16(cls, rd: int = 10, rs1: int = 10) -> EncodedInstruction:
        """AQPU.DAC16 rd, rs1  — rs1=amplitude → rd=DAC_value[0,65535]"""
        return cls.encode(AQPUOpcode.DAC16, rd, rs1)

    @classmethod
    def fma(cls, rd: int = 10, rs1: int = 10,
            rs2: int = 11) -> EncodedInstruction:
        """AQPU.FMA rd, rs1, rs2  — complex FMA via register pairs"""
        return cls.encode(AQPUOpcode.FMA, rd, rs1, rs2)

    @classmethod
    def logred(cls, rd: int = 10, rs1: int = 10) -> EncodedInstruction:
        """AQPU.LOGRED rd, rs1  — rs1=ptr to log-array, rd=log-sum-exp result"""
        return cls.encode(AQPUOpcode.LOGRED, rd, rs1)

    @classmethod
    def gas_insn(cls, instr: EncodedInstruction) -> str:
        """
        Generate GNU Assembler .insn directive for toolchain integration.
        Allows using AQPU instructions before official GCC/LLVM support.
        """
        return (
            f"# {instr.asm}\n"
            f".insn r CUSTOM1, {instr.funct3 if hasattr(instr,'funct3') else (instr.word>>12)&7},"
            f" {cls.FUNCT7}, x{instr.rd}, x{instr.rs1}, x{instr.rs2}"
        )

    @classmethod
    def generate_header(cls) -> str:
        """Generate C header with AQPU intrinsics for RISC-V GCC."""
        lines = [
            "/* aqpu_intrinsics.h — AQPU ISA v2.0 for RISC-V RV32IMFC */",
            "/* Generated by RealityForge RISCVAQPUEncoder */",
            "#pragma once",
            "#include <stdint.h>",
            "",
            "#define AQPU_CUSTOM1 0x2B",
            "",
        ]
        # COLLAPSE
        lines += [
            "static inline float aqpu_collapse(uint32_t n_qubits) {",
            "    float result;",
            "    __asm__ volatile (",
            '        ".insn r 0x2B, 0, 0, %0, %1, x0\\n"',
            '        : "=f"(result) : "r"(n_qubits)',
            "    );",
            "    return result;",
            "}",
            "",
        ]
        # DAC16
        lines += [
            "static inline uint32_t aqpu_dac16(float amplitude) {",
            "    uint32_t result;",
            "    __asm__ volatile (",
            '        ".insn r 0x2B, 2, 0, %0, %1, x0\\n"',
            '        : "=r"(result) : "f"(amplitude)',
            "    );",
            "    return result;",
            "}",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _validate_regs(*regs: int) -> None:
        for r in regs:
            if not (0 <= r <= 31):
                raise ValueError(f"Register index {r} out of range [0, 31]")


# ── Chip memory map ───────────────────────────────────────────────────────────

MEMORY_MAP = {
    "flash_base":  0x0000_0000,
    "flash_size":  0x0080_0000,  # 8MB
    "sram_base":   0x2000_0000,
    "sram_size":   0x0020_0000,  # 2MB
    "periph_base": 0x4000_0000,
    "aqpu_base":   0x5000_0000,  # AQPU coprocessor registers
    "dac_reg":     0x5000_0010,  # 16-bit DAC output register
    "puf_reg":     0x5000_0020,  # PUF seed register (write-once OTP)
    "spi_base":    0x4001_3000,  # SPI1 base
    "uart_base":   0x4000_4400,  # UART1 base
}

LINKER_SCRIPT = """\
/* AQPU Reference Design v1 — Linker Script for RISC-V RV32IMFC */
/* RealityForge Ω-7 MAXIMA | ULTRA-SECRET                        */

MEMORY
{
  FLASH (rx)  : ORIGIN = 0x00000000, LENGTH = 8M
  SRAM  (rwx) : ORIGIN = 0x20000000, LENGTH = 2M
}

ENTRY(_start)

SECTIONS
{
  .text : {
    KEEP(*(.vectors))
    *(.text .text.*)
    *(.rodata .rodata.*)
    . = ALIGN(4);
  } > FLASH

  .data : AT(ADDR(.text) + SIZEOF(.text)) {
    _data_start = .;
    *(.data .data.*)
    . = ALIGN(4);
    _data_end = .;
  } > SRAM

  .bss : {
    _bss_start = .;
    *(.bss .bss.*)
    *(COMMON)
    . = ALIGN(4);
    _bss_end = .;
  } > SRAM

  /* AQPU static tensor buffers — Morton Z-curve addressed */
  .aqpu_tensors (NOLOAD) : {
    . = ALIGN(64);
    _aqpu_tensor_start = .;
    *(.aqpu_tensors)
    . = ALIGN(64);
    _aqpu_tensor_end = .;
  } > SRAM

  _stack_top = ORIGIN(SRAM) + LENGTH(SRAM);
}
"""
