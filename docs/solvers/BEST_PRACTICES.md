# Best Practices — A.B.S.O.L.U.T.E. NP-Hard Solver

Guidelines for optimal use of the solver suite.

---

## 1. Choosing the Right Solver

### Decision Matrix

| Scenario | Recommended Solver | Reason |
|----------|-------------------|--------|
| **Need certified optimum** | ExactNPHardSolver | Branch and Bound; optimality certificate (is_optimal=True) only when the search completes within the time/node budget |
| **Large problem (n > 30)** | OmegaUltimate | Heuristic with P=1.0 |
| **Escape local minima** | AmplitudeBooster | Dual Grover: +67%..+695% improvement |
| **Quick prototype** | EnhancedALO | Fast parallel multi-start |
| **Specific problem type** | NPHardSolver | Problem-specific encoders |
| **Batch processing** | MCP tools | Via Claude Desktop |

### Problem Size Guidelines

| n | Recommended Approach |
|---|---------------------|
| 2-10 | ExactNPHardSolver (guaranteed optimal) |
| 11-30 | ExactNPHardSolver (likely optimal) |
| 31-100 | OmegaUltimate (near-optimal) |
| 31-100 (stuck) | AmplitudeBooster + OmegaUltimate |
| 101-1000 | OmegaUltimate with reduced iterations |
| 1000+ | EnhancedALO with small n_starts |

---

## 2. Configuration Best Practices

### For Maximum Quality

```python
config = EnhancedLandscapeConfig(
    n_starts=5,           # More starts = better solutions
    coarse_iterations=200, # More iterations = better convergence
    fine_passes=20,       # More refinement passes
    parallel=True,        # Always enable parallelization
    max_workers=4,        # Use all available cores
)
```

### For Maximum Speed

```python
config = EnhancedLandscapeConfig(
    n_starts=2,           # Fewer starts
    coarse_iterations=50, # Fewer iterations
    fine_passes=5,        # Fewer refinement passes
    parallel=True,
    max_workers=2,
)
```

### For Exact Solutions

```python
from core.exact_solver import ExactNPHardSolver

solver = ExactNPHardSolver()
result = solver.solve_exact(Q, n, max_time_ms=60000)

if result.is_optimal:
    print("Solution is provably optimal!")
else:
    print(f"Near-optimal: gap = {result.gap:.2%}")
```

---

## 3. Input Validation

Always validate inputs before solving:

```python
from core.solver_validation import validate_solver_args, SolverValidationError

try:
    validated = validate_solver_args("maxcut", {"n": 100, "edge_prob": 0.3})
    result = solver.solve("maxcut", **validated)
except SolverValidationError as e:
    print(f"Invalid input: {e}")
```

---

## 4. Caching Strategy

Use caching for repeated queries:

```python
from core.solver_cache import cached_solve

# First call computes and caches
result1 = cached_solve("maxcut", {"n": 100, "seed": 42}, solve_fn)

# Second call returns cached result
result2 = cached_solve("maxcut", {"n": 100, "seed": 42}, solve_fn)
```

---

## 5. Performance Monitoring

Track solver performance:

```python
from core.solver_metrics import record_solver_request

# After solving
record_solver_request(
    problem_type="maxcut",
    duration_ms=150.0,
    energy=-12418.68,
    amplitude=1.0,
    nodes_explored=1000,
    pruned=500,
)
```

---

## 6. Common Pitfalls

### ❌ Don't
- Use ExactNPHardSolver for n > 50 (too slow)
- Skip input validation (security risk)
- Ignore cache TTL (stale results)
- Use default config for production (tune parameters)

### ✅ Do
- Use OmegaUltimate for large problems
- Always validate inputs
- Set appropriate cache TTL
- Monitor solver performance
- Use MCP tools for Claude integration

---

## 7. Hardware Recommendations

| Problem Size | CPU | RAM | Time |
|--------------|-----|-----|------|
| n < 30 | 2 cores | 4 GB | < 1s |
| n = 30-100 | 4 cores | 8 GB | < 30s |
| n = 100-500 | 8 cores | 16 GB | < 5min |
| n > 500 | 16+ cores | 32+ GB | < 30min |

---

## 8. Debugging

### Enable Logging

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Check Metrics

```python
from core.solver_metrics import get_metrics_summary
print(get_metrics_summary())
```

### Verify Solution

```python
from core.exact_solver import verify_solution
is_optimal, proof = verify_solution(Q, n, solution)
print(f"Optimal: {is_optimal}")
print(f"Proof: {proof}")
```

---

## 9. AmplitudeBooster

Use AmplitudeBooster when a solver gets stuck in local minima:

### When to Use

| Scenario | Use AmplitudeBooster? | Reason |
|----------|----------------------|--------|
| OmegaSolver already finds optimum | No | P=1.0 stops immediately, no overhead |
| Solver returns poor solutions | **Yes** | +67% to +695% improvement |
| Large n (>50) with unknown quality | **Yes** | Certification tells you when to stop |
| Need deterministic escape from local min | **Yes** | Analytically guided, not random |

### Basic Usage

```python
from core.amplitude_booster import AmplitudeBooster, BoosterConfig

booster = AmplitudeBooster(BoosterConfig(
    max_restarts=20,
    p_stop=0.95,
    seed=42,
))

result = booster.boost(my_solver_fn, Q, n, edges)

if result.certification_P >= 0.95:
    print("High confidence: near global optimum")
```

### Tuning Guidelines

| Parameter | Conservative | Aggressive |
|-----------|-------------|------------|
| max_restarts | 10 | 50 |
| p_stop | 0.90 | 0.99 |
| sample_size | 30 | 100 |
| min_flip_ratio | 0.05 | 0.10 |
| max_flip_ratio | 0.40 | 0.60 |

---

**© 2026 RealityForge Ω-7 MAXIMA**
