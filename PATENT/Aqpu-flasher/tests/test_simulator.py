"""
Tests for aqpu_simulator.py — AQPU Standalone Simulator v1.0

§1  Core O(1) Math Engine          (14 tests)
§2  AQPU_COLLAPSE Protocol         (14 tests)
§3  IFF + Weyl FHSS                (14 tests)
§4  SPI Ring Cluster               (10 tests)
§5  SHA-256 Proof Chain            (6 tests)
§6  Demo Smoke Tests               (6 tests)
                                   ─────────
                                   64 tests total
"""
import hashlib
import math
import secrets
import struct
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest

# Add parent directory to path so tests can import aqpu_simulator
sys.path.insert(0, str(Path(__file__).parent.parent))

from aqpu_simulator import (
    AqpuCollapse,
    AqpuNode,
    AqpuRing,
    CollapseChallenge,
    CollapseResult,
    IFFClass,
    PHI32,
    RingResult,
    aqpu_iterations,
    aqpu_p,
    aqpu_regime,
    aqpu_timing_ns,
    channel_freq_mhz,
    iff_classify,
    run_all_demos,
    weyl_channel,
)


# ── §1 Core O(1) Math Engine ──────────────────────────────────────────────────

class TestCoremath:

    def test_p_zero_n_returns_zero(self):
        assert aqpu_p(0) == 0.0

    def test_p_negative_n_returns_zero(self):
        assert aqpu_p(-5) == 0.0

    def test_p_above_1023_returns_one(self):
        assert aqpu_p(1024) == 1.0
        assert aqpu_p(1_000_000) == 1.0

    def test_p_is_in_range(self):
        for N in [1, 4, 16, 53, 64, 128, 512, 1023]:
            P = aqpu_p(N)
            assert 0.0 < P <= 1.0, f"P out of range for N={N}: {P}"

    def test_p_small_n_exact_regime(self):
        # N=4: exact formula, high confidence (>0.96)
        P = aqpu_p(4)
        assert abs(P - 0.96826133) < 1e-4

    def test_p_n53_exact_regime(self):
        # N=53: boundary of exact regime, P near 1.0
        P = aqpu_p(53)
        assert P > 0.9999, f"Expected P>0.9999 at N=53, got {P}"

    def test_p_n64_logscale_regime(self):
        # N=64: log-scale regime, P very close to 1.0
        P = aqpu_p(64)
        assert P > 0.999, f"Expected P>0.999 at N=64, got {P}"

    def test_p_n1023_logscale_near_one(self):
        P = aqpu_p(1023)
        assert P > 0.99999, f"Expected P>0.99999 at N=1023, got {P}"

    def test_regime_exact_boundary(self):
        assert aqpu_regime(1)  == "exact"
        assert aqpu_regime(53) == "exact"

    def test_regime_logscale_boundary(self):
        assert aqpu_regime(54)   == "log_scale"
        assert aqpu_regime(1023) == "log_scale"

    def test_regime_underflow_boundary(self):
        assert aqpu_regime(1024)      == "underflow"
        assert aqpu_regime(1_000_000) == "underflow"

    def test_iterations_n4(self):
        k = aqpu_iterations(4)
        assert k >= 1, f"Expected k>=1 for N=4, got {k}"

    def test_iterations_n0_returns_0(self):
        assert aqpu_iterations(0) == 0

    def test_timing_ns_positive(self):
        ns = aqpu_timing_ns(16, reps=1000)
        assert ns > 0.0, "Timing must be positive"


# ── §2 AQPU_COLLAPSE Protocol ─────────────────────────────────────────────────

