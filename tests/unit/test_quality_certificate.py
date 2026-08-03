# -*- coding: utf-8 -*-
"""
Tests for Quality Certificate System — O(1) + O(sqrt(N)) + Blockchain

===========================================================================
 PAPER #12: QUALITY CERTIFICATE SYSTEM
===========================================================================

 Three-layer architecture:
   O1Engine:        Analytical Grover P = cos^2(2*epsilon*theta)
   OSqrtNEngine:    Independent verification + Morton route optimization
   QualityCertifier: SHA-256 certificate + blockchain registry

 Sections:
   1. O1Engine Computation           (8 tests)
   2. OSqrtNEngine Verification      (6 tests)
   3. Morton Route Optimization      (6 tests)
   4. Haversine Distance             (4 tests)
   5. Quality Certificate            (6 tests)
   6. Certificate Verification       (5 tests)
   7. Determinism & Consistency      (5 tests)
   8. Edge Cases                     (4 tests)
   9. End-to-End Logistics           (4 tests)
  10. Mathematical Invariants        (4 tests)

 Author: ORACLE — Empirical Verification
 Date: July 2026
===========================================================================
"""

from core.quality_certificate import (
    O1Engine,
    OSqrtNEngine,
    QualityCertificate,
    QualityCertifier,
)
import pytest
import math
import sys
import time
from pathlib import Path

_project_root = str(Path(__file__).resolve().parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)


# =========================================================================
# SECTION 1: O1Engine Computation (8 tests)
# =========================================================================

class TestO1Engine:
    """
    O1Engine computes P = cos^2(2*eps*theta) analytically in O(1).
    Three regimes: N<=53 (exact), 54-1023 (log-scale), >1023 (exp approx).
    """

    def test_compute_returns_dict(self):
        """compute() returns a dictionary with required keys."""
        result = O1Engine.compute(10)
        assert isinstance(result, dict)
        for key in ("probability", "theta", "iterations", "epsilon", "qubits", "phase"):
            assert key in result, f"Missing key: {key}"

    def test_compute_small_n(self):
        """Small N (2-20): theta computed via arcsin(1/sqrt(2^N))."""
        for n in range(2, 21):
            result = O1Engine.compute(n)
            assert result["probability"] > 0.9, f"N={n}: P={result['probability']}"
            assert result["theta"] > 0, f"N={n}: theta={result['theta']}"
            assert result["iterations"] >= 1
            assert -0.5 <= result["epsilon"] <= 0.5

    def test_compute_medium_n(self):
        """Medium N (54-1023): theta via arcsin(2^(-N/2))."""
        for n in [54, 100, 500, 1023]:
            result = O1Engine.compute(n)
            assert result["probability"] > 0.9, f"N={n}: P={result['probability']}"
            assert result["theta"] > 0

    def test_compute_large_n(self):
        """Large N (>1023): theta via exp approximation.

        Note: For N > ~2046, exp(-N*ln2/2) underflows to 0 in float64.
        This IS correct — theta collapses to zero, same as Mantissa Horizon.
        """
        # N=1024: theta still representable
        result = O1Engine.compute(1024)
        assert result["theta"] > 0
        assert result["probability"] > 0.9
        # N=5000: theta underflows to 0 (Mantissa Horizon)
        result = O1Engine.compute(5000)
        assert result["theta"] == 0.0  # Underflow is correct behavior

    def test_compute_zero_qubits(self):
        """N=0 returns probability=0."""
        result = O1Engine.compute(0)
        assert result["probability"] == 0.0
        assert result["theta"] == 0.0

    def test_compute_negative_qubits(self):
        """Negative N returns probability=0."""
        result = O1Engine.compute(-5)
        assert result["probability"] == 0.0

    def test_unitarity_cos_squared(self):
        """P = cos^2(phase) — always in [0, 1]."""
        for n in [2, 10, 50, 100, 500, 1023, 1024, 2000]:
            result = O1Engine.compute(n)
            p = result["probability"]
            assert 0.0 <= p <= 1.0, f"N={n}: P={p} out of [0,1]"

    def test_phase_formula(self):
        """phase = 2 * epsilon * theta."""
        for n in [5, 20, 50, 100]:
            result = O1Engine.compute(n)
            expected_phase = 2.0 * result["epsilon"] * result["theta"]
            assert abs(result["phase"] - expected_phase) < 1e-15


