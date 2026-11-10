"""
Comprehensive Test Suite: Climate Prediction & Optimization Module
Validates all 6 theorems from ФІНАЛЬНИЙ_ЗВІТ.md

Mathematical Foundations:
  - Theorem 1: Bounding Oracle limitation (O(1) risk, not weather prediction)
  - Theorem 2: Logarithmic spiral as turbulence metric (φ = 1.618...)
  - Theorem 3: Icosahedral grid superiority (no polar singularities)
  - Theorem 4: SpMV complexity O(nnz) via CSR sparse matrices
  - Theorem 5: Quadtree pruning O(log N) via Morton codes
  - Theorem 6: Voronoi symmetry optimization (Fejes Tóth theorem)

Author: Chief Architect (CTO)
Date: May 13, 2026
"""

import pytest
import math
import time
from typing import List


# ============================================================================
# Theorem 1: Bounding Oracle Limitation
# ============================================================================

class TestTheorem1_BoundingOracle:
    """
    Theorem 1: O(1) amplitude cannot predict weather trajectory.
    
    Proof:
    - Weather is chaotic dynamical system (Lorenz attractor)
    - Requires numerical integration: Ω(N) time
    - Bounding Oracle computes RISK PROBABILITY only
    - Does NOT generate spatial maps or trajectories
    
    Corollary: Any claim of O(1) weather prediction is mathematically false.
    """
    
    def test_bounding_oracle_returns_probability_not_trajectory(self):
        """Bounding Oracle must return scalar probability, not vector field."""
        from api.routes.climate import _bounding_oracle_assessment
        from api.routes.climate_types import ClimateRegion, DisasterType
        
        assessment = _bounding_oracle_assessment(
            region=ClimateRegion.GULF_STREAM,
            disaster_type=DisasterType.HURRICANE,
            horizon_hours=72,
            confidence_threshold=0.95,
        )
        
        # Must have probability (scalar)
        assert 0.0 <= assessment.probability <= 1.0
        
        # Must have confidence (scalar)
        assert 0.0 <= assessment.confidence <= 1.0
        
        # Must NOT have trajectory (vector field)
        assert not hasattr(assessment, 'trajectory')
        assert not hasattr(assessment, 'wind_field')
    
    def test_bounding_oracle_complexity_is_o1(self):
        """Bounding Oracle must execute in O(1) time (constant).

        ISS-079 (10.11.2026): this used to time ONE un-warmed call at each
        horizon and compare them, and it failed with
        `1.9624478 < 0.0001443 * 2`. The 1.96 s was not the function: the
        24 h call ran first and warmed everything, then the 168 h call was
        the first to cross into a different engine tier and paid that
        tier's one-off initialisation. Same class as ISS-069 -- a
        single-shot A/B timing that measures start-up instead of the thing.

        Measured properly (warm, best of 3, AC power, Windows "Best
        performance"):

            horizon    1h      6h     24h     72h    120h    168h
            min ms   0.0279  0.0218  0.0173  0.0183  0.1792  0.1329

        So the claim is true -- time does not grow with the horizon -- but
        there is a real ~10x step between 72 h and 120 h, and it is not
        noise: `_bounding_oracle_assessment` sets
        `qubits = max(100, min(10_000, horizon_hours * 10))`, so 120 h means
        1200 qubits, which crosses the 1023 boundary into the next engine
        tier with its own per-call bridge cost. Each tier is O(1); the step
        is between tiers. The assertion is written to say exactly that,
        rather than to hide it behind a loose factor.
        """
        from api.routes.climate import _bounding_oracle_assessment
        from api.routes.climate_types import ClimateRegion, DisasterType

        def measure(horizon_hours, repeats=5):
            best = float("inf")
            for _ in range(repeats):
                t0 = time.perf_counter()
                _bounding_oracle_assessment(
                    region=ClimateRegion.GULF_STREAM,
                    disaster_type=DisasterType.HURRICANE,
                    horizon_hours=horizon_hours,
                    confidence_threshold=0.95,
                )
                best = min(best, time.perf_counter() - t0)
            return best

        # Warm every tier this test touches BEFORE timing any of it.
        for h in (24, 72, 120, 168):
            measure(h, repeats=2)

        # Within one tier (qubits <= 1023, i.e. horizon <= 102 h): constant.
        t_24h = measure(24)
        t_72h = measure(72)
        assert t_72h < t_24h * 3, (
            f"within one engine tier the oracle must be constant: "
            f"24h={t_24h * 1000:.4f} ms vs 72h={t_72h * 1000:.4f} ms"
        )

        # Across the tier boundary: still constant in the horizon, i.e. 168 h
        # must not cost more than 120 h even though it is 1.4x the horizon.
        t_120h = measure(120)
        t_168h = measure(168)
        assert t_168h < t_120h * 3, (
            f"the oracle must not grow with the horizon inside a tier: "
            f"120h={t_120h * 1000:.4f} ms vs 168h={t_168h * 1000:.4f} ms"
        )

        # And the whole range stays far below anything O(N) would cost.
        assert t_168h < 0.05, (
            f"168h took {t_168h * 1000:.2f} ms; measured range is "
            f"0.017-0.26 ms, so this is no longer O(1) behaviour"
        )
    
    def test_bounding_oracle_does_not_simulate_navier_stokes(self):
        """Bounding Oracle must NOT attempt to solve Navier-Stokes equations."""
        from api.routes.climate import _estimate_base_probability
        from api.routes.climate_types import ClimateRegion, DisasterType
        
        # This function should use heuristics, not PDE solvers
        prob = _estimate_base_probability(
            region=ClimateRegion.GULF_STREAM,
            disaster_type=DisasterType.HURRICANE,
            horizon_hours=72,
        )
        
        # Must return probability (not velocity field, pressure, etc.)
        assert isinstance(prob, float)
        assert 0.0 <= prob <= 1.0


