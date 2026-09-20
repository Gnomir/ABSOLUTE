'use client';

import { Blocks, Beaker, Wrench, FlaskConical } from 'lucide-react';
import { HelpLink } from '@/components/HelpLink';

// K-355 (21.09.2026, партнерське прохання): "додай ще якийсь корисний
// блок" -- глибокий аудит артефакту https://claude.ai/artifact/VExwda1Ht2JHo1pJWu6ZKL
// (звіт сесії 20-25.08.2026) виявив повторюваний патерн: реальні,
// живі, протестовані можливості без жодної присутності на публічному
// сайті ("реальна можливість без презентації"). Найбільша й
// найлегше-перевіряна цієї миті -- каталог розробницьких інтеграцій:
// живий GET /api/v1/developer/marketplace (перевірено 21.09.2026)
// повернув SDK=21, Lab Integration=19, Tool=4, сумарно 1607 тестів --
// ці числа НЕ зі старого документа, а з реального запиту до
// передеплоєного контейнера сьогодні. Той самий каталог уже показаний
// у (dashboard)/integrations, але гість на публічному лендінгу його
// не бачив жодного разу.
const STATS = [
    { icon: Blocks, value: '21', label: 'офіційних SDK (Python, TypeScript, Go, Rust, Java…)' },
    { icon: Beaker, value: '19', label: 'лабораторних плагінів (Schrödinger, KNIME, ChemDraw, Jupyter…)' },
    { icon: Wrench, value: '4', label: 'CLI/REST-інструменти (Postman, OpenAPI, SDF API)' },
    { icon: FlaskConical, value: '1607+', label: 'тестів на весь каталог — живо, не оцінка' },
];

export default function IntegrationsBlock() {
    return (
        <section style={{ borderBottom: '1px solid var(--border)', background: 'var(--bg-void)' }}>
            <div style={{ maxWidth: '1180px', margin: '0 auto', padding: '3.5rem 1.5rem' }}>
                <div className="section-label" style={{ color: 'var(--cyan)', marginBottom: '0.6rem' }}>
                    РОЗРОБНИЦЬКА ЕКОСИСТЕМА
                </div>
                <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '1.6rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 0.75rem' }}>
                    44 готові інтеграції — не 2-3 для демонстрації
                </h2>
                <p style={{ fontFamily: 'var(--font-ui)', fontSize: '0.85rem', color: 'var(--text-secondary)', maxWidth: '680px', margin: '0 0 2rem', lineHeight: 1.6 }}>
                    Платформа підключається до вже звичного робочого середовища дослідника — офіційні SDK
                    для 21 мови програмування, плагіни для провідних лабораторних систем, CLI та REST для
                    автоматизації. Кожен пакет — з власним тестовим покриттям, живо перевірений реальним
                    компілятором чи інтерпретатором, не лише "має існувати".
                </p>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1px', background: 'var(--border)', border: '1px solid var(--border)', marginBottom: '1.5rem' }}>
                    {STATS.map((stat) => {
                        const Icon = stat.icon;
                        return (
                            <div key={stat.label} style={{ background: 'var(--bg-panel)', padding: '1.25rem 1.4rem' }}>
                                <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.4rem', marginBottom: '0.35rem' }}>
                                    <Icon size={14} style={{ color: 'var(--mint)', flexShrink: 0 }} />
                                    <span className="font-data" style={{ fontSize: '1.6rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                                        {stat.value}
                                    </span>
                                </div>
                                <div style={{ fontFamily: 'var(--font-ui)', fontSize: '0.76rem', color: 'var(--text-secondary)' }}>
                                    {stat.label}
                                </div>
                            </div>
                        );
                    })}
                </div>

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '1rem', flexWrap: 'wrap' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-ghost)', letterSpacing: '0.02em' }}>
                        GET /api/v1/developer/marketplace — живо перевірено 21.09.2026
                    </span>
                    <HelpLink anchor="integrations" label="ПОВНИЙ КАТАЛОГ" />
                </div>
            </div>
        </section>
    );
}
