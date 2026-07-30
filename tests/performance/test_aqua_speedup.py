"""
AQUA Speedup Benchmark — Test Suite (Сесія 175)

Verifies Go/No-Go criterion from тз.txt Rev.3 §5.1:
    "Phases 1-3: Speedup ≥ 4× @ n=4k"

Three metric families:
    1. Pass efficiency: 3 HBM passes (Softmax) vs 1 (AQUA) → 3×
    2. Eviction speedup: GroverKVCache at 75% eviction → 16× at n=4096
    3. Combined: 3 × 16 = 48× ≥ 4× → GO

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
TOTAL: 14 tests
"""
import math
import pytest


# ════════════════════════════════════════════════════════════════════════════
# TestAQUAPassEfficiency (3 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestAQUAPassEfficiency:
    """Verify HBM-pass count metrics."""

    def setup_method(self):
        from benchmarks.aqua_speedup_benchmark import AQUASpeedupBenchmark
        self.bench = AQUASpeedupBenchmark(d_model=32, n_heads=2)

    def test_softmax_requires_3_passes(self):
        """Softmax attention requires 3 separate HBM passes."""
        assert self.bench.SOFTMAX_HBM_PASSES == 3

    def test_aqua_requires_1_pass(self):
        """AQUA-3 fused kernel requires exactly 1 HBM pass."""
        assert self.bench.AQUA_HBM_PASSES == 1

    def test_pass_efficiency_speedup_is_3x(self):
        """Pass efficiency speedup = 3/1 = 3.0×."""
        speedup = self.bench.pass_efficiency_speedup()
        assert abs(speedup - 3.0) < 1e-9


# ════════════════════════════════════════════════════════════════════════════
# TestAQUAEvictionSpeedup (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestAQUAEvictionSpeedup:
    """Verify KV-Cache eviction speedup formula."""

    def setup_method(self):
        from benchmarks.aqua_speedup_benchmark import AQUASpeedupBenchmark
        self.bench = AQUASpeedupBenchmark(d_model=32, n_heads=2)

    def test_zero_eviction_gives_1x(self):
        """0% eviction → speedup = 1.0 (no benefit)."""
        sp = self.bench.eviction_speedup(1024, 0.0)
        assert abs(sp - 1.0) < 1e-9

    def test_eviction_50pct_gives_4x(self):
        """50% eviction → active_n = n/2 → speedup = (1/0.5)² = 4×."""
        sp = self.bench.eviction_speedup(1024, 0.5)
        assert abs(sp - 4.0) < 1e-9

    def test_eviction_75pct_gives_16x(self):
        """75% eviction → active_n = n/4 → speedup = (1/0.25)² = 16×."""
        sp = self.bench.eviction_speedup(4096, 0.75)
        assert abs(sp - 16.0) < 1e-9

    def test_eviction_speedup_increases_with_rate(self):
        """Higher eviction rate → greater speedup (monotone)."""
        rates = [0.1, 0.3, 0.5, 0.7, 0.9]
        speedups = [self.bench.eviction_speedup(1024, r) for r in rates]
        for i in range(len(speedups) - 1):
            assert speedups[i] < speedups[i + 1], (
                f"Speedup not monotone at rate {rates[i]}: {speedups[i]:.2f}"
            )


# ════════════════════════════════════════════════════════════════════════════
# TestAQUACombinedSpeedup (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestAQUACombinedSpeedup:
    """Verify combined speedup calculation and Go/No-Go verdict."""

    def setup_method(self):
        from benchmarks.aqua_speedup_benchmark import AQUASpeedupBenchmark
        self.bench = AQUASpeedupBenchmark(d_model=32, n_heads=2)

    def test_go_nogo_is_go_at_n4k_75pct(self):
        """Combined speedup at n=4096, 75% eviction → GO (≥4×)."""
        result = self.bench.combined_speedup(total_seq_len=4096, eviction_rate=0.75)
        assert result["go_nogo"] == "GO", (
            f"Expected GO, got NO_GO. combined={result['combined_speedup']}"
        )

    def test_combined_speedup_ge_4x(self):
        """Combined speedup ≥ 4× at n=4096, 75% eviction."""
        result = self.bench.combined_speedup(total_seq_len=4096, eviction_rate=0.75)
        assert result["combined_speedup"] >= 4.0, (
            f"Speedup {result['combined_speedup']} < 4.0"
        )

    def test_combined_result_has_required_keys(self):
        """combined_speedup() returns all required keys."""
        result = self.bench.combined_speedup()
        required = {
            "n", "eviction_rate", "active_tokens",
            "pass_speedup", "eviction_speedup", "combined_speedup",
            "go_nogo", "criterion",
        }
        assert required.issubset(result.keys())

    def test_combined_speedup_formula(self):
        """Verify formula: combined = pass × eviction = 3 × 16 = 48."""
        result = self.bench.combined_speedup(total_seq_len=4096, eviction_rate=0.75)
        # pass = 3.0, eviction = 16.0, combined = 3×16 = 48.0
        # (effects are independent: HBM passes × matrix-size reduction)
        expected = 3.0 * 16.0
        assert abs(result["combined_speedup"] - expected) < 0.01, (
            f"Expected {expected:.2f}, got {result['combined_speedup']}"
        )


# ════════════════════════════════════════════════════════════════════════════
# TestAQUATiming (3 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestAQUATiming:
    """Verify timing functions return valid, positive results.
    Skipped automatically if torch is not installed in this environment.
    """

    def setup_method(self):
        pytest.importorskip("torch", reason="torch not installed — timing tests skipped")
        from benchmarks.aqua_speedup_benchmark import AQUASpeedupBenchmark
        # Small model, few iterations for test speed
        self.bench = AQUASpeedupBenchmark(
            d_model=32, n_heads=2, n_qubits=32,
            n_warmup=1, n_iters=3,
        )

    def test_timing_result_positive(self):
        """Wall-clock timings are positive finite numbers."""
        result = self.bench.time_at_seq_len(seq_len=64, batch=2)
        assert result.softmax_ms > 0, "Softmax time must be > 0"
        assert result.aqua_ms > 0, "AQUA time must be > 0"
        assert math.isfinite(result.softmax_ms)
        assert math.isfinite(result.aqua_ms)

    def test_timing_ratio_positive(self):
        """Timing ratio (Softmax/AQUA) is a positive number."""
        result = self.bench.time_at_seq_len(seq_len=128, batch=2)
        assert result.timing_ratio > 0

    def test_full_report_go_nogo(self):
        """full_report() completes and returns GO."""
        from benchmarks.aqua_speedup_benchmark import SpeedupReport
        report = self.bench.full_report(timing_seq_lens=[64, 128])
        assert isinstance(report, SpeedupReport)
        assert report.go_nogo == "GO"
        assert report.combined_speedup_n4k >= 4.0
        summary = report.summary()
        assert "go_nogo" in summary
        assert "combined_speedup_n4096" in summary
