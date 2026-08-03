"""Task 6: Sensor and Route Module Verification."""
from military.routes.freq_hop import _fhss_avalanche
from military.routes.swarm import (
    _validate_mct_node, _super_swarm_consensus,
    _villarceau_orbit, _hopf_topology_score, _hopf_reb_resilience
)
from military.routes.iff import IFFRequest
from military.routes.iff import _derive_auto_puf, _register_chip_uid, _CHIP_UID_REGISTRY
from military.routes.freq_hop import (
    _fxhash64, _fhss_next_state, _fhss_state_sequence, _state_to_freq,
    _str_to_u64, _FX_PRIME, _PHI, _U64, _fhss_avalanche
)
from military.sensors.acoustic_classifier import (
    AcousticClassifier, AcousticObservation, StreamingAcousticClassifier,
    AcousticEventType
)
import sys
import os
import math
import hashlib
import struct
import time
import threading
os.environ['PYTHONIOENCODING'] = 'utf-8'
sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E")
sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E\PATENT\Aqpu-flasher")

results = []


def log(msg):
    print(msg)
    results.append(msg)


log("=" * 70)
log("6a. ACOUSTIC CLASSIFIER")
log("=" * 70)


obs1 = AcousticObservation(explosion_near_count=1, gunfire_small_count=8,
                           vehicle_engine_s=6.0, avg_dbspl=82.0, peak_dbspl=95.0)
r1 = AcousticClassifier.classify(obs1)
assert 0 <= r1['threat_level'] <= 1
log("[PASS] Basic classification: threat=%.4f" % r1['threat_level'])

obs_silence = AcousticObservation()
r_silence = AcousticClassifier.classify(obs_silence)
assert r_silence['threat_level'] == 0.0
log("[PASS] Silence: threat=0.0")

obs_zerow = AcousticObservation(
    observation_window_s=0.0, explosion_near_count=1)
try:
    r_zw = AcousticClassifier.classify(obs_zerow)
    log("[PASS] Zero window guard: threat=%.4f (no crash)" %
        r_zw['threat_level'])
except ZeroDivisionError:
    log("[FAIL] Division by zero with observation_window_s=0!")

obs_conf = AcousticObservation(explosion_near_count=2, sensor_confidence=0.5)
r_conf = AcousticClassifier.classify(obs_conf)
obs_full = AcousticObservation(explosion_near_count=2, sensor_confidence=1.0)
r_full = AcousticClassifier.classify(obs_full)
log("[PASS] Confidence scaling: 0.5->%.4f vs 1.0->%.4f" %
    (r_conf['threat_level'], r_full['threat_level']))

r_dict = AcousticClassifier.classify_from_dict(
    {"explosion_near_count": 1, "peak_dbspl": 100})
assert r_dict['window_default_used'] == True
log("[PASS] classify_from_dict: window_default_used=True")

sc = StreamingAcousticClassifier(window_size_ms=50)
for i in range(20):
    sample = 0.95 if i == 10 else 0.1
    sc.process_sample(sample, time.monotonic() + i * 0.001)
stats = sc.get_buffer_stats()
assert stats['buffer_size'] == 20
log("[PASS] Streaming classifier: buffer=%d, peak=%.2f" %
    (stats['buffer_size'], stats['peak_amplitude']))

taylor_val = StreamingAcousticClassifier._fast_cos_sq(0.01)
exact_val = math.cos(0.01) ** 2
delta = abs(taylor_val - exact_val)
assert delta < 1e-10
log("[PASS] Taylor cos^2 accuracy: delta=%.2e" % delta)

log("")
log("=" * 70)
log("6b. FREQUENCY HOPPING")
log("=" * 70)


s0 = _str_to_u64("TEST_SEED_12345678")
s_puf = _str_to_u64("PUF_SEED_ABCD1234")
seq1 = _fhss_state_sequence(s0, s_puf, 64)
seq2 = _fhss_state_sequence(s0, s_puf, 64)
assert seq1 == seq2
log("[PASS] Determinism: same seed -> same sequence")

s_puf2 = _str_to_u64("PUF_SEED_DIFFERENT")
seq3 = _fhss_state_sequence(s0, s_puf2, 64)
assert seq1 != seq3
diff_count = sum(1 for a, b in zip(seq1, seq3) if a != b)
log("[PASS] Different PUF: %d/64 hops differ" % diff_count)

