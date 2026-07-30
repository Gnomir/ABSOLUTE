/**
 * Tests for pure helper functions in developer/page.tsx — Status tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function serviceStatusColor(status: string): string {
    if (status === 'operational')  return '#22c55e';
    if (status === 'degraded')     return 'var(--amber)';
    if (status === 'outage')       return '#ef4444';
    if (status === 'maintenance')  return 'var(--cyan)';
    return 'var(--text-dim)';
}

function serviceStatusLabel(status: string): string {
    const labels: Record<string, string> = {
        operational: 'Operational',
        degraded:    'Degraded',
        outage:      'Outage',
        maintenance: 'Maintenance',
    };
    return labels[status] ?? status;
}

function uptimeBadgeColor(uptime: number): string {
    if (uptime >= 99.9) return '#22c55e';
    if (uptime >= 99.0) return 'var(--amber)';
    return '#ef4444';
}

function incidentSeverityColor(severity: string): string {
    if (severity === 'critical')    return '#ef4444';
    if (severity === 'major')       return 'var(--amber)';
    if (severity === 'minor')       return 'var(--cyan)';
    if (severity === 'maintenance') return 'var(--text-dim)';
    return 'var(--text-dim)';
}

// ── serviceStatusColor ────────────────────────────────────────────────────────

describe('serviceStatusColor', () => {
    it('operational → green hex', () => {
        expect(serviceStatusColor('operational')).toBe('#22c55e');
    });

    it('degraded → amber', () => {
        expect(serviceStatusColor('degraded')).toBe('var(--amber)');
    });

    it('outage → red hex', () => {
        expect(serviceStatusColor('outage')).toBe('#ef4444');
    });

    it('maintenance → cyan', () => {
        expect(serviceStatusColor('maintenance')).toBe('var(--cyan)');
    });

    it('unknown → text-dim', () => {
        expect(serviceStatusColor('unknown')).toBe('var(--text-dim)');
    });

    it('empty string → text-dim', () => {
        expect(serviceStatusColor('')).toBe('var(--text-dim)');
    });
});

// ── serviceStatusLabel ────────────────────────────────────────────────────────

describe('serviceStatusLabel', () => {
    it('operational → "Operational"', () => {
        expect(serviceStatusLabel('operational')).toBe('Operational');
    });

    it('degraded → "Degraded"', () => {
        expect(serviceStatusLabel('degraded')).toBe('Degraded');
    });

    it('outage → "Outage"', () => {
        expect(serviceStatusLabel('outage')).toBe('Outage');
    });

    it('maintenance → "Maintenance"', () => {
        expect(serviceStatusLabel('maintenance')).toBe('Maintenance');
    });

    it('unknown status returns input', () => {
        expect(serviceStatusLabel('partial')).toBe('partial');
    });
});

// ── uptimeBadgeColor ──────────────────────────────────────────────────────────

describe('uptimeBadgeColor', () => {
    it('100% → green', () => {
        expect(uptimeBadgeColor(100)).toBe('#22c55e');
    });

    it('99.99% → green', () => {
        expect(uptimeBadgeColor(99.99)).toBe('#22c55e');
    });

    it('99.9% → green (boundary)', () => {
        expect(uptimeBadgeColor(99.9)).toBe('#22c55e');
    });

    it('99.5% → amber', () => {
        expect(uptimeBadgeColor(99.5)).toBe('var(--amber)');
    });

    it('99.0% → amber (boundary)', () => {
        expect(uptimeBadgeColor(99.0)).toBe('var(--amber)');
    });

    it('98.5% → red', () => {
        expect(uptimeBadgeColor(98.5)).toBe('#ef4444');
    });

    it('0% → red', () => {
        expect(uptimeBadgeColor(0)).toBe('#ef4444');
    });
});

// ── incidentSeverityColor ─────────────────────────────────────────────────────

describe('incidentSeverityColor', () => {
    it('critical → red hex', () => {
        expect(incidentSeverityColor('critical')).toBe('#ef4444');
    });

    it('major → amber', () => {
        expect(incidentSeverityColor('major')).toBe('var(--amber)');
    });

    it('minor → cyan', () => {
        expect(incidentSeverityColor('minor')).toBe('var(--cyan)');
    });

    it('maintenance → text-dim', () => {
        expect(incidentSeverityColor('maintenance')).toBe('var(--text-dim)');
    });

    it('unknown → text-dim', () => {
        expect(incidentSeverityColor('informational')).toBe('var(--text-dim)');
    });
});
