'use client';

import apiClient from '@/lib/api-client';
import { zodResolver } from '@hookform/resolvers/zod';
import { Loader2, ShieldCheck } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { toast } from 'sonner';
import { z } from 'zod';

const verify2faSchema = z.object({
    code: z.string().length(6, 'Код має містити 6 цифр').regex(/^\d+$/, 'Код має бути числовим'),
});

type Verify2FAFormData = z.infer<typeof verify2faSchema>;

export default function Verify2FAPage() {
    const router = useRouter();
    const [isLoading, setIsLoading] = useState(false);

    const { register, handleSubmit, formState: { errors } } = useForm<Verify2FAFormData>({
        resolver: zodResolver(verify2faSchema),
    });

    const onSubmit = async (data: Verify2FAFormData) => {
        try {
            setIsLoading(true);
            await apiClient.post('/auth/2fa/verify', { code: data.code });
            toast.success('2FA підтверджено');
            router.push('/cabinet');
        } catch (error: any) {
            toast.error(error.response?.data?.detail || 'Невірний код 2FA');
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div style={{
            width: '100%',
            maxWidth: '380px',
            background: 'var(--bg-panel)',
            border: '1px solid var(--border)',
            borderTop: '3px solid var(--amber)',
            padding: '2rem',
        }}>
            <div style={{ textAlign: 'center', marginBottom: '1.75rem' }}>
                <div style={{
                    width: '2.5rem',
                    height: '2.5rem',
                    border: '1px solid var(--amber)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    margin: '0 auto 0.75rem',
                }}>
                    <ShieldCheck size={18} style={{ color: 'var(--amber)' }} />
                </div>
                <div style={{
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.85rem',
                    fontWeight: 700,
                    letterSpacing: '0.12em',
                    color: 'var(--text-primary)',
                    marginBottom: '0.4rem',
                }}>
                    ДВОФАКТОРНА АВТЕНТИФІКАЦІЯ
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>
                    ВВЕДІТЬ 6-ЗНАЧНИЙ TOTP-КОД З АУТЕНТИФІКАТОРА
                </div>
            </div>

            <form onSubmit={handleSubmit(onSubmit)} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div>
                    <label style={{
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.6rem',
                        fontWeight: 700,
                        letterSpacing: '0.1em',
                        color: 'var(--text-dim)',
                        textTransform: 'uppercase' as const,
                        display: 'block',
                        marginBottom: '0.4rem',
                    }}>
                        Код підтвердження
                    </label>
                    <input
                        {...register('code')}
                        type="text"
                        maxLength={6}
                        inputMode="numeric"
                        autoComplete="one-time-code"
                        placeholder="000000"
                        style={{
                            width: '100%',
                            padding: '0.9rem',
                            background: 'var(--bg-void)',
                            border: '1px solid var(--border)',
                            color: 'var(--amber)',
                            fontFamily: 'var(--font-mono)',
                            fontSize: '1.5rem',
                            fontWeight: 700,
                            letterSpacing: '0.4em',
                            textAlign: 'center',
                            outline: 'none',
                            boxSizing: 'border-box' as const,
                        }}
                        onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--amber)'}
                        onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                    />
                    {errors.code && (
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--red)', letterSpacing: '0.06em', marginTop: '0.3rem' }}>
                            ▲ {errors.code.message}
                        </div>
                    )}
                </div>

                <button
                    type="submit"
                    disabled={isLoading}
                    style={{
                        width: '100%',
                        padding: '0.7rem',
                        background: isLoading ? 'var(--bg-void)' : 'var(--amber)',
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
                    }}
                >
                    {isLoading ? (
                        <>
                            <Loader2 size={12} className="spin" />
                            ПЕРЕВІРКА...
                        </>
                    ) : (
                        '[ ПІДТВЕРДИТИ ОСОБУ ]'
                    )}
                </button>
            </form>

            <div style={{ marginTop: '1.5rem', textAlign: 'center' }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.06em', marginBottom: '0.5rem' }}>
                    НЕМАЄ ДОСТУПУ ДО АУТЕНТИФІКАТОРА?
                </div>
                <button
                    onClick={() => toast.info('Використайте резервний код — зверніться до підтримки')}
                    style={{
                        background: 'none',
                        border: '1px solid var(--border)',
                        color: 'var(--text-dim)',
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.6rem',
                        letterSpacing: '0.08em',
                        padding: '0.35rem 0.75rem',
                        cursor: 'pointer',
                    }}
                >
                    ВИКОРИСТАТИ РЕЗЕРВНИЙ КОД
                </button>
            </div>
        </div>
    );
}
