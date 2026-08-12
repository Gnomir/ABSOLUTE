"""Tests for core/tsp_two_opt_solver.py -- native tour-space TSP solver.

2026-08-12 (ROADMAP: every existing TSP path in this codebase routes
through an O(N^2)-variable QUBO permutation encoding, which timed out at
120s on the real TSPLIB berlin52 instance, 52 cities). This module solves
TSP directly in tour space (nearest-neighbor + 2-opt), the standard
textbook approach the literature actually uses for this problem class.

The berlin52 regression test uses the REAL, official TSPLIB coordinates
(fetched live from the TSPLIB mirror, cross-checked against a second
source) and the REAL published optimal tour length (7542) -- not a
synthetic stand-in.
"""
import math

import pytest

from core.tsp_two_opt_solver import (
    solve_tsp_two_opt,
    solve_tsp_two_opt_multistart,
    tour_length,
)

# Real TSPLIB berlin52 coordinates (NODE_COORD_SECTION), 0-indexed.
_BERLIN52_COORDS = [
    (565.0, 575.0), (25.0, 185.0), (345.0, 750.0), (945.0, 685.0),
    (845.0, 655.0), (880.0, 660.0), (25.0, 230.0), (525.0, 1000.0),
    (580.0, 1175.0), (650.0, 1130.0), (1605.0, 620.0), (1220.0, 580.0),
    (1465.0, 200.0), (1530.0, 5.0), (845.0, 680.0), (725.0, 370.0),
    (145.0, 665.0), (415.0, 635.0), (510.0, 875.0), (560.0, 365.0),
    (300.0, 465.0), (520.0, 585.0), (480.0, 415.0), (835.0, 625.0),
    (975.0, 580.0), (1215.0, 245.0), (1320.0, 315.0), (1250.0, 400.0),
    (660.0, 180.0), (410.0, 250.0), (420.0, 555.0), (575.0, 665.0),
    (1150.0, 1160.0), (700.0, 580.0), (685.0, 595.0), (685.0, 610.0),
    (770.0, 610.0), (795.0, 645.0), (720.0, 635.0), (760.0, 650.0),
    (475.0, 960.0), (95.0, 260.0), (875.0, 920.0), (700.0, 500.0),
    (555.0, 815.0), (830.0, 485.0), (1170.0, 65.0), (830.0, 610.0),
    (605.0, 625.0), (595.0, 360.0), (1340.0, 725.0), (1740.0, 245.0),
]
_BERLIN52_OPTIMAL = 7542


def _tsplib_dist(p1, p2):
    dx = p1[0] - p2[0]
    dy = p1[1] - p2[1]
    return round(math.sqrt(dx * dx + dy * dy))


def _berlin52_matrix():
    n = len(_BERLIN52_COORDS)
    return [[_tsplib_dist(_BERLIN52_COORDS[i], _BERLIN52_COORDS[j]) for j in range(n)]
            for i in range(n)], n


def _small_square_matrix():
    """4 cities at the corners of a unit square -- optimal tour is trivially
    the perimeter (length 4), any diagonal-crossing tour is longer."""
    pts = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    n = len(pts)
    dist = [[math.dist(pts[i], pts[j]) for j in range(n)] for i in range(n)]
    return dist, n


class TestTourValidity:
    def test_tour_is_a_permutation(self):
        dist, n = _berlin52_matrix()
        r = solve_tsp_two_opt(dist, n)
        assert sorted(r.tour) == list(range(n))

    def test_tour_length_matches_helper(self):
        dist, n = _berlin52_matrix()
        r = solve_tsp_two_opt(dist, n)
        assert r.length == pytest.approx(tour_length(r.tour, dist))


class TestSquareOptimality:
    def test_finds_perimeter_not_diagonal_crossing(self):
        """On 4 corners of a unit square, 2-opt must find the length-4
        perimeter tour, not a self-crossing length (2 + 2*sqrt(2)) tour --
        this is exactly the defect 2-opt exists to remove."""
        dist, n = _small_square_matrix()
        r = solve_tsp_two_opt(dist, n)
        assert r.length == pytest.approx(4.0, abs=1e-9)


class TestTwoOptImprovesOnNearestNeighbor:
    def test_2opt_never_worse_than_nearest_neighbor_start(self):
        dist, n = _berlin52_matrix()
        r = solve_tsp_two_opt(dist, n)
        assert r.length <= r.improved_from + 1e-9

    def test_at_least_one_sweep_ran(self):
        dist, n = _berlin52_matrix()
        r = solve_tsp_two_opt(dist, n)
        assert r.sweeps >= 1


class TestBerlin52RealBenchmark:
    """Regression-pins the real, live-measured result against TSPLIB's
    official published optimal (7542) -- not a synthetic instance."""

    def test_single_start_within_15_percent_of_official_optimal(self):
        dist, n = _berlin52_matrix()
        r = solve_tsp_two_opt(dist, n, start_city=0)
        gap_pct = (r.length - _BERLIN52_OPTIMAL) / _BERLIN52_OPTIMAL * 100
        # Live-measured 2026-08-12: +6.87% for start_city=0. Bound loosened
        # to 15% so this doesn't flake on unrelated future changes while
        # still catching a real regression (e.g. a broken 2-opt sweep that
        # silently stops improving).
        assert gap_pct < 15.0, f"gap={gap_pct:.2f}% -- 2-opt regression?"

    def test_multistart_improves_on_single_start(self):
        dist, n = _berlin52_matrix()
        single = solve_tsp_two_opt(dist, n, start_city=0)
        multi = solve_tsp_two_opt_multistart(dist, n, n_starts=10)
        assert multi.length <= single.length + 1e-9

    def test_multistart_completes_in_well_under_the_qubo_timeout(self):
        """The QUBO-encoded path (OmegaSolverEnhanced via the N^2-variable
        permutation encoding) hit a 120s hard timeout on this exact
        instance and produced no result at all. This must complete in a
        tiny fraction of that."""
        dist, n = _berlin52_matrix()
        r = solve_tsp_two_opt_multistart(dist, n, n_starts=10)
        assert r.elapsed_ms < 1000  # milliseconds, not the 120s QUBO timeout


class TestReproducibilityReceipt:
    """2026-08-13 (lab_bottlenecks_roadmap.md Point A): solve_tsp_two_opt_multistart
    has no RNG (each start is a deterministic nearest-neighbor construction),
    so its receipt uses seed=None -- pinned here."""

    def test_receipt_present_and_stable_across_calls(self):
        dist, n = _berlin52_matrix()
        r1 = solve_tsp_two_opt_multistart(dist, n, n_starts=5)
        r2 = solve_tsp_two_opt_multistart(dist, n, n_starts=5)
        receipt1 = r1.metadata["reproducibility_receipt"]
        receipt2 = r2.metadata["reproducibility_receipt"]
        assert receipt1["output_hash"] == receipt2["output_hash"]
        assert receipt1["method"] == "tsp_two_opt_multistart"
        assert receipt1["seed"] is None
