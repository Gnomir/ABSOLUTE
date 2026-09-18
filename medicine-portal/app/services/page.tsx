'use client';

// K-308 (19.09.2026, audit/findings/K.md): partner directive -- a guest
// (no account, no subscription) must never see /billing's self-service
// subscription plans. This page sits OUTSIDE the (dashboard) route
// group, so it is NOT gated by (dashboard)/layout.tsx's auth redirect --
// a genuine first-time visitor can reach it directly, pay for one real
// service bundle, and get an account (email + generated password sent
// by email) in the same motion. Backend: api/routes/guest_services.py.
import { useEffect, useState } from 'react';
import { CheckCircle2, FlaskConical, Loader2, Mail, ShieldCheck, Zap } from 'lucide-react';
import apiClient from '@/lib/api-client';

interface ServicePackage {
    id: string;
    name: string;
    credits: number;
    price_usd: number;
    validity_days: number;
    best_for: string | null;
}

export default function GuestServicesPage() {
    const [packages, setPackages] = useState<ServicePackage[] | null>(null);
    const [email, setEmail] = useState('');
    const [selected, setSelected] = useState<string | null>(null);
    const [purchasing, setPurchasing] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [result, setResult] = useState<{ new_account: boolean; credits_added: number } | null>(null);

    useEffect(() => {
        apiClient.get<{ packages: ServicePackage[] }>('/services/catalog')
            .then(res => setPackages(res.data.packages))
            .catch(() => setError('Не вдалося завантажити каталог послуг.'));
    }, []);

    async function buy(pkgId: string) {
        if (!email.trim()) {
            setError('Вкажіть email — на нього прийде доступ до акаунту.');
            return;
        }
        setSelected(pkgId);
        setPurchasing(true);
        setError(null);
        try {
            const res = await apiClient.post('/services/guest-purchase', {
                email: email.trim(),
                package_id: pkgId,
            });
            setResult({ new_account: res.data.new_account, credits_added: res.data.credits_added });
        } catch (err: any) {
            setError(err?.response?.data?.detail || 'Оплата не пройшла. Спробуйте ще раз.');
        } finally {
            setPurchasing(false);
        }
    }

    if (result) {
        return (
            <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--bg-void)', padding: '1rem' }}>
                <div style={{ maxWidth: '480px', background: 'var(--bg-panel)', border: '1px solid var(--mint)', borderLeft: '3px solid var(--mint)', padding: '1.5rem', textAlign: 'center' }}>
                    <CheckCircle2 size={32} style={{ color: 'var(--mint)', marginBottom: '0.75rem' }} />
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.5rem' }}>
                        Оплату отримано
                    </h1>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)', lineHeight: 1.6 }}>
                        {result.new_account
                            ? <>Ми створили для вас акаунт і надіслали пароль на <strong style={{ color: 'var(--text-primary)' }}>{email}</strong>. Перевірте пошту й увійдіть у кабінет — {result.credits_added} кредитів уже на балансі.</>
                            : <>{result.credits_added} кредитів додано до вашого існуючого акаунту ({email}).</>}
                    </p>
                    <a href="/login" style={{ display: 'inline-block', marginTop: '1rem', background: 'var(--mint)', color: 'var(--bg-void)', padding: '0.5rem 1rem', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, textDecoration: 'none' }}>
                        УВІЙТИ В КАБІНЕТ
                    </a>
                </div>
            </div>
        );
    }

    return (
        <div style={{ minHeight: '100vh', background: 'var(--bg-void)', padding: '2rem 1rem' }}>
            <div style={{ maxWidth: '900px', margin: '0 auto' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                    <FlaskConical size={18} style={{ color: 'var(--mint)' }} />
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em', margin: 0 }}>
                        A.B.S.O.L.U.T.E. — Разова послуга
                    </h1>
                </div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '1.5rem' }}>
                    Без реєстрації, без місячної підписки. Оберіть послугу, вкажіть email — оплата й доступ в одну дію.
                </p>

                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem', marginBottom: '1.5rem' }}>
                    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.4rem' }}>
                        <Mail size={11} style={{ verticalAlign: 'middle', marginRight: '0.3rem' }} />EMAIL
                    </label>
                    <input
                        type="email" value={email} onChange={e => setEmail(e.target.value)}
                        placeholder="you@pharma-company.com"
                        style={{ width: '100%', background: 'var(--bg-void)', border: '1px solid var(--border)', color: 'var(--text-primary)', padding: '0.5rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}
                    />
                </div>

                {error && (
                    <div style={{ background: 'rgba(239,68,68,0.07)', border: '1px solid var(--red)', color: 'var(--red)', padding: '0.6rem 0.875rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', marginBottom: '1rem' }}>
                        {error}
                    </div>
                )}

                {!packages ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '2rem 0', justifyContent: 'center' }}>
                        <Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
                    </div>
                ) : (
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.875rem' }}>
                        {packages.map(pkg => (
                            <div key={pkg.id} style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderTop: '3px solid var(--cyan)', padding: '1rem' }}>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.4rem' }}>
                                    {pkg.name}
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: 'var(--mint)', marginBottom: '0.4rem' }}>
                                    ${pkg.price_usd.toFixed(0)}
                                </div>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.5, minHeight: '2.4em' }}>
                                    {pkg.best_for}
                                </p>
                                <button
                                    onClick={() => buy(pkg.id)}
                                    disabled={purchasing}
                                    style={{ width: '100%', marginTop: '0.6rem', background: 'var(--cyan)', border: 'none', color: 'var(--bg-void)', padding: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: purchasing ? 'default' : 'pointer', opacity: purchasing && selected !== pkg.id ? 0.5 : 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem' }}
                                >
                                    {purchasing && selected === pkg.id
                                        ? <Loader2 size={12} style={{ animation: 'spin 1s linear infinite' }} />
                                        : <Zap size={12} />}
                                    КУПИТИ
                                </button>
                            </div>
                        ))}
                    </div>
                )}

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginTop: '2rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                    <ShieldCheck size={12} />
                    Потрібен постійний доступ і знижена ціна за виклик? <a href="/register" style={{ color: 'var(--cyan)' }}>Оформіть підписку</a>
                </div>
            </div>
        </div>
    );
}
