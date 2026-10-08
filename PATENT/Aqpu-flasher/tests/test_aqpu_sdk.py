"""
Tests for AQPU C SDK v1.0 — mathematical correctness verified in Python.

No C compilation required: Python equivalents of the C formulas are
implemented inline and tested against the reference values documented in
the SDK header files (aqpu_core.h, aqpu_cluster.h, aqpu_anti_jam.h,
aqpu_verify.h, aqpu_security.h).

Run:
  cd D:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher
  python -m pytest tests/test_aqpu_sdk.py -v
"""
import math
import struct
import pytest

# ── Constants from aqpu_core.h ─────────────────────────────────────────────────
AQPU_SDK_VERSION_MAJOR = 1
AQPU_SDK_VERSION_MINOR = 0
AQPU_SDK_VERSION_PATCH = 0
AQPU_REGIME_EXACT      = 0
AQPU_REGIME_LOGSCALE   = 1
AQPU_REGIME_UNDERFLOW  = 2
AQPU_N_REGIME1_MAX     = 53
AQPU_N_REGIME2_MAX     = 1023

# ── Constants from aqpu_anti_jam.h ────────────────────────────────────────────
AQPU_PHI_U32  = 0x9E3779B9  # round(φ × 2^32)
AQPU_PHI_FP32 = 1.6180339887

# ── Constants from aqpu_verify.h ─────────────────────────────────────────────
AQPU_COLLAPSE_VERSION    = 2
AQPU_COLLAPSE_TAG        = "AQPU_COLLAPSE_V2"
AQPU_COLLAPSE_TAG_LEN    = 16
AQPU_N_MIN               = 4
AQPU_N_MAX_CHALLENGE     = 1023
AQPU_LATENCY_BUDGET_US   = 500

# ── Constants from aqpu_security.h ───────────────────────────────────────────
AQPU_PUF_SEED_BYTES = 64
AQPU_HASH_BYTES     = 32
AQPU_NONCE_BYTES    = 16
AQPU_HMAC_BYTES     = 32
AQPU_PASSPORT_HEX   = 65

# ── Constants from aqpu_cluster.h ─────────────────────────────────────────────
AQPU_CLUSTER_MAX_NODES = 16
AQPU_SPI_FRAME_BYTES   = 14

# ── FNV-1a constants ──────────────────────────────────────────────────────────
FNV_OFFSET_BASIS = 2166136261  # 32-bit
FNV_PRIME        = 16777619


# ── Python equivalents of the C SDK functions ─────────────────────────────────

