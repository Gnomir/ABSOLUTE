/**
 * Tests for cascade screening UI helpers — Session 167
 * (inline copies — project convention)
 */

// ── Inline helpers ────────────────────────────────────────────────────────────

function stageTypeLabel(stageType: string): string {
    if (stageType === 'lipinski') return 'Lipinski RO5';
    if (stageType === 'admet')    return 'ADMET + Binding';
    if (stageType === 'vqe')      return 'VQE Composite';
    return stageType.toUpperCase();
}

function stageTypeColor(stageType: string): string {
    if (stageType === 'lipinski') return 'var(--cyan)';
    if (stageType === 'admet')    return 'var(--mint)';
    if (stageType === 'vqe')      return 'var(--amber)';
    return 'var(--text-dim)';
}

function retentionColor(pct: number): string {
    if (pct >= 40) return 'var(--mint)';
    if (pct >= 15) return 'var(--cyan)';
    if (pct >= 5)  return 'var(--amber)';
    return 'var(--red)';
}

function cascadeEfficiencyLabel(reductionFactor: string): string {
    const n = parseFloat(reductionFactor.replace('x', ''));
    if (n >= 100) return 'ULTRA EFFICIENT';
    if (n >= 20)  return 'HIGH EFFICIENCY';
    if (n >= 5)   return 'MODERATE';
    return 'LOW';
}

function formatRetentionChain(chain: string): string[] {
    return chain.split('→').map(s => s.trim()).filter(Boolean);
}

function stageRejectionSummary(reasons: Record<string, number>): string {
    const total = Object.values(reasons).reduce((a, b) => a + b, 0);
    if (total === 0) return 'All passed';
    const topReason = Object.entries(reasons).sort((a, b) => b[1] - a[1])[0];
    return `${total} rejected — top reason: ${topReason[0]}`;
}

function cascadeFinalPctColor(finalPct: number): string {
    if (finalPct <= 3)  return 'var(--amber)';  // target zone
    if (finalPct <= 10) return 'var(--cyan)';
    return 'var(--mint)';
}

// ── stageTypeLabel ────────────────────────────────────────────────────────────

describe('stageTypeLabel', () => {
    it('lipinski → readable label', () => {
        expect(stageTypeLabel('lipinski')).toBe('Lipinski RO5');
    });

    it('admet → readable label', () => {
        expect(stageTypeLabel('admet')).toBe('ADMET + Binding');
    });

    it('vqe → readable label', () => {
        expect(stageTypeLabel('vqe')).toBe('VQE Composite');
    });

    it('unknown type → uppercased fallback', () => {
        expect(stageTypeLabel('custom')).toBe('CUSTOM');
    });
});

// ── stageTypeColor ────────────────────────────────────────────────────────────

describe('stageTypeColor', () => {
    it('lipinski → cyan', () => {
        expect(stageTypeColor('lipinski')).toBe('var(--cyan)');
    });

    it('admet → mint', () => {
        expect(stageTypeColor('admet')).toBe('var(--mint)');
    });

    it('vqe → amber', () => {
        expect(stageTypeColor('vqe')).toBe('var(--amber)');
    });

    it('unknown → text-dim', () => {
        expect(stageTypeColor('other')).toBe('var(--text-dim)');
    });
});

// ── retentionColor ────────────────────────────────────────────────────────────

describe('retentionColor', () => {
    it('≥40% → mint (high retention)', () => {
        expect(retentionColor(50)).toBe('var(--mint)');
    });

    it('40% boundary → mint', () => {
        expect(retentionColor(40)).toBe('var(--mint)');
    });

    it('15-39% → cyan', () => {
        expect(retentionColor(25)).toBe('var(--cyan)');
    });

    it('15% boundary → cyan', () => {
        expect(retentionColor(15)).toBe('var(--cyan)');
    });

    it('5-14% → amber (target zone)', () => {
        expect(retentionColor(8)).toBe('var(--amber)');
    });

    it('<5% → red (very aggressive filter)', () => {
        expect(retentionColor(2)).toBe('var(--red)');
    });
});

// ── cascadeEfficiencyLabel ────────────────────────────────────────────────────

describe('cascadeEfficiencyLabel', () => {
    it('100x+ → ULTRA EFFICIENT', () => {
        expect(cascadeEfficiencyLabel('222x')).toBe('ULTRA EFFICIENT');
    });

    it('100x boundary → ULTRA EFFICIENT', () => {
        expect(cascadeEfficiencyLabel('100x')).toBe('ULTRA EFFICIENT');
    });

    it('20-99x → HIGH EFFICIENCY', () => {
        expect(cascadeEfficiencyLabel('50x')).toBe('HIGH EFFICIENCY');
    });

    it('5-19x → MODERATE', () => {
        expect(cascadeEfficiencyLabel('10x')).toBe('MODERATE');
    });

    it('<5x → LOW', () => {
        expect(cascadeEfficiencyLabel('3x')).toBe('LOW');
    });
});

// ── formatRetentionChain ──────────────────────────────────────────────────────

describe('formatRetentionChain', () => {
    it('splits arrow-separated chain', () => {
        const parts = formatRetentionChain('48.5% → 12.3% → 4.1%');
        expect(parts).toHaveLength(3);
        expect(parts[0]).toBe('48.5%');
    });

    it('single stage chain', () => {
        const parts = formatRetentionChain('50.0%');
        expect(parts).toHaveLength(1);
    });

    it('trims whitespace around arrows', () => {
        const parts = formatRetentionChain('50% →  25%');
        expect(parts[1]).toBe('25%');
    });
});

// ── stageRejectionSummary ─────────────────────────────────────────────────────

describe('stageRejectionSummary', () => {
    it('empty reasons → All passed', () => {
        expect(stageRejectionSummary({})).toBe('All passed');
    });

    it('shows total and top reason', () => {
        const reasons = { lipinski_2_violations: 300, tpsa_exceeded: 100 };
        const text = stageRejectionSummary(reasons);
        expect(text).toContain('400 rejected');
        expect(text).toContain('lipinski_2_violations');
    });

    it('single reason type', () => {
        const text = stageRejectionSummary({ below_top_50pct: 50 });
        expect(text).toContain('50 rejected');
    });
});

// ── cascadeFinalPctColor ──────────────────────────────────────────────────────

describe('cascadeFinalPctColor', () => {
    it('≤3% → amber (optimal drug-like range)', () => {
        expect(cascadeFinalPctColor(2.5)).toBe('var(--amber)');
    });

    it('3% boundary → amber', () => {
        expect(cascadeFinalPctColor(3)).toBe('var(--amber)');
    });

    it('4-10% → cyan', () => {
        expect(cascadeFinalPctColor(7)).toBe('var(--cyan)');
    });

    it('>10% → mint (not aggressive enough)', () => {
        expect(cascadeFinalPctColor(15)).toBe('var(--mint)');
    });
});
