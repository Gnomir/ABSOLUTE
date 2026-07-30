/**
 * Tests for pure helper functions in developer/page.tsx — Changelog tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function changelogCategoryColor(category: string): string {
    if (category === 'breaking')    return '#ef4444';
    if (category === 'feat')        return 'var(--cyan)';
    if (category === 'fix')         return '#22c55e';
    if (category === 'deprecation') return 'var(--amber)';
    return 'var(--text-dim)';
}

function changelogCategoryLabel(category: string): string {
    const labels: Record<string, string> = {
        feat:        'Feature',
        fix:         'Bug Fix',
        breaking:    'Breaking',
        deprecation: 'Deprecated',
    };
    return labels[category] ?? category;
}

function filterChangelog<T extends { category: string }>(entries: T[], category: string): T[] {
    if (!category || category === 'all') return entries;
    return entries.filter(e => e.category === category);
}

function formatChangelogDate(dateStr: string): string {
    const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const parts = dateStr.split('-').map(Number);
    if (parts.length < 3 || parts.some(isNaN)) return dateStr;
    const [y, m, d] = parts;
    return `${String(d).padStart(2, '0')} ${months[m - 1]} ${y}`;
}

// ── Test data ────────────────────────────────────────────────────────────────

const SAMPLE_ENTRIES = [
    { id: 'cl-003', version: '1.4.0', date: '2026-06-01', category: 'feat',        title: 'Partner API', description: '...', affected_endpoints: [] },
    { id: 'cl-002', version: '1.2.1', date: '2026-05-20', category: 'fix',         title: 'Webhook fix', description: '...', affected_endpoints: [] },
    { id: 'cl-001', version: '1.1.0', date: '2026-04-25', category: 'deprecation', title: 'Key deprec', description: '...', affected_endpoints: [] },
];

// ── changelogCategoryColor ────────────────────────────────────────────────────

describe('changelogCategoryColor', () => {
    it('breaking → red hex', () => {
        expect(changelogCategoryColor('breaking')).toBe('#ef4444');
    });

    it('feat → var(--cyan)', () => {
        expect(changelogCategoryColor('feat')).toBe('var(--cyan)');
    });

    it('fix → green hex', () => {
        expect(changelogCategoryColor('fix')).toBe('#22c55e');
    });

    it('deprecation → var(--amber)', () => {
        expect(changelogCategoryColor('deprecation')).toBe('var(--amber)');
    });

    it('unknown category → var(--text-dim)', () => {
        expect(changelogCategoryColor('unknown')).toBe('var(--text-dim)');
    });
});

// ── changelogCategoryLabel ────────────────────────────────────────────────────

describe('changelogCategoryLabel', () => {
    it('feat → "Feature"', () => {
        expect(changelogCategoryLabel('feat')).toBe('Feature');
    });

    it('fix → "Bug Fix"', () => {
        expect(changelogCategoryLabel('fix')).toBe('Bug Fix');
    });

    it('breaking → "Breaking"', () => {
        expect(changelogCategoryLabel('breaking')).toBe('Breaking');
    });

    it('deprecation → "Deprecated"', () => {
        expect(changelogCategoryLabel('deprecation')).toBe('Deprecated');
    });

    it('unknown returns the input string', () => {
        expect(changelogCategoryLabel('custom')).toBe('custom');
    });
});

// ── filterChangelog ───────────────────────────────────────────────────────────

describe('filterChangelog', () => {
    it('category "all" returns all entries', () => {
        expect(filterChangelog(SAMPLE_ENTRIES, 'all')).toHaveLength(3);
    });

    it('empty category returns all entries', () => {
        expect(filterChangelog(SAMPLE_ENTRIES, '')).toHaveLength(3);
    });

    it('category "feat" returns only feat entries', () => {
        const result = filterChangelog(SAMPLE_ENTRIES, 'feat');
        expect(result).toHaveLength(1);
        expect(result[0].category).toBe('feat');
    });

    it('category "fix" returns only fix entries', () => {
        const result = filterChangelog(SAMPLE_ENTRIES, 'fix');
        expect(result).toHaveLength(1);
        expect(result[0].category).toBe('fix');
    });

    it('category "deprecation" returns only deprecation entries', () => {
        const result = filterChangelog(SAMPLE_ENTRIES, 'deprecation');
        expect(result).toHaveLength(1);
        expect(result[0].category).toBe('deprecation');
    });

    it('category "breaking" on data with no breaking → empty array', () => {
        expect(filterChangelog(SAMPLE_ENTRIES, 'breaking')).toHaveLength(0);
    });

    it('result entries all have the filtered category', () => {
        const result = filterChangelog(SAMPLE_ENTRIES, 'feat');
        result.forEach(e => expect(e.category).toBe('feat'));
    });
});

// ── formatChangelogDate ───────────────────────────────────────────────────────

describe('formatChangelogDate', () => {
    it('2026-06-01 → "01 Jun 2026"', () => {
        expect(formatChangelogDate('2026-06-01')).toBe('01 Jun 2026');
    });

    it('2026-04-10 → "10 Apr 2026"', () => {
        expect(formatChangelogDate('2026-04-10')).toBe('10 Apr 2026');
    });

    it('2026-12-31 → "31 Dec 2026"', () => {
        expect(formatChangelogDate('2026-12-31')).toBe('31 Dec 2026');
    });

    it('single-digit day is zero-padded', () => {
        expect(formatChangelogDate('2026-01-05')).toBe('05 Jan 2026');
    });

    it('invalid string returns input as-is', () => {
        expect(formatChangelogDate('not-a-date')).toBe('not-a-date');
    });
});
