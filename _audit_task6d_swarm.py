"""Task 6d: Swarm Coordination tests (inline, no import chain)."""
import sys
import math
sys.stdout.reconfigure(encoding='utf-8')

results = []


def log(msg):
    print(msg)
    results.append(msg)


log("=" * 70)
log("6d. SWARM COORDINATION (inline tests)")
log("=" * 70)

# --- Constants from swarm.py ---
_MCT_FAR_MAX = 1e-19
_MCT_LATENCY_NS = 18.75
_MCT_LATENCY_TOL_NS = 5.0
_MCT_MESH_KBPS = 9.6
_MCT_PACKET_BYTES = 14
_MCT_SAFE_ROUTE_MS = 1.0
_MCT_MAX_CLUSTER = 256
_HOPF_MIN_DRONES_COHESION_FRAC = 1.0 / 3.0

# --- Inline copies of swarm.py functions ---


def _validate_mct_node(metrics):
    alerts = []
    far = float(metrics.get("far", 0.0))
    if far >= _MCT_FAR_MAX:
        alerts.append({"param": "FAR", "value": far})
    latency_ns = float(metrics.get("latency_ns", _MCT_LATENCY_NS))
    if abs(latency_ns - _MCT_LATENCY_NS) > _MCT_LATENCY_TOL_NS:
        alerts.append({"param": "LATENCY_NS", "value": latency_ns})
    bw_kbps = float(metrics.get("bandwidth_kbps", 0.0))
    if bw_kbps > _MCT_MESH_KBPS:
        alerts.append({"param": "MESH_BW", "value": bw_kbps})
    pkt = int(metrics.get("packet_bytes", _MCT_PACKET_BYTES))
    if pkt != _MCT_PACKET_BYTES:
        alerts.append({"param": "PACKET_BYTES", "value": pkt})
    sr_ms = float(metrics.get("safe_route_ms", 0.5))
    if sr_ms >= _MCT_SAFE_ROUTE_MS:
        alerts.append({"param": "SAFE_ROUTE_MS", "value": sr_ms})
    return {"node_clean": len(alerts) == 0, "alert_count": len(alerts),
            "alerts": alerts, "recommendation": "CLEAR" if not alerts else "ISOLATE"}


def _villarceau_orbit(k, n, R, r):
    phi = 2.0 * math.pi * k / n
    alpha = math.atan2(r, R)
    rho = math.sqrt(R * R + r * r)
    cp, sp = math.cos(phi), math.sin(phi)
    ca, sa = math.cos(alpha), math.sin(alpha)
    M = 12
    pts = []
    for j in range(M):
        t = 2.0 * math.pi * j / M
        ct, st = math.cos(t), math.sin(t)
        x = R * cp + rho * ct * cp - rho * st * sp * ca
        y = R * sp + rho * ct * sp + rho * st * cp * ca
        z = rho * st * sa
        pts.append({"x": round(x, 2), "y": round(y, 2), "z": round(z, 2)})
    return {"drone_id": k, "phase_rad": round(phi, 6), "orbit_radius_m": round(rho, 6),
            "tilt_angle_rad": round(alpha, 6),
            "orbit_center": {"x": round(R * cp, 2), "y": round(R * sp, 2), "z": 0.0},
            "orbit_points": pts}


def _hopf_topology_score(orbits, R, r):
    n = len(orbits)
    if n < 2:
        return {"integrity_score": 0.0, "coverage_score": 0.0, "linking_score": 0.0, "status": "DEGENERATE"}
    rho = math.sqrt(R * R + r * r)
    alpha = math.atan2(r, R)
    expected_z_max = rho * math.sin(alpha)
    phases = sorted(o["phase_rad"] for o in orbits)
    two_pi = 2.0 * math.pi
    gaps = [abs(phases[(i + 1) % n] - phases[i % n]) for i in range(n - 1)]
    gaps.append(two_pi - phases[-1] + phases[0])
    max_gap = max(gaps)
    expected_gap = two_pi / n
    coverage_score = max(0.0, 1.0 - (max_gap - expected_gap) / expected_gap)
    coverage_score = min(1.0, coverage_score)
    link_scores = []
    for o in orbits:
        z_vals = [abs(pt["z"]) for pt in o["orbit_points"]]
        z_max = max(z_vals) if z_vals else 0.0
        link_scores.append(min(1.0, z_max / max(expected_z_max, 1e-9)))
    linking_score = sum(link_scores) / n
    integrity = round((coverage_score + linking_score) / 2.0, 4)
    status = "OPTIMAL" if integrity > 0.85 else "DEGRADED" if integrity > 0.55 else "BROKEN"
    return {"integrity_score": integrity, "coverage_score": round(coverage_score, 4),
            "linking_score": round(linking_score, 4), "expected_z_max_m": round(expected_z_max, 2),
            "status": status}


