/**
 * User Settings API Routes
 * GET/PUT /api/settings/profile - User profile management
 */

import { requireAuth } from '@/lib/api/auth';
import type { ApiResponse, UpdateProfileRequest, UserProfile } from '@/lib/types/settings';
import { NextRequest, NextResponse } from 'next/server';

export async function GET(request: NextRequest) {
    const authResult = await requireAuth(request);
    if (authResult.response) return authResult.response;

    try {
        // Fetch profile from backend
        const backendUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
        const response = await fetch(`${backendUrl}/api/v1/auth/me`, {
            method: 'GET',
            headers: request.headers,
        });

        if (!response.ok) {
            const error = await response.json();
            return NextResponse.json(
                {
                    success: false,
                    error: error.detail || 'Failed to fetch profile',
                    timestamp: new Date().toISOString(),
                } as ApiResponse<null>,
                { status: response.status }
            );
        }

        const profile = await response.json();
        const userProfile: UserProfile = {
            user_id: profile.user_id,
            email: profile.email,
            full_name: profile.full_name || '',
            phone: profile.phone || '',
            company: profile.company || '',
            created_at: profile.created_at || new Date().toISOString(),
            updated_at: profile.updated_at || new Date().toISOString(),
        };

        return NextResponse.json({
            success: true,
            data: userProfile,
            timestamp: new Date().toISOString(),
        } as ApiResponse<UserProfile>);
    } catch (error) {
        console.error('Profile fetch error:', error);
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
        const body = await request.json() as UpdateProfileRequest;

        // Validate input
        if (!body.full_name && !body.phone && !body.company) {
            return NextResponse.json(
                {
                    success: false,
                    error: 'At least one field must be provided',
                    timestamp: new Date().toISOString(),
                } as ApiResponse<null>,
                { status: 400 }
            );
        }

        // Update profile via backend
        const backendUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
        const response = await fetch(`${backendUrl}/api/v1/auth/me`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                ...(request.headers.get('authorization') ? { 'Authorization': request.headers.get('authorization')! } : {}),
            },
            body: JSON.stringify({
                full_name: body.full_name,
                phone: body.phone,
                company: body.company,
            }),
        });

        if (!response.ok) {
            const error = await response.json();
            return NextResponse.json(
                {
                    success: false,
                    error: error.detail || 'Failed to update profile',
                    timestamp: new Date().toISOString(),
                } as ApiResponse<null>,
                { status: response.status }
            );
        }

        const updatedProfile = await response.json();

        return NextResponse.json({
            success: true,
            data: updatedProfile,
            message: 'Profile updated successfully',
            timestamp: new Date().toISOString(),
        } as ApiResponse<UserProfile>);
    } catch (error) {
        console.error('Profile update error:', error);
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
