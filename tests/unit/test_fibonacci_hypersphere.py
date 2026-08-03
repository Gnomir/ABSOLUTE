# -*- coding: utf-8 -*-
"""
Tests for Fibonacci Hypersphere Molecular Database

Validates the golden-ratio-based molecular screening system:
  - MolecularDescriptor normalization and representation
  - FibonacciHypersphereDB sector assignment
  - Fibonacci sphere sampling (uniform distribution)
  - Hypersphere query with angular threshold
  - Cosine similarity
  - Pruning efficiency measurement
  - Mathematical invariants (golden ratio, unit sphere)

Author: ORACLE -- Projection Optimization Theory
"""

import math
import random
import pytest

from core.fibonacci_hypersphere_db import (
    MolecularDescriptor,
    FibonacciHypersphereDB,
)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: MolecularDescriptor
# ══════════════════════════════════════════════════════════════════════════════

class TestMolecularDescriptor:
    """MolecularDescriptor construction and normalization."""

    def test_construction(self):
        """Basic construction preserves fields."""
        md = MolecularDescriptor(
            compound_id="C001",
            smiles="CCO",
            descriptors=[1.0, 2.0, 3.0]
        )
        assert md.compound_id == "C001"
        assert md.smiles == "CCO"
        assert md.descriptors == [1.0, 2.0, 3.0]
        assert md.radius == 1.0

    def test_normalize_unit_sphere(self):
        """Normalization projects to unit hypersphere."""
        md = MolecularDescriptor("C1", "CC", [3.0, 4.0])
        md.normalize()
        magnitude = math.sqrt(sum(d * d for d in md.descriptors))
        assert abs(magnitude - 1.0) < 1e-14

    def test_normalize_already_unit(self):
        """Normalizing a unit vector is identity."""
        md = MolecularDescriptor("C2", "C", [1.0, 0.0, 0.0])
        md.normalize()
        assert abs(md.descriptors[0] - 1.0) < 1e-15
        assert abs(md.descriptors[1]) < 1e-15

    def test_normalize_zero_vector(self):
        """Zero vector is not modified by normalize."""
        md = MolecularDescriptor("C3", "X", [0.0, 0.0, 0.0])
        md.normalize()
        assert md.descriptors == [0.0, 0.0, 0.0]

    def test_normalize_high_dimension(self):
        """Normalization works for high-dimensional descriptors."""
        md = MolecularDescriptor("C4", "CCN", [float(i) for i in range(1, 51)])
        md.normalize()
        magnitude = math.sqrt(sum(d * d for d in md.descriptors))
        assert abs(magnitude - 1.0) < 1e-12


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: FibonacciHypersphereDB Construction
# ══════════════════════════════════════════════════════════════════════════════

class TestDBConstruction:
    """Database initialization and golden ratio constants."""

    def test_default_dimensionality(self):
        """Default dimensionality is 5."""
        db = FibonacciHypersphereDB()
        assert db.D == 5

    def test_custom_dimensionality(self):
        """Custom dimensionality is stored."""
        db = FibonacciHypersphereDB(dimensionality=10)
        assert db.D == 10

    def test_golden_ratio(self):
        """Golden ratio = (1 + sqrt(5)) / 2."""
        db = FibonacciHypersphereDB()
        expected = (1 + math.sqrt(5)) / 2
        assert abs(db.golden_ratio - expected) < 1e-15

    def test_golden_angle(self):
        """Golden angle = 2*pi*(1 - 1/phi) ~ 2.39996."""
        db = FibonacciHypersphereDB()
        expected = 2 * math.pi * (1 - 1 / db.golden_ratio)
        assert abs(db.golden_angle - expected) < 1e-14
        assert abs(db.golden_angle - 2.399963229728653) < 1e-12


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: Compound Addition and Sector Assignment
# ══════════════════════════════════════════════════════════════════════════════

