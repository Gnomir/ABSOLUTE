import apiClient from '../api-client';

export interface RegisterData {
    email: string;
    password: string;
    phone: string;
    company?: string;
}

export interface LoginData {
    user_id: string;
    password: string;
}

export interface AuthResponse {
    token_type: string;
    expires_in_seconds: number;
    csrf_token?: string;
    // C2 SECURITY: JWT tokens are set as httpOnly cookies automatically.
    // They are NOT returned in the response body to prevent XSS attacks.
    // Use withCredentials: true in api-client to send cookies.
}

export interface TwoFASetupResponse {
    secret: string;
    qr_code_url: string;
    backup_codes: string[];
}

export class AuthService {
    static async register(data: RegisterData) {
        const response = await apiClient.post('auth/register', data);
        return response.data;
    }

    static async login(data: LoginData): Promise<AuthResponse> {
        const response = await apiClient.post('auth/login', data);
        return response.data;
    }

    static async logout() {
        await apiClient.post('auth/logout');
    }

    static async refreshToken() {
        // C2 SECURITY: Refresh token is in httpOnly cookie, not passed in body
        // Browser automatically sends refresh_token cookie with request
        const response = await apiClient.post('auth/refresh', {});
        return response.data;
    }

    static async setup2FA(): Promise<TwoFASetupResponse> {
        const response = await apiClient.post('auth/2fa/totp/setup');
        return response.data;
    }

    static async verify2FA(code: string) {
        const response = await apiClient.post('auth/2fa/verify', { code });
        return response.data;
    }

    static async sendSMSCode(phone: string, countryCode: string) {
        const response = await apiClient.post('auth/2fa/sms/send', {
            phone,
            country_code: countryCode,
            channel: 'sms',
        });
        return response.data;
    }

    static async verifySMSCode(phone: string, code: string) {
        const response = await apiClient.post('auth/2fa/sms/verify', {
            phone,
            code,
        });
        return response.data;
    }
}
