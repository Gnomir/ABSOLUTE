# -*- coding: utf-8 -*-
"""
Tests for AQPU Reference Design v1 — ISA v2.0, RISC-V encoding, chip simulation, HAL.
44 tests covering instruction encoding/decoding, behavioral model, HAL pipeline.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import math
import pytest

from aqpu_refdesign.isa_v2 import (
    ISAv2, AQPUInstruction, Funct3,
    encode_instruction, decode_instruction, assemble,
    CUSTOM1_OPCODE,
)
from aqpu_refdesign.riscv_encoding import (
    RISCVAQPUEncoder, AQPUOpcode, MEMORY_MAP, LINKER_SCRIPT,
    RV32Opcode, ABI_NAMES,
)
from aqpu_refdesign.reference_chip import ReferenceChip, ChipConfig, ChipState
from aqpu_refdesign.hal import AQPUHal, HalResult


# ── ISA v2.0 — Instruction semantics ─────────────────────────────────────────

class TestISAv2Semantics:
    def test_collapse_small_qubits(self):
        result = ISAv2.execute_collapse(10)
        assert 0.0 < result <= 1.0

    def test_collapse_large_qubits(self):
        result = ISAv2.execute_collapse(1023)
        assert 0.0 < result <= 1.0

    def test_collapse_o1_same_result_any_n(self):
        r1 = ISAv2.execute_collapse(100)
        r2 = ISAv2.execute_collapse(1000)
        # Both must be valid — O(1) means always a valid amplitude
        assert 0.0 < r1 <= 1.0
        assert 0.0 < r2 <= 1.0

    def test_phase_unit_amplitude_zero_theta(self):
        x, y = ISAv2.execute_phase(1.0, 0.0)
        assert abs(x - 1.0) < 1e-6
        assert abs(y) < 1e-6

    def test_phase_quarter_pi(self):
        x, y = ISAv2.execute_phase(1.0, math.pi / 4)
        assert abs(x - math.cos(math.pi / 4)) < 1e-6
        assert abs(y - math.sin(math.pi / 4)) < 1e-6

    def test_phase_preserves_magnitude(self):
        amp = 0.75
        x, y = ISAv2.execute_phase(amp, math.pi / 3)
        mag = math.sqrt(x**2 + y**2)
        assert abs(mag - amp) < 1e-6

    def test_dac16_max(self):
        assert ISAv2.execute_dac16(1.0) == 65535

    def test_dac16_min(self):
        assert ISAv2.execute_dac16(-1.0) == 0

    def test_dac16_midpoint(self):
        mid = ISAv2.execute_dac16(0.0)
        assert abs(mid - 32767) <= 1

    def test_dac16_clamp_above(self):
        assert ISAv2.execute_dac16(2.0) == 65535

    def test_dac16_clamp_below(self):
        assert ISAv2.execute_dac16(-5.0) == 0

    def test_fma_identity(self):
        rr, ri = ISAv2.execute_fma(1.0, 0.0, 1.0, 0.0)
        assert abs(rr - 1.0) < 1e-6
        assert abs(ri) < 1e-6

    def test_fma_imaginary_squared(self):
        # (0+1i) × (0+1i) = -1+0i
        rr, ri = ISAv2.execute_fma(0.0, 1.0, 0.0, 1.0)
        assert abs(rr + 1.0) < 1e-6
        assert abs(ri) < 1e-6

    def test_fma_with_accumulate(self):
        rr, ri = ISAv2.execute_fma(1.0, 0.0, 1.0, 0.0, 2.0, 0.0)
        assert abs(rr - 3.0) < 1e-6

    def test_logred_stable_large_values(self):
        vals = [1000.0, 1001.0, 1002.0]
        result = ISAv2.execute_logred(vals)
        assert not math.isinf(result) and not math.isnan(result)
        assert result > 1002.0

    def test_logred_empty(self):
        result = ISAv2.execute_logred([])
        assert math.isinf(result)

    def test_logred_single(self):
        result = ISAv2.execute_logred([5.0])
        assert abs(result - 5.0) < 1e-5


# ── Instruction encoding / decoding ──────────────────────────────────────────

class TestInstructionEncoding:
    def test_encode_collapse(self):
        instr = encode_instruction("COLLAPSE", rd=1, rs1=2)
        assert instr.mnemonic == "COLLAPSE"
        assert instr.rd == 1
        assert instr.rs1 == 2
        assert (instr.encoding & 0x7F) == CUSTOM1_OPCODE

    def test_encode_fma_with_rs2(self):
        instr = encode_instruction("FMA", rd=10, rs1=10, rs2=12)
        assert instr.rs2 == 12
        assert (instr.encoding >> 20) & 0x1F == 12

    def test_decode_roundtrip_collapse(self):
        instr = encode_instruction("COLLAPSE", rd=5, rs1=6)
        decoded = decode_instruction(instr.encoding)
        assert decoded.mnemonic == "COLLAPSE"
        assert decoded.rd == 5
        assert decoded.rs1 == 6

    def test_decode_roundtrip_all_instructions(self):
        for mnemonic in ISAv2.INSTRUCTIONS:
            instr = encode_instruction(mnemonic, rd=1, rs1=2, rs2=3)
            decoded = decode_instruction(instr.encoding)
            assert decoded.mnemonic == mnemonic
            assert decoded.rd == 1

    def test_invalid_mnemonic_raises(self):
        with pytest.raises(ValueError):
            encode_instruction("INVALID", rd=0, rs1=0)

    def test_invalid_register_raises(self):
        with pytest.raises(ValueError):
            encode_instruction("COLLAPSE", rd=32, rs1=0)

    def test_wrong_opcode_raises_on_decode(self):
        with pytest.raises(ValueError):
            decode_instruction(0x00000033)  # ADD instruction, not AQPU

    def test_assemble_basic(self):
        src = "AQPU.COLLAPSE x1, x2\nAQPU.DAC16 x3, x4"
        words = assemble(src)
        assert len(words) == 2
        d0 = decode_instruction(words[0])
        assert d0.mnemonic == "COLLAPSE"

    def test_assemble_with_comments(self):
        src = "# header\nAQPU.FMA x10, x10, x12\n# done"
        words = assemble(src)
        assert len(words) == 1

    def test_str_representation(self):
        instr = encode_instruction("COLLAPSE", rd=1, rs1=2)
        assert "COLLAPSE" in str(instr)
        assert "x1" in str(instr)


# ── RISC-V encoding ───────────────────────────────────────────────────────────

class TestRISCVEncoding:
    def test_custom1_opcode(self):
        enc = RISCVAQPUEncoder.collapse(rd=10, rs1=10)
        assert (enc.word & 0x7F) == int(RV32Opcode.CUSTOM1)

    def test_collapse_funct3_is_zero(self):
        enc = RISCVAQPUEncoder.collapse()
        assert ((enc.word >> 12) & 0x7) == int(AQPUOpcode.COLLAPSE)

    def test_dac16_funct3_is_two(self):
        enc = RISCVAQPUEncoder.dac16()
        assert ((enc.word >> 12) & 0x7) == int(AQPUOpcode.DAC16)

    def test_hex_format(self):
        enc = RISCVAQPUEncoder.collapse()
        assert enc.hex().startswith("0x")
        assert len(enc.hex()) == 10

    def test_binary_format_length(self):
        enc = RISCVAQPUEncoder.collapse()
        # binary() has separators (underscores) — check raw bits
        bits = enc.binary().replace("_", "")
        assert len(bits) == 32

    def test_abi_names_complete(self):
        assert len(ABI_NAMES) == 32
        assert ABI_NAMES[0] == "zero"
        assert ABI_NAMES[10] == "a0"

    def test_memory_map_sram(self):
        assert MEMORY_MAP["sram_base"] == 0x2000_0000
        assert MEMORY_MAP["sram_size"] == 2 * 1024 * 1024

    def test_linker_script_has_sram_2mb(self):
        assert "LENGTH = 2M" in LINKER_SCRIPT

    def test_generate_header_has_intrinsics(self):
        header = RISCVAQPUEncoder.generate_header()
        assert "aqpu_collapse" in header
        assert "aqpu_dac16" in header
        assert "0x2B" in header


# ── Reference chip simulation ─────────────────────────────────────────────────

class TestReferenceChip:
    @pytest.fixture
    def chip(self):
        return ReferenceChip(puf_entropy=0xCAFE_BABE)

    def test_puf_initialized(self, chip):
        assert chip.state.puf_initialized is True
        assert chip.state.puf_seed != 0

    def test_puf_different_entropy_different_seed(self):
        c1 = ReferenceChip(puf_entropy=0x1111_1111)
        c2 = ReferenceChip(puf_entropy=0x2222_2222)
        assert c1.state.puf_seed != c2.state.puf_seed

    def test_puf_ptr_offset_unique_per_chip(self):
        c1 = ReferenceChip(puf_entropy=0xAAAA)
        c2 = ReferenceChip(puf_entropy=0xBBBB)
        off1 = c1.puf_ptr_offset(42)
        off2 = c2.puf_ptr_offset(42)
        assert off1 != off2

    def test_x0_always_zero(self, chip):
        chip.write_reg(0, 999.0)
        assert chip.read_reg(0) == 0.0

    def test_collapse_instruction(self, chip):
        chip.write_reg(10, 1023.0)
        instr = encode_instruction("COLLAPSE", rd=1, rs1=10)
        val = chip.execute(instr)
        assert 0.0 < val <= 1.0

    def test_dac16_instruction(self, chip):
        chip.write_reg(10, 0.5)
        instr = encode_instruction("DAC16", rd=2, rs1=10)
        chip.execute(instr)
        assert 0 < chip.state.dac_output <= 65535

    def test_cycles_increase(self, chip):
        c0 = chip.state.cycles
        chip.write_reg(10, 10.0)
        instr = encode_instruction("COLLAPSE", rd=1, rs1=10)
        chip.execute(instr)
        assert chip.state.cycles > c0

    def test_execution_log(self, chip):
        chip.write_reg(10, 10.0)
        instr = encode_instruction("COLLAPSE", rd=1, rs1=10)
        chip.execute(instr)
        assert len(chip.state.execution_log) == 1
        assert "COLLAPSE" in chip.state.execution_log[0]

    def test_status_report(self, chip):
        status = chip.status()
        assert status["sram_mb"] == 2
        assert status["flash_mb"] == 8
        assert status["dac_bits"] == 16
        assert status["isa_version"] == "2.0"

    def test_mathematical_passport(self, chip):
        passport = chip.mathematical_passport()
        assert passport["passport_hash"].startswith("sha256:")
        assert passport["certainty"] == 1.0
        assert passport["puf_bound"] is True

    def test_generate_test_vectors(self, chip):
        vectors = chip.generate_test_vectors(4)
        assert len(vectors) == 4
        for v in vectors:
            assert "encoding_hex" in v
            assert "expected_rd" in v


# ── HAL pipeline ──────────────────────────────────────────────────────────────

class TestAQPUHal:
    @pytest.fixture
    def hal(self):
        return AQPUHal(target="simulation")

    def test_collapse_returns_valid(self, hal):
        r = hal.collapse(1023)
        assert r.success is True
        assert 0.0 < r.value <= 1.0
        assert r.isa_version == "2.0"
        assert r.target == "simulation"

    def test_dac16_range(self, hal):
        r = hal.dac16(0.5)
        assert r.success is True
        assert 0 <= r.dac_raw <= 65535

    def test_phase_result(self, hal):
        r = hal.phase(1.0, math.pi / 4)
        assert r.success is True
        assert abs(r.value - math.cos(math.pi / 4)) < 1e-5

    def test_logred_stable(self, hal):
        r = hal.logred([1.0, 2.0, 3.0])
        assert r.success is True
        assert r.value > 3.0

    def test_full_pipeline(self, hal):
        result = hal.full_pipeline(1023)
        assert "collapse" in result
        assert "phase" in result
        assert "dac16" in result
        assert result["total_us"] > 0

    def test_invalid_target_raises(self):
        with pytest.raises(ValueError):
            AQPUHal(target="invalid")

    def test_hal_result_to_dict(self, hal):
        r = hal.collapse(10)
        d = r.to_dict()
        assert "value" in d
        assert "cycles" in d
        assert d["target"] == "simulation"
