/**
 * User Preferences API Routes
 * GET/PUT /api/settings/preferences - User preferences management
 */

import { requireAuth } from '@/lib/api/auth';
import type { ApiResponse, UpdatePreferencesRequest, UserPreferences } from '@/lib/types/settings';
import { NextRequest, NextResponse } from 'next/server';

// In-memory storage (replace with database in production)
const preferencesStore = new Map<string, UserPreferences>();

export async function GET(request: NextRequest) {
    const authResult = await requireAuth(request);
    if (authResult.response) return authResult.response;

    try {
        const userId = authResult.user!.user_id;

        // Get from store or return defaults
        const preferences = preferencesStore.get(userId) || {
            theme: 'system',
            language: 'en',
            emailNotifications: true,
            jobCompletionAlerts: true,
            securityAlerts: true,
            billingNotifications: true,
            timezone: 'UTC',
            dateFormat: 'YYYY-MM-DD',
        };

        return NextResponse.json({
            success: true,
            data: preferences,
            timestamp: new Date().toISOString(),
        } as ApiResponse<UserPreferences>);
    } catch (error) {
        console.error('Preferences fetch error:', error);
        return NextResponse.json(
            {
                success: false,
                error: 'Internal server error',
                timestamp: new Date().toISOString(),
            } as ApiResponse<null>,
            { status: 500 }
        );
    }
}

export async function PUT(request: NextRequest) {
    const authResult = await requireAuth(request);
    if (authResult.response) return authResult.response;

    try {
        const userId = authResult.user!.user_id;
        const body = await request.json() as UpdatePreferencesRequest;

        // Validate theme if provided
        const validThemes = ['light', 'dark', 'system'];
        if (body.theme && !validThemes.includes(body.theme)) {
            return NextResponse.json(
                {
                    success: false,
                    error: `Invalid theme. Must be one of: ${validThemes.join(', ')}`,
                    timestamp: new Date().toISOString(),
                } as ApiResponse<null>,
                { status: 400 }
            );
        }

        // Validate language if provided
        const validLanguages = ['en', 'uk', 'ru'];
        if (body.language && !validLanguages.includes(body.language)) {
            return NextResponse.json(
                {
                    success: false,
                    error: `Invalid language. Must be one of: ${validLanguages.join(', ')}`,
                    timestamp: new Date().toISOString(),
                } as ApiResponse<null>,
                { status: 400 }
            );
        }

        // Validate date format if provided
        const validDateFormats = ['YYYY-MM-DD', 'MM/DD/YYYY', 'DD/MM/YYYY'];
        if (body.dateFormat && !validDateFormats.includes(body.dateFormat)) {
            return NextResponse.json(
                {
                    success: false,
                    error: `Invalid date format. Must be one of: ${validDateFormats.join(', ')}`,
                    timestamp: new Date().toISOString(),
                } as ApiResponse<null>,
                { status: 400 }
            );
        }

        // Get current preferences
        const currentPrefs = preferencesStore.get(userId) || {
            theme: 'system',
            language: 'en',
            emailNotifications: true,
            jobCompletionAlerts: true,
            securityAlerts: true,
            billingNotifications: true,
            timezone: 'UTC',
            dateFormat: 'YYYY-MM-DD',
        };

        // Update only provided fields
        const updatedPrefs: UserPreferences = {
            ...currentPrefs,
            ...(body.theme && { theme: body.theme }),
            ...(body.language && { language: body.language }),
            ...(body.emailNotifications !== undefined && { emailNotifications: body.emailNotifications }),
            ...(body.jobCompletionAlerts !== undefined && { jobCompletionAlerts: body.jobCompletionAlerts }),
            ...(body.securityAlerts !== undefined && { securityAlerts: body.securityAlerts }),
            ...(body.billingNotifications !== undefined && { billingNotifications: body.billingNotifications }),
            ...(body.timezone && { timezone: body.timezone }),
            ...(body.dateFormat && { dateFormat: body.dateFormat }),
        };

        // Save to store
        preferencesStore.set(userId, updatedPrefs);

        return NextResponse.json({
            success: true,
            data: updatedPrefs,
            message: 'Preferences updated successfully',
            timestamp: new Date().toISOString(),
        } as ApiResponse<UserPreferences>);
    } catch (error) {
        console.error('Preferences update error:', error);
        return NextResponse.json(
            {
                success: false,
                error: 'Internal server error',
                timestamp: new Date().toISOString(),
            } as ApiResponse<null>,
            { status: 500 }
        );
    }
}