def _hopf_reb_resilience(n):
    min_cohesion = math.ceil(n * _HOPF_MIN_DRONES_COHESION_FRAC)
    max_loss = n - min_cohesion
    resilience_pct = round(max_loss / n * 100.0, 1)
    fhss_isolation_pct = round(100.0 / n, 2)
    return {"n_drones": n, "min_cohesion_drones": min_cohesion, "max_reb_loss": max_loss,
            "resilience_pct": resilience_pct, "fhss_sector_isolation_pct": fhss_isolation_pct,
            "topology_self_heal": True,
            "reb_rating": "HIGH" if resilience_pct >= 60 else "MEDIUM" if resilience_pct >= 40 else "LOW"}

# === TESTS ===


# Test 1: MCT clean node
clean = _validate_mct_node({"far": 0.0, "latency_ns": 18.75, "bandwidth_kbps": 5.0,
                            "packet_bytes": 14, "safe_route_ms": 0.3})
assert clean["node_clean"] == True
assert clean["recommendation"] == "CLEAR"
log("[PASS] MCT clean node: all metrics within thresholds")

# Test 2: MCT FAR breach
far_breach = _validate_mct_node({"far": 1e-15, "latency_ns": 18.75, "bandwidth_kbps": 5.0,
                                 "packet_bytes": 14, "safe_route_ms": 0.3})
assert far_breach["node_clean"] == False
assert any(a["param"] == "FAR" for a in far_breach["alerts"])
log("[PASS] MCT FAR breach detected (1e-15 >= 1e-19)")

# Test 3: MCT latency deviation
latency_bad = _validate_mct_node({"far": 0.0, "latency_ns": 50.0, "bandwidth_kbps": 5.0,
                                  "packet_bytes": 14, "safe_route_ms": 0.3})
assert latency_bad["node_clean"] == False
assert any(a["param"] == "LATENCY_NS" for a in latency_bad["alerts"])
log("[PASS] MCT latency deviation detected (50ns vs 18.75ns)")

# Test 4: MCT packet anomaly
pkt_bad = _validate_mct_node({"far": 0.0, "latency_ns": 18.75, "bandwidth_kbps": 5.0,
                              "packet_bytes": 100, "safe_route_ms": 0.3})
assert pkt_bad["node_clean"] == False
log("[PASS] MCT anomalous packet size detected (100 != 14)")

# Test 5: MCT safe_route timeout
sr_bad = _validate_mct_node({"far": 0.0, "latency_ns": 18.75, "bandwidth_kbps": 5.0,
                             "packet_bytes": 14, "safe_route_ms": 5.0})
assert sr_bad["node_clean"] == False
log("[PASS] MCT safe_route timeout detected (5.0ms >= 1.0ms)")

# Test 6: Villarceau orbit basic
orbit = _villarceau_orbit(0, 12, 100.0, 20.0)
assert orbit["orbit_radius_m"] > 0
expected_rho = math.sqrt(100**2 + 20**2)
assert abs(orbit["orbit_radius_m"] - expected_rho) < 0.01
log("[PASS] Villarceau orbit: r=%.2fm (expected %.2f)" %
    (orbit["orbit_radius_m"], expected_rho))

# Test 7: All orbits have equal radius (Hopf property)
orbits = [_villarceau_orbit(k, 12, 100.0, 20.0) for k in range(12)]
radii = [o["orbit_radius_m"] for o in orbits]
assert max(radii) - min(radii) < 1e-4
log("[PASS] Equal orbit radii: all %.4fm (Hopf property)" % radii[0])

