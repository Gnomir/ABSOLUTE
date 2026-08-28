import apiClient from '../api-client';

// Universal architecture monitoring service (28.08.2026, backend:
// api/routes/architecture_monitor.py) — partner request: "інтегруєш цю
// статистику в веб сайт, тільки для адмінів, в мій кабінет".

export interface ArchEngineStatus {
    engine_name: string;
    online: boolean;
    circuit_breaker_state: string; // CLOSED / HALF_OPEN / OPEN / N/A
    calls_total: number;
    avg_duration_ms: number | null;
    last_used_seconds_ago: number | null;
}

export interface ArchEvent {
    timestamp: number;
    category: string;
    engine: string;
    severity: string; // info / warning / critical
    message: string;
    details: Record<string, unknown>;
}

export interface ArchStatus {
    engines: ArchEngineStatus[];
    recent_events: ArchEvent[];
}

export class MonitoringService {
    static async getArchitectureStatus(): Promise<ArchStatus> {
        const response = await apiClient.get('monitoring/architecture/status');
        return response.data;
    }

    static async getArchitectureEvents(params?: {
        limit?: number;
        category?: string;
        engine?: string;
        severity?: string;
    }): Promise<ArchEvent[]> {
        const response = await apiClient.get('monitoring/architecture/events', { params });
        return response.data;
    }
}
