/**
 * A.B.S.O.L.U.T.E. SDK — P0+P1+P2 Mathematical Tools
 * 
 * Mathematical rigor, geometric optimization, and topological AI tools:
 *   client.math.poincare  → Poincaré disk geometric engine selection
 *   client.math.ricci     → Ricci flow energy landscape smoothing
 *   client.math.riemann   → Riemann sphere atlas for VQE gradients
 */

import type { HttpTransport } from "./http.js";

export interface PoincareRegimeResult {
    qubits: number;
    hyperbolic_radius: number;
    regime: string;
    selected_engine: string;
    formula: string;
}

// Found live 2026-08-03: /api/v1/math/ricci/smooth never returns grid_size
// or iterations at all. variance_reduction is also already a percentage
// (e.g. 76.25), not a 0-1 fraction — the class docstring's `* 100` example
// above would show 7625%.
export interface RicciSmoothResult {
    convergence: boolean;
    initial_variance: number;
    final_variance: number;
    variance_reduction: number;
}

export interface RicciCurvatureResult {
    grid_size: number[];
    point: number[];
    curvature: number;
    interpretation: string;
}

// Found live 2026-08-03: /api/v1/math/riemann/gradient never echoes back
// `theta` (an input param) — real response has `amplitude` and `formula`
// instead.
export interface RiemannGradientResult {
    epsilon: number;
    gradient: number;
    chart: string;
    continuity: string;
    amplitude: number;
    formula: string;
    full_gradient?: number;
}

export interface RiemannStabilityResult {
    theta: number;
    epsilon_range: [number, number];
    num_points: number;
    max_gradient: number;
    min_gradient: number;
    continuity_error: number;
    is_stable: boolean;
}

/**
 * P1: Poincaré disk metric for geometric engine selection.
 * 
 * Maps qubit count N to hyperbolic radius R(N) = tanh(N/1023),
 * replacing artificial thresholds with natural geometric boundaries.
 * 
 * Complexity: O(1) with caching
 */
export class PoincareModule {
    constructor(private readonly t: HttpTransport) { }

    /**
     * Get geometric regime for given qubit count.
     * 
     * @param qubits - Number of qubits (mathematical dimensionality parameter)
     * @returns Dict with hyperbolic radius, regime classification, and engine recommendation
     * 
     * @example
     * ```typescript
     * const result = await client.math.poincare.getRegime(1023);
     * console.log(result.hyperbolic_radius); // 0.761594
     * console.log(result.regime);             // "hyperbolic"
     * ```
     */
    getRegime(qubits: number): Promise<PoincareRegimeResult> {
        return this.t.get<PoincareRegimeResult>(`/api/v1/math/poincare/${qubits}`);
    }

    /**
     * Select optimal computational engine based on geometric regime.
     * 
     * @param qubits - Number of qubits
     * @returns Engine name
     * 
     * Regime Selection:
     * - R < 0.099   → rust_native (N < 106)
     * - 0.099-0.762 → asymptotic_crossover (106-1023)
     * - 0.762-0.999 → wasm_log_tensor (1024-10000)
     * - R ≥ 0.9999  → wasm_unlimited_sovereign (N ≥ 10000)
     */
    async selectEngine(qubits: number): Promise<string> {
        const result = await this.getRegime(qubits);
        return result.regime || "wasm_log_tensor";
    }

    capabilities(): Promise<Record<string, unknown>> {
        return this.t.get("/api/v1/math/poincare/capabilities");
    }
}

/**
 * P2: Ricci flow for energy landscape smoothing.
 * 
 * Applies Hamilton's Ricci flow equation ∂g/∂t = -2·Ric(g)
 * to smooth protein folding energy landscapes, transforming
 * probabilistic random walks into deterministic geodesic descent.
 * 
 * Complexity: O(N·D²) per iteration, typically 8-15 iterations
 */
export class RicciModule {
    constructor(private readonly t: HttpTransport) { }

    /**
     * Smooth energy landscape using Ricci flow.
     * 
     * @param options - Grid size and flow parameters
     * @returns Smoothed landscape statistics and iteration count
     * 
     * @example
     * ```typescript
     * const result = await client.math.ricci.smoothLandscape({
     *   gridSize: [10, 10]
     * });
     * console.log(`Converged in ${result.iterations} iterations`);
     * console.log(`Variance reduction: ${(result.variance_reduction * 100).toFixed(1)}%`);
     * ```
     * 
     * Mathematical Background:
     * - Ollivier-Ricci curvature: Ric(x,y) = 1 - W(m_x, m_y) / d(x,y)
     * - Hamilton's flow: ∂g/∂t = -2·Ric(g)
     * - Curvature interpretation:
     *   Ric > 0 → Local minimum (stable conformation)
     *   Ric < 0 → Saddle point (transition state)
     *   Ric ≈ 0 → Flat region (random coil)
     */
    smoothLandscape(options: {
        gridSize: number[];
        maxIterations?: number;
        convergenceTol?: number;
        learningRate?: number;
    }): Promise<RicciSmoothResult> {
        const {
            gridSize,
            maxIterations = 100,
            convergenceTol = 1e-6,
            learningRate = 0.01,
        } = options;

        return this.t.post<RicciSmoothResult>("/api/v1/math/ricci/smooth", {
            grid_size: gridSize,
            max_iterations: maxIterations,
            convergence_tol: convergenceTol,
            learning_rate: learningRate,
        });
    }

    /**
     * Compute Ollivier-Ricci curvature at specific point.
     * 
     * @param options - Grid size and point coordinates
     * @returns Curvature value and interpretation
     */
    computeCurvature(options: {
        gridSize: number[];
        point: number[];
    }): Promise<RicciCurvatureResult> {
        return this.t.post<RicciCurvatureResult>("/api/v1/math/ricci/curvature", {
            grid_size: options.gridSize,
            point: options.point,
        });
    }

