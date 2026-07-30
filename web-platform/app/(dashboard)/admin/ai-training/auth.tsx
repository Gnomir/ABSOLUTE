import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import apiClient from '@/lib/api-client';

interface AuthState {
    isAuthenticated: boolean;
    user: User | null;
    loading: boolean;
    error: string | null;
}

interface User {
    id: number;
    username: string;
    email: string;
    role: string;
    is_active: boolean;
}

const initialAuthState: AuthState = {
    isAuthenticated: false,
    user: null,
    loading: true,
    error: null,
};

export function useAuth() {
    const [authState, setAuthState] = useState<AuthState>(initialAuthState);
    const router = useRouter();

    useEffect(() => {
        const checkAuth = async () => {
            try {
                setAuthState({ ...initialAuthState, loading: true });
                const token = localStorage.getItem('auth_token');
                if (!token) {
                    setAuthState({ ...initialAuthState, loading: false });
                    return;
                }
                const response = await apiClient.get('/auth/me', {
                    headers: { 'Authorization': `Bearer ${token}` },
                });
                const userData = response.data;
                setAuthState({ isAuthenticated: true, user: userData, loading: false, error: null });
            } catch (error) {
                console.error('Auth check failed:', error);
                setAuthState({ isAuthenticated: false, user: null, loading: false, error: 'Authentication failed' });
            }
        };
        checkAuth();
    }, []);

    const login = async (username: string, password: string): Promise<boolean> => {
        try {
            const response = await apiClient.post('/auth/login', { user_id: username, password });
            const data = response.data;
            localStorage.setItem('auth_token', data.access_token);
            localStorage.setItem('refresh_token', data.refresh_token);
            setAuthState({ isAuthenticated: true, user: { id: data.user_id, username, email: '', role: data.role, is_active: true }, loading: false, error: null });
            return true;
        } catch (error) {
            console.error('Login failed:', error);
            setAuthState({ isAuthenticated: false, user: null, loading: false, error: error instanceof Error ? error.message : 'Login failed' });
            return false;
        }
    };

    const logout = async (): Promise<void> => {
        try {
            await apiClient.post('/auth/logout');
        } catch (error) {
            console.error('Logout failed:', error);
        }
        localStorage.removeItem('auth_token');
        localStorage.removeItem('refresh_token');
        setAuthState({ isAuthenticated: false, user: null, loading: false, error: null });
        router.push('/login');
    };

    const refreshToken = async (): Promise<boolean> => {
        try {
            const token = localStorage.getItem('refresh_token');
            if (!token) return false;
            const response = await apiClient.post('/auth/refresh', { refresh_token: token });
            const data = response.data;
            localStorage.setItem('auth_token', data.access_token);
            localStorage.setItem('refresh_token', data.refresh_token);
            return true;
        } catch (error) {
            console.error('Token refresh failed:', error);
            localStorage.removeItem('auth_token');
            localStorage.removeItem('refresh_token');
            return false;
        }
    };

    return { ...authState, login, logout, refreshToken };
}

export function AuthGuard({ children }: { children: React.ReactNode }) {
    const { isAuthenticated, loading, error } = useAuth();

    if (loading) {
        return (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '100vh' }}>
                <div style={{
                    width: '3rem', height: '3rem', borderRadius: '50%',
                    border: '2px solid transparent',
                    borderTop: '2px solid var(--cyan)',
                    borderBottom: '2px solid var(--cyan)',
                    animation: 'spin 0.8s linear infinite',
                }} />
            </div>
        );
    }

    if (!isAuthenticated && !error) {
        useRouter().replace('/login');
        return null;
    }

    if (error) {
        return (
            <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--bg-void)' }}>
                <div style={{
                    background: 'var(--bg-panel)', border: '1px solid var(--border)',
                    borderRadius: '0.75rem', padding: '2rem',
                    maxWidth: '28rem', width: '100%', textAlign: 'center',
                }}>
                    <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--red)', marginBottom: '1rem' }}>
                        Authentication Required
                    </h2>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-dim)', marginBottom: '1.5rem' }}>
                        You need to be logged in to access this page.
                    </p>
                    <button
                        onClick={() => useRouter().push('/login')}
                        style={{
                            padding: '0.75rem 1.5rem', background: 'var(--cyan)', color: '#000',
                            border: 'none', borderRadius: '0.5rem',
                            fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, cursor: 'pointer',
                        }}
                    >
                        Go to Login
                    </button>
                </div>
            </div>
        );
    }

    return <>{children}</>;
}