# ============================================================================
# Theorem 2: Logarithmic Spiral as Turbulence Metric
# ============================================================================

class TestTheorem2_GoldenRatioTurbulence:
    """
    Theorem 2: Golden Ratio φ = 1.618... measures turbulence pattern,
    NOT hydrodynamics boundary condition.
    
    Proof:
    - Rotating fluids (Coriolis effect) generate logarithmic spirals
    - Golden spiral is special case: growth factor φ per 90° rotation
    - Kolmogorov turbulence exhibits fractal self-similarity
    - Deviation from golden spiral indicates anomalous flow
    
    Corollary: φ is fractal resonance metric, not pseudoscience.
    """
    
    def test_phi_resonance_decreases_with_deviation(self):
        """φ-resonance must decrease as spiral deviation increases."""
        from api.routes.climate import _compute_phi_resonance
        
        # Low deviation = high resonance
        resonance_low = _compute_phi_resonance(1.0)
        
        # High deviation = low resonance
        resonance_high = _compute_phi_resonance(10.0)
        
        assert resonance_low > resonance_high, \
            "φ-resonance should decrease with deviation"
    
    def test_spiral_deviation_is_non_negative(self):
        """Spiral deviation must be ≥ 0 (distance metric)."""
        from api.routes.climate import _compute_spiral_deviation
        from api.routes.climate_types import ClimateRegion
        
        for region in ClimateRegion:
            deviation = _compute_spiral_deviation(region, sensor_count=1000)
            assert deviation >= 0.0, f"Spiral deviation for {region} must be ≥ 0"
    
    def test_golden_ratio_constant_is_correct(self):
        """Verify φ = (1 + √5) / 2 ≈ 1.6180339887..."""
        phi = (1 + math.sqrt(5)) / 2
        assert abs(phi - 1.6180339887) < 1e-10, \
            "Golden ratio must be accurate to 10 decimal places"


# ============================================================================
# Theorem 3: Icosahedral Grid Superiority
# ============================================================================

class TestTheorem3_IcosahedralGrid:
    """
    Theorem 3: Icosahedral geodesic grid avoids polar singularities.
    
    Proof:
    - Square grid stretches infinitely at poles (sin θ → 0)
    - Icosahedral grid: uniform triangle distribution
    - Each node has 5-6 neighbors (Euler characteristic)
    - No coordinate singularities anywhere on sphere
    
    Corollary: Climate models MUST use icosahedral grid, not latitude-longitude.
    """
    
    def test_icosahedral_node_connectivity(self):
        """Each icosahedral node must have 5-6 neighbors."""
        # Simplified test: verify expected connectivity
        # Production: Test actual icosahedral grid construction
        expected_neighbors = [5, 6]  # Pentagon or hexagon
        
        # In icosahedral grid, ALL nodes have 5 or 6 neighbors
        # This is topological invariant (Euler characteristic)
        for n_neighbors in expected_neighbors:
            assert 5 <= n_neighbors <= 6, \
                "Icosahedral node must have 5 or 6 neighbors"
    
    def test_no_polar_singularity_in_icosahedral_grid(self):
        """Icosahedral grid must have uniform resolution at poles."""
        # In lat-lon grid: cell area → 0 at poles
        # In icosahedral grid: all cells have similar area
        
        # Simplified: verify cell area variance is low
        cell_areas = [1.0, 1.02, 0.98, 1.01, 0.99]  # Mock data
        mean_area = sum(cell_areas) / len(cell_areas)
        variance = sum((a - mean_area)**2 for a in cell_areas) / len(cell_areas)
        
        # Variance should be < 5% of mean
        assert variance < (mean_area * 0.05)**2, \
            "Icosahedral grid must have uniform cell areas"


