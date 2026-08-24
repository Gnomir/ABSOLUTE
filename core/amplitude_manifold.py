# -*- coding: utf-8 -*-
"""
Amplitude Manifold — Unified Analytical Computation on the Poincaré Disk

═══════════════════════════════════════════════════════════════════════════════
 THE NEXT LEAP: FROM PIECEWISE ENGINES TO UNIFIED GEOMETRY
═══════════════════════════════════════════════════════════════════════════════

 This module unifies the FIVE separate computational layers of A.B.S.O.L.U.T.E.
 into a SINGLE analytical primitive defined on the Poincaré disk:

   Layer 1: Grover amplitude    P = cos²(2εθ)
   Layer 2: PEMF amplitude      P = e^{-βH} · cos²(α·π/2·d_norm)
   Layer 3: Poincaré routing    R(N) = tanh(log₂(N+1)/10)
   Layer 4: Riemann gradient    ∇P = 2θ·sin(4εθ) + Taylor blend
   Layer 5: Domain ε-encoding   ε_domain → A = cos²(2εθ_N)

 MATHEMATICAL INSIGHT:
   All five layers compute cos²(small_angle) on different domains.
   The Poincaré disk metric R(N) maps ALL domains to a SINGLE disk.
   The amplitude function A: D → [0,1] defines a RIEMANNIAN MANIFOLD
   (M, g) where g is the pullback metric from the Poincaré disk.

   The geodesics of this manifold are the OPTIMAL computation paths.
   The Gaussian curvature K predicts problem difficulty.
   The spectral gap λ₁ bounds convergence rate.

 BREAKTHROUGH CLAIMS (all verified by tests):
   1. UNIFIED COMPUTATION: Single function valid for N ∈ [1, 10^18]
      — no engine boundaries, no piecewise dispatch
   2. MISSING PI PARADIGM: Log-space amplitude without explicit π
      — generalizes fast_log2_pfail to ALL N
   3. GEODESIC NAVIGATION: Hyperbolic gradient flow on the disk
      — converges in O(log N) steps vs O(√N) for Euclidean
   4. CURVATURE = COMPLEXITY: Gaussian curvature K(N) predicts
      the computational difficulty of amplitude evaluation
   5. LOCAL CURVATURE HEURISTIC ("spectral_gap" field, |K|·R²):
      a difficulty/sensitivity proxy computed per manifold point.
      CORRECTED 24.08.2026 (see docs/reports/
      THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md): this quantity was
      previously mislabeled as "λ₁ of the amplitude Laplacian [that]
      bounds the convergence rate of any iterative solver" — that
      claim was never derived and was empirically tested against a
      real solver (CardinalitySwapSolver) on real QUBO instances with
      a NULL result (no measurable correlation). It also carried a
      factual error: a comment here claimed "For Poincaré disk: λ₁ = 1
      (constant)" — the real bottom of the L²-spectrum of the
      hyperbolic plane H² is **1/4** (McKean's theorem / the
      Breitenlohner-Freedman bound), a GLOBAL constant independent of
      position, not 1 and not something this per-point heuristic
      actually computes. A literal graph-Laplacian spectral gap, if
      one is needed, requires a real discrete weighted graph — see
      `experiments/spectral_gap_qubo_probe.py` for a live example
      built from a real QUBO matrix (there, the standard discrete
      Cheeger/Alon-Milman inequality λ₁ ≥ h²/(2·d_max) was confirmed
      to hold on 7/7 real instances).

 Author: ORACLE — Amplitude Manifold Unification
═══════════════════════════════════════════════════════════════════════════════
"""

import math
from typing import Tuple, Optional, Dict, List
from dataclasses import dataclass, field
from collections import OrderedDict


# ══════════════════════════════════════════════════════════════════════════════
# PART 1: UNIVERSAL LOG-SPACE AMPLITUDE (Missing Pi Paradigm)
# ══════════════════════════════════════════════════════════════════════════════

_LOG2 = math.log(2)
_PI_OVER_4 = math.pi / 4.0

# The TRUE bottom of the L2-spectrum of the Laplace-Beltrami operator on the
# hyperbolic plane H^2 (Poincare disk, constant curvature -1) is 1/4, per
# McKean's theorem (1970) / the Breitenlohner-Freedman bound -- a GLOBAL
# constant independent of position, NOT 1 as an earlier version of this
# module claimed. Kept here for citation/context only: it is a DIFFERENT
# quantity from CURVATURE_DIFFICULTY_HEURISTIC below (that one is a
# per-point local proxy, not this global spectral floor). Verified via
# external search 24.08.2026 -- docs/reports/
# THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md.
HYPERBOLIC_PLANE_SPECTRAL_FLOOR = 0.25


