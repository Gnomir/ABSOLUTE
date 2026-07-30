/**
 * Tests for pure helper functions in developer/page.tsx — Sandbox tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function isSandboxKeyFormat(key: string): boolean {
    return key.startsWith('aqoe_test_');
}

function sandboxBadgeLabel(isSandbox: boolean): string {
    return isSandbox ? 'SANDBOX' : 'LIVE';
}

function formatSandboxEngine(engine: string): string {
    if (engine === 'rust_native')     return 'Rust Native (O(1))';
    if (engine === 'wasm_log_scalar') return 'WASM Log-Scalar (O(1))';
    if (engine === 'python')          return 'Python Fallback';
    if (engine === 'sandbox_mock')    return 'Sandbox Mock';
    return engine;
}

function sandboxCatalogLabel(slug: string): string {
    if (slug === 'compute_amplitude')  return 'Compute Amplitude';
    if (slug === 'pharma_screen')      return 'Drug Screening';
    if (slug === 'logistics_optimize') return 'Route Optimization';
    if (slug === 'finance_risk')       return 'Portfolio Risk';
    if (slug === 'benchmark_quick')    return 'Quick Benchmark';
    return slug;
}

// ── isSandboxKeyFormat ────────────────────────────────────────────────────────

describe('isSandboxKeyFormat', () => {
    it('aqoe_test_* → true', () => {
        expect(isSandboxKeyFormat('aqoe_test_abc123def456')).toBe(true);
    });

    it('aqoe_live_* → false', () => {
        expect(isSandboxKeyFormat('aqoe_live_abc123def456')).toBe(false);
    });

    it('empty string → false', () => {
        expect(isSandboxKeyFormat('')).toBe(false);
    });

    it('partial prefix → false', () => {
        expect(isSandboxKeyFormat('aqoe_')).toBe(false);
        expect(isSandboxKeyFormat('aqoe_tes')).toBe(false);
    });

    it('random string → false', () => {
        expect(isSandboxKeyFormat('sk_live_xyz')).toBe(false);
    });
});

// ── sandboxBadgeLabel ─────────────────────────────────────────────────────────

describe('sandboxBadgeLabel', () => {
    it('true → "SANDBOX"', () => {
        expect(sandboxBadgeLabel(true)).toBe('SANDBOX');
    });

    it('false → "LIVE"', () => {
        expect(sandboxBadgeLabel(false)).toBe('LIVE');
    });

    it('SANDBOX label is uppercase', () => {
        expect(sandboxBadgeLabel(true)).toMatch(/^[A-Z]+$/);
    });

    it('LIVE label is uppercase', () => {
        expect(sandboxBadgeLabel(false)).toMatch(/^[A-Z]+$/);
    });
});

// ── formatSandboxEngine ───────────────────────────────────────────────────────

describe('formatSandboxEngine', () => {
    it('rust_native → human label', () => {
        expect(formatSandboxEngine('rust_native')).toBe('Rust Native (O(1))');
    });

    it('wasm_log_scalar → human label', () => {
        expect(formatSandboxEngine('wasm_log_scalar')).toBe('WASM Log-Scalar (O(1))');
    });

    it('python → human label', () => {
        expect(formatSandboxEngine('python')).toBe('Python Fallback');
    });

    it('sandbox_mock → human label', () => {
        expect(formatSandboxEngine('sandbox_mock')).toBe('Sandbox Mock');
    });

    it('rust_native and wasm_log_scalar both contain O(1)', () => {
        expect(formatSandboxEngine('rust_native')).toContain('O(1)');
        expect(formatSandboxEngine('wasm_log_scalar')).toContain('O(1)');
    });

    it('unknown engine → echoes input', () => {
        expect(formatSandboxEngine('custom_engine')).toBe('custom_engine');
    });

    it('empty string → empty string', () => {
        expect(formatSandboxEngine('')).toBe('');
    });
});

// ── sandboxCatalogLabel ───────────────────────────────────────────────────────

describe('sandboxCatalogLabel', () => {
    it('compute_amplitude → "Compute Amplitude"', () => {
        expect(sandboxCatalogLabel('compute_amplitude')).toBe('Compute Amplitude');
    });

    it('pharma_screen → "Drug Screening"', () => {
        expect(sandboxCatalogLabel('pharma_screen')).toBe('Drug Screening');
    });

    it('logistics_optimize → "Route Optimization"', () => {
        expect(sandboxCatalogLabel('logistics_optimize')).toBe('Route Optimization');
    });

    it('finance_risk → "Portfolio Risk"', () => {
        expect(sandboxCatalogLabel('finance_risk')).toBe('Portfolio Risk');
    });

    it('benchmark_quick → "Quick Benchmark"', () => {
        expect(sandboxCatalogLabel('benchmark_quick')).toBe('Quick Benchmark');
    });

    it('unknown slug → echoes input', () => {
        expect(sandboxCatalogLabel('custom_endpoint')).toBe('custom_endpoint');
    });
});
