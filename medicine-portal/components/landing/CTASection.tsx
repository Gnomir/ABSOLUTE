'use client';

interface CTASectionProps {
    onRegister: () => void;
}

export default function CTASection({ onRegister }: CTASectionProps) {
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
                    Реєстрація без банківської картки. Потрібна лише одна послуга —
                    без реєстрації, окремим замовленням.
                </p>

                <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: '0.85rem' }}>
                    <button onClick={onRegister} className="btn-execute" style={{ padding: '0.85rem 2rem', fontSize: '0.8rem' }}>
                        [ РЕЄСТРАЦІЯ ]
                    </button>
                    <a href="/billing" className="btn-ghost" style={{ padding: '0.85rem 1.5rem', fontSize: '0.75rem', textDecoration: 'none' }}>
                        ПЕРЕГЛЯНУТИ ПАКЕТИ
                    </a>
                </div>
            </div>
        </section>
    );
}