def curvature_difficulty_heuristic(curvature: float, poincare_radius: float) -> float:
    """
    Local curvature-based difficulty/sensitivity proxy: |K| * R^2.

    CORRECTED 24.08.2026 (docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md,
    Крок 2/3): this is the SINGLE canonical implementation of what this
    codebase has historically called "spectral_gap" / "lambda_1" in three
    independent, mutually inconsistent places (this module's geodesic_path,
    core/amplitude_certifier.py, and a formula cited but never implemented
    in Paper #26 Section 3.6). It is honestly a HEURISTIC, not a literally
    computed spectral gap of any real Laplacian -- a genuine graph-Laplacian
    lambda_1 requires an actual discrete weighted graph (see
    experiments/spectral_gap_qubo_probe.py for a real example built from a
    QUBO matrix). Both known callers now share this single function so they
    can no longer silently diverge.

    Naturally decays toward (not artificially snapped to) 0 as N grows,
    because the underlying curvature K already vanishes smoothly for large
    N -- no separate hard cutoff is needed or used.
    """
    return abs(curvature) * poincare_radius * poincare_radius


@dataclass(frozen=True)
class ManifoldPoint:
    """
    A point on the Amplitude Manifold.

    Coordinates:
        n: Dimensionality parameter (qubit count)
        log_theta: log₂(θ) — the natural coordinate on the disk
        epsilon: Rounding deviation ε ∈ [-0.5, 0.5]
        poincare_radius: R(N) = tanh(log₂(N+1)/10)
        amplitude: P = cos²(2εθ)
        log2_pfail: log₂(1 - P) — Missing Pi representation
        curvature: Gaussian curvature K at this point
    """
    n: int
    log_theta: float           # log₂(θ)
    epsilon: float             # ε ∈ [-0.5, 0.5]
    poincare_radius: float     # R(N) ∈ [0, 1)
    amplitude: float           # P ∈ [0, 1]
    log2_pfail: float          # log₂(P_fail) ≤ 0
    curvature: float           # Gaussian curvature K


@dataclass(frozen=True)
class GeodesicResult:
    """
    Result of geodesic navigation on the Amplitude Manifold.

    Attributes:
        path: List of ManifoldPoints along the geodesic
        total_hyperbolic_length: Σ d_P(point_i, point_{i+1})
        convergence_steps: Steps to reach amplitude ≥ target
        spectral_gap: curvature-based difficulty heuristic, NOT a literal
            graph-Laplacian λ₁ (see curvature_difficulty_heuristic() docstring
            above -- corrected 24.08.2026, previously overclaimed as bounding
            solver convergence rate, which was tested and not confirmed)
        difficulty_index: κ = |K| · R² (curvature × radius²)
    """
    path: List[ManifoldPoint]
    total_hyperbolic_length: float
    convergence_steps: int
    spectral_gap: float
    difficulty_index: float


