'use client';

import { useAuth } from '@/lib/context/auth-context';
import { Loader2, ShieldAlert } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';

// C2 SECURITY: Removed getJwtRole() - was reading from localStorage
// Now using useAuth() context which fetches from /auth/me API

export default function AIAdminLayout({ children }: { children: React.ReactNode }) {
    const router = useRouter();
    const { user, isAuthenticated, isLoading } = useAuth();
    const [checking, setChecking] = useState(true);
    const [allowed, setAllowed] = useState(false);

    useEffect(() => {
        if (!isLoading) {
            if (!isAuthenticated) {
                router.replace('/login');
                return;
            }
            if (user?.role !== 'admin') {
                setTimeout(() => {
                    setChecking(false);
                    router.replace('/dashboard');
                }, 100);
                return;
            }
            setTimeout(() => {
                setAllowed(true);
                setChecking(false);
            }, 100);
        }
    }, [isAuthenticated, isLoading, user, router]);

    if (checking) {
        return (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
                <Loader2 size={32} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
            </div>
        );
    }

    if (!allowed) {
        return (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', minHeight: '60vh', gap: '1rem' }}>
                <ShieldAlert size={64} style={{ color: 'var(--red)' }} />
                <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                    Admin Access Required
                </h2>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-dim)', margin: 0 }}>
                    You do not have admin privileges. Redirecting to dashboard…
                </p>
            </div>
        );
    }

    return <>{children}</>;
}
