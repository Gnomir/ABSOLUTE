/**
 * Tests for pure helper functions in developer/page.tsx — QuickStart tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function quickstartLangLabel(lang: string): string {
    if (lang === 'python') return 'Python';
    if (lang === 'js')     return 'JavaScript';
    if (lang === 'curl')   return 'curl';
    return lang;
}

function quickstartInstallCmd(lang: string): string {
    if (lang === 'python') return 'pip install aqoe';
    if (lang === 'js')     return 'npm install aqoe-sdk';
    return '';
}

function isLiveKey(key: string): boolean {
    return key.startsWith('aqoe_live_');
}

function quickstartStepCount(): number {
    return 3;
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('quickstartLangLabel', () => {
    test('python returns Python', () => {
        expect(quickstartLangLabel('python')).toBe('Python');
    });
    test('js returns JavaScript', () => {
        expect(quickstartLangLabel('js')).toBe('JavaScript');
    });
    test('curl returns curl', () => {
        expect(quickstartLangLabel('curl')).toBe('curl');
    });
    test('unknown lang returns as-is', () => {
        expect(quickstartLangLabel('ruby')).toBe('ruby');
    });
    test('empty string returns empty string', () => {
        expect(quickstartLangLabel('')).toBe('');
    });
});

describe('quickstartInstallCmd', () => {
    test('python returns pip install aqoe', () => {
        expect(quickstartInstallCmd('python')).toBe('pip install aqoe');
    });
    test('js returns npm install aqoe-sdk', () => {
        expect(quickstartInstallCmd('js')).toBe('npm install aqoe-sdk');
    });
    test('curl returns empty string', () => {
        expect(quickstartInstallCmd('curl')).toBe('');
    });
    test('unknown lang returns empty string', () => {
        expect(quickstartInstallCmd('ruby')).toBe('');
    });
});

describe('isLiveKey', () => {
    test('aqoe_live_ prefix returns true', () => {
        expect(isLiveKey('aqoe_live_abc123')).toBe(true);
    });
    test('aqoe_test_ prefix returns false', () => {
        expect(isLiveKey('aqoe_test_abc123')).toBe(false);
    });
    test('empty string returns false', () => {
        expect(isLiveKey('')).toBe(false);
    });
    test('arbitrary string returns false', () => {
        expect(isLiveKey('sk-openai-xyz')).toBe(false);
    });
    test('aqoe_live_ alone returns true', () => {
        expect(isLiveKey('aqoe_live_')).toBe(true);
    });
});

describe('quickstartStepCount', () => {
    test('returns 3 steps', () => {
        expect(quickstartStepCount()).toBe(3);
    });
});
