/**
 * Settings API Types
 * Type definitions for user and admin settings management
 */

// ─────────────────────────────────────────────────────────────────────────────
// User Settings Types
// ─────────────────────────────────────────────────────────────────────────────

export interface UserProfile {
    user_id: string;
    email: string;
    full_name: string;
    phone: string;
    company: string;
    created_at: string;
    updated_at: string;
}

export interface UserPreferences {
    theme: 'system' | 'light' | 'dark';
    language: 'en' | 'uk' | 'ru';
    emailNotifications: boolean;
    jobCompletionAlerts: boolean;
    securityAlerts: boolean;
    billingNotifications: boolean;
    timezone: string;
    dateFormat: 'MM/DD/YYYY' | 'DD/MM/YYYY' | 'YYYY-MM-DD';
}

export interface ApiKeyInfo {
    key_id: string;
    name: string;
    created_at: string;
    last_used: string | null;
    expires_at: string | null;
    is_active: boolean;
}

export interface SecuritySettings {
    two_factor_enabled: boolean;
    password_last_changed: string;
    active_sessions: ActiveSession[];
    login_history: LoginAttempt[];
}

export interface ActiveSession {
    session_id: string;
    device: string;
    browser: string;
    ip_address: string;
    created_at: string;
    last_active: string;
    is_current: boolean;
}

export interface LoginAttempt {
    timestamp: string;
    ip_address: string;
    user_agent: string;
    success: boolean;
    location: string | null;
}

// ─────────────────────────────────────────────────────────────────────────────
// Admin Settings Types
// ─────────────────────────────────────────────────────────────────────────────

export interface SystemSettings {
    environment: 'development' | 'staging' | 'production';
    api_rate_limit: string;
    max_batch_size: number;
    default_qubits: number;
    license_validation_enabled: boolean;
    redis_enabled: boolean;
    maintenance_mode: boolean;
    debug_mode: boolean;
    allowed_origins: string;
    session_timeout_minutes: number;
    max_file_upload_mb: number;
}

export interface EngineConfig {
    engine_id: string;
    name: string;
    type: 'native' | 'wasm' | 'cloud';
    status: 'active' | 'inactive' | 'error';
    max_qubits: number;
    performance_score: number;
    current_load: number;
    version: string;
    last_restart: string;
}

export interface DatabaseStats {
    total_users: number;
    total_licenses: number;
    total_jobs: number;
    total_subscriptions: number;
    database_size_mb: number;
    last_backup: string;
}

export interface SystemPerformance {
    cpu_usage_percent: number;
    memory_usage_percent: number;
    disk_io_percent: number;
    api_response_time_ms: number;
    active_connections: number;
    requests_per_minute: number;
    error_rate_percent: number;
    uptime_hours: number;
}

export interface SystemHealth {
    service: string;
    status: 'healthy' | 'degraded' | 'unhealthy';
    uptime_percent: number;
    last_check: string;
    details: string | null;
}

// ─────────────────────────────────────────────────────────────────────────────
// Request/Response Types
// ─────────────────────────────────────────────────────────────────────────────

export interface UpdateProfileRequest {
    full_name?: string;
    phone?: string;
    company?: string;
}

export interface UpdatePreferencesRequest {
    theme?: 'system' | 'light' | 'dark';
    language?: 'en' | 'uk' | 'ru';
    emailNotifications?: boolean;
    jobCompletionAlerts?: boolean;
    securityAlerts?: boolean;
    billingNotifications?: boolean;
    timezone?: string;
    dateFormat?: 'MM/DD/YYYY' | 'DD/MM/YYYY' | 'YYYY-MM-DD';
}

export interface ChangePasswordRequest {
    current_password: string;
    new_password: string;
    confirm_password: string;
}

export interface UpdateSystemSettingsRequest {
    api_rate_limit?: string;
    max_batch_size?: number;
    default_qubits?: number;
    license_validation_enabled?: boolean;
    redis_enabled?: boolean;
    maintenance_mode?: boolean;
    debug_mode?: boolean;
    allowed_origins?: string;
    session_timeout_minutes?: number;
    max_file_upload_mb?: number;
}

// API Response wrapper
export interface ApiResponse<T> {
    success: boolean;
    data?: T;
    error?: string;
    message?: string;
    timestamp: string;
}

// Pagination
export interface PaginatedResponse<T> {
    items: T[];
    total: number;
    page: number;
    per_page: number;
    total_pages: number;
}

// ─────────────────────────────────────────────────────────────────────────────
// Error Types
// ─────────────────────────────────────────────────────────────────────────────

export class SettingsError extends Error {
    public statusCode: number;
    public code: string;

    constructor(message: string, statusCode: number = 400, code: string = 'SETTINGS_ERROR') {
        super(message);
        this.name = 'SettingsError';
        this.statusCode = statusCode;
        this.code = code;
    }
}

export interface ValidationError {
    field: string;
    message: string;
    value?: any;
}

export class ValidationError extends Error {
    public errors: ValidationError[];
    public statusCode: number = 422;

    constructor(errors: ValidationError[]) {
        super('Validation failed');
        this.name = 'ValidationError';
        this.errors = errors;
    }
}
