/**
 * Tests for pure helper functions in developer/page.tsx — Partner tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function partnerTierLabel(tier: string): string {
    const labels: Record<string, string> = {
        integration: 'Integration Partner',
        solution:    'Solution Partner',
        premier:     'Premier Partner',
        oem:         'OEM Partner',
    };
    return labels[tier] ?? tier;
}

function partnerTierRevShare(tier: string): number {
    const shares: Record<string, number> = { integration: 20, solution: 25, premier: 28, oem: 30 };
    return shares[tier] ?? 0;
}

function applicationStatusColor(status: string): string {
    if (status === 'approved') return 'var(--cyan)';
    if (status === 'rejected') return '#ef4444';
    return 'var(--amber)';
}

function validatePartnerApplication(company: string, website: string, useCase: string): boolean {
    if (!company || company.length < 2) return false;
    if (!website || !(website.startsWith('http://') || website.startsWith('https://'))) return false;
    if (!useCase || useCase.length < 10) return false;
    return true;
}

// ── partnerTierLabel ──────────────────────────────────────────────────────────

describe('partnerTierLabel', () => {
    it('integration → "Integration Partner"', () => {
        expect(partnerTierLabel('integration')).toBe('Integration Partner');
    });

    it('solution → "Solution Partner"', () => {
        expect(partnerTierLabel('solution')).toBe('Solution Partner');
    });

    it('premier → "Premier Partner"', () => {
        expect(partnerTierLabel('premier')).toBe('Premier Partner');
    });

    it('oem → "OEM Partner"', () => {
        expect(partnerTierLabel('oem')).toBe('OEM Partner');
    });

    it('unknown tier returns the tier string itself', () => {
        expect(partnerTierLabel('gold')).toBe('gold');
    });
});

// ── partnerTierRevShare ───────────────────────────────────────────────────────

describe('partnerTierRevShare', () => {
    it('integration → 20', () => {
        expect(partnerTierRevShare('integration')).toBe(20);
    });

    it('solution → 25', () => {
        expect(partnerTierRevShare('solution')).toBe(25);
    });

    it('premier → 28', () => {
        expect(partnerTierRevShare('premier')).toBe(28);
    });

    it('oem → 30', () => {
        expect(partnerTierRevShare('oem')).toBe(30);
    });

    it('rev share increases with tier level', () => {
        expect(partnerTierRevShare('integration')).toBeLessThan(partnerTierRevShare('solution'));
        expect(partnerTierRevShare('solution')).toBeLessThan(partnerTierRevShare('premier'));
        expect(partnerTierRevShare('premier')).toBeLessThan(partnerTierRevShare('oem'));
    });

    it('unknown tier → 0', () => {
        expect(partnerTierRevShare('unknown')).toBe(0);
    });
});

// ── applicationStatusColor ────────────────────────────────────────────────────

describe('applicationStatusColor', () => {
    it('approved → var(--cyan)', () => {
        expect(applicationStatusColor('approved')).toBe('var(--cyan)');
    });

    it('rejected → red hex', () => {
        expect(applicationStatusColor('rejected')).toBe('#ef4444');
    });

    it('pending → var(--amber)', () => {
        expect(applicationStatusColor('pending')).toBe('var(--amber)');
    });

    it('unknown status → amber (default)', () => {
        expect(applicationStatusColor('unknown')).toBe('var(--amber)');
    });
});

// ── validatePartnerApplication ────────────────────────────────────────────────

describe('validatePartnerApplication', () => {
    it('valid inputs return true', () => {
        expect(validatePartnerApplication('Acme Labs', 'https://acmelabs.com', 'We build pharma pipelines with AQOE.')).toBe(true);
    });

    it('empty company returns false', () => {
        expect(validatePartnerApplication('', 'https://acmelabs.com', 'We build pharma pipelines.')).toBe(false);
    });

    it('company with 1 char returns false', () => {
        expect(validatePartnerApplication('X', 'https://acmelabs.com', 'We build pharma pipelines.')).toBe(false);
    });

    it('non-http website returns false', () => {
        expect(validatePartnerApplication('Acme Labs', 'ftp://acmelabs.com', 'We build pharma pipelines.')).toBe(false);
    });

    it('empty website returns false', () => {
        expect(validatePartnerApplication('Acme Labs', '', 'We build pharma pipelines.')).toBe(false);
    });

    it('use case shorter than 10 chars returns false', () => {
        expect(validatePartnerApplication('Acme Labs', 'https://acmelabs.com', 'short')).toBe(false);
    });

    it('http (non-https) website is valid', () => {
        expect(validatePartnerApplication('Acme Labs', 'http://acmelabs.com', 'We build pharma pipelines with AQOE.')).toBe(true);
    });

    it('company exactly 2 chars is valid', () => {
        expect(validatePartnerApplication('AB', 'https://ab.com', 'We build pharma pipelines.')).toBe(true);
    });
});