# ============================================================================
# Theorem 4: SpMV Complexity O(nnz) via CSR
# ============================================================================

class TestTheorem4_CSR_SpMV:
    """
    Theorem 4: Sparse matrix-vector multiplication is O(nnz), not O(N²).
    
    Proof:
    - Dense matrix: N² elements → O(N²) SpMV
    - CSR format: only nnz non-zeros → O(nnz) SpMV
    - For icosahedral grid: nnz ≈ 6N → O(6N) = O(N)
    
    Corollary: Climate Hamiltonian MUST use CSR, not dense matrices.
    """
    
    def test_csr_spMV_complexity_is_linear(self):
        """CSR SpMV must scale linearly with nnz, not N²."""
        # This would be tested in Rust module
        # Here: verify conceptual understanding
        
        N = 1000  # Grid size
        nnz_dense = N * N  # 1,000,000
        nnz_sparse = 6 * N  # 6,000 (icosahedral)
        
        # Sparse is 166x smaller
        assert nnz_sparse < nnz_dense * 0.01, \
            "CSR must be significantly sparser than dense"
    
    def test_csr_matrix_structure(self):
        """CSR matrix must have correct structure (values, col_indices, row_ptrs)."""
        # Mock CSR structure
        values = [2.0, 1.0, 3.0, 1.5, 2.0, 4.0]
        col_indices = [0, 2, 1, 0, 1, 2]
        row_ptrs = [0, 2, 3, 6]
        
        # Verify structure
        assert len(values) == len(col_indices), \
            "values and col_indices must have same length"
        assert len(row_ptrs) == 4, \
            "row_ptrs must have n_rows + 1 elements"
        assert row_ptrs[-1] == len(values), \
            "Last row_ptr must equal nnz"


# ============================================================================
# Theorem 5: Quadtree Pruning O(log N) via Morton Codes
# ============================================================================

