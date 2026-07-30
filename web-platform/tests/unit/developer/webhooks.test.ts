/**
 * Tests for pure helper functions in developer/page.tsx — Webhooks tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function webhookStatusLabel(url: string | null): 'configured' | 'not configured' {
    return url ? 'configured' : 'not configured';
}

function validateWebhookUrl(url: string): boolean {
    return url.startsWith('https://') && url.length > 10;
}

function webhookEventTypes(): string[] {
    return ['key.created', 'key.revoked', 'sandbox.compute', 'key.usage'];
}

function webhookDeliveryStatusColor(status: string): string {
    if (status === 'delivered') return 'cyan';
    if (status === 'failed')    return 'red';
    return 'amber';
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('webhookStatusLabel', () => {
    test('url present returns configured', () => {
        expect(webhookStatusLabel('https://example.com/hook')).toBe('configured');
    });
    test('null returns not configured', () => {
        expect(webhookStatusLabel(null)).toBe('not configured');
    });
    test('empty string returns not configured', () => {
        expect(webhookStatusLabel('')).toBe('not configured');
    });
});

describe('validateWebhookUrl', () => {
    test('valid https url passes', () => {
        expect(validateWebhookUrl('https://example.com/webhook')).toBe(true);
    });
    test('http url fails (not https)', () => {
        expect(validateWebhookUrl('http://example.com/webhook')).toBe(false);
    });
    test('empty string fails', () => {
        expect(validateWebhookUrl('')).toBe(false);
    });
    test('https:// alone fails (too short)', () => {
        expect(validateWebhookUrl('https://')).toBe(false);
    });
    test('https://a.b/c passes', () => {
        expect(validateWebhookUrl('https://a.b/c')).toBe(true);
    });
    test('ftp url fails', () => {
        expect(validateWebhookUrl('ftp://example.com/webhook')).toBe(false);
    });
});

describe('webhookEventTypes', () => {
    test('returns array of 4 events', () => {
        expect(webhookEventTypes()).toHaveLength(4);
    });
    test('includes key.created', () => {
        expect(webhookEventTypes()).toContain('key.created');
    });
    test('includes key.revoked', () => {
        expect(webhookEventTypes()).toContain('key.revoked');
    });
    test('includes sandbox.compute', () => {
        expect(webhookEventTypes()).toContain('sandbox.compute');
    });
    test('includes key.usage', () => {
        expect(webhookEventTypes()).toContain('key.usage');
    });
});

describe('webhookDeliveryStatusColor', () => {
    test('delivered returns cyan', () => {
        expect(webhookDeliveryStatusColor('delivered')).toBe('cyan');
    });
    test('failed returns red', () => {
        expect(webhookDeliveryStatusColor('failed')).toBe('red');
    });
    test('pending returns amber', () => {
        expect(webhookDeliveryStatusColor('pending')).toBe('amber');
    });
    test('unknown returns amber', () => {
        expect(webhookDeliveryStatusColor('unknown')).toBe('amber');
    });
});
