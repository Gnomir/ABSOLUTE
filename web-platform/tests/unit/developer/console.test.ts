/**
 * Tests for pure helper functions in developer/page.tsx — Console tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function healthStatusColor(status: string): string {
    if (status === 'good')     return '#22c55e';
    if (status === 'warning')  return 'var(--amber)';
    if (status === 'degraded') return '#ef4444';
    return 'var(--text-dim)';
}

function healthStatusLabel(status: string): string {
    if (status === 'good')     return 'All Systems Healthy';
    if (status === 'warning')  return 'Attention Required';
    if (status === 'degraded') return 'Service Degraded';
    return 'Unknown';
}

function formatConsoleMetric(value: number): string {
    if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
    if (value >= 1_000)     return `${(value / 1_000).toFixed(1)}K`;
    return String(value);
}

function consoleCardAccent(section: string): string {
    const map: Record<string, string> = {
        keys:          'var(--cyan)',
        usage:         'var(--amber)',
        team:          '#a78bfa',
        webhooks:      'var(--cyan)',
        notifications: 'var(--amber)',
        partner:       '#22c55e',
        incidents:     '#ef4444',
    };
    return map[section] ?? 'var(--text-dim)';
}

// ── healthStatusColor ─────────────────────────────────────────────────────────

describe('healthStatusColor', () => {
    it('good → green hex', () => {
        expect(healthStatusColor('good')).toBe('#22c55e');
    });

    it('warning → amber', () => {
        expect(healthStatusColor('warning')).toBe('var(--amber)');
    });

    it('degraded → red hex', () => {
        expect(healthStatusColor('degraded')).toBe('#ef4444');
    });

    it('unknown → text-dim', () => {
        expect(healthStatusColor('critical')).toBe('var(--text-dim)');
    });
});

// ── healthStatusLabel ─────────────────────────────────────────────────────────

describe('healthStatusLabel', () => {
    it('good → "All Systems Healthy"', () => {
        expect(healthStatusLabel('good')).toBe('All Systems Healthy');
    });

    it('warning → "Attention Required"', () => {
        expect(healthStatusLabel('warning')).toBe('Attention Required');
    });

    it('degraded → "Service Degraded"', () => {
        expect(healthStatusLabel('degraded')).toBe('Service Degraded');
    });

    it('unknown → "Unknown"', () => {
        expect(healthStatusLabel('outage')).toBe('Unknown');
    });
});

// ── formatConsoleMetric ───────────────────────────────────────────────────────

describe('formatConsoleMetric', () => {
    it('0 → "0"', () => {
        expect(formatConsoleMetric(0)).toBe('0');
    });

    it('999 → "999"', () => {
        expect(formatConsoleMetric(999)).toBe('999');
    });

    it('1 000 → "1.0K"', () => {
        expect(formatConsoleMetric(1_000)).toBe('1.0K');
    });

    it('1 500 → "1.5K"', () => {
        expect(formatConsoleMetric(1_500)).toBe('1.5K');
    });

    it('999 999 → "1000.0K"', () => {
        expect(formatConsoleMetric(999_999)).toBe('1000.0K');
    });

    it('1 000 000 → "1.0M"', () => {
        expect(formatConsoleMetric(1_000_000)).toBe('1.0M');
    });

    it('2 500 000 → "2.5M"', () => {
        expect(formatConsoleMetric(2_500_000)).toBe('2.5M');
    });
});

// ── consoleCardAccent ─────────────────────────────────────────────────────────

describe('consoleCardAccent', () => {
    it('keys → cyan', () => {
        expect(consoleCardAccent('keys')).toBe('var(--cyan)');
    });

    it('usage → amber', () => {
        expect(consoleCardAccent('usage')).toBe('var(--amber)');
    });

    it('team → purple', () => {
        expect(consoleCardAccent('team')).toBe('#a78bfa');
    });

    it('incidents → red', () => {
        expect(consoleCardAccent('incidents')).toBe('#ef4444');
    });

    it('partner → green', () => {
        expect(consoleCardAccent('partner')).toBe('#22c55e');
    });

    it('unknown section → text-dim', () => {
        expect(consoleCardAccent('unknown')).toBe('var(--text-dim)');
    });

    it('notifications → amber', () => {
        expect(consoleCardAccent('notifications')).toBe('var(--amber)');
    });
});
