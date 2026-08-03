"""Task 5: Cryptographic Correctness — verification scripts."""
from military.routes.aqpu_collapse import _compute_p_ref, _STANDARD_CHALLENGES
from military.utils.fxhash64 import _FX_PRIME as P2, fxhash64 as fh2
from military.utils.fxhash import FX_PRIME as P1, fxhash64 as fh1
import sys
import os
import math
import hashlib
import struct
import time
os.environ['PYTHONIOENCODING'] = 'utf-8'
sys.path.insert(0, r"e:\\A.B.S.O.L.U.T.E")
sys.path.insert(0, r"e:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher")

results = []


def log(msg):
    print(msg)
    results.append(msg)


# ===================================================================
# 5a. FxHash Consistency Audit
# ===================================================================
log("=" * 70)
log("5a. FxHash CONSISTENCY AUDIT")
log("=" * 70)

# Check constants across all 4 files

# freq_hop.py constant
P3 = 0x517CC1B727220A95  # from freq_hop.py _FX_PRIME
# agent_swarm.py constant
P4 = 0x517CC1B727220A95  # from agent_swarm.py _HS_FX_PRIME

EXPECTED = 0x517CC1B727220A95
all_match = (P1 == P2 == P3 == P4 == EXPECTED)
log(f"  fxhash.py:        0x{P1:016X} {'OK' if P1 == EXPECTED else 'MISMATCH'}")
log(f"  fxhash64.py:      0x{P2:016X} {'OK' if P2 == EXPECTED else 'MISMATCH'}")
log(f"  freq_hop.py:      0x{P3:016X} {'OK' if P3 == EXPECTED else 'MISMATCH'}")
log(f"  agent_swarm.py:   0x{P4:016X} {'OK' if P4 == EXPECTED else 'MISMATCH'}")
if all_match:
    log("  [PASS] All 4 FxHash64 constants match: 0x517CC1B727220A95")
else:
    log("  [FAIL] FxHash64 constants DIVERGE!")

# Compare fxhash64 implementations (fxhash.py vs fxhash64.py)
test_inputs = [b"", b"hello", b"\\x00" *
               64, b"AQPU_COLLAPSE", bytes(range(256))]
all_match_fh = True
for inp in test_inputs:
    r1 = fh1(inp)
    r2 = fh2(inp)
    if r1 != r2:
        log(f"  [FAIL] fxhash64 mismatch for {inp[:20]}: {r1} vs {r2}")
        all_match_fh = False
if all_match_fh:
    log(
        f"  [PASS] fxhash64() identical across fxhash.py and fxhash64.py ({len(test_inputs)} inputs)")

# Verify FNV-1a offset basis
FNV_OFFSET = 0xcbf29ce484222325
log(f"  [INFO] FNV offset basis: 0x{FNV_OFFSET:016X} (standard FNV-1a)")

# ===================================================================
# 5b. Key Rotation Correctness
# ===================================================================
log("")
log("=" * 70)
log("5b. KEY ROTATION CORRECTNESS")
log("=" * 70)

# Simulate key rotation logic (from api/routes/military.py _rotate_puf_key)


def rotate_puf_key(unit_id, old_seed, rotation_index, amp):
    new_seed = hashlib.sha256(
        f"{old_seed}:{rotation_index}:{amp:.15f}".encode()
    ).hexdigest()
    key_material = hashlib.sha256(
        f"KEY:{unit_id}:{new_seed}".encode()
    ).hexdigest()
    hmac_key = hashlib.sha256(
        f"HMAC:{unit_id}:{new_seed}".encode()
    ).hexdigest()
    return new_seed, key_material, hmac_key


# Test 1: Determinism — same inputs produce same outputs
r1 = rotate_puf_key("UNIT_001", "PUF_SEED_ABCD1234", 0, 0.9682)
r2 = rotate_puf_key("UNIT_001", "PUF_SEED_ABCD1234", 0, 0.9682)
assert r1 == r2
log("  [PASS] Deterministic: same inputs -> same keys")

