import apiClient from '../api-client';

// K-227 (02.09.2026, backend: api/routes/support.py) — browser-side JS
// error reports. Partner: users hitting a non-obvious bug (wrong
// browser, missing extension, environment quirk) should be able to
// report it the moment it happens with real context attached.

export interface ErrorReportPayload {
    page_url: string;
    error_message: string;
    error_stack?: string;
    user_agent?: string;
    viewport?: string;
    user_note?: string;
}

export interface ErrorReportItem {
    id: number;
    user_id: string;
    page_url: string | null;
    error_message: string;
    error_stack: string | null;
    user_agent: string | null;
    viewport: string | null;
    user_note: string | null;
    status: string;
    created_at: string;
}

export class SupportService {
    static async submitErrorReport(payload: ErrorReportPayload): Promise<{ received: boolean; report_id: number }> {
        const response = await apiClient.post('support/error-report', payload);
        return response.data;
    }

    static async listErrorReports(params?: { limit?: number; status?: string }): Promise<ErrorReportItem[]> {
        const response = await apiClient.get('support/error-reports', { params });
        return response.data;
    }

    static async updateErrorReportStatus(reportId: number, status: string): Promise<ErrorReportItem> {
        const response = await apiClient.patch(`support/error-reports/${reportId}`, { status });
        return response.data;
    }
}
