/**
 * Tests for pure helper functions in developer/page.tsx — Billing tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function tierBadgeColor(tier: string): string {
    if (tier === 'starter')      return 'var(--cyan)';
    if (tier === 'professional') return 'var(--amber)';
    if (tier === 'enterprise')   return '#a78bfa';
    return 'var(--text-dim)';
}

function tierLabel(tier: string): string {
    if (tier === 'starter')      return 'Starter';
    if (tier === 'professional') return 'Professional';
    if (tier === 'enterprise')   return 'Enterprise';
    return tier;
}

function formatInvoiceAmount(cents: number): string {
    const dollars = Math.abs(cents) / 100;
    return `$${dollars.toFixed(2)}`;
}

function billingStatusColor(status: string): string {
    if (status === 'paid')     return '#22c55e';
    if (status === 'pending')  return 'var(--amber)';
    if (status === 'overdue')  return '#ef4444';
    return 'var(--text-dim)';
}

function estimateMonthlyOverage(calls: number, included: number, ratePerK: number): number {
    const overage = Math.max(0, calls - included);
    return Math.round(overage / 1000 * ratePerK * 100) / 100;
}

// ── tierBadgeColor ────────────────────────────────────────────────────────────

describe('tierBadgeColor', () => {
    it('starter → cyan', () => {
        expect(tierBadgeColor('starter')).toBe('var(--cyan)');
    });

    it('professional → amber', () => {
        expect(tierBadgeColor('professional')).toBe('var(--amber)');
    });

    it('enterprise → purple', () => {
        expect(tierBadgeColor('enterprise')).toBe('#a78bfa');
    });

    it('unknown → text-dim', () => {
        expect(tierBadgeColor('unknown')).toBe('var(--text-dim)');
    });
});

// ── tierLabel ─────────────────────────────────────────────────────────────────

describe('tierLabel', () => {
    it('starter → "Starter"', () => {
        expect(tierLabel('starter')).toBe('Starter');
    });

    it('professional → "Professional"', () => {
        expect(tierLabel('professional')).toBe('Professional');
    });

    it('enterprise → "Enterprise"', () => {
        expect(tierLabel('enterprise')).toBe('Enterprise');
    });

    it('unknown → echoes input', () => {
        expect(tierLabel('custom_tier')).toBe('custom_tier');
    });
});

// ── formatInvoiceAmount ───────────────────────────────────────────────────────

describe('formatInvoiceAmount', () => {
    it('0 cents → "$0.00"', () => {
        expect(formatInvoiceAmount(0)).toBe('$0.00');
    });

    it('99 cents → "$0.99"', () => {
        expect(formatInvoiceAmount(99)).toBe('$0.99');
    });

    it('999 cents → "$9.99"', () => {
        expect(formatInvoiceAmount(999)).toBe('$9.99');
    });

    it('9900 cents → "$99.00"', () => {
        expect(formatInvoiceAmount(9900)).toBe('$99.00');
    });

    it('49900 cents → "$499.00"', () => {
        expect(formatInvoiceAmount(49900)).toBe('$499.00');
    });

    it('100000 cents → "$1000.00"', () => {
        expect(formatInvoiceAmount(100000)).toBe('$1000.00');
    });
});

// ── billingStatusColor ────────────────────────────────────────────────────────

describe('billingStatusColor', () => {
    it('paid → green', () => {
        expect(billingStatusColor('paid')).toBe('#22c55e');
    });

    it('pending → amber', () => {
        expect(billingStatusColor('pending')).toBe('var(--amber)');
    });

    it('overdue → red', () => {
        expect(billingStatusColor('overdue')).toBe('#ef4444');
    });

    it('cancelled → text-dim', () => {
        expect(billingStatusColor('cancelled')).toBe('var(--text-dim)');
    });

    it('unknown → text-dim', () => {
        expect(billingStatusColor('unknown')).toBe('var(--text-dim)');
    });
});

// ── estimateMonthlyOverage ────────────────────────────────────────────────────

describe('estimateMonthlyOverage', () => {
    it('0 calls → no overage', () => {
        expect(estimateMonthlyOverage(0, 1_000_000, 0.50)).toBe(0);
    });

    it('calls within included → no overage', () => {
        expect(estimateMonthlyOverage(500_000, 1_000_000, 0.50)).toBe(0);
    });

    it('exactly at limit → no overage', () => {
        expect(estimateMonthlyOverage(1_000_000, 1_000_000, 0.50)).toBe(0);
    });

    it('1K over limit at $0.50/1K → $0.50', () => {
        expect(estimateMonthlyOverage(1_001_000, 1_000_000, 0.50)).toBe(0.50);
    });

    it('10K over limit at $2.00/1K → $20.00', () => {
        expect(estimateMonthlyOverage(20_000, 10_000, 2.00)).toBe(20.00);
    });

    it('starter overage: 5K over 10K limit at $2.00/1K → $10.00', () => {
        expect(estimateMonthlyOverage(15_000, 10_000, 2.00)).toBe(10.00);
    });
});
