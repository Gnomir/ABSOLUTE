/**
 * Preferences Settings API Tests
 * 
 * Tests for app/api/settings/preferences/route.ts
 * Covers: GET (retrieve preferences), PUT (update preferences)
 */

import { GET, PUT } from '@/app/api/settings/preferences/route';
import { clearTestCookies, createAuthRequest, createUnauthRequest, getResponseJson } from '@/tests/unit/test-utils';

describe('Preferences Settings API', () => {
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

    describe('GET /api/settings/preferences', () => {
        it('should return default preferences when none are set', async () => {
            const request = createAuthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.success).toBe(true);
            expect(json.data).toEqual({
                theme: 'system',
                language: 'en',
                emailNotifications: true,
                jobCompletionAlerts: true,
                securityAlerts: true,
                billingNotifications: true,
                timezone: 'UTC',
                dateFormat: 'YYYY-MM-DD',
            });
        });

        it('should return 401 when not authenticated', async () => {
            const request = createUnauthRequest();
            const response = await GET(request as any);

            expect(response.status).toBe(401);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toBe('Authentication required');
        });

        it('should isolate preferences per user', async () => {
            // Set preferences for user-1
            let callCount = 0;
            global.fetch = jest.fn().mockImplementation(async () => {
                callCount++;
                return {
                    ok: true,
                    status: 200,
                    json: jest.fn().mockResolvedValue({
                        user_id: callCount % 2 === 1 ? 'user-1' : 'user-2',
                        email: 'test@example.com',
                        role: 'user',
                    }),
                };
            });

            const user1Request = createAuthRequest({
                token: 'token-user-1',
                body: { theme: 'dark' },
                method: 'PUT',
            });
            await PUT(user1Request as any);

            // Get preferences for user-2 (should be defaults)
            const user2Request = createAuthRequest({ token: 'token-user-2' });
            const response = await GET(user2Request as any);

            const json = await getResponseJson(response);
            expect(json.data.theme).toBe('system'); // Default, not 'dark'
        });
    });

    describe('PUT /api/settings/preferences', () => {
        it('should update theme preference to dark', async () => {
            const request = createAuthRequest({
                body: { theme: 'dark' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.success).toBe(true);
            expect(json.data.theme).toBe('dark');
            expect(json.message).toBe('Preferences updated successfully');
        });

        it('should update language preference to uk', async () => {
            const request = createAuthRequest({
                body: { language: 'uk' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.data.language).toBe('uk');
        });

        it('should perform partial update preserving other fields', async () => {
            // Set initial preferences
            await PUT(createAuthRequest({
                body: { theme: 'dark', language: 'uk', timezone: 'Europe/Kyiv' },
                method: 'PUT',
            }) as any);

            // Partial update - only change timezone
            const partialUpdate = createAuthRequest({
                body: { timezone: 'America/New_York' },
                method: 'PUT',
            });

            const response = await PUT(partialUpdate as any);

            const json = await getResponseJson(response);
            expect(json.data.theme).toBe('dark'); // Preserved
            expect(json.data.language).toBe('uk'); // Preserved
            expect(json.data.timezone).toBe('America/New_York'); // Updated
        });

        it('should return 401 when not authenticated', async () => {
            const request = createUnauthRequest({
                body: { theme: 'dark' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(401);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
        });

        it('should return 400 when updating with invalid theme', async () => {
            const request = createAuthRequest({
                body: { theme: 'invalid-theme' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(400);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toContain('Invalid theme');
        });

        it('should return 400 when updating with invalid language', async () => {
            const request = createAuthRequest({
                body: { language: 'fr' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(400);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toContain('Invalid language');
        });

        it('should return 400 when updating with invalid date format', async () => {
            const request = createAuthRequest({
                body: { dateFormat: 'DD-MM-YYYY' },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(400);
            const json = await getResponseJson(response);
            expect(json.success).toBe(false);
            expect(json.error).toContain('Invalid date format');
        });

        it('should allow all valid theme values', async () => {
            const themes = ['system', 'light', 'dark'];

            for (const theme of themes) {
                const request = createAuthRequest({
                    body: { theme },
                    method: 'PUT',
                });

                const response = await PUT(request as any);
                expect(response.status).toBe(200);
            }
        });

        it('should allow all valid language values', async () => {
            const languages = ['en', 'uk', 'ru'];

            for (const language of languages) {
                const request = createAuthRequest({
                    body: { language },
                    method: 'PUT',
                });

                const response = await PUT(request as any);
                expect(response.status).toBe(200);
            }
        });

        it('should allow all valid date format values', async () => {
            const formats = ['MM/DD/YYYY', 'DD/MM/YYYY', 'YYYY-MM-DD'];

            for (const dateFormat of formats) {
                const request = createAuthRequest({
                    body: { dateFormat },
                    method: 'PUT',
                });

                const response = await PUT(request as any);
                expect(response.status).toBe(200);
            }
        });

        it('should update boolean notification preferences', async () => {
            const request = createAuthRequest({
                body: {
                    emailNotifications: false,
                    jobCompletionAlerts: false,
                },
                method: 'PUT',
            });

            const response = await PUT(request as any);

            expect(response.status).toBe(200);
            const json = await getResponseJson(response);
            expect(json.data.emailNotifications).toBe(false);
            expect(json.data.jobCompletionAlerts).toBe(false);
        });

        it('should handle multiple sequential updates', async () => {
            // Update 1: theme
            await PUT(createAuthRequest({
                body: { theme: 'dark' },
                method: 'PUT',
            }) as any);

            // Update 2: language
            await PUT(createAuthRequest({
                body: { language: 'uk' },
                method: 'PUT',
            }) as any);

            // Update 3: notifications
            await PUT(createAuthRequest({
                body: { emailNotifications: false },
                method: 'PUT',
            }) as any);

            // Verify all updates persisted
            const getRequest = createAuthRequest();
            const response = await GET(getRequest as any);

            const json = await getResponseJson(response);
            expect(json.data.theme).toBe('dark');
            expect(json.data.language).toBe('uk');
            expect(json.data.emailNotifications).toBe(false);
        });
    });
});
