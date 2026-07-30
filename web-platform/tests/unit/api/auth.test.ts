/**
 * Authentication Middleware Tests
 * 
 * Tests for lib/api/auth.ts
 * Covers: verifyAuth, requireAuth, requireAdmin
 */

import { requireAdmin, requireAuth, verifyAuth } from '@/lib/api/auth';
import { clearTestCookies, createAuthRequest, createUnauthRequest, getResponseJson, mockBackendFetch } from '@/tests/unit/test-utils';

// Import the mocked cookies to set up test cookies

describe('Authentication Middleware', () => {
    beforeEach(async () => {
        jest.clearAllMocks();
        // Clear the cookie store before each test
        await clearTestCookies();
    });

    describe('verifyAuth', () => {
        it('should return user data when valid token is provided in Authorization header', async () => {
            const mockUserData = {
                user_id: 'user-123',
                email: 'test@example.com',
                role: 'user',
            };

            mockBackendFetch({
                ok: true,
                status: 200,
                data: mockUserData,
            });

            const request = createAuthRequest({ token: 'valid-token' });
            const result = await verifyAuth(request as any);

            expect(result).toEqual({
                user_id: 'user-123',
                email: 'test@example.com',
                role: 'user',
            });

            expect(fetch).toHaveBeenCalledWith(
                expect.stringContaining('/api/v1/auth/me'),
                expect.objectContaining({
                    method: 'GET',
                    headers: expect.objectContaining({
                        Authorization: 'Bearer valid-token',
                    }),
                })
            );
        });

        it('should return null when no token is provided', async () => {
            const request = createUnauthRequest();
            const result = await verifyAuth(request as any);

            expect(result).toBeNull();
            expect(fetch).not.toHaveBeenCalled();
        });

        it('should return null when backend returns 401', async () => {
            mockBackendFetch({
                ok: false,
                status: 401,
                data: { detail: 'Invalid token' },
            });

            const request = createAuthRequest({ token: 'invalid-token' });
            const result = await verifyAuth(request as any);

            expect(result).toBeNull();
        });

        it('should return null when backend returns 403', async () => {
            mockBackendFetch({
                ok: false,
                status: 403,
                data: { detail: 'Forbidden' },
            });

            const request = createAuthRequest({ token: 'expired-token' });
            const result = await verifyAuth(request as any);

            expect(result).toBeNull();
        });

        it('should return null when fetch throws an error', async () => {
            global.fetch = jest.fn().mockRejectedValue(new Error('Network error'));

            const request = createAuthRequest({ token: 'valid-token' });
            const result = await verifyAuth(request as any);

            expect(result).toBeNull();
        });

        it('should use API_INTERNAL_URL environment variable when set', async () => {
            const originalEnv = process.env.API_INTERNAL_URL;
            process.env.API_INTERNAL_URL = 'http://custom-backend:9000';

            mockBackendFetch({
                ok: true,
                status: 200,
                data: { user_id: '1', email: 'test@test.com', role: 'user' },
            });

            const request = createAuthRequest();
            await verifyAuth(request as any);

            expect(fetch).toHaveBeenCalledWith(
                'http://custom-backend:9000/api/v1/auth/me',
                expect.any(Object)
            );

            process.env.API_INTERNAL_URL = originalEnv;
        });

        it('should default to http://api:8000 when API_INTERNAL_URL is not set', async () => {
            const originalEnv = process.env.API_INTERNAL_URL;
            delete process.env.API_INTERNAL_URL;

            mockBackendFetch({
                ok: true,
                status: 200,
                data: { user_id: '1', email: 'test@test.com', role: 'user' },
            });

            const request = createAuthRequest();
            await verifyAuth(request as any);

            expect(fetch).toHaveBeenCalledWith(
                'http://api:8000/api/v1/auth/me',
                expect.any(Object)
            );

            process.env.API_INTERNAL_URL = originalEnv;
        });
    });

    describe('requireAuth', () => {
        it('should return user when authenticated', async () => {
            mockBackendFetch({
                ok: true,
                status: 200,
                data: { user_id: 'user-123', email: 'test@example.com', role: 'user' },
            });

            const request = createAuthRequest();
            const result = await requireAuth(request as any);

            expect(result.user).toEqual({
                user_id: 'user-123',
                email: 'test@example.com',
                role: 'user',
            });
            expect(result.response).toBeUndefined();
        });

        it('should return 401 response when not authenticated', async () => {
            const request = createUnauthRequest();
            const result = await requireAuth(request as any);

            expect(result.user).toBeNull();
            expect(result.response).toBeDefined();
            expect(result.response?.status).toBe(401);

            const json = await getResponseJson(result.response!);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Authentication required');
        });
    });

    describe('requireAdmin', () => {
        it('should return user when user has admin role', async () => {
            mockBackendFetch({
                ok: true,
                status: 200,
                data: { user_id: 'admin-123', email: 'admin@example.com', role: 'admin' },
            });

            const request = createAuthRequest();
            const result = await requireAdmin(request as any);

            expect(result.user).toEqual({
                user_id: 'admin-123',
                email: 'admin@example.com',
                role: 'admin',
            });
            expect(result.response).toBeUndefined();
        });

        it('should return 403 response when user is not admin', async () => {
            mockBackendFetch({
                ok: true,
                status: 200,
                data: { user_id: 'user-123', email: 'user@example.com', role: 'user' },
            });

            const request = createAuthRequest();
            const result = await requireAdmin(request as any);

            expect(result.user).toBeDefined();
            expect(result.response).toBeDefined();
            expect(result.response?.status).toBe(403);

            const json = await getResponseJson(result.response!);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Admin access required');
        });

        it('should return 401 response when not authenticated', async () => {
            const request = createUnauthRequest();
            const result = await requireAdmin(request as any);

            expect(result.user).toBeNull();
            expect(result.response).toBeDefined();
            expect(result.response?.status).toBe(401);

            const json = await getResponseJson(result.response!);
            expect(json.error).toBe('Authentication required');
        });

        it('should return 403 when user role is null', async () => {
            mockBackendFetch({
                ok: true,
                status: 200,
                data: { user_id: 'user-123', email: 'user@example.com', role: null },
            });

            const request = createAuthRequest();
            const result = await requireAdmin(request as any);

            expect(result.response).toBeDefined();
            expect(result.response?.status).toBe(403);
        });
    });
});