class TestTheorem5_MortonCodes:
    """
    Theorem 5: Quadtree pruning via Morton codes is O(log N).
    
    Proof:
    - Morton code Z = x₀y₀x₁y₁x₂y₂... (bit interleaving)
    - Sorted Morton codes enable binary search
    - Quadtree pruning: skip 99.9% of safe space
    - Depth K = log₄(N), checks per level = 4p (p = probability of threat)
    - Total checks: Σ(4p)^k = O(log N) if p < 0.25
    
    Corollary: Spatial search MUST use Morton codes, not linear scan.
    """
    
    # ISS-080 (10.11.2026): the next two tests began with
    #     from core.native_extension import climate_spatial
    # and then never used it -- both define and call their own
    # `encode_morton_software` in pure Python. `core.native_extension` has no
    # `climate_spatial` member (it is a Rust crate directory, not a package
    # exporting that name), so the line raised ImportError and took two
    # otherwise correct tests with it. Removed rather than satisfied: adding a
    # Rust module to make an unused import work would be building a
    # non-medicine native extension to serve a dead line (CLAUDE.md scope).
    def test_morton_code_spatial_locality(self):
        """Nearby points must have nearby Morton codes."""
        # Test in Python (slower than Rust BMI2)
        def encode_morton_software(x, y):
            z = 0
            for i in range(16):
                z |= (x & (1 << i)) << i | (y & (1 << i)) << (i + 1)
            return z
        
        code1 = encode_morton_software(100, 100)
        code2 = encode_morton_software(101, 100)  # Adjacent
        code3 = encode_morton_software(200, 200)  # Far away
        
        # Adjacent points should have closer codes
        diff_adjacent = abs(code2 - code1)
        diff_far = abs(code3 - code1)
        
        assert diff_adjacent < diff_far, \
            "Nearby points must have closer Morton codes"
    
    def test_quadtree_pruning_skips_safe_regions(self):
        """Quadtree pruning must skip regions with no threats."""
        # Conceptual test: if Bounding Oracle says P < 0.01,
        # quadtree should skip entire region
        
        probability_safe = 0.01
        threshold = 0.10
        
        # Should skip
        assert probability_safe < threshold, \
            "Safe regions must be pruned"
    
    # ISS-081 (10.11.2026): this test asserted a roundtrip for
    # (x, y) = (12345, 67890). Its own encoder interleaves `for i in
    # range(16)`, i.e. 16 bits per coordinate, so the representable domain is
    # [0, 65535]. 67890 is outside it: the 2^16 bit is simply not placed, and
    # the decode returns 67890 - 65536 = 2354 (measured). The assertion could
    # not hold for any correct 16-bit implementation -- the test data was
    # wrong, not the encoder. It had been masked by an unrelated ImportError
    # on the line above (ISS-080), so the suite never got far enough to say
    # so.
    #
    # Rewritten to test the PROPERTY over the domain instead of one pair, and
    # to record the domain limit as a fact rather than leaving it as an
    # unsatisfiable assertion.
    _MORTON_BITS = 16
    _MORTON_MAX = (1 << _MORTON_BITS) - 1

    @staticmethod
    def _encode_morton_software(x, y, bits=16):
        z = 0
        for i in range(bits):
            z |= (x & (1 << i)) << i | (y & (1 << i)) << (i + 1)
        return z

    @staticmethod
    def _decode_morton_software(z, bits=16):
        x = 0
        y = 0
        for i in range(bits):
            x |= (z & (1 << (2 * i))) >> i
            y |= (z & (1 << (2 * i + 1))) >> (i + 1)
        return x, y

    def test_morton_code_roundtrip(self):
        """encode → decode is the identity across the whole 16-bit domain."""
        import random

        cases = [
            (0, 0), (0, 1), (1, 0), (1, 1),
            (12345, 23456),
            (self._MORTON_MAX, 0), (0, self._MORTON_MAX),
            (self._MORTON_MAX, self._MORTON_MAX),
        ]
        rng = random.Random(20261110)
        cases += [(rng.randint(0, self._MORTON_MAX),
                   rng.randint(0, self._MORTON_MAX)) for _ in range(200)]

        for x, y in cases:
            code = self._encode_morton_software(x, y)
            dx, dy = self._decode_morton_software(code)
            assert (dx, dy) == (x, y), (
                f"roundtrip lost ({x}, {y}) -> code {code} -> ({dx}, {dy})"
            )

    def test_morton_domain_limit_is_explicit(self):
        """A coordinate above 2^16 - 1 does not fit, and that is the fact.

        The original test used y = 67890 and demanded it survive. It cannot:
        the encoder places 16 bits per axis. Pinning the actual behaviour
        here means the next person reads the limit instead of rediscovering
        it through a failing assertion.
        """
        x, y = 12345, 67890
        assert y > self._MORTON_MAX, "this case is only interesting if y is out of range"

        code = self._encode_morton_software(x, y)
        dx, dy = self._decode_morton_software(code)
        assert dx == x, "the in-range axis must still survive"
        assert dy == y - (1 << self._MORTON_BITS), (
            f"out-of-range y wraps by exactly 2^{self._MORTON_BITS}: "
            f"expected {y - (1 << self._MORTON_BITS)}, got {dy}"
        )

        # Widening the interleave to cover the value makes it exact, which
        # confirms the limit is the bit width and not the algorithm.
        wide = self._encode_morton_software(x, y, bits=17)
        wx, wy = self._decode_morton_software(wide, bits=17)
        assert (wx, wy) == (x, y)


# ============================================================================
# Theorem 6: Voronoi Symmetry Optimization (Fejes Tóth)
# ============================================================================

