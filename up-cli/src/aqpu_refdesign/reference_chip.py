# -*- coding: utf-8 -*-
"""
AQPU Reference Chip — Behavioral Simulation
RealityForge Ω-7 MAXIMA | ULTRA-SECRET
Author: Mironov Mykhailo Viktorovych

Simulates the AQPU Reference Design v1 chip:
  Architecture: RISC-V RV32IMFC + AQPU extension
  SRAM:    2MB  (0x20000000)
  Flash:   8MB  (0x00000000)
  DAC:     16-bit Δ-Σ PWM
  PUF:     SRAM entropy + ring oscillator
  Crypto:  CRYSTALS-Kyber-768 (FIPS 203)
  Clock:   48MHz / 3.3V / <50mA

This is the behavioral (golden) model used to:
1. Verify ISA v2.0 instruction semantics
2. Generate test vectors for FPGA synthesis
3. Validate UP CLI flash + verify pipeline
"""
from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .isa_v2 import ISAv2, AQPUInstruction, Funct3, decode_instruction
from .riscv_encoding import MEMORY_MAP


# ── Chip configuration ────────────────────────────────────────────────────────

@dataclass
class ChipConfig:
    """Physical parameters of the reference chip."""
    chip_id:       str   = "AQPU-REF-V1"
    clock_mhz:     int   = 48
    sram_bytes:    int   = 2 * 1024 * 1024   # 2MB
    flash_bytes:   int   = 8 * 1024 * 1024   # 8MB
    dac_bits:      int   = 16
    vdd_v:         float = 3.3
    max_current_ma: float = 50.0
    fpu:           bool  = True               # F-extension
    compressed:    bool  = True               # C-extension
    pqc_hw:        bool  = True               # CRYSTALS-Kyber hw accelerator
    tier:          str   = "A"


@dataclass
class ChipState:
    """Runtime state of the simulated reference chip."""
    registers:    List[float]       = field(default_factory=lambda: [0.0] * 32)
    pc:           int               = 0       # Program counter
    cycles:       int               = 0
    puf_seed:     int               = 0
    puf_initialized: bool           = False
    dac_output:   int               = 0       # Current DAC value [0, 65535]
    sram:         Dict[int, float]  = field(default_factory=dict)  # addr → value
    execution_log: List[str]        = field(default_factory=list)
    power_mw:     float             = 0.0


# ── Reference Chip ────────────────────────────────────────────────────────────

