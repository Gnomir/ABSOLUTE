/**
 * Tests for pure helper functions in developer/page.tsx — Rate Limits tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function formatRpm(rpm: number): string {
    if (rpm >= 1000) return `${(rpm / 1000).toFixed(rpm % 1000 === 0 ? 0 : 1)}K/min`;
    return `${rpm}/min`;
}

function formatDailyLimit(daily: number): string {
    if (daily === 0) return 'unlimited';
    if (daily >= 1_000_000) return `${(daily / 1_000_000).toFixed(daily % 1_000_000 === 0 ? 0 : 1)}M/day`;
    if (daily >= 1_000) return `${(daily / 1_000).toFixed(daily % 1_000 === 0 ? 0 : 1)}K/day`;
    return `${daily}/day`;
}

function rpmUsageColor(effective: number, tier: number): string {
    if (tier === 0) return 'var(--cyan)';
    const pct = (effective / tier) * 100;
    if (pct >= 100) return '#ef4444';
    if (pct >= 70)  return 'var(--amber)';
    return 'var(--cyan)';
}

function overrideBadgeLabel(hasOverride: boolean): string {
    return hasOverride ? 'CUSTOM' : 'TIER DEFAULT';
}

// ── formatRpm ────────────────────────────────────────────────────────────────

describe('formatRpm', () => {
    it('10 → "10/min"', () => {
        expect(formatRpm(10)).toBe('10/min');
    });

    it('100 → "100/min"', () => {
        expect(formatRpm(100)).toBe('100/min');
    });

    it('1000 → "1K/min"', () => {
        expect(formatRpm(1000)).toBe('1K/min');
    });

    it('10000 → "10K/min"', () => {
        expect(formatRpm(10000)).toBe('10K/min');
    });

    it('1500 → "1.5K/min"', () => {
        expect(formatRpm(1500)).toBe('1.5K/min');
    });

    it('500 → "500/min" (below 1K threshold)', () => {
        expect(formatRpm(500)).toBe('500/min');
    });
});

// ── formatDailyLimit ─────────────────────────────────────────────────────────

describe('formatDailyLimit', () => {
    it('0 → "unlimited"', () => {
        expect(formatDailyLimit(0)).toBe('unlimited');
    });

    it('1000 → "1K/day"', () => {
        expect(formatDailyLimit(1000)).toBe('1K/day');
    });

    it('10000 → "10K/day"', () => {
        expect(formatDailyLimit(10000)).toBe('10K/day');
    });

    it('100000 → "100K/day"', () => {
        expect(formatDailyLimit(100000)).toBe('100K/day');
    });

    it('1000000 → "1M/day"', () => {
        expect(formatDailyLimit(1_000_000)).toBe('1M/day');
    });

    it('500 → "500/day" (below 1K threshold)', () => {
        expect(formatDailyLimit(500)).toBe('500/day');
    });

    it('1500 → "1.5K/day"', () => {
        expect(formatDailyLimit(1500)).toBe('1.5K/day');
    });
});

// ── rpmUsageColor ────────────────────────────────────────────────────────────

describe('rpmUsageColor', () => {
    it('tier=0 → cyan (unlimited tier)', () => {
        expect(rpmUsageColor(500, 0)).toBe('var(--cyan)');
    });

    it('50% usage → cyan', () => {
        expect(rpmUsageColor(50, 100)).toBe('var(--cyan)');
    });

    it('70% usage → amber', () => {
        expect(rpmUsageColor(70, 100)).toBe('var(--amber)');
    });

    it('90% usage → amber', () => {
        expect(rpmUsageColor(90, 100)).toBe('var(--amber)');
    });

    it('100% usage → red', () => {
        expect(rpmUsageColor(100, 100)).toBe('#ef4444');
    });

    it('110% usage → red (over tier)', () => {
        expect(rpmUsageColor(110, 100)).toBe('#ef4444');
    });

    it('0% usage → cyan', () => {
        expect(rpmUsageColor(0, 100)).toBe('var(--cyan)');
    });
});

// ── overrideBadgeLabel ───────────────────────────────────────────────────────

describe('overrideBadgeLabel', () => {
    it('true → "CUSTOM"', () => {
        expect(overrideBadgeLabel(true)).toBe('CUSTOM');
    });

    it('false → "TIER DEFAULT"', () => {
        expect(overrideBadgeLabel(false)).toBe('TIER DEFAULT');
    });
});
