/**
 * Tests for pure helper functions used in (dashboard)/certified/page.tsx
 * (inline copies to keep tests self-contained — matches project convention)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function certLevelFromScore(scorePct: number): string | null {
    if (scorePct >= 95) return 'AQOE Expert';
    if (scorePct >= 90) return 'AQOE Professional';
    if (scorePct >= 80) return 'AQOE Associate';
    return null;
}

function certBadgeColor(level: string): string {
    if (level === 'AQOE Expert')       return 'var(--amber)';
    if (level === 'AQOE Professional') return 'var(--mint)';
    if (level === 'AQOE Associate')    return 'var(--cyan)';
    return 'var(--text-dim)';
}

function formatScore(correct: number, total: number): string {
    if (total === 0) return '0.0%';
    return `${((correct / total) * 100).toFixed(1)}%`;
}

function isExpiredCert(expiresAt: string): boolean {
    return new Date(expiresAt) < new Date();
}

function certDirectionLabel(scorePct: number): string {
    if (scorePct >= 95) return 'Expert — top 5% of certified developers';
    if (scorePct >= 90) return 'Professional — advanced AQOE practitioner';
    if (scorePct >= 80) return 'Associate — certified AQOE developer';
    return `Need ${(80 - scorePct).toFixed(1)}% more to pass`;
}

// ── certLevelFromScore ────────────────────────────────────────────────────────

describe('certLevelFromScore', () => {
    it('100% → AQOE Expert', () => {
        expect(certLevelFromScore(100)).toBe('AQOE Expert');
    });

    it('95% → AQOE Expert (boundary)', () => {
        expect(certLevelFromScore(95)).toBe('AQOE Expert');
    });

    it('90% → AQOE Professional (boundary)', () => {
        expect(certLevelFromScore(90)).toBe('AQOE Professional');
    });

    it('92% → AQOE Professional', () => {
        expect(certLevelFromScore(92)).toBe('AQOE Professional');
    });

    it('80% → AQOE Associate (boundary)', () => {
        expect(certLevelFromScore(80)).toBe('AQOE Associate');
    });

    it('85% → AQOE Associate', () => {
        expect(certLevelFromScore(85)).toBe('AQOE Associate');
    });

    it('79% → null (not passing)', () => {
        expect(certLevelFromScore(79)).toBeNull();
    });

    it('0% → null', () => {
        expect(certLevelFromScore(0)).toBeNull();
    });
});

// ── certBadgeColor ────────────────────────────────────────────────────────────

describe('certBadgeColor', () => {
    it('AQOE Expert → amber', () => {
        expect(certBadgeColor('AQOE Expert')).toBe('var(--amber)');
    });

    it('AQOE Professional → mint', () => {
        expect(certBadgeColor('AQOE Professional')).toBe('var(--mint)');
    });

    it('AQOE Associate → cyan', () => {
        expect(certBadgeColor('AQOE Associate')).toBe('var(--cyan)');
    });

    it('unknown level → text-dim fallback', () => {
        expect(certBadgeColor('AQOE Master')).toBe('var(--text-dim)');
    });
});

// ── formatScore ───────────────────────────────────────────────────────────────

describe('formatScore', () => {
    it('20/20 → 100.0%', () => {
        expect(formatScore(20, 20)).toBe('100.0%');
    });

    it('16/20 → 80.0% (passing boundary)', () => {
        expect(formatScore(16, 20)).toBe('80.0%');
    });

    it('19/20 → 95.0%', () => {
        expect(formatScore(19, 20)).toBe('95.0%');
    });

    it('0/20 → 0.0%', () => {
        expect(formatScore(0, 20)).toBe('0.0%');
    });

    it('total=0 → 0.0% (no division by zero)', () => {
        expect(formatScore(0, 0)).toBe('0.0%');
    });
});

// ── isExpiredCert ─────────────────────────────────────────────────────────────

describe('isExpiredCert', () => {
    it('past date → expired', () => {
        expect(isExpiredCert('2020-01-01T00:00:00')).toBe(true);
    });

    it('far future date → not expired', () => {
        expect(isExpiredCert('2099-12-31T23:59:59')).toBe(false);
    });

    it('ISO string with timezone offset — far future → not expired', () => {
        expect(isExpiredCert('2099-01-01T00:00:00.000Z')).toBe(false);
    });

    it('ISO string with timezone offset — past → expired', () => {
        expect(isExpiredCert('2000-06-15T12:00:00.000Z')).toBe(true);
    });
});

// ── certDirectionLabel ────────────────────────────────────────────────────────

describe('certDirectionLabel', () => {
    it('95+ → Expert label', () => {
        expect(certDirectionLabel(95)).toContain('Expert');
    });

    it('90+ → Professional label', () => {
        expect(certDirectionLabel(90)).toContain('Professional');
    });

    it('80+ → Associate label', () => {
        expect(certDirectionLabel(80)).toContain('Associate');
    });

    it('75% → shows how many more points needed', () => {
        const label = certDirectionLabel(75);
        expect(label).toContain('5.0');
        expect(label).toContain('more to pass');
    });
});