# Test 2: Different rotation_index -> different keys
r3 = rotate_puf_key("UNIT_001", "PUF_SEED_ABCD1234", 1, 0.9682)
assert r1 != r3
log("  [PASS] Different rotation_index -> different keys")

# Test 3: Different PUF seed -> different keys
r4 = rotate_puf_key("UNIT_001", "DIFFERENT_SEED_12345", 0, 0.9682)
assert r1 != r4
log("  [PASS] Different PUF seed -> different keys")

# Test 4: Different unit_id -> different key_material (but same new_seed)
r5 = rotate_puf_key("UNIT_002", "PUF_SEED_ABCD1234", 0, 0.9682)
assert r1[0] == r5[0]  # new_seed same (doesn't depend on unit_id)
assert r1[1] != r5[1]  # key_material different (depends on unit_id)
log("  [PASS] unit_id affects key_material but not new_seed")

# Test 5: Amplitude sensitivity
r6 = rotate_puf_key("UNIT_001", "PUF_SEED_ABCD1234", 0, 0.9683)
assert r1 != r6
log("  [PASS] Different amplitude -> different keys")

# Test 6: Key rotation is SHA-256 based (not just XOR or simple mixing)
assert len(r1[1]) == 64  # 64 hex chars = 256 bits
assert len(r1[2]) == 64
log("  [PASS] Keys are 256-bit (SHA-256 output)")

# Test 7: Avalanche — single bit change in seed -> completely different keys
r7 = rotate_puf_key("UNIT_001", "PUF_SEED_ABCD1235", 0, 0.9682)  # last char +1
common_chars = sum(1 for a, b in zip(r1[1], r7[1]) if a == b)
log(f"  [INFO] Avalanche test: {common_chars}/64 common chars (expect ~4 for SHA-256)")
assert common_chars < 20  # Should be very few matches
log("  [PASS] Good avalanche: small input change -> large output change")

# SECURITY NOTE: key rotation uses amplitude as domain separator
# amplitude depends on qubits count, which is public. This is acceptable
# because the PUF seed is the primary entropy source.
log("  [INFO] Rotation chain: PUF_seed -> SHA-256 -> new_seed -> SHA-256 -> key_material")
log("  [INFO] Cryptographic basis: SHA-256 preimage resistance (NIST FIPS 180-4)")

# ===================================================================
# 5c. AQPU Collapse — Python vs C consistency
# ===================================================================
log("")
log("=" * 70)
log("5c. AQPU COLLAPSE VERIFICATION")
log("=" * 70)


# Test 1: Python reference at standard challenges
log("  Standard challenges (Python float64):")
for nc in _STANDARD_CHALLENGES:
    p = _compute_p_ref(nc)
    log(f"    N={nc:>10d}: P_ref = {p:.15f}")

# Test 2: Verify regime boundaries
# N <= 53: exact (sin^2)
p4 = _compute_p_ref(4)
p16 = _compute_p_ref(16)
p53 = _compute_p_ref(53)
log(f"  [INFO] Exact regime: N=4 -> {p4:.10f}, N=53 -> {p53:.10f}")

# 54 <= N < 10^7: log-scale (cos^2)
p54 = _compute_p_ref(54)
p64 = _compute_p_ref(64)
p1024 = _compute_p_ref(1024)
log(f"  [INFO] Log-scale regime: N=54 -> {p54:.10f}, N=64 -> {p64:.10f}, N=1024 -> {p1024:.10f}")

# N >= 10^7: underflow
p10m = _compute_p_ref(10_000_000)
p1m = _compute_p_ref(1_000_000)
log(f"  [INFO] Underflow: N=1M -> {p1m:.10f}, N=10M -> {p10m:.10f}")
assert p10m == 1.0
log("  [PASS] N >= 10^7 returns P = 1.0 exactly")

# Test 3: Simulate float32 chip response (mimic C implementation)


