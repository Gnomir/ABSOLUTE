'use client';

import apiClient, { setCSRFToken } from '@/lib/api-client';
import { zodResolver } from '@hookform/resolvers/zod';
import { Loader2, Lock, Terminal } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { toast } from 'sonner';
import { z } from 'zod';

const loginSchema = z.object({
    user_id: z.string()
        .min(1, 'User ID required')
        .max(128, 'User ID too long')
        .refine(val => val === val.trim(), 'No leading/trailing whitespace'),
    password: z.string().min(1, 'Password required').max(256),
});

type LoginFormData = z.infer<typeof loginSchema>;

const inputStyle: React.CSSProperties = {
    width: '100%',
    padding: '0.6rem 0.75rem',
    background: 'var(--bg-void)',
    border: '1px solid var(--border)',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.75rem',
    letterSpacing: '0.04em',
    outline: 'none',
    boxSizing: 'border-box',
};

const labelStyle: React.CSSProperties = {
    fontFamily: 'var(--font-mono)',
    fontSize: '0.6rem',
    fontWeight: 700,
    letterSpacing: '0.1em',
    color: 'var(--text-dim)',
    textTransform: 'uppercase' as const,
    display: 'block',
    marginBottom: '0.35rem',
};

const errorStyle: React.CSSProperties = {
    fontFamily: 'var(--font-mono)',
    fontSize: '0.58rem',
    color: 'var(--red)',
    letterSpacing: '0.06em',
    marginTop: '0.3rem',
};

export default function LoginPage() {
    const router = useRouter();
    const [isLoading, setIsLoading] = useState(false);

    const { register, handleSubmit, formState: { errors } } = useForm<LoginFormData>({
        resolver: zodResolver(loginSchema),
    });

    const onSubmit = async (data: LoginFormData) => {
        try {
            setIsLoading(true);
            const response = await apiClient.post('/auth/login', {
                user_id: data.user_id,
                password: data.password,
            });
            if (response.data.csrf_token) {
                setCSRFToken(response.data.csrf_token);
            }
            toast.success('Authentication successful');
            router.push('/dashboard');
        } catch (error: any) {
            if (error.response?.status === 401) {
                toast.error('Invalid credentials');
            } else if (error.response?.status === 429) {
                toast.error('Too many attempts — retry in 60s');
            } else {
                toast.error('Authentication failed');
            }
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div style={{
            width: '100%',
            maxWidth: '420px',
            background: 'var(--bg-panel)',
            border: '1px solid var(--border)',
            borderTop: '3px solid var(--cyan)',
            padding: '2rem',
        }}>
            {/* Header */}
            <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                    <Terminal size={16} style={{ color: 'var(--cyan)' }} />
                    <span style={{
                        fontFamily: 'var(--font-mono)',
                        fontSize: '1.1rem',
                        fontWeight: 700,
                        letterSpacing: '0.12em',
                        color: 'var(--cyan)',
                        textShadow: 'var(--cyan-text-glow)',
                    }}>
                        A.B.S.O.L.U.T.E.
                    </span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>
                    REALITYFORGE Ω-7 MAXIMA · ANALYTICAL COMPUTE PLATFORM
                </div>
                <div style={{
                    marginTop: '0.75rem',
                    padding: '0.25rem 0.6rem',
                    border: '1px solid var(--border)',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '0.3rem',
                }}>
                    <Lock size={9} style={{ color: 'var(--mint)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--mint)', letterSpacing: '0.1em' }}>
                        SECURE AUTH · JWT+CSRF+BCRYPT
                    </span>
                </div>
            </div>

            <form onSubmit={handleSubmit(onSubmit)} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div>
                    <label style={labelStyle}>User ID / Email</label>
                    <input
                        {...register('user_id')}
                        type="text"
                        style={inputStyle}
                        placeholder="Enter user ID or email"
                        autoComplete="username"
                        onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--cyan)'}
                        onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                    />
                    {errors.user_id && <div style={errorStyle}>▲ {errors.user_id.message}</div>}
                </div>

                <div>
                    <label style={labelStyle}>Password</label>
                    <input
                        {...register('password')}
                        type="password"
                        style={inputStyle}
                        placeholder="Enter password"
                        autoComplete="current-password"
                        onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--cyan)'}
                        onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                    />
                    {errors.password && <div style={errorStyle}>▲ {errors.password.message}</div>}
                </div>

                <button
                    type="submit"
                    disabled={isLoading}
                    style={{
                        width: '100%',
                        padding: '0.7rem',
                        background: isLoading ? 'var(--bg-void)' : 'var(--cyan)',
                        color: isLoading ? 'var(--text-dim)' : '#000',
                        border: 'none',
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.7rem',
                        fontWeight: 700,
                        letterSpacing: '0.1em',
                        cursor: isLoading ? 'not-allowed' : 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: '0.4rem',
                        marginTop: '0.5rem',
                    }}
                >
                    {isLoading ? (
                        <>
                            <Loader2 size={12} className="spin" />
                            AUTHENTICATING...
                        </>
                    ) : (
                        '[ AUTHENTICATE ]'
                    )}
                </button>
            </form>

            <div style={{ marginTop: '1.5rem', textAlign: 'center' }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                    NO ACCOUNT?{' '}
                    <a href="/register" style={{ color: 'var(--cyan)', textDecoration: 'none', fontWeight: 700 }}>
                        CREATE ACCESS
                    </a>
                </div>
                <div style={{ marginTop: '0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--border)', letterSpacing: '0.08em' }}>
                    60% REVENUE → COME BACK ALIVE FOUNDATION · ЗСУ
                </div>
            </div>
        </div>
    );
}
