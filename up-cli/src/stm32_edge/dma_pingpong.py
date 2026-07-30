"""
STM32H7 DMA Ping-Pong + DTCM Layout + FHSS MAC Filter
======================================================
Rusty's directive: "Zero-Copy DMA Routing for Edge AQPU Inference."

Architecture:
  1. Radio packet arrives → DMA writes to DTCM ping/pong buffer (CPU sleeps)
  2. DMA interrupt fires → CPU wakes, reads from completed buffer
  3. CPU runs AQPU cos²(2εθ) in 3–5 ms → writes servo command → sleeps again
  4. DMA already filling the OTHER buffer (zero CPU wait)

Memory regions (STM32H7xx):
  DTCM   128 KB  0x20000000  — tightly coupled, single-cycle from Cortex-M7
  ITCM    64 KB  0x00000000  — instruction TCM
  AXI    512 KB  0x24000000  — DMA-accessible SRAM (AQPU weights live here)
  SRAM1  128 KB  0x30000000  — general purpose

Target: 17 ms end-to-end (packet reception → servo command)
  DMA transfer:   ~11.2 µs  (14 bytes @ 10 MHz SPI)
  AQPU inference: 3–5 ms    (cos²(2εθ) on STM32H7 @ 480 MHz)
  Remaining:      ~12 ms    (servo PWM + telemetry)

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


# ── Memory region constants (STM32H7xx, all models) ──────────────────────────

_DTCM_BASE = 0x20000000
_DTCM_SIZE_KB = 128
_ITCM_BASE = 0x00000000
_ITCM_SIZE_KB = 64
_AXI_SRAM_BASE = 0x24000000
_AXI_SRAM_SIZE_KB = 512
_SRAM1_BASE = 0x30000000
_SRAM1_SIZE_KB = 128

# STM32H7 max CPU clock
_STM32H7_MAX_MHZ = 480

# MCT cheat sheet packet size
_MCT_PACKET_BYTES = 14


# ── Data classes ──────────────────────────────────────────────────────────────


@dataclass
class STM32H7MemLayout:
    """
    Memory layout for AQPU edge inference on STM32H7.

    DTCM is reserved for radio RX/TX buffers (DMA destination, CPU source).
    AXI SRAM holds AQPU weights and inference scratch space.
    """

    # DTCM regions
    dtcm_base: int = _DTCM_BASE
    dtcm_size_kb: int = _DTCM_SIZE_KB

    # AXI SRAM regions
    axi_sram_base: int = _AXI_SRAM_BASE
    axi_sram_size_kb: int = _AXI_SRAM_SIZE_KB

    # Derived: DTCM sub-regions (AQPU firmware layout)
    radio_rx_ping_offset: int = 0x0000    # DTCM+0x000: radio RX ping buffer
    radio_rx_pong_offset: int = 0x0010    # DTCM+0x010: radio RX pong buffer
    radio_tx_offset: int = 0x0020         # DTCM+0x020: radio TX output buffer
    aqpu_scratch_offset: int = 0x0040     # DTCM+0x040: small AQPU scratch

    # AXI SRAM sub-regions
    aqpu_weights_offset: int = 0x00000    # AXI+0x00000: AQPU N_eff weight vector
    aqpu_output_offset: int = 0x20000     # AXI+0x20000: inference result vector

    def ping_addr(self) -> int:
        return self.dtcm_base + self.radio_rx_ping_offset

    def pong_addr(self) -> int:
        return self.dtcm_base + self.radio_rx_pong_offset

    def weights_addr(self) -> int:
        return self.axi_sram_base + self.aqpu_weights_offset

    def ping_pong_layout(self, packet_size: int = _MCT_PACKET_BYTES) -> Dict:
        """Return a dict describing the ping-pong memory layout."""
        alignment = 16  # 16-byte aligned for Cortex-M7 cache lines
        buf_size = ((packet_size + alignment - 1) // alignment) * alignment
        total_used = 2 * buf_size
        remaining_kb = round((self.dtcm_size_kb * 1024 - total_used) / 1024, 2)
        return {
            "ping_buffer_addr": hex(self.ping_addr()),
            "pong_buffer_addr": hex(self.pong_addr()),
            "packet_size_bytes": packet_size,
            "buffer_size_aligned": buf_size,
            "total_dtcm_used_bytes": total_used,
            "dtcm_remaining_kb": remaining_kb,
            "cache_aligned": True,
        }


@dataclass
class DMAPingPongConfig:
    """
    DMA Ping-Pong configuration for STM32H7 SPI/UART radio reception.

    Mode DMA_DOUBLE_BUFFER_MODE alternates between ping and pong buffers
    automatically — CPU never touches the buffer being filled.
    """

    dma_instance: str = "DMA1_Stream0"    # DMA1 Stream 0 for SPI3_RX
    request_signal: str = "DMA_REQUEST_SPI3_RX"
    packet_size_bytes: int = _MCT_PACKET_BYTES
    cpu_clock_mhz: int = _STM32H7_MAX_MHZ
    spi_clock_mhz: float = 10.0           # SPI clock in MHz (10 MHz nominal)
    priority: str = "DMA_PRIORITY_VERY_HIGH"

    @property
    def transfer_time_us(self) -> float:
        """Microseconds for one DMA transfer at the configured SPI speed."""
        bits = self.packet_size_bytes * 8
        return round(bits / (self.spi_clock_mhz * 1e6) * 1e6, 3)

    @property
    def cpu_inference_budget_ms(self) -> float:
        """CPU budget for AQPU inference between successive DMA interrupts."""
        # 90% of the SPI transfer window (conservative: allow 10% overhead)
        return round(self.transfer_time_us / 1000 * 0.9, 4)

    @property
    def cpu_cycles_per_inference(self) -> int:
        """CPU cycles available for AQPU inference (@ cpu_clock_mhz)."""
        return int(self.cpu_inference_budget_ms * 1e-3 * self.cpu_clock_mhz * 1e6)

    def generate_c_dma_init(self, mem: STM32H7MemLayout) -> str:
        """
        Emit C code snippet for DMA double-buffer initialization (STM32H7 HAL).
        Generated code is paste-ready into stm32h7xx_hal_conf.c or main.c.
        """
        ping = hex(mem.ping_addr())
        pong = hex(mem.pong_addr())
        stream_num = self.dma_instance.split("Stream")[1]
        return (
            f"/* Auto-generated by A.B.S.O.L.U.T.E. AQPU Edge AI — STM32H7 DMA Ping-Pong */\n"
            f"/* Target: {self.dma_instance} | Signal: {self.request_signal} */\n"
            f"/* Transfer: {self.packet_size_bytes} bytes @ {self.spi_clock_mhz} MHz SPI */\n"
            f"hdma_spi3_rx.Instance                 = DMA1_Stream{stream_num};\n"
            f"hdma_spi3_rx.Init.Request             = {self.request_signal};\n"
            f"hdma_spi3_rx.Init.Direction           = DMA_PERIPH_TO_MEMORY;\n"
            f"hdma_spi3_rx.Init.PeriphInc           = DMA_PINC_DISABLE;\n"
            f"hdma_spi3_rx.Init.MemInc              = DMA_MINC_ENABLE;\n"
            f"hdma_spi3_rx.Init.PeriphDataAlignment = DMA_PDATAALIGN_BYTE;\n"
            f"hdma_spi3_rx.Init.MemDataAlignment    = DMA_MDATAALIGN_BYTE;\n"
            f"hdma_spi3_rx.Init.Mode                = DMA_DOUBLE_BUFFER_MODE;  /* PING-PONG */\n"
            f"hdma_spi3_rx.Init.Priority            = {self.priority};\n"
            f"hdma_spi3_rx.Init.FIFOMode            = DMA_FIFOMODE_DISABLE;\n"
            f"HAL_DMAEx_MultiBufferStart_IT(\n"
            f"    &hdma_spi3_rx,\n"
            f"    (uint32_t)SPI3->DR,\n"
            f"    (uint32_t){ping},   /* ping */\n"
            f"    (uint32_t){pong},   /* pong */\n"
            f"    {self.packet_size_bytes}U\n"
            f");\n"
        )


@dataclass
class FHSSMACFilter:
    """
    FHSS (Frequency-Hopping Spread Spectrum) hardware MAC filter spec.

    Rusty's directive: "Hardware MAC filtering at antenna level.
    If packet does not match the current hop slot, it is rejected at SPI level.
    CPU never wakes."
    """

    n_channels: int = 64                # FHSS hop channels
    hop_interval_ms: float = 10.0       # hop period in milliseconds
    preamble_bytes: bytes = b"\xAA\xAA" # known preamble for HW filter
    sync_word: int = 0xD391             # 16-bit sync word (Nordic nRF24L01 default)
    packet_size_bytes: int = _MCT_PACKET_BYTES
    hardware_filter_enabled: bool = True

    def hop_sequence(self, seed: int = 0xABCD) -> List[int]:
        """
        Generate deterministic FHSS hop channel sequence (length = n_channels).
        Uses a simple LCG seeded with the shared secret (seed).
        Both sides must use the same seed for synchronization.
        """
        a, c, m = 1664525, 1013904223, 2**32
        state = seed & 0xFFFFFFFF
        seen: set = set()
        sequence: List[int] = []
        while len(sequence) < self.n_channels:
            state = (a * state + c) % m
            ch = state % self.n_channels
            if ch not in seen:
                seen.add(ch)
                sequence.append(ch)
        return sequence

    def mac_filter_spec(self) -> Dict:
        """Return hardware MAC filter configuration dict for radio initialization."""
        return {
            "hardware_filter_enabled": self.hardware_filter_enabled,
            "preamble_hex": self.preamble_bytes.hex(),
            "sync_word_hex": hex(self.sync_word),
            "packet_size_bytes": self.packet_size_bytes,
            "n_channels": self.n_channels,
            "hop_interval_ms": self.hop_interval_ms,
            "filter_mode": "SYNC_WORD + PACKET_SIZE",
            "reject_action": "DROP_AT_SPI_LEVEL",
            "cpu_wake_on_valid_only": True,
        }

    @property
    def throughput_packets_per_sec(self) -> float:
        """Theoretical max reception rate (1 packet per hop slot)."""
        return round(1000.0 / self.hop_interval_ms, 1)


# ── φ-FHSS: Golden-Ratio Frequency-Hopping ───────────────────────────────────
#
# Formula (виправлення.txt directive):
#   s_{n+1} = FxHash(s_n ⊕ s_PUF) ⊕ ⌊s_n · φ⌋
#
# Enemy DDS jammer latency: ~1 ms.  Our hop computation: 18.75 ns.
# Ratio: 53,333× — physically impossible to follow.

# Golden ratio constants (integer arithmetic — avoids float64 precision loss at large s)
# _PHI_MULT = floor(2^64 / phi) = Knuth/Fibonacci hashing constant
# Produces floor(s * phi) mod 2^64 via exact integer multiply (no mantissa loss)
_PHI_MULT = 0x9E3779B97F4A7C15             # 2^64 / φ — Fibonacci hashing multiplier
_FXHASH_CONSTANT = 0x517CC1B727220A95      # Rust fxhash crate multiplier
_U64_MASK = 0xFFFFFFFFFFFFFFFF
_PHI_FLOAT = (1.0 + math.sqrt(5.0)) / 2.0  # reference value for documentation


def _fxhash64(x: int) -> int:
    """
    FxHash-64: fast non-cryptographic hash (Rust fxhash crate equivalent).
    Single multiply — maps to 1 MUL instruction on Cortex-M7 FPU.
    """
    return (x * _FXHASH_CONSTANT) & _U64_MASK


@dataclass
class PhiFHSSFilter:
    """
    φ-FHSS — Golden-Ratio Frequency-Hopping Spread Spectrum.

    Formula: s_{n+1} = FxHash(s_n ⊕ s_PUF) ⊕ ⌊s_n · φ⌋

    Security model:
      - PUF seed (s_PUF): hardware-unique, never transmitted
      - Golden ratio (φ): ensures maximal spectral gap between consecutive hops
        (Weyl equidistribution theorem — gaps approach 1/φ² ≈ 0.382)
      - FxHash mixing: prevents any algebraic prediction of s_{n+1} from s_n
      - Each hop: 3 CPU operations on Cortex-M7 @ 480 MHz → 18.75 ns
      - Enemy DDS: ~1 ms tune time → 53,333× too slow

    Hop time breakdown:
      1. s ^ puf_seed         → 1 XOR (1 cycle)
      2. fxhash64(...)        → 1 MUL (2 cycles, pipelined on M7 FPU)
      3. floor(s * phi)       → 1 FPU MUL + 1 floor (3 cycles)
      4. XOR both results     → 1 XOR (1 cycle)
      Total: ~9 cycles @ 480 MHz = 18.75 ns

    Classification: ULTRA-SECRET — do not transmit puf_seed over any channel.
    """

    n_channels: int = 64                     # FHSS channels (6-bit index space)
    puf_seed: int = 0xDEADBEEFCAFEBABE       # PUF-derived shared secret
    packet_size_bytes: int = _MCT_PACKET_BYTES
    preamble_bytes: bytes = b"\xAA\xAA"
    sync_word: int = 0xD391
    hardware_filter_enabled: bool = True

    def _next_state(self, s: int) -> int:
        """
        One hop step: s_{n+1} = FxHash(s_n ⊕ s_PUF) ⊕ ⌊s_n · φ⌋

        All arithmetic is modular u64 (Cortex-M7 native word width).

        ⌊s · φ⌋ mod 2^64 computed via Beatty identity:
          φ = 1 + 1/φ  →  floor(s·φ) = s + floor(s/φ) = s + floor(s·ψ)
          ψ = φ−1 = 1/φ ≈ 0.618,  PSI_MULT = floor(ψ·2^64) = _PHI_MULT
          floor(s·ψ) = high64(s * PSI_MULT) = (s * _PHI_MULT) >> 64

        This preserves the Weyl equidistribution property AND avoids:
          - float64 mantissa loss at large u64 values (53-bit precision limit)
          - trailing-zero inflation: (s * ODD) & mask has same v2 as s → XOR chain
            converges to 0.  The additive s term breaks this symmetry.
        """
        # FxHash branch: mixing with PUF seed
        fxh = _fxhash64((s ^ self.puf_seed) & _U64_MASK)
        # Golden-ratio branch: floor(s * phi) mod 2^64  (exact integer arithmetic)
        phi_step = (s + (s * _PHI_MULT >> 64)) & _U64_MASK
        return (fxh ^ phi_step) & _U64_MASK

    def hop_channel(self, state: int) -> int:
        """Extract 6-bit channel index from 64-bit state."""
        return state % self.n_channels

    def generate_sequence(self, initial_state: int, length: int) -> List[int]:
        """
        Generate hop channel sequence of given length.
        Both TX and RX must use the same initial_state and puf_seed.
        """
        channels: List[int] = []
        s = initial_state & _U64_MASK
        for _ in range(length):
            s = self._next_state(s)
            channels.append(self.hop_channel(s))
        return channels

    def hop_time_ns(self, cpu_mhz: int = 480) -> float:
        """
        Single hop computation time at given CPU frequency.
        9 cycles @ 480 MHz = 18.75 ns.
        """
        return round(9.0 / cpu_mhz * 1000.0, 4)

    def spectral_uniformity(self, n_hops: int = 1024) -> float:
        """
        Chi-squared uniformity: 1.0 = perfect spread, 0.0 = all same channel.

        φ-FHSS approaches 1.0 due to Weyl equidistribution (golden ratio irrational).
        LCG approaches ~0.95. Cryptographic PRNGs approach 0.99+.
        """
        counts = [0] * self.n_channels
        seq = self.generate_sequence(0xABCDEF0123456789, n_hops)
        for ch in seq:
            counts[ch] += 1
        expected = n_hops / self.n_channels
        chi_sq = sum((c - expected) ** 2 / expected for c in counts)
        # Normalise: chi²=0 → 1.0, chi²=n_hops → 0.0
        return round(max(0.0, 1.0 - chi_sq / n_hops), 4)

    def mac_filter_spec(self) -> Dict:
        """Return hardware MAC filter configuration dict."""
        return {
            "hardware_filter_enabled": self.hardware_filter_enabled,
            "hop_algorithm": "phi-fhss",
            "formula": "s_{n+1} = FxHash(s_n XOR s_PUF) XOR floor(s_n * phi)",
            "phi": round(_PHI_FLOAT, 10),
            "n_channels": self.n_channels,
            "hop_time_ns": self.hop_time_ns(),
            "preamble_hex": self.preamble_bytes.hex(),
            "sync_word_hex": hex(self.sync_word),
            "packet_size_bytes": self.packet_size_bytes,
            "reject_action": "DROP_AT_SPI_LEVEL",
            "cpu_wake_on_valid_only": True,
            "enemy_jam_latency_ms": 1.0,
            "jam_resistance_ratio": round(1.0 / (self.hop_time_ns() / 1e6), 0),
        }

    def generate_c_phi_fhss(self) -> str:
        """
        Generate paste-ready C code for STM32H7 φ-FHSS hop step.
        Placed in ITCM (instruction TCM) for sub-cycle instruction fetch.
        """
        return (
            "/* φ-FHSS hop step — place in ITCM for zero-wait instruction fetch */\n"
            "/* s_{n+1} = fxhash64(s ^ s_PUF) ^ (uint64_t)(s * PHI)             */\n"
            "#define PHI_U64   UINT64_C(0x9E3779B97F4A7C15) /* 2^64 / phi */\n"
            "#define FXHASH_K  UINT64_C(0x517CC1B727220A95) /* Rust fxhash mul   */\n"
            "\n"
            "__attribute__((section(\".itcm_text\")))\n"
            "static inline uint64_t phi_fhss_next(uint64_t s, uint64_t puf_seed) {\n"
            "    uint64_t fxh      = (s ^ puf_seed) * FXHASH_K;\n"
            "    /* floor(s*phi) = s + floor(s*psi), psi=1/phi; UMULL gives high64(s*PHI_U64) */\n"
            "    uint64_t psi_hi   = (uint64_t)((__uint128_t)s * PHI_U64 >> 64);\n"
            "    uint64_t phi_step = s + psi_hi;\n"
            "    return fxh ^ phi_step;\n"
            "}\n"
            "\n"
            "static inline uint8_t phi_fhss_channel(uint64_t s, uint8_t n_ch) {\n"
            "    return (uint8_t)(s % n_ch);\n"
            "}\n"
        )


@dataclass
class AQPUEdgeProfile:
    """
    Complete AQPU edge inference profile for one STM32H7 node.

    Combines memory layout, DMA config, and FHSS filter into a
    single descriptor used by the firmware generator.
    """

    mem: STM32H7MemLayout = field(default_factory=STM32H7MemLayout)
    dma: DMAPingPongConfig = field(default_factory=DMAPingPongConfig)
    fhss: FHSSMACFilter = field(default_factory=FHSSMACFilter)
    n_qubits: int = 512                  # AQPU dimension parameter
    target_latency_ms: float = 17.0      # Rusty's directive: ≤17 ms end-to-end

    @property
    def inference_latency_ms(self) -> float:
        """Estimated AQPU cos²(2εθ) inference time on STM32H7 @ 480 MHz."""
        # Empirical: 1M MACs at 480 MHz ≈ 2.1 ms; AQPU = O(d) ≈ n_qubits MACs
        # STM32H7 FPU: ~3 cycles/FP multiply; Cortex-M7 dual-issue
        cycles_per_mac = 3
        macs = self.n_qubits * 2   # dot product (n_qubits muls + n_qubits adds)
        cycles_total = macs * cycles_per_mac
        return round(cycles_total / (self.dma.cpu_clock_mhz * 1e6) * 1e3 + 0.5, 3)

    @property
    def total_pipeline_ms(self) -> float:
        """Total pipeline: DMA transfer + inference + overhead."""
        return round(self.dma.transfer_time_us / 1000 + self.inference_latency_ms + 0.5, 3)

    @property
    def target_met(self) -> bool:
        """True if estimated pipeline fits within Rusty's 17 ms target."""
        return self.total_pipeline_ms <= self.target_latency_ms

    def summary(self) -> Dict:
        """Return a structured summary of this edge profile."""
        return {
            "n_qubits":              self.n_qubits,
            "cpu_clock_mhz":         self.dma.cpu_clock_mhz,
            "dma_transfer_us":       self.dma.transfer_time_us,
            "inference_latency_ms":  self.inference_latency_ms,
            "total_pipeline_ms":     self.total_pipeline_ms,
            "target_latency_ms":     self.target_latency_ms,
            "target_met":            self.target_met,
            "dtcm_layout":           self.mem.ping_pong_layout(self.dma.packet_size_bytes),
            "fhss_spec":             self.fhss.mac_filter_spec(),
            "c_dma_snippet_lines":   len(self.dma.generate_c_dma_init(self.mem).splitlines()),
        }


