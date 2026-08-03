"""
A.B.S.O.L.U.T.E. SDK (aqoe namespace) — P0+P1+P2 Mathematical Tools

Merged from sdk-python/absolute_sdk/math_tools.py into aqoe namespace.

Mathematical rigor, geometric optimization, and topological AI tools:
  client.math.poincare  → Poincaré disk geometric engine selection
  client.math.ricci     → Ricci flow energy landscape smoothing
  client.math.riemann   → Riemann sphere atlas for VQE gradients
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from aqoe._http import HttpTransport


class PoincareModule:
    """
    P1: Poincaré disk metric for geometric engine selection.

    Maps qubit count N to hyperbolic radius R(N) = tanh(N/1023),
    replacing artificial thresholds with natural geometric boundaries.

    Complexity: O(1) with caching
    """

    def __init__(self, transport: "HttpTransport") -> None:
        self._t = transport

    def get_regime(self, qubits: int) -> dict[str, Any]:
        """
        Get geometric regime for given qubit count.

        Args:
            qubits: Number of qubits (mathematical dimensionality parameter).

        Returns:
            Dict with hyperbolic radius, regime classification, and engine recommendation.

        Example:
            >>> result = client.math.poincare.get_regime(1023)
            >>> print(result["hyperbolic_radius"])  # 0.761594
            >>> print(result["regime"])              # "hyperbolic"
        """
        return self._t.get(f"/math/poincare/{qubits}")

    def select_engine(self, qubits: int) -> str:
        """
        Select optimal computational engine based on geometric regime.

        Args:
            qubits: Number of qubits.

        Returns:
            Engine name: "rust_native", "asymptotic_crossover",
                        "wasm_log_tensor", or "wasm_unlimited_sovereign".

        Regime Selection:
            - R < 0.590   → rust_native (N < 106)
            - 0.590-0.762 → asymptotic_crossover (106-1023)
            - 0.762-0.999 → wasm_log_tensor (1024-10000)
            - R ≥ 0.9999  → wasm_unlimited_sovereign (N ≥ 10000)
        """
        result = self.get_regime(qubits)
        return result.get("regime", "wasm_log_tensor")

    def capabilities(self) -> dict[str, Any]:
        """Return Poincaré disk metric capabilities."""
        return self._t.get("/math/poincare/capabilities")


class RicciModule:
    """
    P2: Ricci flow for energy landscape smoothing.

    Applies Hamilton's Ricci flow equation ∂g/∂t = -2·Ric(g)
    to smooth protein folding energy landscapes, transforming
    probabilistic random walks into deterministic geodesic descent.

    Complexity: O(N·D²) per iteration, typically 8-15 iterations
    """

    def __init__(self, transport: "HttpTransport") -> None:
        self._t = transport

    def smooth_landscape(
        self,
        grid_size: list[int],
        max_iterations: int = 100,
        convergence_tol: float = 1e-6,
        learning_rate: float = 0.01,
    ) -> dict[str, Any]:
        """
        Smooth energy landscape using Ricci flow.

        Args:
            grid_size: Landscape dimensions (e.g., [10, 10] for 2D).
            max_iterations: Maximum flow iterations (default: 100).
            convergence_tol: Convergence tolerance (default: 1e-6).
            learning_rate: Flow step size (default: 0.01).

        Returns:
            Dict with smoothed landscape statistics and iteration count.

        Example:
            >>> result = client.math.ricci.smooth_landscape([10, 10])
            >>> print(f"Converged in {result['iterations']} iterations")
            >>> print(f"Variance reduction: {result['variance_reduction']:.1%}")

        Mathematical Background:
            - Ollivier-Ricci curvature: Ric(x,y) = 1 - W(m_x, m_y) / d(x,y)
            - Hamilton's flow: ∂g/∂t = -2·Ric(g)
            - Curvature interpretation:
                Ric > 0 → Local minimum (stable conformation)
                Ric < 0 → Saddle point (transition state)
                Ric ≈ 0 → Flat region (random coil)
        """
        payload: dict[str, Any] = {
            "grid_size": grid_size,
            "max_iterations": max_iterations,
            "convergence_tol": convergence_tol,
            "learning_rate": learning_rate,
        }
        return self._t.post("/math/ricci/smooth", payload)

    def compute_curvature(
        self,
        grid_size: list[int],
        point: list[int],
    ) -> dict[str, Any]:
        """
        Compute Ollivier-Ricci curvature at specific point.

        Args:
            grid_size: Landscape dimensions.
            point: Coordinates to evaluate (e.g., [5, 5]).

        Returns:
            Dict with curvature value and interpretation.
        """
        payload = {
            "grid_size": grid_size,
            "point": point,
        }
        return self._t.post("/math/ricci/curvature", payload)

    def capabilities(self) -> dict[str, Any]:
        """Return Ricci flow capabilities."""
        return self._t.get("/math/ricci/capabilities")


class RiemannModule:
    """
    P2: Riemann sphere atlas for stable VQE gradient computation.

    Provides two-chart manifold on Riemann sphere S² ≅ ℂ ∪ {∞}
    for stable VQE gradient computation near ε = 0, preventing
    coordinate singularity at North Pole.

    Complexity: O(1) per gradient computation
    """

    def __init__(self, transport: "HttpTransport") -> None:
        self._t = transport

    def compute_gradient(
        self,
        epsilon: float,
        theta: float,
        d_epsilon_d_omega: float | None = None,
    ) -> dict[str, Any]:
        """
        Compute VQE gradient using Riemann sphere atlas.

        Args:
            epsilon: VQE parameter (ε). At ε = 0, uses Taylor expansion.
            theta: VQE angle parameter (θ).
            d_epsilon_d_omega: Optional dε/dω for full chain rule gradient.

        Returns:
            Dict with gradient value, chart selection, and continuity info.

        Example:
            >>> # Gradient at North Pole (ε = 0)
            >>> result = client.math.riemann.compute_gradient(0.0, 0.5)
            >>> print(result["gradient"])  # 0.0 (stable, no explosion!)

            >>> # Full VQE gradient via chain rule
            >>> result = client.math.riemann.compute_gradient(
            ...     epsilon=1e-8,
            ...     theta=0.5,
            ...     d_epsilon_d_omega=2.5
            ... )
            >>> print(result["full_gradient"])  # ∇_ω P_fail

        Mathematical Background:
            - Chart 1 (|ε| ≥ 10⁻⁷): ∂P_fail/∂ε = 16εθ·sin(4εθ)
            - Chart 2 (|ε| < 10⁻⁷): ∂P_fail/∂ε ≈ 16εθ² - (64/3)ε³θ⁴
            - Blending: Cubic Hermite w(t) = 3t² - 2t³ (C^1 continuity)
            - Chain rule: ∇_ω P_fail = (∂P_fail/∂ε) · (∇_ω ε)

        Note:
            O(M⁴) caveat: Full VQE gradient includes classical electronic
            integrals ∇_ω ε which are O(M⁴) where M = number of basis functions.
            The atlas gradient ∂P_fail/∂ε is O(1), but chain rule term is O(M⁴).
        """
        payload: dict[str, Any] = {
            "epsilon": epsilon,
            "theta": theta,
        }
        if d_epsilon_d_omega is not None:
            payload["d_epsilon_d_omega"] = d_epsilon_d_omega

        return self._t.post("/math/riemann/gradient", payload)

    def stability_analysis(
        self,
        theta: float = 0.5,
        epsilon_range: tuple[float, float] = (-1e-6, 1e-6),
        num_points: int = 1000,
    ) -> dict[str, Any]:
        """
        Analyze gradient stability across ε = 0 (North Pole).

        Args:
            theta: VQE angle parameter.
            epsilon_range: (min, max) epsilon values to test.
            num_points: Number of test points.

        Returns:
            Dict with stability metrics (max gradient, continuity error, etc.).

        Example:
            >>> result = client.math.riemann.stability_analysis(theta=0.5)
            >>> print(f"Continuity error: {result['continuity_error']:.2e}")
            >>> # Should be < 1e-6 for C^1 continuity
        """
        payload = {
            "theta": theta,
            "epsilon_range": list(epsilon_range),
            "num_points": num_points,
        }
        return self._t.post("/math/riemann/stability", payload)

    def capabilities(self) -> dict[str, Any]:
        """Return Riemann sphere atlas capabilities."""
        return self._t.get("/math/riemann/capabilities")


class MathModule:
    """
    P0+P1+P2 Mathematical Tools — Unified interface.

    Provides access to:
    - Poincaré disk metric (P1: Geometric engine selection)
    - Ricci flow (P2: Energy landscape smoothing)
    - Riemann sphere atlas (P2: VQE gradient stability)

    Usage:
        >>> from aqoe import AqoeClient
        >>> client = AbsoluteClient(base_url="https://api.absolute.systems")
        >>>
        >>> # P1: Geometric engine selection
        >>> engine = client.math.poincare.select_engine(2048)
        >>>
        >>> # P2: Protein folding with Ricci flow
        >>> result = client.math.ricci.smooth_landscape([20, 20])
        >>>
        >>> # P2: Stable VQE gradients
        >>> gradient = client.math.riemann.compute_gradient(0.0, 0.5)
    """

    def __init__(self, transport: "HttpTransport") -> None:
        self._t = transport
        self.poincare = PoincareModule(transport)
        self.ricci = RicciModule(transport)
        self.riemann = RiemannModule(transport)

    def capabilities(self) -> dict[str, Any]:
        """Return all mathematical tools capabilities."""
        return {
            "poincare": self.poincare.capabilities(),
            "ricci": self.ricci.capabilities(),
            "riemann": self.riemann.capabilities(),
        }
