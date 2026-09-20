'use client';

import { AuthProvider } from '@/lib/context/auth-context';
import { Toaster } from 'sonner';

// K-339 (21.09.2026): toast.success()/toast.error() were already called
// throughout the app (login/register/AuthModal etc.) but <Toaster/> was
// never mounted anywhere -- every call was a silent no-op. Found while
// building the landing page's auth modal, which depends on visible
// success/error feedback.
export function Providers({ children }: { children: React.ReactNode }) {
    return (
        <AuthProvider>
            {children}
            <Toaster
                position="top-center"
                toastOptions={{
                    style: {
                        background: 'var(--bg-panel)',
                        border: '1px solid var(--border)',
                        color: 'var(--text-primary)',
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.75rem',
                        letterSpacing: '0.02em',
                    },
                }}
            />
        </AuthProvider>
    );
}
