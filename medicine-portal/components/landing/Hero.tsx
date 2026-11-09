'use client';

import { CheckCircle2 } from 'lucide-react';
import { useAuth } from '@/lib/context/auth-context';

interface StatChip {
    value: string;
    label: string;
    source: string;
}

// K-339 (21.09.2026): every number here is sourced to a real measurement,
// not marketing copy — see audit/findings/K.md K-339 entry for the full
// citation list this was checked against before publishing.
const STATS: StatChip[] = [
    {
        value: '33.5×',
        label: 'пришвидшення ADMET-інференсу',
        source: 'K-337, живо виміряно 20.09.2026 на 96 реальних сполуках',
    },
    {
        value: '1.25 млрд',
        label: 'операцій/сек, Rust-ядро',
        source: 'ARCHITECTURE.md, звичайний ноутбук — 8 ядер, 16GB RAM, без GPU',
    },
    {
        value: '87.5%',
        label: 'recall на неупередженій вибірці',
        source: '95% ДІ [83.7–90.6%], 353 реальні сполуки, 111 мішеней, sample_multiplier=32×',
    },
];

interface HeroProps {
    onRegister: () => void;
}

export default function Hero({ onRegister }: HeroProps) {
    const { isAuthenticated } = useAuth();
    return (
        <section style={{ borderBottom: '1px solid var(--border)' }}>
            <div style={{ maxWidth: '1180px', margin: '0 auto', padding: '4rem 1.5rem 3rem' }}>
                <div className="section-label" style={{ color: 'var(--cyan)', marginBottom: '1rem' }}>
                    МЕДИЧНА / ФАРМА ЕКОСИСТЕМА · МАТЕМАТИЧНО СЕРТИФІКОВАНІ РЕЗУЛЬТАТИ
                </div>

                <h1 style={{
                    fontFamily: 'var(--font-ui)', fontSize: 'clamp(1.8rem, 4vw, 2.7rem)',
                    fontWeight: 700, color: 'var(--text-primary)', lineHeight: 1.15,
                    maxWidth: '820px', margin: '0 0 1.25rem',
                }}>
                    Скринінг сполук і ADMET-аналіз з доказом, а не обіцянкою
                </h1>

                <p style={{
                    fontFamily: 'var(--font-ui)', fontSize: '1rem', color: 'var(--text-secondary)',
                    lineHeight: 1.6, maxWidth: '680px', margin: '0 0 2rem',
                }}>
                    Кожен результат — з виміряною точністю, готовим пакетом відповідності
                    EU AI Act Стаття 9 і незмінним записом на блокчейні. Працює на звичайному
                    ноутбуці — без датацентру, без GPU, без підписки на хмару.
                </p>

                {/* K-353 (21.09.2026, партнерське прохання): "у тілі
                    сторінки головній прибери для зареєстрованих
                    РЕЄСТРАЦІЯ" -- продовження K-351 (шапка) на решту
                    сторінки. */}
                {!isAuthenticated && (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.85rem', marginBottom: '2.75rem' }}>
                        <button onClick={onRegister} className="btn-execute" style={{ padding: '0.85rem 2rem', fontSize: '0.8rem' }}>
                            [ РЕЄСТРАЦІЯ ]
                        </button>
                    </div>
                )}

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1px', background: 'var(--border)', border: '1px solid var(--border)' }}>
                    {STATS.map((stat) => (
                        <div key={stat.label} style={{ background: 'var(--bg-panel)', padding: '1.25rem 1.4rem' }}>
                            <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.4rem', marginBottom: '0.35rem' }}>
                                <CheckCircle2 size={13} style={{ color: 'var(--mint)', flexShrink: 0 }} />
                                <span className="font-data" style={{ fontSize: '1.6rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                                    {stat.value}
                                </span>
                            </div>
                            <div style={{ fontFamily: 'var(--font-ui)', fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '0.4rem' }}>
                                {stat.label}
                            </div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.02em' }}>
                                {stat.source}
                            </div>
                        </div>
                    ))}
                </div>
            </div>
        </section>
    );
}
