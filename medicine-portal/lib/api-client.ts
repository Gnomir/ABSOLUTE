import axios from 'axios';

let _csrfToken: string | null = null;
let _isRedirecting = false;

export function setCSRFToken(token: string): void {
    _csrfToken = token;
    localStorage.setItem('csrf_token', token);
}

const apiClient = axios.create({
    baseURL: '/api/v1',
    timeout: 10000,
    withCredentials: true, // send HttpOnly auth cookies automatically
    headers: {
        'Content-Type': 'application/json',
    },
});

apiClient.interceptors.request.use(
    (config) => {
        // Bearer token from localStorage (set by legacy clients or desktop flow)
        const token = localStorage.getItem('auth_token');
        if (token && config.url && !config.url.includes('/auth/')) {
            config.headers.Authorization = `Bearer ${token}`;
        }

        const licenseKey = localStorage.getItem('license_key');
        if (licenseKey) {
            config.headers['X-License-Key'] = licenseKey;
        }

        const csrf = _csrfToken || localStorage.getItem('csrf_token');
        if (csrf) {
            config.headers['X-CSRF-Token'] = csrf;
        }

        config.headers['X-Requested-With'] = 'XMLHttpRequest';

        return config;
    },
    (error) => Promise.reject(error)
);

apiClient.interceptors.response.use(
    (response) => response,
    async (error) => {
        const originalRequest = error.config;
        const errData = error.response?.data;

        // 401 handling
        if (error.response?.status === 401 && !originalRequest._retry) {
            originalRequest._retry = true;

            // License key missing is NOT an auth failure — let the page handle it
            if (errData?.error === 'License key required') {
                return Promise.reject(error);
            }

            // Try to refresh the session
            try {
                const refreshToken = localStorage.getItem('refresh_token');
                if (!refreshToken) {
                    // No local refresh token — try cookie-based refresh
                    await apiClient.post('auth/refresh', {});
                } else {
                    const refreshResponse = await apiClient.post('auth/refresh', {
                        refresh_token: refreshToken,
                    });
                    const { access_token, refresh_token: newRefreshToken, csrf_token } = refreshResponse.data;
                    if (access_token) localStorage.setItem('auth_token', access_token);
                    if (newRefreshToken) localStorage.setItem('refresh_token', newRefreshToken);
                    if (csrf_token) setCSRFToken(csrf_token);
                    originalRequest.headers.Authorization = `Bearer ${access_token}`;
                }

                // 2026-08-11: this used to blank originalRequest.baseURL before
                // retrying — since originalRequest.url is the relative path this
                // client always uses ('/preferences', '/auth/refresh', ...), that
                // turned the retry into a request against the Next.js origin
                // directly (e.g. http://host/preferences instead of .../api/v1/
                // preferences), a guaranteed 404 on every silent-refresh retry.
                // Caught live while testing the CSRF-retry path below, which
                // copied this exact line from here and immediately reproduced a
                // 404 in the browser network log — this 401 path had the same
                // bug, just harder to notice because a 404 here still lands in
                // the same catch block as a real refresh failure.
                return apiClient(originalRequest);
            } catch {
                localStorage.removeItem('auth_token');
                localStorage.removeItem('refresh_token');

                if (!_isRedirecting) {
                    _isRedirecting = true;
                    const authPaths = ['/login', '/register', '/2fa'];
                    const isAuthPage = authPaths.some(p =>
                        window.location.pathname.startsWith(p)
                    );
                    if (!isAuthPage) {
                        window.location.href = '/login';
                        return new Promise(() => { });
                    }
                    return new Promise(() => { });
                }
                return new Promise(() => { });
            }
        }

        // CSRF-nonce staleness (2026-08-11): api/middleware/csrf_protection.py's
        // Redis nonce TTL is 3600s (1h) — comment there says "matches session
        // lifetime" but the actual access-token cookie lives 86400s (24h), and
        // this client only ever calls setCSRFToken() once, at login
        // (app/(auth)/login/page.tsx). Past the 1h mark, every PUT/POST/PATCH/
        // DELETE in the app starts failing with 403 "Invalid CSRF token." even
        // though the session itself is still fully valid — with no recovery
        // short of a manual logout/login. POST /auth/refresh already mints and
        // returns a fresh csrf_token (api/routes/auth.py:372); it was just
        // never read here. Mirrors the 401 handler's retry-once pattern.
        if (
            error.response?.status === 403 &&
            errData?.error === 'CSRF validation failed' &&
            !originalRequest._csrfRetry
        ) {
            originalRequest._csrfRetry = true;
            try {
                const refreshToken = localStorage.getItem('refresh_token');
                const refreshResponse = await apiClient.post(
                    'auth/refresh',
                    refreshToken ? { refresh_token: refreshToken } : {}
                );
                const { access_token, refresh_token: newRefreshToken, csrf_token } = refreshResponse.data;
                if (access_token) localStorage.setItem('auth_token', access_token);
                if (newRefreshToken) localStorage.setItem('refresh_token', newRefreshToken);
                if (csrf_token) setCSRFToken(csrf_token);
                originalRequest.headers['X-CSRF-Token'] = csrf_token || localStorage.getItem('csrf_token');
                return apiClient(originalRequest);
            } catch {
                return Promise.reject(error);
            }
        }

        // 403 handling — only hard-redirect for the license_checker
        // middleware's own block (`{"error": ...}` shape, e.g. "Invalid or
        // expired license"). Route/domain-level 403s (qubit-limit exceeded,
        // free-tier cap, etc.) use FastAPI's standard `{"detail": ...}`
        // shape and are already handled inline by the calling page's own
        // catch block (reads error.response.data.detail) — redirecting
        // those away is wrong and (until access-denied existed) 404'd.
        if (error.response?.status === 403 && errData?.error && !errData?.detail) {
            const url = error.config?.url || '';
            if (!url.includes('auth/')) {
                if (!_isRedirecting) {
                    _isRedirecting = true;
                    window.location.href = '/access-denied';
                    return new Promise(() => { });
                }
                return new Promise(() => { });
            }
        }

        return Promise.reject(error);
    }
);

