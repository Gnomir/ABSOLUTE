'use client';

import apiClient, { setCSRFToken } from '@/lib/api-client';
import { zodResolver } from '@hookform/resolvers/zod';
import { Loader2, Lock, Terminal } from 'lucide-react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Suspense, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { toast } from 'sonner';
import { z } from 'zod';

// GET /pharma-chem/validate/badge (api/routes/pharma_chem_validate.py) — public,
// no-auth, cached 6h. Blind validation against 48 named reference compounds,
// deliberately shown as-is (including a weak/negative per-property r) rather
// than only when flattering: matches this platform's disclosure discipline
// (amplitude_saturated, target_match, etc.) elsewhere in the API/UI.
interface ValidationBadge {
    verdict: 'VALIDATED' | 'PARTIAL' | 'NEEDS_REVIEW';
    overall_score: number;
    n_molecules: number;
    per_property_summary: Record<string, { pearson_r: number | null; n: number | null }>;
    computed_at: string;
    methodology_url: string;
    note: string;
}

const VERDICT_COLOR: Record<ValidationBadge['verdict'], string> = {
    VALIDATED: 'var(--mint)',
    PARTIAL: 'var(--amber)',
    NEEDS_REVIEW: 'var(--red)',
};

const VERDICT_LABEL: Record<ValidationBadge['verdict'], string> = {
    VALIDATED: 'ПІДТВЕРДЖЕНО',
    PARTIAL: 'ЧАСТКОВО',
    NEEDS_REVIEW: 'ПОТРЕБУЄ ПЕРЕВІРКИ',
};

const PROPERTY_LABELS: Record<string, string> = {
    ground_state_energy_hartree: 'Енергія основного стану',
    ionization_potential_ev: 'Потенціал іонізації',
    homo_lumo_gap_ev: 'Розрив HOMO-LUMO',
    mean_electronegativity: 'Електронегативність',
};

