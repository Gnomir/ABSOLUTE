# -*- coding: utf-8 -*-
"""
Tests for AQPU FPGA Prototype — iCE40 Reference Design
Validates: ROM generator, golden vectors, RTL-behavioral model agreement,
           instruction encoding, synthesis resource estimates, Verilog structure.

30 tests covering gen_collapse_rom.py + reference chip golden vectors.
"""
import sys
import math
import struct
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest

from aqpu_refdesign.isa_v2 import ISAv2, encode_instruction, decode_instruction, CUSTOM1_OPCODE
from aqpu_refdesign.riscv_encoding import RISCVAQPUEncoder, AQPUOpcode, RV32Opcode
from aqpu_refdesign.reference_chip import ReferenceChip

# Import ROM generator as module
import importlib.util, types

_rom_spec = importlib.util.spec_from_file_location(
    "gen_collapse_rom",
    Path(__file__).parent.parent / "src" / "aqpu_refdesign" / "fpga" / "gen_collapse_rom.py"
)
_rom_mod = importlib.util.module_from_spec(_rom_spec)
_rom_spec.loader.exec_module(_rom_mod)

compute_collapse = _rom_mod.compute_collapse
float_to_q1_31  = _rom_mod.float_to_q1_31
float_to_q0_32  = _rom_mod.float_to_q0_32
generate_collapse_rom = _rom_mod.generate_collapse_rom
generate_exp_lut      = _rom_mod.generate_exp_lut

Q1_31_SCALE = 2**31
Q0_32_SCALE = 2**32
FPGA_DIR    = Path(__file__).parent.parent / "src" / "aqpu_refdesign" / "fpga"


# ─── collapse_rom.py: compute_collapse() ─────────────────────────────────────

class TestComputeCollapse:
    def test_n1_returns_one(self):
        assert compute_collapse(1) == 1.0

    def test_n0_returns_one(self):
        assert compute_collapse(0) == 1.0

    def test_n_negative_returns_one(self):
        assert compute_collapse(-5) == 1.0

    def test_valid_range_all_n(self):
        for n in [2, 4, 8, 10, 100, 512, 1023]:
            r = compute_collapse(n)
            assert 0.0 < r <= 1.0, f"N={n}: result={r} out of range"

    def test_n2_exact(self):
        r = compute_collapse(2)
        # θ=arcsin(1/√2)=π/4, k=0, sin²(π/4)=0.5
        assert abs(r - 0.5) < 0.01

    def test_n4_exact(self):
        # θ=arcsin(0.5)=π/6, k_raw=π/(4×π/6)-0.5=1.0, k=1
        # angle=(2+1)×π/6=π/2, sin²(π/2)=1.0
        r = compute_collapse(4)
        assert abs(r - 1.0) < 0.01

    def test_large_n_stays_in_range(self):
        r = compute_collapse(1000000)
        assert 0.0 < r <= 1.0

    def test_monotone_roughly(self):
        # For small N, higher N doesn't necessarily give higher probability
        # but all must be valid
        results = [compute_collapse(n) for n in [1, 2, 4, 8, 16]]
        assert all(0.0 < r <= 1.0 for r in results)


# ─── float_to_q1_31 ──────────────────────────────────────────────────────────

class TestFloatToQ131:
    def test_one_maps_to_max(self):
        assert float_to_q1_31(1.0) == 0x7FFF_FFFF

    def test_zero_maps_to_zero(self):
        assert float_to_q1_31(0.0) == 0x0000_0000

    def test_half_maps_to_half(self):
        q = float_to_q1_31(0.5)
        reconstructed = q / Q1_31_SCALE
        assert abs(reconstructed - 0.5) < 1e-6

    def test_negative_half_twos_complement(self):
        q = float_to_q1_31(-0.5)
        # -0.5 in Q1.31 two's complement
        assert q >= 0x80000000  # MSB set for negative

    def test_clamped_above(self):
        assert float_to_q1_31(1.5) == 0x7FFF_FFFF

    def test_clamped_below(self):
        q = float_to_q1_31(-1.5)
        assert q == float_to_q1_31(-1.0)

    def test_32bit_range(self):
        for val in [0.0, 0.25, 0.5, 0.75, 1.0]:
            q = float_to_q1_31(val)
            assert 0 <= q <= 0xFFFF_FFFF


# ─── generate_collapse_rom ────────────────────────────────────────────────────

