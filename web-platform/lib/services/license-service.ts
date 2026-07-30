import apiClient from '../api-client';

export interface LicenseInfo {
    license_key: string;
    tier: 'starter' | 'professional' | 'enterprise' | 'unlimited';
    status: 'active' | 'expired' | 'suspended';
    customer_email: string;
    expires_at: string;
    validation_count: number;
    max_validations_per_month?: number;
    hardware_id?: string;
    modules: string[];
}

export interface UsageStats {
    requests_this_month: number;
    requests_limit: number;
    qubit_usage_trend: Array<{ date: string; qubits: number }>;
    success_rate: number;
    avg_response_time_ms: number;
}

export interface SessionInfo {
    session_id: string;
    ip_address: string;
    location: string;
    device: string;
    first_seen: string;
    last_seen: string;
    request_count: number;
    is_suspicious: boolean;
}

export interface ComplianceScore {
    overall_score: number;
    hardware_binding_score: number;
    geographic_consistency: boolean;
    session_activity_status: string;
    recommendations: string[];
}

export class LicenseService {
    static async getLicenseInfo(): Promise<LicenseInfo> {
        const response = await apiClient.get('license/info');
        return response.data;
    }

    static async getUsageStats(): Promise<UsageStats> {
        const response = await apiClient.get('license/usage');
        return response.data;
    }

    static async getValidationHistory(): Promise<unknown[]> {
        const response = await apiClient.get('license/validation-history');
        return response.data;
    }

    static async getActiveSessions(): Promise<SessionInfo[]> {
        const response = await apiClient.get('license/sessions');
        return response.data;
    }

    static async revokeSession(sessionId: string) {
        const response = await apiClient.post(`license/sessions/${sessionId}/revoke`);
        return response.data;
    }

    static async getComplianceScore(): Promise<ComplianceScore> {
        const response = await apiClient.get('license/compliance');
        return response.data;
    }

    static async requestHardwareChange(reason: string) {
        const response = await apiClient.post('license/hardware-change', {
            reason,
        });
        return response.data;
    }

    static async getAuditLog(): Promise<unknown[]> {
        const response = await apiClient.get('license/audit-log');
        return response.data;
    }
}