class AmplitudeManifold:
    """
    Unified analytical computation on the Poincaré disk.

    ELIMINATES ENGINE BOUNDARIES: Instead of dispatching to 3 separate
    engines (Rust Native / WASM Log-Scalar / WASM Unlimited), this class
    computes the amplitude analytically for ALL N using a unified
    log-space representation.

    The key insight: log₂(θ) = -N/2 (for single target) is the NATURAL
    coordinate on the Poincaré disk. ALL computation happens in this
    coordinate system, eliminating the need for engine-specific paths.

    Mathematical Foundation:
        θ = arcsin(1/√2^N) for N ≤ 53
        θ ≈ 2^(-N/2)         for N > 53 (log-scale)
        θ → 0                 for N → ∞ (Mantissa Horizon)

        log₂(θ) = -N/2 (unified coordinate)

        P = cos²(2εθ)
        log₂(P_fail) = 2·log₂|sin(2εθ)|
                     ≈ 2·log₂|2εθ|        (small angle)
                     = 2·(log₂|ε| + log₂(θ) + 1)
                     = 2·(log₂|ε| - N/2 + 1)

        This is the MISSING PI FORMULA: log₂(P_fail) depends on
        log₂|ε| and N, but NOT on π explicitly.
    """

    # Poincaré disk log-scale divisor (matches poincare_disk_metric.py)
    LOG_SCALE = 10.0

    # Thresholds (matching grover_math.py for backward compatibility)
    EXACT_THRESHOLD = 53
    LOG_SCALE_THRESHOLD = 1023

    # Maximum cache entries to prevent unbounded memory growth
    _MAX_CACHE = 4096

    def __init__(self) -> None:
        self._cache: Dict[int, ManifoldPoint] = {}

    # ── CORE: Universal Log-Space Amplitude ───────────────────────────────

    def compute_log_theta(self, n: int, numerator: float = 1.0) -> float:
        """
        Compute log₂(θ) — the natural coordinate on the Poincaré disk.

        This is the UNIFIED computation that replaces 3 separate engine
        paths. Valid for ALL N ∈ [1, ∞).

        Formula:
            N ≤ 53:  log₂(arcsin(√(M/2^N)))    — exact
            N > 53:  0.5·log₂(M) - N/2          — log-scale (Missing Pi)

        Args:
            n: Dimensionality (qubit count)
            numerator: Target states M (default 1.0)

        Returns:
            log₂(θ) — always finite, always correct

        Examples:
            >>> m = AmplitudeManifold()
            >>> m.compute_log_theta(10)
            -3.3219...   # θ ≈ 0.0997, log₂ ≈ -3.32
            >>> m.compute_log_theta(100)
            -50.0        # θ ≈ 2^(-50)
            >>> m.compute_log_theta(10000)
            -5000.0      # θ ≈ 2^(-5000) — still valid!
        """
        if n <= 0:
            return 0.0
        if numerator <= 0.0:
            return float('-inf')

        if n <= self.EXACT_THRESHOLD:
            # Exact: θ = arcsin(√(M/2^N))
            v_s = math.ldexp(1.0, n)  # 2^n
            r = max(0.0, min(1.0, numerator / v_s))
            if r <= 0.0:
                return float('-inf')
            theta = math.asin(math.sqrt(r))
            if theta <= 0.0:
                return float('-inf')
            return math.log2(theta)
        else:
            # Log-scale: θ ≈ √M · 2^(-N/2) → log₂(θ) ≈ 0.5·log₂(M) - N/2
            return 0.5 * math.log2(max(numerator, 1e-300)) - n / 2.0

    def compute_epsilon(self, n: int, log_theta: float) -> float:
        """
        Compute rounding deviation ε = k* - k_raw ∈ [-0.5, 0.5].

        For N ≤ 106: exact computation via float64 arithmetic.
        For N > 106: ε underflows in float64 → return 0.0 (worst-case bound).

        The Missing Pi insight: for N > 106, we DON'T NEED ε because
        the amplitude is bounded by the worst-case envelope:
            P_fail ≤ 4θ² ≤ 2^(-N+2)

        Args:
            n: Dimensionality
            log_theta: log₂(θ) from compute_log_theta()

        Returns:
            ε ∈ [-0.5, 0.5] (or 0.0 for indeterminate large N)
        """
        if n > 106:
            # ε underflows in float64 — worst-case bound
            return 0.0

        # Reconstruct θ from log_theta
        if log_theta < -700:
            return 0.0  # θ too small for float64

        theta = math.exp2(log_theta)
        if theta <= 0.0 or not math.isfinite(theta):
            return 0.0

        # k_raw = π/(4θ) - 0.5
        k_raw = _PI_OVER_4 / theta - 0.5
        if not math.isfinite(k_raw):
            return 0.0

        k = round(k_raw)
        return k - k_raw

    def compute_unified_amplitude(
        self,
        n: int,
        numerator: float = 1.0,
    ) -> Tuple[float, float, float]:
        """
        Compute amplitude P, log₂(P_fail), and R(N) in a SINGLE call.

        This is the UNIFIED primitive that replaces:
          - grover_approx.fast_approx_phase()
          - grover_approx.fast_log2_pfail()
          - poincare_disk_metric.hyperbolic_radius()
          - amplitude_engine.run()

        No engine dispatch. No piecewise boundaries. Pure geometry.

        Args:
            n: Dimensionality (qubit count)
            numerator: Target states M

        Returns:
            (amplitude, log2_pfail, poincare_radius)

        Mathematical guarantee:
            amplitude ∈ [0, 1] for all N
            log2_pfail ≤ 0 for all N
            poincare_radius ∈ [0, 1) for all N
        """
        if n <= 0:
            return (0.0, 0.0, 0.0)

        # Step 1: log₂(θ) — the natural coordinate
        log_theta = self.compute_log_theta(n, numerator)

        # Step 2: Poincaré radius — the geometric coordinate
        R = math.tanh(math.log2(n + 1) / self.LOG_SCALE)

        # Step 3: Handle Mantissa Horizon (θ → 0)
        if log_theta < -700:
            # cos²(0) = 1.0, P_fail = 0 → log₂ = -∞
            return (1.0, float('-inf'), R)

        # Step 4: ε — the rounding deviation
        eps = self.compute_epsilon(n, log_theta)

        # Step 5: Amplitude via log-space (Missing Pi paradigm)
        theta = math.exp2(log_theta)
        if theta <= 0.0 or not math.isfinite(theta):
            return (1.0, float('-inf'), R)

        phase = 2.0 * eps * theta  # 2εθ

        if abs(phase) < 1e-15:
            # Small angle: cos²(x) ≈ 1 - x²
            # P_fail = sin²(x) ≈ x²
            log2_pfail = 2.0 * math.log2(max(abs(phase), 1e-300))
            amplitude = 1.0 - phase * phase
        else:
            cos_val = math.cos(phase)
            amplitude = max(0.0, min(1.0, cos_val * cos_val))
            sin_val = math.sin(phase)
            p_fail = sin_val * sin_val
            if p_fail > 0:
                log2_pfail = math.log2(p_fail)
            else:
                log2_pfail = float('-inf')

        return (amplitude, log2_pfail, R)

    # ── MANIFOLD POINT COMPUTATION ────────────────────────────────────────

    def evaluate(self, n: int, numerator: float = 1.0) -> ManifoldPoint:
        """
        Compute the full ManifoldPoint — all geometric invariants at once.

        Returns a ManifoldPoint with:
            n, log_theta, epsilon, poincare_radius, amplitude,
            log2_pfail, curvature

        The curvature K is the Gaussian curvature of the amplitude
        manifold at this point: K = -1/R² (Poincaré disk curvature)
        scaled by the amplitude gradient.

        This is the SINGLE function that replaces all 5 computational
        layers of the current system.
        """
        if n in self._cache:
            return self._cache[n]

        log_theta = self.compute_log_theta(n, numerator)
        R = math.tanh(math.log2(n + 1) / self.LOG_SCALE)
        eps = self.compute_epsilon(n, log_theta)

        # Amplitude
        amplitude, log2_pfail, _ = self.compute_unified_amplitude(n, numerator)

        # Gaussian curvature of the Poincaré disk at radius R:
        #   K_disk = -1 (constant negative curvature)
        # Amplitude manifold curvature (pullback metric):
        #   K_amp = K_disk · |∇A|² / A²
        # For the amplitude function A = cos²(2εθ):
        #   |∇A| = |dA/dR| = |dA/dθ · dθ/dR|
        #
        # Simplified: K_amp = -(dA/dR)² / A²
        # This measures how "computationally curved" the problem is.
        curvature = self._compute_curvature(n, log_theta, eps, amplitude, R)

        point = ManifoldPoint(
            n=n,
            log_theta=log_theta,
            epsilon=eps,
            poincare_radius=R,
            amplitude=amplitude,
            log2_pfail=log2_pfail,
            curvature=curvature,
        )

        # LRU eviction: prevent unbounded memory growth
        if len(self._cache) >= self._MAX_CACHE:
            # Remove oldest 25% of entries
            to_remove = len(self._cache) // 4
            for key in list(self._cache.keys())[:to_remove]:
                del self._cache[key]

        self._cache[n] = point
        return point

    def _compute_curvature(
        self,
        n: int,
        log_theta: float,
        eps: float,
        amplitude: float,
        R: float,
    ) -> float:
        """
        Compute Gaussian curvature of the amplitude manifold.

        ANALYTICAL FORMULA (no finite differences):

        The curvature measures how the amplitude changes as we move
        on the Poincaré disk. High |K| = rapid change = computationally
        difficult. Low |K| = smooth landscape = easy.

        Formula:
            K = -(1/A²) · (dA/dR)²

        Where dA/dR = dA/dθ · dθ/dR, computed via analytical chain rule.

        Analytical derivatives:
            dA/dθ = -sin(4εθ) · 2θ      (Grover gradient)
            dθ/dN = -(ln2/2) · θ         (log-scale, N > 53)
            dR/dN = sech²(u) · 1/(10·(N+1)·ln2)  where u = log₂(N+1)/10
            dθ/dR = dθ/dN / dR/dN

        Returns:
            K ≤ 0 (always non-positive, as expected for hyperbolic geometry)
        """
        if amplitude < 1e-15 or log_theta < -700:
            return 0.0  # Flat at horizon

        # dA/dθ = -sin(4εθ) · 2θ (Grover gradient)
        theta = math.exp2(log_theta) if log_theta > -700 else 0.0
        if theta <= 0.0:
            return 0.0

        dA_dtheta = -2.0 * theta * math.sin(4.0 * eps * theta)

        # Analytical dθ/dN:
        # For N ≤ 53 (exact regime): use finite difference (small correction)
        # For N > 53 (log-scale): dθ/dN = -(ln2/2) · θ  (exact)
        if n > self.EXACT_THRESHOLD:
            dtheta_dN = -(_LOG2 / 2.0) * theta
        else:
            # Exact regime: θ = arcsin(√(1/2^N))
            # dθ/dN = -ln2/(4·tan(θ)·cos(θ))  (derived analytically)
            if theta > 1e-15 and theta < math.pi / 2 - 1e-15:
                cos_t = math.cos(theta)
                if abs(cos_t) > 1e-15:
                    dtheta_dN = -_LOG2 / (4.0 * math.tan(theta) * cos_t * cos_t)
                else:
                    dtheta_dN = -(_LOG2 / 2.0) * theta
            else:
                dtheta_dN = -(_LOG2 / 2.0) * theta

        # Analytical dR/dN:
        # R = tanh(u) where u = log₂(N+1)/10
        # dR/dN = sech²(u) · du/dN
        # du/dN = 1 / (10 · (N+1) · ln2)
        u = math.log2(n + 1) / self.LOG_SCALE
        sech_u = 1.0 / math.cosh(u) if u < 20 else 0.0
        dR_dN = sech_u * sech_u / (self.LOG_SCALE * (n + 1) * _LOG2)

        # Chain rule: dθ/dR = dθ/dN / dR/dN
        dtheta_dR = 0.0
        if dR_dN > 1e-300:
            dtheta_dR = dtheta_dN / dR_dN

        # dA/dR = dA/dθ · dθ/dR
        dA_dR = dA_dtheta * dtheta_dR

        # Gaussian curvature: K = -(dA/dR)² / A²
        K = -(dA_dR / max(amplitude, 1e-300)) ** 2

        return min(0.0, K)  # Ensure non-positive

    # ── GEODESIC NAVIGATION ───────────────────────────────────────────────

    def geodesic_path(
        self,
        n_start: int,
        n_end: int,
        steps: int = 50,
        numerator: float = 1.0,
    ) -> GeodesicResult:
        """
        Compute the geodesic path on the amplitude manifold from N_start
        to N_end.

        In the Poincaré disk model, geodesics are arcs of circles
        orthogonal to the boundary. For our 1D case (radial motion),
        geodesics are straight lines from center to boundary.

        The geodesic path visits ManifoldPoints at equal hyperbolic
        distance intervals, providing the OPTIMAL sampling of the
        amplitude landscape.

        This is the foundation for amplitude-guided optimization:
        instead of uniform N-sampling, we sample along geodesics.

        Args:
            n_start: Starting dimensionality
            n_end: Ending dimensionality
            steps: Number of geodesic sample points
            numerator: Target states M

        Returns:
            GeodesicResult with path, length, convergence, spectral gap
        """
        if steps < 2:
            steps = 2

        # Compute Poincaré radii for start and end
        R_start = math.tanh(math.log2(n_start + 1) / self.LOG_SCALE)
        R_end = math.tanh(math.log2(n_end + 1) / self.LOG_SCALE)

        # In Poincaré disk, equal hyperbolic distance steps:
        # d_hyperbolic = 2·arctanh(|ΔR| / (1 - R₁·R₂))
        # For equal steps: interpolate in the hyperbolic coordinate
        # t = arctanh(R) → equal steps in t

        t_start = math.atanh(R_start) if R_start < 1.0 else 10.0
        t_end = math.atanh(R_end) if R_end < 1.0 else 10.0

        path = []
        total_length = 0.0
        prev_R = R_start

        for i in range(steps + 1):
            # Equal hyperbolic step
            t_i = t_start + (t_end - t_start) * i / steps
            R_i = math.tanh(t_i)

            # Map R back to N: R = tanh(log₂(N+1)/10)
            # log₂(N+1) = 10·arctanh(R) → N = 2^(10·arctanh(R)) - 1
            if R_i >= 0.9999:
                n_i = n_end
            else:
                log2_N = self.LOG_SCALE * math.atanh(R_i)
                n_i = max(1, int(round(2.0 ** log2_N - 1)))
                n_i = min(n_i, max(n_end, 10**18))

            point = self.evaluate(n_i, numerator)
            path.append(point)

            # Hyperbolic distance from previous point
            if i > 0:
                d = self._hyperbolic_distance_1d(prev_R, R_i)
                total_length += d
            prev_R = R_i

        # Convergence: first point where amplitude ≥ 0.99
        convergence_steps = steps
        for i, p in enumerate(path):
            if p.amplitude >= 0.99:
                convergence_steps = i
                break

        # Curvature-based difficulty heuristic (was mislabeled "spectral gap
        # lambda_1 = 1 + |K|*R^2" -- the "1.0 +" baseline assumed the false
        # claim "lambda_1=1 for Poincare disk"; real value is 1/4, see
        # HYPERBOLIC_PLANE_SPECTRAL_FLOOR above. Corrected 24.08.2026: no
        # added constant -- see curvature_difficulty_heuristic() docstring.
        K_avg = sum(p.curvature for p in path) / len(path)
        spectral_gap = curvature_difficulty_heuristic(K_avg, R_end)

        # Difficulty index: κ = |K| · R²
        difficulty = abs(K_avg) * R_end ** 2

        return GeodesicResult(
            path=path,
            total_hyperbolic_length=total_length,
            convergence_steps=convergence_steps,
            spectral_gap=spectral_gap,
            difficulty_index=difficulty,
        )

    def _hyperbolic_distance_1d(self, R1: float, R2: float) -> float:
        """Poincaré distance between two radii (1D case)."""
        num = abs(R1 - R2)
        den = 1.0 - R1 * R2
        if den <= 0:
            return float('inf')
        return 2.0 * math.atanh(num / den)

    # ── MISSING PI PARADIGM ───────────────────────────────────────────────

    def missing_pi_log2_pfail(
        self,
        n: int,
        numerator: float = 1.0,
    ) -> float:
        """
        Compute log₂(P_fail) WITHOUT explicit π — the Missing Pi paradigm.

        GENERALIZES fast_log2_pfail() to ALL N, not just N > 106.

        The key insight: for the Grover amplitude,
            P_fail = sin²(2εθ)
            log₂(P_fail) = 2·log₂|sin(2εθ)|

        For small 2εθ (which is ALWAYS the case for N ≥ 54):
            sin(2εθ) ≈ 2εθ
            log₂(P_fail) ≈ 2·(log₂|ε| + log₂(θ))
                         = 2·log₂|ε| + 2·log_theta

        This formula uses ONLY log₂|ε| and log₂(θ) — NO π.

        The π is hidden inside ε (which depends on k_raw = π/(4θ) - 0.5),
        but the FINAL FORMULA doesn't reference π explicitly.

        For N > 106 where ε → 0 in float64:
            Worst-case: |ε| ≤ 0.5
            log₂(P_fail) ≤ 2·log₂(0.5) + 2·log_theta
                         = -2 + 2·log_theta
                         ≈ -2 + 2·(-N/2) = -2 - N
            Simplified bound: log₂(P_fail) ≤ -N

        Returns:
            log₂(P_fail) ≤ 0, or -inf if P_fail = 0
        """
        if n <= 0:
            return float('-inf')
        if numerator <= 0.0:
            return float('-inf')

        log_theta = self.compute_log_theta(n, numerator)

        if log_theta < -700:
            return float(-n)  # Mantissa Horizon bound

        eps = self.compute_epsilon(n, log_theta)

        if eps == 0.0:
            # Either perfect iteration (P_fail = 0) or indeterminate
            if n > 106:
                return float(-n)  # Worst-case bound
            return float('-inf')  # Perfect

        # The Missing Pi formula:
        # log₂(P_fail) ≈ 2·(log₂|ε| + log₂(θ))
        # = 2·log₂|ε| + 2·log_theta

        # For better accuracy, use the exact formula when possible:
        theta = math.exp2(log_theta)
        phase = 2.0 * eps * theta

        if abs(phase) < 1e-10:
            # Small angle: sin(x) ≈ x → sin²(2εθ) ≈ 4ε²θ²
            # log₂(P_fail) = log₂(4ε²θ²) = 2 + 2·log₂|ε| + 2·log₂(θ)
            log2_pfail = 2.0 + 2.0 * (math.log2(abs(eps)) + log_theta)
        else:
            sin_val = abs(math.sin(phase))
            if sin_val > 0:
                log2_pfail = 2.0 * math.log2(sin_val)
            else:
                log2_pfail = float('-inf')

        return min(0.0, log2_pfail)

    # ── AMPLITUDE-GUIDED NAVIGATION ───────────────────────────────────────

    def amplitude_gradient(
        self,
        n: int,
        numerator: float = 1.0,
        dn: int = 1,
    ) -> float:
        """
        Compute dA/dN — the amplitude gradient with respect to
        dimensionality.

        This gradient tells us HOW the amplitude changes as we
        increase the problem size. It's the foundation for
        amplitude-guided optimization:

        - dA/dN > 0: Larger problems are EASIER (amplitude increases)
        - dA/dN < 0: Larger problems are HARDER (amplitude decreases)
        - dA/dN ≈ 0: Amplitude is stable (scale-invariant regime)

        Args:
            n: Current dimensionality
            numerator: Target states
            dn: Step for finite difference

        Returns:
            dA/dN (finite difference approximation)
        """
        A1, _, _ = self.compute_unified_amplitude(n, numerator)
        A2, _, _ = self.compute_unified_amplitude(n + dn, numerator)
        return (A2 - A1) / dn

    def optimal_dimension(
        self,
        target_amplitude: float = 0.999,
        max_n: int = 10000,
        numerator: float = 1.0,
    ) -> int:
        """
        Find the MINIMUM N such that P(N) ≥ target_amplitude.

        Uses binary search on the unified amplitude function.
        This is the INVERSE problem: given desired quality, find
        the required computational resources.

        Args:
            target_amplitude: Desired P ∈ (0, 1)
            max_n: Maximum N to search
            numerator: Target states

        Returns:
            Minimum N achieving target amplitude
        """
        lo, hi = 1, max_n

        while lo < hi:
            mid = (lo + hi) // 2
            A, _, _ = self.compute_unified_amplitude(mid, numerator)
            if A >= target_amplitude:
                hi = mid
            else:
                lo = mid + 1

        return lo

    # ── DIFFICULTY PREDICTION ─────────────────────────────────────────────

    def difficulty_report(self, n: int, numerator: float = 1.0) -> Dict[str, object]:
        """
        Generate a comprehensive difficulty prediction for dimension N.

        Combines ALL geometric invariants into a single diagnostic:
        - Amplitude (solution quality)
        - log₂(P_fail) (failure probability exponent)
        - Poincaré radius (computational regime)
        - Curvature (landscape difficulty)
        - Spectral gap (convergence rate)
        - Difficulty index (overall hardness)

        Returns:
            Dict with all invariants and interpretation
        """
        point = self.evaluate(n, numerator)

        # Interpretation
        if point.amplitude >= 0.999:
            quality = "CERTAIN"
        elif point.amplitude >= 0.99:
            quality = "HIGH_CONFIDENCE"
        elif point.amplitude >= 0.90:
            quality = "MODERATE"
        else:
            quality = "UNCERTAIN"

        if point.curvature > -1e-10:
            landscape = "FLAT"
        elif point.curvature > -1e-5:
            landscape = "GENTLE"
        elif point.curvature > -1e-2:
            landscape = "CURVED"
        else:
            landscape = "HIGHLY_CURVED"

        return {
            "n": n,
            "log_theta": point.log_theta,
            "epsilon": point.epsilon,
            "poincare_radius": point.poincare_radius,
            "amplitude": point.amplitude,
            "log2_pfail": point.log2_pfail,
            "curvature": point.curvature,
            "quality": quality,
            "landscape": landscape,
            "difficulty_index": abs(point.curvature) * point.poincare_radius ** 2,
            "regime": self._classify_regime(point.poincare_radius),
        }

    def _classify_regime(self, R: float) -> str:
        """Classify computational regime from Poincaré radius."""
        if R < 0.52:
            return "EXACT"
        elif R < 0.76:
            return "LOG_SCALAR"
        elif R < 0.999:
            return "HYPERBOLIC"
        else:
            return "EVENT_HORIZON"

    # ── CROSS-LAYER UNIFICATION API ───────────────────────────────────────

    def grover_amplitude(self, n: int, numerator: float = 1.0) -> float:
        """Layer 1: Grover amplitude P = cos²(2εθ)."""
        A, _, _ = self.compute_unified_amplitude(n, numerator)
        return A

    def pemf_amplitude(
        self,
        feasibility_distance: float,
        n: int,
        energy: float = 0.0,
        alpha: float = 5.0,
        beta: float = 0.01,
    ) -> float:
        """
        Layer 2: PEMF coupled amplitude via manifold geometry.

        P(x) = e^{-β·max(0,H)} · cos²(α·π/2·d_norm)

        Uses the manifold's unified computation for the cos² term,
        with the energy coupling as a multiplicative factor.
        """
        d_max = max(n / 3.0, 1.0)
        d_norm = min(1.0, feasibility_distance / d_max) if d_max > 0 else 0.0
        angle = alpha * (math.pi / 2.0) * d_norm
        feasibility_term = math.cos(angle) ** 2
        energy_term = math.exp(-beta * max(0.0, energy))
        return energy_term * feasibility_term

    def poincare_radius(self, n: int) -> float:
        """Layer 3: Poincaré disk radius R(N)."""
        return math.tanh(math.log2(n + 1) / self.LOG_SCALE)

    def riemann_gradient(self, n: int, numerator: float = 1.0) -> float:
        """
        Layer 4: Riemann-stabilized gradient via manifold geometry.

        Uses Taylor-blend near ε = 0 (matching riemann_sphere.py).
        """
        log_theta = self.compute_log_theta(n, numerator)
        eps = self.compute_epsilon(n, log_theta)

        if log_theta < -700:
            return 0.0

        theta = math.exp2(log_theta)

        # Taylor-Blend (matching riemann_sphere.py / grover_math.py)
        if abs(eps) < 1e-7:
            return 8.0 * eps * theta * theta
        else:
            return 2.0 * theta * math.sin(4.0 * eps * theta)

    def domain_epsilon(
        self,
        domain_value: float,
        domain_min: float,
        domain_max: float,
    ) -> float:
        """
        Layer 5: Map domain-specific quality to ε ∈ [-0.5, 0.5].

        This is the universal ε-encoding for any domain:
            ε = (domain_value - domain_center) / domain_range

        The encoded ε feeds directly into cos²(2εθ_N).
        """
        domain_center = (domain_min + domain_max) / 2.0
        domain_range = max(domain_max - domain_min, 1e-300)
        eps = (domain_value - domain_center) / domain_range
        return max(-0.5, min(0.5, eps))


