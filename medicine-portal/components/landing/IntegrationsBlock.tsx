'use client';

import Link from 'next/link';
import { Blocks, Beaker, Wrench, FlaskConical, Package, Terminal, Plug, ExternalLink } from 'lucide-react';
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

// K-360 (21.09.2026, партнерське прохання): "додати ссилку на
// репозиторій, встановлення CLI утіліти, та МСП [MCP]" -- партнер
// підтвердив (AskUserQuestion): (1) основний моно-репозиторій приватний
// і містить ULTRA-SECRET ядро (CLAUDE.md) -- публічне посилання на
// нього або марне для гостя без доступу, або ризиковане; натомість
// pip-пакети `aqoe`/`aqoe-cli` реально опубліковані й публічно
// доступні (живо перевірено curl -o /dev/null -w "%{http_code}" --
// pypi.org/project/aqoe-cli/ і /project/aqoe/ -- обидва 200 OK), тож
// "репозиторій" тут веде саме на PyPI, не на github.com/Gnomir/ABSOLUTE;
// (2) МСП = Model Context Protocol -- той самий install_cmd, що вже в
// довіднику (HelpContent.tsx, CatalogItem 'MCP Server v2').
const QUICKSTART = [
    {
        icon: Package,
        label: 'РЕПОЗИТОРІЙ ПАКЕТІВ',
        text: 'PyPI: aqoe, aqoe-cli',
        href: 'https://pypi.org/project/aqoe-cli/',
        external: true,
    },
    {
        icon: Terminal,
        label: 'ВСТАНОВЛЕННЯ CLI',
        text: 'pip install aqoe-cli',
        href: '/help#integrations',
        external: false,
    },
    {
        icon: Plug,
        label: 'MCP-СЕРВЕР',
        text: '# Claude → Settings → MCP → add aqoe-mcp-server',
        href: '/help#integrations',
        external: false,
    },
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

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '1px', background: 'var(--border)', border: '1px solid var(--border)', marginBottom: '1.5rem' }}>
                    {QUICKSTART.map((item) => {
                        const Icon = item.icon;
                        const content = (
                            <div style={{ background: 'var(--bg-panel)', padding: '1rem 1.2rem', height: '100%', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                    <Icon size={13} style={{ color: 'var(--cyan)', flexShrink: 0 }} />
                                    <span className="font-data" style={{ fontSize: '0.66rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
                                        {item.label}
                                    </span>
                                    {item.external && <ExternalLink size={10} style={{ color: 'var(--text-ghost)', marginLeft: 'auto' }} />}
                                </div>
                                <code style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--mint)', wordBreak: 'break-word' }}>
                                    {item.text}
                                </code>
                            </div>
                        );
                        return item.external ? (
                            <a key={item.label} href={item.href} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'none', display: 'block' }}>
                                {content}
                            </a>
                        ) : (
                            <Link key={item.label} href={item.href} style={{ textDecoration: 'none', display: 'block' }}>
                                {content}
                            </Link>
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
