/**
 * Profile Settings API Tests
 * 
 * Tests for app/api/settings/profile/route.ts
 * Covers: GET (retrieve profile), PUT (update profile)
 */

import { GET, PUT } from '@/app/api/settings/profile/route';
import { clearTestCookies, createAuthRequest, createUnauthRequest, getResponseJson, mockBackendFetch } from '@/tests/unit/test-utils';

describe('Profile Settings API', () => {
    beforeEach(async () => {
        jest.clearAllMocks();
        await clearTestCookies();

        // Default: mock successful authentication
        global.fetch = jest.fn().mockResolvedValue({
            ok: true,
            status: 200,
            json: jest.fn().mockResolvedValue({
                user_id: 'test-user-123',
                email: 'test@example.com',
                role: 'user',
            }),
        });
    });

    describe('GET /api/settings/profile', () => {
        it('should return user profile when authenticated', async () => {
            const mockProfile = {
                user_id: 'user-123',
                email: 'test@example.com',
                full_name: 'Test User',
                phone: '+1234567890',
                company: 'Test Company',
                created_at: '2024-01-01T00:00:00Z',
                updated_at: '2024-01-01T00:00:00Z',
            };

            mockBackendFetch({
                ok: true,
                status: 200,
                data: mockProfile,
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.success).toBe(true);
            expect(json.data).toEqual(mockProfile);
            expect(json.timestamp).toBeDefined();
        });

        it('should return 401 when not authenticated', async () => {
            const request = createUnauthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(401);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Authentication required');
        });

        it('should return 500 when backend fetch fails', async () => {
            // Mock auth to succeed, then backend to fail
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                if (callCount === 1) {
                    // First call: auth verification - succeed
                    return {
                        ok: true,
                        status: 200,
                        json: jest.fn().mockResolvedValue({
                            user_id: 'test-user-123',
                            email: 'test@example.com',
                            role: 'user',
                        }),
                    };
                } else {
                    // Second call: backend - fail
                    throw new Error('Backend unavailable');
                }
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(500);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Internal server error');
        });

        it('should return error when backend returns 404', async () => {
            // Mock auth to succeed, then backend to return 404
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                if (callCount === 1) {
                    // First call: auth verification - succeed
                    return {
                        ok: true,
                        status: 200,
                        json: jest.fn().mockResolvedValue({
                            user_id: 'test-user-123',
                            email: 'test@example.com',
                            role: 'user',
                        }),
                    };
                } else {
                    // Second call: backend - return 404
                    return {
                        ok: false,
                        status: 404,
                        json: jest.fn().mockResolvedValue({ detail: 'User not found' }),
                    };
                }
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(404);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('User not found');
        });

        it('should handle missing optional fields gracefully', async () => {
            const mockProfile = {
                user_id: 'user-123',
                email: 'test@example.com',
            };

            mockBackendFetch({
                ok: true,
                status: 200,
                data: mockProfile,
            });

            const request = createAuthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.data.full_name).toBe('');
            expect(json.data.phone).toBe('');
            expect(json.data.company).toBe('');
        });
    });

    describe('PUT /api/settings/profile', () => {
        it('should update profile with valid data', async () => {
            const updatedProfile = {
                user_id: 'user-123',
                email: 'test@example.com',
                full_name: 'Updated Name',
                phone: '+0987654321',
                company: 'Updated Company',
            };

            mockBackendFetch({
                ok: true,
                status: 200,
                data: updatedProfile,
            });

            const request = createAuthRequest({
                body: {
                    full_name: 'Updated Name',
                    phone: '+0987654321',
                    company: 'Updated Company',
                },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.success).toBe(true);
            expect(json.data).toEqual(updatedProfile);
            expect(json.message).toBe('Profile updated successfully');
        });

        it('should return 401 when not authenticated', async () => {
            const request = createUnauthRequest({
                body: { full_name: 'Test' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(401);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Authentication required');
        });

        it('should return 400 when no fields are provided', async () => {
            const request = createAuthRequest({
                body: {},
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(400);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('At least one field must be provided');
        });

        it('should return 400 when all fields are empty strings', async () => {
            const request = createAuthRequest({
                body: {
                    full_name: '',
                    phone: '',
                    company: '',
                },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(400);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('At least one field must be provided');
        });

        it('should update only full_name when only full_name is provided', async () => {
            mockBackendFetch({
                ok: true,
                status: 200,
                data: {
                    user_id: 'user-123',
                    email: 'test@example.com',
                    full_name: 'Only Name',
                    phone: '',
                    company: '',
                },
            });

            const request = createAuthRequest({
                body: { full_name: 'Only Name' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            expect(fetch).toHaveBeenCalledWith(
                expect.any(String),
                expect.objectContaining({
                    body: JSON.stringify({
                        full_name: 'Only Name',
                        phone: undefined,
                        company: undefined,
                    }),
                })
            );
        });

        it('should return 500 when backend update fails', async () => {
            // Mock auth to succeed, then backend to fail
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                if (callCount === 1) {
                    return {
                        ok: true,
                        status: 200,
                        json: jest.fn().mockResolvedValue({
                            user_id: 'test-user-123',
                            email: 'test@example.com',
                            role: 'user',
                        }),
                    };
                } else {
                    throw new Error('Backend error');
                }
            });

            const request = createAuthRequest({
                body: { full_name: 'Test' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(500);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Internal server error');
        });

        it('should handle backend validation errors', async () => {
            // Mock auth to succeed, then backend to return 400
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                if (callCount === 1) {
                    return {
                        ok: true,
                        status: 200,
                        json: jest.fn().mockResolvedValue({
                            user_id: 'test-user-123',
                            email: 'test@example.com',
                            role: 'user',
                        }),
                    };
                } else {
                    return {
                        ok: false,
                        status: 400,
                        json: jest.fn().mockResolvedValue({ detail: 'Invalid phone number format' }),
                    };
                }
            });

            const request = createAuthRequest({
                body: { phone: 'invalid-phone' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(400);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Invalid phone number format');
        });

        it('should preserve authorization header when forwarding to backend', async () => {
            mockBackendFetch({
                ok: true,
                status: 200,
                data: { user_id: 'user-123', email: 'test@example.com' },
            });

            const request = createAuthRequest({
                body: { full_name: 'Test' },
                method: 'PUT',
            });

            await PUT(request as any);

            expect(fetch).toHaveBeenCalledWith(
                expect.any(String),
                expect.objectContaining({
                    headers: expect.objectContaining({
                        Authorization: 'Bearer test-jwt-token-12345',
                    }),
                })
            );
        });
    });
});
