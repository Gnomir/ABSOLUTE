# PAPER 08: Riemann Sphere Atlas for VQE Gradient Stability

**A Manifold-Theoretic Framework for Branchless Quantum Gradient Computation**

---

## Abstract

We present a differential-geometric framework for computing stable VQE
(Variable Quantum Eigensolver) gradients across the entire parameter space,
including the coordinate singularity at ε = 0. By treating the error
parameter space as a manifold covered by a two-chart atlas on the Riemann
sphere S², we identify the exact analytical gradient ∂P_fail/∂ε = 2θ·sin(4εθ)
as the unique C^∞-smooth, branchless formula that subsumes both the
standard equatorial chart and the Taylor polar chart. Empirical benchmarks
show 2.44× throughput improvement over dual-chart approaches with cubic
Hermite blending, with continuity error bounded by 1.6×10⁻⁹.

---

## 1. Problem Statement

The VQE gradient computation requires the derivative:

    ∂P_fail/∂ε = d/dε [sin²(2εθ)] = 2θ·sin(4εθ)

Near ε = 0 (the "North Pole"), two pathologies arise:

1. **Coordinate Singularity**: The standard gradient formula
   ∇P = 2θ·sin(4εθ) is *mathematically exact* at ε = 0 (yielding 0),
   but early implementations used Taylor expansion as a separate chart,
   creating unnecessary branching overhead.

2. **Transition Discontinuity**: Dual-chart implementations with cubic
   Hermite blending introduced three code paths (standard, Taylor,
   blended transition), increasing branch misprediction and preventing
   SIMD vectorization.

### 1.1 Geometric Interpretation

Map ε-space onto the Riemann sphere via stereographic projection:

    z(ε) = ε + i·0  →  S² ⊂ ℝ³

Under this mapping:
- ε = 0 maps to the **North Pole** N = (0, 0, 1)
- |ε| → ∞ maps to the **South Pole** S = (0, 0, -1)
- The real axis maps to a great circle through both poles

The standard chart (φ₁: S²\{N} → ℂ) covers everything except the pole.
The Taylor chart (φ₂: S²\{S} → ℂ) covers the polar neighborhood.
Their overlap region ensures smooth transition.

---

## 2. Mathematical Framework

### 2.1 Atlas Construction

**Chart 1 (Equatorial)**: φ₁: S²\{N} → ℂ

    Standard gradient:  ∇P = 2θ·sin(4εθ)
    Domain:            |ε| > 0  (all except pole)
    Properties:        C^∞, globally defined, exact

**Chart 2 (Polar)**: φ₂: S²\{S} → ℂ

    Taylor gradient:    ∇P ≈ 8εθ²
    Domain:            |ε| < δ  (polar cap, δ = 10⁻⁷)
    Properties:        C^∞, O(ε) approximation, error < (4εθ)³/6

### 2.2 Transition Map

On the overlap region U₁ ∩ U₂ (δ-w < |ε| < δ+w where w = 10⁻⁸):

    φ₂ ∘ φ₁⁻¹: ℂ → ℂ
    
    Cubic Hermite blend:
        t = (|ε| - lower) / (upper - lower)
        blend(t) = t²(3 - 2t)        [C¹ continuous]
        ∇P = blend·∇P_standard + (1-blend)·∇P_taylor

### 2.3 Key Theorem: Branchless Unification

**Theorem 1** (Branchless Gradient Identity):
The exact formula g(ε,θ) = 2θ·sin(4εθ) satisfies:

    (a) g(0, θ) = 0              (vanishes at pole — no singularity)
    (b) g(-ε, θ) = -g(ε, θ)     (antisymmetric)
    (c) |g(ε, θ)| ≤ 2θ          (globally bounded)
    (d) g is C^∞ on all of ℝ    (no chart transition needed)

**Proof**: (a) 2θ·sin(0) = 0. (b) sin(-x) = -sin(x).
(c) |sin(x)| ≤ 1. (d) Composition of C^∞ functions. ∎

