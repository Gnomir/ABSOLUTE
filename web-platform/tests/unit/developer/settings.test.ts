/**
 * Tests for pure helper functions in developer/page.tsx — Settings tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function engineLabel(engine: string): string {
    if (engine === 'auto')             return 'Auto (Recommended)';
    if (engine === 'rust_native')      return 'Rust Native O(1)';
    if (engine === 'wasm_log_scalar')  return 'WASM Log-Scalar';
    return engine;
}

function defaultEngineColor(engine: string): string {
    if (engine === 'auto')             return 'var(--cyan)';
    if (engine === 'rust_native')      return 'var(--amber)';
    if (engine === 'wasm_log_scalar')  return 'var(--text-dim)';
    return 'var(--text-dim)';
}

function timezoneOffset(tz: string): string {
    const offsets: Record<string, string> = {
        'UTC':                 'UTC+0',
        'Europe/Kyiv':         'UTC+3',
        'Europe/Berlin':       'UTC+2',
        'Europe/London':       'UTC+1',
        'America/New_York':    'UTC−5',
        'America/Chicago':     'UTC−6',
        'America/Los_Angeles': 'UTC−8',
        'Asia/Tokyo':          'UTC+9',
        'Asia/Singapore':      'UTC+8',
        'Australia/Sydney':    'UTC+11',
    };
    return offsets[tz] ?? tz;
}

function validateSettingsEmail(email: string): boolean {
    if (email === '') return true;
    if (email.length < 5) return false;
    const at = email.indexOf('@');
    if (at <= 0) return false;
    const domain = email.slice(at + 1);
    return domain.includes('.');
}

// ── engineLabel ───────────────────────────────────────────────────────────────

describe('engineLabel', () => {
    it('auto → "Auto (Recommended)"', () => {
        expect(engineLabel('auto')).toBe('Auto (Recommended)');
    });

    it('rust_native → "Rust Native O(1)"', () => {
        expect(engineLabel('rust_native')).toBe('Rust Native O(1)');
    });

    it('wasm_log_scalar → "WASM Log-Scalar"', () => {
        expect(engineLabel('wasm_log_scalar')).toBe('WASM Log-Scalar');
    });

    it('unknown engine returns input', () => {
        expect(engineLabel('turbo_engine')).toBe('turbo_engine');
    });

    it('empty string returns empty string', () => {
        expect(engineLabel('')).toBe('');
    });
});

// ── defaultEngineColor ────────────────────────────────────────────────────────

describe('defaultEngineColor', () => {
    it('auto → cyan', () => {
        expect(defaultEngineColor('auto')).toBe('var(--cyan)');
    });

    it('rust_native → amber', () => {
        expect(defaultEngineColor('rust_native')).toBe('var(--amber)');
    });

    it('wasm_log_scalar → text-dim', () => {
        expect(defaultEngineColor('wasm_log_scalar')).toBe('var(--text-dim)');
    });

    it('unknown → text-dim', () => {
        expect(defaultEngineColor('unknown')).toBe('var(--text-dim)');
    });
});

// ── timezoneOffset ────────────────────────────────────────────────────────────

describe('timezoneOffset', () => {
    it('UTC → "UTC+0"', () => {
        expect(timezoneOffset('UTC')).toBe('UTC+0');
    });

    it('Europe/Kyiv → "UTC+3"', () => {
        expect(timezoneOffset('Europe/Kyiv')).toBe('UTC+3');
    });

    it('America/New_York → "UTC−5"', () => {
        expect(timezoneOffset('America/New_York')).toBe('UTC−5');
    });

    it('Asia/Tokyo → "UTC+9"', () => {
        expect(timezoneOffset('Asia/Tokyo')).toBe('UTC+9');
    });

    it('unknown timezone returns input', () => {
        expect(timezoneOffset('Mars/Olympus')).toBe('Mars/Olympus');
    });
});

// ── validateSettingsEmail ─────────────────────────────────────────────────────

describe('validateSettingsEmail', () => {
    it('empty string → true (use account email)', () => {
        expect(validateSettingsEmail('')).toBe(true);
    });

    it('valid email → true', () => {
        expect(validateSettingsEmail('alerts@company.com')).toBe(true);
    });

    it('valid subdomain email → true', () => {
        expect(validateSettingsEmail('ops@mail.bigcorp.io')).toBe(true);
    });

    it('missing @ → false', () => {
        expect(validateSettingsEmail('alertscompany.com')).toBe(false);
    });

    it('missing domain dot → false (localhost rejected)', () => {
        expect(validateSettingsEmail('user@localhost')).toBe(false);
    });

    it('too short → false', () => {
        expect(validateSettingsEmail('a@b')).toBe(false);
    });

    it('@ at start → false', () => {
        expect(validateSettingsEmail('@domain.com')).toBe(false);
    });

    it('valid corporate email → true', () => {
        expect(validateSettingsEmail('dev-alerts@big-corp.eu')).toBe(true);
    });
});
