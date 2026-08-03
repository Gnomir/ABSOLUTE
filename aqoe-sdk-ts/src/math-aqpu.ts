/**
 * A.B.S.O.L.U.T.E. SDK — P0+P1+P2 Mathematical Tools + AQPU Simulation
 *
 * Mathematical rigor, geometric optimization, and topological AI tools:
 *   client.math.poincare  → Poincaré disk geometric engine selection
 *   client.math.ricci     → Ricci flow energy landscape smoothing
 *   client.math.riemann   → Riemann sphere atlas for VQE gradients
 *
 * AQPU Simulation & Verification:
 *   client.aqpu.sim       → Amplitude simulation P = cos²(2εθ)
 *   client.aqpu.collapse  → Challenge-response verification
 *   client.aqpu.ring      → SPI ring cluster reliability
 */

import { HttpTransport } from './http.js';

// ─── Mathematical Tools ──────────────────────────────────────────────────────

export interface PoincareRegime {
    hyperbolic_radius: number;
    regime: string;
    engine: string;
    formula: string;
}

export interface RicciResult {
    grid_size: number[];
    iterations: number;
    initial_std: number;
    final_std: number;
    variance_reduction: number;
    formula: string;
}

export interface RiemannGradient {
    epsilon: number;
    theta: number;
    gradient: number;
    chart: string;
    formula: string;
    full_gradient?: number;
    stability?: {
        max_gradient: number;
        min_gradient: number;
        continuity_error: number;
        at_zero: number;
    };
}

export class PoincareModule {
    constructor(private transport: HttpTransport) {}

    async getRegime(qubits: number): Promise<PoincareRegime> {
        return this.transport.get(`/api/v1/math/poincare/${qubits}`) as unknown as Promise<PoincareRegime>;
    }

    async selectEngine(qubits: number): Promise<string> {
        const result = await this.getRegime(qubits);
        return result.engine;
    }
}

export class RicciModule {
    constructor(private transport: HttpTransport) {}

    async smoothLandscape(
        gridSize: number[],
        options: {
            maxIterations?: number;
            convergenceTol?: number;
            learningRate?: number;
        } = {}
    ): Promise<RicciResult> {
        return this.transport.post('/api/v1/math/ricci/smooth', {
            grid_size: gridSize,
            max_iterations: options.maxIterations ?? 100,
            convergence_tol: options.convergenceTol ?? 1e-6,
            learning_rate: options.learningRate ?? 0.01,
        }) as unknown as Promise<RicciResult>;
    }
}

export class RiemannModule {
    constructor(private transport: HttpTransport) {}

    async computeGradient(
        epsilon: number,
        theta: number,
        dEpsilonDOmega?: number
    ): Promise<RiemannGradient> {
        const payload: any = { epsilon, theta };
        if (dEpsilonDOmega !== undefined) {
            payload.d_epsilon_d_omega = dEpsilonDOmega;
        }
        return this.transport.post('/api/v1/math/riemann/gradient', payload) as unknown as Promise<RiemannGradient>;
    }

    async stabilityAnalysis(
        theta: number = 0.5,
        epsilonRange: [number, number] = [-1e-6, 1e-6],
        numPoints: number = 1000
    ): Promise<RiemannGradient['stability']> {
        const result = await this.transport.post('/api/v1/math/riemann/stability', {
            theta,
            epsilon_range: epsilonRange,
            num_points: numPoints,
        });
        return (result as any).stability;
    }
}

export class MathModule {
    public readonly poincare: PoincareModule;
    public readonly ricci: RicciModule;
    public readonly riemann: RiemannModule;

    constructor(transport: HttpTransport) {
        this.poincare = new PoincareModule(transport);
        this.ricci = new RicciModule(transport);
        this.riemann = new RiemannModule(transport);
    }
}

// ─── AQPU Simulation & Verification ──────────────────────────────────────────

export interface AQPUResult {
    N: number;
    P: number;
    regime: string;
    theta: number;
    epsilon: number;
    elapsed_us: number;
}

export interface CollapseResult {
    N: number;
    P_ref: number;
    P_chip: number;
    delta: number;
    tau: number;
    math_ok: boolean;
    hmac_ok: boolean;
    verdict: string;
    cert_hash: string;
}

export interface RingNode {
    node: number;
    N: number;
    P: number;
    regime: string;
    reliability: string;
}

export interface RingResult {
    nodes: RingNode[];
    P_c: number;
    reliability: string;
    cluster_cert: string;
    formula: string;
}

export class AQPUModule {
    constructor(private transport: HttpTransport) {}

    async sim(qubits: number): Promise<AQPUResult> {
        return this.transport.post('/api/v1/aqpu/sim', { qubits }) as unknown as Promise<AQPUResult>;
    }

    async simBatch(qubitsList: number[]): Promise<AQPUResult[]> {
        return this.transport.post('/api/v1/aqpu/sim/batch', {
            qubits_list: qubitsList,
        }) as unknown as Promise<AQPUResult[]>;
    }

    async collapse(
        n: number = 64,
        options: {
            tau?: number;
            simulate?: boolean;
            port?: string;
            chip?: string;
        } = {}
    ): Promise<CollapseResult> {
        return this.transport.post('/api/v1/aqpu/collapse', {
            n,
            tau: options.tau ?? 1e-4,
            simulate: options.simulate ?? true,
            port: options.port ?? 'SIM',
            chip: options.chip ?? 'stm32h743',
        }) as unknown as Promise<CollapseResult>;
    }

    async ring(
        nodes: number = 3,
        options: {
            qubits?: number[];
            simulate?: boolean;
        } = {}
    ): Promise<RingResult> {
        const payload: any = {
            nodes,
            simulate: options.simulate ?? true,
        };
        if (options.qubits) {
            payload.qubits = options.qubits;
        }
        return this.transport.post('/api/v1/aqpu/ring', payload) as unknown as Promise<RingResult>;
    }
}