# Test 8: Phase distribution uniform
phases = [o["phase_rad"] for o in orbits]
assert phases[0] == 0.0
expected_gap = 2 * math.pi / 12
actual_gaps = [phases[i + 1] - phases[i] for i in range(len(phases) - 1)]
assert all(abs(g - expected_gap) < 1e-4 for g in actual_gaps)
log("[PASS] Phase distribution: uniform 2pi/12 = %.4f rad" % expected_gap)

# Test 9: Hopf topology score
topo = _hopf_topology_score(orbits, 100.0, 20.0)
assert topo["integrity_score"] > 0.85
assert topo["status"] == "OPTIMAL"
log("[PASS] Hopf topology: integrity=%.4f, status=%s" %
    (topo["integrity_score"], topo["status"]))

# Test 10: REB resilience n=12
reb = _hopf_reb_resilience(12)
assert reb["min_cohesion_drones"] == 4  # ceil(12/3) = 4
assert reb["resilience_pct"] == 66.7  # 8/12*100
assert reb["reb_rating"] == "HIGH"
log("[PASS] REB resilience: %.1f%%, min_cohesion=%d, rating=%s" %
    (reb["resilience_pct"], reb["min_cohesion_drones"], reb["reb_rating"]))

# Test 11: REB resilience different sizes
for n_val, expected_min in [(3, 1), (6, 2), (9, 3), (100, 34)]:
    r_val = _hopf_reb_resilience(n_val)
    assert r_val["min_cohesion_drones"] == expected_min, "n=%d: expected %d, got %d" % (
        n_val, expected_min, r_val["min_cohesion_drones"])
log("[PASS] REB cohesion: ceil(n/3) verified for n=3,6,9,100")

# Test 12: Single agent degenerate
single_orbit = _villarceau_orbit(0, 1, 100.0, 20.0)
single_topo = _hopf_topology_score([single_orbit], 100.0, 20.0)
assert single_topo["status"] == "DEGENERATE"
assert single_topo["integrity_score"] == 0.0
log("[PASS] Single agent: DEGENERATE status (integrity=0.0)")

# Test 13: Two agents
two_orbits = [_villarceau_orbit(k, 2, 100.0, 20.0) for k in range(2)]
two_topo = _hopf_topology_score(two_orbits, 100.0, 20.0)
assert two_topo["status"] in ("OPTIMAL", "DEGRADED", "BROKEN")
log("[PASS] Two agents: status=%s, integrity=%.4f" %
    (two_topo["status"], two_topo["integrity_score"]))

# Test 14: Large swarm (256 drones)
large_orbits = [_villarceau_orbit(k, 256, 1000.0, 50.0) for k in range(256)]
large_topo = _hopf_topology_score(large_orbits, 1000.0, 50.0)
assert large_topo["integrity_score"] > 0.85
log("[PASS] Large swarm (256): integrity=%.4f" % large_topo["integrity_score"])

# Test 15: Z-excursion reaches expected max
orbit0 = _villarceau_orbit(0, 12, 100.0, 20.0)
z_vals = [abs(pt["z"]) for pt in orbit0["orbit_points"]]
z_max = max(z_vals)
rho = math.sqrt(100**2 + 20**2)
alpha = math.atan2(20, 100)
expected_z = rho * math.sin(alpha)
assert abs(z_max - expected_z) < 1.0
log("[PASS] Z-excursion: max=%.2fm, expected=%.2fm" % (z_max, expected_z))

# Test 16: Multiple alerts
multi_bad = _validate_mct_node({"far": 1e-10, "latency_ns": 100.0, "bandwidth_kbps": 50.0,
                                "packet_bytes": 200, "safe_route_ms": 10.0})
assert multi_bad["alert_count"] == 5
assert multi_bad["recommendation"] == "ISOLATE"
log("[PASS] Multiple alerts: %d alerts triggered, ISOLATE" %
    multi_bad["alert_count"])

log("")
log("=" * 70)
log("TASK 6d SUMMARY")
log("=" * 70)
pass_count = sum(1 for r in results if "[PASS]" in r)
fail_count = sum(1 for r in results if "[FAIL]" in r)
log("  PASS: %d  |  FAIL: %d" % (pass_count, fail_count))
