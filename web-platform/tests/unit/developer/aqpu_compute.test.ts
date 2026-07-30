/**
 * Tests for aqpuComputeP — O(1) client-side sandbox engine
 * (extracted from developer/page.tsx for isolated unit testing)
 */

// ── Inline copy of the function (keeps test self-contained) ──────────────────

interface SandboxResult {
    P: number;
    regime: string;
    theta: number;
    epsilon: number;
    nines: string;
}

function aqpuComputeP(N: number): SandboxResult {
    if (N > 1023) {
        return { P: 1.0, regime: 'III  (N>1023 → P=1.0 analytically)', theta: 0.0, epsilon: 0.0, nines: '∞' };
    }
    const theta = Math.pow(2, -(N / 2));
    const k_raw = Math.PI / (4.0 * theta) - 0.5;
    const k_opt = Math.round(k_raw);
    const epsilon = k_opt - k_raw;
    const P = Math.pow(Math.cos(2.0 * epsilon * theta), 2);
    const regime = N <= 53
        ? 'I    (N≤53,  bit-trick exact)'
        : 'II   (54≤N≤1023, log-scale)';
    const nines = P >= 1.0 ? '∞' : (-Math.log10(1.0 - P)).toFixed(2) + ' nines';
    return { P, regime, theta, epsilon, nines };
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('aqpuComputeP — O(1) Grover amplitude', () => {

    describe('Regime I (N ≤ 53)', () => {
        it('N=4: P ≈ 0.9682 (within 1e-3 of reference)', () => {
            const { P, regime } = aqpuComputeP(4);
            expect(regime).toContain('I');
            expect(Math.abs(P - 0.96826133)).toBeLessThan(1e-3);
        });

        it('N=1: P in (0, 1]', () => {
            const { P, regime } = aqpuComputeP(1);
            expect(regime).toContain('I');
            expect(P).toBeGreaterThan(0);
            expect(P).toBeLessThanOrEqual(1);
        });

        it('N=16: cos²(2εθ) identity holds', () => {
            const { P, theta, epsilon } = aqpuComputeP(16);
            const expected = Math.pow(Math.cos(2.0 * epsilon * theta), 2);
            expect(Math.abs(P - expected)).toBeLessThan(1e-12);
        });

        it('N=53: regime I, P > 0.999', () => {
            const { P, regime } = aqpuComputeP(53);
            expect(regime).toContain('I');
            expect(P).toBeGreaterThan(0.999);
        });
    });

    describe('Regime II (54 ≤ N ≤ 1023)', () => {
        it('N=54: regime II', () => {
            const { regime } = aqpuComputeP(54);
            expect(regime).toContain('II');
        });

        it('N=64: P > 0.9999', () => {
            const { P, regime } = aqpuComputeP(64);
            expect(regime).toContain('II');
            expect(P).toBeGreaterThan(0.9999);
        });

        it('N=1023: regime II, P > 0.999', () => {
            const { P, regime } = aqpuComputeP(1023);
            expect(regime).toContain('II');
            expect(P).toBeGreaterThan(0.999);
        });
    });

    describe('Regime III (N > 1023)', () => {
        it('N=1024: P = 1.0 exactly', () => {
            const { P, regime } = aqpuComputeP(1024);
            expect(regime).toContain('III');
            expect(P).toBe(1.0);
        });

        it('N=5000000000: P = 1.0 exactly', () => {
            const { P } = aqpuComputeP(5_000_000_000);
            expect(P).toBe(1.0);
        });

        it('Regime III: nines = ∞', () => {
            const { nines } = aqpuComputeP(2048);
            expect(nines).toBe('∞');
        });
    });

    describe('P in [0, 1] for all regimes', () => {
        const cases = [1, 4, 16, 53, 54, 256, 512, 1023, 1024, 1_000_000];
        test.each(cases)('N=%i: P ∈ [0, 1]', N => {
            const { P } = aqpuComputeP(N);
            expect(P).toBeGreaterThanOrEqual(0);
            expect(P).toBeLessThanOrEqual(1);
        });
    });

    describe('epsilon ∈ [−0.5, 0.5]', () => {
        const cases = [4, 16, 64, 100, 512, 1023];
        test.each(cases)('N=%i: ε ∈ [−0.5, 0.5]', N => {
            const { epsilon } = aqpuComputeP(N);
            expect(epsilon).toBeGreaterThanOrEqual(-0.5);
            expect(epsilon).toBeLessThanOrEqual(0.5);
        });
    });

    describe('theta decreases with N', () => {
        it('θ(N=4) > θ(N=16) > θ(N=64)', () => {
            const t4  = aqpuComputeP(4).theta;
            const t16 = aqpuComputeP(16).theta;
            const t64 = aqpuComputeP(64).theta;
            expect(t4).toBeGreaterThan(t16);
            expect(t16).toBeGreaterThan(t64);
        });
    });

    describe('nines reliability string', () => {
        it('P=0.9 → nines string contains numeric value', () => {
            // Artificially check format: "X.XX nines"
            const { nines } = aqpuComputeP(4);
            expect(nines).toMatch(/^\d+\.\d+ nines$/);
        });

        it('P=1.0 (Regime III) → ∞', () => {
            expect(aqpuComputeP(2048).nines).toBe('∞');
        });
    });
});
