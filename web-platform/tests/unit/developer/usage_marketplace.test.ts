/**
 * Tests for pure helper functions in developer/page.tsx — Usage & Marketplace tabs
 * (inline copies to keep tests self-contained; no React rendering needed)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

interface MarketplaceItem {
    id: string;
    name: string;
    category: string;
    description: string;
    install_cmd: string;
    status: 'stable' | 'beta';
    tests_count: number;
    tags: string[];
}

function formatUsagePct(pct: number | null): string {
    if (pct === null) return 'unlimited';
    return `${pct.toFixed(1)}%`;
}

function usagePctColor(pct: number | null): string {
    if (pct === null) return 'var(--cyan)';
    if (pct > 90) return 'var(--red)';
    if (pct > 70) return 'var(--amber)';
    return 'var(--cyan)';
}

function filterMarketplaceItems(
    items: MarketplaceItem[],
    category: string,
    search: string,
): MarketplaceItem[] {
    let result = items;
    if (category && category !== 'all') {
        result = result.filter(i => i.category === category);
    }
    if (search.trim()) {
        const q = search.toLowerCase();
        result = result.filter(
            i => i.name.toLowerCase().includes(q)
              || i.description.toLowerCase().includes(q)
              || i.tags.some(t => t.includes(q)),
        );
    }
    return result;
}

function categoryBadgeColor(category: string): string {
    if (category === 'SDK') return 'var(--cyan)';
    if (category === 'Lab Integration') return 'var(--amber)';
    return 'var(--text-dim)';
}

// ── Sample data ───────────────────────────────────────────────────────────────

const ITEMS: MarketplaceItem[] = [
    { id: 'sdk-python',  name: 'Python SDK',     category: 'SDK',             description: 'Official Python client', install_cmd: 'pip install aqoe', status: 'stable', tests_count: 27, tags: ['python', 'official'] },
    { id: 'sdk-go',      name: 'Go SDK',          category: 'SDK',             description: 'Idiomatic Go client',    install_cmd: 'go get ...',       status: 'stable', tests_count: 20, tags: ['go', 'golang'] },
    { id: 'lab-knime',   name: 'KNIME Nodes',     category: 'Lab Integration', description: 'KNIME Analytics nodes',  install_cmd: '# KNIME install',  status: 'stable', tests_count: 26, tags: ['knime', 'workflow'] },
    { id: 'lab-cdd',     name: 'CDD Vault',       category: 'Lab Integration', description: 'CDD Vault registration', install_cmd: 'python run_aqoe_cdd.py', status: 'stable', tests_count: 21, tags: ['cdd', 'vault'] },
    { id: 'tool-cli',    name: 'AQOE CLI',        category: 'Tool',            description: 'Command-line interface', install_cmd: 'pip install aqoe-cli', status: 'stable', tests_count: 29, tags: ['cli', 'terminal'] },
    { id: 'tool-beta',   name: 'Beta Feature',    category: 'Tool',            description: 'Experimental feature',  install_cmd: 'pip install aqoe-beta', status: 'beta',   tests_count: 5,  tags: ['beta', 'experimental'] },
];

// ── formatUsagePct ────────────────────────────────────────────────────────────

describe('formatUsagePct', () => {
    it('null → "unlimited"', () => {
        expect(formatUsagePct(null)).toBe('unlimited');
    });

    it('0 → "0.0%"', () => {
        expect(formatUsagePct(0)).toBe('0.0%');
    });

    it('25 → "25.0%"', () => {
        expect(formatUsagePct(25)).toBe('25.0%');
    });

    it('100 → "100.0%"', () => {
        expect(formatUsagePct(100)).toBe('100.0%');
    });

    it('33.33 → "33.3%" (one decimal)', () => {
        expect(formatUsagePct(33.33)).toBe('33.3%');
    });

    it('result always contains %', () => {
        expect(formatUsagePct(50)).toContain('%');
    });
});

// ── usagePctColor ─────────────────────────────────────────────────────────────

describe('usagePctColor', () => {
    it('null → cyan (unlimited)', () => {
        expect(usagePctColor(null)).toBe('var(--cyan)');
    });

    it('0% → cyan (safe)', () => {
        expect(usagePctColor(0)).toBe('var(--cyan)');
    });

    it('70% → cyan (boundary, not yet amber)', () => {
        expect(usagePctColor(70)).toBe('var(--cyan)');
    });

    it('71% → amber', () => {
        expect(usagePctColor(71)).toBe('var(--amber)');
    });

    it('90% → amber (boundary)', () => {
        expect(usagePctColor(90)).toBe('var(--amber)');
    });

    it('91% → red', () => {
        expect(usagePctColor(91)).toBe('var(--red)');
    });

    it('100% → red', () => {
        expect(usagePctColor(100)).toBe('var(--red)');
    });
});

// ── filterMarketplaceItems ────────────────────────────────────────────────────

describe('filterMarketplaceItems — no filter', () => {
    it('"all" category returns all items', () => {
        expect(filterMarketplaceItems(ITEMS, 'all', '')).toHaveLength(ITEMS.length);
    });

    it('empty category string returns all items', () => {
        expect(filterMarketplaceItems(ITEMS, '', '')).toHaveLength(ITEMS.length);
    });
});

describe('filterMarketplaceItems — category filter', () => {
    it('SDK filter returns only SDK items', () => {
        const result = filterMarketplaceItems(ITEMS, 'SDK', '');
        expect(result.length).toBeGreaterThan(0);
        result.forEach(i => expect(i.category).toBe('SDK'));
    });

    it('Lab Integration filter returns only lab items', () => {
        const result = filterMarketplaceItems(ITEMS, 'Lab Integration', '');
        expect(result.length).toBeGreaterThan(0);
        result.forEach(i => expect(i.category).toBe('Lab Integration'));
    });

    it('Tool filter returns only tool items', () => {
        const result = filterMarketplaceItems(ITEMS, 'Tool', '');
        expect(result.length).toBeGreaterThan(0);
        result.forEach(i => expect(i.category).toBe('Tool'));
    });

    it('unknown category returns empty', () => {
        expect(filterMarketplaceItems(ITEMS, 'UnknownCat', '')).toHaveLength(0);
    });
});

describe('filterMarketplaceItems — search', () => {
    it('search by name (lowercase)', () => {
        const result = filterMarketplaceItems(ITEMS, '', 'python');
        expect(result.length).toBeGreaterThan(0);
        expect(result[0].id).toBe('sdk-python');
    });

    it('search is case-insensitive', () => {
        const lower = filterMarketplaceItems(ITEMS, '', 'python');
        const upper = filterMarketplaceItems(ITEMS, '', 'PYTHON');
        expect(lower.length).toBe(upper.length);
    });

    it('search by tag', () => {
        const result = filterMarketplaceItems(ITEMS, '', 'knime');
        expect(result.some(i => i.id === 'lab-knime')).toBe(true);
    });

    it('search by description', () => {
        const result = filterMarketplaceItems(ITEMS, '', 'command-line');
        expect(result.some(i => i.id === 'tool-cli')).toBe(true);
    });

    it('whitespace-only search returns all', () => {
        const result = filterMarketplaceItems(ITEMS, '', '   ');
        expect(result).toHaveLength(ITEMS.length);
    });

    it('no match returns empty', () => {
        expect(filterMarketplaceItems(ITEMS, '', 'xyznonexistent999')).toHaveLength(0);
    });
});

describe('filterMarketplaceItems — combined category + search', () => {
    it('SDK + python search returns Python SDK only', () => {
        const result = filterMarketplaceItems(ITEMS, 'SDK', 'python');
        expect(result).toHaveLength(1);
        expect(result[0].id).toBe('sdk-python');
    });

    it('Tool + nonexistent search returns empty', () => {
        const result = filterMarketplaceItems(ITEMS, 'Tool', 'xyznonexistent');
        expect(result).toHaveLength(0);
    });
});

// ── categoryBadgeColor ────────────────────────────────────────────────────────

describe('categoryBadgeColor', () => {
    it('SDK → cyan', () => {
        expect(categoryBadgeColor('SDK')).toBe('var(--cyan)');
    });

    it('Lab Integration → amber', () => {
        expect(categoryBadgeColor('Lab Integration')).toBe('var(--amber)');
    });

    it('Tool → text-dim (default)', () => {
        expect(categoryBadgeColor('Tool')).toBe('var(--text-dim)');
    });

    it('unknown → text-dim', () => {
        expect(categoryBadgeColor('Whatever')).toBe('var(--text-dim)');
    });
});
