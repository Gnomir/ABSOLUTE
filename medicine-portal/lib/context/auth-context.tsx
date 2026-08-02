import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import apiClient from '../api-client';

interface User {
    user_id: string;
    role?: string;
    email?: string;
    [key: string]: any;
}

interface AuthContextType {
    user: User | null;
    isLoading: boolean;
    isLoggingOut: boolean;
    isAuthenticated: boolean;
    refreshUser: () => Promise<void>;
    logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
    const [user, setUser] = useState<User | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [isLoggingOut, setIsLoggingOut] = useState(false);

    const refreshUser = useCallback(async () => {
        // Skip refresh if logging out (prevents race condition)
        if (isLoggingOut) {
            return;
        }

        try {
            // Use plain fetch to bypass the axios interceptor.
            // auth/me returning 401 is normal for unauthenticated users and
            // must not trigger the interceptor's redirect-to-login logic.
            const token = typeof window !== 'undefined'
                ? localStorage.getItem('auth_token')
                : null;
            const headers: Record<string, string> = {
                'Content-Type': 'application/json',
                'X-Requested-With': 'XMLHttpRequest',
            };
            if (token) headers['Authorization'] = `Bearer ${token}`;
            const res = await fetch('/api/v1/auth/me', { headers, credentials: 'include' });
            if (res.status === 429) {
                // Rate-limited — do not change auth state; let the UI retry naturally.
                return;
            }
            if (!res.ok) {
                setUser(null);
                return;
            }
            const data = await res.json();
            setUser(data);
        } catch {
            setUser(null);
        } finally {
            setIsLoading(false);
        }
    }, [isLoggingOut]);

    const logout = useCallback(async () => {
        // Prevent concurrent logout attempts
        if (isLoggingOut) {
            console.warn('Logout already in progress');
            return;
        }

        setIsLoggingOut(true);

        try {
            await apiClient.post('auth/logout');
        } catch (error: unknown) {
            // Categorize errors for appropriate handling
            const axiosError = error as { response?: { status?: number }; code?: string; message?: string };
            const status = axiosError.response?.status;

            if (status === 400 || status === 401) {
                // Expected: token missing/expired - still proceed with cleanup
                console.info('Logout: token already expired or missing, proceeding with local cleanup');
            } else if (status === 429) {
                // Rate limited - still proceed with cleanup
                console.warn('Logout: rate limited, proceeding with local cleanup');
            } else if (status !== undefined && status >= 500) {
                // Server error - log but proceed with cleanup
                console.error('Logout: server error, proceeding with local cleanup', { status });
            } else if (axiosError.code === 'ECONNABORTED') {
                // Network timeout (10s)
                console.warn('Logout: request timed out, proceeding with local cleanup');
            } else {
                // Network errors, DNS failures, etc.
                console.error('Logout failed:', {
                    message: axiosError.message?.substring(0, 100),
                    status,
                });
            }
            // CRITICAL: Always proceed with local cleanup regardless of error
        } finally {
            // Clear all auth-related localStorage items
            try {
                localStorage.removeItem('auth_token');
                localStorage.removeItem('refresh_token');
                localStorage.removeItem('csrf_token');
                localStorage.removeItem('license_key');
            } catch (storageError) {
                // localStorage might be blocked or corrupted
                console.error('localStorage cleanup failed:', storageError);
                // Continue anyway - state must be cleared
            }

            // Clear user state (must happen before redirect)
            setUser(null);

            // Redirect to login page with fallback
            try {
                window.location.href = '/login';

                // Fallback: if redirect doesn't happen within 1 second
                setTimeout(() => {
                    if (window.location.pathname !== '/login') {
                        console.warn('Primary redirect failed, using fallback');
                        window.location.replace('/login');
                    }
                }, 1000);
            } catch {
                console.error('Redirect failed, using fallback');
                window.location.replace('/login');
            }
        }
    }, [isLoggingOut]);

    useEffect(() => {
        // C2 SECURITY: Use API to check auth, NOT localStorage
        // httpOnly cookies are sent automatically by browser
        refreshUser();
    }, [refreshUser]);

    return (
        <AuthContext.Provider
            value={{
                user,
                isLoading,
                isLoggingOut,
                isAuthenticated: !!user && !isLoggingOut,
                refreshUser,
                logout,
            }}
        >
            {children}
        </AuthContext.Provider>
    );
}

export function useAuth() {
    const context = useContext(AuthContext);
    if (!context) {
        throw new Error('useAuth must be used within AuthProvider');
    }
    return context;
}