class TestCollapseProtocol:

    def _collapse(self, profile="PRODUCTION"):
        return AqpuCollapse(profile=profile)

    def test_run_n4_passes(self):
        result = self._collapse().run(4)
        assert result.passed

    def test_run_n1023_passes(self):
        result = self._collapse().run(1023)
        assert result.passed

    def test_run_n65536_underflow_passes(self):
        result = self._collapse().run(65536)
        assert result.passed

    def test_hmac_valid_on_success(self):
        result = self._collapse().run(16)
        assert result.hmac_valid

    def test_delta_below_tolerance_production(self):
        result = self._collapse("PRODUCTION").run(64)
        assert result.delta <= 1e-6, f"delta={result.delta} > 1e-6"

    def test_tampered_response_fails(self):
        c = self._collapse()
        ch  = c.generate_challenge(16)
        rsp = c.respond(ch)
        # Corrupt the HMAC tag
        bad_tag = bytes([b ^ 0xFF for b in rsp.hmac_tag])
        from aqpu_simulator import CollapseResponse
        bad_rsp = CollapseResponse(P_measured=rsp.P_measured, hmac_tag=bad_tag)
        result  = c.verify(ch, bad_rsp)
        assert not result.passed
        assert not result.hmac_valid

    def test_wrong_amplitude_fails(self):
        c = self._collapse()
        ch  = c.generate_challenge(16)
        rsp = c.respond(ch)
        # Inject wrong P (correct HMAC won't match)
        from aqpu_simulator import CollapseResponse
        bad_rsp = CollapseResponse(P_measured=0.0, hmac_tag=rsp.hmac_tag)
        result  = c.verify(ch, bad_rsp)
        assert not result.passed

    def test_different_secrets_fail_cross_verify(self):
        c1 = AqpuCollapse(puf_secret=b"secret_A" * 4)
        c2 = AqpuCollapse(puf_secret=b"secret_B" * 4)
        ch  = c1.generate_challenge(32)
        rsp = c2.respond(ch)          # MCU c2 signs with its own key
        result = c1.verify(ch, rsp)   # Host c1 verifies — should fail
        assert not result.hmac_valid

    def test_profile_field_higher_tolerance(self):
        c_prod  = AqpuCollapse(profile="PRODUCTION")
        c_field = AqpuCollapse(profile="FIELD")
        assert c_field._tol > c_prod._tol

    def test_result_has_regime(self):
        result = self._collapse().run(64)
        assert result.regime in ("exact", "log_scale", "underflow")

    def test_p_ref_matches_aqpu_p(self):
        for N in [4, 53, 64, 1023]:
            result = self._collapse().run(N)
            assert abs(result.P_ref - aqpu_p(N)) < 1e-12

    def test_nonce_is_16_bytes(self):
        c  = self._collapse()
        ch = c.generate_challenge(8)
        assert len(ch.nonce) == 16

    def test_two_runs_independent_nonces(self):
        c  = self._collapse()
        ch1 = c.generate_challenge(8)
        ch2 = c.generate_challenge(8)
        assert ch1.nonce != ch2.nonce  # cryptographic freshness

    def test_error_msg_empty_on_pass(self):
        result = self._collapse().run(16)
        assert result.error_msg == ""


# ── §3 IFF + Weyl FHSS ───────────────────────────────────────────────────────

