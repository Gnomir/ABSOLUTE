import { AqoeClient } from '../src/client.js';
import {
    AuthenticationError,
    RateLimitError,
    QuotaExceededError,
    AqoeConnectionError,
    InvalidInputError,
} from '../src/errors.js';
import { AqoeResult } from '../src/result.js';

function mockFetch(status: number, body: unknown, headers: Record<string, string> = {}): jest.Mock {
    return jest.fn().mockResolvedValue({
        ok: status >= 200 && status < 300,
        status,
        headers: { get: (h: string) => headers[h] ?? null },
        text: async () => JSON.stringify(body),
    });
}

function errorFetch(msg: string): jest.Mock {
    return jest.fn().mockRejectedValue(new Error(msg));
}

describe('AqoeClient — compute', () => {
    it('returns AqoeResult on success', async () => {
        const fetch = mockFetch(200, { probability: 0.9, engine: 'rust', computation_ms: 1 });
        const client = new AqoeClient({ apiKey: 'aqoe_test', fetch });
        const result = await client.compute({ qubits: 4 });
        expect(result).toBeInstanceOf(AqoeResult);
        expect(result.probability).toBeCloseTo(0.9);
        expect(result.engine).toBe('rust');
    });

    it('sends correct path', async () => {
        const fetch = mockFetch(200, { probability: 0.5 });
        const client = new AqoeClient({ apiKey: 'aqoe_test', fetch });
        await client.compute({ qubits: 2, target: 0.8 });
        const [url, init] = (fetch as jest.Mock).mock.calls[0] as [string, RequestInit];
        expect(url).toContain('/api/v1/optimize');
        expect(JSON.parse(init.body as string)).toMatchObject({ qubits: 2, target: 0.8 });
    });

    it('uses Authorization: Bearer for aqoe_ key', async () => {
        const fetch = mockFetch(200, {});
        const client = new AqoeClient({ apiKey: 'aqoe_live_abc', fetch });
        await client.compute({ qubits: 1 });
        const [, init] = (fetch as jest.Mock).mock.calls[0] as [string, RequestInit];
        expect((init.headers as Record<string, string>)['Authorization']).toBe('Bearer aqoe_live_abc');
    });

    it('uses X-License-Key for non-aqoe_ key', async () => {
        const fetch = mockFetch(200, {});
        const client = new AqoeClient({ apiKey: 'ENTERPRISE-KEY-123', fetch });
        await client.compute({ qubits: 1 });
        const [, init] = (fetch as jest.Mock).mock.calls[0] as [string, RequestInit];
        expect((init.headers as Record<string, string>)['X-License-Key']).toBe('ENTERPRISE-KEY-123');
    });

    it('throws AuthenticationError on 401', async () => {
        const fetch = mockFetch(401, { detail: 'bad key' });
        const client = new AqoeClient({ apiKey: 'bad', fetch });
        await expect(client.compute({ qubits: 1 })).rejects.toBeInstanceOf(AuthenticationError);
    });

    it('throws RateLimitError on 429 with retryAfter', async () => {
        const fetch = mockFetch(429, { detail: 'rate limited' }, { 'Retry-After': '30' });
        const client = new AqoeClient({ apiKey: 'key', fetch });
        try {
            await client.compute({ qubits: 1 });
            fail('should throw');
        } catch (e) {
            expect(e).toBeInstanceOf(RateLimitError);
            expect((e as RateLimitError).retryAfter).toBe(30);
        }
    });

    it('throws QuotaExceededError on 402', async () => {
        const fetch = mockFetch(402, { detail: 'quota' });
        const client = new AqoeClient({ apiKey: 'key', fetch });
        await expect(client.compute({ qubits: 1 })).rejects.toBeInstanceOf(QuotaExceededError);
    });

    it('throws AqoeConnectionError on network failure', async () => {
        const fetch = errorFetch('connection refused');
        const client = new AqoeClient({ apiKey: 'key', fetch });
        await expect(client.compute({ qubits: 1 })).rejects.toBeInstanceOf(AqoeConnectionError);
    });
});

describe('AqoeClient — screen', () => {
    it('returns AqoeResult on success', async () => {
        const fetch = mockFetch(200, { hits: [], engine: 'wasm' });
        const client = new AqoeClient({ apiKey: 'key', fetch });
        const result = await client.screen(['CCO', 'CC(=O)O']);
        expect(result).toBeInstanceOf(AqoeResult);
        expect(result.endpoint).toBe('pharma/screen');
    });

    it('throws InvalidInputError for empty compounds', async () => {
        const client = new AqoeClient({ apiKey: 'key', fetch: jest.fn() });
        await expect(client.screen([])).rejects.toBeInstanceOf(InvalidInputError);
    });

    it('sends compounds in body', async () => {
        const fetch = mockFetch(200, {});
        const client = new AqoeClient({ apiKey: 'key', fetch });
        await client.screen(['CCO'], { target: 'ACE2', top: 10 });
        const body = JSON.parse((fetch as jest.Mock).mock.calls[0][1].body);
        expect(body.compounds).toEqual(['CCO']);
        expect(body.target_protein).toBe('ACE2');
        expect(body.top_hits).toBe(10);
    });
});

describe('AqoeClient — admet', () => {
    it('throws InvalidInputError for blank smiles', async () => {
        const client = new AqoeClient({ apiKey: 'key', fetch: jest.fn() });
        await expect(client.admet('   ')).rejects.toBeInstanceOf(InvalidInputError);
    });

    it('trims smiles before sending', async () => {
        const fetch = mockFetch(200, { logP: 1.2 });
        const client = new AqoeClient({ apiKey: 'key', fetch });
        await client.admet('  CCO  ');
        const body = JSON.parse((fetch as jest.Mock).mock.calls[0][1].body);
        expect(body.smiles).toBe('CCO');
    });
});

describe('AqoeClient — optimize', () => {
    it('routes to logistics by default', async () => {
        const fetch = mockFetch(200, {});
        const client = new AqoeClient({ apiKey: 'key', fetch });
        await client.optimize({ items: 5 });
        const [url] = (fetch as jest.Mock).mock.calls[0] as [string];
        expect(url).toContain('/logistics/route');
    });

    it('routes to energy module', async () => {
        const fetch = mockFetch(200, {});
        const client = new AqoeClient({ apiKey: 'key', fetch });
        await client.optimize({ grid: 100 }, { module: 'energy' });
        const [url] = (fetch as jest.Mock).mock.calls[0] as [string];
        expect(url).toContain('/energy/optimize');
    });
});

describe('AqoeClient — health / credits / benchmark', () => {
    it('health returns latencyMs ≥ 0', async () => {
        const fetch = mockFetch(200, { status: 'ok', engine: 'rust', version: '1.0.0' });
        const client = new AqoeClient({ apiKey: 'key', fetch });
        const h = await client.health();
        expect(h.status).toBe('ok');
        expect(h.latencyMs).toBeGreaterThanOrEqual(0);
    });

    it('credits passes through raw response', async () => {
        const fetch = mockFetch(200, { balance: 42 });
        const client = new AqoeClient({ apiKey: 'key', fetch });
        const c = await client.credits();
        expect(c).toMatchObject({ balance: 42 });
    });

    it('benchmark returns AqoeResult', async () => {
        const fetch = mockFetch(200, { probability: 1.0, engine: 'rust' });
        const client = new AqoeClient({ apiKey: 'key', fetch });
        const r = await client.benchmark();
        expect(r).toBeInstanceOf(AqoeResult);
    });
});
