/**
 * holomisha_certify.test.ts — Jest tests for /dashboard/holomisha page helpers
 * ===========================================================================
 * Tests:
 *   TestZakartovanistColor      (9)  — level 1–8 + boundary
 *   TestZakartovanistLabel      (9)  — level 1–8 + unknown
 *   TestIsCertified             (5)  — boundary conditions
 *   TestFormatProofHash         (4)  — truncation
 *   TestHealStatusLabel         (4)  — all branches
 *   TestLevelDescription        (4)  — sample levels
 *   TestHarmonicBar             (4)  — clamping + scaling
 *
 * Author: Inventor Mironov Mykhailo Viktorovych
 */

import {
    zakartovanistColor,
    zakartovanistLabel,
    isCertified,
    formatProofHash,
    healStatusLabel,
    levelDescription,
    harmonicBar,
} from '../../../app/(dashboard)/holomisha/page';

// ── TestZakartovanistColor ────────────────────────────────────────────────────

describe('TestZakartovanistColor', () => {
    test('level 0 returns dim', () => {
        expect(zakartovanistColor(0)).toBe('var(--text-dim)');
    });
    test('level 1 returns red', () => {
        expect(zakartovanistColor(1)).toBe('var(--red)');
    });
    test('level 2 returns red', () => {
        expect(zakartovanistColor(2)).toBe('var(--red)');
    });
    test('level 3 returns amber', () => {
        expect(zakartovanistColor(3)).toBe('var(--amber)');
    });
    test('level 4 returns amber', () => {
        expect(zakartovanistColor(4)).toBe('var(--amber)');
    });
    test('level 5 returns mint', () => {
        expect(zakartovanistColor(5)).toBe('var(--mint)');
    });
    test('level 6 returns mint', () => {
        expect(zakartovanistColor(6)).toBe('var(--mint)');
    });
    test('level 7 returns cyan', () => {
        expect(zakartovanistColor(7)).toBe('var(--cyan)');
    });
    test('level 8 returns cyan', () => {
        expect(zakartovanistColor(8)).toBe('var(--cyan)');
    });
});

// ── TestZakartovanistLabel ────────────────────────────────────────────────────

describe('TestZakartovanistLabel', () => {
    const expected: Record<number, string> = {
        1: 'IMPERIL',
        2: 'CRITICAL',
        3: 'VIGILANT',
        4: 'GUARDED',
        5: 'FIRMA',
        6: 'FORTIS',
        7: 'ALTA',
        8: 'MAXIMA',
    };
    Object.entries(expected).forEach(([lvl, name]) => {
        test(`level ${lvl} → ${name}`, () => {
            expect(zakartovanistLabel(Number(lvl))).toBe(name);
        });
    });
    test('unknown level returns UNKNOWN', () => {
        expect(zakartovanistLabel(99)).toBe('UNKNOWN');
    });
});

// ── TestIsCertified ───────────────────────────────────────────────────────────

describe('TestIsCertified', () => {
    test('level 4 is NOT certified', () => {
        expect(isCertified(4)).toBe(false);
    });
    test('level 5 IS certified', () => {
        expect(isCertified(5)).toBe(true);
    });
    test('level 1 is NOT certified', () => {
        expect(isCertified(1)).toBe(false);
    });
    test('level 8 IS certified', () => {
        expect(isCertified(8)).toBe(true);
    });
    test('level 0 is NOT certified', () => {
        expect(isCertified(0)).toBe(false);
    });
});

// ── TestFormatProofHash ───────────────────────────────────────────────────────

describe('TestFormatProofHash', () => {
    test('short hash returned as-is', () => {
        expect(formatProofHash('abc')).toBe('abc');
    });
    test('exact 16 chars returned as-is', () => {
        expect(formatProofHash('abcdef1234567890')).toBe('abcdef1234567890');
    });
    test('long hash truncated to 16 + ellipsis', () => {
        const hash = 'a3f7c2e1d09b5847a3f7c2e1d09b5847a3f7c2e1d09b5847a3f7c2e1d09b5847';
        const result = formatProofHash(hash);
        expect(result).toBe('a3f7c2e1d09b5847…');
    });
    test('empty string returned as-is', () => {
        expect(formatProofHash('')).toBe('');
    });
});

// ── TestHealStatusLabel ───────────────────────────────────────────────────────

describe('TestHealStatusLabel', () => {
    test('no healing needed → NO VIOLATIONS', () => {
        expect(healStatusLabel(false, false, false)).toBe('NO VIOLATIONS');
    });
    test('healing skipped → SKIPPED', () => {
        expect(healStatusLabel(false, true, true)).toContain('SKIPPED');
    });
    test('heal approved → PATCHES APPROVED', () => {
        expect(healStatusLabel(true, false, true)).toBe('PATCHES APPROVED');
    });
    test('heal needed but rejected → PATCHES REJECTED', () => {
        expect(healStatusLabel(false, false, true)).toBe('PATCHES REJECTED');
    });
});

// ── TestLevelDescription ──────────────────────────────────────────────────────

describe('TestLevelDescription', () => {
    test('level 1 mentions zero_state_integrity_loss', () => {
        expect(levelDescription(1)).toContain('IMPERIL');
    });
    test('level 5 mentions FIRMA and harmonic', () => {
        const desc = levelDescription(5);
        expect(desc).toContain('FIRMA');
        expect(desc).toContain('harmonic');
    });
    test('level 8 mentions MAXIMA', () => {
        expect(levelDescription(8)).toContain('MAXIMA');
    });
    test('unknown level returns Level N', () => {
        expect(levelDescription(99)).toBe('Level 99');
    });
});

// ── TestHarmonicBar ───────────────────────────────────────────────────────────

describe('TestHarmonicBar', () => {
    test('0.0 → 0', () => {
        expect(harmonicBar(0.0)).toBe(0);
    });
    test('1.0 → 100', () => {
        expect(harmonicBar(1.0)).toBe(100);
    });
    test('0.5 → 50', () => {
        expect(harmonicBar(0.5)).toBe(50);
    });
    test('negative clamped to 0', () => {
        expect(harmonicBar(-0.5)).toBe(0);
    });
    test('above 1.0 clamped to 100', () => {
        expect(harmonicBar(1.5)).toBe(100);
    });
});
