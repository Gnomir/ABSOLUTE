/**
 * Tests for pure helper functions used in (dashboard)/marketplace/page.tsx
 * (inline copies to keep tests self-contained — matches project convention)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function statusColor(s: string): string {
    if (s === 'featured') return 'var(--amber)';
    if (s === 'approved') return 'var(--mint)';
    if (s === 'pending_review') return 'var(--cyan)';
    if (s === 'rejected') return 'var(--red)';
    return 'var(--text-dim)';
}

function statusBadgeText(s: string): string {
    if (s === 'pending_review') return 'PENDING REVIEW';
    return s.toUpperCase();
}

function pricingLabel(pm: string, price: number): string {
    if (pm === 'free') return 'FREE';
    if (pm === 'subscription') return `$${price.toFixed(2)}/mo`;
    if (pm === 'one_time') return `$${price.toFixed(2)}`;
    if (pm === 'usage_based') return `$${price.toFixed(3)}/call`;
    return `$${price.toFixed(2)}`;
}

function fmt(n: number, digits = 2): string {
    return n.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function revenueShare(totalRevenue: number, partnerPct: number): { partner: number; platform: number } {
    const partner = totalRevenue * (partnerPct / 100);
    return { partner: Math.round(partner * 100) / 100, platform: Math.round((totalRevenue - partner) * 100) / 100 };
}

function canRequestPayout(pendingUsd: number, thresholdUsd: number): boolean {
    return pendingUsd >= thresholdUsd;
}

function remainingToThreshold(pendingUsd: number, thresholdUsd: number): number {
    return Math.max(0, thresholdUsd - pendingUsd);
}

function paginationState(offset: number, limit: number, total: number) {
    const page = limit > 0 ? Math.floor(offset / limit) + 1 : 1;
    const totalPages = limit > 0 ? Math.ceil(total / limit) : 1;
    return {
        page,
        totalPages,
        canPrev: offset > 0,
        canNext: offset + limit < total,
        showing: Math.min(limit, total - offset),
    };
}

// ── statusColor ───────────────────────────────────────────────────────────────

describe('statusColor', () => {
    it('featured → amber', () => {
        expect(statusColor('featured')).toBe('var(--amber)');
    });

    it('approved → mint', () => {
        expect(statusColor('approved')).toBe('var(--mint)');
    });

    it('pending_review → cyan', () => {
        expect(statusColor('pending_review')).toBe('var(--cyan)');
    });

    it('rejected → red', () => {
        expect(statusColor('rejected')).toBe('var(--red)');
    });

    it('draft → text-dim fallback', () => {
        expect(statusColor('draft')).toBe('var(--text-dim)');
    });

    it('unknown status → text-dim fallback', () => {
        expect(statusColor('archived')).toBe('var(--text-dim)');
    });
});

// ── pricingLabel ──────────────────────────────────────────────────────────────

describe('pricingLabel', () => {
    it('free → FREE', () => {
        expect(pricingLabel('free', 0)).toBe('FREE');
    });

    it('free ignores price value', () => {
        expect(pricingLabel('free', 99)).toBe('FREE');
    });

    it('subscription appends /mo', () => {
        expect(pricingLabel('subscription', 199)).toBe('$199.00/mo');
    });

    it('subscription formats to 2 decimal places', () => {
        expect(pricingLabel('subscription', 9.9)).toBe('$9.90/mo');
    });

    it('one_time formats price', () => {
        expect(pricingLabel('one_time', 499)).toBe('$499.00');
    });

    it('usage_based appends /call with 3 decimal places', () => {
        expect(pricingLabel('usage_based', 0.05)).toBe('$0.050/call');
    });

    it('usage_based fractional cent', () => {
        expect(pricingLabel('usage_based', 0.001)).toBe('$0.001/call');
    });

    it('unknown pricing model falls back to dollar amount', () => {
        expect(pricingLabel('barter', 10)).toBe('$10.00');
    });
});

// ── fmt ───────────────────────────────────────────────────────────────────────

describe('fmt', () => {
    it('zero → returns a string containing "0"', () => {
        expect(typeof fmt(0)).toBe('string');
        expect(fmt(0)).toMatch(/^0/);
    });

    it('integer 1000 returns a string (locale-agnostic)', () => {
        const result = fmt(1000);
        expect(typeof result).toBe('string');
        expect(result.replace(/[\s.,]/g, '')).toContain('100000');
    });

    it('50.0 → result starts with "50"', () => {
        expect(fmt(50.0)).toMatch(/^50/);
    });

    it('custom digits=0 — integer part only', () => {
        const result = fmt(139.3, 0);
        expect(result.replace(/[\s.,]/g, '')).toBe('139');
    });

    it('large revenue → non-empty string', () => {
        const result = fmt(10000.5);
        expect(result.length).toBeGreaterThan(0);
        expect(result.replace(/[\s.,]/g, '')).toContain('1000050');
    });
});

// ── revenueShare ──────────────────────────────────────────────────────────────

describe('revenueShare (70/30 split)', () => {
    it('$199 × 70% = $139.30 partner', () => {
        const { partner } = revenueShare(199, 70);
        expect(partner).toBeCloseTo(139.30, 2);
    });

    it('$199 × 30% = $59.70 platform', () => {
        const { platform } = revenueShare(199, 70);
        expect(platform).toBeCloseTo(59.70, 2);
    });

    it('partner + platform = total', () => {
        const { partner, platform } = revenueShare(500, 70);
        expect(partner + platform).toBeCloseTo(500, 1);
    });

    it('free solution → $0 split', () => {
        const { partner, platform } = revenueShare(0, 70);
        expect(partner).toBe(0);
        expect(platform).toBe(0);
    });

    it('100% partner share', () => {
        const { partner, platform } = revenueShare(100, 100);
        expect(partner).toBe(100);
        expect(platform).toBe(0);
    });
});

// ── canRequestPayout ─────────────────────────────────────────────────────────

describe('canRequestPayout', () => {
    it('$139.30 ≥ $50 → true', () => {
        expect(canRequestPayout(139.30, 50)).toBe(true);
    });

    it('exactly at threshold → true', () => {
        expect(canRequestPayout(50.0, 50)).toBe(true);
    });

    it('$49.99 < $50 → false', () => {
        expect(canRequestPayout(49.99, 50)).toBe(false);
    });

    it('$0 → false', () => {
        expect(canRequestPayout(0, 50)).toBe(false);
    });
});

// ── statusBadgeText ───────────────────────────────────────────────────────────

describe('statusBadgeText', () => {
    it('pending_review → "PENDING REVIEW" (space, not underscore)', () => {
        expect(statusBadgeText('pending_review')).toBe('PENDING REVIEW');
    });

    it('approved → "APPROVED"', () => {
        expect(statusBadgeText('approved')).toBe('APPROVED');
    });

    it('featured → "FEATURED"', () => {
        expect(statusBadgeText('featured')).toBe('FEATURED');
    });

    it('draft → "DRAFT"', () => {
        expect(statusBadgeText('draft')).toBe('DRAFT');
    });
});

// ── remainingToThreshold ──────────────────────────────────────────────────────

describe('remainingToThreshold', () => {
    it('$30 pending, $50 threshold → $20 remaining', () => {
        expect(remainingToThreshold(30, 50)).toBe(20);
    });

    it('exactly at threshold → $0 remaining', () => {
        expect(remainingToThreshold(50, 50)).toBe(0);
    });

    it('$0 pending → full threshold remaining', () => {
        expect(remainingToThreshold(0, 50)).toBe(50);
    });

    it('above threshold → clamped to 0', () => {
        expect(remainingToThreshold(100, 50)).toBe(0);
    });
});

// ── paginationState ───────────────────────────────────────────────────────────

describe('paginationState', () => {
    it('first page — canPrev false, canNext true, showing full page', () => {
        const s = paginationState(0, 10, 25);
        expect(s.page).toBe(1);
        expect(s.totalPages).toBe(3);
        expect(s.canPrev).toBe(false);
        expect(s.canNext).toBe(true);
        expect(s.showing).toBe(10);
    });

    it('last page — canPrev true, canNext false, showing remainder', () => {
        const s = paginationState(20, 10, 25);
        expect(s.page).toBe(3);
        expect(s.totalPages).toBe(3);
        expect(s.canPrev).toBe(true);
        expect(s.canNext).toBe(false);
        expect(s.showing).toBe(5);
    });

    it('middle page — both canPrev and canNext true', () => {
        const s = paginationState(10, 10, 25);
        expect(s.page).toBe(2);
        expect(s.canPrev).toBe(true);
        expect(s.canNext).toBe(true);
    });

    it('single page — no navigation', () => {
        const s = paginationState(0, 10, 5);
        expect(s.page).toBe(1);
        expect(s.totalPages).toBe(1);
        expect(s.canPrev).toBe(false);
        expect(s.canNext).toBe(false);
        expect(s.showing).toBe(5);
    });

    it('exact page fit — canNext false when offset+limit = total', () => {
        const s = paginationState(0, 10, 10);
        expect(s.canNext).toBe(false);
        expect(s.showing).toBe(10);
    });

    it('empty catalog — page 1, totalPages 0, showing 0', () => {
        const s = paginationState(0, 10, 0);
        expect(s.page).toBe(1);
        expect(s.totalPages).toBe(0);
        expect(s.canPrev).toBe(false);
        expect(s.canNext).toBe(false);
        expect(s.showing).toBe(0);
    });
});