class ReferenceChip:
    """
    AQPU Reference Design v1 — behavioral simulation.

    Executes AQPU ISA v2.0 instructions on a Python-level model
    of the RISC-V RV32IMFC + AQPU chip.

    Generates test vectors for FPGA synthesis (Lattice iCE40).
    """

    def __init__(self, config: Optional[ChipConfig] = None,
                 puf_entropy: int = 0xCAFE_BABE):
        self.config = config or ChipConfig()
        self.state  = ChipState()
        self._puf_init(puf_entropy)

    # ── PUF initialization ────────────────────────────────────────────────────

    def _puf_init(self, sram_entropy: int) -> None:
        """Initialize PUF from SRAM boot entropy (mirrors aqpu_puf_init in lib.rs)."""
        state = (sram_entropy * 0x9E3779B1) & 0xFFFF_FFFF
        state ^= (state >> 13)
        state = (state << 13) & 0xFFFF_FFFF | (state >> 19)
        self.state.puf_seed = state if state != 0 else 0x9E3779B1
        self.state.puf_initialized = True

    def puf_ptr_offset(self, logical_offset: int) -> int:
        """PUF-protected address translation (mirrors aqpu_puf_ptr_offset)."""
        state = (logical_offset * 0x9E3779B1) & 0xFFFF_FFFF
        state ^= self.state.puf_seed
        state = ((state << 13) | (state >> 19)) & 0xFFFF_FFFF
        return state & 0x0001_FFFF  # constrain to 128KB window

    # ── Register file ─────────────────────────────────────────────────────────

    def read_reg(self, idx: int) -> float:
        if idx == 0:
            return 0.0  # x0 is always zero (RISC-V convention)
        return self.state.registers[idx]

    def write_reg(self, idx: int, value: float) -> None:
        if idx == 0:
            return  # writes to x0 are ignored
        self.state.registers[idx] = value

    # ── AQPU instruction execution ────────────────────────────────────────────

    def execute(self, instr: AQPUInstruction) -> float:
        """
        Execute one AQPU ISA v2.0 instruction.
        Returns the primary result written to rd.
        """
        t0 = time.perf_counter()
        result: float = 0.0

        if instr.funct3 == int(Funct3.COLLAPSE):
            n_qubits = int(self.read_reg(instr.rs1))
            result = ISAv2.execute_collapse(n_qubits)
            self.write_reg(instr.rd, result)
            self.state.cycles += 3  # 3 trig ops on ASIC

        elif instr.funct3 == int(Funct3.PHASE):
            amplitude = self.read_reg(instr.rs1)
            theta     = self.read_reg(instr.rs2)
            x, y = ISAv2.execute_phase(amplitude, theta)
            self.write_reg(instr.rd, x)
            if instr.rd + 1 <= 31:
                self.write_reg(instr.rd + 1, y)
            result = x
            self.state.cycles += 4

        elif instr.funct3 == int(Funct3.DAC16):
            amplitude = self.read_reg(instr.rs1)
            dac_val = ISAv2.execute_dac16(amplitude)
            self.state.dac_output = dac_val
            self.write_reg(instr.rd, float(dac_val))
            result = float(dac_val)
            self.state.cycles += 2

        elif instr.funct3 == int(Funct3.FMA):
            # Register pairs: rs1→(ar, ai), rs2→(br, bi)
            ar = self.read_reg(instr.rs1)
            ai = self.read_reg(instr.rs1 + 1) if instr.rs1 + 1 <= 31 else 0.0
            br = self.read_reg(instr.rs2)
            bi = self.read_reg(instr.rs2 + 1) if instr.rs2 + 1 <= 31 else 0.0
            rr, ri = ISAv2.execute_fma(ar, ai, br, bi)
            self.write_reg(instr.rd, rr)
            if instr.rd + 1 <= 31:
                self.write_reg(instr.rd + 1, ri)
            result = rr
            self.state.cycles += 4

        elif instr.funct3 == int(Funct3.LOGRED):
            # rs1 points to a memory-mapped list of log-values
            ptr = int(self.read_reg(instr.rs1))
            values = [
                self.state.sram.get(ptr + i, 0.0) for i in range(8)
            ]
            result = ISAv2.execute_logred(values)
            self.write_reg(instr.rd, result)
            self.state.cycles += 8

        elapsed_us = (time.perf_counter() - t0) * 1e6
        self._estimate_power()
        self.state.execution_log.append(
            f"[cyc={self.state.cycles:6d}] {instr} → {result:.8f} ({elapsed_us:.3f}µs)"
        )
        self.state.pc += 4
        return result

    def execute_word(self, word: int) -> float:
        """Execute from 32-bit machine word."""
        instr = decode_instruction(word)
        return self.execute(instr)

    # ── Power estimation ──────────────────────────────────────────────────────

    def _estimate_power(self) -> None:
        """
        Estimate dynamic power: P = α·C·V²·f
        α=0.15 (activity factor for AQPU trig unit)
        C=50pF (estimated gate capacitance)
        """
        alpha = 0.15
        c_pf  = 50e-12
        v     = self.config.vdd_v
        f_hz  = self.config.clock_mhz * 1e6
        self.state.power_mw = round(alpha * c_pf * v**2 * f_hz * 1000, 4)

    # ── Chip status report ────────────────────────────────────────────────────

    def status(self) -> Dict[str, Any]:
        """Full chip status — used by UP CLI 'up verify' command."""
        return {
            "chip_id":         self.config.chip_id,
            "isa_version":     "2.0",
            "clock_mhz":       self.config.clock_mhz,
            "sram_mb":         self.config.sram_bytes // (1024 * 1024),
            "flash_mb":        self.config.flash_bytes // (1024 * 1024),
            "dac_bits":        self.config.dac_bits,
            "tier":            self.config.tier,
            "puf_initialized": self.state.puf_initialized,
            "puf_seed_hint":   f"0x{self.state.puf_seed & 0xFFFF:04X}",
            "cycles_executed": self.state.cycles,
            "dac_output":      self.state.dac_output,
            "power_mw":        self.state.power_mw,
            "fpu":             self.config.fpu,
            "pqc_hw":          self.config.pqc_hw,
            "instructions": {
                "COLLAPSE": "O(1) analytical Grover — 3 cycles",
                "PHASE":    "Amplitude rotation — 4 cycles",
                "DAC16":    "16-bit DAC output — 2 cycles",
                "FMA":      "Complex FMA — 4 cycles",
                "LOGRED":   "Log-sum-exp — 8 cycles",
            },
        }

    def mathematical_passport(self) -> Dict[str, Any]:
        """Generate Mathematical Passport for this chip instance."""
        state_str = (
            f"{self.config.chip_id}:{self.state.puf_seed}:"
            f"{self.state.cycles}:{self.config.clock_mhz}"
        )
        passport_hash = hashlib.sha256(state_str.encode()).hexdigest()
        return {
            "passport_hash":   f"sha256:{passport_hash}",
            "chip_id":         self.config.chip_id,
            "isa_version":     "2.0",
            "puf_bound":       self.state.puf_initialized,
            "certainty":       1.0,
            "sram_mb":         2,
            "flash_mb":        8,
            "dac_bits":        16,
            "pqc_kyber_768":   self.config.pqc_hw,
            "non_repudiation": "SHA-256 chain — immutable per crystal",
        }

    def generate_test_vectors(self, n_tests: int = 8) -> List[Dict[str, Any]]:
        """
        Generate test vectors for FPGA synthesis verification.
        Each vector: {instruction, input_regs, expected_output}.
        """
        vectors = []
        test_cases = [
            ("COLLAPSE", {"rs1_val": 10},   None),
            ("COLLAPSE", {"rs1_val": 1023}, None),
            ("COLLAPSE", {"rs1_val": 1},    None),
            ("DAC16",    {"rs1_val": 0.5},  None),
            ("DAC16",    {"rs1_val": -1.0}, None),
            ("DAC16",    {"rs1_val": 1.0},  None),
            ("PHASE",    {"rs1_val": 0.8, "rs2_val": math.pi / 4}, None),
            ("FMA",      {"rs1_val": 1.0, "rs2_val": 1.0}, None),
        ]
        for name, inputs, _ in test_cases[:n_tests]:
            self.write_reg(10, inputs.get("rs1_val", 0.0))
            self.write_reg(11, inputs.get("rs2_val", 0.0))

            from .isa_v2 import encode_instruction
            instr = encode_instruction(name, 10, 10, 11 if "rs2_val" in inputs else 0)
            result = self.execute(instr)
            vectors.append({
                "mnemonic":      name,
                "instruction":   str(instr),
                "encoding_hex":  f"0x{instr.encoding:08X}",
                "inputs":        inputs,
                "expected_rd":   round(result, 8),
            })
        return vectors
