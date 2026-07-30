/**
 * Tests for pharma-chem validation dashboard UI helpers — Session 168
 * (inline copies — project convention)
 */

// ── Inline helpers ────────────────────────────────────────────────────────────

function validationVerdictColor(verdict: string): string {
    if (verdict === 'VALIDATED')    return 'var(--mint)';
    if (verdict === 'PARTIAL')      return 'var(--amber)';
    if (verdict === 'NEEDS_REVIEW') return 'var(--red)';
    return 'var(--text-dim)';
}

function validationVerdictLabel(verdict: string): string {
    if (verdict === 'VALIDATED')    return 'VALIDATED ✓';
    if (verdict === 'PARTIAL')      return 'PARTIAL — review recommended';
    if (verdict === 'NEEDS_REVIEW') return 'NEEDS REVIEW';
    return verdict;
}

function metricRatingColor(rating: string): string {
    if (rating === 'EXCELLENT') return 'var(--mint)';
    if (rating === 'GOOD')      return 'var(--cyan)';
    if (rating === 'FAIR')      return 'var(--amber)';
    if (rating === 'POOR')      return 'var(--red)';
    return 'var(--text-dim)';
}

function metricRatingIcon(rating: string): string {
    if (rating === 'EXCELLENT') return '◉';
    if (rating === 'GOOD')      return '●';
    if (rating === 'FAIR')      return '◐';
    return '○';
}

function formatPearsonR(r: number | null): string {
    if (r === null || r === undefined) return 'N/A';
    const sign = r >= 0 ? '+' : '';
    return `r${sign}${r.toFixed(4)}`;
}

function overallScorePercent(score: number): string {
    return `${(score * 100).toFixed(1)}%`;
}

function moleculeClassLabel(cls: string): string {
    if (cls === 'A_small')   return 'Small Inorganics';
    if (cls === 'B_organic') return 'Small Organics';
    if (cls === 'C_hetero')  return 'Heterocyclic';
    if (cls === 'D_drug')    return 'Drug-Like';
    return cls;
}

function moleculeClassColor(cls: string): string {
    if (cls === 'A_small')   return 'var(--cyan)';
    if (cls === 'B_organic') return 'var(--mint)';
    if (cls === 'C_hetero')  return 'var(--amber)';
    if (cls === 'D_drug')    return 'var(--violet)';
    return 'var(--text-dim)';
}

function lipinskiAccuracyLabel(accuracy: number): string {
    if (accuracy >= 0.95) return 'PERFECT';
    if (accuracy >= 0.80) return 'GOOD';
    if (accuracy >= 0.60) return 'PARTIAL';
    return 'POOR';
}

function referenceSourceTag(propKey: string): string {
    if (propKey === 'ground_state_energy_hartree') return 'Szabo & Ostlund (1989)';
    if (propKey === 'ionization_potential_ev')      return 'NIST WebBook';
    if (propKey === 'homo_lumo_gap_ev')             return 'G2 Benchmark';
    if (propKey === 'mean_electronegativity')       return 'Pauling Scale';
    return 'Reference';
}

// ── validationVerdictColor ────────────────────────────────────────────────────

describe('validationVerdictColor', () => {
    it('VALIDATED → mint', () => {
        expect(validationVerdictColor('VALIDATED')).toBe('var(--mint)');
    });

    it('PARTIAL → amber', () => {
        expect(validationVerdictColor('PARTIAL')).toBe('var(--amber)');
    });

    it('NEEDS_REVIEW → red', () => {
        expect(validationVerdictColor('NEEDS_REVIEW')).toBe('var(--red)');
    });

    it('unknown → text-dim fallback', () => {
        expect(validationVerdictColor('UNKNOWN')).toBe('var(--text-dim)');
    });
});

// ── validationVerdictLabel ────────────────────────────────────────────────────

describe('validationVerdictLabel', () => {
    it('VALIDATED shows checkmark', () => {
        expect(validationVerdictLabel('VALIDATED')).toContain('✓');
    });

    it('PARTIAL → review recommendation', () => {
        expect(validationVerdictLabel('PARTIAL')).toContain('review');
    });

    it('NEEDS_REVIEW → uppercase emphasis', () => {
        expect(validationVerdictLabel('NEEDS_REVIEW')).toBe('NEEDS REVIEW');
    });

    it('unknown passthrough', () => {
        expect(validationVerdictLabel('CUSTOM')).toBe('CUSTOM');
    });
});

// ── metricRatingColor ─────────────────────────────────────────────────────────

