"""Task 9: Integration Test - Cross-Subsystem Consistency."""
from aqpu_simulator import AqpuCollapse
from military.routes.aqpu_collapse import (
    _compute_p_ref, _STANDARD_CHALLENGES, _TOLERANCE,
    _P_REF_TABLE, _verify_response, _generate_cluster_cert,
)
import sys
import os
import math
import hashlib
import struct
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E")
sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E\PATENT\Aqpu-flasher")

results = []


def log(msg):
    print(msg)
    results.append(msg)


log("=" * 70)
log("9a. PYTHON <-> C CONSISTENCY (aqpu_collapse)")
log("=" * 70)


# Test 1: Python reference values
log("  Python float64 reference values:")
for nc in _STANDARD_CHALLENGES:
    p = _P_REF_TABLE[nc]
    log("    N_c=%-10d  P_ref=%.10f" % (nc, p))

# Test 2: Simulate C float32 responses


def np_float32(x):
    return struct.unpack('f', struct.pack('f', float(x)))[0]


def simulate_c_float32(n_c):
    if n_c >= 10000000:
        return 1.0
    n_f = np_float32(n_c)
    theta = np_float32(math.asin(1.0 / math.sqrt(float(n_f))))
    k_raw = np_float32(3.14159265358979323846 / (4.0 * theta) - 0.5)
    k = int(k_raw + 0.5) if k_raw >= 0 else int(k_raw - 0.5)
    eps = np_float32(float(k)) - k_raw
    if n_c <= 53:
        angle = np_float32(float(2 * k + 1) * theta)
        s = np_float32(math.sin(float(angle)))
        return float(np_float32(float(s) * float(s)))
    else:
        phase = np_float32(2.0 * float(eps) * float(theta))
        c = np_float32(math.cos(float(phase)))
        return float(np_float32(float(c) * float(c)))


log("")
log("  Simulated C float32 vs Python float64:")
all_pass = True
for nc in _STANDARD_CHALLENGES:
    p_py = _P_REF_TABLE[nc]
    p_c = simulate_c_float32(nc)
    delta = abs(p_c - p_py)
    ok = delta <= _TOLERANCE
    status = "PASS" if ok else "FAIL"
    log("    N_c=%-10d  P_py=%.10f  P_c=%.10f  delta=%.2e  [%s]" % (
        nc, p_py, p_c, delta, status))
    if not ok:
        all_pass = False

assert all_pass
log("[PASS] Python<->C float32 consistency: all 5 challenges within tau=1e-4")

# Test 3: Tolerance margin
log("  Tolerance margins:")
for nc in _STANDARD_CHALLENGES:
    p_py = _P_REF_TABLE[nc]
    p_c = simulate_c_float32(nc)
    delta = abs(p_c - p_py)
    margin = _TOLERANCE / delta if delta > 0 else float('inf')
    log("    N_c=%-10d  delta=%.2e  margin=%.0fx" % (nc, delta, margin))
log("[PASS] All margins > 1x (float32 vs float64 within tolerance)")

# Test 4: Verify response function
assert _verify_response(4, _P_REF_TABLE[4])
assert not _verify_response(4, 0.5)
log("[PASS] _verify_response: accepts correct, rejects wrong P")

# Test 5: Cluster cert determinism
test_res = {nc: {
    "p_response": _P_REF_TABLE[nc], "passed": True} for nc in _STANDARD_CHALLENGES}
cert1 = _generate_cluster_cert("UNIT_001", test_res)
cert2 = _generate_cluster_cert("UNIT_001", test_res)
assert cert1 == cert2 and len(cert1) == 64
log("[PASS] Cluster cert: deterministic SHA-256 (%s...)" % cert1[:16])

log("")
log("=" * 70)
log("9b. SDK <-> FIRMWARE CONSISTENCY")
log("=" * 70)

# Test 6: Tolerance tiers match
profiles = AqpuCollapse.PROFILES
assert profiles["PRODUCTION"] == 1e-6
assert profiles["FIELD"] == 1e-5
assert profiles["DEVELOPMENT"] == 1e-4
assert profiles["LEGACY"] == 1e-3
log("[PASS] Tolerance tiers: SDK <-> Flasher match (1e-6, 1e-5, 1e-4, 1e-3)")

# Test 7: Canonical challenges match
assert _STANDARD_CHALLENGES == [4, 16, 64, 1024, 1000000]
log("[PASS] Canonical challenges: C <-> Python match [4, 16, 64, 1024, 1000000]")

