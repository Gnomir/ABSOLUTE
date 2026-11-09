'use client';

import { HelpLink } from '@/components/HelpLink';
import { Layers, FlaskConical, ShieldCheck, Atom, FileText, Link2, Gauge, Dna, KeyRound } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import ValidationBadgeInline from './ValidationBadgeInline';

interface Capability {
    icon: LucideIcon;
    title: string;
    description: string;
    metric: string;
    metricLabel: string;
    source: string;
    helpAnchor: string;
    /** VQE card only — replaces the static metric with a live fetch. */
    liveMetric?: boolean;
}

// K-339 (21.09.2026), розширено K-354 (21.09.2026, партнерське прохання):
// 9 flagship capabilities with one real, sourced number each — not the
// full 38-tool catalog (that's /help's job). Every metric below was
// verified against real code/docs/K-entries before publishing, same
// discipline as Hero.tsx's stat chips.
const CAPABILITIES: Capability[] = [
    {
        icon: Layers,
        title: "Об'єднаний 9-етапний конвеєр",
        description: 'Каскадний пре-фільтр і повний Discovery-профіль (ADMET, сертифікація) в одному асинхронному завданні — платите обчислювальний час лише за реально вижилих кандидатів.',
        metric: '~250мс',
        metricLabel: 'на 4 виживших з 8 реальних препаратів, повний ADMET + сертифікат',
        source: 'K-336/K-337, живо виміряно на реальному контейнері 20.09.2026',
        helpAnchor: 'unified-pipeline',
    },
    {
        icon: Gauge,
        title: 'Пакетний Grover-префільтр',
        description: '3-етапний каскад (Zero-IO → Hilbert-Tree → Entropic Tensor) для масового скринінгу CSV-бібліотек до 5М рядків — кожен етап незалежно виміряний до збірки в конвеєр.',
        metric: '180–502М/сек',
        metricLabel: 'записів на структурному гейті (Stage 0, Zero-IO)',
        source: 'K-249/K-250/K-251/K-252',
        helpAnchor: 'prefilter-cascade',
    },
    {
        icon: FlaskConical,
        title: 'ADMET ML: hERG / DILI / BBB / P-gp',
        description: 'Реальні RandomForest-моделі на ChEMBL/DILIrank/B3DB — не формула-наближення. Точність розкрита повністю, включно зі слабшою метрикою, а не лише вигідними числами.',
        metric: 'ROC-AUC 0.88 / 0.68',
        metricLabel: 'hERG / DILI (DILI навмисно показано як є — гетерогенний механізм)',
        source: 'core/dili_herg_predictor.py, core/cns_penetration_predictor.py',
        helpAnchor: 'discover-screen',
    },
    {
        icon: Atom,
        title: 'Universal VQE — справжній ab initio',
        description: 'SMILES → RDKit 3D → PySCF Hartree-Fock → OpenFermion → UCCSD-VQE. Сліпо звірено проти 48 реальних довідкових сполук — число нижче підвантажується живо з роботи сервера прямо зараз.',
        metric: '',
        metricLabel: '',
        source: 'жива перевірка, кеш 6г, без авторизації',
        helpAnchor: 'chem-universal-vqe',
        liveMetric: true,
    },
    {
        icon: FileText,
        title: 'Паспорт довіри сполуки',
        description: 'П’ять окремих доказів (binding, ADMET, сертифікат, блокчейн-якір, опційно ab initio VQE) — в ОДНОМУ портативному PDF, готовому для регулятора чи інвестора.',
        metric: '1 клік',
        metricLabel: 'замість ручного зведення 5 окремих відповідей API',
        source: 'K-329',
        helpAnchor: 'compound-passport',
    },
    {
        icon: ShieldCheck,
        title: 'EU AI Act Стаття 9',
        description: 'Реальна оцінка відповідності й видача сертифіката (SHA-256 immutable hash) для кожного скринінгу — готує клієнта до перевірки, а не замінює її.',
        metric: '12+',
        metricLabel: 'перевірок Статті 9 та доменно-специфічних вимог',
        source: 'api/utils/eu_ai_act.py',
        helpAnchor: 'reports-compliance',
    },
    {
        icon: Link2,
        title: 'Blockchain-якір відтворюваності',
        description: 'Незмінний, датований запис результату на публічному блокчейні Polygon — реально задеплоєно, не концепція.',
        metric: 'Polygon Amoy',
        metricLabel: 'ReceiptRegistry, chain ID 80002 — реальний контракт',
        source: 'license_server/receipt_registry.py',
        helpAnchor: 'compound-passport',
    },
    {
        icon: Dna,
        title: 'Пряма інтеграція з AlphaFold і PubChem',
        description: 'Пошук білка живо звертається до AlphaFold DB (DeepMind + EMBL-EBI) через UniProt REST API за структурою й pLDDT-впевненістю; пошук сполуки — до реальної бази PubChem. Не власна копія бази — актуальні зовнішні джерела на кожен запит.',
        metric: '200М+ / 115М+',
        metricLabel: 'структур AlphaFold DB / сполук PubChem',
        source: 'api/utils/alphafold_client.py, живий UniProt+AlphaFold+PubChem запит',
        helpAnchor: 'ask-protein',
    },
    {
        icon: KeyRound,
        title: 'BYOK: власний ключ Claude, GPT чи Gemini',
        description: 'AI-Помічник працює на вашому власному LLM-ключі — Claude (Anthropic), GPT (OpenAI) або Gemini (Google). Ключ шифрується (AES-256), кожен виклик іде за ваш рахунок і ваш бюджет, не платформи.',
        metric: 'BYOK',
        metricLabel: 'Claude (Anthropic) · GPT (OpenAI) · Gemini (Google)',
        source: 'api/routes/lab_assistant.py, CREDENTIAL_ENCRYPTION_KEY (AES-256)',
        helpAnchor: 'assistant',
    },
];