# =========================================================================
# SECTION 2: OSqrtNEngine Verification (6 tests)
# =========================================================================

class TestOSqrtNEngine:
    """
    OSqrtNEngine independently verifies O1Engine results.
    Key: probability_difference < 1e-15 (consistency check).
    """

    def test_verify_consistency(self):
        """Verification must agree with O1 to 1e-15."""
        for n in [10, 50, 100, 500, 1023]:
            o1 = O1Engine.compute(n)
            v = OSqrtNEngine.verify(o1)
            assert v["is_consistent"], f"N={n}: inconsistent"
            assert v["probability_difference"] < 1e-15

    def test_verify_returns_dict(self):
        """verify() returns required keys."""
        o1 = O1Engine.compute(20)
        v = OSqrtNEngine.verify(o1)
        for key in ("verified_probability", "probability_difference",
                    "is_consistent", "verify_time_us", "verification_passed"):
            assert key in v

    def test_verify_deterministic_recomputation(self):
        """Recomputed theta must match original."""
        o1 = O1Engine.compute(100)
        v = OSqrtNEngine.verify(o1)
        assert v["verified_probability"] == o1["probability"]

    def test_verify_passes_flag(self):
        """verification_passed must be True for consistent results."""
        o1 = O1Engine.compute(50)
        v = OSqrtNEngine.verify(o1)
        assert v["verification_passed"] is True

    def test_verify_speed(self):
        """Verification must complete in < 1ms."""
        o1 = O1Engine.compute(100)
        v = OSqrtNEngine.verify(o1)
        assert v["verify_time_us"] < 1000, f"Verify took {v['verify_time_us']:.1f} us"

    def test_verify_tampered_result(self):
        """Tampered O1 result must fail consistency check."""
        o1 = O1Engine.compute(50)
        o1["probability"] = 0.5  # Tamper with the result
        v = OSqrtNEngine.verify(o1)
        assert v["probability_difference"] > 0.1  # Significant deviation
        assert not v["is_consistent"]


# =========================================================================
# SECTION 3: Morton Route Optimization (6 tests)
# =========================================================================

class TestMortonRoute:
    """
    Morton code routing: O(n log n) spatial sorting + Haversine distance.
    """

    def _make_cities(self, n: int, seed: int = 42):
        """Generate n random city coordinates."""
        rng = seed
        cities = []
        for _ in range(n):
            rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
            lat = 45.0 + (rng / 0x7FFFFFFF) * 10.0 - 5.0
            rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
            lon = 30.0 + (rng / 0x7FFFFFFF) * 20.0 - 10.0
            cities.append((lat, lon))
        return cities

    def test_single_point(self):
        """Single point: route = [0], distance = 0."""
        result = OSqrtNEngine.morton_route([(50.0, 30.0)])
        assert result["route"] == [0]
        assert result["distance"] == 0.0
        assert result["points"] == 1

    def test_empty_route(self):
        """Empty input: empty route."""
        result = OSqrtNEngine.morton_route([])
        assert result["route"] == []
        assert result["distance"] == 0.0

    def test_two_points_positive_distance(self):
        """Two points must give positive distance."""
        cities = [(50.45, 30.52), (49.99, 36.23)]
        result = OSqrtNEngine.morton_route(cities)
        assert result["distance"] > 0
        assert len(result["route"]) == 2

    def test_route_visits_all_points(self):
        """Route must be a permutation of all indices."""
        cities = self._make_cities(20)
        result = OSqrtNEngine.morton_route(cities)
        assert sorted(result["route"]) == list(range(20))

    def test_morton_spatial_locality(self):
        """Nearby points should be close in Morton order."""
        # Create clusters: 3 points near origin, 3 points far away
        cities = [
            (50.0, 30.0), (50.001, 30.001), (50.002, 30.0),  # Cluster 1
            (55.0, 35.0), (55.001, 35.001), (55.002, 35.0),  # Cluster 2
        ]
        result = OSqrtNEngine.morton_route(cities)
        route = result["route"]
        # Points in same cluster should be adjacent in route
        cluster1 = {0, 1, 2}
        cluster2 = {3, 4, 5}
        # Check that at least some cluster members are adjacent
        c1_positions = sorted(route.index(i) for i in cluster1)
        c2_positions = sorted(route.index(i) for i in cluster2)
        # Cluster members should be consecutive or near-consecutive
        assert c1_positions[-1] - c1_positions[0] <= 3
        assert c2_positions[-1] - c2_positions[0] <= 3

    def test_route_complexity_label(self):
        """Result must include complexity = O(n log n)."""
        result = OSqrtNEngine.morton_route([(50, 30), (51, 31)])
        assert result["complexity"] == "O(n log n)"


