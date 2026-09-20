'use client';

/**
 * K-339 (21.09.2026): shared login/register modal for the new public
 * landing page (`app/page.tsx`) — partner asked for auth "у спливаючому
 * вікні" instead of forcing a navigation away from the landing page.
 *
 * Business logic (zod schemas, /auth/login + /auth/register calls, the
 * K-323 stale license_key cleanup, the register -> /verify-email OTP
 * handoff) is copied as-is from app/(auth)/login/page.tsx and
 * app/(auth)/register/page.tsx, which remain untouched and reachable by
 * direct URL — this modal is an additional entry point, not a replacement.
 */

import apiClient, { setCSRFToken } from '@/lib/api-client';
import { zodResolver } from '@hookform/resolvers/zod';
import { Loader2, Terminal, UserPlus, X } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { useForm } from 'react-hook-form';
import { toast } from 'sonner';
import { z } from 'zod';

type Tab = 'login' | 'register';

interface AuthModalProps {
    open: boolean;
    onClose: () => void;
    initialTab: Tab;
}

const loginSchema = z.object({
    user_id: z.string()
        .min(1, 'User ID required')
        .max(128, 'User ID too long')
        .refine(val => val === val.trim(), 'No leading/trailing whitespace'),
    password: z.string().min(1, 'Password required').max(256),
});
type LoginFormData = z.infer<typeof loginSchema>;

const registerSchema = z.object({
    email: z.string().email('Invalid email address'),
    password: z.string()
        .min(12, 'Password must be at least 12 characters')
        .regex(/[A-Z]/, 'Must contain uppercase letter')
        .regex(/[0-9]/, 'Must contain number')
        .regex(/[^A-Za-z0-9]/, 'Must contain special character (!@#$%^&*...)'),
    confirmPassword: z.string(),
    phone: z.string()
        .regex(/^\+?[1-9]\d{1,14}$/, 'Invalid phone number (e.g., +380XXXXXXXXX)'),
    company: z.string().min(2).optional().or(z.literal('')),
}).refine((data) => data.password === data.confirmPassword, {
    message: "Passwords don't match",
    path: ["confirmPassword"],
});
type RegisterFormData = z.infer<typeof registerSchema>;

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

const hintStyle: React.CSSProperties = {
    fontFamily: 'var(--font-mono)',
    fontSize: '0.55rem',
    color: 'var(--text-dim)',
    letterSpacing: '0.05em',
    marginTop: '0.25rem',
};

const focusInput = (e: React.FocusEvent<HTMLInputElement>) => {
    (e.target as HTMLElement).style.borderColor = 'var(--cyan)';
};
const blurInput = (e: React.FocusEvent<HTMLInputElement>) => {
    (e.target as HTMLElement).style.borderColor = 'var(--border)';
};

