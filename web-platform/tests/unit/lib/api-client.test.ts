/**
 * @jest-environment jsdom
 */
/**
 * apiClient response interceptor — 401 -> refresh -> logout path.
 *
 * Regression test for a real bug (found 2026-08-03): when the token-refresh
 * call itself gets rate-limited (429), the interceptor treated that
 * identically to "refresh definitively failed" — wiping auth_token/
 * refresh_token from localStorage and hard-redirecting to /login, with no
 * message shown. A 429 means "try again shortly," not "you are logged
 * out" — this must not destroy a valid session.
 */

type AdapterError = Error & {
    response?: { status: number; data: unknown; config: unknown; headers: Record<string, string> };
    config?: unknown;
    isAxiosError?: boolean;
};

function makeAxiosError(status: number, config: unknown): AdapterError {
    const err = new Error(`Request failed with status ${status}`) as AdapterError;
    err.response = { status, data: {}, config, headers: {} };
    err.config = config;
    err.isAxiosError = true;
    return err;
}

describe('apiClient interceptor — refresh failure handling', () => {
    beforeEach(() => {
        jest.resetModules();
        localStorage.clear();
        // jsdom's window.location is read-only-ish; reset the bits we assert on.
        window.history.pushState({}, '', '/dashboard');
    });

    it('does NOT clear tokens or redirect when the refresh call is rate-limited (429)', async () => {
        localStorage.setItem('auth_token', 'expired-token');
        localStorage.setItem('refresh_token', 'some-refresh-token');

        const { default: apiClient } = await import('../../../lib/api-client');

        apiClient.defaults.adapter = jest.fn(async (config: any) => {
            if (String(config.url).includes('auth/refresh')) {
                throw makeAxiosError(429, config);
            }
            throw makeAxiosError(401, config);
        }) as any;

        await expect(apiClient.get('/some/protected/endpoint')).rejects.toBeTruthy();

        expect(localStorage.getItem('auth_token')).toBe('expired-token');
        expect(localStorage.getItem('refresh_token')).toBe('some-refresh-token');
        expect(window.location.pathname).toBe('/dashboard');
    });

    it('DOES clear tokens and redirect when the refresh call genuinely fails (400)', async () => {
        localStorage.setItem('auth_token', 'expired-token');
        localStorage.setItem('refresh_token', 'bad-refresh-token');

        const { default: apiClient } = await import('../../../lib/api-client');

        apiClient.defaults.adapter = jest.fn(async (config: any) => {
            if (String(config.url).includes('auth/refresh')) {
                throw makeAxiosError(400, config);
            }
            throw makeAxiosError(401, config);
        }) as any;

        // The redirect branch resolves via an unsettled Promise (by design,
        // to halt further processing) — race it against a timeout so the
        // test doesn't hang, then assert the cleanup already happened.
        await Promise.race([
            apiClient.get('/some/protected/endpoint').catch(() => {}),
            new Promise((resolve) => setTimeout(resolve, 200)),
        ]);

        expect(localStorage.getItem('auth_token')).toBeNull();
        expect(localStorage.getItem('refresh_token')).toBeNull();
    });
});
