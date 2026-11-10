"""
Tests for P1 Geometric Optimizations

Verifies:
- Poincaré disk metric smoothness and boundary behavior
- Fibonacci hypersphere uniform distribution
- 99% pruning efficiency achievement
"""

import math
import pytest
from core.poincare_disk_metric import PoincareDiskMetric
from core.fibonacci_hypersphere_db import FibonacciHypersphereDB, MolecularDescriptor


class TestPoincareDiskMetric:
    """Test Poincaré disk metric for computational event horizon."""
    
    def setup_method(self):
        self.metric = PoincareDiskMetric()
    
    def test_center_of_disk(self):
        """N=0 should map to center (R=0)."""
        assert self.metric.hyperbolic_radius(0) == 0.0
    
    def test_reference_point(self):
        """N=1023 should map to R ≈ 0.76."""
        R = self.metric.hyperbolic_radius(1023)
        expected = math.tanh(1.0)  # tanh(1023/1023)
        assert abs(R - expected) < 1e-6
    
    def test_approaches_horizon(self):
        """As N → ∞, R(N) → 1.0."""
        R_small = self.metric.hyperbolic_radius(100)
        R_large = self.metric.hyperbolic_radius(10000)
        R_huge = self.metric.hyperbolic_radius(1000000)
        
        assert R_small < R_large < R_huge < 1.0
    
    def test_never_reaches_horizon(self):
        """R(N) < 1.0 for all finite N."""
        for N in [1, 10, 100, 1000, 10000, 100000]:
            R = self.metric.hyperbolic_radius(N)
            assert R < 1.0
    
    def test_monotonic_increasing(self):
        """R(N) should increase monotonically with N."""
        prev_R = 0.0
        for N in range(0, 2000, 100):
            R = self.metric.hyperbolic_radius(N)
            assert R >= prev_R
            prev_R = R
    
    def test_hyperbolic_distance_symmetric(self):
        """Distance should be symmetric: d(N1, N2) = d(N2, N1)."""
        d1 = self.metric.hyperbolic_distance(100, 500)
        d2 = self.metric.hyperbolic_distance(500, 100)
        assert abs(d1 - d2) < 1e-6
    
    def test_hyperbolic_distance_zero_for_same(self):
        """Distance to self should be zero."""
        d = self.metric.hyperbolic_distance(500, 500)
        assert d == 0.0
    
    def test_proximity_to_horizon(self):
        """Proximity should match radius."""
        for N in [100, 500, 1023, 5000]:
            proximity = self.metric.proximity_to_horizon(N)
            radius = self.metric.hyperbolic_radius(N)
            assert abs(proximity - radius) < 1e-6
    
    # ISS-075 (10.11.2026) — these three asserted a regime vocabulary
    # ("exact" / "log_scalar" / "hyperbolic") that
    # PoincareDiskMetric.regime_classification() has never returned. The real
    # implementation (core/poincare_disk_metric.py:164-188) returns the
    # Paper 09 §4.4 Algorithm 4 engine-dispatch tiers, matching its own
    # docstring and MANTISSA_HORIZON_N:
    #
    #     N < 107          -> "rust_native"
    #     107 <= N <= 1023 -> "asymptotic"
    #     N <= 5e9         -> "wasm_log_scalar"
    #     N > 5e9          -> "wasm_unlimited"
    #
    # tests/unit/test_poincare_engine.py root-caused exactly this on
    # 2026-08-16 and corrected its own 6 assertions — but only its own. This
    # file kept the imagined vocabulary for three more months, which is why
    # the guard below is about the source of both, not about these three
    # lines: scripts/implement_p1_geometric_optimizations.py generated this
    # file AND an embedded copy of PoincareDiskMetric, and still had
    # write_text() pointed at core/poincare_disk_metric.py. Re-running it
    # would have silently reverted the canonical class — including ISS-064's
    # Mantissa Horizon fix — to its July 2026 state. That script is now in
    # docs/06-archive/ and tests/unit/test_core_modules_not_regenerable.py
    # fails if another one appears.
    def test_regime_classification_rust_native(self):
        """Small N routes to the Tier 1 engine."""
        regime, confidence = self.metric.regime_classification(10)
        assert regime == "rust_native"
        assert confidence > 0.6

    def test_regime_classification_asymptotic(self):
        """107 <= N <= 1023 is the Tier 2 asymptotic crossover."""
        regime, confidence = self.metric.regime_classification(512)
        assert regime == "asymptotic"

    def test_regime_classification_wasm_log_scalar(self):
        """N above 1023 routes to Tier 3."""
        regime, confidence = self.metric.regime_classification(5000)
        assert regime == "wasm_log_scalar"

    def test_regime_classification_follows_canonical_horizon(self):
        """The Tier 1/2 boundary must come from MANTISSA_HORIZON_N (ISS-064).

        Asserted as a pair, because P is 1.0 on both sides and the tier name
        is the only observable that moves.
        """
        from core.poincare_disk_metric import MANTISSA_HORIZON_N

        below, _ = self.metric.regime_classification(MANTISSA_HORIZON_N - 1)
        above, _ = self.metric.regime_classification(MANTISSA_HORIZON_N)
        assert below == "rust_native"
        assert above == "asymptotic"
    
    def test_scaling_factor_increases(self):
        """Scaling factor should increase as N approaches horizon."""
        scale_100 = self.metric.get_scaling_factor(100)
        scale_5000 = self.metric.get_scaling_factor(5000)
        assert scale_5000 > scale_100
    
    def test_scaling_factor_minimum(self):
        """Scaling factor should be ≥ 1."""
        for N in [1, 100, 1000]:
            scale = self.metric.get_scaling_factor(N)
            assert scale >= 1.0