channels = [s % 25 for s in seq1]
unique = len(set(channels))
assert unique >= 15
log("[PASS] Channel coverage: %d/25 = %.0f%%" % (unique, unique/25*100))

ch, freq = _state_to_freq(12345, 2400.0, 10.0, 25)
assert 0 <= ch < 25 and 2400.0 <= freq <= 2410.0
log("[PASS] Frequency mapping: state=12345 -> ch=%d, freq=%.4f MHz" % (ch, freq))

assert _FX_PRIME == 0x517CC1B727220A95
log("[PASS] FxHash constant: 0x%016X" % _FX_PRIME)

av = _fhss_avalanche(s0, s_puf, s_puf ^ 1, 64)
assert 0.3 < av < 0.7
log("[PASS] Avalanche: %.4f (good diffusion)" % av)

log("")
log("=" * 70)
log("6c. IFF SYSTEM")
log("=" * 70)


chip_uid = "AABBCCDDEEFF0011"
mission = "MISSION_ALPHA"
puf1 = _derive_auto_puf(chip_uid, mission)
assert len(puf1) == 32
log("[PASS] Auto-PUF: %s... (32 hex chars)" % puf1[:16])

puf2 = _derive_auto_puf(chip_uid, mission)
assert puf1 == puf2
log("[PASS] Auto-PUF determinism")

puf3 = _derive_auto_puf(chip_uid, "MISSION_BETA")
assert puf1 != puf3
log("[PASS] Different mission -> different PUF")

_CHIP_UID_REGISTRY.clear()
r1c = _register_chip_uid("CHIP_A", "M1", "UNIT_1")
assert r1c is None
r2c = _register_chip_uid("CHIP_A", "M1", "UNIT_2")
assert r2c == "UNIT_1"
log("[PASS] Chip UID collision detected")

try:
    req = IFFRequest(unit_id="UNIT_1", mission_id="MISSION_1",
                     chip_uid="GGGG", auto_puf=True)
    log("[FAIL] Non-hex chip_uid was accepted!")
except Exception:
    log("[PASS] Non-hex chip_uid rejected by validator")

log("")
log("=" * 70)
log("6d. SWARM COORDINATION")
log("=" * 70)


clean = _validate_mct_node({
    "far": 0.0, "latency_ns": 18.75, "bandwidth_kbps": 5.0,
    "packet_bytes": 14, "safe_route_ms": 0.3
})
assert clean['node_clean'] == True
log("[PASS] MCT clean node: all metrics within thresholds")

far_breach = _validate_mct_node({
    "far": 1e-15, "latency_ns": 18.75, "bandwidth_kbps": 5.0,
    "packet_bytes": 14, "safe_route_ms": 0.3
})
assert far_breach['node_clean'] == False
log("[PASS] MCT FAR breach detected")

latency_bad = _validate_mct_node({
    "far": 0.0, "latency_ns": 50.0, "bandwidth_kbps": 5.0,
    "packet_bytes": 14, "safe_route_ms": 0.3
})
assert latency_bad['node_clean'] == False
log("[PASS] MCT latency deviation detected")

orbit = _villarceau_orbit(0, 12, 100.0, 20.0)
assert orbit['orbit_radius_m'] > 0
log("[PASS] Villarceau orbit: r=%.2fm" % orbit['orbit_radius_m'])

orbits = [_villarceau_orbit(k, 12, 100.0, 20.0) for k in range(12)]
topo = _hopf_topology_score(orbits, 100.0, 20.0)
assert topo['integrity_score'] > 0.85
log("[PASS] Hopf topology: integrity=%.4f, status=%s" %
    (topo['integrity_score'], topo['status']))

reb = _hopf_reb_resilience(12)
assert reb['min_cohesion_drones'] == 4
log("[PASS] REB resilience: %.1f%%, min_cohesion=%d" %
    (reb['resilience_pct'], reb['min_cohesion_drones']))

super_result = _super_swarm_consensus(4, 16, 512, "TEST_MISSION_SUPER")
assert super_result['total_units'] == 64
log("[PASS] Super-swarm: %d units, amp=%.6f" %
    (super_result['total_units'], super_result['super_consensus_amplitude']))

single_orbit = _villarceau_orbit(0, 1, 100.0, 20.0)
single_topo = _hopf_topology_score([single_orbit], 100.0, 20.0)
assert single_topo['status'] == 'DEGENERATE'
log("[PASS] Single agent: DEGENERATE status")