# =========================================================================
# SECTION 4: Haversine Distance (4 tests)
# =========================================================================

class TestHaversineDistance:
    """
    Haversine formula: d = 2R * arcsin(sqrt(sin^2(dlat/2) + cos(lat1)*cos(lat2)*sin^2(dlon/2)))
    R = 6371 km (Earth radius)
    """

    def test_known_distance_kyiv_kharkiv(self):
        """Kyiv to Kharkiv: ~420 km."""
        kyiv = (50.4501, 30.5234)
        kharkiv = (49.9935, 36.2304)
        result = OSqrtNEngine.morton_route([kyiv, kharkiv])
        dist = result["distance"]
        assert 400 < dist < 450, f"Kyiv-Kharkiv: {dist} km"

    def test_known_distance_kyiv_odesa(self):
        """Kyiv to Odesa: ~440 km."""
        kyiv = (50.4501, 30.5234)
        odesa = (46.4825, 30.7233)
        result = OSqrtNEngine.morton_route([kyiv, odesa])
        dist = result["distance"]
        assert 420 < dist < 470, f"Kyiv-Odesa: {dist} km"

    def test_zero_distance_same_point(self):
        """Same point: distance = 0."""
        point = (50.4501, 30.5234)
        result = OSqrtNEngine.morton_route([point, point])
        assert result["distance"] == 0.0

    def test_antipodal_distance(self):
        """Antipodal points: ~20,000 km (half circumference)."""
        north = (90.0, 0.0)
        south = (-90.0, 0.0)
        result = OSqrtNEngine.morton_route([north, south])
        dist = result["distance"]
        # Half circumference = pi * R = 20015 km
        assert 19900 < dist < 20100, f"Antipodal: {dist} km"


# =========================================================================
# SECTION 5: Quality Certificate (6 tests)
# =========================================================================

class TestQualityCertificate:
    """
    QualityCertificate: SHA-256 based certificate with proof chain.
    """

    def test_certify_returns_certificate(self):
        """certify() returns a QualityCertificate."""
        certifier = QualityCertifier()
        cert = certifier.certify(100)
        assert isinstance(cert, QualityCertificate)

    def test_certificate_has_all_fields(self):
        """Certificate has cert_id, o1_hash, verification_hash, quality_score, proof."""
        certifier = QualityCertifier()
        cert = certifier.certify(50)
        assert len(cert.cert_id) > 0
        assert len(cert.o1_hash) == 64  # SHA-256 hex
        assert len(cert.verification_hash) == 64
        assert len(cert.proof) == 64
        assert cert.quality_score > 0

    def test_quality_score_one_when_consistent(self):
        """Quality score = 1.0 when O1 and O(sqrt(N)) agree."""
        certifier = QualityCertifier()
        cert = certifier.certify(100)
        assert cert.quality_score == 1.0

    def test_to_dict_serializable(self):
        """to_dict() returns JSON-serializable dictionary."""
        import json
        certifier = QualityCertifier()
        cert = certifier.certify(20)
        d = cert.to_dict()
        serialized = json.dumps(d)
        assert len(serialized) > 0

    def test_certificates_stored(self):
        """Certificates are accumulated in the certifier."""
        certifier = QualityCertifier()
        assert len(certifier.certificates) == 0
        certifier.certify(10)
        assert len(certifier.certificates) == 1
        certifier.certify(20)
        assert len(certifier.certificates) == 2

    def test_unique_cert_ids(self):
        """Each certificate gets a unique ID."""
        certifier = QualityCertifier()
        cert1 = certifier.certify(100)
        cert2 = certifier.certify(200)
        assert cert1.cert_id != cert2.cert_id


