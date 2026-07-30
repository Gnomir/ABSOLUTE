/**
 * Tests for pure helper functions in developer/page.tsx — Docs tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function methodBadgeColor(method: string): string {
    if (method === 'GET')    return 'var(--cyan)';
    if (method === 'POST')   return 'var(--amber)';
    if (method === 'PUT')    return '#a78bfa';
    if (method === 'DELETE') return '#ef4444';
    return 'var(--text-dim)';
}

function docsCategoryLabel(category: string): string {
    if (category === 'compute')   return 'Compute';
    if (category === 'optimize')  return 'Optimize';
    if (category === 'pharma')    return 'Pharma & Drug Discovery';
    if (category === 'logistics') return 'Logistics';
    if (category === 'finance')   return 'Finance';
    if (category === 'defense')   return 'Defense & Sovereign';
    if (category === 'certify')   return 'Certification';
    if (category === 'benchmark') return 'Benchmarks';
    if (category === 'platform')  return 'Platform';
    return category;
}

function formatParamRequired(required: boolean): string {
    return required ? 'required' : 'optional';
}

function searchDocsEndpoints(
    endpoints: Array<{ path: string; summary: string; description: string; category: string }>,
    query: string,
): typeof endpoints {
    if (!query) return endpoints;
    const q = query.toLowerCase();
    return endpoints.filter(ep =>
        ep.path.toLowerCase().includes(q) ||
        ep.summary.toLowerCase().includes(q) ||
        ep.description.toLowerCase().includes(q) ||
        ep.category.toLowerCase().includes(q),
    );
}

// ── Sample endpoint fixtures ──────────────────────────────────────────────────

const _FIXTURES = [
    { path: '/api/v1/compute',      summary: 'O(1) Amplitude Amplification', description: 'Computes cos² formula', category: 'compute' },
    { path: '/api/v1/pharma/screen', summary: 'Drug Screening',               description: 'Screen SMILES compounds', category: 'pharma' },
    { path: '/api/v1/finance/risk',  summary: 'Portfolio Risk',               description: 'VaR and CVaR analysis', category: 'finance' },
];

// ── methodBadgeColor ──────────────────────────────────────────────────────────

describe('methodBadgeColor', () => {
    it('GET → cyan', () => {
        expect(methodBadgeColor('GET')).toBe('var(--cyan)');
    });

    it('POST → amber', () => {
        expect(methodBadgeColor('POST')).toBe('var(--amber)');
    });

    it('PUT → purple', () => {
        expect(methodBadgeColor('PUT')).toBe('#a78bfa');
    });

    it('DELETE → red', () => {
        expect(methodBadgeColor('DELETE')).toBe('#ef4444');
    });

    it('unknown → text-dim', () => {
        expect(methodBadgeColor('PATCH')).toBe('var(--text-dim)');
        expect(methodBadgeColor('unknown')).toBe('var(--text-dim)');
    });
});

// ── docsCategoryLabel ─────────────────────────────────────────────────────────

describe('docsCategoryLabel', () => {
    it('compute → "Compute"', () => {
        expect(docsCategoryLabel('compute')).toBe('Compute');
    });

    it('optimize → "Optimize"', () => {
        expect(docsCategoryLabel('optimize')).toBe('Optimize');
    });

    it('pharma → full label', () => {
        expect(docsCategoryLabel('pharma')).toBe('Pharma & Drug Discovery');
    });

    it('logistics → "Logistics"', () => {
        expect(docsCategoryLabel('logistics')).toBe('Logistics');
    });

    it('finance → "Finance"', () => {
        expect(docsCategoryLabel('finance')).toBe('Finance');
    });

    it('defense → "Defense & Sovereign"', () => {
        expect(docsCategoryLabel('defense')).toBe('Defense & Sovereign');
    });

    it('certify → "Certification"', () => {
        expect(docsCategoryLabel('certify')).toBe('Certification');
    });

    it('benchmark → "Benchmarks"', () => {
        expect(docsCategoryLabel('benchmark')).toBe('Benchmarks');
    });

    it('platform → "Platform"', () => {
        expect(docsCategoryLabel('platform')).toBe('Platform');
    });

    it('unknown → echoes input', () => {
        expect(docsCategoryLabel('custom_cat')).toBe('custom_cat');
    });
});

// ── formatParamRequired ───────────────────────────────────────────────────────

describe('formatParamRequired', () => {
    it('true → "required"', () => {
        expect(formatParamRequired(true)).toBe('required');
    });

    it('false → "optional"', () => {
        expect(formatParamRequired(false)).toBe('optional');
    });
});

// ── searchDocsEndpoints ───────────────────────────────────────────────────────

describe('searchDocsEndpoints', () => {
    it('empty array → empty result', () => {
        expect(searchDocsEndpoints([], 'pharma')).toEqual([]);
    });

    it('empty query → all endpoints returned', () => {
        expect(searchDocsEndpoints(_FIXTURES, '')).toEqual(_FIXTURES);
    });

    it('finds by category', () => {
        const result = searchDocsEndpoints(_FIXTURES, 'pharma');
        expect(result).toHaveLength(1);
        expect(result[0].category).toBe('pharma');
    });

    it('finds by path', () => {
        const result = searchDocsEndpoints(_FIXTURES, 'compute');
        expect(result.some(ep => ep.path.includes('compute'))).toBe(true);
    });

    it('finds by summary', () => {
        const result = searchDocsEndpoints(_FIXTURES, 'Portfolio');
        expect(result).toHaveLength(1);
        expect(result[0].summary).toBe('Portfolio Risk');
    });

    it('case-insensitive search', () => {
        const lower  = searchDocsEndpoints(_FIXTURES, 'drug screening');
        const upper  = searchDocsEndpoints(_FIXTURES, 'DRUG SCREENING');
        expect(lower).toHaveLength(1);
        expect(upper).toHaveLength(1);
        expect(lower[0].path).toBe(upper[0].path);
    });

    it('non-matching query → empty array', () => {
        expect(searchDocsEndpoints(_FIXTURES, 'xyzNeverMatches99999')).toEqual([]);
    });

    it('finds by description', () => {
        const result = searchDocsEndpoints(_FIXTURES, 'SMILES');
        expect(result).toHaveLength(1);
        expect(result[0].category).toBe('pharma');
    });
});
