/**
 * Jest Setup File
 * 
 * Provides global test utilities and mocks for Next.js API route testing
 */

// Global cookie store for tests - cleared before each test
const globalCookieStore = new Map<string, { name: string; value: string }>();

// Mock Next.js server APIs
jest.mock('next/server', () => ({
    NextResponse: {
        json: (body: unknown, init?: ResponseInit) => {
            return {
                status: init?.status || 200,
                headers: new Headers(init?.headers),
                json: async () => body,
                body,
            };
        },
        redirect: (url: string, status?: number) => {
            return {
                status: status || 302,
                headers: new Headers({ Location: url }),
            };
        },
    },
    NextRequest: jest.fn(),
}));

// Mock cookies API - returns a Promise that resolves to the cookie store
jest.mock('next/headers', () => ({
    cookies: jest.fn(async () => ({
        get: jest.fn((name: string) => {
            const cookie = globalCookieStore.get(name);
            return cookie ? { name: cookie.name, value: cookie.value } : undefined;
        }),
        set: jest.fn((name: string, value: string) => {
            globalCookieStore.set(name, { name, value });
        }),
        delete: jest.fn((name: string) => globalCookieStore.delete(name)),
        // Helper to set cookies for tests
        __setCookie: (name: string, value: string) => {
            globalCookieStore.set(name, { name, value });
        },
        __clear: () => globalCookieStore.clear(),
        // Make it iterable like the real cookie store
        getAll: jest.fn(() => Array.from(globalCookieStore.values())),
        hasOwnProperty: (name: string) => globalCookieStore.has(name),
    })),
}));

// Clear cookie store before each test
beforeEach(() => {
    globalCookieStore.clear();
});

// Global test utilities
// eslint-disable-next-line @typescript-eslint/no-explicit-any
(global as any).mockFetch = (response: { ok?: boolean; status?: number; data?: unknown }) => {
    return jest.fn().mockResolvedValue({
        ok: response.ok !== false,
        status: response.status || 200,
        json: jest.fn().mockResolvedValue(response.data || {}),
    });
};

// Suppress console during tests (optional - comment out to see logs)
// global.console = {
//   ...console,
//   log: jest.fn(),
//   warn: jest.fn(),
//   error: jest.fn(),
// };
