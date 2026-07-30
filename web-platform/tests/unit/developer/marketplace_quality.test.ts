/**
 * Tests for quality gate helpers used in (dashboard)/marketplace/page.tsx
 * (inline copies — project convention for Jest unit tests)
 */

// ── Inline copies of quality helpers ─────────────────────────────────────────

const AUTO_APPROVE_THRESHOLD = 80;

function qualityColor(score: number): string {
    if (score >= 80) return 'var(--mint)';
    if (score >= 60) return 'var(--cyan)';
    if (score >= 40) return 'var(--amber)';
    return 'var(--red)';
}

function qualityTierLabel(score: number): string {
    if (score >= 80) return 'EXCELLENT';
    if (score >= 60) return 'GOOD';
    if (score >= 40) return 'FAIR';
    return 'NEEDS WORK';
}

function qualityAutoApproveText(score: number): string {
    if (score >= AUTO_APPROVE_THRESHOLD) {
        return `Score ${score}/100 — will be auto-approved instantly`;
    }
    const gap = AUTO_APPROVE_THRESHOLD - score;
    return `Score ${score}/100 — need ${gap} more points for auto-approval`;
}

function qualityBreakdownTotal(breakdown: Record<string, number>): number {
    return Object.values(breakdown).reduce((a, b) => a + b, 0);
}

function qualityProgressWidth(score: number): number {
    return Math.min(100, Math.max(0, score));
}

function qualitySuggestionsText(suggestions: string[]): string {
    if (suggestions.length === 0) return 'Perfect listing — no improvements needed.';
    return `${suggestions.length} suggestion${suggestions.length > 1 ? 's' : ''} to improve your score.`;
}

// ── qualityColor ──────────────────────────────────────────────────────────────

describe('qualityColor', () => {
    it('score 80 → mint (auto-approve boundary)', () => {
        expect(qualityColor(80)).toBe('var(--mint)');
    });

    it('score 100 → mint', () => {
        expect(qualityColor(100)).toBe('var(--mint)');
    });

    it('score 60 → cyan (good tier boundary)', () => {
        expect(qualityColor(60)).toBe('var(--cyan)');
    });

    it('score 75 → cyan', () => {
        expect(qualityColor(75)).toBe('var(--cyan)');
    });

    it('score 40 → amber (fair tier boundary)', () => {
        expect(qualityColor(40)).toBe('var(--amber)');
    });

    it('score 55 → amber', () => {
        expect(qualityColor(55)).toBe('var(--amber)');
    });

    it('score 39 → red (needs work)', () => {
        expect(qualityColor(39)).toBe('var(--red)');
    });

    it('score 0 → red', () => {
        expect(qualityColor(0)).toBe('var(--red)');
    });
});

// ── qualityTierLabel ──────────────────────────────────────────────────────────

describe('qualityTierLabel', () => {
    it('80+ → EXCELLENT', () => {
        expect(qualityTierLabel(80)).toBe('EXCELLENT');
    });

    it('60+ → GOOD', () => {
        expect(qualityTierLabel(60)).toBe('GOOD');
    });

    it('40+ → FAIR', () => {
        expect(qualityTierLabel(40)).toBe('FAIR');
    });

    it('<40 → NEEDS WORK', () => {
        expect(qualityTierLabel(39)).toBe('NEEDS WORK');
    });

    it('100 → EXCELLENT', () => {
        expect(qualityTierLabel(100)).toBe('EXCELLENT');
    });
});

// ── qualityAutoApproveText ────────────────────────────────────────────────────

describe('qualityAutoApproveText', () => {
    it('score ≥80 → mentions auto-approved', () => {
        const text = qualityAutoApproveText(80);
        expect(text).toContain('auto-approved');
        expect(text).toContain('80/100');
    });

    it('score 100 → auto-approved', () => {
        const text = qualityAutoApproveText(100);
        expect(text).toContain('auto-approved');
    });

    it('score 79 → shows gap of 1', () => {
        const text = qualityAutoApproveText(79);
        expect(text).toContain('1 more points');
    });

    it('score 50 → shows gap of 30', () => {
        const text = qualityAutoApproveText(50);
        expect(text).toContain('30 more points');
    });

    it('score 0 → shows gap of 80', () => {
        const text = qualityAutoApproveText(0);
        expect(text).toContain('80 more points');
    });
});

// ── qualityBreakdownTotal ─────────────────────────────────────────────────────

describe('qualityBreakdownTotal', () => {
    it('sums all 9 breakdown dimensions', () => {
        const breakdown = {
            name: 8, tagline: 15, description: 20,
            tags: 15, sdk_languages: 15, category: 5,
            pricing: 7, demo_url: 10, repo_url: 5,
        };
        expect(qualityBreakdownTotal(breakdown)).toBe(100);
    });

    it('partial breakdown sums correctly', () => {
        expect(qualityBreakdownTotal({ name: 5, tagline: 10 })).toBe(15);
    });

    it('empty breakdown → 0', () => {
        expect(qualityBreakdownTotal({})).toBe(0);
    });

    it('all zeros → 0', () => {
        const breakdown = { name: 0, tagline: 0, description: 0, tags: 0 };
        expect(qualityBreakdownTotal(breakdown)).toBe(0);
    });
});

// ── qualityProgressWidth ──────────────────────────────────────────────────────

describe('qualityProgressWidth', () => {
    it('score 50 → width 50', () => {
        expect(qualityProgressWidth(50)).toBe(50);
    });

    it('score 0 → width 0', () => {
        expect(qualityProgressWidth(0)).toBe(0);
    });

    it('score 100 → width 100', () => {
        expect(qualityProgressWidth(100)).toBe(100);
    });

    it('score > 100 → clamped to 100', () => {
        expect(qualityProgressWidth(120)).toBe(100);
    });

    it('negative → clamped to 0', () => {
        expect(qualityProgressWidth(-5)).toBe(0);
    });
});

// ── qualitySuggestionsText ────────────────────────────────────────────────────

describe('qualitySuggestionsText', () => {
    it('empty array → perfect message', () => {
        expect(qualitySuggestionsText([])).toContain('Perfect');
    });

    it('1 suggestion → singular form', () => {
        const text = qualitySuggestionsText(['Add a demo URL.']);
        expect(text).toContain('1 suggestion');
        expect(text).not.toContain('suggestions');
    });

    it('3 suggestions → plural form', () => {
        const text = qualitySuggestionsText(['a', 'b', 'c']);
        expect(text).toContain('3 suggestions');
    });
});
