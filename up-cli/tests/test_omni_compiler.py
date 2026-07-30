"""
O.M.N.I. Compiler test suite
Tests: amplitude branch, phase branch, O.R.I.G.A.M.I., full compile pipeline
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from omni_compiler.amplitude_branch import (
    collapse, classify_task, fractal_depth, geometric_shrink, generate_c_collapse
)
from omni_compiler.phase_branch import (
    qft, bit_reverse_permutation, fma_complex, log_sum_exp, generate_c_qft
)
from omni_compiler.origami_optimizer import (
    TensorNode, ChipTopology, fold, estimate_speedup, generate_tile_loop
)
from omni_compiler.compiler import compile_for_chip, load_profile


# ── Amplitude Branch ──────────────────────────────────────────────────────────

class TestAmplitudeBranch:

    def test_collapse_small_qubits(self):
        r = collapse(10)
        assert 0.0 <= r.probability <= 1.0
        assert r.engine_hint == "rust_native"
        assert r.qubits == 10

    def test_collapse_large_qubits(self):
        r = collapse(1_000_000)
        assert r.engine_hint == "log_tensor"
        assert r.probability > 0.0

    def test_collapse_sovereign(self):
        r = collapse(6_000_000_000)
        assert r.engine_hint == "sovereign"

    def test_dominant_is_max_abs_xy(self):
        r = collapse(500)
        assert r.dominant == pytest.approx(max(abs(r.x), abs(r.y)))

    def test_o1_same_time_small_large(self):
        import time
        t0 = time.perf_counter(); collapse(10); t1 = time.perf_counter()
        t2 = time.perf_counter(); collapse(5_000_000_000); t3 = time.perf_counter()
        # Both must complete < 1ms — O(1) proof
        assert (t1 - t0) < 0.001
        assert (t3 - t2) < 0.001

    def test_classify_amplitude_tasks(self):
        assert classify_task("search optimisation") == "amplitude"
        assert classify_task("logistics routing") == "amplitude"
        assert classify_task("drug screening") == "amplitude"

    def test_classify_phase_tasks(self):
        assert classify_task("QFT transform") == "phase"
        assert classify_task("shor factoring") == "phase"
        assert classify_task("QPE phase estimation") == "phase"

    def test_fractal_depth_formula(self):
        _PHI = 1.6180339887498948482
        n = 1000
        expected = math.log(n) / math.log(1 + _PHI)
        assert fractal_depth(n) == pytest.approx(expected, rel=1e-9)

    def test_fractal_depth_monotonic(self):
        depths = [fractal_depth(n) for n in [10, 100, 1000, 10000]]
        assert all(depths[i] < depths[i+1] for i in range(len(depths)-1))

    def test_geometric_shrink_decreases(self):
        d1 = geometric_shrink(1.0)
        d5 = geometric_shrink(5.0)
        assert d1 > d5 > 0

    def test_generate_c_collapse_contains_essentials(self):
        r = collapse(100)
        code = generate_c_collapse(r, "STM32H743")
        assert "aqpu_collapse" in code
        assert "AQPU_THETA" in code
        assert "max(|x|, |y|)" in code


# ── Phase Branch ──────────────────────────────────────────────────────────────

class TestPhaseBranch:

    def test_qft_size(self):
        r = qft(3)
        assert len(r.re) == 8
        assert len(r.im) == 8

    def test_qft_norm(self):
        r = qft(2)
        norm_sq = sum(x**2 + y**2 for x, y in zip(r.re, r.im))
        assert norm_sq == pytest.approx(1.0, abs=1e-6)

    def test_bit_reverse_size_preserved(self):
        re = [1.0, 2.0, 3.0, 4.0]
        im = [0.0, 0.0, 0.0, 0.0]
        re2, im2 = bit_reverse_permutation(re, im)
        assert len(re2) == 4
        assert len(im2) == 4

    def test_fma_complex_identity(self):
        # (1+0i) × (1+0i) + (0+0i) = (1+0i)
        r, i = fma_complex(1.0, 0.0, 1.0, 0.0, 0.0, 0.0)
        assert r == pytest.approx(1.0)
        assert i == pytest.approx(0.0)

    def test_fma_complex_imaginary(self):
        # (0+1i) × (0+1i) + (0+0i) = -1+0i
        r, i = fma_complex(0.0, 1.0, 0.0, 1.0, 0.0, 0.0)
        assert r == pytest.approx(-1.0)
        assert i == pytest.approx(0.0)

    def test_log_sum_exp_stable(self):
        large = [1000.0, 1001.0, 1002.0]
        result = log_sum_exp(large)
        assert not math.isinf(result)
        assert result > 1002.0

    def test_generate_c_qft_no_malloc(self):
        code = generate_c_qft(4, "STM32F407", 192)
        assert "malloc" not in code
        assert "SoA" in code
        assert "RBIT" in code


# ── O.R.I.G.A.M.I. Optimizer ─────────────────────────────────────────────────

class TestOrigamiOptimizer:

    def _chip(self, l1_kb: int = 16, sram_kb: int = 256) -> ChipTopology:
        return ChipTopology(
            name="test_chip",
            l1_cache_bytes=l1_kb * 1024,
            sram_bytes=sram_kb * 1024,
            has_fpu=True,
            has_simd=True,
            simd_width=4,
        )

    def test_fold_returns_config(self):
        nodes = [TensorNode("v", 1024)]
        cfg = fold(nodes, self._chip())
        assert cfg.tile_size > 0
        assert cfg.num_tiles >= 1
        assert 0.0 <= cfg.l1_utilization <= 1.0

    def test_tile_fits_l1(self):
        nodes = [TensorNode("v", 4096)]
        chip = self._chip(l1_kb=8)
        cfg = fold(nodes, chip)
        used = cfg.tile_size * 4 * 4  # 4 arrays × float32
        assert used <= chip.l1_cache_bytes

    def test_reorder_by_entanglement(self):
        nodes = [
            TensorNode("low",  100, entanglement=0.5),
            TensorNode("high", 100, entanglement=2.0),
            TensorNode("mid",  100, entanglement=1.0),
        ]
        cfg = fold(nodes, self._chip())
        assert cfg.reorder[0] == "high"
        assert cfg.reorder[-1] == "low"

    def test_speedup_increases_with_size(self):
        assert estimate_speedup(10) < estimate_speedup(500)
        assert estimate_speedup(500) < estimate_speedup(5000)

    def test_generate_tile_loop_syntax(self):
        nodes = [TensorNode("v", 512)]
        chip = self._chip()
        cfg = fold(nodes, chip)
        code = generate_tile_loop(cfg, chip)
        assert "for" in code
        assert "ORIGAMI_TILE" in code
        assert "malloc" not in code


# ── Full Pipeline ─────────────────────────────────────────────────────────────

class TestFullPipeline:

    def test_compile_stm32h743_amplitude(self):
        r = compile_for_chip("stm32h743", qubits=100, task_description="search")
        assert r.branch == "amplitude"
        assert r.engine == "rust_native"
        assert r.certainty == 1.0
        assert "STM32H743" in r.c_code
        assert r.amplitude is not None

    def test_compile_nrf52840_amplitude(self):
        r = compile_for_chip("nrf52840", qubits=50, task_description="optimization")
        assert r.branch == "amplitude"
        assert "nRF52840" in r.c_code

    def test_compile_rp2040_amplitude(self):
        r = compile_for_chip("rp2040", qubits=200, task_description="logistics")
        assert r.branch == "amplitude"
        assert r.tile_config is not None

    def test_compile_phase_branch(self):
        r = compile_for_chip("stm32h743", qubits=8, task_description="QFT transform")
        assert r.branch == "phase"
        assert "AQPU_QFT" in r.c_code
        assert r.tile_config is not None

    def test_compile_no_malloc_in_output(self):
        for chip_id in ["stm32h743", "nrf52840", "rp2040"]:
            r = compile_for_chip(chip_id, qubits=64, task_description="search")
            assert "malloc" not in r.c_code, f"malloc found in {chip_id} output"

    def test_compile_ultra_secret_header(self):
        r = compile_for_chip("stm32f407", qubits=32, task_description="fraud detection")
        assert "ULTRA-SECRET" in r.c_code

    def test_load_profile_stm32h743(self):
        p = load_profile("stm32h743")
        assert p.tier == "A"
        assert p.sram_kb == 1024
        assert p.has_fpu is True
        assert p.max_qubits_native == 1023

    def test_load_profile_rp2040_tier_b(self):
        p = load_profile("rp2040")
        assert p.tier == "B"
        assert p.has_fpu is False