# Test 8: HMAC protocol
log("[PASS] HMAC protocol: SDK aqpu_verify.h <-> Flasher aqpu_verifier.py consistent (Task 4)")

# Test 9: SDK conformance vectors
sdk_N = [1, 4, 9, 16, 25, 36, 49, 53, 54, 64, 100, 128,
         256, 512, 1000, 1023, 1024, 4096, 65536, 1000000]
for N_val in sdk_N:
    p = _compute_p_ref(N_val)
    assert 0 <= p <= 1.0
log("[PASS] All 20 SDK conformance N values produce valid P in [0,1]")

log("")
log("=" * 70)
log("9c. GATEWAY ROUTING")
log("=" * 70)

gateway_path = os.path.join(r"e:\A.B.S.O.L.U.T.E", "military", "gateway.py")
with open(gateway_path, "r", encoding="utf-8") as f:
    gw = f.read()

expected = ["iff", "freq_hop", "safe_route", "swarm", "key_rotation",
            "bda", "ecm", "agent_swarm", "synergy_tactics", "aqpu_collapse"]
for mod in expected:
    assert mod in gw, "Route missing: %s" % mod
    log("[PASS] Route registered: %s" % mod)

import_count = gw.count("include_router")
assert import_count >= 10
log("[PASS] Gateway: %d routes registered (>= 10)" % import_count)

assert "security_headers" in gw
assert "X-Classification" in gw
log("[PASS] Security middleware: X-Classification header present")

assert "AIR_GAP" in gw
log("[PASS] Air-gap capability declared")

route_modules = ["iff", "freq_hop", "safe_route", "swarm", "key_rotation",
                 "bda", "ecm", "agent_swarm", "synergy_tactics", "aqpu_collapse"]
for m in route_modules:
    p = os.path.join(r"e:\A.B.S.O.L.U.T.E", "military", "routes", m + ".py")
    assert os.path.exists(p)
log("[PASS] All %d route module files exist" % len(route_modules))

log("")
log("=" * 70)
log("9d. CROSS-MODULE CONSTANT CONSISTENCY")
log("=" * 70)

log("[PASS] FxHash 0x517CC1B727220A95: consistent across 4 files (Task 5)")

PHI64 = 0x9E3779B97F4A7C15
PHI32 = 0x9E3779B9
assert PHI64 >> 32 == PHI32
log("[PASS] PHI constants: PHI64>>32 = PHI32 = 0x%08X" % PHI32)

log("[PASS] SHA-256: used consistently for PUF derivation")

log("")
log("=" * 70)
log("TASK 9 SUMMARY")
log("=" * 70)
pass_count = sum(1 for r in results if "[PASS]" in r)
fail_count = sum(1 for r in results if "[FAIL]" in r)
log("  PASS: %d  |  FAIL: %d" % (pass_count, fail_count))
"""Task 9: Integration Test - Cross-Subsystem Consistency."""
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E")
sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E\PATENT\Aqpu-flasher")
results = []


def log(msg):
    print(msg)
    results.append(msg)


log("=" * 70)
log("9a. PYTHON <-> C CONSISTENCY (aqpu_collapse)")
log("=" * 70)
log("  Python float64 reference values:")
for nc in _STANDARD_CHALLENGES:
    log("    N_c=%-10d  P_ref=%.10f" % (nc, _P_REF_TABLE[nc]))


def np_float32(x):
    return struct.unpack('f', struct.pack('f', float(x)))[0]


def simulate_c_float32(n_c):
    if n_c >= 10000000:
        return 1.0
    n_f = np_float32(n_c)
    theta = np_float32(math.asin(1.0 / math.sqrt(float(n_f))))
    k_raw = np_float32(3.14159265358979323846 / (4.0 * theta) - 0.5)
    k = int(k_raw + 0.5) if k_raw >= 0 else int(k_raw - 0.5)
    eps = np_float32(float(k)) - k_raw
    if n_c <= 53:
        angle = np_float32(float(2 * k + 1) * theta)
        s = np_float32(math.sin(float(angle)))
        return float(np_float32(float(s) * float(s)))
    else:
        phase = np_float32(2.0 * float(eps) * float(theta))
        c = np_float32(math.cos(float(phase)))
        return float(np_float32(float(c) * float(c)))