function LoginForm({ onDone }: { onDone: () => void }) {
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
            // K-323: same stale-license_key cleanup as app/(auth)/login/page.tsx —
            // must run before the redirect, unconditionally, every successful login.
            localStorage.removeItem('license_key');
            sessionStorage.removeItem('license_key_auto_sync_attempted');
            sessionStorage.removeItem('license_banner_dismissed');
            toast.success('Authentication successful');
            onDone();
            router.push('/cabinet');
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
        <form onSubmit={handleSubmit(onSubmit)} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div>
                <label style={labelStyle}>User ID / Email</label>
                <input
                    {...register('user_id')}
                    type="text"
                    style={inputStyle}
                    placeholder="Enter user ID or email"
                    autoComplete="username"
                    autoFocus
                    onFocus={focusInput}
                    onBlur={blurInput}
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
                    onFocus={focusInput}
                    onBlur={blurInput}
                />
                {errors.password && <div style={errorStyle}>▲ {errors.password.message}</div>}
            </div>

            <button type="submit" disabled={isLoading} className="btn-execute" style={{ width: '100%', justifyContent: 'center', marginTop: '0.5rem' }}>
                {isLoading ? (<><Loader2 size={12} className="animate-spin" /> AUTHENTICATING...</>) : '[ AUTHENTICATE ]'}
            </button>

            <div style={{ marginTop: '0.25rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                ПОТРІБНА ЛИШЕ ОДНА ПОСЛУГА?{' '}
                <a href="/services" style={{ color: 'var(--mint)', textDecoration: 'none', fontWeight: 700 }}>
                    КУПИТИ БЕЗ РЕЄСТРАЦІЇ
                </a>
            </div>
        </form>
    );
}

function RegisterForm({ onDone }: { onDone: () => void }) {
    const router = useRouter();
    const [isLoading, setIsLoading] = useState(false);
    const { register, handleSubmit, formState: { errors } } = useForm<RegisterFormData>({
        resolver: zodResolver(registerSchema),
    });

    const onSubmit = async (data: RegisterFormData) => {
        try {
            setIsLoading(true);
            await apiClient.post('/auth/register', {
                email: data.email,
                password: data.password,
                phone: data.phone,
                company: data.company || undefined,
            });
            toast.success('Registration successful — check your phone for verification code');
            const encodedPhone = encodeURIComponent(data.phone);
            onDone();
            router.push(`/verify-email?phone=${encodedPhone}`);
        } catch (error: any) {
            toast.error(error.response?.data?.detail || 'Registration failed');
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <form onSubmit={handleSubmit(onSubmit)} style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
            <div>
                <label style={labelStyle}>Email *</label>
                <input {...register('email')} type="email" style={inputStyle} placeholder="your@email.com" autoFocus onFocus={focusInput} onBlur={blurInput} />
                {errors.email && <div style={errorStyle}>▲ {errors.email.message}</div>}
            </div>

            <div>
                <label style={labelStyle}>Password *</label>
                <input {...register('password')} type="password" style={inputStyle} placeholder="Min 12 chars, uppercase, number, special" onFocus={focusInput} onBlur={blurInput} />
                {errors.password && <div style={errorStyle}>▲ {errors.password.message}</div>}
                <div style={hintStyle}>REQUIREMENTS: 12+ CHARS · UPPERCASE · NUMBER · SPECIAL CHAR</div>
            </div>

            <div>
                <label style={labelStyle}>Confirm Password *</label>
                <input {...register('confirmPassword')} type="password" style={inputStyle} placeholder="Repeat password" onFocus={focusInput} onBlur={blurInput} />
                {errors.confirmPassword && <div style={errorStyle}>▲ {errors.confirmPassword.message}</div>}
            </div>

            <div>
                <label style={labelStyle}>Phone *</label>
                <input {...register('phone')} type="tel" style={inputStyle} placeholder="+380XXXXXXXXX" onFocus={focusInput} onBlur={blurInput} />
                {errors.phone && <div style={errorStyle}>▲ {errors.phone.message}</div>}
            </div>

            <div>
                <label style={labelStyle}>Company <span style={{ color: 'var(--text-dim)', fontWeight: 400 }}>(optional)</span></label>
                <input {...register('company')} type="text" style={inputStyle} placeholder="Company / institution name" onFocus={focusInput} onBlur={blurInput} />
            </div>

            <button type="submit" disabled={isLoading} className="btn-execute" style={{ width: '100%', justifyContent: 'center', background: isLoading ? undefined : 'var(--mint)', borderColor: isLoading ? undefined : 'var(--mint)', marginTop: '0.25rem' }}>
                {isLoading ? (<><Loader2 size={12} className="animate-spin" /> CREATING ACCESS...</>) : (<><UserPlus size={12} /> [ CREATE ACCESS ]</>)}
            </button>
        </form>
    );
}

export default function AuthModal({ open, onClose, initialTab }: AuthModalProps) {
    const [tab, setTab] = useState<Tab>(initialTab);
    const [mounted, setMounted] = useState(false);

    useEffect(() => setMounted(true), []);
    useEffect(() => { if (open) setTab(initialTab); }, [open, initialTab]);

    useEffect(() => {
        if (!open) return;
        const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
        document.addEventListener('keydown', onKey);
        const prevOverflow = document.body.style.overflow;
        document.body.style.overflow = 'hidden';
        return () => {
            document.removeEventListener('keydown', onKey);
            document.body.style.overflow = prevOverflow;
        };
    }, [open, onClose]);

    if (!mounted || !open) return null;

    return createPortal(
        <div
            onClick={onClose}
            style={{
                position: 'fixed', inset: 0, zIndex: 1000,
                background: 'rgba(16, 24, 38, 0.55)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                padding: '1.5rem', overflowY: 'auto',
            }}
        >
            <div
                onClick={(e) => e.stopPropagation()}
                style={{
                    width: '100%',
                    maxWidth: tab === 'register' ? '460px' : '420px',
                    background: 'var(--bg-panel)',
                    border: '1px solid var(--border)',
                    borderTop: `3px solid ${tab === 'register' ? 'var(--mint)' : 'var(--cyan)'}`,
                    padding: '2rem',
                    position: 'relative',
                }}
            >
                <button
                    onClick={onClose}
                    aria-label="Закрити"
                    style={{
                        position: 'absolute', top: '0.9rem', right: '0.9rem',
                        background: 'transparent', border: 'none', cursor: 'pointer',
                        color: 'var(--text-dim)', padding: '0.25rem', display: 'flex',
                    }}
                >
                    <X size={16} />
                </button>

                <div style={{ textAlign: 'center', marginBottom: '1.5rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                        <Terminal size={16} style={{ color: tab === 'register' ? 'var(--mint)' : 'var(--cyan)' }} />
                        <span style={{
                            fontFamily: 'var(--font-mono)', fontSize: '1.05rem', fontWeight: 700,
                            letterSpacing: '0.12em', color: tab === 'register' ? 'var(--mint)' : 'var(--cyan)',
                        }}>
                            A.B.S.O.L.U.T.E.
                        </span>
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>
                        REALITYFORGE Ω-7 MAXIMA · ANALYTICAL COMPUTE PLATFORM
                    </div>
                </div>

                <div style={{ display: 'flex', marginBottom: '1.5rem', border: '1px solid var(--border)' }}>
                    <button
                        onClick={() => setTab('login')}
                        className="section-label"
                        style={{
                            flex: 1, padding: '0.55rem', cursor: 'pointer', border: 'none',
                            background: tab === 'login' ? 'var(--cyan-dim)' : 'transparent',
                            color: tab === 'login' ? 'var(--cyan)' : 'var(--text-dim)',
                        }}
                    >
                        УВІЙТИ
                    </button>
                    <button
                        onClick={() => setTab('register')}
                        className="section-label"
                        style={{
                            flex: 1, padding: '0.55rem', cursor: 'pointer', border: 'none',
                            borderLeft: '1px solid var(--border)',
                            background: tab === 'register' ? 'var(--mint-dim)' : 'transparent',
                            color: tab === 'register' ? 'var(--mint)' : 'var(--text-dim)',
                        }}
                    >
                        РЕЄСТРАЦІЯ
                    </button>
                </div>

                {tab === 'login' ? <LoginForm onDone={onClose} /> : <RegisterForm onDone={onClose} />}

                <div style={{ marginTop: '1.25rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--border)', letterSpacing: '0.08em' }}>
                    60% REVENUE → COME BACK ALIVE FOUNDATION · ЗСУ
                </div>
            </div>
        </div>,
        document.body
    );
}
