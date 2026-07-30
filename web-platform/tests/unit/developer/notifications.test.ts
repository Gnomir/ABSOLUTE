/**
 * Tests for pure helper functions in developer/page.tsx — Notifications tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function triggerTypeLabel(type: string): string {
    const labels: Record<string, string> = {
        usage_pct:   'Usage %',
        error_rate:  'Error Rate',
        daily_limit: 'Daily Limit',
        calls_spike: 'Calls Spike',
    };
    return labels[type] ?? type;
}

function thresholdDisplay(type: string, value: number): string {
    if (type === 'calls_spike') return `+${value} calls`;
    return `${value}%`;
}

function notificationSeverity(type: string): 'info' | 'warning' | 'critical' {
    if (type === 'calls_spike') return 'info';
    if (type === 'error_rate')  return 'critical';
    return 'warning';
}

function validateDestination(channel: string, dest: string): boolean {
    if (!dest) return false;
    if (channel === 'email') return dest.includes('@') && dest.split('@')[1]?.includes('.');
    if (channel === 'webhook') return dest.startsWith('http://') || dest.startsWith('https://');
    return false;
}

// ── triggerTypeLabel ──────────────────────────────────────────────────────────

describe('triggerTypeLabel', () => {
    it('usage_pct → "Usage %"', () => {
        expect(triggerTypeLabel('usage_pct')).toBe('Usage %');
    });

    it('error_rate → "Error Rate"', () => {
        expect(triggerTypeLabel('error_rate')).toBe('Error Rate');
    });

    it('daily_limit → "Daily Limit"', () => {
        expect(triggerTypeLabel('daily_limit')).toBe('Daily Limit');
    });

    it('calls_spike → "Calls Spike"', () => {
        expect(triggerTypeLabel('calls_spike')).toBe('Calls Spike');
    });

    it('unknown type returns the type itself', () => {
        expect(triggerTypeLabel('custom_trigger')).toBe('custom_trigger');
    });
});

// ── thresholdDisplay ──────────────────────────────────────────────────────────

describe('thresholdDisplay', () => {
    it('usage_pct 80 → "80%"', () => {
        expect(thresholdDisplay('usage_pct', 80)).toBe('80%');
    });

    it('error_rate 2 → "2%"', () => {
        expect(thresholdDisplay('error_rate', 2)).toBe('2%');
    });

    it('daily_limit 90 → "90%"', () => {
        expect(thresholdDisplay('daily_limit', 90)).toBe('90%');
    });

    it('calls_spike 500 → "+500 calls"', () => {
        expect(thresholdDisplay('calls_spike', 500)).toBe('+500 calls');
    });

    it('calls_spike 1 → "+1 calls"', () => {
        expect(thresholdDisplay('calls_spike', 1)).toBe('+1 calls');
    });

    it('usage_pct 100 → "100%"', () => {
        expect(thresholdDisplay('usage_pct', 100)).toBe('100%');
    });
});

// ── notificationSeverity ──────────────────────────────────────────────────────

describe('notificationSeverity', () => {
    it('usage_pct → "warning"', () => {
        expect(notificationSeverity('usage_pct')).toBe('warning');
    });

    it('error_rate → "critical"', () => {
        expect(notificationSeverity('error_rate')).toBe('critical');
    });

    it('daily_limit → "warning"', () => {
        expect(notificationSeverity('daily_limit')).toBe('warning');
    });

    it('calls_spike → "info"', () => {
        expect(notificationSeverity('calls_spike')).toBe('info');
    });

    it('result is always one of info/warning/critical', () => {
        const valid = ['info', 'warning', 'critical'];
        ['usage_pct', 'error_rate', 'daily_limit', 'calls_spike'].forEach(t => {
            expect(valid).toContain(notificationSeverity(t));
        });
    });
});

// ── validateDestination ───────────────────────────────────────────────────────

describe('validateDestination', () => {
    it('valid email returns true', () => {
        expect(validateDestination('email', 'dev@example.com')).toBe(true);
    });

    it('email without @ returns false', () => {
        expect(validateDestination('email', 'notanemail')).toBe(false);
    });

    it('email without domain dot returns false', () => {
        expect(validateDestination('email', 'user@nodot')).toBe(false);
    });

    it('empty destination returns false', () => {
        expect(validateDestination('email', '')).toBe(false);
        expect(validateDestination('webhook', '')).toBe(false);
    });

    it('https webhook URL returns true', () => {
        expect(validateDestination('webhook', 'https://example.com/hook')).toBe(true);
    });

    it('http webhook URL returns true', () => {
        expect(validateDestination('webhook', 'http://localhost:3000/hook')).toBe(true);
    });

    it('ftp URL for webhook returns false', () => {
        expect(validateDestination('webhook', 'ftp://example.com/hook')).toBe(false);
    });

    it('unknown channel returns false', () => {
        expect(validateDestination('sms', '+380501234567')).toBe(false);
    });
});
