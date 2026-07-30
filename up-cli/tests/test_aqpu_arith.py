# -*- coding: utf-8 -*-
"""
Tests for AQPU ISA v2.1 — Embedded Arithmetic Extension
RealityForge Ω-7 MAXIMA | ULTRA-SECRET

36 tests covering ISA v2.1 behavioral models (isa_v2.py) and
encoding/decoding of new instructions.

Groups:
  Group A — Scalar Math  : RECIP, ABS, CLAMP          (10 tests)
  Group B — Geometry/Trig: SQRT, NORM2, ATAN2, SINCOS (13 tests)
  Group C — Integer/DSP  : DOT4, MACC, SAT_MUL, UDIV16 (9 tests)
  Encoding/Decoding       : v2.1 roundtrip              (4 tests)
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest

from aqpu_refdesign.isa_v2 import (
    ISAv2, Funct3, SubOp,
    encode_instruction, decode_instruction, CUSTOM1_OPCODE,
)

# ── Group A: Scalar Math ─────────────────────────────────────────────────────

class TestRecip:
    def test_recip_positive(self):
        assert abs(ISAv2.execute_recip(4.0) - 0.25) < 1e-9

    def test_recip_negative(self):
        assert abs(ISAv2.execute_recip(-2.0) - (-0.5)) < 1e-9

    def test_recip_unity(self):
        assert abs(ISAv2.execute_recip(1.0) - 1.0) < 1e-12

    def test_recip_fraction(self):
        r = ISAv2.execute_recip(0.1)
        assert abs(r - 10.0) < 1e-7

    def test_recip_zero_saturates(self):
        import sys as _sys
        r = ISAv2.execute_recip(0.0)
        assert r == _sys.float_info.max

    def test_recip_roundtrip(self):
        for v in [0.5, 2.0, 7.0, 100.0, 0.01]:
            assert abs(ISAv2.execute_recip(ISAv2.execute_recip(v)) - v) < 1e-6


class TestAbs:
    def test_abs_positive(self):
        assert ISAv2.execute_abs(3.14) == 3.14

    def test_abs_negative(self):
        assert ISAv2.execute_abs(-3.14) == 3.14

    def test_abs_zero(self):
        assert ISAv2.execute_abs(0.0) == 0.0


class TestClamp:
    def test_clamp_within(self):
        assert ISAv2.execute_clamp(0.5, 0.0, 1.0) == 0.5

    def test_clamp_lo(self):
        assert ISAv2.execute_clamp(-0.5, 0.0, 1.0) == 0.0

    def test_clamp_hi(self):
        assert ISAv2.execute_clamp(1.5, 0.0, 1.0) == 1.0

    def test_clamp_pid_output(self):
        # Common PID use: clamp to [-1, +1] actuation range
        assert ISAv2.execute_clamp(2.5, -1.0, 1.0) == 1.0
        assert ISAv2.execute_clamp(-2.5, -1.0, 1.0) == -1.0

# ── Group B: Geometry / Trig ─────────────────────────────────────────────────

class TestSqrt:
    def test_sqrt_4(self):
        assert abs(ISAv2.execute_sqrt(4.0) - 2.0) < 1e-6

    def test_sqrt_9(self):
        assert abs(ISAv2.execute_sqrt(9.0) - 3.0) < 1e-6

    def test_sqrt_zero(self):
        assert ISAv2.execute_sqrt(0.0) == 0.0

    def test_sqrt_negative_returns_zero(self):
        assert ISAv2.execute_sqrt(-1.0) == 0.0

    def test_sqrt_accuracy_vs_math(self):
        for x in [0.5, 2.0, 7.0, 100.0, 1_000_000.0]:
            r = ISAv2.execute_sqrt(x)
            expected = math.sqrt(x)
            assert abs(r - expected) / expected < 1e-9, f"sqrt({x})"


class TestNorm2:
    def test_pythagorean_3_4_5(self):
        n = ISAv2.execute_norm2(3.0, 4.0)
        assert abs(n - 5.0) < 1e-9

    def test_unit_x(self):
        assert abs(ISAv2.execute_norm2(1.0, 0.0) - 1.0) < 1e-12

    def test_unit_y(self):
        assert abs(ISAv2.execute_norm2(0.0, 1.0) - 1.0) < 1e-12

    def test_symmetry(self):
        assert abs(ISAv2.execute_norm2(3.0, 4.0) - ISAv2.execute_norm2(4.0, 3.0)) < 1e-12


class TestAtan2:
    def test_q1(self):
        a = ISAv2.execute_atan2(1.0, 1.0)
        assert abs(a - math.pi / 4) < 5e-4

    def test_q2(self):
        a = ISAv2.execute_atan2(1.0, -1.0)
        assert abs(a - 3 * math.pi / 4) < 5e-4

    def test_q3(self):
        a = ISAv2.execute_atan2(-1.0, -1.0)
        assert abs(a + 3 * math.pi / 4) < 5e-4

    def test_q4(self):
        a = ISAv2.execute_atan2(-1.0, 1.0)
        assert abs(a + math.pi / 4) < 5e-4

    def test_positive_x_axis(self):
        assert abs(ISAv2.execute_atan2(0.0, 1.0) - 0.0) < 1e-4

    def test_positive_y_axis(self):
        a = ISAv2.execute_atan2(1.0, 0.0)
        assert abs(a - math.pi / 2) < 1e-3

    def test_zero_returns_zero(self):
        assert ISAv2.execute_atan2(0.0, 0.0) == 0.0


class TestSincos:
    @pytest.mark.parametrize("theta", [
        0.0, 0.5, 1.0, math.pi / 4, math.pi / 3,
        math.pi / 2, math.pi, -math.pi / 3, -1.0
    ])
    def test_pythagorean_identity(self, theta):
        s, c = ISAv2.execute_sincos(theta)
        assert abs(s * s + c * c - 1.0) < 1e-10, f"sin²+cos²≠1 at θ={theta}"

    def test_matches_math_sin_cos(self):
        for theta in [0.3, 1.2, -0.7, 2.5, 5.0]:
            s, c = ISAv2.execute_sincos(theta)
            assert abs(s - math.sin(theta)) < 1e-12, f"sin mismatch θ={theta}"
            assert abs(c - math.cos(theta)) < 1e-12, f"cos mismatch θ={theta}"

# ── Group C: Integer / DSP ────────────────────────────────────────────────────

class TestDot4:
    def test_zeros(self):
        assert ISAv2.execute_dot4([0, 0, 0, 0], [1, 2, 3, 4]) == 0

    def test_ones(self):
        assert ISAv2.execute_dot4([1, 1, 1, 1], [1, 1, 1, 1]) == 4

    def test_specific(self):
        # 1×4 + 2×3 + 3×2 + 4×1 = 4+6+6+4 = 20
        assert ISAv2.execute_dot4([1, 2, 3, 4], [4, 3, 2, 1]) == 20

    def test_negative(self):
        assert ISAv2.execute_dot4([-1, 2, -3, 4], [1, -1, 1, -1]) == -10

    def test_short_array_raises(self):
        with pytest.raises(ValueError):
            ISAv2.execute_dot4([1, 2, 3], [1, 2, 3])


class TestMacc:
    def test_basic_accumulation(self):
        r = ISAv2.execute_macc(0.0, 0.5, 0.5)
        assert abs(r - 0.25) < 1e-9

    def test_saturation_hi(self):
        assert ISAv2.execute_macc(0.9, 0.5, 0.5) == 1.0

    def test_saturation_lo(self):
        assert ISAv2.execute_macc(-0.9, 0.5, -0.5) == -1.0

    def test_pid_integrator_clamp(self):
        acc = 0.0
        for _ in range(100):
            acc = ISAv2.execute_macc(acc, 0.1, 0.2)  # += 0.02 per step
        assert acc == 1.0  # saturates at 1.0


class TestSatMul:
    def test_quarter_in_q115(self):
        # 16384 = 0.5 in Q1.15; (16384×16384)>>15 = 8192 = 0.25
        assert ISAv2.execute_sat_mul(16384, 16384) == 8192

    def test_saturation_positive(self):
        # Only overflow case: -32768 × -32768 = (-1.0)×(-1.0) = +1.0 in Q1.15
        # (1.0 does not fit → saturate to 32767)
        assert ISAv2.execute_sat_mul(-32768, -32768) == 32767

    def test_near_max_no_saturation(self):
        # 32767 × 32767 → 32766 (≈ 0.9999 × 0.9999 = 0.9998, fits in i16)
        assert ISAv2.execute_sat_mul(32767, 32767) == 32766

    def test_negative_times_positive(self):
        # (-16384) × 16384 → -8192 in Q1.15
        assert ISAv2.execute_sat_mul(-16384, 16384) == -8192


class TestUdiv16:
    def test_exact_division(self):
        q, r = ISAv2.execute_udiv16(10, 2)
        assert q == 5 and r == 0

    def test_with_remainder(self):
        q, r = ISAv2.execute_udiv16(10, 3)
        assert q == 3 and r == 1

    def test_div_by_zero_saturates(self):
        q, r = ISAv2.execute_udiv16(42, 0)
        assert q == 65535 and r == 0

    def test_power_of_two(self):
        q, r = ISAv2.execute_udiv16(256, 16)
        assert q == 16 and r == 0

# ── Encoding / Decoding ──────────────────────────────────────────────────────

class TestEncodingV21:
    def test_all_v21_mnemonics_encode(self):
        v21 = ["RECIP", "ABS", "CLAMP", "SQRT", "NORM2", "ATAN2", "SINCOS",
               "DOT4", "MACC", "SAT_MUL", "UDIV16"]
        for mn in v21:
            instr = encode_instruction(mn, 1, 2, 3)
            assert instr.mnemonic == mn
            assert (instr.encoding & 0x7F) == CUSTOM1_OPCODE

    def test_v21_roundtrip(self):
        for mn in ["RECIP", "SQRT", "DOT4", "ATAN2"]:
            instr = encode_instruction(mn, 5, 10, 15)
            decoded = decode_instruction(instr.encoding)
            assert decoded.mnemonic == mn
            assert decoded.rd == 5
            assert decoded.rs1 == 10
            assert decoded.rs2 == 15

    def test_v21_funct7_distinguishes_group_ops(self):
        recip = encode_instruction("RECIP", 1, 2)
        abs_  = encode_instruction("ABS",   1, 2)
        clamp = encode_instruction("CLAMP", 1, 2)
        # Same funct3 (SCALAR=0x5), different funct7
        assert (recip.encoding >> 12 & 7) == (abs_.encoding >> 12 & 7)
        assert recip.encoding != abs_.encoding
        assert abs_.encoding  != clamp.encoding

    def test_v20_still_works(self):
        """v2.0 instructions must still encode/decode correctly."""
        for mn in ["COLLAPSE", "PHASE", "DAC16", "FMA", "LOGRED"]:
            instr = encode_instruction(mn, 1, 2)
            decoded = decode_instruction(instr.encoding)
            assert decoded.mnemonic == mn
            assert decoded.funct7 == 0

    def test_unknown_opcode_raises(self):
        # Valid CUSTOM1 opcode but unknown (funct3=0, funct7=0x7F) combination
        with pytest.raises(ValueError):
            decode_instruction(0xFE00_002B)  # funct3=0, funct7=0x7F → not in table
        # Wrong opcode altogether (ADD = 0x33)
        with pytest.raises(ValueError):
            decode_instruction(0x0000_0033)

    def test_isa_version(self):
        assert ISAv2.VERSION == "2.1"

    def test_instruction_count(self):
        assert len(ISAv2.INSTRUCTIONS) == 16  # 5 v2.0 + 11 v2.1