export default function CapabilitiesGrid() {
    return (
        <section style={{ borderBottom: '1px solid var(--border)', background: 'var(--bg-void)' }}>
            <div style={{ maxWidth: '1180px', margin: '0 auto', padding: '3.5rem 1.5rem' }}>
                <div className="section-label" style={{ color: 'var(--cyan)', marginBottom: '0.6rem' }}>
                    ІНСТРУМЕНТИ З ВИМІРЯНОЮ КОРИСТЮ
                </div>
                <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '1.6rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 2rem' }}>
                    Не демо-функції — робочі можливості з числом і датою
                </h2>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1px', background: 'var(--border)', border: '1px solid var(--border)' }}>
                    {CAPABILITIES.map((cap) => {
                        const Icon = cap.icon;
                        return (
                            <div key={cap.title} style={{ background: 'var(--bg-panel)', padding: '1.5rem', display: 'flex', flexDirection: 'column' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                                    <div style={{ width: '28px', height: '28px', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--cyan-dim)', border: '1px solid var(--border)', flexShrink: 0 }}>
                                        <Icon size={14} style={{ color: 'var(--cyan)' }} />
                                    </div>
                                    <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '0.92rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                                        {cap.title}
                                    </h3>
                                </div>

                                <p style={{ fontFamily: 'var(--font-ui)', fontSize: '0.78rem', color: 'var(--text-secondary)', lineHeight: 1.55, margin: '0 0 1rem', flex: 1 }}>
                                    {cap.description}
                                </p>

                                <div className="panel-void" style={{ padding: '0.65rem 0.8rem', marginBottom: '0.6rem' }}>
                                    {cap.liveMetric ? (
                                        <ValidationBadgeInline />
                                    ) : (
                                        <>
                                            <div className="font-data" style={{ fontSize: '1.05rem', fontWeight: 700, color: 'var(--mint)' }}>
                                                {cap.metric}
                                            </div>
                                            <div style={{ fontFamily: 'var(--font-ui)', fontSize: '0.68rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>
                                                {cap.metricLabel}
                                            </div>
                                        </>
                                    )}
                                </div>

                                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-ghost)', letterSpacing: '0.02em' }}>
                                        {cap.source}
                                    </span>
                                    <HelpLink anchor={cap.helpAnchor} label="ДЕТАЛЬНІШЕ" />
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>
        </section>
    );
}