// FastAPI's `detail` field is a *string* on manually raised HTTPExceptions,
// but Pydantic's own request-validation errors (422) put an ARRAY of
// {type, loc, msg, input, ctx} objects there instead. Every page in this app
// used to cast `detail` straight to `string` and hand it to setState/JSX —
// crashes React with "Objects are not valid as a React child" the moment a
// validation error (not a manual 400/404/etc.) comes back. Normalize both
// shapes here once instead of re-implementing (and re-breaking) this per page.
export function extractApiError(err: unknown, fallback: string): string {
    const e = err as { response?: { data?: { detail?: unknown } }; message?: string; code?: string };
    const detail = e?.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
        const joined = detail
            .map((d) => (d && typeof d === 'object' && 'msg' in d ? String((d as { msg: unknown }).msg) : String(d)))
            .join('; ');
        if (joined) return joined;
    } else if (detail && typeof detail === 'object' && 'msg' in detail) {
        return String((detail as { msg: unknown }).msg);
    }
    // K-435 (30.09.2026, site-wide adversarial-input audit): a client-side
    // timeout (apiClient's 10s axios default, api-client.ts:13) or network
    // failure never reaches error.response at all -- e.message is then
    // axios's own raw English string ("timeout of 10000ms exceeded",
    // "Network Error"), which every one of this function's ~19 call sites
    // across the site would otherwise surface verbatim to a Ukrainian-
    // speaking user. Live-reproduced on /library: screening a real
    // 84588-compound library via the synchronous endpoint (no background
    // mode) exceeded the 10s client timeout and showed exactly this raw
    // string. Detected by absence of error.response (a real HTTP response,
    // even an error one, always has it) rather than by message-sniffing a
    // specific provider's wording, so this also covers e.g. Chrome's
    // "Network Error" and Firefox's differently-worded equivalent.
    if (!e?.response && e?.message) {
        const isTimeout = e.code === 'ECONNABORTED' || /timeout/i.test(e.message);
        return isTimeout
            ? 'Перевищено час очікування відповіді сервера — спробуйте ще раз.'
            : 'Немає з’єднання з сервером — перевірте мережу та спробуйте ще раз.';
    }
    return e?.message ?? fallback;
}

export default apiClient;