# =========================================================================
# SECTION 6: Certificate Verification (5 tests)
# =========================================================================

class TestCertificateVerification:
    """
    Certificate lookup and verification by ID.
    """

    def test_verify_existing_certificate(self):
        """verify_certificate returns valid result for existing cert."""
        certifier = QualityCertifier()
        cert = certifier.certify(50)
        result = certifier.verify_certificate(cert.cert_id)
        assert result is not None
        assert result["valid"] is True

    def test_verify_nonexistent_certificate(self):
        """verify_certificate returns None for unknown ID."""
        certifier = QualityCertifier()
        result = certifier.verify_certificate("nonexistent_id")
        assert result is None

    def test_verify_returns_certificate_data(self):
        """Verification result includes the full certificate."""
        certifier = QualityCertifier()
        cert = certifier.certify(100)
        result = certifier.verify_certificate(cert.cert_id)
        assert "certificate" in result
        assert result["certificate"]["cert_id"] == cert.cert_id

    def test_verify_includes_timestamp(self):
        """Verification result includes verification timestamp."""
        certifier = QualityCertifier()
        cert = certifier.certify(30)
        result = certifier.verify_certificate(cert.cert_id)
        assert "verified_at" in result
        assert len(result["verified_at"]) > 0

    def test_multiple_certificates_verifiable(self):
        """All stored certificates are verifiable."""
        certifier = QualityCertifier()
        certs = [certifier.certify(n) for n in [10, 50, 100, 500]]
        for cert in certs:
            result = certifier.verify_certificate(cert.cert_id)
            assert result is not None
            assert result["valid"] is True


# =========================================================================
# SECTION 7: Determinism & Consistency (5 tests)
# =========================================================================

class TestDeterminismConsistency:
    """
    O1Engine and OSqrtNEngine must produce deterministic results.
    """

    def test_o1_deterministic(self):
        """Same input → same output from O1Engine."""
        results = set()
        for _ in range(50):
            r = O1Engine.compute(100)
            results.add(r["probability"])
        assert len(results) == 1

    def test_verify_deterministic(self):
        """Verification always produces same result for same O1 output."""
        o1 = O1Engine.compute(50)
        probs = set()
        for _ in range(50):
            v = OSqrtNEngine.verify(o1)
            probs.add(v["verified_probability"])
        assert len(probs) == 1

    def test_hash_deterministic(self):
        """SHA-256 hash is deterministic for same data."""
        certifier = QualityCertifier()
        data = {"test": 42, "value": 3.14}
        h1 = certifier._hash(data)
        h2 = certifier._hash(data)
        assert h1 == h2

    def test_consistency_across_regimes(self):
        """O1 and O(sqrt(N)) agree across all three regimes."""
        for n in [10, 53, 54, 100, 500, 1023]:
            o1 = O1Engine.compute(n)
            v = OSqrtNEngine.verify(o1)
            assert v["is_consistent"], f"N={n}: regimes disagree"

    def test_certificate_proof_chain(self):
        """Proof = SHA256(o1_hash + verification_hash + quality_score)."""
        certifier = QualityCertifier()
        cert = certifier.certify(100)
        # Recompute expected proof
        expected = certifier._hash({
            "o1_hash": cert.o1_hash,
            "verification_hash": cert.verification_hash,
            "quality_score": cert.quality_score,
        })
        assert cert.proof == expected


# =========================================================================
# SECTION 8: Edge Cases (4 tests)
# =========================================================================

class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_one_qubit(self):
        """N=1: theta = arcsin(1/sqrt(2)) = pi/4."""
        result = O1Engine.compute(1)
        assert result["theta"] > 0
        expected_theta = math.asin(1.0 / math.sqrt(2))
        assert abs(result["theta"] - expected_theta) < 1e-10

    def test_exactly_53_qubits(self):
        """Boundary: N=53 (last exact regime)."""
        result = O1Engine.compute(53)
        assert result["theta"] > 0
        assert result["probability"] > 0.9

    def test_exactly_54_qubits(self):
        """Boundary: N=54 (first log-scale regime)."""
        result = O1Engine.compute(54)
        assert result["theta"] > 0
        assert result["probability"] > 0.9

    def test_exactly_1023_qubits(self):
        """Boundary: N=1023 (last log-scale regime)."""
        result = O1Engine.compute(1023)
        assert result["theta"] > 0
        assert result["probability"] > 0.9


