import {
    AqoeError,
    AuthenticationError,
    RateLimitError,
    QuotaExceededError,
    AqoeConnectionError,
} from './errors.js';

const DEFAULT_BASE_URL = 'https://api.realityforge.io';
const DEFAULT_TIMEOUT_MS = 30_000;
const SDK_VERSION = '1.0.0';

export type FetchFn = (url: string, init?: RequestInit) => Promise<Response>;

export class HttpTransport {
    readonly baseUrl: string;
    readonly timeoutMs: number;
    private readonly _apiKey: string | null;
    private readonly _fetch: FetchFn;

    constructor(opts: {
        apiKey?: string | null;
        baseUrl?: string;
        timeoutMs?: number;
        fetch?: FetchFn;
    } = {}) {
        this._apiKey  = opts.apiKey  ?? null;
        this.baseUrl  = (opts.baseUrl ?? DEFAULT_BASE_URL).replace(/\/$/, '');
        this.timeoutMs = opts.timeoutMs ?? DEFAULT_TIMEOUT_MS;
        this._fetch   = opts.fetch ?? (globalThis.fetch as FetchFn);
    }

    private _headers(): Record<string, string> {
        const h: Record<string, string> = {
            'Content-Type': 'application/json',
            'Accept':       'application/json',
            'User-Agent':   `aqoe-sdk-ts/${SDK_VERSION}`,
        };
        if (this._apiKey) {
            if (this._apiKey.startsWith('aqoe_')) {
                h['Authorization'] = `Bearer ${this._apiKey}`;
            } else {
                h['X-License-Key'] = this._apiKey;
            }
        }
        return h;
    }

    async post(path: string, body: unknown): Promise<Record<string, unknown>> {
        return this._request('POST', `/api/v1${path}`, body);
    }

    async get(path: string, params?: Record<string, string>): Promise<Record<string, unknown>> {
        let url = `/api/v1${path}`;
        if (params && Object.keys(params).length > 0) {
            url += '?' + new URLSearchParams(params).toString();
        }
        return this._request('GET', url);
    }

    async delete(path: string): Promise<Record<string, unknown>> {
        return this._request('DELETE', `/api/v1${path}`);
    }

    async getDirect(path: string): Promise<Record<string, unknown>> {
        return this._request('GET', path);
    }

    private async _request(
        method: string,
        path: string,
        body?: unknown,
    ): Promise<Record<string, unknown>> {
        const url = `${this.baseUrl}${path}`;
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), this.timeoutMs);

        let resp: Response;
        try {
            resp = await this._fetch(url, {
                method,
                headers: this._headers(),
                body: body !== undefined ? JSON.stringify(body) : undefined,
                signal: controller.signal,
            });
        } catch (err: unknown) {
            clearTimeout(timer);
            const msg = err instanceof Error ? err.message : String(err);
            throw new AqoeConnectionError(
                `Cannot connect to AQOE API (${this.baseUrl}): ${msg}`,
            );
        }
        clearTimeout(timer);

        const text = await resp.text();
        let data: Record<string, unknown> = {};
        try {
            data = JSON.parse(text) as Record<string, unknown>;
        } catch {
            if (!resp.ok) {
                throw new AqoeError(`Non-JSON error response (HTTP ${resp.status}): ${text}`, resp.status);
            }
        }

        if (resp.ok) return data;

        const detail = (data.detail ?? data.message ?? text) as string;

        if (resp.status === 401) {
            throw new AuthenticationError(
                `Invalid API key. Get yours at https://app.realityforge.io/developer\n${detail}`,
            );
        }
        if (resp.status === 429) {
            const retryAfter = parseInt(resp.headers.get('Retry-After') ?? '60', 10);
            throw new RateLimitError(detail, retryAfter);
        }
        if (resp.status === 402) {
            throw new QuotaExceededError(
                `Credit balance exhausted. Top up at https://app.realityforge.io/billing\n${detail}`,
            );
        }
        throw new AqoeError(detail, resp.status);
    }
}
