/**
 * Tests for pure helper functions in developer/page.tsx — Analytics tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function formatErrorRate(rate: number): string {
    return `${rate.toFixed(1)}%`;
}

function barHeightPct(calls: number, maxCalls: number): number {
    if (maxCalls === 0) return 0;
    return Math.min(100, Math.round((calls / maxCalls) * 100));
}

function formatPeriodLabel(dateStr: string, period: string): string {
    const d = new Date(dateStr + 'T12:00:00Z');
    if (period === 'month') return String(d.getUTCDate());
    const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    return days[d.getUTCDay()];
}

function avgCallsLabel(total: number, nDays: number): string {
    if (nDays === 0) return '0/day';
    return `${Math.round(total / nDays).toLocaleString()}/day`;
}

// ── formatErrorRate ───────────────────────────────────────────────────────────

describe('formatErrorRate', () => {
    it('0 → "0.0%"', () => {
        expect(formatErrorRate(0)).toBe('0.0%');
    });

    it('0.8 → "0.8%"', () => {
        expect(formatErrorRate(0.8)).toBe('0.8%');
    });

    it('1 → "1.0%"', () => {
        expect(formatErrorRate(1)).toBe('1.0%');
    });

    it('2 → "2.0%"', () => {
        expect(formatErrorRate(2)).toBe('2.0%');
    });

    it('1.2 → "1.2%"', () => {
        expect(formatErrorRate(1.2)).toBe('1.2%');
    });

    it('result always ends with %', () => {
        expect(formatErrorRate(0.5)).toMatch(/%$/);
    });
});

// ── barHeightPct ──────────────────────────────────────────────────────────────

describe('barHeightPct', () => {
    it('maxCalls=0 → 0', () => {
        expect(barHeightPct(100, 0)).toBe(0);
    });

    it('calls=0 → 0', () => {
        expect(barHeightPct(0, 100)).toBe(0);
    });

    it('calls == maxCalls → 100', () => {
        expect(barHeightPct(500, 500)).toBe(100);
    });

    it('calls = maxCalls/2 → 50', () => {
        expect(barHeightPct(50, 100)).toBe(50);
    });

    it('calls > maxCalls → capped at 100', () => {
        expect(barHeightPct(200, 100)).toBe(100);
    });

    it('result is always in [0, 100]', () => {
        const cases = [[0, 1], [1, 1], [99, 100], [100, 100], [101, 100]];
        cases.forEach(([calls, max]) => {
            const r = barHeightPct(calls, max);
            expect(r).toBeGreaterThanOrEqual(0);
            expect(r).toBeLessThanOrEqual(100);
        });
    });
});

// ── formatPeriodLabel ─────────────────────────────────────────────────────────

describe('formatPeriodLabel — week mode', () => {
    it('Monday date returns "Mon"', () => {
        expect(formatPeriodLabel('2026-06-01', 'week')).toBe('Mon');
    });

    it('Sunday date returns "Sun"', () => {
        expect(formatPeriodLabel('2026-05-31', 'week')).toBe('Sun');
    });

    it('Wednesday returns "Wed"', () => {
        expect(formatPeriodLabel('2026-06-03', 'week')).toBe('Wed');
    });

    it('returns 3-letter short name', () => {
        const label = formatPeriodLabel('2026-06-02', 'week');
        expect(label).toMatch(/^[A-Z][a-z]{2}$/);
    });
});

describe('formatPeriodLabel — month mode', () => {
    it('first of month → "1"', () => {
        expect(formatPeriodLabel('2026-06-01', 'month')).toBe('1');
    });

    it('15th → "15"', () => {
        expect(formatPeriodLabel('2026-06-15', 'month')).toBe('15');
    });

    it('30th → "30"', () => {
        expect(formatPeriodLabel('2026-06-30', 'month')).toBe('30');
    });
});

// ── avgCallsLabel ─────────────────────────────────────────────────────────────

describe('avgCallsLabel', () => {
    it('nDays=0 → "0/day"', () => {
        expect(avgCallsLabel(1000, 0)).toBe('0/day');
    });

    it('total=700, nDays=7 → "100/day"', () => {
        expect(avgCallsLabel(700, 7)).toBe('100/day');
    });

    it('total=0, nDays=7 → "0/day"', () => {
        expect(avgCallsLabel(0, 7)).toBe('0/day');
    });

    it('total=1, nDays=30 → "0/day" (rounds down)', () => {
        expect(avgCallsLabel(1, 30)).toBe('0/day');
    });

    it('total=30000, nDays=30 → contains 1000 and /day', () => {
        const label = avgCallsLabel(30000, 30);
        expect(label).toMatch(/1.?000\/day/);
    });

    it('result always ends with /day', () => {
        expect(avgCallsLabel(250, 7)).toMatch(/\/day$/);
    });
});
