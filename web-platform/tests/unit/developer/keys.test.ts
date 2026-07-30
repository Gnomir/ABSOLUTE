/**
 * Tests for pure helper functions in developer/page.tsx — API Keys tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function keyEnvColor(env: string): 'cyan' | 'amber' {
    return env === 'live' ? 'cyan' : 'amber';
}

function keyTierLabel(tier: string): string {
    const map: Record<string, string> = {
        free: 'Free',
        developer: 'Developer',
        startup: 'Startup',
        scale: 'Scale',
        enterprise: 'Enterprise',
    };
    return map[tier] ?? tier;
}

function formatKeyLastUsed(iso: string | null): string {
    if (!iso) return 'Never used';
    return `Last: ${new Date(iso).toLocaleDateString()}`;
}

function keyStatusBadge(isActive: boolean): 'ACTIVE' | 'REVOKED' {
    return isActive ? 'ACTIVE' : 'REVOKED';
}

function keyDailyUsagePct(callsToday: number, dailyLimit: number): number {
    if (dailyLimit === 0) return 0;
    return Math.min(100, (callsToday / dailyLimit) * 100);
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('keyEnvColor', () => {
    test('live returns cyan', () => {
        expect(keyEnvColor('live')).toBe('cyan');
    });
    test('test returns amber', () => {
        expect(keyEnvColor('test')).toBe('amber');
    });
    test('unknown returns amber', () => {
        expect(keyEnvColor('staging')).toBe('amber');
    });
    test('empty string returns amber', () => {
        expect(keyEnvColor('')).toBe('amber');
    });
});

describe('keyTierLabel', () => {
    test('free tier', () => {
        expect(keyTierLabel('free')).toBe('Free');
    });
    test('developer tier', () => {
        expect(keyTierLabel('developer')).toBe('Developer');
    });
    test('startup tier', () => {
        expect(keyTierLabel('startup')).toBe('Startup');
    });
    test('scale tier', () => {
        expect(keyTierLabel('scale')).toBe('Scale');
    });
    test('enterprise tier', () => {
        expect(keyTierLabel('enterprise')).toBe('Enterprise');
    });
    test('unknown tier returns as-is', () => {
        expect(keyTierLabel('custom')).toBe('custom');
    });
});

describe('formatKeyLastUsed', () => {
    test('null returns Never used', () => {
        expect(formatKeyLastUsed(null)).toBe('Never used');
    });
    test('valid ISO returns Last: prefix', () => {
        const result = formatKeyLastUsed('2026-06-01T12:00:00Z');
        expect(result).toMatch(/^Last: /);
    });
    test('contains locale date for given ISO', () => {
        const result = formatKeyLastUsed('2026-01-15T00:00:00Z');
        expect(result).toContain('2026');
    });
});

describe('keyStatusBadge', () => {
    test('active key returns ACTIVE', () => {
        expect(keyStatusBadge(true)).toBe('ACTIVE');
    });
    test('inactive key returns REVOKED', () => {
        expect(keyStatusBadge(false)).toBe('REVOKED');
    });
});

describe('keyDailyUsagePct', () => {
    test('zero limit returns 0', () => {
        expect(keyDailyUsagePct(500, 0)).toBe(0);
    });
    test('half usage returns 50', () => {
        expect(keyDailyUsagePct(500, 1000)).toBe(50);
    });
    test('full usage returns 100', () => {
        expect(keyDailyUsagePct(1000, 1000)).toBe(100);
    });
    test('over-limit capped at 100', () => {
        expect(keyDailyUsagePct(1500, 1000)).toBe(100);
    });
    test('zero calls returns 0', () => {
        expect(keyDailyUsagePct(0, 1000)).toBe(0);
    });
    test('fractional pct', () => {
        expect(keyDailyUsagePct(250, 1000)).toBe(25);
    });
});