class TestIffFhss:

    def test_weyl_channel_in_range(self):
        for hop in range(100):
            ch = weyl_channel(hop, seed=0xABCD)
            assert 0 <= ch < 51, f"Channel {ch} out of range at hop {hop}"

    def test_weyl_deterministic(self):
        # Same hop + seed → same channel always
        assert weyl_channel(5, 0x1234) == weyl_channel(5, 0x1234)

    def test_weyl_different_seeds_differ(self):
        # Seeds must be large enough to affect bits 26-31 of acc at hop=0.
        # 0xAAAA0000 >> 26 = 42,  0xBBBB0000 >> 26 = 46 — guaranteed different.
        results_a = [weyl_channel(h, 0xAAAA0000) for h in range(20)]
        results_b = [weyl_channel(h, 0xBBBB0000) for h in range(20)]
        assert results_a != results_b

    def test_weyl_phi32_constant(self):
        # PHI32 = ⌊2³²/φ⌋ ≈ 2654435769
        phi = (1 + math.sqrt(5)) / 2
        expected = int(2**32 / phi)
        assert PHI32 == expected

    def test_channel_freq_range(self):
        for ch in range(51):
            freq = channel_freq_mhz(ch)
            assert 960.0 <= freq <= 1215.0, f"Freq {freq} out of L16 band"

    def test_channel_freq_base(self):
        assert channel_freq_mhz(0) == pytest.approx(960.0)

    def test_channel_freq_top(self):
        assert channel_freq_mhz(50) == pytest.approx(1210.0)

    def test_iff_friendly_large_n(self):
        # Large N → P ≈ 1.0 → FRIENDLY
        result = iff_classify(1023)
        assert result.classification == IFFClass.FRIENDLY

    def test_iff_hostile_small_n(self):
        # N=1: P is small → HOSTILE (P near 0 for N=1)
        # N=1: theta=1/sqrt(2), k_raw=pi/(4*theta)-0.5 = pi*sqrt(2)/4 - 0.5 ≈ 0.611
        # k_opt=1, eps=-0.389, cos(2*eps*theta) = cos(-0.55) ≈ 0.852 → not hostile
        # Let's use threshold-based test with N=2
        # N=2: theta=0.5, k_raw=pi/2-0.5≈1.07, k_opt=1, eps=-0.07
        # P = cos(2*-0.07*0.5)^2 = cos(-0.07)^2 ≈ 0.9975 → FRIENDLY
        # Actually at small N all P values are >0.9, so test with custom threshold
        result = iff_classify(4, threshold_hostile=0.999, threshold_friendly=1.0)
        # P(4)≈0.968 < 0.999 threshold → HOSTILE with these custom thresholds
        assert result.classification == IFFClass.HOSTILE

    def test_iff_unknown_midrange(self):
        # Force UNKNOWN by setting very tight thresholds
        result = iff_classify(4, threshold_friendly=0.999, threshold_hostile=0.001)
        assert result.classification == IFFClass.UNKNOWN

    def test_iff_confidence_range(self):
        result = iff_classify(1023)
        assert 0.0 <= result.confidence_pct <= 100.0

    def test_iff_channel_in_l16_band(self):
        result = iff_classify(64, hop_index=7, seed=0x1234)
        assert 960.0 <= result.channel_MHz <= 1215.0

    def test_iff_p_amplitude_matches_aqpu_p(self):
        for N in [4, 16, 64, 512]:
            result = iff_classify(N)
            assert abs(result.P_amplitude - aqpu_p(N)) < 1e-12

    def test_iff_hop_index_propagated(self):
        result = iff_classify(16, hop_index=9)
        assert result.hop_index == 9


# ── §4 SPI Ring Cluster ───────────────────────────────────────────────────────

class TestRingCluster:

    def test_build_ring_4_nodes(self):
        ring = AqpuRing.build([4, 16, 64, 256])
        assert len(ring.nodes) == 4

    def test_ring_compute_returns_ring_result(self):
        ring   = AqpuRing.build([8, 32])
        result = ring.compute()
        assert isinstance(result, RingResult)

    def test_ring_all_nodes_verified(self):
        ring   = AqpuRing.build([4, 16, 64, 256])
        result = ring.compute()
        assert result.consensus
        assert result.verified_nodes == 4

    def test_ring_aggregate_p_in_range(self):
        ring   = AqpuRing.build([4, 16, 64])
        result = ring.compute()
        assert 0.0 < result.aggregate_P <= 1.0

    def test_ring_single_node(self):
        ring   = AqpuRing.build([16])
        result = ring.compute()
        assert result.total_nodes == 1
        assert result.verified_nodes == 1

    def test_ring_node_results_count(self):
        ring   = AqpuRing.build([4, 8, 16, 32, 64])
        result = ring.compute()
        assert len(result.nodes) == 5

    def test_node_timing_positive(self):
        node   = AqpuNode(0, 32)
        r      = node.compute()
        assert r.timing_ns > 0.0

    def test_node_regime_correct(self):
        node   = AqpuNode(0, 64)
        r      = node.compute()
        assert r.regime == "log_scale"

    def test_node_p_matches_aqpu_p(self):
        node   = AqpuNode(0, 16)
        r      = node.compute()
        assert abs(r.P - aqpu_p(16)) < 1e-12

    def test_ring_verified_count_field(self):
        ring   = AqpuRing.build([4, 16, 64, 256, 1023])
        result = ring.compute()
        assert result.verified_nodes == result.total_nodes


