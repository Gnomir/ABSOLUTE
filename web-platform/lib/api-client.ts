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
                    const { access_token, refresh_token: newRefreshToken } = refreshResponse.data;
                    if (access_token) localStorage.setItem('auth_token', access_token);
                    if (newRefreshToken) localStorage.setItem('refresh_token', newRefreshToken);
                    originalRequest.headers.Authorization = `Bearer ${access_token}`;
                }

                originalRequest.baseURL = '';
                return apiClient(originalRequest);
            } catch (refreshError) {
                // A 429 here means the refresh call itself was rate-limited —
                // NOT that the session is invalid. Wiping tokens and forcing
                // a login redirect on a transient rate limit logs out users
                // who did nothing wrong. Let the caller retry later instead.
                const refreshStatus = (refreshError as { response?: { status?: number } })
                    ?.response?.status;
                if (refreshStatus === 429) {
                    return Promise.reject(error);
                }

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

        // 403 handling — don't redirect for license errors
        if (error.response?.status === 403) {
            if (
                errData?.error === 'Invalid or expired license' ||
                errData?.error === 'License key required'
            ) {
                return Promise.reject(error);
            }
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

export default apiClient;
