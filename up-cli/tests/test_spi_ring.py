"""
SPI Ring Topology test suite
Tests: SPIFrame encode/decode, AQPUNode processing, SovereignRing computation,
       heartbeat, broadcast, sovereign mode architecture invariants
"""
import math
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from spi_ring import SovereignRing, AQPUNode, SPIFrame, RingResult
from spi_ring.ring import SPIFrameType, _aqpu_collapse, _log_sum_exp, _split_evenly, _fnv1a32


# ── SPIFrame ──────────────────────────────────────────────────────────────────

class TestSPIFrame:

    def test_encode_decode_roundtrip(self):
        frame = SPIFrame(SPIFrameType.TASK_SLICE, node_id=0, payload=b"test")
        raw = frame.encode()
        decoded = SPIFrame.decode(raw)
        assert decoded.frame_type == SPIFrameType.TASK_SLICE
        assert decoded.node_id == 0
        assert decoded.payload == b"test"

    def test_magic_header(self):
        frame = SPIFrame(SPIFrameType.HEARTBEAT, node_id=1, payload=b"OK")
        raw = frame.encode()
        assert raw[:4] == b"AQPU"

    def test_crc_mismatch_raises(self):
        frame = SPIFrame(SPIFrameType.TASK_SLICE, 0, b"data")
        raw = bytearray(frame.encode())
        raw[-1] ^= 0xFF  # corrupt CRC
        with pytest.raises(ValueError, match="CRC mismatch"):
            SPIFrame.decode(bytes(raw))

    def test_bad_magic_raises(self):
        raw = b"BADD" + b"\x01\x00\x04\x00" + b"data" + b"\x00\x00\x00\x00"
        with pytest.raises(ValueError, match="Bad magic"):
            SPIFrame.decode(raw)

    def test_payload_too_large_raises(self):
        frame = SPIFrame(SPIFrameType.TASK_SLICE, 0, b"x" * 249)
        with pytest.raises(ValueError, match="Payload too large"):
            frame.encode()

    def test_all_frame_types_encode(self):
        for ft in SPIFrameType:
            f = SPIFrame(ft, node_id=2, payload=b"test")
            raw = f.encode()
            d = SPIFrame.decode(raw)
            assert d.frame_type == ft

    def test_empty_payload(self):
        frame = SPIFrame(SPIFrameType.HEARTBEAT, 0, b"")
        raw = frame.encode()
        d = SPIFrame.decode(raw)
        assert d.payload == b""

    def test_max_payload(self):
        frame = SPIFrame(SPIFrameType.RESULT_PARTIAL, 3, b"x" * 248)
        raw = frame.encode()
        d = SPIFrame.decode(raw)
        assert len(d.payload) == 248


# ── AQPUNode ──────────────────────────────────────────────────────────────────

class TestAQPUNode:

    def _node(self, node_id=0) -> AQPUNode:
        return AQPUNode(node_id=node_id, chip_id="stm32h743", n_qubits=100)

    def test_heartbeat_responds_ok(self):
        node = self._node()
        node.receive(SPIFrame(SPIFrameType.HEARTBEAT, 0, b"PING"))
        response = node.process()
        assert response is not None
        assert response.payload == b"OK"

    def test_task_slice_returns_partial(self):
        node = self._node()
        payload = struct.pack(">f", 1.0) + struct.pack(">I", 100)
        node.receive(SPIFrame(SPIFrameType.TASK_SLICE, 0, payload))
        result = node.process()
        assert result is not None
        assert result.frame_type == SPIFrameType.RESULT_PARTIAL

    def test_task_slice_dominant_in_range(self):
        node = self._node()
        payload = struct.pack(">f", 1.0) + struct.pack(">I", 50)
        node.receive(SPIFrame(SPIFrameType.TASK_SLICE, 0, payload))
        result = node.process()
        dominant = struct.unpack(">f", result.payload[:4])[0]
        assert 0.0 < dominant <= 1.0

    def test_empty_inbox_returns_none(self):
        node = self._node()
        assert node.process() is None

    def test_frames_processed_counter(self):
        node = self._node()
        for _ in range(3):
            node.receive(SPIFrame(SPIFrameType.HEARTBEAT, 0, b""))
            node.process()
        assert node.stats["frames_processed"] == 3

    def test_stats_fields(self):
        node = self._node(5)
        s = node.stats
        assert s["node_id"] == 5
        assert s["chip_id"] == "stm32h743"
        assert s["tier"] == "A"
        assert s["active"] is True