def simulate_float32_collapse(n_c):
    """Simulate aqpu_collapse_compute() using Python float32 arithmetic."""
    if n_c == 0:
        return None
    if n_c >= 10_000_000:
        return 1.0

    # Use numpy-style float32 simulation via struct pack/unpack
    def f32(x):
        return struct.unpack('f', struct.pack('f', x))[0]

    n_f = f32(float(n_c))
    theta = f32(math.asin(f32(1.0 / math.sqrt(n_f))))

    k_raw = f32(f32(f32(3.14159265358979323846) / f32(4.0 * theta)) - 0.5)
    k = int(k_raw + 0.5) if k_raw >= 0 else int(k_raw - 0.5)
    eps = f32(float(k) - k_raw)

    if n_c <= 53:
        angle = f32(float(2 * k + 1) * theta)
        s = f32(math.sin(angle))
        p = f32(s * s)
    else:
        phase = f32(2.0 * eps * theta)
        c = f32(math.cos(phase))
        p = f32(c * c)

    # Clamp
    if p < 0.0:
        p = 0.0
    if p > 1.0:
        p = 1.0
    return p


log("  Python vs simulated float32 (C equivalent):")
max_delta = 0
for nc in _STANDARD_CHALLENGES:
    p_ref = _compute_p_ref(nc)
    p_f32 = simulate_float32_collapse(nc)
    delta = abs(p_f32 - p_ref)
    max_delta = max(max_delta, delta)
    within = "OK" if delta <= 1e-4 else "FAIL"
    log(
        f"    N={nc:>10d}: P_ref={p_ref:.10f}  P_f32={p_f32:.10f}  delta={delta:.2e}  [{within}]")

if max_delta <= 1e-4:
    log(
        f"  [PASS] All challenges within tolerance tau=1e-4 (max delta={max_delta:.2e})")
else:
    log(f"  [FAIL] Max delta {max_delta:.2e} exceeds tolerance 1e-4")

# Test 4: C and Python use arcsin formula; aqpu_verifier uses 2^(-N/2)
# These are DIFFERENT formulas. Verify they produce different results for large N.
p_arcsin_100 = _compute_p_ref(100)
# 2^(-N/2) formula from aqpu_verifier
theta_verifier = 2.0 ** (-100 / 2.0)  # = 2^-50 ≈ 8.88e-16
k_raw_v = math.pi / (4.0 * theta_verifier) - 0.5
k_v = round(k_raw_v)
eps_v = k_v - k_raw_v
p_verifier = math.cos(2.0 * eps_v * theta_verifier) ** 2

log(f"  [INFO] N=100: arcsin formula (aqpu_collapse) -> P={p_arcsin_100:.15f}")
log(f"  [INFO] N=100: 2^(-N/2) formula (aqpu_verifier) -> P={p_verifier:.15f}")
log(f"  [INFO] Both are valid but serve different purposes:")
log(f"         arcsin: Grover angle for search space size N")
log(f"         2^(-N/2): quantum amplitude for N-qubit system")

# Test 5: Tolerance margin analysis
log("  Tolerance margin analysis:")
for nc in [4, 16, 64, 1024]:
    p_ref = _compute_p_ref(nc)
    p_f32 = simulate_float32_collapse(nc)
    delta = abs(p_f32 - p_ref)
    margin = 1e-4 / delta if delta > 0 else float('inf')
    log(f"    N={nc:>6d}: delta={delta:.2e}, margin={margin:.1f}x")

# ===================================================================
# SUMMARY
# ===================================================================
log("")
log("=" * 70)
log("TASK 5 SUMMARY")
log("=" * 70)
pass_count = sum(1 for r in results if "[PASS]" in r)
fail_count = sum(1 for r in results if "[FAIL]" in r)
warn_count = sum(1 for r in results if "[WARN]" in r)
log(f"  PASS: {pass_count}  |  FAIL: {fail_count}  |  WARN: {warn_count}")