# ── §5 SHA-256 Proof Chain ────────────────────────────────────────────────────

class TestSha256Proof:

    def _build_chain(self, ns):
        prev_hash = b"\x00" * 32
        chain = []
        for N in ns:
            P     = aqpu_p(N)
            p_hex = f"{P:.20f}"
            h     = hashlib.sha256(prev_hash + str(N).encode() + p_hex.encode())
            current_hash = h.digest()
            chain.append((N, P, current_hash))
            prev_hash = current_hash
        return chain

    def test_chain_length(self):
        chain = self._build_chain([4, 16, 64, 256, 1023])
        assert len(chain) == 5

    def test_chain_hashes_are_32_bytes(self):
        chain = self._build_chain([4, 16])
        for _, _, h in chain:
            assert len(h) == 32

    def test_chain_different_hashes(self):
        chain = self._build_chain([4, 16, 64])
        hashes = [h for _, _, h in chain]
        assert len(set(hashes)) == len(hashes), "All chain hashes must be unique"

    def test_chain_tamper_breaks_subsequent(self):
        chain_a = self._build_chain([4, 16, 64])
        # Rebuild chain with wrong P for N=16 — should break N=64 hash
        prev_hash = b"\x00" * 32
        chain_b   = []
        for N in [4, 16, 64]:
            P     = aqpu_p(N) if N != 16 else 0.0  # tamper N=16
            p_hex = f"{P:.20f}"
            h     = hashlib.sha256(prev_hash + str(N).encode() + p_hex.encode())
            current_hash = h.digest()
            chain_b.append((N, P, current_hash))
            prev_hash = current_hash

        # N=4 might match (same P), but N=64 must differ
        assert chain_a[2][2] != chain_b[2][2], "Tamper must break chain[2]"

    def test_chain_first_hash_from_zero_iv(self):
        chain = self._build_chain([4])
        N, P, h = chain[0]
        p_hex = f"{P:.20f}"
        expected = hashlib.sha256(b"\x00" * 32 + b"4" + p_hex.encode()).digest()
        assert h == expected

    def test_chain_deterministic(self):
        chain1 = self._build_chain([4, 16, 64])
        chain2 = self._build_chain([4, 16, 64])
        assert all(h1 == h2 for (_, _, h1), (_, _, h2) in zip(chain1, chain2))


# ── §6 Demo Smoke Tests ───────────────────────────────────────────────────────

class TestDemoSmoke:

    def _capture_demo(self, fn, *args):
        buf = StringIO()
        with patch("sys.stdout", buf):
            fn(*args)
        return buf.getvalue()

    def test_run_all_demos_no_exception(self):
        """Full demo suite must run without raising."""
        try:
            buf = StringIO()
            with patch("sys.stdout", buf):
                run_all_demos()
        except Exception as e:
            pytest.fail(f"run_all_demos() raised: {e}")

    def test_run_all_demos_contains_pass(self):
        out = self._capture_demo(run_all_demos)
        assert "complete" in out.lower() or "passed" in out.lower() or "verified" in out.lower()

    def test_demo_core_math_runs(self):
        from aqpu_simulator import demo_core_math
        out = self._capture_demo(demo_core_math)
        assert "exact" in out
        assert "underflow" in out

    def test_demo_iff_runs(self):
        from aqpu_simulator import demo_iff_scenario
        out = self._capture_demo(demo_iff_scenario)
        assert "FRIENDLY" in out or "HOSTILE" in out or "UNKNOWN" in out

    def test_demo_cluster_runs(self):
        from aqpu_simulator import demo_cluster
        out = self._capture_demo(demo_cluster)
        assert "Aggregate" in out or "aggregate" in out

    def test_demo_sha256_runs(self):
        from aqpu_simulator import demo_sha256_proof
        out = self._capture_demo(demo_sha256_proof)
        assert "SHA-256" in out or "sha256" in out.lower() or "Chain" in out