# ── SovereignRing ─────────────────────────────────────────────────────────────

class TestSovereignRing:

    def _ring(self, n=3, chip="stm32h743", q=100) -> SovereignRing:
        return SovereignRing.build(node_count=n, chip_id=chip, n_qubits=q, simulation=True)

    def test_build_minimum_2_nodes(self):
        ring = self._ring(n=2)
        assert len(ring.nodes) == 2

    def test_less_than_2_nodes_raises(self):
        with pytest.raises(ValueError, match="at least 2"):
            SovereignRing([AQPUNode(0, "stm32h743")])

    def test_compute_returns_result(self):
        ring = self._ring(n=3)
        result = ring.compute([1.0, 0.8, 0.6], n_qubits=50)
        assert isinstance(result, RingResult)

    def test_dominant_in_range(self):
        ring = self._ring(n=4)
        result = ring.compute([1.0] * 8, n_qubits=100)
        assert 0.0 <= result.dominant_aggregated <= 1.0

    def test_per_node_count_matches_ring_size(self):
        ring = self._ring(n=3)
        result = ring.compute([0.5, 0.7, 0.9], n_qubits=30)
        assert len(result.per_node) == 3

    def test_sha256_proof_present(self):
        ring = self._ring(n=2)
        result = ring.compute([1.0, 0.5], n_qubits=10)
        assert len(result.sha256_proof) == 64  # sha256 hex

    def test_deterministic_computation(self):
        ring = self._ring(n=3, q=50)
        r1 = ring.compute([1.0, 0.8, 0.6], n_qubits=50)
        r2 = ring.compute([1.0, 0.8, 0.6], n_qubits=50)
        assert r1.dominant_aggregated == pytest.approx(r2.dominant_aggregated)

    def test_empty_targets(self):
        ring = self._ring(n=3)
        result = ring.compute([], n_qubits=50)
        assert result.dominant_aggregated == 0.0

    def test_heartbeat_all_alive(self):
        ring = self._ring(n=4)
        status = ring.heartbeat()
        assert len(status) == 4
        for _, info in status.items():
            assert info["alive"] is True

    def test_broadcast_reaches_all_nodes(self):
        ring = self._ring(n=3)
        sent = ring.broadcast(SPIFrameType.HEARTBEAT, b"BCAST")
        assert sent == 3

    def test_topology_fields(self):
        ring = self._ring(n=3)
        topo = ring.topology
        assert topo["node_count"] == 3
        assert topo["topology"] == "SPI_RING"
        assert topo["mode"] == "SOVEREIGN"
        assert topo["simulation"] is True
        assert len(topo["nodes"]) == 3

    def test_5_node_ring(self):
        ring = self._ring(n=5, q=200)
        result = ring.compute([1.0] * 10, n_qubits=200)
        assert result.n_nodes == 5
        assert result.dominant_aggregated > 0

    def test_latency_positive(self):
        ring = self._ring(n=3)
        result = ring.compute([1.0, 0.9], n_qubits=50)
        assert result.latency_us >= 0.0


# ── Math helpers ──────────────────────────────────────────────────────────────

class TestRingMath:

    def test_aqpu_collapse_range(self):
        for n in [1, 10, 100, 1000, 1_000_000]:
            d = _aqpu_collapse(n)
            assert 0.0 < d <= 1.001, f"n={n}: dominant={d}"

    def test_aqpu_collapse_zero(self):
        assert _aqpu_collapse(0) == 0.0

    def test_log_sum_exp_stable(self):
        result = _log_sum_exp([1000.0, 1001.0, 1002.0])
        assert not math.isinf(result)
        assert result > 1002.0

    def test_log_sum_exp_empty(self):
        assert math.isinf(_log_sum_exp([]))

    def test_split_evenly_3_into_3(self):
        chunks = _split_evenly([1, 2, 3, 4, 5, 6], 3)
        assert chunks == [[1, 2], [3, 4], [5, 6]]

    def test_split_evenly_remainder(self):
        chunks = _split_evenly([1, 2, 3, 4, 5], 3)
        assert len(chunks) == 3
        assert sum(len(c) for c in chunks) == 5

    def test_fnv1a32_deterministic(self):
        h1 = _fnv1a32(b"AQPU_TEST")
        h2 = _fnv1a32(b"AQPU_TEST")
        assert h1 == h2

    def test_fnv1a32_different_inputs_differ(self):
        assert _fnv1a32(b"aaa") != _fnv1a32(b"bbb")
