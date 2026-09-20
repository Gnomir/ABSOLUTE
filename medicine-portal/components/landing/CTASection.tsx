'use client';

import { useAuth } from '@/lib/context/auth-context';

interface CTASectionProps {
    onRegister: () => void;
}

// K-353 (21.09.2026, партнерське прохання): "у тілі сторінки головній
// прибери для зареєстрованих РЕЄСТРАЦІЯ" -- продовження K-351 (шапка)
// на решту сторінки. Авторизований відвідувач бачить лише "ПЕРЕГЛЯНУТИ
// ПАКЕТИ" (все ще корисне посилання), без кнопки й без вступного
// речення про реєстрацію.
export default function CTASection({ onRegister }: CTASectionProps) {
    const { isAuthenticated } = useAuth();
    return (
        <section style={{ borderBottom: '1px solid var(--border)', background: 'var(--bg-panel)' }}>
            <div style={{ maxWidth: '1180px', margin: '0 auto', padding: '3.5rem 1.5rem', textAlign: 'center' }}>
                <div className="section-label" style={{ color: 'var(--cyan)', marginBottom: '0.75rem' }}>
                    ГОТОВІ ПОЧАТИ?
                </div>
                <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '1.7rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 0.75rem' }}>
                    Перший скринінг — за кілька хвилин
                </h2>
                <p style={{ fontFamily: 'var(--font-ui)', fontSize: '0.85rem', color: 'var(--text-secondary)', margin: '0 auto 2rem', maxWidth: '520px', lineHeight: 1.6 }}>
                    {isAuthenticated
                        ? 'Оберіть пакет, що підходить саме вам.'
                        : 'Реєстрація без банківської картки. Оберіть пакет, що підходить саме вам, після створення акаунта.'}
                </p>

                <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: '0.85rem' }}>
                    {!isAuthenticated && (
                        <button onClick={onRegister} className="btn-execute" style={{ padding: '0.85rem 2rem', fontSize: '0.8rem' }}>
                            [ РЕЄСТРАЦІЯ ]
                        </button>
                    )}
                    <a href="/billing" className="btn-ghost" style={{ padding: '0.85rem 1.5rem', fontSize: '0.75rem', textDecoration: 'none' }}>
                        ПЕРЕГЛЯНУТИ ПАКЕТИ
                    </a>
                </div>
            </div>
        </section>
    );
}
