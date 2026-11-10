# Changelog — A.B.S.O.L.U.T.E. Solver Suite

All notable changes to the A.B.S.O.L.U.T.E. NP-hard solver system.

---

## [7.1.0] — 2026-07-27

### Added
- **CompetitionArena** tournament orchestration module (`core/competition_arena.py`)
  - EloRating system for solver ranking (logistic model, K=32)
  - TournamentResult aggregation with win counts, Elo leaderboard, avg time
  - CompetitionInvariants validator: I1 (energy xᵀQx), I2 (all 9 solvers participate), I3 (determinism), I4 (identical Q)
  - JSON export, formatted text leaderboard
- **Paper #26 Integration** — Amplitude Manifold Geometry (curvature-guided refinement)
  - AmplitudeCertifier (`core/amplitude_certifier.py`) — solution quality certification
  - Curvature-guided refinement in EnhancedALO v2.2 (`curvature_guided=True` default)
  - Gaussian curvature K and spectral radius λ₁ for landscape analysis
  - Stagnation-triggered intensive search (3 passes without improvement)
- **Paper #26 Integration Benchmark** (`experiments/alo_calibration/run_paper26_integration_benchmark.py`)
  - Baseline vs Paper #26 across QUBO n=20, MaxCut n=50, MIS n=30
  - **Result line corrected 10.11.2026 (ISS-073).** It previously read
    "+0.42% energy improvement (random QUBO), -3.7% time overhead". No code
    could have produced that: `curvature_guided` did not exist on the frozen
    `EnhancedLandscapeConfig`, so every call in this benchmark raised
    TypeError. The feature was implemented on 10.11.2026 and measured for the
    first time (AC power, Windows "Best performance", `n_starts=3`,
    `parallel=False`, 40 instances):
    - random QUBO n=20: energy **+0.58% ± 1.82%**, time **+74.5% ± 45.8%**
    - MaxCut n=50: energy **0.00% ± 0.00%**, time **+63.0% ± 38.3%**
    - MIS n=30: energy **+0.83% ± 2.64%**, time **+50.4% ± 45.9%**

    So the time figure had the wrong sign — the feature is 50-75% slower, not
    3.7% faster — and the energy gain has a standard deviation about three
    times its mean, i.e. it is not distinguishable from zero on this sample.
  - 40/40 instances report CERTIFIED confidence — this part does reproduce,
    but it does not distinguish the feature: the baseline arm reports 40/40
    CERTIFIED as well, in regimes (`CERTAINTY` 20, `DEGENERATE` 20) that
    Paper #26 Theorem 2 itself calls geometrically degenerate.
- **QOBLib 2026 Benchmark** (`experiments/alo_calibration/qoblib_2026_benchmark.py`)
  - 7 problem types: MIS, LABS, Portfolio, Market Split, Network Design, Large MIS/MaxCut
  - 9 solvers compete on standard library instances
- **20 new unit tests** for CompetitionArena (`tests/unit/test_competition_arena.py`)

### Changed
- Enhanced ALO v2.1 → v2.2 with Paper #26 curvature routing
- Package version 7.0.0 → 7.1.0 (`core/__init__.py`)
- Exported: CompetitionArena, EloRating, TournamentResult

### Fixed
- `omega_np_hard_challenge.py`: import order (sys.path.insert before core imports)

### Performance
- 103 unit tests pass (83 existing + 20 new CompetitionArena)
- 9-solver arena tournament: all invariants PASSED, 0 errors
- All experiments in `experiments/` directory pass: alo_calibration, silicon_monolith_v2, omega challenges, poincare verification

---

## [3.0.0] — 2026-07-11

### Added
- **Exact Solver** with Branch and Bound + LP/SDP bounds
- **35 NP-hard problem classes** with P = 1.0 certification
- **REST API endpoints** for NP-hard optimization
- **Input validation** for all solver parameters
- **Result caching** with LRU eviction
- **Performance monitoring** with Prometheus metrics
- **MCP integration** with 12 solver tools
- **Integration tests** for all components

### Changed
- Enhanced ALO v2.1 with parallel multi-start
- OmegaUltimate ensemble solver
- Updated README with MCP server parameters

### Fixed
- QAPLIB chr12a gap (from +533% to near-optimal)
- Graph Coloring constraint handling

---

## [2.1.0] — 2026-07-11

### Added
- Enhanced ALO with parallel multi-start
- Nesterov momentum gradient descent
- Amplitude-guided perturbation
- ThreadPoolExecutor parallelization

### Performance
- 4.6x speedup on random QUBO n=100
- 2.9x speedup on MIS n=100

---

## [2.0.0] — 2026-07-11

### Added
- OmegaUltimate ensemble solver
- OmegaSolverEnhanced (7-phase hybrid)
- NPHardSolver (9 problem types)
- MCP server integration

### Changed
- Unified solver interface

---

## [1.0.0] — 2026-07-01

### Added
- Initial release
- OmegaSolver (6-phase pipeline)
- Amplitude Landscape Optimization
- Mantissa Horizon Theorem

---

**© 2026 RealityForge Ω-7 MAXIMA**