    capabilities(): Promise<Record<string, unknown>> {
        return this.t.get("/api/v1/math/ricci/capabilities");
    }
}

/**
 * P2: Riemann sphere atlas for stable VQE gradient computation.
 * 
 * Provides two-chart manifold on Riemann sphere S² ≅ ℂ ∪ {∞}
 * for stable VQE gradient computation near ε = 0, preventing
 * coordinate singularity at North Pole.
 * 
 * Complexity: O(1) per gradient computation
 */
export class RiemannModule {
    constructor(private readonly t: HttpTransport) { }

    /**
     * Compute VQE gradient using Riemann sphere atlas.
     * 
     * @param options - VQE parameters (epsilon, theta, optional chain rule)
     * @returns Gradient value, chart selection, and continuity info
     * 
     * @example
     * ```typescript
     * // Gradient at North Pole (ε = 0)
     * const result = await client.math.riemann.computeGradient({
     *   epsilon: 0.0,
     *   theta: 0.5
     * });
     * console.log(result.gradient); // 0.0 (stable, no explosion!)
     * 
     * // Full VQE gradient via chain rule
     * const fullResult = await client.math.riemann.computeGradient({
     *   epsilon: 1e-8,
     *   theta: 0.5,
     *   dEpsilonDOmega: 2.5
     * });
     * console.log(fullResult.full_gradient); // ∇_ω P_fail
     * ```
     * 
     * Mathematical Background:
     * - Chart 1 (|ε| ≥ 10⁻⁷): ∂P_fail/∂ε = 16εθ·sin(4εθ)
     * - Chart 2 (|ε| < 10⁻⁷): ∂P_fail/∂ε ≈ 16εθ² - (64/3)ε³θ⁴
     * - Blending: Cubic Hermite w(t) = 3t² - 2t³ (C^1 continuity)
     * - Chain rule: ∇_ω P_fail = (∂P_fail/∂ε) · (∇_ω ε)
     * 
     * Note:
     * O(M⁴) caveat: Full VQE gradient includes classical electronic
     * integrals ∇_ω ε which are O(M⁴) where M = number of basis functions.
     * The atlas gradient ∂P_fail/∂ε is O(1), but chain rule term is O(M⁴).
     */
    computeGradient(options: {
        epsilon: number;
        theta: number;
        dEpsilonDOmega?: number;
    }): Promise<RiemannGradientResult> {
        const payload: Record<string, any> = {
            epsilon: options.epsilon,
            theta: options.theta,
        };
        if (options.dEpsilonDOmega !== undefined) {
            payload.d_epsilon_d_omega = options.dEpsilonDOmega;
        }

        return this.t.post<RiemannGradientResult>("/api/v1/math/riemann/gradient", payload);
    }

    /**
     * Analyze gradient stability across ε = 0 (North Pole).
     * 
     * @param options - Stability analysis parameters
     * @returns Stability metrics (max gradient, continuity error, etc.)
     * 
     * @example
     * ```typescript
     * const result = await client.math.riemann.stabilityAnalysis({
     *   theta: 0.5
     * });
     * console.log(`Continuity error: ${result.continuity_error.toExponential(2)}`);
     * // Should be < 1e-6 for C^1 continuity
     * ```
     */
    stabilityAnalysis(options: {
        theta?: number;
        epsilonRange?: [number, number];
        numPoints?: number;
    }): Promise<RiemannStabilityResult> {
        const {
            theta = 0.5,
            epsilonRange = [-1e-6, 1e-6],
            numPoints = 1000,
        } = options;

        return this.t.post<RiemannStabilityResult>("/api/v1/math/riemann/stability", {
            theta,
            epsilon_range: epsilonRange,
            num_points: numPoints,
        });
    }

    capabilities(): Promise<Record<string, unknown>> {
        return this.t.get("/api/v1/math/riemann/capabilities");
    }
}

/**
 * P0+P1+P2 Mathematical Tools — Unified interface.
 * 
 * Provides access to:
 * - Poincaré disk metric (P1: Geometric engine selection)
 * - Ricci flow (P2: Energy landscape smoothing)
 * - Riemann sphere atlas (P2: VQE gradient stability)
 * 
 * @example
 * ```typescript
 * import { AbsoluteClient } from "@absolute/sdk";
 * 
 * const client = new AbsoluteClient({
 *   baseUrl: "https://api.absolute.systems",
 *   licenseKey: "ABS-PRO-2026-XXXXXXXX"
 * });
 * 
 * // P1: Geometric engine selection
 * const engine = await client.math.poincare.selectEngine(2048);
 * 
 * // P2: Protein folding with Ricci flow
 * const result = await client.math.ricci.smoothLandscape({
 *   gridSize: [20, 20]
 * });
 * 
 * // P2: Stable VQE gradients
 * const gradient = await client.math.riemann.computeGradient({
 *   epsilon: 0.0,
 *   theta: 0.5
 * });
 * ```
 */
export class MathModule {
    readonly poincare: PoincareModule;
    readonly ricci: RicciModule;
    readonly riemann: RiemannModule;

    constructor(transport: HttpTransport) {
        this.poincare = new PoincareModule(transport);
        this.ricci = new RicciModule(transport);
        this.riemann = new RiemannModule(transport);
    }

    async capabilities(): Promise<Record<string, unknown>> {
        const [poincare, ricci, riemann] = await Promise.all([
            this.poincare.capabilities(),
            this.ricci.capabilities(),
            this.riemann.capabilities(),
        ]);

        return { poincare, ricci, riemann };
    }
}