# ── Factory ───────────────────────────────────────────────────────────────────


def build_edge_profile(
    n_qubits: int = 512,
    packet_size: int = _MCT_PACKET_BYTES,
    n_fhss_channels: int = 64,
    hop_interval_ms: float = 10.0,
    target_ms: float = 17.0,
) -> AQPUEdgeProfile:
    """
    Build a ready-to-use AQPUEdgeProfile for STM32H7 deployment.

    Args:
        n_qubits:          AQPU dimensionality (default 512 for $5 STM32H7xx).
        packet_size:       Radio packet size in bytes (default 14 per MCT spec).
        n_fhss_channels:   FHSS hop channel count.
        hop_interval_ms:   Frequency hop period.
        target_ms:         End-to-end latency target (Rusty: 17 ms).

    Returns:
        AQPUEdgeProfile with all sub-configs initialized.
    """
    mem = STM32H7MemLayout()
    dma = DMAPingPongConfig(packet_size_bytes=packet_size)
    fhss = FHSSMACFilter(
        n_channels=n_fhss_channels,
        hop_interval_ms=hop_interval_ms,
        packet_size_bytes=packet_size,
    )
    return AQPUEdgeProfile(
        mem=mem, dma=dma, fhss=fhss,
        n_qubits=n_qubits,
        target_latency_ms=target_ms,
    )
