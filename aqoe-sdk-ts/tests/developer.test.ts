import { DeveloperKeysModule } from '../src/developer.js';
import { HttpTransport } from '../src/http.js';

function makeTransport(responseBody: unknown, status = 200): HttpTransport {
    const fetch = jest.fn().mockResolvedValue({
        ok: status >= 200 && status < 300,
        status,
        headers: { get: () => null },
        text: async () => JSON.stringify(responseBody),
    });
    return new HttpTransport({ apiKey: 'aqoe_test', fetch });
}

describe('DeveloperKeysModule — createKey', () => {
    it('returns CreatedKey on success', async () => {
        const key = { key_id: 'k1', key_prefix: 'aqoe_t_', full_key: 'aqoe_t_abc', name: 'test', environment: 'test', tier: 'free', is_active: true, rate_limit_per_min: 60, daily_call_limit: 100, calls_today: 0, calls_total: 0, last_used_at: null, expires_at: null, created_at: '2026-01-01', webhook_url: null };
        const mod = new DeveloperKeysModule(makeTransport(key));
        const result = await mod.createKey('test');
        expect(result.key_id).toBe('k1');
        expect(result.full_key).toBe('aqoe_t_abc');
    });

    it('uses free tier and test env by default', async () => {
        let captured: unknown;
        const fetch = jest.fn().mockImplementation((_url: string, init: RequestInit) => {
            captured = JSON.parse(init.body as string);
            return Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, text: async () => '{}' });
        });
        const transport = new HttpTransport({ apiKey: 'k', fetch });
        const mod = new DeveloperKeysModule(transport);
        await mod.createKey('my-key');
        expect(captured).toMatchObject({ name: 'my-key', tier: 'free', environment: 'test' });
    });

    it('throws on invalid tier', async () => {
        const mod = new DeveloperKeysModule(makeTransport({}));
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        await expect(mod.createKey('x', { tier: 'gold' as any })).rejects.toThrow(/tier must be one of/);
    });

    it('throws on invalid environment', async () => {
        const mod = new DeveloperKeysModule(makeTransport({}));
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        await expect(mod.createKey('x', { environment: 'staging' as any })).rejects.toThrow(/environment must be one of/);
    });
});

describe('DeveloperKeysModule — listKeys', () => {
    it('returns array when server returns plain array', async () => {
        const keys = [{ key_id: 'k1' }, { key_id: 'k2' }];
        const mod = new DeveloperKeysModule(makeTransport(keys));
        const result = await mod.listKeys();
        expect(result).toHaveLength(2);
        expect(result[0].key_id).toBe('k1');
    });

    it('returns array when server wraps in {keys: [...]}', async () => {
        const mod = new DeveloperKeysModule(makeTransport({ keys: [{ key_id: 'k3' }] }));
        const result = await mod.listKeys();
        expect(result).toHaveLength(1);
    });

    it('returns empty array when no keys field', async () => {
        const mod = new DeveloperKeysModule(makeTransport({ message: 'no keys' }));
        const result = await mod.listKeys();
        expect(result).toEqual([]);
    });
});

describe('DeveloperKeysModule — revokeKey', () => {
    it('calls DELETE endpoint', async () => {
        const fetch = jest.fn().mockResolvedValue({
            ok: true, status: 200,
            headers: { get: () => null },
            text: async () => '{}',
        });
        const transport = new HttpTransport({ apiKey: 'k', fetch });
        const mod = new DeveloperKeysModule(transport);
        await mod.revokeKey('key-123');
        const [url] = fetch.mock.calls[0] as [string, RequestInit];
        expect(url).toContain('/developer/keys/key-123');
        expect(fetch.mock.calls[0][1].method).toBe('DELETE');
    });
});

describe('DeveloperKeysModule — keyUsage', () => {
    it('returns usage data', async () => {
        const usage = { key_id: 'k1', calls_today: 5, calls_total: 100, tier: 'free', key_prefix: 'pf', daily_call_limit: 1000, calls_today_pct: 0.5, rate_limit_per_min: 60, last_used_at: null, tier_limits: { rpm: 60, daily: 1000, price_mo: 0 } };
        const mod = new DeveloperKeysModule(makeTransport(usage));
        const result = await mod.keyUsage('k1');
        expect(result.calls_today).toBe(5);
        expect(result.calls_total).toBe(100);
    });
});

describe('DeveloperKeysModule — tiers', () => {
    it('returns tiers array from {tiers: [...]}', async () => {
        const mod = new DeveloperKeysModule(makeTransport({ tiers: [{ tier: 'free', rate_limit_rpm: 60, daily_call_limit: 100, price_usd_mo: 0 }] }));
        const result = await mod.tiers();
        expect(result).toHaveLength(1);
        expect(result[0].tier).toBe('free');
    });

    it('returns empty array when no tiers field', async () => {
        const mod = new DeveloperKeysModule(makeTransport({}));
        const result = await mod.tiers();
        expect(result).toEqual([]);
    });
});

describe('DeveloperKeysModule — webhooks', () => {
    it('webhookStats returns counts', async () => {
        const mod = new DeveloperKeysModule(makeTransport({ pending: 1, delivered: 10, failed: 2, total: 13 }));
        const result = await mod.webhookStats();
        expect(result.total).toBe(13);
        expect(result.pending).toBe(1);
    });

    it('webhookEvents returns events array', async () => {
        const mod = new DeveloperKeysModule(makeTransport({ events: [{ id: 'e1' }, { id: 'e2' }] }));
        const result = await mod.webhookEvents(10);
        expect(result.events).toHaveLength(2);
    });

    it('webhookEvents sends limit param', async () => {
        const fetch = jest.fn().mockResolvedValue({
            ok: true, status: 200,
            headers: { get: () => null },
            text: async () => JSON.stringify({ events: [] }),
        });
        const transport = new HttpTransport({ apiKey: 'k', fetch });
        const mod = new DeveloperKeysModule(transport);
        await mod.webhookEvents(25);
        const [url] = fetch.mock.calls[0] as [string];
        expect(url).toContain('limit=25');
    });
});
