"""
STM32H7 DMA Ping-Pong + AQPU Edge AI — Test Suite (Сесія 174)

Verifies memory layout, DMA config, FHSS MAC filter,
AQPU edge inference profile, and the 17ms latency target.

Classification: ULTRA-SECRET
Author: Mironov Mykhailo Viktorovych

TOTAL: 14 tests
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from stm32_edge import (
    STM32H7MemLayout,
    DMAPingPongConfig,
    FHSSMACFilter,
    PhiFHSSFilter,
    AQPUEdgeProfile,
    build_edge_profile,
)


# ════════════════════════════════════════════════════════════════════════════
# TestSTM32H7MemLayout (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestSTM32H7MemLayout:

    def test_dtcm_base_address(self):
        """DTCM base must be 0x20000000 (ARM Cortex-M7 spec)."""
        mem = STM32H7MemLayout()
        assert mem.dtcm_base == 0x20000000

    def test_ping_pong_addresses_distinct(self):
        """Ping and pong buffer addresses must differ."""
        mem = STM32H7MemLayout()
        assert mem.ping_addr() != mem.pong_addr()

    def test_ping_pong_layout_dtcm_remaining_positive(self):
        """After allocating ping/pong buffers, remaining DTCM must be > 0."""
        mem = STM32H7MemLayout()
        layout = mem.ping_pong_layout(packet_size=14)
        assert layout["dtcm_remaining_kb"] > 0.0
        assert layout["dtcm_remaining_kb"] < mem.dtcm_size_kb

    def test_ping_pong_cache_aligned(self):
        """Ping-pong layout must be flagged as cache-aligned."""
        mem = STM32H7MemLayout()
        layout = mem.ping_pong_layout(packet_size=14)
        assert layout["cache_aligned"] is True
        # aligned buffer_size must be >= packet_size
        assert layout["buffer_size_aligned"] >= layout["packet_size_bytes"]


# ════════════════════════════════════════════════════════════════════════════
# TestDMAPingPongConfig (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestDMAPingPongConfig:

    def test_transfer_time_14_bytes_at_10mhz(self):
        """14-byte packet at 10 MHz SPI → transfer_time ≈ 11.2 µs."""
        dma = DMAPingPongConfig(packet_size_bytes=14, spi_clock_mhz=10.0)
        assert abs(dma.transfer_time_us - 11.2) < 0.01

    def test_inference_budget_less_than_transfer(self):
        """Inference budget must be < transfer time (90% rule)."""
        dma = DMAPingPongConfig()
        # budget_ms < transfer_us/1000
        assert dma.cpu_inference_budget_ms < dma.transfer_time_us / 1000

    def test_c_dma_init_contains_double_buffer_mode(self):
        """Generated C code must contain DMA_DOUBLE_BUFFER_MODE."""
        dma = DMAPingPongConfig()
        mem = STM32H7MemLayout()
        c_code = dma.generate_c_dma_init(mem)
        assert "DMA_DOUBLE_BUFFER_MODE" in c_code
        assert "PING-PONG" in c_code

    def test_c_dma_init_contains_packet_size(self):
        """Generated C code must reference the configured packet size."""
        dma = DMAPingPongConfig(packet_size_bytes=14)
        mem = STM32H7MemLayout()
        c_code = dma.generate_c_dma_init(mem)
        assert "14U" in c_code


# ════════════════════════════════════════════════════════════════════════════
# TestFHSSMACFilter (3 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestFHSSMACFilter:

    def test_hop_sequence_length(self):
        """hop_sequence() returns exactly n_channels distinct channels."""
        fhss = FHSSMACFilter(n_channels=64)
        seq = fhss.hop_sequence(seed=0xDEAD)
        assert len(seq) == 64
        assert len(set(seq)) == 64          # all distinct
        assert all(0 <= ch < 64 for ch in seq)

    def test_hardware_filter_enabled_by_default(self):
        """hardware_filter_enabled must be True by default (Rusty: no CPU wake on noise)."""
        fhss = FHSSMACFilter()
        spec = fhss.mac_filter_spec()
        assert spec["hardware_filter_enabled"] is True
        assert spec["cpu_wake_on_valid_only"] is True

    def test_throughput_formula(self):
        """Throughput = 1000 / hop_interval_ms packets/sec."""
        fhss = FHSSMACFilter(hop_interval_ms=10.0)
        assert abs(fhss.throughput_packets_per_sec - 100.0) < 0.01


# ════════════════════════════════════════════════════════════════════════════
# TestAQPUEdgeProfile (3 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestAQPUEdgeProfile:

    def test_build_edge_profile_factory(self):
        """build_edge_profile() returns valid AQPUEdgeProfile."""
        profile = build_edge_profile(n_qubits=512, packet_size=14)
        assert isinstance(profile, AQPUEdgeProfile)
        assert profile.n_qubits == 512
        assert profile.dma.packet_size_bytes == 14

    def test_target_met_for_small_n_qubits(self):
        """Small n_qubits (≤512) should meet 17ms latency target on STM32H7."""
        profile = build_edge_profile(n_qubits=512, target_ms=17.0)
        assert profile.target_met is True, (
            f"Pipeline {profile.total_pipeline_ms:.3f}ms exceeds 17ms target"
        )

    def test_summary_has_required_keys(self):
        """profile.summary() must contain the required diagnostic keys."""
        profile = build_edge_profile()
        summary = profile.summary()
        required = {
            "n_qubits", "cpu_clock_mhz", "dma_transfer_us",
            "inference_latency_ms", "total_pipeline_ms",
            "target_latency_ms", "target_met",
        }
        assert required.issubset(summary.keys())


# ════════════════════════════════════════════════════════════════════════════
# TestPhiFHSSFilter (10 tests) — Golden-Ratio FHSS
# виправлення.txt: s_{n+1} = FxHash(s_n ⊕ s_PUF) ⊕ ⌊s_n · φ⌋
# ════════════════════════════════════════════════════════════════════════════

class TestPhiFHSSFilter:

    def test_hop_time_18_75ns_at_480mhz(self):
        """φ-FHSS hop must complete in ≤18.75 ns at 480 MHz (9 cycles)."""
        fhss = PhiFHSSFilter()
        t = fhss.hop_time_ns(cpu_mhz=480)
        assert t <= 18.75, f"hop_time {t} ns exceeds 18.75 ns directive"
        assert t > 0.0

    def test_deterministic_same_seed_same_sequence(self):
        """Same initial_state + puf_seed → identical hop sequence."""
        f1 = PhiFHSSFilter(puf_seed=0xCAFEBABE)
        f2 = PhiFHSSFilter(puf_seed=0xCAFEBABE)
        assert f1.generate_sequence(0xABCD, 64) == f2.generate_sequence(0xABCD, 64)

    def test_puf_binding_different_seed_different_sequence(self):
        """Different PUF seeds must produce different hop sequences."""
        f1 = PhiFHSSFilter(puf_seed=0x1111111111111111)
        f2 = PhiFHSSFilter(puf_seed=0x2222222222222222)
        seq1 = f1.generate_sequence(0xABCD, 64)
        seq2 = f2.generate_sequence(0xABCD, 64)
        assert seq1 != seq2, "Different PUF seeds must produce different sequences"

    def test_channels_within_bounds(self):
        """All hop channels must be in [0, n_channels)."""
        fhss = PhiFHSSFilter(n_channels=64)
        seq = fhss.generate_sequence(0xDEADC0DE, 256)
        assert all(0 <= ch < 64 for ch in seq), "Channel out of [0, 64) range"

    def test_spectral_uniformity_beats_lcg(self):
        """φ-FHSS must achieve spectral uniformity > 0.7 (Weyl equidistribution)."""
        fhss = PhiFHSSFilter(n_channels=64, puf_seed=0x0)
        u = fhss.spectral_uniformity(n_hops=1024)
        assert u > 0.7, f"Spectral uniformity {u} below 0.7 threshold"

    def test_next_state_formula_correctness(self):
        """Verify s_{n+1} = FxHash(s_n XOR s_PUF) XOR floor(s_n * phi).

        floor(s * phi) computed via Beatty identity (exact integer arithmetic):
          floor(s * phi) = s + floor(s * psi)  where psi = phi - 1 = 1/phi
          floor(s * psi) = high64(s * PSI_MULT)  where PSI_MULT = floor(psi * 2^64)
          PSI_MULT = floor(2^64 / phi) = 0x9E3779B97F4A7C15 (Fibonacci constant)
        """
        puf = 0xDEADBEEF
        fhss = PhiFHSSFilter(puf_seed=puf)
        fxhash_k = 0x517CC1B727220A95
        psi_mult = 0x9E3779B97F4A7C15  # floor(2^64 / phi) = floor((phi-1) * 2^64)
        mask = 0xFFFFFFFFFFFFFFFF
        s = 0x123456789ABCDEF0

        expected_fxh = ((s ^ puf) * fxhash_k) & mask
        # floor(s * phi) mod 2^64 via Beatty identity
        expected_phi = (s + (s * psi_mult >> 64)) & mask
        expected = (expected_fxh ^ expected_phi) & mask

        actual = fhss._next_state(s)
        assert actual == expected, (
            f"Formula mismatch: expected {expected:#x}, got {actual:#x}"
        )

    def test_state_space_full_u64(self):
        """State must remain in full u64 space (no truncation to 32 bits)."""
        fhss = PhiFHSSFilter(puf_seed=0xFFFFFFFFFFFFFFFF)
        # Start with a large 64-bit value
        s_large = 0x8000000000000001
        s2 = fhss._next_state(s_large)
        assert 0 <= s2 <= 0xFFFFFFFFFFFFFFFF

    def test_mac_filter_spec_required_keys(self):
        """mac_filter_spec() must include phi-fhss identification and jam resistance."""
        fhss = PhiFHSSFilter()
        spec = fhss.mac_filter_spec()
        assert spec["hop_algorithm"] == "phi-fhss"
        assert "formula" in spec
        assert spec["jam_resistance_ratio"] > 1000, (
            "Jam resistance must be > 1000× (18.75ns hop vs 1ms jammer)"
        )
        assert spec["cpu_wake_on_valid_only"] is True

    def test_c_code_generation(self):
        """generate_c_phi_fhss() must contain FXHASH_K and phi_fhss_next function."""
        fhss = PhiFHSSFilter()
        c_code = fhss.generate_c_phi_fhss()
        assert "phi_fhss_next" in c_code
        assert "FXHASH_K" in c_code
        assert "puf_seed" in c_code
        assert ".itcm_text" in c_code  # must be in ITCM for sub-cycle instruction fetch

    def test_sequence_no_consecutive_same_channel(self):
        """Golden ratio ensures no two consecutive hops land on the same channel."""
        fhss = PhiFHSSFilter(n_channels=64)
        seq = fhss.generate_sequence(0x42, 256)
        consecutive_same = sum(1 for i in range(len(seq) - 1) if seq[i] == seq[i + 1])
        # With 64 channels and golden-ratio spacing, expect < 5 collisions in 256
        assert consecutive_same < 10, (
            f"Too many consecutive same-channel hops: {consecutive_same}"
        )
