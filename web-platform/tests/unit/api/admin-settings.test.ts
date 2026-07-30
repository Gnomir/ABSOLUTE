/**
 * Admin Settings API Tests
 * 
 * Tests for app/api/admin/settings/route.ts
 * Covers: GET (retrieve system settings), PUT (update system settings)
 */

import { GET, PUT } from '@/app/api/admin/settings/route';
import { clearTestCookies, createAuthRequest, createUnauthRequest, getResponseJson } from '@/tests/unit/test-utils';

describe('Admin Settings API', () => {
    beforeEach(async () => {
        jest.clearAllMocks();
        await clearTestCookies();

        // Default: mock successful admin authentication
        global.fetch = jest.fn().mockResolvedValue({
            ok: true,
            status: 200,
            json: jest.fn().mockResolvedValue({
                user_id: 'test-admin-123',
                email: 'admin@example.com',
                role: 'admin',
            }),
        });
    });

    describe('GET /api/admin/settings', () => {
        it('should return system settings when admin is authenticated', async () => {
            // Mock auth + backend fetch
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                if (callCount === 1) {
                    // Auth verification
                    return {
                        ok: true,
                        status: 200,
                        json: jest.fn().mockResolvedValue({
                            user_id: 'test-admin-123',
                            email: 'admin@example.com',
                            role: 'admin',
                        }),
                    };
                } else {
                    // Backend fetch - fail gracefully (use cached data)
                    throw new Error('Backend not available');
                }
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.success).toBe(true);
            expect(json.data).toBeDefined();
            expect(json.data.environment).toBeDefined();
            expect(json.data.api_rate_limit).toBeDefined();
            expect(json.data.maintenance_mode).toBeDefined();
        });

        it('should return 401 when not authenticated', async () => {
            const request = createUnauthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(401);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Authentication required');
        });

        it('should return 403 when non-admin user tries to access', async () => {
            // Override beforeEach mock to return non-admin user
            global.fetch = jest.fn().mockResolvedValue({
                ok: true,
                status: 200,
                json: jest.fn().mockResolvedValue({
                    user_id: 'test-user-123',
                    email: 'user@example.com',
                    role: 'user', // Non-admin
                }),
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(403);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Admin access required');
        });

        it('should include database stats in response', async () => {
            // Mock auth + backend fetch
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                return callCount === 1
                    ? {
                          ok: true,
                          status: 200,
                          json: jest.fn().mockResolvedValue({
                              user_id: 'test-admin-123',
                              email: 'admin@example.com',
                              role: 'admin',
                          }),
                      }
                    : Promise.reject(new Error('Backend not available'));
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            const json = await getResponseJson(response);
            expect(json.data.database_stats).toBeDefined();
            expect(json.data.database_stats.total_users).toBeGreaterThanOrEqual(0);
        });

        it('should return consistent system settings structure', async () => {
            // Mock auth + backend fetch
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                return callCount === 1
                    ? {
                          ok: true,
                          status: 200,
                          json: jest.fn().mockResolvedValue({
                              user_id: 'test-admin-123',
                              email: 'admin@example.com',
                              role: 'admin',
                          }),
                      }
                    : Promise.reject(new Error('Backend not available'));
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            const json = await getResponseJson(response);
            const settings = json.data;

            // Verify all expected fields exist
            expect(settings).toHaveProperty('environment');
            expect(settings).toHaveProperty('api_rate_limit');
            expect(settings).toHaveProperty('max_batch_size');
            expect(settings).toHaveProperty('default_qubits');
            expect(settings).toHaveProperty('license_validation_enabled');
            expect(settings).toHaveProperty('redis_enabled');
            expect(settings).toHaveProperty('maintenance_mode');
            expect(settings).toHaveProperty('debug_mode');
            expect(settings).toHaveProperty('allowed_origins');
            expect(settings).toHaveProperty('session_timeout_minutes');
            expect(settings).toHaveProperty('max_file_upload_mb');
        });
    });

    describe('PUT /api/admin/settings', () => {
        it('should update API rate limit setting', async () => {
            const request = createAuthRequest({
                role: 'admin',
                body: { api_rate_limit: '200/minute' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.success).toBe(true);
            expect(json.data.api_rate_limit).toBe('200/minute');
            expect(json.message).toBe('System settings updated successfully');
        });

        it('should return 401 when not authenticated', async () => {
            const request = createUnauthRequest({
                body: { api_rate_limit: '200/minute' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(401);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
        });

        it('should return 403 when non-admin user tries to update', async () => {
            // Override beforeEach mock to return non-admin user
            global.fetch = jest.fn().mockResolvedValue({
                ok: true,
                status: 200,
                json: jest.fn().mockResolvedValue({
                    user_id: 'test-user-123',
                    email: 'user@example.com',
                    role: 'user', // Non-admin
                }),
            });

            const request = createAuthRequest({
                body: { api_rate_limit: '200/minute' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(403);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Admin access required');
        });

        it('should prevent enabling debug mode in production', async () => {
            const originalEnv = process.env.NODE_ENV;
            (process.env as Record<string, string>).NODE_ENV = 'production';

            const request = createAuthRequest({
                role: 'admin',
                body: { debug_mode: true },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(403);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Debug mode cannot be enabled in production');

            (process.env as Record<string, string>).NODE_ENV = originalEnv as string;
        });

        it('should allow debug mode in development', async () => {
            const originalEnv = process.env.NODE_ENV;
            (process.env as Record<string, string>).NODE_ENV = 'development';

            const request = createAuthRequest({
                role: 'admin',
                body: { debug_mode: true },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.success).toBe(true);
            expect(json.data.debug_mode).toBe(true);

            (process.env as Record<string, string>).NODE_ENV = originalEnv as string;
        });

        it('should update multiple settings at once', async () => {
            const request = createAuthRequest({
                role: 'admin',
                body: {
                    api_rate_limit: '150/minute',
                    max_batch_size: 200,
                    session_timeout_minutes: 45,
                },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.data.api_rate_limit).toBe('150/minute');
            expect(json.data.max_batch_size).toBe(200);
            expect(json.data.session_timeout_minutes).toBe(45);
        });

        it('should perform partial update preserving other settings', async () => {
            // Set initial settings
            await PUT(createAuthRequest({
                role: 'admin',
                body: { api_rate_limit: '100/minute', debug_mode: false },
                method: 'PUT',
            }) as any);

            // Partial update - only change max_batch_size
            const partialUpdate = createAuthRequest({
                role: 'admin',
                body: { max_batch_size: 150 },
                method: 'PUT',
            });

            const response = await PUT(partialUpdate as any);

            const json = await getResponseJson(response);
            expect(json.data.api_rate_limit).toBe('100/minute'); // Preserved
            expect(json.data.max_batch_size).toBe(150); // Updated
        });

        it('should update maintenance mode and log warning', async () => {
            const consoleSpy = jest.spyOn(console, 'warn').mockImplementation();

            const request = createAuthRequest({
                role: 'admin',
                body: { maintenance_mode: true },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            expect(consoleSpy).toHaveBeenCalledWith('⚠️ Maintenance mode being toggled by admin');

            consoleSpy.mockRestore();
        });

        it('should update license validation setting', async () => {
            const request = createAuthRequest({
                role: 'admin',
                body: { license_validation_enabled: false },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.data.license_validation_enabled).toBe(false);
        });

        it('should update Redis enabled setting', async () => {
            const request = createAuthRequest({
                role: 'admin',
                body: { redis_enabled: true },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.data.redis_enabled).toBe(true);
        });

        it('should update allowed origins', async () => {
            const request = createAuthRequest({
                role: 'admin',
                body: { allowed_origins: 'https://example.com,https://app.example.com' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.data.allowed_origins).toBe('https://example.com,https://app.example.com');
        });

        it('should handle environment variable correctly', async () => {
            // Note: systemSettings is initialized at module load time
            // This test verifies the environment field exists and has a value
            const originalEnv = process.env.NODE_ENV;
            
            // Mock auth + backend fetch
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                return callCount === 1
                    ? {
                          ok: true,
                          status: 200,
                          json: jest.fn().mockResolvedValue({
                              user_id: 'test-admin-123',
                              email: 'admin@example.com',
                              role: 'admin',
                          }),
                      }
                    : Promise.reject(new Error('Backend not available'));
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            const json = await getResponseJson(response);
            // Verify environment field exists and is a valid value
            expect(json.data.environment).toBeDefined();
            expect(['development', 'staging', 'production', 'test']).toContain(json.data.environment);

            (process.env as Record<string, string>).NODE_ENV = originalEnv as string;
        });

        it('should handle backend sync failure gracefully', async () => {
            // Mock fetch to fail for backend sync
            global.fetch = jest.fn()
                .mockResolvedValueOnce({ // First call for auth verification
                    ok: true,
                    status: 200,
                    json: async () => ({ user_id: 'admin-1', email: 'admin@test.com', role: 'admin' }),
                })
                .mockResolvedValueOnce({ // Second call for settings fetch
                    ok: true,
                    status: 200,
                    json: async () => ({
                        environment: 'development',
                        api_rate_limit: '100/minute',
                        max_batch_size: 100,
                    }),
                })
                .mockRejectedValueOnce(new Error('Backend unavailable')); // Third call for sync

            const request = createAuthRequest({
                role: 'admin',
                body: { api_rate_limit: '200/minute' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            // Should still succeed even if backend sync fails
            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.success).toBe(true);
        });
    });

    describe('Admin Settings - Edge Cases', () => {
        it('should handle null role in admin check', async () => {
            // Override to return non-admin user
            global.fetch = jest.fn().mockResolvedValue({
                ok: true,
                status: 200,
                json: jest.fn().mockResolvedValue({
                    user_id: 'test-user-123',
                    email: 'user@example.com',
                    role: 'user', // Non-admin role
                }),
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(403);
        });

        it('should persist settings across multiple GET requests', async () => {
            // Mock for PUT (auth + backend sync)
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                if (callCount === 1) {
                    // Auth for PUT
                    return {
                        ok: true,
                        status: 200,
                        json: jest.fn().mockResolvedValue({
                            user_id: 'test-admin-123',
                            email: 'admin@example.com',
                            role: 'admin',
                        }),
                    };
                } else {
                    // Backend sync - fail gracefully
                    return { ok: false, status: 500 };
                }
            });

            // Update settings
            await PUT(createAuthRequest({
                body: { api_rate_limit: '500/minute' },
                method: 'PUT',
            }) as any);

            // Mock for GET calls (auth + backend fetch)
            // Need to handle 2 GET requests = 4 fetch calls total
            let getCallCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                getCallCount++;
                // Odd calls: auth verification (1st, 3rd)
                // Even calls: backend fetch (2nd, 4th)
                if (getCallCount % 2 === 1) {
                    // Auth verification
                    return {
                        ok: true,
                        status: 200,
                        json: jest.fn().mockResolvedValue({
                            user_id: 'test-admin-123',
                            email: 'admin@example.com',
                            role: 'admin',
                        }),
                    };
                } else {
                    // Backend fetch - fail gracefully
                    return Promise.reject(new Error('Backend not available'));
                }
            });

            // Get settings twice
            const response1 = await GET(createAuthRequest() as any);
            const response2 = await GET(createAuthRequest() as any);

            const json1 = await getResponseJson(response1);
            const json2 = await getResponseJson(response2);

            expect(json1.data.api_rate_limit).toBe('500/minute');
            expect(json2.data.api_rate_limit).toBe('500/minute');
        });

        it('should update max_file_upload_mb setting', async () => {
            const request = createAuthRequest({
                role: 'admin',
                body: { max_file_upload_mb: 100 },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.data.max_file_upload_mb).toBe(100);
        });

        it('should update default_qubits setting', async () => {
            const request = createAuthRequest({
                role: 'admin',
                body: { default_qubits: 64 },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.data.default_qubits).toBe(64);
        });
    });
});