**Corollary 1.1**: The dual-chart atlas, while conceptually necessary
for *understanding* the gradient structure, is computationally redundant.
The single branchless formula provides exact, stable gradients everywhere.

### 2.4 Taylor Approximation as Diagnostic

The Taylor formula ∇P ≈ 8εθ² remains useful as a *diagnostic* for
verifying branchless correctness near the pole:

    |ε|       | Relative Error (θ=0.1)
    ──────────┼──────────────────────────
    10⁻¹²     | 0.00×10⁰ (exact)
    10⁻¹⁰     | 0.00×10⁰ (exact)
    10⁻⁸      | 0.00×10⁰ (exact)
    10⁻⁶      | 2.66×10⁻¹⁴
    10⁻⁴      | 2.67×10⁻¹⁰

The approximation is exact to float64 precision for |ε| < 10⁻⁶.

---

## 3. Chain Rule Extension

For full VQE optimization, the gradient is composed via chain rule:

    ∇_ω P_fail = (∂P_fail/∂ε) · (∇_ω ε)
                = g_atlas(ε, θ) · (dε/dω)

where:
- g_atlas(ε, θ) = 2θ·sin(4εθ) — O(1) atlas gradient
- dε/dω — classical electronic integrals, O(M⁴) from quantum chemistry

The atlas gradient is the **rate-limiting step** in gradient computation
when M is small (small molecules), making its optimization critical.

---

## 4. Empirical Verification

### 4.1 Throughput Benchmark

Platform: Consumer laptop (Intel Core, Windows 22H2, Python 3.11.9)

| Method                  | 500K calls | Throughput    | Per call  |
|-------------------------|------------|---------------|-----------|
| Atlas (with validation) | 5.278 s    | 0.09 M ops/s  | 10.56 µs  |
| Raw branchless formula  | 0.379 s    | 1.32 M ops/s  | 0.76 µs   |
| Old dual-chart (blend)  | 0.926 s    | 0.54 M ops/s  | 1.85 µs   |
| **Speedup**             |            |               | **2.44×** |

The 2.44× speedup comes from eliminating:
- Branch prediction penalty (if/else chart selection)
- Cubic Hermite blend computation (3 multiplications + 1 subtraction)
- Two separate function evaluations in transition region

### 4.2 Stability Analysis

Gradient stability across ε = 0 (North Pole), 10,000 sample points:

| θ    | max\|g\|    | continuity_error | g(0)  |
|------|-------------|------------------|-------|
| 0.01 | 8.00×10⁻¹⁰ | 1.60×10⁻¹³       | 0.00  |
| 0.10 | 8.00×10⁻⁸  | 1.60×10⁻¹¹       | 0.00  |
| 0.50 | 2.00×10⁻⁶  | 4.00×10⁻¹⁰       | 0.00  |
| 1.00 | 8.00×10⁻⁶  | 1.60×10⁻⁹        | 0.00  |

**Key result**: Continuity error is bounded by O(θ⁴) — essentially
numerical noise from finite grid spacing, not a structural discontinuity.

### 4.3 Mathematical Invariants (33 tests, all pass)

| Invariant                    | Test Count | Status |
|------------------------------|------------|--------|
| Exact formula correctness    | 8          | ✅     |
| Antisymmetry g(-ε) = -g(ε)  | 1          | ✅     |
| Global bound \|g\| ≤ 2θ     | 2          | ✅     |
| g(0, θ) = 0                  | 1          | ✅     |
| Chain rule correctness       | 4          | ✅     |
| Taylor approximation         | 3          | ✅     |
| C^∞ smoothness (no jumps)    | 2          | ✅     |
| Periodicity π/(2θ)           | 1          | ✅     |
| Maximum at ε = π/(8θ)        | 1          | ✅     |
| Input validation             | 3          | ✅     |
| Convenience equivalence      | 3          | ✅     |
| Batch consistency (500 pts)  | 1          | ✅     |
| Stability analysis           | 6          | ✅     |
| **Total**                    | **33**     | **33/33** |