describe('metricRatingColor', () => {
    it('EXCELLENT → mint', () => {
        expect(metricRatingColor('EXCELLENT')).toBe('var(--mint)');
    });

    it('GOOD → cyan', () => {
        expect(metricRatingColor('GOOD')).toBe('var(--cyan)');
    });

    it('FAIR → amber', () => {
        expect(metricRatingColor('FAIR')).toBe('var(--amber)');
    });

    it('POOR → red', () => {
        expect(metricRatingColor('POOR')).toBe('var(--red)');
    });

    it('N/A → text-dim', () => {
        expect(metricRatingColor('N/A')).toBe('var(--text-dim)');
    });
});

// ── metricRatingIcon ──────────────────────────────────────────────────────────

describe('metricRatingIcon', () => {
    it('EXCELLENT → filled circle', () => {
        expect(metricRatingIcon('EXCELLENT')).toBe('◉');
    });

    it('GOOD → bullet', () => {
        expect(metricRatingIcon('GOOD')).toBe('●');
    });

    it('FAIR → half circle', () => {
        expect(metricRatingIcon('FAIR')).toBe('◐');
    });

    it('POOR/unknown → empty circle', () => {
        expect(metricRatingIcon('POOR')).toBe('○');
    });
});

// ── formatPearsonR ────────────────────────────────────────────────────────────

describe('formatPearsonR', () => {
    it('positive r shows + sign', () => {
        expect(formatPearsonR(0.9512)).toBe('r+0.9512');
    });

    it('negative r shows minus sign', () => {
        expect(formatPearsonR(-0.3200)).toBe('r-0.3200');
    });

    it('null → N/A', () => {
        expect(formatPearsonR(null)).toBe('N/A');
    });

    it('zero → r+0.0000', () => {
        expect(formatPearsonR(0)).toBe('r+0.0000');
    });
});

// ── overallScorePercent ───────────────────────────────────────────────────────

describe('overallScorePercent', () => {
    it('1.0 → 100.0%', () => {
        expect(overallScorePercent(1.0)).toBe('100.0%');
    });

    it('0.9450 → 94.5%', () => {
        expect(overallScorePercent(0.945)).toBe('94.5%');
    });

    it('0.0 → 0.0%', () => {
        expect(overallScorePercent(0)).toBe('0.0%');
    });
});

// ── moleculeClassLabel ────────────────────────────────────────────────────────

describe('moleculeClassLabel', () => {
    it('A_small → Small Inorganics', () => {
        expect(moleculeClassLabel('A_small')).toBe('Small Inorganics');
    });

    it('B_organic → Small Organics', () => {
        expect(moleculeClassLabel('B_organic')).toBe('Small Organics');
    });

    it('C_hetero → Heterocyclic', () => {
        expect(moleculeClassLabel('C_hetero')).toBe('Heterocyclic');
    });

    it('D_drug → Drug-Like', () => {
        expect(moleculeClassLabel('D_drug')).toBe('Drug-Like');
    });
});

// ── moleculeClassColor ────────────────────────────────────────────────────────

describe('moleculeClassColor', () => {
    it('A_small → cyan', () => {
        expect(moleculeClassColor('A_small')).toBe('var(--cyan)');
    });

    it('D_drug → violet', () => {
        expect(moleculeClassColor('D_drug')).toBe('var(--violet)');
    });

    it('unknown → text-dim', () => {
        expect(moleculeClassColor('X_unknown')).toBe('var(--text-dim)');
    });
});

// ── lipinskiAccuracyLabel ─────────────────────────────────────────────────────

describe('lipinskiAccuracyLabel', () => {
    it('1.0 → PERFECT', () => {
        expect(lipinskiAccuracyLabel(1.0)).toBe('PERFECT');
    });

    it('0.90 → GOOD', () => {
        expect(lipinskiAccuracyLabel(0.90)).toBe('GOOD');
    });

    it('0.70 → PARTIAL', () => {
        expect(lipinskiAccuracyLabel(0.70)).toBe('PARTIAL');
    });

    it('0.40 → POOR', () => {
        expect(lipinskiAccuracyLabel(0.40)).toBe('POOR');
    });
});

// ── referenceSourceTag ────────────────────────────────────────────────────────

describe('referenceSourceTag', () => {
    it('energy → Szabo & Ostlund', () => {
        expect(referenceSourceTag('ground_state_energy_hartree')).toContain('Szabo');
    });

    it('IP → NIST', () => {
        expect(referenceSourceTag('ionization_potential_ev')).toContain('NIST');
    });

    it('HOMO-LUMO → G2', () => {
        expect(referenceSourceTag('homo_lumo_gap_ev')).toContain('G2');
    });

    it('EN → Pauling', () => {
        expect(referenceSourceTag('mean_electronegativity')).toContain('Pauling');
    });
});