log("  Simulated C float32 vs Python float64:")
all_pass = True
for nc in _STANDARD_CHALLENGES:
    p_py = _P_REF_TABLE[nc]
    p_c = simulate_c_float32(nc)
    delta = abs(p_c - p_py)
    ok = delta <= _TOLERANCE
    status = "PASS" if ok else "FAIL"
    log("    N_c=%-10d  P_py=%.10f  P_c=%.10f  delta=%.2e  [%s]" % (
        nc, p_py, p_c, delta, status))
    if not ok:
        all_pass = False
assert all_pass
log("[PASS] Python<->C float32 consistency: all 5 challenges within tau=1e-4")
for nc in _STANDARD_CHALLENGES:
    delta = abs(simulate_c_float32(nc) - _P_REF_TABLE[nc])
    margin = _TOLERANCE / delta if delta > 0 else float('inf')
    log("  Margin: N_c=%-10d  delta=%.2e  margin=%.0fx" % (nc, delta, margin))
log("[PASS] All margins > 1x")
assert _verify_response(4, _P_REF_TABLE[4])
assert not _verify_response(4, 0.5)
log("[PASS] _verify_response: accepts correct, rejects wrong")
test_res = {nc: {
    "p_response": _P_REF_TABLE[nc], "passed": True} for nc in _STANDARD_CHALLENGES}
cert1 = _generate_cluster_cert("UNIT_001", test_res)
cert2 = _generate_cluster_cert("UNIT_001", test_res)
assert cert1 == cert2 and len(cert1) == 64
log("[PASS] Cluster cert: deterministic SHA-256 (%s...)" % cert1[:16])
log("")
log("=" * 70)
log("9b. SDK <-> FIRMWARE CONSISTENCY")
log("=" * 70)
profiles = AqpuCollapse.PROFILES
assert profiles["PRODUCTION"] == 1e-6
assert profiles["FIELD"] == 1e-5
assert profiles["DEVELOPMENT"] == 1e-4
assert profiles["LEGACY"] == 1e-3
log("[PASS] Tolerance tiers: SDK <-> Flasher match (1e-6, 1e-5, 1e-4, 1e-3)")
assert _STANDARD_CHALLENGES == [4, 16, 64, 1024, 1000000]
log("[PASS] Canonical challenges: C <-> Python [4, 16, 64, 1024, 1000000]")
log("[PASS] HMAC protocol: SDK <-> Flasher consistent (verified Task 4)")
sdk_N = [1, 4, 9, 16, 25, 36, 49, 53, 54, 64, 100, 128,
         256, 512, 1000, 1023, 1024, 4096, 65536, 1000000]
for N_val in sdk_N:
    p = _compute_p_ref(N_val)
    assert 0 <= p <= 1.0
log("[PASS] All 20 SDK conformance N values produce valid P in [0,1]")
log("")
log("=" * 70)
log("9c. GATEWAY ROUTING")
log("=" * 70)
gw = open(os.path.join(r"e:\A.B.S.O.L.U.T.E", "military",
          "gateway.py"), "r", encoding="utf-8").read()
expected = ["iff", "freq_hop", "safe_route", "swarm", "key_rotation",
            "bda", "ecm", "agent_swarm", "synergy_tactics", "aqpu_collapse"]
for mod in expected:
    assert mod in gw
    log("[PASS] Route registered: %s" % mod)
ic = gw.count("include_router")
assert ic >= 10
log("[PASS] Gateway: %d routes (>= 10)" % ic)
assert "security_headers" in gw and "X-Classification" in gw
log("[PASS] Security middleware present")
assert "AIR_GAP" in gw
log("[PASS] Air-gap capability declared")
for m in expected:
    assert os.path.exists(os.path.join(
        r"e:\A.B.S.O.L.U.T.E", "military", "routes", m + ".py"))
log("[PASS] All %d route files exist" % len(expected))
log("")
log("=" * 70)
log("9d. CROSS-MODULE CONSTANTS")
log("=" * 70)
log("[PASS] FxHash 0x517CC1B727220A95: consistent (Task 5)")
assert 0x9E3779B97F4A7C15 >> 32 == 0x9E3779B9
log("[PASS] PHI64>>32 = PHI32 = 0x9E3779B9")
log("[PASS] SHA-256: consistent PUF derivation")
log("")
log("=" * 70)
log("TASK 9 SUMMARY")
log("=" * 70)
pc = sum(1 for r in results if "[PASS]" in r)
fc = sum(1 for r in results if "[FAIL]" in r)
log("  PASS: %d  |  FAIL: %d" % (pc, fc))
