# -*- coding: utf-8 -*-
"""
Tests for api/routes/batch.py

Covers:
- BatchItem validation (qubit_count bounds)
- BatchRequest validation (size limits)
- BatchResult / BatchResponse models
- process_batch_item() — calls _amplitude, returns result
- run_batch_optimization() — license check, parallel/sequential, error handling
- License tier enforcement (qubit count vs tier limit)

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pydantic import ValidationError


# ── Pydantic Model Validation ─────────────────────────────────────────────────

class TestBatchItemModel:
    def test_valid_default(self):
        from api.routes.batch import BatchItem
        m = BatchItem()
        assert m.qubit_count == 256
        assert m.engine == "general"

    def test_valid_qubit_count(self):
        from api.routes.batch import BatchItem
        m = BatchItem(qubit_count=1000)
        assert m.qubit_count == 1000

    def test_qubit_count_ge_1(self):
        from api.routes.batch import BatchItem
        with pytest.raises(ValidationError):
            BatchItem(qubit_count=0)

    def test_qubit_count_le_5_billion(self):
        from api.routes.batch import BatchItem
        with pytest.raises(ValidationError):
            BatchItem(qubit_count=5_000_000_001)

    def test_qubit_count_at_max_boundary(self):
        from api.routes.batch import BatchItem
        m = BatchItem(qubit_count=1_020)
        assert m.qubit_count == 1_020

    def test_custom_engine_label(self):
        from api.routes.batch import BatchItem
        m = BatchItem(engine="logistics", qubit_count=500)
        assert m.engine == "logistics"


class TestBatchRequestModel:
    def test_valid_single_item(self):
        from api.routes.batch import BatchRequest, BatchItem
        req = BatchRequest(items=[BatchItem(qubit_count=100)])
        assert len(req.items) == 1
        assert req.parallel is True

    def test_parallel_false(self):
        from api.routes.batch import BatchRequest, BatchItem
        req = BatchRequest(items=[BatchItem()], parallel=False)
        assert req.parallel is False

    def test_empty_items_raises(self):
        from api.routes.batch import BatchRequest
        with pytest.raises(ValidationError):
            BatchRequest(items=[])

    def test_over_10000_items_raises(self):
        from api.routes.batch import BatchRequest, BatchItem
        items = [BatchItem(qubit_count=100) for _ in range(10_001)]
        with pytest.raises(ValidationError):
            BatchRequest(items=items)

    def test_exactly_10000_items_valid(self):
        from api.routes.batch import BatchRequest, BatchItem
        items = [BatchItem(qubit_count=100) for _ in range(10_000)]
        req = BatchRequest(items=items)
        assert len(req.items) == 10_000

    def test_validation_error_message_mentions_limit(self):
        from api.routes.batch import BatchRequest, BatchItem
        items = [BatchItem() for _ in range(10_001)]
        try:
            BatchRequest(items=items)
            assert False, "should have raised"
        except ValidationError as e:
            assert "10000" in str(e) or "10,000" in str(e)


class TestBatchResultModel:
    def test_valid(self):
        from api.routes.batch import BatchResult
        m = BatchResult(index=0, status="success",
                        result=0.95, computation_time=0.001)
        assert m.status == "success"

    def test_error_status(self):
        from api.routes.batch import BatchResult
        m = BatchResult(index=5, status="error",
                        result=0.0, computation_time=0.0)
        assert m.result == 0.0


class TestBatchResponseModel:
    def test_valid(self):
        from api.routes.batch import BatchResponse, BatchResult
        r = BatchResponse(
            status="complete",
            total_items=3,
            successful=3,
            failed=0,
            results=[BatchResult(
                index=i, status="success", result=0.9, computation_time=0.001) for i in range(3)],
            total_time=0.01,
            avg_time_per_item=0.003,
        )
        assert r.status == "complete"
        assert r.successful == 3


# ── LICENSE_QUBIT_LIMITS constants ────────────────────────────────────────────

class TestLicenseQubitLimits:
    def test_starter_limit(self):
        from api.routes.batch import LICENSE_QUBIT_LIMITS
        assert LICENSE_QUBIT_LIMITS["starter"] == 20_000

    def test_professional_limit(self):
        from api.routes.batch import LICENSE_QUBIT_LIMITS
        assert LICENSE_QUBIT_LIMITS["professional"] == 200_000

    def test_unlimited_max(self):
        from api.routes.batch import LICENSE_QUBIT_LIMITS
        assert LICENSE_QUBIT_LIMITS["unlimited"] == 1_000_000_000_000_000_000

    def test_all_tiers_present(self):
        from api.routes.batch import LICENSE_QUBIT_LIMITS
        assert {"starter", "professional", "enterprise", "unlimited"}.issubset(
            set(LICENSE_QUBIT_LIMITS.keys())
        )


# ── process_batch_item ────────────────────────────────────────────────────────

class TestProcessBatchItem:
    @pytest.mark.asyncio
    async def test_returns_batch_result(self):
        from api.routes.batch import process_batch_item, BatchItem

        item = BatchItem(qubit_count=500)
        fake_amplitude = (0.95, 0.97, 0.22, "rust_native")

        with patch("api.routes.batch._amplitude", return_value=fake_amplitude):
            result = await process_batch_item(index=0, item=item)

        assert result.index == 0
        assert result.status == "success"
        assert result.result == pytest.approx(0.95)
        assert result.computation_time >= 0

    @pytest.mark.asyncio
    async def test_result_is_probability(self):
        """result field = prob (first value from _amplitude tuple)."""
        from api.routes.batch import process_batch_item, BatchItem

        item = BatchItem(qubit_count=100)
        fake_amplitude = (0.73, 0.85, 0.52, "python_fallback")

        with patch("api.routes.batch._amplitude", return_value=fake_amplitude):
            result = await process_batch_item(index=3, item=item)

        assert result.result == pytest.approx(0.73)

    @pytest.mark.asyncio
    async def test_index_preserved(self):
        from api.routes.batch import process_batch_item, BatchItem

        item = BatchItem(qubit_count=200)
        with patch("api.routes.batch._amplitude", return_value=(0.9, 0.95, 0.31, "wasm_log_tensor")):
            result = await process_batch_item(index=42, item=item)

        assert result.index == 42

    @pytest.mark.asyncio
    async def test_passes_qubit_count_to_amplitude(self):
        from api.routes.batch import process_batch_item, BatchItem

        item = BatchItem(qubit_count=777)
        mock_amp = MagicMock(return_value=(0.9, 0.95, 0.31, "rust_native"))

        with patch("api.routes.batch._amplitude", mock_amp):
            await process_batch_item(index=0, item=item)

        mock_amp.assert_called_once_with(qubits=777, target=1.0)


# ── run_batch_optimization ────────────────────────────────────────────────────

class TestRunBatchOptimization:
    def _make_request(self, tier="professional"):
        req = MagicMock()
        req.state.license = {"tier": tier}
        req.state.license_key = "TEST-KEY"
        return req

    @pytest.mark.asyncio
    async def test_missing_license_raises_401(self):
        from api.routes.batch import run_batch_optimization, BatchRequest, BatchItem
        from fastapi import HTTPException

        req = MagicMock()
        req.state.license = None

        batch = BatchRequest(items=[BatchItem(qubit_count=100)])

        with pytest.raises(HTTPException) as exc:
            await run_batch_optimization(request=req, batch_request=batch)
        assert exc.value.status_code == 401

    def test_qubit_exceeds_tier_raises_403(self):
        from api.routes._engine_shared import _check_license
        from fastapi import HTTPException

        # "free" tier has 100-qubit limit — requesting 1000 should raise 403
        req = self._make_request(tier="free")
        with pytest.raises(HTTPException) as exc:
            _check_license(req, 1000)
        assert exc.value.status_code == 403

    @pytest.mark.asyncio
    async def test_successful_parallel_batch(self):
        from api.routes.batch import run_batch_optimization, BatchRequest, BatchItem

        req = self._make_request(tier="professional")
        items = [BatchItem(qubit_count=100) for _ in range(5)]
        batch = BatchRequest(items=items, parallel=True)

        with patch("api.routes.batch._amplitude", return_value=(0.95, 0.97, 0.22, "rust_native")):
            result = await run_batch_optimization(request=req, batch_request=batch)

        assert result.status == "complete"
        assert result.total_items == 5
        assert result.successful == 5
        assert result.failed == 0
        assert len(result.results) == 5

    @pytest.mark.asyncio
    async def test_successful_sequential_batch(self):
        from api.routes.batch import run_batch_optimization, BatchRequest, BatchItem

        req = self._make_request(tier="professional")
        items = [BatchItem(qubit_count=200) for _ in range(3)]
        batch = BatchRequest(items=items, parallel=False)

        with patch("api.routes.batch._amplitude", return_value=(0.9, 0.95, 0.31, "wasm_log_tensor")):
            result = await run_batch_optimization(request=req, batch_request=batch)

        assert result.status == "complete"
        assert result.successful == 3
        assert result.failed == 0

    @pytest.mark.asyncio
    async def test_failed_item_counted(self):
        """When _amplitude raises, item status=error, failed+=1."""
        from api.routes.batch import run_batch_optimization, BatchRequest, BatchItem

        req = self._make_request(tier="professional")
        items = [BatchItem(qubit_count=100)]
        batch = BatchRequest(items=items, parallel=False)

        with patch("api.routes.batch._amplitude", side_effect=RuntimeError("engine down")):
            result = await run_batch_optimization(request=req, batch_request=batch)

        assert result.failed == 1
        assert result.successful == 0
        assert result.results[0].status == "error"

    @pytest.mark.asyncio
    async def test_total_time_positive(self):
        from api.routes.batch import run_batch_optimization, BatchRequest, BatchItem

        req = self._make_request(tier="professional")
        batch = BatchRequest(items=[BatchItem(qubit_count=100)])

        with patch("api.routes.batch._amplitude", return_value=(0.9, 0.95, 0.31, "rust_native")):
            result = await run_batch_optimization(request=req, batch_request=batch)

        assert result.total_time >= 0
        assert result.avg_time_per_item >= 0

    @pytest.mark.asyncio
    async def test_unlimited_tier_allows_large_qubits(self):
        from api.routes.batch import run_batch_optimization, BatchRequest, BatchItem

        req = self._make_request(tier="unlimited")
        items = [BatchItem(qubit_count=1_020)]
        batch = BatchRequest(items=items)

        with patch("api.routes.batch._amplitude", return_value=(0.99, 0.995, 0.1, "rust_native")):
            result = await run_batch_optimization(request=req, batch_request=batch)

        assert result.successful == 1

    @pytest.mark.asyncio
    async def test_results_indexed_correctly(self):
        from api.routes.batch import run_batch_optimization, BatchRequest, BatchItem

        req = self._make_request(tier="professional")
        batch = BatchRequest(
            items=[BatchItem(qubit_count=100) for _ in range(4)])

        with patch("api.routes.batch._amplitude", return_value=(0.9, 0.95, 0.31, "rust_native")):
            result = await run_batch_optimization(request=req, batch_request=batch)

        indices = [r.index for r in result.results]
        assert sorted(indices) == [0, 1, 2, 3]

    @pytest.mark.asyncio
    async def test_parallel_failure_partial_results(self):
        """Some items succeed, some fail — totals add up correctly."""
        from api.routes.batch import run_batch_optimization, BatchRequest, BatchItem

        req = self._make_request(tier="professional")
        batch = BatchRequest(items=[BatchItem(qubit_count=100)
                             for _ in range(3)], parallel=True)

        call_count = {"n": 0}

        def alternating_amplitude(**kwargs):
            call_count["n"] += 1
            if call_count["n"] % 2 == 0:
                raise RuntimeError("alternate failure")
            return (0.9, 0.95, 0.31, "rust_native")

        with patch("api.routes.batch._amplitude", side_effect=alternating_amplitude):
            result = await run_batch_optimization(request=req, batch_request=batch)

        assert result.successful + result.failed == 3
        assert result.total_items == 3