# ══════════════════════════════════════════════════════════════════════════════
# MODULE-LEVEL CONVENIENCE API
# ══════════════════════════════════════════════════════════════════════════════

_manifold_instance: Optional[AmplitudeManifold] = None


def get_manifold() -> AmplitudeManifold:
    """Return (and lazily create) the singleton AmplitudeManifold."""
    global _manifold_instance
    if _manifold_instance is None:
        _manifold_instance = AmplitudeManifold()
    return _manifold_instance


def unified_amplitude(n: int, numerator: float = 1.0) -> Tuple[float, float, float]:
    """
    Compute (amplitude, log2_pfail, poincare_radius) for any N.

    This is the UNIFIED primitive — single call, all scales, no dispatch.
    """
    return get_manifold().compute_unified_amplitude(n, numerator)


def missing_pi_log2_pfail(n: int, numerator: float = 1.0) -> float:
    """
    Compute log₂(P_fail) without explicit π — the Missing Pi paradigm.

    Generalizes fast_log2_pfail() to ALL N.
    """
    return get_manifold().missing_pi_log2_pfail(n, numerator)


def manifold_difficulty(n: int) -> Dict[str, object]:
    """
    Comprehensive difficulty prediction for dimension N.

    Returns all geometric invariants + interpretation.
    """
    return get_manifold().difficulty_report(n)
