/**
 * API Authentication Helper
 * Validates user authentication for API routes
 */

import { cookies } from 'next/headers';
import { NextRequest, NextResponse } from 'next/server';

export interface AuthenticatedUser {
    user_id: string;
    email: string;
    role: string;
}

/**
 * Verify user authentication from cookies or headers
 * Returns user data if authenticated, null otherwise
 */
export async function verifyAuth(request: NextRequest): Promise<AuthenticatedUser | null> {
    try {
        // Check for access token in cookies (httpOnly)
        const cookieStore = await cookies();
        const accessToken = cookieStore.get('access_token')?.value;

        // Check for authorization header
        const authHeader = request.headers.get('authorization');
        const token = accessToken || authHeader?.replace('Bearer ', '');

        if (!token) {
            return null;
        }

        // Verify token with backend
        const backendUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
        const response = await fetch(`${backendUrl}/api/v1/auth/me`, {
            method: 'GET',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json',
            },
        });

        if (!response.ok) {
            return null;
        }

        const userData = await response.json();
        return {
            user_id: userData.user_id,
            email: userData.email,
            role: userData.role || 'user',
        };
    } catch (error) {
        console.error('Auth verification failed:', error);
        return null;
    }
}

/**
 * Require authentication - returns 401 if not authenticated
 */
export async function requireAuth(request: NextRequest): Promise<{ user: AuthenticatedUser | null; response?: NextResponse }> {
    const user = await verifyAuth(request);

    if (!user) {
        return {
            user: null as any,
            response: NextResponse.json(
                {
                    success: false,
                    error: 'Authentication required',
                    timestamp: new Date().toISOString(),
                },
                { status: 401 }
            ),
        };
    }

    return { user };
}

/**
 * Require admin role - returns 403 if not admin
 */
export async function requireAdmin(request: NextRequest): Promise<{ user: AuthenticatedUser | null; response?: NextResponse }> {
    const authResult = await requireAuth(request);

    if (authResult.response) {
        return authResult;
    }

    if (!authResult.user || authResult.user.role !== 'admin') {
        return {
            user: authResult.user,
            response: NextResponse.json(
                {
                    success: false,
                    error: 'Admin access required',
                    timestamp: new Date().toISOString(),
                },
                { status: 403 }
            ),
        };
    }

    return authResult;
}
