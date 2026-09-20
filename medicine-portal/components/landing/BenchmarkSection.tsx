'use client';

interface BarDatum {
    label: string;
    value: number;
    display: string;
    tone: 'mint' | 'cyan' | 'amber';
}

interface BarGroup {
    title: string;
    unit: string;
    bars: BarDatum[];
    note: string;
}

// K-339 (21.09.2026): every value here is a real measurement with a K-number
// or doc citation in `note` — log-scale width so a 1.25B vs 22.8M spread
// (engine tiers) stays readable instead of two bars collapsing to invisible.
const GROUPS: BarGroup[] = [
    {
        title: 'Три рівні обчислювального ядра',
        unit: 'операцій/сек, log-шкала',
        bars: [
            { label: 'Rust Native', value: 1_250_000_000, display: '1.25 млрд/сек', tone: 'mint' },
            { label: 'WASM SIMD128', value: 135_000_000, display: '135 млн/сек', tone: 'cyan' },
            { label: 'Python fallback', value: 22_800_000, display: '22.8 млн/сек', tone: 'amber' },
        ],
        note: 'Реальне залізо: звичайний ноутбук, 8 ядер, 16GB RAM, без GPU — docs/ARCHITECTURE.md',
    },
    {
        title: 'Пакетування ADMET ML-інференсу',
        unit: 'мілісекунди, 96 реальних сполук',
        bars: [
            { label: 'До (по одній сполуці)', value: 6079.6, display: '6079.6 мс', tone: 'amber' },
            { label: 'Після (batch)', value: 181.6, display: '181.6 мс', tone: 'mint' },
        ],
        note: 'K-337, живо виміряно 20.09.2026 — 33.5× пришвидшення, вихід byte-identical',
    },
    {
        title: 'Pareto-відбір (найгірший випадок)',
        unit: 'мілісекунди, n=3000, реальний торг-офф-фронт',
        bars: [
            { label: 'До (Python-цикл)', value: 7652.3, display: '7652.3 мс', tone: 'amber' },
            { label: 'Після (numpy)', value: 31.7, display: '31.7 мс', tone: 'mint' },
        ],
        note: 'K-338, живо виміряно 20.09.2026 — 241× пришвидшення, вихід byte-identical',
    },
];

const TONE_VAR: Record<BarDatum['tone'], string> = {
    mint: 'var(--mint)',
    cyan: 'var(--cyan)',
    amber: 'var(--amber)',
};

function barWidthPct(value: number, values: number[]): number {
    const logs = values.map(v => Math.log10(Math.max(v, 1)));
    const min = Math.min(...logs);
    const max = Math.max(...logs);
    if (max === min) return 100;
    const floor = 6; // smallest bar stays visible
    const pct = ((Math.log10(Math.max(value, 1)) - min) / (max - min)) * (100 - floor) + floor;
    return pct;
}

export default function BenchmarkSection() {
    return (
        <section style={{ borderBottom: '1px solid var(--border)' }}>
            <div style={{ maxWidth: '1180px', margin: '0 auto', padding: '3.5rem 1.5rem' }}>
                <div className="section-label" style={{ color: 'var(--cyan)', marginBottom: '0.6rem' }}>
                    ЖИВІ ВИМІРИ, НЕ ОЦІНКИ
                </div>
                <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '1.6rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 2rem' }}>
                    Бенчмарк на реальному коді, реальному залізі
                </h2>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.5rem' }}>
                    {GROUPS.map((group) => {
                        const values = group.bars.map(b => b.value);
                        return (
                            <div key={group.title} className="panel" style={{ padding: '1.4rem' }}>
                                <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '0.88rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 0.15rem' }}>
                                    {group.title}
                                </h3>
                                <div className="section-label" style={{ marginBottom: '1.1rem' }}>
                                    {group.unit}
                                </div>

                                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
                                    {group.bars.map((bar) => (
                                        <div key={bar.label}>
                                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '0.3rem' }}>
                                                <span style={{ fontFamily: 'var(--font-ui)', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
                                                    {bar.label}
                                                </span>
                                                <span className="font-data" style={{ fontSize: '0.75rem', fontWeight: 700, color: TONE_VAR[bar.tone] }}>
                                                    {bar.display}
                                                </span>
                                            </div>
                                            <div className="horizon-bar" style={{ height: '8px' }}>
                                                <div
                                                    className="horizon-bar-fill"
                                                    style={{ width: `${barWidthPct(bar.value, values)}%`, background: TONE_VAR[bar.tone] }}
                                                />
                                            </div>
                                        </div>
                                    ))}
                                </div>

                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '1.1rem', lineHeight: 1.5 }}>
                                    {group.note}
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>
        </section>
    );
}