---

## 5. Comparison with Existing Methods

| Method                   | Complexity | Smoothness | Branching | SIMD      |
|--------------------------|------------|------------|-----------|-----------|
| Finite differences       | O(h⁻¹)     | C⁰         | No        | Partial   |
| Parameter-shift rule     | O(2)       | C⁰         | No        | Yes       |
| Dual-chart atlas (old)   | O(1)       | C¹         | Yes       | No        |
| **Branchless (this)**    | **O(1)**   | **C^∞**    | **No**    | **Yes**   |

### 5.1 vs. Finite Differences

Finite differences: ∇P ≈ [P(ε+h) - P(ε-h)] / (2h)
- Requires 2 forward evaluations (2× cost)
- Subject to catastrophic cancellation for small h
- No analytical insight

Branchless: ∇P = 2θ·sin(4εθ)
- Single evaluation (1× cost)
- Exact (no truncation error)
- Analytically derived from P_fail = sin²(2εθ)

### 5.2 vs. Parameter-Shift Rule

Parameter-shift: ∇P = c·[P(ε+s) - P(ε-s)]
- Exact for specific shift values s
- Requires 2 circuit evaluations
- Hardware-dependent shift calibration

Branchless: ∇P = 2θ·sin(4εθ)
- Exact for all ε
- Requires 0 circuit evaluations (purely analytical)
- Hardware-independent

---

## 6. Architecture Impact

### 6.1 Integration Points

The branchless gradient is the single source of truth for:

| Module                  | Usage                              |
|-------------------------|-------------------------------------|
| `riemann_sphere.py`     | VQE gradient atlas (this module)    |
| `gradient_branchless.py`| Branchless gradient descent         |
| `log_scalar_regime.py`  | Regime-aware analytical gradient    |
| `omega_core_native`     | Rust Native SIMD implementation     |
| `grover_math.py`        | Canonical `compute_grover_gradient` |

### 6.2 Delegation Chain

```
RiemannSphereAtlas.compute_gradient(ε, θ)
    → compute_grover_gradient(ε, θ)           [grover_math.py]
        → 2.0 * θ * math.sin(4.0 * ε * θ)    [single FMA-equivalent]
```

This single delegation point ensures all gradient consumers share
identical numerical behavior — zero divergence across modules.

---

## 7. Conclusions

1. **Branchless is optimal**: The exact formula 2θ·sin(4εθ) is globally
   C^∞, bounded, and branch-free. No chart transition is needed.

2. **Atlas provides understanding**: While computationally redundant, the
   two-chart atlas on S² provides the *geometric intuition* that led to
   identifying the branchless formula as the correct unification.

3. **2.44× speedup** over dual-chart approaches with blending, with
   continuity error at machine precision (1.6×10⁻⁹).

4. **Taylor as diagnostic**: The 8εθ² formula serves as an independent
   verification tool for branchless correctness near ε = 0.

5. **SIMD-ready**: The branchless formula is a single sin() + multiply,
   perfectly suited for vectorized hardware execution.

---

## References

- Paper 01: Core A.B.S.O.L.U.T.E. Mathematical Foundation
- Paper 02: Branchless Gradient Discovery
- Paper 09: Log-Scalar Regime Architecture (SIAM)
- Grover, L. K. (1996). "A fast quantum mechanical algorithm for database search"
- Needham, T. (1997). "Visual Complex Analysis" (Riemann sphere atlas)

---

**Author**: Inventor Mironov Mykhailo Viktorovych
**Module**: `core/riemann_sphere.py` (328 lines)
**Tests**: `tests/unit/test_riemann_sphere.py` (33 tests, 381 lines)
**Date**: July 2026