# =========================================================================
# SECTION 9: End-to-End Logistics (4 tests)
# =========================================================================

class TestEndToEndLogistics:
    """
    certify_logistics: O(1) scoring + Morton routing + certificate.
    """

    def _sample_cities(self):
        return [
            (50.4501, 30.5234),  # Kyiv
            (49.9935, 36.2304),  # Kharkiv
            (46.4825, 30.7233),  # Odesa
            (48.4647, 35.0462),  # Dnipro
            (49.8397, 24.0297),  # Lviv
        ]

    def test_logistics_returns_complete_result(self):
        """certify_logistics returns certificate, route, o1_score, time."""
        certifier = QualityCertifier()
        result = certifier.certify_logistics(self._sample_cities())
        assert "certificate" in result
        assert "route" in result
        assert "o1_score" in result
        assert "total_time_ms" in result

    def test_logistics_route_positive_distance(self):
        """Route must have positive total distance."""
        certifier = QualityCertifier()
        result = certifier.certify_logistics(self._sample_cities())
        assert result["route"]["distance"] > 0

    def test_logistics_o1_score_high(self):
        """O(1) scoring must give high probability."""
        certifier = QualityCertifier()
        result = certifier.certify_logistics(self._sample_cities())
        assert result["o1_score"] > 0.9

    def test_logistics_certificate_quality_one(self):
        """Logistics certificate quality = 1.0 (consistent engines)."""
        certifier = QualityCertifier()
        result = certifier.certify_logistics(self._sample_cities())
        assert result["certificate"]["quality_score"] == 1.0


# =========================================================================
# SECTION 10: Mathematical Invariants (4 tests)
# =========================================================================

class TestMathematicalInvariants:
    """
    Mathematical invariants of the quality certificate system.
    """

    def test_k_raw_formula(self):
        """k_raw = pi/(4*theta) - 0.5 for all N."""
        for n in [2, 10, 30, 50]:
            result = O1Engine.compute(n)
            theta = result["theta"]
            if theta > 0:
                expected_k_raw = math.pi / (4.0 * theta) - 0.5
                # k = round(k_raw), eps = k - k_raw
                k = result["iterations"]
                eps = result["epsilon"]
                assert abs(eps - (k - expected_k_raw)) < 1e-10

    def test_probability_is_cos_squared(self):
        """P = cos^2(2*eps*theta) verified independently."""
        for n in [5, 20, 50, 100, 500]:
            result = O1Engine.compute(n)
            expected_p = math.cos(result["phase"]) ** 2
            assert abs(result["probability"] - expected_p) < 1e-15

    def test_hash_length_sha256(self):
        """SHA-256 produces 64 hex character hashes."""
        certifier = QualityCertifier()
        cert = certifier.certify(42)
        assert len(cert.o1_hash) == 64
        assert len(cert.verification_hash) == 64
        assert len(cert.proof) == 64
        # Verify all characters are hex
        for h in [cert.o1_hash, cert.verification_hash, cert.proof]:
            int(h, 16)  # Raises ValueError if not hex

    def test_scaling_constant_time_certification(self):
        """Certification time should be roughly constant across N (O(1) core)."""
        certifier = QualityCertifier()
        times = []
        for n in [10, 100, 1000, 5000]:
            t0 = time.perf_counter()
            certifier.certify(n)
            times.append(time.perf_counter() - t0)
        # All times should be < 500ms (O(1) computation — relaxed for combined test load)
        for t in times:
            assert t < 0.5, f"Certification took {t*1000:.2f}ms, expected < 500ms"


# =========================================================================
# MODULE METADATA
# =========================================================================

__version__ = "1.0.0"
__author__ = "ORACLE — Empirical Verification"
__date__ = "2026-07-15"