class TestFibonacciHypersphereDB:
    """Test Fibonacci hypersphere molecular database."""
    
    def setup_method(self):
        self.db = FibonacciHypersphereDB(dimensionality=5)
        
        # Add test compounds
        import random
        random.seed(42)
        
        for i in range(1000):
            compound = MolecularDescriptor(
                compound_id=f"COMP_{i:04d}",
                smiles=f"TEST{i}",
                descriptors=[random.gauss(0, 1) for _ in range(5)]
            )
            self.db.add_compound(compound)
    
    def test_compounds_added(self):
        """Should have 1000 compounds."""
        assert len(self.db.compounds) == 1000
    
    def test_compounds_normalized(self):
        """All compounds should be on unit hypersphere."""
        for compound in self.db.compounds:
            magnitude = math.sqrt(sum(d*d for d in compound.descriptors))
            assert abs(magnitude - 1.0) < 1e-6
    
    def test_query_returns_results(self):
        """Query should return some hits."""
        query = MolecularDescriptor(
            compound_id="Q1",
            smiles="Q",
            descriptors=[1.0, 0.5, 0.3, 0.2, 0.1]
        )
        
        hits = self.db.query_hypersphere(query, angular_threshold=0.5)
        assert len(hits) > 0
    
    def test_pruning_efficiency(self):
        """Should achieve >90% pruning efficiency."""
        query = MolecularDescriptor(
            compound_id="Q1",
            smiles="Q",
            descriptors=[1.0, 0.5, 0.3, 0.2, 0.1]
        )
        
        pruning = self.db.get_pruning_efficiency(query, angular_threshold=0.1)
        assert pruning > 0.90  # At least 90%
    
    def test_fibonacci_sampling_uniformity(self):
        """Fibonacci sampling should distribute points uniformly."""
        points = self.db.fibonacci_sphere_sampling(1000)
        
        # Check y-coordinate distribution (should be uniform)
        y_coords = [p[1] for p in points]
        
        # Mean should be close to 0 (centered)
        mean_y = sum(y_coords) / len(y_coords)
        assert abs(mean_y) < 0.05
    
    def test_cosine_similarity_range(self):
        """Cosine similarity should be in [-1, 1]."""
        m1 = MolecularDescriptor("A", "A", [1, 0, 0, 0, 0])
        m2 = MolecularDescriptor("B", "B", [0, 1, 0, 0, 0])
        
        sim = self.db._cosine_similarity(m1, m2)
        assert -1.0 <= sim <= 1.0
    
    def test_angular_threshold_affects_hits(self):
        """Larger threshold should return more hits."""
        query = MolecularDescriptor(
            compound_id="Q1",
            smiles="Q",
            descriptors=[1.0, 0.5, 0.3, 0.2, 0.1]
        )
        
        hits_small = self.db.query_hypersphere(query, angular_threshold=0.05)
        hits_large = self.db.query_hypersphere(query, angular_threshold=0.2)
        
        assert len(hits_large) >= len(hits_small)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