class TestCompoundAddition:
    """Adding compounds and sector assignment."""

    def _make_db_with_compounds(self, n=100, D=5, seed=42):
        """Helper: create DB with n random compounds."""
        db = FibonacciHypersphereDB(dimensionality=D)
        rng = random.Random(seed)
        for i in range(n):
            desc = [rng.gauss(0, 1) for _ in range(D)]
            md = MolecularDescriptor(f"C{i:04d}", f"SMILES_{i}", desc)
            db.add_compound(md)
        return db

    def test_add_compound_increases_count(self):
        """Adding compounds increases total count."""
        db = self._make_db_with_compounds(50)
        assert len(db.compounds) == 50

    def test_add_compound_normalizes(self):
        """Compounds are normalized upon addition."""
        db = FibonacciHypersphereDB(dimensionality=3)
        md = MolecularDescriptor("C1", "CC", [3.0, 4.0, 0.0])
        db.add_compound(md)
        mag = math.sqrt(sum(d * d for d in md.descriptors))
        assert abs(mag - 1.0) < 1e-14

    def test_sectors_populated(self):
        """Sectors are populated after adding compounds."""
        db = self._make_db_with_compounds(100)
        assert len(db.sectors) > 0
        total_in_sectors = sum(len(v) for v in db.sectors.values())
        assert total_in_sectors == 100

    def test_sector_ids_format(self):
        """Sector IDs follow S{NN} format."""
        db = self._make_db_with_compounds(50)
        for sid in db.sectors:
            assert sid.startswith("S")
            assert len(sid) == 3
            assert sid[1:].isdigit()

    def test_sector_range(self):
        """Sector indices are in [0, 35]."""
        db = self._make_db_with_compounds(200)
        for sid in db.sectors:
            idx = int(sid[1:])
            assert 0 <= idx <= 35


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: Fibonacci Sphere Sampling
# ══════════════════════════════════════════════════════════════════════════════

class TestFibonacciSphereSampling:
    """Fibonacci lattice generates uniform 3D sphere points."""

    def test_correct_count(self):
        """Sampling returns exactly n_points."""
        db = FibonacciHypersphereDB()
        points = db.fibonacci_sphere_sampling(100)
        assert len(points) == 100

    def test_points_on_unit_sphere(self):
        """All points lie on the unit sphere (|p| = 1)."""
        db = FibonacciHypersphereDB()
        points = db.fibonacci_sphere_sampling(500)
        for x, y, z in points:
            r = math.sqrt(x * x + y * y + z * z)
            assert abs(r - 1.0) < 1e-10, f"r={r}"

    def test_custom_radius(self):
        """Custom radius scales x,z coordinates (y is intrinsic to sphere)."""
        db = FibonacciHypersphereDB()
        R = 5.0
        points = db.fibonacci_sphere_sampling(100, radius=R)
        # Check non-pole points have scaled x,z
        for x, y, z in points:
            if abs(y) < 0.9:  # Skip poles where radius_at_y ~ 0
                r_xz = math.sqrt(x * x + z * z)
                expected_r_xz = math.sqrt(max(0, 1 - y * y)) * R
                assert abs(r_xz - expected_r_xz) < 1e-8

    def test_poles_included(self):
        """First and last points are near north/south poles."""
        db = FibonacciHypersphereDB()
        points = db.fibonacci_sphere_sampling(1000)
        # First point: y ≈ 1 (north pole)
        assert points[0][1] > 0.99
        # Last point: y ≈ -1 (south pole)
        assert points[-1][1] < -0.99

    def test_uniform_distribution(self):
        """Points are approximately uniformly distributed."""
        db = FibonacciHypersphereDB()
        points = db.fibonacci_sphere_sampling(10000)
        # Check y-coordinate distribution: should span [-1, 1] evenly
        y_vals = [p[1] for p in points]
        # Mean should be near 0 (symmetric)
        y_mean = sum(y_vals) / len(y_vals)
        assert abs(y_mean) < 0.05

    def test_no_clustering(self):
        """No large gaps in the Fibonacci distribution."""
        db = FibonacciHypersphereDB()
        points = db.fibonacci_sphere_sampling(1000)
        y_vals = sorted([p[1] for p in points])
        # Maximum gap between consecutive y-values should be small
        max_gap = max(y_vals[i + 1] - y_vals[i] for i in range(len(y_vals) - 1))
        assert max_gap < 0.01, f"Max y-gap: {max_gap}"


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: Hypersphere Query
# ══════════════════════════════════════════════════════════════════════════════