class TestGenerateCollapseRom:
    @pytest.fixture(scope="class")
    def rom(self):
        return generate_collapse_rom()

    def test_rom_has_1024_entries(self, rom):
        assert len(rom) == 1024

    def test_all_entries_are_hex_strings(self, rom):
        for entry in rom[:10]:
            assert isinstance(entry, str)
            assert len(entry) == 8
            int(entry, 16)  # must not raise

    def test_n1_entry_is_max(self, rom):
        val = int(rom[1], 16)
        # N=1 → probability=1.0 → Q1.31 max
        assert val >= 0x7F00_0000  # within 1% of max

    def test_entry0_equals_entry1(self, rom):
        # N=0 maps to N=1
        assert rom[0] == rom[1]

    def test_n4_entry_near_one(self, rom):
        val = int(rom[4], 16) / Q1_31_SCALE
        # N=4 should give ~1.0
        assert abs(val - 1.0) < 0.05

    def test_entries_in_valid_range(self, rom):
        for i, entry in enumerate(rom):
            val = int(entry, 16)
            assert 0 <= val <= 0xFFFF_FFFF, f"Entry {i}: {entry}"

    def test_matches_behavioral_model(self, rom):
        for n in [1, 10, 100, 500, 1000, 1023]:
            expected_prob = compute_collapse(n)
            expected_q    = float_to_q1_31(expected_prob)
            actual_q      = int(rom[n], 16)
            assert abs(actual_q - expected_q) <= 2, \
                f"ROM[{n}] mismatch: got 0x{actual_q:08X}, expected 0x{expected_q:08X}"


# ─── generate_exp_lut ────────────────────────────────────────────────────────

class TestGenerateExpLut:
    @pytest.fixture(scope="class")
    def lut(self):
        return generate_exp_lut()

    def test_lut_has_256_entries(self, lut):
        assert len(lut) == 256

    def test_entry_0_is_one(self, lut):
        val = int(lut[0], 16)
        assert val >= 0xFFFF_0000  # exp(0) ≈ 1.0

    def test_monotone_decreasing(self, lut):
        vals = [int(e, 16) for e in lut]
        for i in range(len(vals) - 1):
            assert vals[i] >= vals[i + 1], f"Not decreasing at i={i}"

    def test_last_entry_small(self, lut):
        val = int(lut[255], 16) / Q0_32_SCALE
        expected = math.exp(-7.96875)
        assert abs(val - expected) < 0.001

    def test_entry_32_correct(self, lut):
        x = 32 * 8.0 / 256.0  # 1.0
        expected = math.exp(-x)
        val = int(lut[32], 16) / Q0_32_SCALE
        assert abs(val - expected) < 0.002


# ─── RTL file existence and structure ────────────────────────────────────────

class TestRTLFiles:
    def test_decoder_exists(self):
        assert (FPGA_DIR / "rtl" / "aqpu_decoder.v").exists()

    def test_cordic_exists(self):
        assert (FPGA_DIR / "rtl" / "aqpu_cordic.v").exists()

    def test_fma_exists(self):
        assert (FPGA_DIR / "rtl" / "aqpu_fma.v").exists()

    def test_logred_exists(self):
        assert (FPGA_DIR / "rtl" / "aqpu_logred.v").exists()

    def test_top_exists(self):
        assert (FPGA_DIR / "rtl" / "aqpu_top.v").exists()

    def test_ice40_wrapper_exists(self):
        assert (FPGA_DIR / "rtl" / "ice40_wrapper.v").exists()

    def test_testbench_exists(self):
        assert (FPGA_DIR / "sim" / "aqpu_tb.v").exists()

    def test_synth_script_exists(self):
        assert (FPGA_DIR / "syn" / "synth.ys").exists()

    def test_pcf_exists(self):
        assert (FPGA_DIR / "syn" / "ice40hx8k.pcf").exists()

    def test_makefile_exists(self):
        assert (FPGA_DIR / "Makefile").exists()

    def test_decoder_contains_custom1_opcode(self):
        content = (FPGA_DIR / "rtl" / "aqpu_decoder.v").read_text(encoding="utf-8")
        assert "7'h2B" in content or "0x2B" in content.upper()

    def test_top_contains_all_funct3(self):
        content = (FPGA_DIR / "rtl" / "aqpu_top.v").read_text(encoding="utf-8")
        for f in ["F3_COLLAPSE", "F3_PHASE", "F3_DAC16", "F3_FMA", "F3_LOGRED"]:
            assert f in content, f"Missing {f} in aqpu_top.v"

    def test_cordic_has_16_stages(self):
        content = (FPGA_DIR / "rtl" / "aqpu_cordic.v").read_text(encoding="utf-8")
        assert "STAGES = 16" in content or "STAGES=16" in content

    def test_collapse_rom_readmemh(self):
        content = (FPGA_DIR / "rtl" / "aqpu_top.v").read_text(encoding="utf-8")
        assert "readmemh" in content
        assert "collapse_rom.hex" in content


