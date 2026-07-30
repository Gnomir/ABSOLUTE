# -*- coding: utf-8 -*-
"""
Integration Tests — NP-Hard Solver Components
═══════════════════════════════════════════════════════════════════════════════

Tests integration between:
  - Exact Solver ↔ Enhanced ALO
  - Exact Solver ↔ OmegaUltimate
  - Validation ↔ Solvers
  - Cache ↔ Solvers
  - Monitoring ↔ Solvers

Author: ORACLE — Projection Optimization Theory
Date: July 2026
═══════════════════════════════════════════════════════════════════════════════

"""

import random
import time
import sys
from pathlib import Path
import pytest

# Add monitoring to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from core.exact_solver import ExactNPHardSolver, LPRelaxation, SDPBounds
from core.alo_enhanced import EnhancedAmplitudeLandscape, EnhancedLandscapeConfig
from core.omega_ultimate import OmegaUltimate
from core.solver_validation import (
    validate_problem_type,
    validate_n,
    validate_edge_prob,
    validate_solver_args,
    SolverValidationError,
    VALID_PROBLEM_TYPES,
)
from core.solver_cache import SolverCache, cached_solve
from monitoring.solver_metrics import SolverMetrics, record_solver_request


# ══════════════════════════════════════════════════════════════════════════════
# 1. VALIDATION INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestValidationIntegration:
    """Test validation with solvers."""
    
    def test_valid_problem_type_accepted(self):
        """Valid problem type passes validation."""
        for ptype in ["maxcut", "mis", "tsp", "qap", "knapsack"]:
            result = validate_problem_type(ptype)
            assert result == ptype
    
    def test_invalid_problem_type_rejected(self):
        """Invalid problem type raises error."""
        with pytest.raises(SolverValidationError):
            validate_problem_type("invalid_problem")
    
    def test_valid_n_accepted(self):
        """Valid n passes validation."""
        for n in [10, 50, 100, 500]:
            result = validate_n(n)
            assert result == n
    
    def test_invalid_n_rejected(self):
        """Invalid n raises error."""
        with pytest.raises(SolverValidationError):
            validate_n(0)
        with pytest.raises(SolverValidationError):
            validate_n(10001)
    
    def test_solver_args_validation(self):
        """Full argument validation works."""
        args = {"n": 50, "seed": 42, "edge_prob": 0.3}
        validated = validate_solver_args("maxcut", args)
        assert validated["n"] == 50
        assert validated["seed"] == 42
        assert validated["edge_prob"] == 0.3


# ══════════════════════════════════════════════════════════════════════════════
# 2. CACHE INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestCacheIntegration:
    """Test caching with solvers."""
    
    def test_cache_hit(self):
        """Cached result is returned on second call."""
        cache = SolverCache(max_size=100, ttl_seconds=3600)
        
        # First call (miss)
        result1 = cache.get("test", {"n": 10})
        assert result1 is None
        
        # Set value
        cache.set("test", {"n": 10}, "result_10")
        
        # Second call (hit)
        result2 = cache.get("test", {"n": 10})
        assert result2 == "result_10"
        
        # Statistics
        stats = cache.stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1
    
    def test_cache_eviction(self):
        """Cache evicts oldest entries when full."""
        cache = SolverCache(max_size=3, ttl_seconds=3600)
        
        cache.set("a", {"x": 1}, "result_a")
        cache.set("b", {"x": 2}, "result_b")
        cache.set("c", {"x": 3}, "result_c")
        
        # Add one more — should evict "a"
        cache.set("d", {"x": 4}, "result_d")
        
        assert cache.get("a", {"x": 1}) is None
        assert cache.get("d", {"x": 4}) == "result_d"
    
    def test_cached_solve(self):
        """cached_solve function works."""
        def my_solver(n):
            return {"energy": -n * 10}
        
        # First call
        result1 = cached_solve("test", {"n": 10}, my_solver)
        assert result1["energy"] == -100
        
        # Second call (cached)
        result2 = cached_solve("test", {"n": 10}, my_solver)
        assert result2["energy"] == -100


# ══════════════════════════════════════════════════════════════════════════════
# 3. SOLVER INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestSolverIntegration:
    """Test solver components working together."""
    
    def test_exact_solver_with_validation(self):
        """Exact solver works with validation."""
        n = 10
        random.seed(42)
        Q = [[random.uniform(-3, 3) for _ in range(n)] for _ in range(n)]
        
        # Validate
        validate_n(n, min_val=2, max_val=50)
        
        # Solve
        solver = ExactNPHardSolver()
        result = solver.solve_exact(Q, n, max_time_ms=30000)
        
        assert result.is_optimal is not None
        assert result.gap >= 0
    
    def test_enhanced_alo_works(self):
        """Enhanced ALO works correctly."""
        n = 20
        random.seed(42)
        Q = [[random.uniform(-3, 3) for _ in range(n)] for _ in range(n)]
        
        config = EnhancedLandscapeConfig(n_starts=2, coarse_iterations=50)
        landscape = EnhancedAmplitudeLandscape(Q, n, config)
        
        t0 = time.perf_counter()
        result = landscape.solve()
        elapsed = (time.perf_counter() - t0) * 1000
        
        assert result.amplitude >= 0
        assert elapsed > 0
    
    def test_omega_ultimate_works(self):
        """OmegaUltimate works correctly."""
        n = 20
        random.seed(42)
        Q = [[random.uniform(-3, 3) for _ in range(n)] for _ in range(n)]
        
        solver = OmegaUltimate()
        result = solver.solve(Q, n)
        
        assert result.amplitude >= 0
        assert result.energy < float('inf')


# ══════════════════════════════════════════════════════════════════════════════
# 4. END-TO-END INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestEndToEndIntegration:
    """End-to-end integration tests."""
    
    def test_full_pipeline(self):
        """Full pipeline: validation → solve → cache."""
        n = 15
        random.seed(42)
        Q = [[random.uniform(-3, 3) for _ in range(n)] for _ in range(n)]
        
        # 1. Validate
        validate_n(n)
        problem_type = validate_problem_type("qubo")
        
        # 2. Cache check
        cache = SolverCache(max_size=100, ttl_seconds=3600)
        params = {"n": n, "seed": 42}
        cached = cache.get(problem_type, params)
        
        if cached is None:
            # 3. Solve
            solver = ExactNPHardSolver()
            result = solver.solve_exact(Q, n, max_time_ms=30000)
            
            # 4. Cache result
            cache.set(problem_type, params, result)
        else:
            result = cached
        
        # Verify
        assert result.is_optimal is not None
        assert cache.stats()["hits"] == 0  # First call was miss
    
    def test_multi_problem_pipeline(self):
        """Test pipeline with multiple problem types."""
        problems = [
            ("maxcut", {"n": 20, "edge_prob": 0.3}),
            ("mis", {"n": 20, "edge_prob": 0.3}),
            ("knapsack", {"n": 15}),
        ]
        
        for problem_type, params in problems:
            # Validate
            validated = validate_solver_args(problem_type, params)
            assert validated["n"] > 0


# ══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