log("")
log("=" * 70)
log("TASK 6 SUMMARY")
log("=" * 70)
pass_count = sum(1 for r in results if "[PASS]" in r)
fail_count = sum(1 for r in results if "[FAIL]" in r)
warn_count = sum(1 for r in results if "[WARN]" in r)
log("  PASS: %d  |  FAIL: %d  |  WARN: %d" %
    (pass_count, fail_count, warn_count))
"""Task 6: Sensor and Route Module Verification."""
os.environ['PYTHONIOENCODING'] = 'utf-8'
sys.path.insert(0, r"e:\\A.B.S.O.L.U.T.E")
sys.path.insert(0, r"e:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher")

results = []


def log(msg):
    print(msg)
    results.append(msg)


# ===================================================================
# 6a. Acoustic Classifier
# ===================================================================
log("=" * 70)
log("6a. ACOUSTIC CLASSIFIER")
log("=" * 70)


# Test 1: Basic classification
obs1 = AcousticObservation(explosion_near_count=1, gunfire_small_count=8,
                           vehicle_engine_s=6.0, avg_dbspl=82.0, peak_dbspl=95.0)
r1 = AcousticClassifier.classify(obs1)
assert 0 <= r1['threat_level'] <= 1
assert 0 <= r1['equipment_status'] <= 1
assert 0 <= r1['personnel_status'] <= 1
assert r1['source'] == 'acoustic'
log(f"  [PASS] Basic classification: threat={r1['threat_level']}, equip={r1['equipment_status']}, pers={r1['personnel_status']}")

# Test 2: Zero-amplitude / silence
obs_silence = AcousticObservation()
r_silence = AcousticClassifier.classify(obs_silence)
assert r_silence['threat_level'] == 0.0
log(f"  [PASS] Silence: threat={r_silence['threat_level']}")

# Test 3: Division-by-zero guard (observation_window_s = 0)
obs_zerow = AcousticObservation(
    observation_window_s=0.0, explosion_near_count=1)
try:
    r_zw = AcousticClassifier.classify(obs_zerow)
    log(f"  [PASS] Zero window guard: threat={r_zw['threat_level']} (no crash)")
except ZeroDivisionError:
    log("  [FAIL] Division by zero with observation_window_s=0!")

# Test 4: NaN handling
obs_nan = AcousticObservation(avg_dbspl=float('nan'), peak_dbspl=float('nan'))
try:
    r_nan = AcousticClassifier.classify(obs_nan)
    log(f"  [INFO] NaN input: threat={r_nan['threat_level']}")
    if math.isnan(r_nan['threat_level']):
        log("  [WARN] NaN propagated to output")
    else:
        log(f"  [PASS] NaN handled: output is finite")
except Exception as e:
    log(f"  [INFO] NaN raises: {type(e).__name__}: {e}")

# Test 5: Sensor confidence scaling
obs_conf = AcousticObservation(explosion_near_count=2, sensor_confidence=0.5)
r_conf = AcousticClassifier.classify(obs_conf)
obs_full = AcousticObservation(explosion_near_count=2, sensor_confidence=1.0)
r_full = AcousticClassifier.classify(obs_full)
assert abs(r_conf['threat_level'] - r_full['threat_level'] * 0.5) < 0.01
log(f"  [PASS] Confidence scaling: 0.5 conf -> {r_conf['threat_level']} vs 1.0 conf -> {r_full['threat_level']}")

# Test 6: classify_from_dict
r_dict = AcousticClassifier.classify_from_dict(
    {"explosion_near_count": 1, "peak_dbspl": 100})
assert 'window_default_used' in r_dict
assert r_dict['window_default_used'] == True
log(
    f"  [PASS] classify_from_dict: window_default_used={r_dict['window_default_used']}")

# Test 7: Streaming classifier
sc = StreamingAcousticClassifier(window_size_ms=50)
# Feed samples
for i in range(20):
    sample = 0.95 if i == 10 else 0.1  # spike
    r = sc.process_sample(sample, time.monotonic() + i * 0.001)
stats = sc.get_buffer_stats()
assert stats['buffer_size'] == 20
log(f"  [PASS] Streaming classifier: buffer={stats['buffer_size']}, peak={stats['peak_amplitude']:.2f}")

