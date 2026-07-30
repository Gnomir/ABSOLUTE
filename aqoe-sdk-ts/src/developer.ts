import { HttpTransport } from './http.js';

export interface ApiKeyInfo {
    key_id: string;
    key_prefix: string;
    name: string;
    environment: 'live' | 'test';
    tier: string;
    is_active: boolean;
    rate_limit_per_min: number;
    daily_call_limit: number;
    calls_today: number;
    calls_total: number;
    last_used_at: string | null;
    expires_at: string | null;
    created_at: string;
    webhook_url: string | null;
}

export interface CreatedKey extends ApiKeyInfo {
    full_key: string;
}

export interface TierInfo {
    tier: string;
    rate_limit_rpm: number;
    daily_call_limit: number | 'unlimited';
    price_usd_mo: number | 'contact';
}

export interface KeyUsage {
    key_id: string;
    key_prefix: string;
    tier: string;
    calls_today: number;
    daily_call_limit: number;
    calls_today_pct: number | null;
    calls_total: number;
    rate_limit_per_min: number;
    last_used_at: string | null;
    tier_limits: { rpm: number; daily: number; price_mo: number };
}

export type KeyTier = 'free' | 'developer' | 'startup' | 'scale' | 'enterprise';
export type KeyEnv  = 'test' | 'live';

const VALID_TIERS = new Set<string>(['free', 'developer', 'startup', 'scale', 'enterprise']);
const VALID_ENVS  = new Set<string>(['test', 'live']);

export class DeveloperKeysModule {
    constructor(private readonly _http: HttpTransport) {}

    async createKey(
        name: string,
        opts: { tier?: KeyTier; environment?: KeyEnv } = {},
    ): Promise<CreatedKey> {
        const tier = opts.tier ?? 'free';
        const environment = opts.environment ?? 'test';

        if (!VALID_TIERS.has(tier)) {
            throw new Error(`tier must be one of: ${[...VALID_TIERS].join(', ')}`);
        }
        if (!VALID_ENVS.has(environment)) {
            throw new Error(`environment must be one of: ${[...VALID_ENVS].join(', ')}`);
        }

        const data = await this._http.post('/developer/keys', { name, tier, environment });
        return data as unknown as CreatedKey;
    }

    async listKeys(): Promise<ApiKeyInfo[]> {
        const data = await this._http.get('/developer/keys');
        if (Array.isArray(data)) return data as unknown as ApiKeyInfo[];
        const wrapped = data as Record<string, unknown>;
        if (Array.isArray(wrapped.keys)) return wrapped.keys as unknown as ApiKeyInfo[];
        return [];
    }

    async revokeKey(keyId: string): Promise<void> {
        await this._http.delete(`/developer/keys/${keyId}`);
    }

    async keyUsage(keyId: string): Promise<KeyUsage> {
        const data = await this._http.get(`/developer/keys/${keyId}/usage`);
        return data as unknown as KeyUsage;
    }

    async tiers(): Promise<TierInfo[]> {
        const data = await this._http.get('/developer/tiers');
        const d = data as Record<string, unknown>;
        if (Array.isArray(d.tiers)) return d.tiers as unknown as TierInfo[];
        return [];
    }

    async webhookStats(): Promise<{ pending: number; delivered: number; failed: number; total: number }> {
        const data = await this._http.get('/developer/webhooks/stats');
        return data as unknown as { pending: number; delivered: number; failed: number; total: number };
    }

    async webhookEvents(limit = 50): Promise<{ events: unknown[] }> {
        const data = await this._http.get('/developer/webhooks/events', { limit: String(limit) });
        return data as unknown as { events: unknown[] };
    }
}