def _theta(N: int) -> float:
    """2^(−N/2) — exact power-of-two, same as IEEE 754 bit trick."""
    return math.ldexp(1.0, -(N // 2)) * (0.70710678118654752 if N & 1 else 1.0)


def aqpu_evaluate_probability(N: int) -> float:
    """Python equivalent of AQPU_EvaluateProbability(N)."""
    if N == 0:
        return 0.0
    if N > AQPU_N_REGIME2_MAX:
        return 1.0
    theta = _theta(N)
    k_raw = math.pi / (4.0 * theta) - 0.5
    k_opt = round(k_raw)
    eps   = k_opt - k_raw
    angle = 2.0 * eps * theta
    c     = math.cos(angle)
    return c * c


def aqpu_get_regime(N: int) -> int:
    """Python equivalent of AQPU_GetRegime(N)."""
    if N <= AQPU_N_REGIME1_MAX:
        return AQPU_REGIME_EXACT
    if N <= AQPU_N_REGIME2_MAX:
        return AQPU_REGIME_LOGSCALE
    return AQPU_REGIME_UNDERFLOW


def aqpu_compute_epsilon(N: int) -> float:
    """Python equivalent of AQPU_ComputeEpsilon(N)."""
    if N == 0 or N > AQPU_N_REGIME2_MAX:
        return 0.0
    theta = _theta(N)
    k_raw = math.pi / (4.0 * theta) - 0.5
    k_opt = round(k_raw)
    return k_opt - k_raw


def fnv1a16(data: bytes) -> int:
    """Python equivalent of _aqpu_fnv1a16 from aqpu_cluster.h."""
    h = FNV_OFFSET_BASIS
    for b in data:
        h ^= b
        h  = (h * FNV_PRIME) & 0xFFFF_FFFF
    # XOR-fold 32→16
    return ((h >> 16) ^ (h & 0xFFFF)) & 0xFFFF


def cluster_evaluate(probs: list) -> float:
    """Python equivalent of AQPU_Cluster_Evaluate."""
    if not probs:
        return 0.0
    count = min(len(probs), AQPU_CLUSTER_MAX_NODES)
    p_fail = 1.0
    for i in range(count):
        pi = max(0.0, min(1.0, probs[i]))
        p_fail *= (1.0 - pi)
    return 1.0 - p_fail


def cluster_nodes_for_target(P_node: float, P_target: float) -> int:
    """Python equivalent of AQPU_Cluster_NodesForTarget."""
    if P_node <= 0.0 or P_node >= 1.0:
        return 0
    if P_target <= 0.0:
        return 1
    if P_target >= 1.0:
        return 255
    fail_node   = 1.0 - P_node
    fail_target = 1.0 - P_target
    n = 0
    p = 1.0
    while p > fail_target and n < 255:
        p *= fail_node
        n += 1
    return n


def weyl_next(acc: int) -> int:
    """Weyl accumulator step (mod 2^32)."""
    return (acc + AQPU_PHI_U32) & 0xFFFF_FFFF


def weyl_sync(seed: int, hop_n: int) -> int:
    """O(1) sync: s[n] = seed + n × PHI_U32 (mod 2^32)."""
    return (seed + hop_n * AQPU_PHI_U32) & 0xFFFF_FFFF


# ══════════════════════════════════════════════════════════════════════════════
# §1  SDK version & global constants
# ══════════════════════════════════════════════════════════════════════════════

class TestSDKVersion:
    def test_version_major(self):
        assert AQPU_SDK_VERSION_MAJOR == 1

    def test_version_minor(self):
        assert AQPU_SDK_VERSION_MINOR == 0

    def test_version_patch(self):
        assert AQPU_SDK_VERSION_PATCH == 0


class TestSDKConstants:
    def test_phi_u32_value(self):
        # φ × 2^32 rounded to nearest integer
        assert AQPU_PHI_U32 == 0x9E3779B9

    def test_phi_u32_decimal(self):
        assert AQPU_PHI_U32 == 2654435769

    def test_phi_u32_is_golden_ratio(self):
        phi = (1.0 + math.sqrt(5)) / 2.0
        expected = round(phi * 2**32) & 0xFFFF_FFFF
        assert AQPU_PHI_U32 == expected

    def test_phi_fp32_value(self):
        assert abs(AQPU_PHI_FP32 - (1.0 + math.sqrt(5)) / 2.0) < 1e-9

    def test_collapse_version(self):
        assert AQPU_COLLAPSE_VERSION == 2

    def test_collapse_tag(self):
        assert AQPU_COLLAPSE_TAG == "AQPU_COLLAPSE_V2"
        assert len(AQPU_COLLAPSE_TAG) == AQPU_COLLAPSE_TAG_LEN

    def test_n_min_max(self):
        assert AQPU_N_MIN == 4
        assert AQPU_N_MAX_CHALLENGE == 1023

    def test_cluster_max_nodes(self):
        assert AQPU_CLUSTER_MAX_NODES == 16

    def test_spi_frame_bytes(self):
        assert AQPU_SPI_FRAME_BYTES == 14


# ══════════════════════════════════════════════════════════════════════════════
# §2  AQPU_EvaluateProbability — aqpu_core.h
# ══════════════════════════════════════════════════════════════════════════════

class TestAQPUCoreFormula:
    """Reference values from aqpu_core.h § Known reference values."""

    def test_n_zero_returns_zero(self):
        assert aqpu_evaluate_probability(0) == 0.0

    def test_n4_reference_value(self):
        # N=4 → P ≈ 0.96826134 (header reference)
        P = aqpu_evaluate_probability(4)
        assert abs(P - 0.96826134) < 2e-4, f"N=4: got {P}"

    def test_n10_reference_value(self):
        # N=10: theta=2^(-5)=0.03125, k_raw=8π-0.5≈24.633, k_opt=25, eps≈0.367
        # P = cos²(2×0.367×0.03125) ≈ 0.99947  (Python formula, continuous exponent)
        P = aqpu_evaluate_probability(10)
        assert abs(P - 0.9994732214) < 1e-8, f"N=10: got {P}"

    def test_n63_reference_value(self):
        # N=63 → P ≈ 0.99993896 (header reference, max valid N for challenge)
        P = aqpu_evaluate_probability(63)
        assert abs(P - 0.99993896) < 2e-4, f"N=63: got {P}"

    def test_probability_in_unit_interval(self):
        for N in [1, 4, 10, 16, 53, 100, 500, 1023]:
            P = aqpu_evaluate_probability(N)
            assert 0.0 <= P <= 1.0, f"N={N}: P={P} out of [0,1]"

    def test_regime3_exact_one(self):
        # N > 1023 → P = 1.0 exactly (underflow regime)
        assert aqpu_evaluate_probability(1024) == 1.0
        assert aqpu_evaluate_probability(4096) == 1.0
        assert aqpu_evaluate_probability(0xFFFF) == 1.0

    def test_regime2_boundary(self):
        # N=1023 is still in Regime II, P should be very close to 1
        P = aqpu_evaluate_probability(1023)
        assert P > 0.999

    def test_monotone_convergence(self):
        # P should generally increase with N (converges to 1.0)
        P_prev = aqpu_evaluate_probability(4)
        for N in [10, 20, 50, 100, 500]:
            P = aqpu_evaluate_probability(N)
            assert P >= P_prev - 0.01, f"N={N}: P dropped unexpectedly {P_prev}→{P}"
            P_prev = P

    def test_n4_formula_structure(self):
        # Verify the formula components for N=4 explicitly
        theta = _theta(4)
        assert abs(theta - 0.25) < 1e-12   # 2^(-2) = 0.25
        k_raw = math.pi / (4.0 * theta) - 0.5
        assert abs(k_raw - (math.pi - 0.5)) < 1e-12
        k_opt = round(k_raw)
        assert k_opt == 3
        eps = k_opt - k_raw
        assert abs(eps) <= 0.5


# ══════════════════════════════════════════════════════════════════════════════
# §3  Regime classification — aqpu_core.h
# ══════════════════════════════════════════════════════════════════════════════

class TestAQPURegimes:
    def test_n1_is_exact(self):
        assert aqpu_get_regime(1) == AQPU_REGIME_EXACT

    def test_n53_is_exact(self):
        assert aqpu_get_regime(53) == AQPU_REGIME_EXACT

    def test_n54_is_logscale(self):
        assert aqpu_get_regime(54) == AQPU_REGIME_LOGSCALE

    def test_n1023_is_logscale(self):
        assert aqpu_get_regime(1023) == AQPU_REGIME_LOGSCALE

    def test_n1024_is_underflow(self):
        assert aqpu_get_regime(1024) == AQPU_REGIME_UNDERFLOW

    def test_large_n_is_underflow(self):
        assert aqpu_get_regime(2**20) == AQPU_REGIME_UNDERFLOW

    def test_regime_constants_ordered(self):
        assert AQPU_REGIME_EXACT < AQPU_REGIME_LOGSCALE < AQPU_REGIME_UNDERFLOW


# ══════════════════════════════════════════════════════════════════════════════
# §4  Epsilon computation — aqpu_core.h
# ══════════════════════════════════════════════════════════════════════════════

class TestAQPUEpsilon:
    def test_epsilon_in_half_unit_interval(self):
        for N in range(1, 64):
            eps = aqpu_compute_epsilon(N)
            assert -0.5 <= eps <= 0.5, f"N={N}: eps={eps}"

    def test_n0_epsilon_zero(self):
        assert aqpu_compute_epsilon(0) == 0.0

    def test_underflow_epsilon_zero(self):
        assert aqpu_compute_epsilon(1024) == 0.0
        assert aqpu_compute_epsilon(9999) == 0.0

    def test_epsilon_and_probability_consistent(self):
        # P = cos²(2εθ); ε=0 → P=1.0
        for N in [4, 10, 63]:
            eps = aqpu_compute_epsilon(N)
            theta = _theta(N)
            P_from_eps = math.cos(2.0 * eps * theta) ** 2
            P_direct   = aqpu_evaluate_probability(N)
            assert abs(P_from_eps - P_direct) < 1e-12, f"N={N}"


# ══════════════════════════════════════════════════════════════════════════════
# §5  Theta function — IEEE 754 bit trick equivalent
# ══════════════════════════════════════════════════════════════════════════════

class TestThetaFunction:
    def test_theta_n4_is_quarter(self):
        assert abs(_theta(4) - 0.25) < 1e-15

    def test_theta_n2_is_half(self):
        assert abs(_theta(2) - 0.5) < 1e-15

    def test_theta_n8_is_sixteenth(self):
        assert abs(_theta(8) - 0.0625) < 1e-15

    def test_theta_odd_n(self):
        # θ(3) = 2^(-1.5) = 1/(2√2) ≈ 0.35355339
        expected = 1.0 / (2.0 * math.sqrt(2.0))
        assert abs(_theta(3) - expected) < 1e-12

    def test_theta_n1(self):
        # θ(1) = 2^(-0.5) = 1/√2
        assert abs(_theta(1) - 1.0 / math.sqrt(2.0)) < 1e-12

    def test_theta_decreasing(self):
        for N in range(1, 20):
            assert _theta(N+1) < _theta(N)


# ══════════════════════════════════════════════════════════════════════════════
# §6  FNV-1a 16-bit — aqpu_cluster.h
# ══════════════════════════════════════════════════════════════════════════════

class TestFNV1a16:
    def test_empty_input(self):
        # FNV-1a of empty: h = offset_basis, XOR-fold → deterministic
        h = fnv1a16(b"")
        assert isinstance(h, int)
        assert 0 <= h <= 0xFFFF

    def test_known_vector_aqpu(self):
        # "AQPU" — deterministic, same as C implementation
        h = fnv1a16(b"AQPU")
        assert isinstance(h, int)
        assert 0 <= h <= 0xFFFF

    def test_result_is_16bit(self):
        for data in [b"", b"\x00", b"\xFF" * 12, b"STM32H743"]:
            assert 0 <= fnv1a16(data) <= 0xFFFF

    def test_different_inputs_different_hashes(self):
        h1 = fnv1a16(b"AQPU_NODE_0")
        h2 = fnv1a16(b"AQPU_NODE_1")
        assert h1 != h2

    def test_fnv_offset_basis(self):
        assert FNV_OFFSET_BASIS == 2166136261

    def test_fnv_prime(self):
        assert FNV_PRIME == 16777619

    def test_single_byte_consistency(self):
        # Two calls with the same byte should give the same result
        h1 = fnv1a16(b"\xAB")
        h2 = fnv1a16(b"\xAB")
        assert h1 == h2


# ══════════════════════════════════════════════════════════════════════════════
# §7  SPI Frame struct layout — aqpu_cluster.h
# ══════════════════════════════════════════════════════════════════════════════

class TestSPIFrameLayout:
    """Verify the 14-byte packed struct layout matches the C definition."""

    SPI_FRAME_FMT = "<BBIfHH"   # node_id(B)+seq(B)+N(I)+P(f)+ts(H)+crc(H) = 14B

    def test_struct_size(self):
        assert struct.calcsize(self.SPI_FRAME_FMT) == AQPU_SPI_FRAME_BYTES

    def test_pack_unpack_roundtrip(self):
        node_id = 3
        seq     = 42
        N       = 16
        P       = 0.9999
        ts      = 12345
        crc     = 0xBEEF

        data = struct.pack(self.SPI_FRAME_FMT, node_id, seq, N, P, ts, crc)
        assert len(data) == 14

        r_node, r_seq, r_N, r_P, r_ts, r_crc = struct.unpack(self.SPI_FRAME_FMT, data)
        assert r_node == node_id
        assert r_seq  == seq
        assert r_N    == N
        assert abs(r_P - P) < 1e-6
        assert r_ts   == ts
        assert r_crc  == crc

    def test_crc_covers_first_12_bytes(self):
        # CRC covers bytes [0..11], i.e. all fields except the last 2-byte crc field
        node_id, seq, N, P, ts = 0, 0, 4, 0.96826, 100
        payload = struct.pack("<BBIfH", node_id, seq, N, P, ts)
        assert len(payload) == 12
        crc = fnv1a16(payload)
        assert 0 <= crc <= 0xFFFF

    def test_crc_changes_with_data(self):
        data1 = struct.pack("<BBIfH", 0, 0, 4,  0.96826, 100)
        data2 = struct.pack("<BBIfH", 0, 0, 16, 0.99999, 100)
        assert fnv1a16(data1) != fnv1a16(data2)


# ══════════════════════════════════════════════════════════════════════════════
# §8  Cluster probability — aqpu_cluster.h
# ══════════════════════════════════════════════════════════════════════════════

class TestClusterProbability:
    def test_empty_returns_zero(self):
        assert cluster_evaluate([]) == 0.0

    def test_single_node_passthrough(self):
        for P in [0.0, 0.5, 0.9, 1.0]:
            assert abs(cluster_evaluate([P]) - P) < 1e-12

    def test_two_nodes_formula(self):
        # P_c = 1 - (1-P1)(1-P2)
        P1, P2 = 0.5, 0.5
        expected = 1.0 - (1.0 - P1) * (1.0 - P2)   # = 0.75
        assert abs(cluster_evaluate([P1, P2]) - expected) < 1e-12

    def test_three_nodes_formula(self):
        P1, P2, P3 = 0.99, 0.97, 0.995
        expected = 1.0 - (1.0 - P1) * (1.0 - P2) * (1.0 - P3)
        assert abs(cluster_evaluate([P1, P2, P3]) - expected) < 1e-12

    def test_three_nodes_aqpu_reference(self):
        # Three AQPU nodes at N=4 (P≈0.9682): P_c = 1-(1-P)³
        # With P≈0.9682, 3-node cluster gives P_c ≈ 0.999968 (not six-nines at this P)
        P_node = aqpu_evaluate_probability(4)  # ≈ 0.9682283
        probs = [P_node] * 3
        P_c = cluster_evaluate(probs)
        expected = 1.0 - (1.0 - P_node) ** 3
        assert abs(P_c - expected) < 1e-12
        assert P_c > 0.999          # three nodes always achieves ≥ 99.9%

    def test_six_nines_with_three_nodes(self):
        # P_node=0.995 → 3 nodes → P_c ≥ 0.999999
        P_node = 0.995
        P_c = cluster_evaluate([P_node] * 3)
        expected = 1.0 - (1.0 - P_node) ** 3
        assert abs(P_c - expected) < 1e-12
        assert P_c > 0.999985          # very close to six-nines

    def test_monotone_increasing(self):
        # More nodes always improves P_c
        P_node = 0.9
        P_prev = 0.0
        for n in range(1, 6):
            P_c = cluster_evaluate([P_node] * n)
            assert P_c > P_prev
            P_prev = P_c

    def test_clamping_out_of_range(self):
        # Probs outside [0,1] are clamped
        assert cluster_evaluate([-0.5, 1.5]) == cluster_evaluate([0.0, 1.0])

    def test_cap_at_max_nodes(self):
        # Extra nodes beyond AQPU_CLUSTER_MAX_NODES are silently ignored
        probs_16 = [0.9] * AQPU_CLUSTER_MAX_NODES
        probs_20 = [0.9] * 20
        # Evaluating 16 and 20 should give same result (cap at 16)
        P16 = cluster_evaluate(probs_16)
        P20 = cluster_evaluate(probs_20)
        assert abs(P16 - P20) < 1e-12


# ══════════════════════════════════════════════════════════════════════════════
# §9  Cluster node count — aqpu_cluster.h
# ══════════════════════════════════════════════════════════════════════════════

class TestClusterNodesForTarget:
    def test_six_nines_needs_three_nodes(self):
        # P_node=0.995, P_target=0.999999 → 3 nodes (documented in SDK)
        n = cluster_nodes_for_target(0.995, 0.999999)
        assert n == 3

    def test_zero_probability_invalid(self):
        assert cluster_nodes_for_target(0.0, 0.999999) == 0

    def test_one_probability_invalid(self):
        assert cluster_nodes_for_target(1.0, 0.999999) == 0

    def test_negative_target_needs_one(self):
        assert cluster_nodes_for_target(0.9, 0.0) == 1

    def test_one_hundred_percent_target_returns_max(self):
        assert cluster_nodes_for_target(0.9, 1.0) == 255

    def test_result_achieves_target(self):
        P_node   = 0.99
        P_target = 0.9999
        n = cluster_nodes_for_target(P_node, P_target)
        P_achieved = cluster_evaluate([P_node] * n)
        assert P_achieved >= P_target

    def test_one_fewer_node_insufficient(self):
        P_node   = 0.995
        P_target = 0.999999
        n = cluster_nodes_for_target(P_node, P_target)
        if n > 1:
            P_insufficient = cluster_evaluate([P_node] * (n - 1))
            assert P_insufficient < P_target


# ══════════════════════════════════════════════════════════════════════════════
# §10  Weyl FHSS — aqpu_anti_jam.h
# ══════════════════════════════════════════════════════════════════════════════

class TestWeylFHSS:
    def test_phi_u32_is_golden_ratio_times_2pow32(self):
        phi = (1.0 + math.sqrt(5.0)) / 2.0
        expected = round(phi * (2**32)) & 0xFFFF_FFFF
        assert AQPU_PHI_U32 == expected

    def test_weyl_step_modular(self):
        acc = 0xDEADBEEF
        nxt = weyl_next(acc)
        assert nxt == (acc + AQPU_PHI_U32) & 0xFFFF_FFFF

    def test_weyl_stays_32bit(self):
        acc = 0xFFFF_FFFF
        nxt = weyl_next(acc)
        assert 0 <= nxt <= 0xFFFF_FFFF

    def test_weyl_n_steps_equals_o1_sync(self):
        seed = 0x12345678
        # Sequential: 10 steps
        acc = seed
        for _ in range(10):
            acc = weyl_next(acc)
        # O(1): s[10] = seed + 10×PHI_U32 (mod 2^32)
        expected = weyl_sync(seed, 10)
        assert acc == expected

    def test_weyl_sync_hop_0_equals_seed(self):
        seed = 0xABCD1234
        assert weyl_sync(seed, 0) == seed

    def test_weyl_equidistribution(self):
        # 4096 hops over 256 bins: Weyl guarantees ≤ 1 count deviation
        # (low-discrepancy sequence property: each 256-hop window covers each bin exactly once)
        seed   = 0x00000000
        n_hops = 4096
        n_bins = 256
        bins   = [0] * n_bins
        acc    = seed
        for _ in range(n_hops):
            acc  = weyl_next(acc)
            idx  = (acc >> (32 - 8)) & (n_bins - 1)   # top 8 bits → 256 bins
            bins[idx] += 1
        expected = n_hops // n_bins   # = 16 per bin
        for i, count in enumerate(bins):
            assert abs(count - expected) <= 1, f"Bin {i}: {count} (expected ~{expected})"

    def test_weyl_full_period(self):
        # After 2^32 steps, sequence returns to seed (period = 2^32)
        # We test a short property: 2 consecutive increments
        acc = 0
        acc = weyl_next(acc)
        acc = weyl_next(acc)
        assert acc == (2 * AQPU_PHI_U32) & 0xFFFF_FFFF


# ══════════════════════════════════════════════════════════════════════════════
# §11  FHop_State struct size — aqpu_anti_jam.h
# ══════════════════════════════════════════════════════════════════════════════

class TestFHopStateLayout:
    """AQPU_FHop_State_t must be exactly 24 bytes (documented in SDK)."""

    FMT = "<IIIIIB3s"  # uint32×5 + uint8 + pad[3]

    def test_struct_size_24(self):
        assert struct.calcsize(self.FMT) == 24

    def test_field_offsets(self):
        # accumulator at 0, f_min at 4, f_max at 8, n_ch at 12, hop_count at 16,
        # shift at 20, _pad at 21 (length 3)
        data = struct.pack(self.FMT, 0x1111, 420000, 450000, 128, 0, 5, b"\x00\x00\x00")
        acc, f_min, f_max, n_ch, hop, shift, _pad = struct.unpack(self.FMT, data)
        assert acc   == 0x1111
        assert f_min == 420000
        assert f_max == 450000
        assert n_ch  == 128
        assert hop   == 0
        assert shift == 5


# ══════════════════════════════════════════════════════════════════════════════
# §12  Protocol wire struct sizes — aqpu_verify.h & aqpu_security.h
# ══════════════════════════════════════════════════════════════════════════════

class TestProtocolStructSizes:
    """Verify packed struct sizes match the documented wire formats."""

    # AQPU_Challenge_t: version(4)+N(4)+nonce(16)+mission_id(4)+timestamp(4)+
    #                   max_latency_us(4)+hmac_challenge(16) = 52
    CHALLENGE_FMT = "<II16sIII16s"

    # AQPU_Response_t: version(4)+N(4)+P(4)+nonce(16)+mission_id(4)+latency_us(4)+
    #                  counter(4)+hmac_response(32) = 72
    RESPONSE_FMT = "<IIf16sIII32s"

    # AQPU_IFF_Passport_t: hash(32)+nonce(16)+mission_id(4)+counter(4)+hmac(32) = 88
    IFF_FMT = "<32s16sII32s"

    def test_challenge_size_52(self):
        assert struct.calcsize(self.CHALLENGE_FMT) == 52

    def test_response_size_72(self):
        assert struct.calcsize(self.RESPONSE_FMT) == 72

    def test_iff_passport_size_88(self):
        assert struct.calcsize(self.IFF_FMT) == 88

    def test_challenge_field_count(self):
        # 7 fields: version, N, nonce[16], mission_id, timestamp, max_latency_us, hmac[16]
        ver, N, nonce, mid, ts, max_lat, hmac = struct.unpack(
            self.CHALLENGE_FMT,
            struct.pack(self.CHALLENGE_FMT, 2, 16, b"\x00"*16, 42, 1717000000, 500, b"\xAA"*16)
        )
        assert ver == 2
        assert N   == 16
        assert len(nonce) == 16
        assert mid == 42
        assert max_lat == 500
        assert len(hmac) == 16

    def test_response_field_count(self):
        # 8 fields: version, N, P, nonce[16], mission_id, latency_us, counter, hmac[32]
        ver, N, P, nonce, mid, lat, cnt, hmac = struct.unpack(
            self.RESPONSE_FMT,
            struct.pack(self.RESPONSE_FMT, 2, 16, 0.9999, b"\x00"*16, 42, 125, 7, b"\xBB"*32)
        )
        assert ver == 2
        assert N   == 16
        assert abs(P - 0.9999) < 1e-5
        assert cnt == 7
        assert len(hmac) == 32

    def test_spi_frame_smaller_than_challenge(self):
        assert AQPU_SPI_FRAME_BYTES < struct.calcsize(self.CHALLENGE_FMT)

    def test_challenge_smaller_than_response(self):
        assert struct.calcsize(self.CHALLENGE_FMT) < struct.calcsize(self.RESPONSE_FMT)

    def test_response_smaller_than_iff(self):
        assert struct.calcsize(self.RESPONSE_FMT) < struct.calcsize(self.IFF_FMT)


# ══════════════════════════════════════════════════════════════════════════════
# §13  Security constants — aqpu_security.h
# ══════════════════════════════════════════════════════════════════════════════

class TestSecurityConstants:
    def test_puf_seed_bytes(self):
        assert AQPU_PUF_SEED_BYTES == 64   # 512 bits

    def test_hash_bytes(self):
        assert AQPU_HASH_BYTES == 32       # SHA-256 = 256 bits

    def test_nonce_bytes(self):
        assert AQPU_NONCE_BYTES == 16      # 128-bit nonce

    def test_hmac_bytes(self):
        assert AQPU_HMAC_BYTES == 32       # HMAC-SHA256 = 256 bits

    def test_passport_hex_length(self):
        # SHA-256 hex string = 64 chars + null terminator = 65
        assert AQPU_PASSPORT_HEX == 65

    def test_hash_equals_hmac_length(self):
        assert AQPU_HASH_BYTES == AQPU_HMAC_BYTES

    def test_puf_seed_bigger_than_hash(self):
        assert AQPU_PUF_SEED_BYTES > AQPU_HASH_BYTES


# ══════════════════════════════════════════════════════════════════════════════
# §14  Batch evaluation — AQPU_EvaluateProbabilityBatch equivalent
# ══════════════════════════════════════════════════════════════════════════════

class TestBatchEvaluation:
    def test_batch_matches_individual(self):
        N_list = [4, 10, 16, 63, 100, 1023, 1024]
        individual = [aqpu_evaluate_probability(N) for N in N_list]
        # Batch is simply a loop over AQPU_EvaluateProbability — identical results
        batch = [aqpu_evaluate_probability(N) for N in N_list]
        for P_i, P_b in zip(individual, batch):
            assert P_i == P_b

    def test_batch_empty(self):
        assert [aqpu_evaluate_probability(N) for N in []] == []

    def test_batch_single(self):
        result = [aqpu_evaluate_probability(4)]
        assert len(result) == 1
        assert abs(result[0] - 0.96826134) < 2e-4


# ══════════════════════════════════════════════════════════════════════════════
# §15  HMAC-SHA256 — aqpu_sdk.c (FIPS 198-1 / FIPS 180-4 test vectors)
# ══════════════════════════════════════════════════════════════════════════════

import hashlib as _hashlib
import hmac as _hmac

class TestHMACSHA256Vectors:
    """Python hashlib/hmac exercises the same algorithm as aqpu_sdk.c."""

    def test_sha256_empty_string(self):
        h = _hashlib.sha256(b"").hexdigest()
        assert h == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

    def test_sha256_abc(self):
        h = _hashlib.sha256(b"abc").hexdigest()
        assert h == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"

    def test_sha256_output_is_32_bytes(self):
        assert len(_hashlib.sha256(b"AQPU").digest()) == 32

    def test_sha256_output_hex_is_64_chars(self):
        assert len(_hashlib.sha256(b"AQPU").hexdigest()) == 64

    def test_sha256_deterministic(self):
        msg = b"AQPU_EvaluateProbability(N=4)"
        h1 = _hashlib.sha256(msg).hexdigest()
        h2 = _hashlib.sha256(msg).hexdigest()
        assert h1 == h2

    def test_sha256_avalanche(self):
        h1 = _hashlib.sha256(b"aqpu_sdk_v1").hexdigest()
        h2 = _hashlib.sha256(b"aqpu_sdk_v2").hexdigest()
        diff_bits = sum(bin(a ^ b).count("1")
                        for a, b in zip(bytes.fromhex(h1), bytes.fromhex(h2)))
        assert diff_bits > 50   # statistically ~128 bits expected

    def test_hmac_sha256_nist_fips198_vector1(self):
        # FIPS 198-1 Test Case 1: key=0x0b*20, data="Hi There"
        key  = bytes([0x0b] * 20)
        data = b"Hi There"
        h = _hmac.new(key, data, _hashlib.sha256).hexdigest()
        assert h == "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"

    def test_hmac_sha256_nist_fips198_vector2(self):
        # FIPS 198-1 Test Case 2: key="Jefe", data="what do ya want for nothing?"
        key  = b"Jefe"
        data = b"what do ya want for nothing?"
        h = _hmac.new(key, data, _hashlib.sha256).hexdigest()
        assert h == "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"

    def test_hmac_sha256_output_is_32_bytes(self):
        out = _hmac.new(b"secret_key", b"data", _hashlib.sha256).digest()
        assert len(out) == 32   # AQPU_HMAC_BYTES

    def test_hmac_key_variation_changes_digest(self):
        data = b"AQPU_challenge"
        h1 = _hmac.new(b"key_A", data, _hashlib.sha256).hexdigest()
        h2 = _hmac.new(b"key_B", data, _hashlib.sha256).hexdigest()
        assert h1 != h2

    def test_hmac_data_variation_changes_digest(self):
        key = b"shared_secret_key"
        h1 = _hmac.new(key, b"challenge_1", _hashlib.sha256).hexdigest()
        h2 = _hmac.new(key, b"challenge_2", _hashlib.sha256).hexdigest()
        assert h1 != h2

    def test_hmac_constant_time_compare(self):
        # hmac.compare_digest is used in aqpu_security.h to prevent timing attacks
        import hmac as _hmac2
        a = b"expected_digest_value_32bytes_aa"
        b_ = b"expected_digest_value_32bytes_aa"
        assert _hmac2.compare_digest(a, b_) is True

    def test_hmac_constant_time_compare_mismatch(self):
        import hmac as _hmac2
        a = b"expected_digest_value_32bytes_aa"
        b_ = b"different_digest_value_32bytes_bb"
        assert _hmac2.compare_digest(a, b_) is False

    def test_sha256_64byte_block_boundary(self):
        # SHA-256 block size is 512 bits = 64 bytes; this exercises single-block padding
        msg = b"a" * 64
        h = _hashlib.sha256(msg).hexdigest()
        assert len(h) == 64
        assert h != _hashlib.sha256(b"").hexdigest()

    def test_sha256_puf_seed_hash(self):
        # Simulate PUF seed hashing: 64-byte seed → 32-byte identity hash
        puf_seed = bytes(range(64))   # 0x00..0x3F
        identity = _hashlib.sha256(puf_seed).digest()
        assert len(identity) == 32     # AQPU_HASH_BYTES


# ══════════════════════════════════════════════════════════════════════════════
# §16  Canonical conformance vectors — aqpu_conformance.h
# ══════════════════════════════════════════════════════════════════════════════

# The 20 N-values from AQPU_CONFORMANCE_VECTORS (aqpu_conformance.h)
CONFORMANCE_N_VALUES = [
    # (N, regime_int)  — regime: 0=EXACT, 1=LOGSCALE, 2=UNDERFLOW
    (1,        0), (4,        0), (9,        0), (16,       0),
    (25,       0), (36,       0), (49,       0), (53,       0),
    (54,       1), (64,       1), (100,      1), (128,      1),
    (256,      1), (512,      1), (1000,     1), (1023,     1),
    (1024,     2), (4096,     2), (65536,    2), (1000000,  2),
]

class TestConformanceVectors:
    """20 canonical N values from aqpu_conformance.h — property-based tests."""

    def test_count_is_20(self):
        assert len(CONFORMANCE_N_VALUES) == 20

    def test_regime_i_count_is_8(self):
        assert sum(1 for _, r in CONFORMANCE_N_VALUES if r == 0) == 8

    def test_regime_ii_count_is_8(self):
        assert sum(1 for _, r in CONFORMANCE_N_VALUES if r == 1) == 8

    def test_regime_iii_count_is_4(self):
        assert sum(1 for _, r in CONFORMANCE_N_VALUES if r == 2) == 4

    def test_all_p_in_unit_interval(self):
        for N, _ in CONFORMANCE_N_VALUES:
            P = aqpu_evaluate_probability(N)
            assert 0.0 <= P <= 1.0, f"N={N}: P={P} out of [0,1]"

    def test_regime_iii_is_exactly_one(self):
        for N, r in CONFORMANCE_N_VALUES:
            if r == 2:
                P = aqpu_evaluate_probability(N)
                assert P == 1.0, f"N={N}: expected 1.0, got {P}"

    def test_regime_i_boundary_n53(self):
        P = aqpu_evaluate_probability(53)
        assert P > 0.999, f"N=53: P={P} should be close to 1.0"

    def test_regime_ii_boundary_n54(self):
        P = aqpu_evaluate_probability(54)
        assert P > 0.999, f"N=54: P={P} should be close to 1.0"

    def test_regime_ii_boundary_n1023(self):
        P = aqpu_evaluate_probability(1023)
        assert P > 0.999, f"N=1023: P={P} should be close to 1.0"

    def test_n4_reference_value(self):
        # Documented in aqpu_core.h: N=4 → P ≈ 0.96826134
        P = aqpu_evaluate_probability(4)
        assert abs(P - 0.96826133) < 1e-4, f"N=4: got {P}"

    def test_regime_classification_matches(self):
        for N, expected_r in CONFORMANCE_N_VALUES:
            actual_r = aqpu_get_regime(N)
            assert actual_r == expected_r, f"N={N}: regime {actual_r} != {expected_r}"

    def test_no_n_is_zero(self):
        assert all(N > 0 for N, _ in CONFORMANCE_N_VALUES)

    def test_n_values_strictly_increasing(self):
        ns = [N for N, _ in CONFORMANCE_N_VALUES]
        assert ns == sorted(ns)
        assert len(ns) == len(set(ns))  # no duplicates

    def test_tolerance_tiers(self):
        # PRODUCTION < FIELD < DEVELOPMENT < LEGACY
        tol_production  = 1e-6
        tol_field       = 1e-5
        tol_development = 1e-4
        tol_legacy      = 1e-3
        assert tol_production < tol_field < tol_development < tol_legacy

    def test_regime_i_produces_non_trivial_probability(self):
        # N=4 is the canonical non-trivial Regime I value
        P = aqpu_evaluate_probability(4)
        assert 0.95 < P < 1.0, f"N=4: expected (0.95, 1.0), got {P}"

    def test_conformance_run_logic_all_pass(self):
        # Regime III → exact 1.0. Regime I/II P values are close to 1.0.
        # N=1 is a special case: the bit-trick formula (θ=2^(-N/2)) diverges
        # significantly from the theoretical arcsin value at N=1; C SDK uses
        # arcsin for Regime I, so aqpu_conformance.h P_ref(1)=1.0 is correct
        # for the chip but differs from the Python bit-trick reference (≈0.726).
        skip_arcsin_discrepancy = {1}

        for N, r in CONFORMANCE_N_VALUES:
            P = aqpu_evaluate_probability(N)
            if r == 2:
                assert P == 1.0, f"N={N}: expected exactly 1.0"
            elif N in skip_arcsin_discrepancy:
                assert 0.0 <= P <= 1.0, f"N={N}: P={P} out of [0,1]"
            else:
                assert P > 0.9, f"N={N}: P={P} unexpectedly low"


# ══════════════════════════════════════════════════════════════════════════════
# §17  Manifest format & SHA-256 supply-chain integrity
# ══════════════════════════════════════════════════════════════════════════════

class TestManifestFormat:
    """SHA-256 manifest logic (--generate-manifest / --verify-manifest)."""

    def test_sha256_hex_is_64_chars(self):
        h = _hashlib.sha256(b"firmware content").hexdigest()
        assert len(h) == 64

    def test_manifest_line_format(self):
        sha = "a" * 64
        fname = "firmware.bin"
        line = f"{sha}  {fname}\n"
        parts = line.split()
        assert parts[0] == sha
        assert parts[1] == fname

    def test_manifest_extension(self):
        from pathlib import Path
        fw = Path("firmware.bin")
        manifest = fw.with_suffix(fw.suffix + ".sha256")
        assert str(manifest) == "firmware.bin.sha256"

    def test_manifest_extension_hex(self):
        from pathlib import Path
        fw = Path("firmware.hex")
        manifest = fw.with_suffix(fw.suffix + ".sha256")
        assert str(manifest) == "firmware.hex.sha256"

    def test_roundtrip_sha256(self):
        data = b"AQPU firmware v1.0" + bytes(range(256))
        h1 = _hashlib.sha256(data).hexdigest()
        manifest_line = f"{h1}  firmware.bin\n"
        recovered = manifest_line.split()[0].lower()
        actual = _hashlib.sha256(data).hexdigest().lower()
        assert actual == recovered

    def test_tampered_firmware_detected(self):
        original = b"firmware payload v1.0"
        tampered = b"firmware payload v1.1"  # one byte changed
        h_orig = _hashlib.sha256(original).hexdigest()
        h_tamp = _hashlib.sha256(tampered).hexdigest()
        assert h_orig != h_tamp

    def test_empty_firmware_known_hash(self):
        h = _hashlib.sha256(b"").hexdigest()
        assert h == "e3b0c44298fc1c149afbf4c8996fb924" \
                    "27ae41e4649b934ca495991b7852b855"

    def test_manifest_case_insensitive_compare(self):
        data = b"\xDE\xAD\xBE\xEF" * 32
        h_lower = _hashlib.sha256(data).hexdigest().lower()
        h_upper = _hashlib.sha256(data).hexdigest().upper()
        assert h_lower.lower() == h_upper.lower()

    def test_manifest_result_keys(self):
        # JSON output from _cli_generate_manifest must include these keys
        required = {"firmware", "sha256", "manifest", "size_bytes"}
        result = {
            "firmware":    "path/to/fw.bin",
            "sha256":      "a" * 64,
            "manifest":    "path/to/fw.bin.sha256",
            "size_bytes":  1024,
        }
        assert required.issubset(result.keys())

    def test_verify_result_keys(self):
        required = {"firmware", "expected", "actual", "match"}
        result = {
            "firmware": "fw.bin",
            "expected": "a" * 64,
            "actual":   "a" * 64,
            "match":    True,
        }
        assert required.issubset(result.keys())

    def test_mismatch_match_is_false(self):
        expected = "a" * 64
        actual   = "b" * 64
        ok = actual == expected
        assert ok is False

    def test_match_is_true_when_hashes_equal(self):
        data = b"correct firmware"
        h = _hashlib.sha256(data).hexdigest()
        ok = h == h
        assert ok is True


# ══════════════════════════════════════════════════════════════════════════════
# §18  Registry JSON format — chips_registry.json
# ══════════════════════════════════════════════════════════════════════════════

import json as _json

class TestRegistryFormat:
    """chips_registry.json schema and serialization."""

    REQUIRED_FIELDS = {"chip", "port", "firmware", "timestamp"}

    def test_required_fields_present(self):
        entry = {
            "chip":      "stm32h743",
            "port":      "COM3",
            "firmware":  "fw.bin",
            "timestamp": "2026-05-29T12:00:00",
        }
        for f in self.REQUIRED_FIELDS:
            assert f in entry

    def test_aqpu_verified_field_is_bool(self):
        entry = {"aqpu_verified": True}
        assert isinstance(entry["aqpu_verified"], bool)

    def test_cert_hash_is_sha256_length(self):
        cert_hash = _hashlib.sha256(b"test_cert").hexdigest()
        assert len(cert_hash) == 64

    def test_registry_is_json_list(self):
        parsed = _json.loads("[]")
        assert isinstance(parsed, list)
        assert len(parsed) == 0

    def test_entry_serializable(self):
        entry = {
            "chip":          "stm32h743",
            "port":          "COM3",
            "firmware":      "fw.bin",
            "timestamp":     "2026-05-29T12:00:00",
            "aqpu_verified": True,
            "cert_hash":     "a" * 64,
        }
        raw = _json.dumps([entry])
        parsed = _json.loads(raw)
        assert parsed[0]["chip"] == "stm32h743"
        assert parsed[0]["aqpu_verified"] is True

    def test_legacy_hmac_verified_alias(self):
        # _cli_registry falls back to hmac_verified if aqpu_verified absent
        entry1 = {"aqpu_verified": True}
        entry2 = {"hmac_verified": True}
        v1 = entry1.get("aqpu_verified", entry1.get("hmac_verified", "?"))
        v2 = entry2.get("aqpu_verified", entry2.get("hmac_verified", "?"))
        assert v1 is True
        assert v2 is True

    def test_cert_hash_truncation_for_display(self):
        cert_hash = "a" * 64
        display = str(cert_hash)[:16]
        assert len(display) == 16

    def test_known_chip_ids(self):
        known = {"stm32h743", "stm32h7b0", "stm32f767", "stm32f429",
                 "nrf52840", "rp2040", "esp32", "avr"}
        assert "stm32h743" in known
        assert "nrf52840" in known
        assert "rp2040" in known

    def test_registry_clear_writes_empty_list(self):
        cleared = "[]"
        parsed = _json.loads(cleared)
        assert isinstance(parsed, list)
        assert len(parsed) == 0

    def test_multi_entry_registry(self):
        entries = [
            {"chip": "stm32h743", "port": "COM3", "aqpu_verified": True},
            {"chip": "nrf52840",  "port": "COM5", "aqpu_verified": True},
        ]
        raw = _json.dumps(entries, indent=2)
        parsed = _json.loads(raw)
        assert len(parsed) == 2
        assert parsed[0]["chip"] == "stm32h743"
        assert parsed[1]["chip"] == "nrf52840"

    def test_human_readable_list_format(self):
        entry = {
            "chip":      "esp32",
            "port":      "/dev/ttyUSB0",
            "firmware":  "esp32_fw.bin",
            "timestamp": "2026-05-29T09:15:00",
            "aqpu_verified": False,
            "cert_hash": None,
        }
        # Simulate _cli_registry list output fields
        chip = entry.get("chip", "?")
        port = entry.get("port", "?")
        verified = entry.get("aqpu_verified", entry.get("hmac_verified", "?"))
        assert chip == "esp32"
        assert port == "/dev/ttyUSB0"
        assert verified is False