class TestHypersphereQuery:
    """Query by angular threshold on hypersphere."""

    def _make_db(self, n=1000, D=5, seed=42):
        db = FibonacciHypersphereDB(dimensionality=D)
        rng = random.Random(seed)
        for i in range(n):
            desc = [rng.gauss(0, 1) for _ in range(D)]
            md = MolecularDescriptor(f"C{i:04d}", f"S_{i}", desc)
            db.add_compound(md)
        return db

    def test_query_returns_list(self):
        """Query returns a list of matching compounds."""
        db = self._make_db(500)
        query = MolecularDescriptor("Q", "QRY", [1.0, 0.5, 0.3, 0.2, 0.1])
        hits = db.query_hypersphere(query, angular_threshold=0.5)
        assert isinstance(hits, list)

    def test_query_normalizes_query(self):
        """Query descriptor is normalized before search."""
        db = self._make_db(100)
        query = MolecularDescriptor("Q", "QRY", [10.0, 20.0, 30.0, 40.0, 50.0])
        db.query_hypersphere(query, angular_threshold=0.5)
        mag = math.sqrt(sum(d * d for d in query.descriptors))
        assert abs(mag - 1.0) < 1e-12

    def test_query_self_finds_exact_match(self):
        """Querying with a compound already in DB finds itself."""
        db = FibonacciHypersphereDB(dimensionality=3)
        md = MolecularDescriptor("SELF", "CCO", [1.0, 0.0, 0.0])
        db.add_compound(md)
        query = MolecularDescriptor("Q", "CCO", [1.0, 0.0, 0.0])
        hits = db.query_hypersphere(query, angular_threshold=0.01)
        assert len(hits) >= 1
        assert any(h.compound_id == "SELF" for h in hits)

    def test_query_wide_threshold_finds_more(self):
        """Wider angular threshold finds more compounds."""
        db = self._make_db(500)
        query = MolecularDescriptor("Q", "QRY", [1.0, 0.5, 0.3, 0.2, 0.1])
        hits_narrow = db.query_hypersphere(query, angular_threshold=0.1)
        hits_wide = db.query_hypersphere(query, angular_threshold=1.0)
        assert len(hits_wide) >= len(hits_narrow)

    def test_query_empty_db(self):
        """Query on empty database returns empty list."""
        db = FibonacciHypersphereDB(dimensionality=3)
        query = MolecularDescriptor("Q", "QRY", [1.0, 0.0, 0.0])
        hits = db.query_hypersphere(query, angular_threshold=0.5)
        assert hits == []


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: Cosine Similarity
# ══════════════════════════════════════════════════════════════════════════════

class TestCosineSimilarity:
    """Cosine similarity metric on unit hypersphere."""

    def test_identical_vectors(self):
        """cos(0) = 1 for identical unit vectors."""
        db = FibonacciHypersphereDB(dimensionality=3)
        m1 = MolecularDescriptor("A", "A", [1.0, 0.0, 0.0])
        m2 = MolecularDescriptor("B", "B", [1.0, 0.0, 0.0])
        m1.normalize()
        m2.normalize()
        sim = db._cosine_similarity(m1, m2)
        assert abs(sim - 1.0) < 1e-15

    def test_orthogonal_vectors(self):
        """cos(pi/2) = 0 for orthogonal unit vectors."""
        db = FibonacciHypersphereDB(dimensionality=3)
        m1 = MolecularDescriptor("A", "A", [1.0, 0.0, 0.0])
        m2 = MolecularDescriptor("B", "B", [0.0, 1.0, 0.0])
        sim = db._cosine_similarity(m1, m2)
        assert abs(sim) < 1e-15

    def test_opposite_vectors(self):
        """cos(pi) = -1 for opposite unit vectors."""
        db = FibonacciHypersphereDB(dimensionality=3)
        m1 = MolecularDescriptor("A", "A", [1.0, 0.0, 0.0])
        m2 = MolecularDescriptor("B", "B", [-1.0, 0.0, 0.0])
        sim = db._cosine_similarity(m1, m2)
        assert abs(sim + 1.0) < 1e-15

    def test_clamped_to_valid_range(self):
        """Result is clamped to [-1, 1]."""
        db = FibonacciHypersphereDB(dimensionality=3)
        m1 = MolecularDescriptor("A", "A", [1.0, 0.0, 0.0])
        m2 = MolecularDescriptor("B", "B", [1.0, 0.0, 0.0])
        sim = db._cosine_similarity(m1, m2)
        assert -1.0 <= sim <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: Pruning Efficiency
