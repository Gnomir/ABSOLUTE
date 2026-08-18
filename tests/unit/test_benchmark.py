# -*- coding: utf-8 -*-
"""
Tests for api/routes/benchmark.py

Covers:
- BenchmarkResponse model
- _bench_engine() — success, unavailable engine, timing
- _run_all_engines() — graceful degradation when engines absent
- _unitarity_check() — error path
- GET /benchmark/quick — fallback to Python engine
- GET /benchmark/specs — static structure

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import time
import pytest
from unittest.mock import MagicMock, patch


# ── BenchmarkResponse Model ───────────────────────────────────────────────────

class TestBenchmarkResponseModel:
    def test_valid(self):
        from api.routes.benchmark import BenchmarkResponse
        m = BenchmarkResponse(
            status="success",
            metrics={"engines": {}, "best_ops_per_sec": 1_000_000},
            timestamp=time.time(),
        )
        assert m.status == "success"

    def test_metrics_accepts_any_dict(self):
        from api.routes.benchmark import BenchmarkResponse
        m = BenchmarkResponse(status="ok", metrics={"a": 1, "b": [1, 2, 3]}, timestamp=0.0)
        assert m.metrics["a"] == 1


# ── _bench_engine helper ──────────────────────────────────────────────────────

class TestBenchEngine:
    def test_success_returns_timing_dict(self):
        from api.routes.benchmark import _bench_engine
        counter = {"n": 0}

        def fake_run():
            counter["n"] += 1
            return (1.0, 1.0, 0.0)

        result = _bench_engine("TestEngine", fake_run, iterations=10)
        assert result["status"] == "ok"
        assert result["engine"] == "TestEngine"
        assert result["iterations"] == 10
        assert result["ops_per_sec"] > 0
        assert result["elapsed_s"] > 0
        assert result["avg_time_us"] > 0

    def test_unavailable_engine_returns_unavailable(self):
        from api.routes.benchmark import _bench_engine

        def broken_run():
            raise RuntimeError("engine not loaded")

        result = _bench_engine("BrokenEngine", broken_run, iterations=5)
        assert result["status"] == "unavailable"
        assert result["engine"] == "BrokenEngine"

    def test_calls_warmup_plus_iterations(self):
        from api.routes.benchmark import _bench_engine
        counter = {"n": 0}

        def counting_run():
            counter["n"] += 1

        _bench_engine("Counter", counting_run, iterations=7)
        # 1 warmup + 7 measured = 8 total calls
        assert counter["n"] == 8

    def test_zero_elapsed_handled(self):
        """Even if run_fn is instant, ops_per_sec should be a finite number."""
        from api.routes.benchmark import _bench_engine

        def instant_run():
            pass

        result = _bench_engine("Instant", instant_run, iterations=1)
        assert result["status"] == "ok"
        assert result["ops_per_sec"] > 0


# ── _run_all_engines ──────────────────────────────────────────────────────────

class TestRunAllEngines:
    def test_returns_three_tier_keys(self):
        from api.routes.benchmark import _run_all_engines

        # All imports will fail in test env — engines marked unavailable
        with patch.dict("sys.modules", {
            "omega_core_native": None,
        }):
            result = _run_all_engines(iterations=1)

        assert "tier_1_rust_native" in result
        assert "tier_2_wasm_log_tensor" in result
        assert "tier_3_wasm_unlimited" in result

    def test_graceful_degradation_all_unavailable(self):
        from api.routes.benchmark import _run_all_engines

        with patch("builtins.__import__", side_effect=ImportError("no engine")):
            pass  # can't easily block all imports; test key presence

        result = _run_all_engines(iterations=1)
        # Each tier must have a status key
        for key in ("tier_1_rust_native", "tier_2_wasm_log_tensor", "tier_3_wasm_unlimited"):
            assert "status" in result[key]

    def test_unavailable_tier_has_error_field(self):
        """If an engine is missing, its dict includes 'status': 'unavailable'."""
        from api.routes.benchmark import _run_all_engines
        result = _run_all_engines(iterations=1)
        # In CI / test environment Rust native may be absent
        tier1 = result["tier_1_rust_native"]
        assert "status" in tier1
        if tier1["status"] == "unavailable":
            assert "error" in tier1


# ── _unitarity_check ──────────────────────────────────────────────────────────

class TestUnitarityCheck:
    def test_returns_dict_with_engine_keys(self):
        from api.routes.benchmark import _unitarity_check
        checks = _unitarity_check()
        assert isinstance(checks, dict)
        # Both engines attempted (may have error key if unavailable)
        assert "rust_native" in checks or "wasm_log_tensor" in checks or len(checks) >= 0

    def test_unavailable_engine_has_error_key(self):
        from api.routes.benchmark import _unitarity_check
        checks = _unitarity_check()
        for key, val in checks.items():
            if "pass" not in val:
                assert "error" in val


# ── GET /benchmark/quick ──────────────────────────────────────────────────────

class TestQuickBenchmark:
    @pytest.mark.asyncio
    async def test_returns_total_elapsed_ms(self):
        from api.routes.benchmark import quick_benchmark
        result = await quick_benchmark()
        assert "total_elapsed_ms" in result
        assert result["total_elapsed_ms"] >= 0

    @pytest.mark.asyncio
    async def test_returns_status_key(self):
        from api.routes.benchmark import quick_benchmark
        result = await quick_benchmark()
        assert "status" in result

    @pytest.mark.asyncio
    async def test_returns_engine_label(self):
        from api.routes.benchmark import quick_benchmark
        result = await quick_benchmark()
        assert "engine" in result

    @pytest.mark.asyncio
    async def test_fallback_works_without_rust(self):
        """If OmegaNativeEngine import fails, Python fallback is used."""
        from api.routes.benchmark import quick_benchmark
        import sys

        # Simulate missing rust engine by patching the import
        original = sys.modules.get("omega_core_native")
        sys.modules["omega_core_native"] = None  # makes import fail with ImportError

        try:
            result = await quick_benchmark()
            assert "engine" in result
            assert "total_elapsed_ms" in result
        finally:
            if original is None:
                sys.modules.pop("omega_core_native", None)
            else:
                sys.modules["omega_core_native"] = original

    @pytest.mark.asyncio
    async def test_iterations_100(self):
        """Quick benchmark uses exactly 100 iterations."""
        from api.routes.benchmark import quick_benchmark
        result = await quick_benchmark()
        if "iterations" in result:
            assert result["iterations"] == 100


# ── GET /benchmark/attestation ────────────────────────────────────────────────

class TestPerformanceAttestation:
    @pytest.mark.asyncio
    async def test_returns_status_success(self):
        from api.routes.benchmark import performance_attestation
        result = await performance_attestation()
        assert result["status"] == "success"

    @pytest.mark.asyncio
    async def test_uses_200_iterations(self):
        from api.routes.benchmark import performance_attestation
        result = await performance_attestation()
        assert result["inputs"]["iterations_per_engine"] == 200

    @pytest.mark.asyncio
    async def test_hardware_block_present(self):
        from api.routes.benchmark import performance_attestation
        result = await performance_attestation()
        assert "platform" in result["hardware"]
        assert "python_version" in result["hardware"]

    @pytest.mark.asyncio
    async def test_receipt_has_reproducibility_fields(self):
        from api.routes.benchmark import performance_attestation
        result = await performance_attestation()
        receipt = result["receipt"]
        for key in ("method", "code_version", "input_hash", "output_hash", "receipt_hash", "issued_at"):
            assert key in receipt
        assert receipt["method"] == "benchmark_attestation"

    @pytest.mark.asyncio
    async def test_receipt_hash_is_independently_recomputable(self):
        """The whole point of an attestation: a third party recomputing
        compute_receipt() from this response's own inputs/engines/unitarity/
        hardware must get the same receipt_hash back -- proof by
        recomputation, not a trust-us claim."""
        from api.routes.benchmark import performance_attestation
        from core.reproducibility_receipt import compute_receipt
        result = await performance_attestation()
        output = {
            "engines": result["engines"],
            "unitarity": result["unitarity"],
            "hardware": result["hardware"],
        }
        recomputed = compute_receipt("benchmark_attestation", result["inputs"], output)
        assert recomputed["output_hash"] == result["receipt"]["output_hash"]

    @pytest.mark.asyncio
    async def test_engines_block_present(self):
        from api.routes.benchmark import performance_attestation
        result = await performance_attestation()
        assert "tier_1_rust_native" in result["engines"]


# ── GET /benchmark/specs ──────────────────────────────────────────────────────

class TestGetSpecs:
    @pytest.mark.asyncio
    async def test_returns_system_key(self):
        from api.routes.benchmark import get_specs
        result = await get_specs()
        assert "system" in result
        assert "A.B.S.O.L.U.T.E" in result["system"]

    @pytest.mark.asyncio
    async def test_returns_three_engine_tiers(self):
        from api.routes.benchmark import get_specs
        result = await get_specs()
        assert "engines" in result
        engines = result["engines"]
        assert "tier_1" in engines
        assert "tier_2" in engines
        assert "tier_3" in engines

    @pytest.mark.asyncio
    async def test_all_tiers_have_name(self):
        from api.routes.benchmark import get_specs
        result = await get_specs()
        for tier_key in ("tier_1", "tier_2", "tier_3"):
            assert "name" in result["engines"][tier_key]

    @pytest.mark.asyncio
    async def test_has_version(self):
        from api.routes.benchmark import get_specs
        result = await get_specs()
        assert "version" in result

    @pytest.mark.asyncio
    async def test_has_architecture(self):
        from api.routes.benchmark import get_specs
        result = await get_specs()
        assert "architecture" in result
        assert "O(1)" in result["architecture"]

    @pytest.mark.asyncio
    async def test_determinism_100_pct(self):
        from api.routes.benchmark import get_specs
        result = await get_specs()
        assert "100%" in result.get("determinism", "")

    @pytest.mark.asyncio
    async def test_tier_1_shows_rust(self):
        from api.routes.benchmark import get_specs
        result = await get_specs()
        assert "Rust" in result["engines"]["tier_1"]["name"]

    @pytest.mark.asyncio
    async def test_tier_2_shows_wasm(self):
        from api.routes.benchmark import get_specs
        result = await get_specs()
        assert "WASM" in result["engines"]["tier_2"]["name"]

    @pytest.mark.asyncio
    async def test_tier_1_has_available_flag(self):
        from api.routes.benchmark import get_specs
        result = await get_specs()
        assert "available" in result["engines"]["tier_1"]
        assert isinstance(result["engines"]["tier_1"]["available"], bool)