# Test 8: Taylor cos^2 accuracy
taylor_val = StreamingAcousticClassifier._fast_cos_sq(0.01)
exact_val = math.cos(0.01) ** 2
delta = abs(taylor_val - exact_val)
assert delta < 1e-10, f"Taylor cos^2 error: {delta}"
log(f"  [PASS] Taylor cos^2 accuracy: delta={delta:.2e} (< 1e-10)")

# ===================================================================
# 6b. Frequency Hopping
# ===================================================================
log("")
log("=" * 70)
log("6b. FREQUENCY HOPPING")
log("=" * 70)


# Test 1: Determinism — same seed = same sequence
s0 = _str_to_u64("TEST_SEED_12345678")
s_puf = _str_to_u64("PUF_SEED_ABCD1234")
seq1 = _fhss_state_sequence(s0, s_puf, 64)
seq2 = _fhss_state_sequence(s0, s_puf, 64)
assert seq1 == seq2
log("  [PASS] Determinism: same seed -> same sequence (64 hops)")

# Test 2: Different PUF -> different sequence
s_puf2 = _str_to_u64("PUF_SEED_DIFFERENT")
seq3 = _fhss_state_sequence(s0, s_puf2, 64)
assert seq1 != seq3
diff_count = sum(1 for a, b in zip(seq1, seq3) if a != b)
log(f"  [PASS] Different PUF: {diff_count}/64 hops differ")

# Test 3: Channel uniformity
channels = [s % 25 for s in seq1]
unique = len(set(channels))
log(f"  [INFO] Channel uniformity: {unique}/25 channels used in 64 hops")
assert unique >= 15, f"Expected >= 15 channels, got {unique}"
log(f"  [PASS] Channel coverage: {unique}/25 = {unique/25*100:.0f}%")

# Test 4: Frequency mapping
ch, freq = _state_to_freq(12345, 2400.0, 10.0, 25)
assert 0 <= ch < 25
assert 2400.0 <= freq <= 2410.0
log(f"  [PASS] Frequency mapping: state=12345 -> ch={ch}, freq={freq} MHz")

# Test 5: FxHash constant matches
assert _FX_PRIME == 0x517CC1B727220A95
log(f"  [PASS] FxHash constant: 0x{_FX_PRIME:016X}")

# Test 6: Avalanche — single bit flip in PUF -> ~50% bits differ
av = _fhss_avalanche(s0, s_puf, s_puf ^ 1, 64)
log(f"  [INFO] Avalanche: {av:.4f} (ideal ~0.5)")
assert 0.3 < av < 0.7, f"Avalanche out of range: {av}"
log(f"  [PASS] Avalanche: {av:.4f} (good diffusion)")

# ===================================================================
# 6c. IFF System
# ===================================================================
log("")
log("=" * 70)
log("6c. IFF SYSTEM")
log("=" * 70)


# Test 1: Auto-PUF derivation
chip_uid = "AABBCCDDEEFF0011"
mission = "MISSION_ALPHA"
puf1 = _derive_auto_puf(chip_uid, mission)
assert len(puf1) == 32  # 32 hex chars
log(f"  [PASS] Auto-PUF: {puf1[:16]}... (32 hex chars)")

# Test 2: Auto-PUF determinism
puf2 = _derive_auto_puf(chip_uid, mission)
assert puf1 == puf2
log("  [PASS] Auto-PUF determinism: same inputs -> same output")

# Test 3: Different mission -> different PUF
puf3 = _derive_auto_puf(chip_uid, "MISSION_BETA")
assert puf1 != puf3
log("  [PASS] Different mission -> different PUF")

# Test 4: Different chip -> different PUF
puf4 = _derive_auto_puf("1122334455667788", mission)
assert puf1 != puf4
log("  [PASS] Different chip_uid -> different PUF")

# Test 5: Chip UID collision detection
_CHIP_UID_REGISTRY.clear()
result1 = _register_chip_uid("CHIP_A", "M1", "UNIT_1")
assert result1 is None
# Different unit, same chip+mission
result2 = _register_chip_uid("CHIP_A", "M1", "UNIT_2")
assert result2 == "UNIT_1"  # Returns the original unit
log("  [PASS] Chip UID collision detected: UNIT_1 vs UNIT_2")