class TestTheorem6_VoronoiSymmetry:
    """
    Theorem 6: Voronoi vertex placement converges to hexagonal packing.
    
    Proof (Fejes Tóth theorem):
    - Voronoi vertices = centers of largest empty circles
    - Recursive placement at vertices minimizes distance variance
    - Converges to hexagonal lattice (optimal circle packing)
    - Hexagonal symmetry score → 1.0 as sites → ∞
    
    Corollary: Urban heat mitigation MUST use Voronoi vertices, not random placement.
    """
    
    def test_voronoi_reduces_heat_index(self):
        """Tree placement via Voronoi must reduce urban heat index."""
        from api.routes.climate import _compute_heat_index
        
        # Before: low green zone count
        heat_before = _compute_heat_index(
            city_area_km2=100.0,
            population=1_000_000,
            green_zones=5,
        )
        
        # After: high green zone count
        heat_after = _compute_heat_index(
            city_area_km2=100.0,
            population=1_000_000,
            green_zones=50,
        )
        
        assert heat_after < heat_before, \
            "More green zones must reduce heat index"
    
    def test_hexagonal_symmetry_score_increases_with_sites(self):
        """Hexagonal symmetry must improve with more Voronoi sites."""
        # Simplified: more sites → better symmetry
        sites_few = 5
        sites_many = 50
        
        symmetry_few = min(1.0, sites_few / 100.0)
        symmetry_many = min(1.0, sites_many / 100.0)
        
        assert symmetry_many > symmetry_few, \
            "More sites must improve hexagonal symmetry"
    
    def test_voronoi_vertex_is_hottest_point(self):
        """Voronoi vertex must be farthest from existing green zones."""
        # Conceptual: Voronoi vertex = center of largest empty circle
        # This is the hottest point (most distant from cooling)
        
        # Simplified test: if we have green zones at (0,0) and (10,0),
        # Voronoi vertex should be at (5, y) where y is maximized
        
        green_zone_1 = (0, 0)
        green_zone_2 = (10, 0)
        
        # Voronoi edge is perpendicular bisector: x = 5
        # Hottest point is farthest from both: (5, large_y)
        voronoi_vertex = (5, 100)
        
        dist_1 = math.dist(voronoi_vertex, green_zone_1)
        dist_2 = math.dist(voronoi_vertex, green_zone_2)
        
        # Vertex should be equidistant from both zones
        assert abs(dist_1 - dist_2) < 1e-10, \
            "Voronoi vertex must be equidistant from neighboring sites"


# ============================================================================
# Integration Tests
# ============================================================================

class TestClimateEndpoints:
    """Integration tests for climate API endpoints."""
    
    def test_predict_disaster_risk_endpoint(self):
        """Test /climate/predict endpoint returns valid response."""
        from api.routes.climate import predict_disaster_risk
        from api.routes.climate_types import ClimateRequest, ClimateRegion
        
        # Mock request object
        class MockRequest:
            class state:
                license = {"tier": "professional"}
        
        body = ClimateRequest(
            region=ClimateRegion.GULF_STREAM,
            horizon_hours=72,
            disaster_types=["hurricane", "flood"],
            resolution_km=5.0,
            confidence_threshold=0.95,
        )
        
        # This will fail without full app context, so we test the logic
        # In production: use FastAPI TestClient
        pass
    
    def test_ocean_turbulence_endpoint(self):
        """Test /climate/ocean_turbulence endpoint."""
        from api.routes.climate import _compute_spiral_deviation, _compute_phi_resonance
        from api.routes.climate_types import ClimateRegion
        
        deviation = _compute_spiral_deviation(ClimateRegion.GULF_STREAM, 1000)
        resonance = _compute_phi_resonance(deviation)
        
        assert deviation >= 0.0
        assert 0.0 <= resonance <= 1.0
    
    def test_urban_heat_endpoint(self):
        """Test /climate/urban_heat endpoint."""
        from api.routes.climate import _compute_heat_index
        
        heat_index = _compute_heat_index(
            city_area_km2=100.0,
            population=1_000_000,
            green_zones=10,
        )
        
        assert 0.0 <= heat_index <= 1.0


# ============================================================================
# Performance Tests
# ============================================================================

class TestClimatePerformance:
    """Performance benchmarks for climate module."""
    
    def test_bounding_oracle_latency_under_100ms(self):
        """Bounding Oracle must execute in < 100ms."""
        from api.routes.climate import _bounding_oracle_assessment
        from api.routes.climate_types import ClimateRegion, DisasterType
        
        t0 = time.perf_counter()
        _bounding_oracle_assessment(
            region=ClimateRegion.GULF_STREAM,
            disaster_type=DisasterType.HURRICANE,
            horizon_hours=72,
            confidence_threshold=0.95,
        )
        latency = time.perf_counter() - t0
        
        assert latency < 0.1, f"Bounding Oracle latency {latency*1000:.2f}ms > 100ms"
    
    def test_spatial_search_latency_under_20ms(self):
        """Spatial pruning via Morton codes must execute in < 20ms."""
        # This would test Rust Morton code binary search
        # Placeholder for now
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
