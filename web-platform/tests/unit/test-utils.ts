/**
 * Test Utilities for API Route Testing
 * Supports both header-based and cookie-based authentication
 */

import { cookies } from 'next/headers';

/**
 * Set cookies in the global cookie store for testing
 */
export async function setTestCookies(cookiesData: Record<string, string>): Promise<void> {
    const cookieStore = await cookies();
    const mockStore = cookieStore as unknown as Record<string, (...args: unknown[]) => void>;
    Object.entries(cookiesData).forEach(([name, value]) => {
        mockStore.__setCookie(name, value);
    });
}

/**
 * Clear all test cookies
 */
export async function clearTestCookies(): Promise<void> {
    const cookieStore = await cookies();
    const mockStore = cookieStore as unknown as Record<string, (...args: unknown[]) => void>;
    mockStore.__clear?.();
}

/**
 * Create a mock NextRequest object
 */
export function createMockRequest(options: {
    headers?: Record<string, string>;
    body?: unknown;
    method?: string;
}): {
    headers: Headers;
    method: string;
    json: () => Promise<unknown>;
    url: string;
} {
    const mockHeaders = new Headers();

    if (options.headers) {
        Object.entries(options.headers).forEach(([key, value]) => {
            mockHeaders.set(key, value);
        });
    }

    return {
        headers: mockHeaders,
        method: options.method || 'GET',
        json: async () => options.body,
        url: 'http://localhost:3000/api/test',
    };
}

/**
 * Create an authenticated request (header-based - synchronous)
 * This is the default and most common authentication method
 */
export function createAuthRequest(options: {
    token?: string;
    body?: unknown;
    method?: string;
    role?: string;
} = {}): {
    headers: Headers;
    method: string;
    json: () => Promise<unknown>;
    url: string;
} {
    const token = options.token || 'test-jwt-token-12345';
    const headers: Record<string, string> = {
        Authorization: `Bearer ${token}`,
    };

    return createMockRequest({
        headers,
        body: options.body,
        method: options.method,
    });
}

/**
 * Create an authenticated request with cookie-based authentication (async)
 * Use this when testing cookie-based auth flows
 */
export async function createAuthRequestWithCookies(options: {
    token?: string;
    body?: unknown;
    method?: string;
} = {}): Promise<{
    headers: Headers;
    method: string;
    json: () => Promise<unknown>;
    url: string;
}> {
    const token = options.token || 'test-jwt-token-12345';

    // Set token in cookies
    await setTestCookies({ access_token: token });

    // No Authorization header - auth comes from cookies
    return createMockRequest({
        headers: {},
        body: options.body,
        method: options.method,
    });
}

/**
 * Create an unauthenticated request
 */
export function createUnauthRequest(options: {
    body?: unknown;
    method?: string;
} = {}): {
    headers: Headers;
    method: string;
    json: () => Promise<unknown>;
    url: string;
} {
    return createMockRequest({
        body: options.body,
        method: options.method,
        headers: {},
    });
}

/**
 * Extract JSON from NextResponse
 */
export async function getResponseJson(response: {
    json?: () => Promise<unknown>;
    body?: unknown;
// eslint-disable-next-line @typescript-eslint/no-explicit-any
}): Promise<any> {
    if (response.json) {
        return await response.json();
    }
    return response.body;
}

/**
 * Mock fetch for backend API calls
 */
export function mockBackendFetch(response: {
    ok?: boolean;
    status?: number;
    data?: unknown;
}): jest.Mock {
    const mockFetch = jest.fn().mockResolvedValue({
        ok: response.ok !== false,
        status: response.status || 200,
        json: jest.fn().mockResolvedValue(response.data || {}),
    });

    global.fetch = mockFetch;
    return mockFetch;
}

/**
 * Clear all mocks
 */
export function clearAllMocks(): void {
    jest.clearAllMocks();
}

/**
 * Setup default authentication mock for API route tests
 * This mocks the fetch call that route handlers make to verify auth
 */
export function mockAuth(role: 'user' | 'admin' = 'user'): void {
    const userData = {
        user_id: 'test-user-123',
        email: role === 'admin' ? 'admin@example.com' : 'test@example.com',
        role,
    };

    global.fetch = jest.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: jest.fn().mockResolvedValue(userData),
    });
}

/**
 * Setup fetch mock for backend API responses
 * Use this to override the default auth mock for specific backend calls
 */
export function mockBackendApiResponse(response: {
    ok?: boolean;
    status?: number;
    data?: unknown;
}): jest.Mock {
    const mockFetch = jest.fn().mockResolvedValue({
        ok: response.ok !== false,
        status: response.status || 200,
        json: jest.fn().mockResolvedValue(response.data || {}),
    });

    global.fetch = mockFetch;
    return mockFetch;
}