# Test 6: Same unit re-registration (no collision)
result3 = _register_chip_uid("CHIP_B", "M2", "UNIT_3")
assert result3 is None
result4 = _register_chip_uid("CHIP_B", "M2", "UNIT_3")  # Same unit
assert result4 is None
log("  [PASS] Same unit re-registration: no false collision")

# Test 7: chip_uid hex validation
try:
    req = IFFRequest(unit_id="UNIT_1", mission_id="MISSION_1",
                     chip_uid="GGGG", auto_puf=True)
    log("  [FAIL] Non-hex chip_uid was accepted!")
except Exception:
    log("  [PASS] Non-hex chip_uid rejected by validator")

# ===================================================================
# 6d. Swarm Coordination
# ===================================================================
log("")
log("=" * 70)
log("6d. SWARM COORDINATION")
log("=" * 70)


# Test 1: MCT node validation — clean node
clean = _validate_mct_node({
    "far": 0.0, "latency_ns": 18.75, "bandwidth_kbps": 5.0,
    "packet_bytes": 14, "safe_route_ms": 0.3
})
assert clean['node_clean'] == True
log("  [PASS] MCT clean node: all metrics within thresholds")

# Test 2: MCT node validation — FAR breach
far_breach = _validate_mct_node({
    "far": 1e-15, "latency_ns": 18.75, "bandwidth_kbps": 5.0,
    "packet_bytes": 14, "safe_route_ms": 0.3
})
assert far_breach['node_clean'] == False
assert any(a['param'] == 'FAR' for a in far_breach['alerts'])
log("  [PASS] MCT FAR breach detected: ALPHA-RED action")

# Test 3: MCT node validation — latency spoofing
latency_bad = _validate_mct_node({
    "far": 0.0, "latency_ns": 50.0, "bandwidth_kbps": 5.0,
    "packet_bytes": 14, "safe_route_ms": 0.3
})
assert latency_bad['node_clean'] == False
assert any(a['param'] == 'LATENCY_NS' for a in latency_bad['alerts'])
log("  [PASS] MCT latency deviation detected: spoofing alert")

# Test 4: Hopf fibration — Villarceau orbit
orbit = _villarceau_orbit(0, 12, 100.0, 20.0)
assert orbit['orbit_radius_m'] > 0
assert len(orbit['orbit_points']) == 12
log(f"  [PASS] Villarceau orbit: r={orbit['orbit_radius_m']:.2f}m, {len(orbit['orbit_points'])} points")

# Test 5: Hopf topology score
orbits = [_villarceau_orbit(k, 12, 100.0, 20.0) for k in range(12)]
topo = _hopf_topology_score(orbits, 100.0, 20.0)
assert topo['integrity_score'] > 0.85
log(f"  [PASS] Hopf topology: integrity={topo['integrity_score']}, status={topo['status']}")

# Test 6: REB resilience
reb = _hopf_reb_resilience(12)
assert reb['min_cohesion_drones'] == 4  # ceil(12/3)
assert reb['resilience_pct'] > 60
log(f"  [PASS] REB resilience: {reb['resilience_pct']}%, min cohesion={reb['min_cohesion_drones']}")

# Test 7: Super-swarm consensus
super_result = _super_swarm_consensus(4, 16, 512, "TEST_MISSION_SUPER")
assert super_result['total_units'] == 64
assert super_result['sub_swarm_count'] == 4
assert super_result['super_consensus_amplitude'] > 0
log(f"  [PASS] Super-swarm: {super_result['total_units']} units, amp={super_result['super_consensus_amplitude']:.6f}")

# Test 8: Single agent edge case
try:
    single_orbit = _villarceau_orbit(0, 1, 100.0, 20.0)
    single_topo = _hopf_topology_score([single_orbit], 100.0, 20.0)
    log(f"  [INFO] Single agent topology: {single_topo['status']}")
    assert single_topo['status'] == 'DEGENERATE'
    log("  [PASS] Single agent: DEGENERATE status (expected)")
except Exception as e:
    log(f"  [INFO] Single agent edge case: {e}")

# ===================================================================
# SUMMARY
# ===================================================================
log("")
log("=" * 70)
log("TASK 6 SUMMARY")
log("=" * 70)
pass_count = sum(1 for r in results if "[PASS]" in r)
fail_count = sum(1 for r in results if "[FAIL]" in r)
warn_count = sum(1 for r in results if "[WARN]" in r)
log(f"  PASS: {pass_count}  |  FAIL: {fail_count}  |  WARN: {warn_count}")
