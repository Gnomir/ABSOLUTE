'use client';

import apiClient from '@/lib/api-client';
import { zodResolver } from '@hookform/resolvers/zod';
import { Loader2, Terminal, UserPlus } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { toast } from 'sonner';
import { z } from 'zod';

const registerSchema = z.object({
    email: z.string().email('Некоректна email-адреса'),
    password: z.string()
        .min(12, 'Пароль має містити щонайменше 12 символів')
        .regex(/[A-Z]/, 'Має містити велику літеру')
        .regex(/[0-9]/, 'Має містити цифру')
        .regex(/[^A-Za-z0-9]/, 'Має містити спецсимвол (!@#$%^&*...)'),
    confirmPassword: z.string(),
    phone: z.string()
        .regex(/^\+?[1-9]\d{1,14}$/, 'Некоректний номер телефону (напр., +380XXXXXXXXX)'),
    company: z.string().min(2).optional().or(z.literal('')),
}).refine((data) => data.password === data.confirmPassword, {
    message: "Паролі не збігаються",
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

export default function RegisterPage() {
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
            toast.success('Реєстрація успішна — перевірте телефон на код підтвердження');
            const encodedPhone = encodeURIComponent(data.phone);
            router.push(`/verify-email?phone=${encodedPhone}`);
        } catch (error: any) {
            toast.error(error.response?.data?.detail || 'Помилка реєстрації');
        } finally {
            setIsLoading(false);
        }
    };

    const focusInput = (e: React.FocusEvent<HTMLInputElement>) => {
        (e.target as HTMLElement).style.borderColor = 'var(--cyan)';
    };
    const blurInput = (e: React.FocusEvent<HTMLInputElement>) => {
        (e.target as HTMLElement).style.borderColor = 'var(--border)';
    };

    return (
        <div style={{
            width: '100%',
            maxWidth: '460px',
            background: 'var(--bg-panel)',
            border: '1px solid var(--border)',
            borderTop: '3px solid var(--mint)',
            padding: '2rem',
        }}>
            {/* Header */}
            <div style={{ textAlign: 'center', marginBottom: '1.75rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                    <Terminal size={14} style={{ color: 'var(--mint)' }} />
                    <span style={{
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.9rem',
                        fontWeight: 700,
                        letterSpacing: '0.12em',
                        color: 'var(--mint)',
                    }}>
                        СТВОРИТИ ДОСТУП
                    </span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>
                    ПЛАТФОРМА A.B.S.O.L.U.T.E. · REALITYFORGE Ω-7 MAXIMA
                </div>
            </div>

            <form onSubmit={handleSubmit(onSubmit)} style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
                <div>
                    <label style={labelStyle}>Email *</label>
                    <input
                        {...register('email')}
                        type="email"
                        style={inputStyle}
                        placeholder="your@email.com"
                        onFocus={focusInput}
                        onBlur={blurInput}
                    />
                    {errors.email && <div style={errorStyle}>▲ {errors.email.message}</div>}
                </div>

                <div>
                    <label style={labelStyle}>Пароль *</label>
                    <input
                        {...register('password')}
                        type="password"
                        style={inputStyle}
                        placeholder="Мін. 12 символів, велика літера, цифра, спецсимвол"
                        onFocus={focusInput}
                        onBlur={blurInput}
                    />
                    {errors.password && <div style={errorStyle}>▲ {errors.password.message}</div>}
                    <div style={hintStyle}>ВИМОГИ: 12+ СИМВОЛІВ · ВЕЛИКА ЛІТЕРА · ЦИФРА · СПЕЦСИМВОЛ</div>
                </div>

                <div>
                    <label style={labelStyle}>Підтвердження пароля *</label>
                    <input
                        {...register('confirmPassword')}
                        type="password"
                        style={inputStyle}
                        placeholder="Повторіть пароль"
                        onFocus={focusInput}
                        onBlur={blurInput}
                    />
                    {errors.confirmPassword && <div style={errorStyle}>▲ {errors.confirmPassword.message}</div>}
                </div>

                <div>
                    <label style={labelStyle}>Телефон *</label>
                    <input
                        {...register('phone')}
                        type="tel"
                        style={inputStyle}
                        placeholder="+380XXXXXXXXX"
                        onFocus={focusInput}
                        onBlur={blurInput}
                    />
                    {errors.phone && <div style={errorStyle}>▲ {errors.phone.message}</div>}
                </div>

                <div>
                    <label style={labelStyle}>Компанія <span style={{ color: 'var(--text-dim)', fontWeight: 400 }}>(необов'язково)</span></label>
                    <input
                        {...register('company')}
                        type="text"
                        style={inputStyle}
                        placeholder="Назва компанії / установи"
                        onFocus={focusInput}
                        onBlur={blurInput}
                    />
                </div>

                <button
                    type="submit"
                    disabled={isLoading}
                    style={{
                        width: '100%',
                        padding: '0.7rem',
                        background: isLoading ? 'var(--bg-void)' : 'var(--mint)',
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
                        marginTop: '0.25rem',
                    }}
                >
                    {isLoading ? (
                        <>
                            <Loader2 size={12} className="spin" />
                            СТВОРЕННЯ ОБЛІКОВОГО ЗАПИСУ...
                        </>
                    ) : (
                        <>
                            <UserPlus size={12} />
                            [ ЗАРЕЄСТРУВАТИСЯ ]
                        </>
                    )}
                </button>
            </form>

            <div style={{ marginTop: '1.25rem', textAlign: 'center' }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                    ВЖЕ МАЄТЕ ДОСТУП?{' '}
                    <a href="/login" style={{ color: 'var(--cyan)', textDecoration: 'none', fontWeight: 700 }}>
                        УВІЙТИ
                    </a>
                </div>
            </div>
        </div>
    );
}