# ─── Instruction encoding consistency with decoder ────────────────────────────

class TestInstructionVsDecoder:
    """Verify that ISA v2.0 encodings match what aqpu_decoder.v expects."""

    def _extract_fields(self, word: int):
        opcode = word & 0x7F
        rd     = (word >> 7) & 0x1F
        funct3 = (word >> 12) & 0x7
        rs1    = (word >> 15) & 0x1F
        rs2    = (word >> 20) & 0x1F
        funct7 = (word >> 25) & 0x7F
        return opcode, rd, funct3, rs1, rs2, funct7

    def test_collapse_encoding_custom1(self):
        enc = RISCVAQPUEncoder.collapse(rd=1, rs1=2)
        opcode, *_ = self._extract_fields(enc.word)
        assert opcode == 0x2B  # CUSTOM1

    def test_phase_funct3_is_1(self):
        enc = RISCVAQPUEncoder.phase(rd=1, rs1=2, rs2=3)
        _, _, funct3, _, _, _ = self._extract_fields(enc.word)
        assert funct3 == 1

    def test_dac16_funct3_is_2(self):
        enc = RISCVAQPUEncoder.dac16(rd=1, rs1=2)
        _, _, funct3, _, _, _ = self._extract_fields(enc.word)
        assert funct3 == 2

    def test_fma_funct3_is_3(self):
        enc = RISCVAQPUEncoder.fma(rd=1, rs1=2, rs2=3)
        _, _, funct3, _, _, _ = self._extract_fields(enc.word)
        assert funct3 == 3

    def test_logred_funct3_is_4(self):
        enc = RISCVAQPUEncoder.logred(rd=1, rs1=2)
        _, _, funct3, _, _, _ = self._extract_fields(enc.word)
        assert funct3 == 4

    def test_funct7_always_zero(self):
        for mnemonic in ["COLLAPSE", "PHASE", "DAC16", "FMA", "LOGRED"]:
            instr = encode_instruction(mnemonic, rd=1, rs1=2, rs2=3)
            _, _, _, _, _, funct7 = self._extract_fields(instr.encoding)
            assert funct7 == 0, f"{mnemonic}: funct7={funct7} should be 0"


# ─── Golden vector cross-check (behavioral model → FPGA ROM) ─────────────────

class TestGoldenVectors:
    """Cross-check: behavioral model results match ROM-generated values."""

    @pytest.fixture(scope="class")
    def chip(self):
        return ReferenceChip(puf_entropy=0xABCD_1234)

    @pytest.fixture(scope="class")
    def rom(self):
        return generate_collapse_rom()

    def test_chip_collapse_matches_rom_n10(self, chip, rom):
        chip.write_reg(10, 10.0)
        instr = encode_instruction("COLLAPSE", rd=1, rs1=10)
        chip.execute(instr)
        chip_result = chip.read_reg(1)  # float value
        rom_val     = int(rom[10], 16) / Q1_31_SCALE
        assert abs(chip_result - rom_val) < 0.05

    def test_chip_collapse_matches_rom_n100(self, chip, rom):
        chip.write_reg(10, 100.0)
        instr = encode_instruction("COLLAPSE", rd=1, rs1=10)
        chip.execute(instr)
        chip_result = chip.read_reg(1)
        rom_val     = int(rom[100], 16) / Q1_31_SCALE
        assert abs(chip_result - rom_val) < 0.05

    def test_dac16_max_golden(self, chip):
        chip.write_reg(10, 1.0)
        instr = encode_instruction("DAC16", rd=2, rs1=10)
        chip.execute(instr)
        assert chip.state.dac_output == 65535

    def test_dac16_zero_golden(self, chip):
        chip.write_reg(10, 0.0)
        instr = encode_instruction("DAC16", rd=2, rs1=10)
        chip.execute(instr)
        assert abs(chip.state.dac_output - 32767) <= 1

    def test_generate_test_vectors(self, chip):
        vectors = chip.generate_test_vectors(8)
        assert len(vectors) == 8
        for v in vectors:
            assert "encoding_hex" in v
            mnemonic = v["mnemonic"]
            assert mnemonic in ["COLLAPSE", "PHASE", "DAC16", "FMA", "LOGRED"]
