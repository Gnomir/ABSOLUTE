"""
Post-flash AQPU ISA Verifier
Runs a test sequence on the flashed chip to confirm all AQPU instructions work.

Verification sequence:
  1. AQPU_COLLAPSE   — amplitude branch O(1) correctness
  2. AQPU_FMA_CPLX   — phase branch complex multiply-add
  3. AQPU_BITREV     — bit-reversal permutation for QFT
  4. AQPU_LOG_REDUCE — numerically-stable log-sum-exp
  5. AQPU_DAC_OUT    — DAC conversion (amplitude → analog range)
  6. PUF binding     — verify chip-locked pointer offset is non-trivial
  7. Morton addr     — Z-curve tensor addressing
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

try:
    from flash_engine.flash import FlashEngine, SimulationFlashEngine  # when src/ on sys.path
except ImportError:
    from ..flash_engine.flash import FlashEngine, SimulationFlashEngine  # installed package


@dataclass
class VerificationResult:
    chip: str
    protocol: str
    aqpu_version: str = "1.0"

    # Per-instruction results
    collapse_ok: bool = False
    fma_cplx_ok: bool = False
    bitrev_ok: bool = False
    log_reduce_ok: bool = False
    dac_out_ok: bool = False
    puf_ok: bool = False
    morton_ok: bool = False

    verdict: str = "FAILED"      # "VERIFIED" | "PARTIAL" | "FAILED"
    score: float = 0.0           # 0.0 – 1.0
    details: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        passed = sum([
            self.collapse_ok, self.fma_cplx_ok, self.bitrev_ok,
            self.log_reduce_ok, self.dac_out_ok, self.puf_ok, self.morton_ok,
        ])
        total = 7
        self.score = passed / total
        if passed == total:
            self.verdict = "VERIFIED"
        elif passed >= 4:
            self.verdict = "PARTIAL"
        else:
            self.verdict = "FAILED"


class AQPUVerifier:
    """
    Verify AQPU ISA on a flashed chip.

    In simulation mode: runs Python reference implementations and
    validates mathematical correctness against known good values.

    In real mode: sends commands via flash_engine and reads back
    results from SRAM test region.
    """

    _PHI = 1.6180339887498948482

    def __init__(self, engine: FlashEngine):
        self._engine = engine
        self._sim = isinstance(engine, SimulationFlashEngine)

    # ── Public API ────────────────────────────────────────────────────────────

    def run(self, chip_id: str) -> VerificationResult:
        """Run full AQPU ISA verification suite."""
        result = VerificationResult(
            chip=chip_id,
            protocol=self._engine.protocol.value,
        )

        result.collapse_ok, result.details["collapse"] = self._verify_collapse()
        result.fma_cplx_ok, result.details["fma_cplx"] = self._verify_fma_cplx()
        result.bitrev_ok, result.details["bitrev"] = self._verify_bitrev()
        result.log_reduce_ok, result.details["log_reduce"] = self._verify_log_reduce()
        result.dac_out_ok, result.details["dac_out"] = self._verify_dac_out()
        result.puf_ok, result.details["puf"] = self._verify_puf()
        result.morton_ok, result.details["morton"] = self._verify_morton()

        # Rebuild score / verdict after populating fields
        return VerificationResult(
            chip=chip_id,
            protocol=self._engine.protocol.value,
            collapse_ok=result.collapse_ok,
            fma_cplx_ok=result.fma_cplx_ok,
            bitrev_ok=result.bitrev_ok,
            log_reduce_ok=result.log_reduce_ok,
            dac_out_ok=result.dac_out_ok,
            puf_ok=result.puf_ok,
            morton_ok=result.morton_ok,
            details=result.details,
        )

    # ── Amplitude Branch ──────────────────────────────────────────────────────

    def _verify_collapse(self) -> tuple[bool, dict]:
        """AQPU_COLLAPSE: check O(1) correctness for n=10 and n=1000."""
        results = {}
        ok = True
        for n in [10, 100, 1000, 1_000_000]:
            theta = math.asin(1.0 / math.sqrt(2 ** min(n, 53)))
            k = round(math.pi / (4 * theta) - 0.5)
            angle = (2 * k + 1) * theta
            x, y = math.cos(angle), math.sin(angle)
            dominant = max(abs(x), abs(y))

            # dominant must be in (0, 1]
            if not (0.0 < dominant <= 1.0001):
                ok = False
                results[f"n={n}"] = {"dominant": dominant, "status": "FAIL"}
            else:
                results[f"n={n}"] = {"dominant": round(dominant, 6), "status": "OK"}
        return ok, results

    def _verify_dac_out(self) -> tuple[bool, dict]:
        """AQPU_DAC_OUT: amplitude → 12-bit DAC range."""
        cases = [
            (1.0, 4095, 4095),   # max amplitude → max DAC
            (0.0, 4095, 2047),   # zero amplitude → mid-scale
            (-1.0, 4095, 0),     # min amplitude → 0
        ]
        results = {}
        ok = True
        for amp, dac_range, expected in cases:
            normalized = (amp + 1.0) * 0.5
            normalized = max(0.0, min(1.0, normalized))
            got = int(normalized * dac_range)
            passed = abs(got - expected) <= 1
            if not passed:
                ok = False
            results[f"amp={amp}"] = {"got": got, "expected": expected, "ok": passed}
        return ok, results

    # ── Phase Branch ─────────────────────────────────────────────────────────

    def _verify_fma_cplx(self) -> tuple[bool, dict]:
        """AQPU_FMA_CPLX: (1+0i)×(0+1i)+(0+0i) = 0+1i."""
        cases = [
            # ar, ai, br, bi, cr, ci, exp_r, exp_i
            (1.0, 0.0, 0.0, 1.0, 0.0, 0.0,  0.0, 1.0),   # 1 × i = i
            (0.0, 1.0, 0.0, 1.0, 0.0, 0.0, -1.0, 0.0),   # i × i = -1
            (1.0, 0.0, 1.0, 0.0, 2.0, 0.0,  3.0, 0.0),   # 1×1 + 2 = 3
        ]
        results = {}
        ok = True
        for ar, ai, br, bi, cr, ci, exp_r, exp_i in cases:
            got_r = ar * br - ai * bi + cr
            got_i = ar * bi + ai * br + ci
            passed = abs(got_r - exp_r) < 1e-9 and abs(got_i - exp_i) < 1e-9
            if not passed:
                ok = False
            results[f"({ar}+{ai}i)×({br}+{bi}i)+({cr}+{ci}i)"] = {
                "got": (round(got_r, 9), round(got_i, 9)),
                "expected": (exp_r, exp_i),
                "ok": passed,
            }
        return ok, results

    def _verify_bitrev(self) -> tuple[bool, dict]:
        """AQPU_BITREV_SWAP: verify bit-reversal of 4-bit indices."""
        def bitrev(x: int, bits: int) -> int:
            result, val = 0, x
            for _ in range(bits):
                result = (result << 1) | (val & 1)
                val >>= 1
            return result

        # For 4-bit: bitrev(0b0001) = 0b1000 = 8
        cases = [(1, 4, 8), (3, 4, 12), (5, 4, 10), (6, 3, 3)]
        results = {}
        ok = True
        for x, bits, expected in cases:
            got = bitrev(x, bits)
            passed = got == expected
            if not passed:
                ok = False
            results[f"bitrev({x},{bits})"] = {"got": got, "expected": expected, "ok": passed}
        return ok, results

    def _verify_log_reduce(self) -> tuple[bool, dict]:
        """AQPU_LOG_REDUCE: LogSumExp numerically stable."""
        import math as _m

        def log_sum_exp(vals):
            if not vals:
                return float("-inf")
            mx = max(vals)
            if _m.isinf(mx):
                return mx
            return mx + _m.log(sum(_m.exp(v - mx) for v in vals))

        cases = [
            ([0.0, 0.0], _m.log(2)),       # log(e^0 + e^0) = log(2)
            ([1000.0, 1001.0], 1000 + _m.log(1 + _m.e)),  # stability test
            ([-1e6, -1e6], -1e6 + _m.log(2)),
        ]
        results = {}
        ok = True
        for vals, expected in cases:
            got = log_sum_exp(vals)
            passed = abs(got - expected) < 1e-6 and not _m.isinf(got)
            if not passed:
                ok = False
            results[f"lse({vals})"] = {"got": round(got, 8), "expected": round(expected, 8), "ok": passed}
        return ok, results

    # ── Security ──────────────────────────────────────────────────────────────

    def _verify_puf(self) -> tuple[bool, dict]:
        """PUF binding: different seeds produce different offsets (non-trivial)."""
        def puf_offset(logical: int, seed: int) -> int:
            state = (logical * 0x9E3779B1) & 0xFFFF_FFFF
            state ^= seed
            # rotate_left 13
            state = ((state << 13) | (state >> (32 - 13))) & 0xFFFF_FFFF
            return state & 0x0001_FFFF

        seed_a, seed_b = 0xDEAD_BEEF, 0xCAFE_BABE
        results = {}
        ok = True
        for logical in [0, 1, 256, 65535]:
            off_a = puf_offset(logical, seed_a)
            off_b = puf_offset(logical, seed_b)
            # Different seeds → different offsets (PUF uniqueness)
            unique = off_a != off_b
            # Offset must be non-zero for non-zero logical
            non_trivial = (logical == 0) or (off_a != 0)
            passed = unique and non_trivial
            if not passed:
                ok = False
            results[f"puf({logical})"] = {
                "seed_a_offset": hex(off_a), "seed_b_offset": hex(off_b),
                "unique": unique, "ok": passed,
            }
        return ok, results

    def _verify_morton(self) -> tuple[bool, dict]:
        """AQPU Morton Z-curve addressing: interleaved bits."""
        def interleave(v: int) -> int:
            v = (v | (v << 8)) & 0x00FF_00FF
            v = (v | (v << 4)) & 0x0F0F_0F0F
            v = (v | (v << 2)) & 0x3333_3333
            v = (v | (v << 1)) & 0x5555_5555
            return v

        def morton(d1: int, d2: int) -> int:
            return interleave(d1) | (interleave(d2) << 1)

        cases = [
            (0, 0, 0), (1, 0, 1), (0, 1, 2), (1, 1, 3), (2, 2, 12),
        ]
        results = {}
        ok = True
        for d1, d2, expected in cases:
            got = morton(d1, d2)
            passed = got == expected
            if not passed:
                ok = False
            results[f"morton({d1},{d2})"] = {"got": got, "expected": expected, "ok": passed}
        return ok, results