# ══════════════════════════════════════════════════════════════════════════════

class TestPruningEfficiency:
    """Pruning efficiency: fraction of DB NOT examined."""

    def _make_db(self, n=5000, D=5, seed=42):
        db = FibonacciHypersphereDB(dimensionality=D)
        rng = random.Random(seed)
        for i in range(n):
            desc = [rng.gauss(0, 1) for _ in range(D)]
            md = MolecularDescriptor(f"C{i:05d}", f"S_{i}", desc)
            db.add_compound(md)
        return db

    def test_pruning_returns_float(self):
        """Pruning efficiency is a float."""
        db = self._make_db(1000)
        query = MolecularDescriptor("Q", "QRY", [1.0, 0.5, 0.3, 0.2, 0.1])
        eff = db.get_pruning_efficiency(query, angular_threshold=0.1)
        assert isinstance(eff, float)

    def test_pruning_bounded(self):
        """Pruning efficiency is in [0, 1]."""
        db = self._make_db(1000)
        query = MolecularDescriptor("Q", "QRY", [1.0, 0.5, 0.3, 0.2, 0.1])
        for threshold in [0.01, 0.1, 0.5, 1.0]:
            eff = db.get_pruning_efficiency(query, angular_threshold=threshold)
            assert 0.0 <= eff <= 1.0, f"threshold={threshold}: eff={eff}"

    def test_pruning_empty_db(self):
        """Empty database returns 0.0 pruning."""
        db = FibonacciHypersphereDB(dimensionality=3)
        query = MolecularDescriptor("Q", "QRY", [1.0, 0.0, 0.0])
        assert db.get_pruning_efficiency(query) == 0.0

    def test_narrow_threshold_high_pruning(self):
        """Narrow threshold prunes more (examines fewer compounds)."""
        db = self._make_db(5000)
        query = MolecularDescriptor("Q", "QRY", [1.0, 0.5, 0.3, 0.2, 0.1])
        eff_narrow = db.get_pruning_efficiency(query, angular_threshold=0.05)
        eff_wide = db.get_pruning_efficiency(query, angular_threshold=1.0)
        assert eff_narrow >= eff_wide

    def test_pruning_significant(self):
        """For narrow threshold, pruning is significant (>50%)."""
        db = self._make_db(5000)
        query = MolecularDescriptor("Q", "QRY", [1.0, 0.5, 0.3, 0.2, 0.1])
        eff = db.get_pruning_efficiency(query, angular_threshold=0.1)
        assert eff > 0.5, f"Pruning too low: {eff:.2%}"


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 8: Mathematical Invariants
# ══════════════════════════════════════════════════════════════════════════════

class TestMathematicalInvariants:
    """Golden ratio properties and hypersphere geometry."""

    def test_golden_ratio_equation(self):
        """phi satisfies phi^2 = phi + 1."""
        db = FibonacciHypersphereDB()
        phi = db.golden_ratio
        assert abs(phi * phi - phi - 1.0) < 1e-14

    def test_golden_ratio_reciprocal(self):
        """1/phi = phi - 1."""
        db = FibonacciHypersphereDB()
        phi = db.golden_ratio
        assert abs(1.0 / phi - (phi - 1.0)) < 1e-14

    def test_fibonacci_lattice_y_uniformity(self):
        """Fibonacci lattice y-values are uniformly distributed in [-1, 1]."""
        db = FibonacciHypersphereDB()
        points = db.fibonacci_sphere_sampling(10000)
        y_vals = [p[1] for p in points]
        # Divide into 10 bins and check each has ~10% of points
        bins = [0] * 10
        for y in y_vals:
            idx = min(int((y + 1) / 2 * 10), 9)
            bins[idx] += 1
        for count in bins:
            assert 800 < count < 1200, f"Bin count {count} outside [800, 1200]"

    def test_sector_coverage(self):
        """Random compounds populate multiple sectors (not all in one)."""
        db = FibonacciHypersphereDB(dimensionality=5)
        rng = random.Random(123)
        for i in range(1000):
            desc = [rng.gauss(0, 1) for _ in range(5)]
            md = MolecularDescriptor(f"C{i}", f"S{i}", desc)
            db.add_compound(md)
        # Should use most of the 36 sectors
        assert len(db.sectors) >= 30, f"Only {len(db.sectors)} sectors used"
