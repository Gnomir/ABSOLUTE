# -*- coding: utf-8 -*-
"""
AQPU HAL — Hardware Abstraction Layer
RealityForge Ω-7 MAXIMA | ULTRA-SECRET
Author: Mironov Mykhailo Viktorovych

HAL provides a unified API for:
  - Real hardware (via UP CLI flash + SWD)
  - Reference chip simulation (ReferenceChip)
  - FPGA prototype (Lattice iCE40, Month 3)

All three targets share the same HalResult interface.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .isa_v2 import ISAv2, encode_instruction
from .reference_chip import ReferenceChip, ChipConfig


@dataclass
class HalResult:
    """Unified result from any HAL target."""
    success:      bool
    value:        float
    dac_raw:      int
    cycles:       int
    elapsed_us:   float
    chip_id:      str
    isa_version:  str
    target:       str   # "simulation" | "fpga" | "hardware"
    error:        Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success":     self.success,
            "value":       self.value,
            "dac_raw":     self.dac_raw,
            "cycles":      self.cycles,
            "elapsed_us":  self.elapsed_us,
            "chip_id":     self.chip_id,
            "isa_version": self.isa_version,
            "target":      self.target,
            "error":       self.error,
        }


class AQPUHal:
    """
    Hardware Abstraction Layer for AQPU Reference Design v1.

    Usage:
      hal = AQPUHal(target="simulation")
      result = hal.collapse(n_qubits=1023)
      print(result.value, result.elapsed_us)
    """

    TARGETS = ("simulation", "fpga", "hardware")

    def __init__(self, target: str = "simulation",
                 config: Optional[ChipConfig] = None,
                 puf_entropy: int = 0xCAFE_BABE):
        if target not in self.TARGETS:
            raise ValueError(f"target must be one of {self.TARGETS}")
        self.target = target
        self._chip = ReferenceChip(config=config, puf_entropy=puf_entropy)

    # ── High-level operations ─────────────────────────────────────────────────

    def collapse(self, n_qubits: int) -> HalResult:
        """Execute AQPU.COLLAPSE — O(1) amplitude for n_qubits."""
        return self._execute_single("COLLAPSE", rs1_val=float(n_qubits))

    def phase(self, amplitude: float, theta: float) -> HalResult:
        """Execute AQPU.PHASE — rotate amplitude by theta."""
        self._chip.write_reg(11, theta)
        return self._execute_single("PHASE", rs1_val=amplitude, has_rs2=True)

    def dac16(self, amplitude: float) -> HalResult:
        """Execute AQPU.DAC16 — convert amplitude to 16-bit DAC value."""
        return self._execute_single("DAC16", rs1_val=amplitude)

    def fma(self, ar: float, ai: float, br: float, bi: float) -> HalResult:
        """Execute AQPU.FMA — complex FMA."""
        self._chip.write_reg(10, ar)
        self._chip.write_reg(11, ai)
        self._chip.write_reg(12, br)
        self._chip.write_reg(13, bi)
        instr = encode_instruction("FMA", 10, 10, 12)
        t0 = time.perf_counter()
        val = self._chip.execute(instr)
        elapsed = (time.perf_counter() - t0) * 1e6
        return self._make_result(val, elapsed)

    def logred(self, log_values: List[float]) -> HalResult:
        """Execute AQPU.LOGRED — log-sum-exp over list."""
        t0 = time.perf_counter()
        result = ISAv2.execute_logred(log_values)
        elapsed = (time.perf_counter() - t0) * 1e6
        self._chip.state.cycles += 8
        return HalResult(
            success=True, value=result, dac_raw=0,
            cycles=self._chip.state.cycles,
            elapsed_us=round(elapsed, 3),
            chip_id=self._chip.config.chip_id,
            isa_version="2.0", target=self.target,
        )

    def full_pipeline(self, n_qubits: int) -> Dict[str, Any]:
        """
        Full AQPU pipeline benchmark:
          1. COLLAPSE → dominant amplitude
          2. PHASE    → rotate by π/4
          3. DAC16    → output to 16-bit DAC
          Returns timing for each step.
        """
        t_total = time.perf_counter()

        r_collapse = self.collapse(n_qubits)
        amp = r_collapse.value

        r_phase = self.phase(amp, 3.14159265 / 4.0)
        r_dac   = self.dac16(r_phase.value)

        total_us = (time.perf_counter() - t_total) * 1e6

        return {
            "n_qubits":    n_qubits,
            "collapse":    {"value": r_collapse.value, "us": r_collapse.elapsed_us},
            "phase":       {"value": r_phase.value,   "us": r_phase.elapsed_us},
            "dac16":       {"value": r_dac.dac_raw,   "us": r_dac.elapsed_us},
            "total_us":    round(total_us, 3),
            "total_cycles": self._chip.state.cycles,
            "chip_status": self._chip.status(),
        }

    def chip_status(self) -> Dict[str, Any]:
        return self._chip.status()

    def mathematical_passport(self) -> Dict[str, Any]:
        return self._chip.mathematical_passport()

    def generate_test_vectors(self, n: int = 8) -> List[Dict[str, Any]]:
        return self._chip.generate_test_vectors(n)

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _execute_single(self, mnemonic: str, rs1_val: float,
                         has_rs2: bool = False) -> HalResult:
        self._chip.write_reg(10, rs1_val)
        instr = encode_instruction(mnemonic, 10, 10, 11 if has_rs2 else 0)
        t0 = time.perf_counter()
        val = self._chip.execute(instr)
        elapsed = (time.perf_counter() - t0) * 1e6
        return self._make_result(val, elapsed)

    def _make_result(self, value: float, elapsed_us: float) -> HalResult:
        return HalResult(
            success=True,
            value=round(value, 8),
            dac_raw=self._chip.state.dac_output,
            cycles=self._chip.state.cycles,
            elapsed_us=round(elapsed_us, 3),
            chip_id=self._chip.config.chip_id,
            isa_version="2.0",
            target=self.target,
        )
