/**
 * Admin Settings API Routes
 * GET/PUT /api/admin/settings - System-wide configuration
 */

import { NextRequest, NextResponse } from 'next/server';
import { requireAdmin } from '@/lib/api/auth';
import type {
    ApiResponse,
    SystemSettings,
    DatabaseStats,
    UpdateSystemSettingsRequest,
} from '@/lib/types/settings';

// In-memory settings storage (replace with database in production)
let systemSettings: SystemSettings = {
    environment: (process.env.NODE_ENV as 'development' | 'staging' | 'production') || 'development',
    api_rate_limit: '100 req/min',
    max_batch_size: 1000,
    default_qubits: 2048,
    license_validation_enabled: true,
    redis_enabled: true,
    maintenance_mode: false,
    debug_mode: process.env.NODE_ENV === 'development',
    allowed_origins: process.env.ALLOWED_ORIGINS || 'http://localhost:3000',
    session_timeout_minutes: 30,
    max_file_upload_mb: 10,
};

let databaseStats: DatabaseStats = {
    total_users: 0,
    total_licenses: 0,
    total_jobs: 0,
    total_subscriptions: 0,
    database_size_mb: 0,
    last_backup: new Date().toISOString(),
};

export async function GET(request: NextRequest) {
    const authResult = await requireAdmin(request);
    if (authResult.response) return authResult.response;

    try {
        // Fetch real stats from backend if available
        const backendUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
        try {
            const statsResponse = await fetch(`${backendUrl}/api/v1/admin/settings`, {
                method: 'GET',
                headers: request.headers,
            });
            
            if (statsResponse.ok) {
                const backendData = await statsResponse.json();
                if (backendData.settings) {
                    systemSettings = { ...systemSettings, ...backendData.settings };
                }
                if (backendData.database_stats) {
                    databaseStats = backendData.database_stats;
                }
            }
        } catch (error) {
            console.warn('Backend stats not available, using cached data:', error);
        }

        return NextResponse.json({
            success: true,
            data: {
                ...systemSettings,
                database_stats: databaseStats,
                timestamp: new Date().toISOString(),
            },
            timestamp: new Date().toISOString(),
        });
    } catch (error) {
        console.error('Admin settings fetch error:', error);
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
    const authResult = await requireAdmin(request);
    if (authResult.response) return authResult.response;

    try {
        const body = await request.json() as UpdateSystemSettingsRequest;

        // Validate critical settings
        if (body.maintenance_mode !== undefined) {
            console.warn('⚠️ Maintenance mode being toggled by admin');
        }

        if (body.debug_mode !== undefined && process.env.NODE_ENV === 'production') {
            return NextResponse.json(
                {
                    success: false,
                    error: 'Debug mode cannot be enabled in production',
                    timestamp: new Date().toISOString(),
                } as ApiResponse<null>,
                { status: 403 }
            );
        }

        // Update settings
        systemSettings = {
            ...systemSettings,
            ...(body.api_rate_limit && { api_rate_limit: body.api_rate_limit }),
            ...(body.max_batch_size && { max_batch_size: body.max_batch_size }),
            ...(body.default_qubits && { default_qubits: body.default_qubits }),
            ...(body.license_validation_enabled !== undefined && { license_validation_enabled: body.license_validation_enabled }),
            ...(body.redis_enabled !== undefined && { redis_enabled: body.redis_enabled }),
            ...(body.maintenance_mode !== undefined && { maintenance_mode: body.maintenance_mode }),
            ...(body.debug_mode !== undefined && { debug_mode: body.debug_mode }),
            ...(body.allowed_origins && { allowed_origins: body.allowed_origins }),
            ...(body.session_timeout_minutes && { session_timeout_minutes: body.session_timeout_minutes }),
            ...(body.max_file_upload_mb && { max_file_upload_mb: body.max_file_upload_mb }),
        };

        // Sync to backend if available
        const backendUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
        try {
            await fetch(`${backendUrl}/api/v1/admin/settings/update`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    ...(request.headers.get('authorization') ? { 'Authorization': request.headers.get('authorization')! } : {}),
                },
                body: JSON.stringify(systemSettings),
            });
        } catch (error) {
            console.warn('Failed to sync settings to backend:', error);
        }

        return NextResponse.json({
            success: true,
            data: systemSettings,
            message: 'System settings updated successfully',
            timestamp: new Date().toISOString(),
        });
    } catch (error) {
        console.error('Admin settings update error:', error);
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
