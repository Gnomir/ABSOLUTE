'use client';

import { Check, Minus } from 'lucide-react';

interface Row {
    criterion: string;
    traditional: string;
    ours: string;
}

// K-339 (21.09.2026): capability/approach comparison, deliberately NOT a
// fabricated head-to-head numeric benchmark against a named competitor —
// no verified apples-to-apples benchmark against Schrödinger/SwissADME/
// ADMETLab exists in this codebase, and CLAUDE.md forbids inventing one.
const ROWS: Row[] = [
    {
        criterion: 'Апаратні вимоги',
        traditional: 'Часто GPU-кластер або хмарна підписка',
        ours: 'Звичайний ноутбук — 8 ядер, 16GB RAM, без GPU',
    },
    {
        criterion: 'Регуляторний пакет (EU AI Act)',
        traditional: 'Вручну, окремим проєктом',
        ours: 'Автоматично для кожного скринінгу, Стаття 9',
    },
    {
        criterion: 'Відтворюваність результату',
        traditional: 'Зазвичай не гарантована / не документована',
        ours: 'Незмінний запис на блокчейні Polygon',
    },
    {
        criterion: 'Розкриття точності моделей',
        traditional: 'Часто лише вигідні метрики',
        ours: 'Усі метрики — включно зі слабшими (напр. DILI ROC-AUC 0.68)',
    },
    {
        criterion: 'Зведення доказів',
        traditional: 'Кілька розрізнених інструментів і звітів',
        ours: 'Один PDF-паспорт довіри на сполуку',
    },
];

export default function ComparisonTable() {
    return (
        <section style={{ borderBottom: '1px solid var(--border)', background: 'var(--bg-void)' }}>
            <div style={{ maxWidth: '1180px', margin: '0 auto', padding: '3.5rem 1.5rem' }}>
                <div className="section-label" style={{ color: 'var(--cyan)', marginBottom: '0.6rem' }}>
                    ПІДХІД, НЕ ВИГАДАНІ ЦИФРИ
                </div>
                <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '1.6rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 0.5rem' }}>
                    Чим це відрізняється від типового in-silico скринінгу
                </h2>
                <p style={{ fontFamily: 'var(--font-ui)', fontSize: '0.8rem', color: 'var(--text-dim)', margin: '0 0 2rem', maxWidth: '700px', lineHeight: 1.5 }}>
                    Порівняння підходу й можливостей — не вигаданих benchmark-чисел проти
                    конкретного названого продукту, яких ми самі не вимірювали.
                </p>

                <div className="panel" style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '640px' }}>
                        <thead>
                            <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                <th style={{ textAlign: 'left', padding: '0.9rem 1.2rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em', textTransform: 'uppercase' }}>Критерій</th>
                                <th style={{ textAlign: 'left', padding: '0.9rem 1.2rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em', textTransform: 'uppercase' }}>Типовий підхід</th>
                                <th style={{ textAlign: 'left', padding: '0.9rem 1.2rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--cyan)', letterSpacing: '0.06em', textTransform: 'uppercase' }}>A.B.S.O.L.U.T.E.</th>
                            </tr>
                        </thead>
                        <tbody>
                            {ROWS.map((row, i) => (
                                <tr key={row.criterion} style={{ borderBottom: i < ROWS.length - 1 ? '1px solid var(--border-dim)' : 'none' }}>
                                    <td style={{ padding: '0.9rem 1.2rem', fontFamily: 'var(--font-ui)', fontSize: '0.78rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                                        {row.criterion}
                                    </td>
                                    <td style={{ padding: '0.9rem 1.2rem' }}>
                                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.4rem' }}>
                                            <Minus size={13} style={{ color: 'var(--text-dim)', flexShrink: 0, marginTop: '2px' }} />
                                            <span style={{ fontFamily: 'var(--font-ui)', fontSize: '0.76rem', color: 'var(--text-dim)' }}>{row.traditional}</span>
                                        </div>
                                    </td>
                                    <td style={{ padding: '0.9rem 1.2rem' }}>
                                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.4rem' }}>
                                            <Check size={13} style={{ color: 'var(--mint)', flexShrink: 0, marginTop: '2px' }} />
                                            <span style={{ fontFamily: 'var(--font-ui)', fontSize: '0.76rem', color: 'var(--text-primary)', fontWeight: 500 }}>{row.ours}</span>
                                        </div>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </div>
        </section>
    );
}