const loginSchema = z.object({
    user_id: z.string()
        .min(1, "Потрібен User ID")
        .max(128, 'User ID занадто довгий')
        .refine(val => val === val.trim(), 'Без пробілів на початку/в кінці'),
    password: z.string().min(1, 'Потрібен пароль').max(256),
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

// K-449 (`aqoe login`): only a same-origin relative path is honored as a
// post-login destination, never an absolute/protocol-relative URL -- this
// is the open-redirect guard. `/cli-auth?...` (the CLI browser-login page)
// is the first real consumer; absent, behavior is unchanged (`/cabinet`).
function _safeNextPath(raw: string | null): string {
    if (!raw) return '/cabinet';
    if (!raw.startsWith('/') || raw.startsWith('//')) return '/cabinet';
    return raw;
}

function LoginPageContent() {
    const router = useRouter();
    const searchParams = useSearchParams();
    const nextPath = _safeNextPath(searchParams.get('next'));
    const [isLoading, setIsLoading] = useState(false);
    const [badge, setBadge] = useState<ValidationBadge | null>(null);

    const { register, handleSubmit, formState: { errors } } = useForm<LoginFormData>({
        resolver: zodResolver(loginSchema),
    });

    useEffect(() => {
        apiClient.get('/pharma-chem/validate/badge')
            .then(r => setBadge(r.data))
            .catch(() => setBadge(null)); // never block login on this
    }, []);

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
            // K-323 (19.09.2026, live-verified): a stale license_key from a
            // PREVIOUS account on this same browser silently survives a
            // fresh login unless explicitly cleared here -- logout() already
            // clears it (auth-context.tsx), but any path that reaches this
            // form without going through logout first (JWT expiry redirect,
            // or simply navigating to /login while another session's cookie
            // is still live -- exactly how this was caught) does not. Without
            // this, K-322's auto-recovery (app/(dashboard)/layout.tsx) never
            // even runs, because its guard is "only fetch when localStorage.
            // license_key is empty" -- it silently keeps sending the WRONG
            // account's key, and the new account reports things like
            // "unlimited tier but no credits" instead of its own real state.
            localStorage.removeItem('license_key');
            sessionStorage.removeItem('license_key_auto_sync_attempted');
            sessionStorage.removeItem('license_banner_dismissed');
            toast.success('Автентифікація успішна');
            router.push(nextPath);
        } catch (error: any) {
            if (error.response?.status === 401) {
                toast.error('Невірні облікові дані');
            } else if (error.response?.status === 429) {
                toast.error('Забагато спроб — повторіть через 60с');
            } else {
                toast.error('Помилка автентифікації');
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
                    REALITYFORGE Ω-7 MAXIMA · АНАЛІТИЧНА ОБЧИСЛЮВАЛЬНА ПЛАТФОРМА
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
                        ЗАХИЩЕНА АВТЕНТИФІКАЦІЯ · JWT+CSRF+BCRYPT
                    </span>
                </div>
            </div>

            <form onSubmit={handleSubmit(onSubmit)} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div>
                    <label style={labelStyle}>User ID / Email-адреса</label>
                    <input
                        {...register('user_id')}
                        type="text"
                        style={inputStyle}
                        placeholder="Введіть User ID або email"
                        autoComplete="username"
                        onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--cyan)'}
                        onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                    />
                    {errors.user_id && <div style={errorStyle}>▲ {errors.user_id.message}</div>}
                </div>

                <div>
                    <label style={labelStyle}>Пароль</label>
                    <input
                        {...register('password')}
                        type="password"
                        style={inputStyle}
                        placeholder="Введіть пароль"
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
                            АВТЕНТИФІКАЦІЯ...
                        </>
                    ) : (
                        '[ УВІЙТИ ]'
                    )}
                </button>
            </form>

            <div style={{ marginTop: '1.5rem', textAlign: 'center' }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                    НЕМАЄ ОБЛІКОВОГО ЗАПИСУ?{' '}
                    <a href="/register" style={{ color: 'var(--cyan)', textDecoration: 'none', fontWeight: 700 }}>
                        СТВОРИТИ ДОСТУП
                    </a>
                </div>
                <div style={{ marginTop: '0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--border)', letterSpacing: '0.08em' }}>
                    60% ПРИБУТКУ → ФОНД "ПОВЕРНИСЬ ЖИВИМ" · ЗСУ
                </div>
            </div>

            {badge && (
                <div style={{
                    marginTop: '1.5rem',
                    paddingTop: '1rem',
                    borderTop: '1px solid var(--border)',
                }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
                        <span style={{
                            fontFamily: 'var(--font-mono)', fontSize: '0.56rem', fontWeight: 700,
                            letterSpacing: '0.08em', color: VERDICT_COLOR[badge.verdict],
                            border: `1px solid ${VERDICT_COLOR[badge.verdict]}`, padding: '0.15rem 0.5rem',
                        }}>
                            {VERDICT_LABEL[badge.verdict]}
                        </span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
                            ЖИВА ТОЧНІСТЬ: {(badge.overall_score * 100).toFixed(1)}% · N={badge.n_molecules}
                        </span>
                    </div>
                    <div style={{
                        display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.3rem 0.8rem',
                        fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginBottom: '0.5rem',
                    }}>
                        {Object.entries(badge.per_property_summary).map(([prop, m]) => (
                            <div key={prop} style={{ display: 'flex', justifyContent: 'space-between' }}>
                                <span>{PROPERTY_LABELS[prop] ?? prop}</span>
                                <span style={{ color: m.pearson_r != null && m.pearson_r >= 0.7 ? 'var(--mint)' : m.pearson_r != null && m.pearson_r >= 0 ? 'var(--amber)' : 'var(--red)' }}>
                                    r={m.pearson_r?.toFixed(2) ?? 'n/a'}
                                </span>
                            </div>
                        ))}
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.48rem', color: 'var(--text-dim)', lineHeight: 1.5, textAlign: 'center' }}>
                        {badge.note}
                    </div>
                </div>
            )}
        </div>
    );
}

export default function LoginPage() {
    return (
        <Suspense>
            <LoginPageContent />
        </Suspense>
    );
}
