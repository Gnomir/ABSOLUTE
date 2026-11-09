'use client';

import { useEffect, useState, useCallback } from 'react';
import {
    Zap, TrendingUp, Clock, Gift, Loader2, AlertTriangle,
    CheckCircle, ChevronRight, RefreshCw, Package,
} from 'lucide-react';
import { HelpLink } from '@/components/HelpLink';

// ─── Types ────────────────────────────────────────────────────────────────────

interface CreditPackage {
    id: string;
    name: string;
    credits: number;
    price_usd: number;
    price_per_call_usd: number;
    validity_days: number;
    best_for: string | null;
    stripe_price_id: string | null;
}

interface BalanceData {
    balance: number;
    estimated_calls_remaining: number;
    low_balance_warning: boolean;
}

interface LedgerEntry {
    id: string;
    amount: number;
    balance_after: number;
    type: string;
    package: string | null;
    endpoint: string | null;
    timestamp: string | null;
}

interface EstimateResult {
    estimated_calls: number;
    recommended_package: string;
    estimated_cost_usd: number | null;
    alternatives: Array<{
        package: string;
        surplus_calls?: number;
        shortage_calls?: number;
        suggestion?: string;
        valid_months?: number;
    }>;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function authHeader(): Record<string, string> {
    const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') : null;
    return token ? { Authorization: `Bearer ${token}` } : {};
}

async function apiFetch<T>(path: string, opts: RequestInit = {}): Promise<T> {
    const res = await fetch(`/api/v1${path}`, {
        ...opts,
        headers: { 'Content-Type': 'application/json', ...authHeader(), ...(opts.headers || {}) },
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || res.statusText);
    }
    return res.json();
}

function fmtNum(n: number) {
    if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
    if (n >= 1_000) return `${(n / 1_000).toFixed(0)}K`;
    return n.toLocaleString();
}

function fmtDate(iso: string | null) {
    if (!iso) return '—';
    return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

const OP_LABEL: Record<string, string> = {
    purchase: 'Покупка',
    api_call: 'Виклик API',
    admin_grant: 'Нарахування адміном',
    promo: 'Промокод',
    refund: 'Повернення',
    expiry: 'Закінчення терміну',
    subscription_grant: 'Підписка',
};

// ─── Sub-components ───────────────────────────────────────────────────────────

function BalanceCard({ data, onRefresh }: { data: BalanceData; onRefresh: () => void }) {
    const pct = Math.min(100, Math.round((data.balance / 10_000) * 100));
    const barColor = data.low_balance_warning ? 'var(--red)' : data.balance > 5000 ? 'var(--mint)' : 'var(--amber)';

    return (
        <div style={{ background: 'var(--bg-panel)', border: `1px solid ${data.low_balance_warning ? 'var(--red)' : 'var(--border)'}`, borderLeft: `3px solid ${barColor}`, padding: '1rem 1.125rem' }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.2rem' }}>
                        <Zap size={14} style={{ color: barColor }} />
                        <span className="section-label">БАЛАНС QUANTUM CREDITS</span>
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '2rem', fontWeight: 700, color: barColor, letterSpacing: '0.04em' }}>
                        {fmtNum(data.balance)}
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.06em', marginTop: '0.2rem' }}>
                        ≈ {fmtNum(data.estimated_calls_remaining)} ЗАЛИШИЛОСЯ ВИКЛИКІВ API
                    </div>
                </div>
                <button onClick={onRefresh} style={{ background: 'transparent', border: '1px solid var(--border)', padding: '0.35rem', cursor: 'pointer', color: 'var(--text-dim)', display: 'flex', alignItems: 'center' }}>
                    <RefreshCw size={11} />
                </button>
            </div>

            {/* Progress bar */}
            <div style={{ height: '3px', background: 'var(--bg-void)', borderRadius: '1px', overflow: 'hidden', marginBottom: '0.5rem' }}>
                <div style={{ height: '100%', width: `${pct}%`, background: barColor, transition: 'width 0.4s ease' }} />
            </div>

            {data.low_balance_warning && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.4rem 0.6rem' }}>
                    <AlertTriangle size={11} style={{ color: 'var(--red)', flexShrink: 0 }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--red)', letterSpacing: '0.06em' }}>
                        НИЗЬКИЙ БАЛАНС — ПРИДБАЙТЕ КРЕДИТИ, ЩОБ ПРОДОВЖИТИ КОРИСТУВАТИСЯ API
                    </span>
                </div>
            )}
        </div>
    );
}


function PackageCard({ pkg, onPurchase, purchasing }: { pkg: CreditPackage; onPurchase: (id: string) => void; purchasing: string | null }) {
    const isBuying = purchasing === pkg.id;
    const accentColors: Record<string, string> = {
        micro: 'var(--text-dim)',
        starter: 'var(--cyan)',
        growth: 'var(--mint)',
        scale: 'var(--amber)',
    };
    const accent = accentColors[pkg.id] || 'var(--cyan)';

    return (
        <div style={{ background: 'var(--bg-panel)', border: `1px solid var(--border)`, borderTop: `3px solid ${accent}`, padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: accent, letterSpacing: '0.06em' }}>
                    {pkg.name.toUpperCase()}
                </span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em' }}>
                    ${pkg.price_usd.toLocaleString()}
                </span>
            </div>

            <div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: accent }}>
                    {fmtNum(pkg.credits)}
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                    QUANTUM CREDITS — {fmtNum(pkg.credits)} ВИКЛИКІВ API
                </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.4rem' }}>
                {[
                    { label: 'ЦІНА / ВИКЛИК', value: `$${pkg.price_per_call_usd.toFixed(3)}` },
                    { label: 'ТЕРМІН ДІЇ', value: `${pkg.validity_days}д` },
                ].map(({ label, value }) => (
                    <div key={label}>
                        <div className="section-label" style={{ marginBottom: '0.1rem' }}>{label}</div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>{value}</div>
                    </div>
                ))}
            </div>

            {pkg.best_for && (
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.04em', borderTop: '1px solid var(--border)', paddingTop: '0.5rem' }}>
                    {pkg.best_for}
                </div>
            )}

            <button
                onClick={() => onPurchase(pkg.id)}
                disabled={!!purchasing}
                style={{
                    padding: '0.6rem', background: 'transparent', border: `1px solid ${accent}`,
                    color: accent, fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700,
                    letterSpacing: '0.06em', cursor: purchasing ? 'not-allowed' : 'pointer',
                    opacity: purchasing && !isBuying ? 0.4 : 1,
                    display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem',
                }}
            >
                {isBuying ? (
                    <><Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} /> ОБРОБКА…</>
                ) : (
                    <>КУПИТИ {pkg.name.toUpperCase()} <ChevronRight size={11} /></>
                )}
            </button>
        </div>
    );
}

// 2026-09-19 (партнер): "той блок що правий пустий, у ньому розмістити
// коротко але з повним розумінням. Визначити користувачу, як і що він
// отримає!" -- balance card used to stretch full-width with empty space
// beside it; this fills that space with what a credit actually is,
// grounded in the real deduction logic (api/utils/credit_manager.py::
// deduct_credit() -- always exactly 1 QC, regardless of endpoint or
// query complexity; api/routes/_engine_shared.py -- credits are the
// pay-as-you-go path used only when no subscription plan is active,
// deducted before compute runs so a failed deduction (402) never
// charges for a query that didn't happen).
function CreditsExplainer() {
    const rows: { label: string; text: string }[] = [
        {
            label: '1 CREDIT = 1 ВИКЛИК',
            text: 'Списується рівно 1 QC за будь-який виклик API — скринінг, ADMET, VQE, згортання білка, геноміка, пошук сполуки чи білка. Складність запиту на ціну не впливає.',
        },
        {
            label: 'ЯКЩО У ВАС Є ПІДПИСКА',
            text: 'Credits — це pay-as-you-go шлях без підписки. Коли активний тарифний план (Оплата → Підписка), використовується його ліміт, а не баланс credits.',
        },
        {
            label: 'КОЛИ САМЕ СПИСУЄТЬСЯ',
            text: 'Атомарно, до початку обчислення. Якщо балансу не вистачає — запит одразу відхиляється (402), обчислення не запускається, тож оплата за невдалий виклик неможлива.',
        },
        {
            label: 'ТЕРМІН ДІЇ',
            text: 'Прив’язаний до придбаного пакета (колонка ТЕРМІН ДІЇ нижче), не до самого балансу — придбані credits не згорають одразу після одного невикористаного пакета.',
        },
    ];
    return (
        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem 1.125rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <span className="section-label">ЩО ВИ ОТРИМУЄТЕ</span>
            {rows.map(r => (
                <div key={r.label}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--cyan)', letterSpacing: '0.06em', marginBottom: '0.2rem' }}>
                        {r.label}
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', lineHeight: 1.55 }}>
                        {r.text}
                    </div>
                </div>
            ))}
        </div>
    );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function CreditsPage() {
    const [tab, setTab] = useState<'packages' | 'history' | 'estimate' | 'promo'>('packages');
    const [balance, setBalance] = useState<BalanceData | null>(null);
    const [packages, setPackages] = useState<CreditPackage[]>([]);
    const [history, setHistory] = useState<LedgerEntry[]>([]);
    const [historyPage, setHistoryPage] = useState(0);
    const [historyTotal, setHistoryTotal] = useState(0);
    const [estimate, setEstimate] = useState<EstimateResult | null>(null);
    const [loadingBalance, setLoadingBalance] = useState(true);
    const [loadingPkgs, setLoadingPkgs] = useState(true);
    const [loadingHistory, setLoadingHistory] = useState(false);
    const [purchasing, setPurchasing] = useState<string | null>(null);
    const [purchaseMsg, setPurchaseMsg] = useState('');
    const [promoCode, setPromoCode] = useState('');
    const [promoResult, setPromoResult] = useState('');
    const [promoError, setPromoError] = useState('');
    const [redeemingPromo, setRedeemingPromo] = useState(false);
    const [callsPerDay, setCallsPerDay] = useState(100);
    const [days, setDays] = useState(30);
    const [estimating, setEstimating] = useState(false);

    const loadBalance = useCallback(async () => {
        setLoadingBalance(true);
        try {
            const data = await apiFetch<BalanceData>('/billing/credits/balance');
            setBalance(data);
        } catch {
            setBalance({ balance: 0, estimated_calls_remaining: 0, low_balance_warning: false });
        } finally { setLoadingBalance(false); }
    }, []);

    useEffect(() => {
        async function init() {
            const [pkgs] = await Promise.all([
                apiFetch<{ packages: CreditPackage[] }>('/billing/credits/packages').catch(() => ({ packages: [] })),
                loadBalance(),
            ]);
            setPackages(pkgs.packages);
            setLoadingPkgs(false);
        }
        init();
    }, [loadBalance]);

    useEffect(() => {
        if (tab !== 'history') return;
        setLoadingHistory(true);
        apiFetch<{ transactions: LedgerEntry[]; total: number; page: number }>(`/billing/credits/history?page=${historyPage}&page_size=20`)
            .then(d => { setHistory(d.transactions ?? []); setHistoryTotal(d.total ?? 0); })
            .catch(() => { setHistory([]); setHistoryTotal(0); })
            .finally(() => setLoadingHistory(false));
    }, [tab, historyPage]);

    async function handlePurchase(packageId: string) {
        setPurchasing(packageId);
        setPurchaseMsg('');
        try {
            const res = await apiFetch<{ credits_added: number; new_balance: number; license_key: string; mode?: string }>('/billing/credits/purchase', {
                method: 'POST',
                body: JSON.stringify({ package_id: packageId }),
            });
            setPurchaseMsg(`✓ Додано ${fmtNum(res.credits_added)} кредитів. Новий баланс: ${fmtNum(res.new_balance)}. Ключ: ${res.license_key}`);
            loadBalance();
        } catch (e: any) {
            setPurchaseMsg(`Помилка: ${e.message}`);
        } finally { setPurchasing(null); }
    }

    async function handlePromo() {
        if (!promoCode.trim()) return;
        setRedeemingPromo(true);
        setPromoResult('');
        setPromoError('');
        try {
            const res = await apiFetch<{ credits_added: number; new_balance: number }>('/billing/credits/promo', {
                method: 'POST',
                body: JSON.stringify({ code: promoCode.trim() }),
            });
            setPromoResult(`✓ Додано ${fmtNum(res.credits_added)} кредитів! Новий баланс: ${fmtNum(res.new_balance)}.`);
            setPromoCode('');
            loadBalance();
        } catch (e: any) {
            setPromoError(e.message);
        } finally { setRedeemingPromo(false); }
    }

    async function handleEstimate() {
        setEstimating(true);
        try {
            const res = await apiFetch<EstimateResult>(`/billing/credits/estimate?calls_per_day=${callsPerDay}&days=${days}`);
            setEstimate(res);
        } catch { setEstimate(null); }
        finally { setEstimating(false); }
    }

    const TABS = [
        { id: 'packages', label: 'ПАКЕТИ', icon: Package },
        { id: 'history',  label: 'ІСТОРІЯ',  icon: Clock },
        { id: 'estimate', label: 'РОЗРАХУНОК',  icon: TrendingUp },
        { id: 'promo',    label: 'ПРОМОКОД',    icon: Gift },
    ] as const;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>

            {/* Header */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Zap size={14} style={{ color: 'var(--cyan)' }} />
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0 }}>
                        QUANTUM CREDITS — КРЕДИТИ
                    </h1>
                    <span style={{ marginLeft: 'auto' }}>
                        <HelpLink anchor="billing-credits" />
                    </span>
                </div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                    1 QC = 1 ВИКЛИК API — PAY-AS-YOU-GO — АТОМАРНЕ СПИСАННЯ — ПІДПИСКА НЕ ПОТРІБНА
                </p>
            </div>

            {/* Balance -- split into 2 blocks (2026-09-19, партнер): the
                balance card used to stretch full-width with an empty
                right half; now paired with a real explainer instead. */}
            {loadingBalance ? (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Loader2 size={13} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>ЗАВАНТАЖЕННЯ БАЛАНСУ…</span>
                </div>
            ) : balance ? (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '0.75rem', alignItems: 'stretch' }}>
                    <BalanceCard data={balance} onRefresh={loadBalance} />
                    <CreditsExplainer />
                </div>
            ) : null}

            {/* Purchase success/error */}
            {purchaseMsg && (
                <div style={{ background: purchaseMsg.startsWith('Помилка') ? 'rgba(239,68,68,0.07)' : 'rgba(16,185,129,0.07)', border: `1px solid ${purchaseMsg.startsWith('Помилка') ? 'var(--red)' : 'var(--mint)'}`, padding: '0.6rem 0.875rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: purchaseMsg.startsWith('Помилка') ? 'var(--red)' : 'var(--mint)', letterSpacing: '0.04em', wordBreak: 'break-all' }}>
                    {purchaseMsg}
                </div>
            )}

            {/* Tabs */}
            <div style={{ display: 'flex', borderBottom: '1px solid var(--border)' }}>
                {TABS.map(({ id, label, icon: Icon }) => (
                    <button
                        key={id}
                        onClick={() => setTab(id)}
                        style={{
                            padding: '0.5rem 0.875rem', background: 'transparent',
                            border: 'none', borderBottom: tab === id ? '2px solid var(--cyan)' : '2px solid transparent',
                            color: tab === id ? 'var(--cyan)' : 'var(--text-dim)',
                            fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700,
                            letterSpacing: '0.08em', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem',
                        }}
                    >
                        <Icon size={11} /> {label}
                    </button>
                ))}
            </div>

            {/* Tab: Packages */}
            {tab === 'packages' && (
                <div>
                    {loadingPkgs ? (
                        <div style={{ padding: '2rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ ПАКЕТІВ…</div>
                    ) : (
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: '0.75rem' }}>
                            {packages.map(pkg => (
                                <PackageCard key={pkg.id} pkg={pkg} onPurchase={handlePurchase} purchasing={purchasing} />
                            ))}
                        </div>
                    )}
                    <div style={{ marginTop: '0.875rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.04em', lineHeight: '1.6' }}>
                        * Кредити списуються по 1 за виклик API. Невикористані кредити не згорають до закінчення терміну дії.
                        У dev-режимі реальна оплата не обробляється.
                    </div>
                </div>
            )}

            {/* Tab: History */}
            {tab === 'history' && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)' }}>
                    {loadingHistory ? (
                        <div style={{ padding: '2rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem' }}>
                            <Loader2 size={12} style={{ animation: 'spin 1s linear infinite' }} /> ЗАВАНТАЖЕННЯ…
                        </div>
                    ) : history.length === 0 ? (
                        <div style={{ padding: '2rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                            ЩЕ НЕМАЄ ТРАНЗАКЦІЙ З КРЕДИТАМИ
                        </div>
                    ) : (
                        <>
                            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                                <thead>
                                    <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                        {['ДАТА', 'ТИП', 'СУМА', 'БАЛАНС ПІСЛЯ', 'ЕНДПОІНТ'].map(h => (
                                            <th key={h} style={{ padding: '0.5rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textAlign: 'left', fontWeight: 600 }}>{h}</th>
                                        ))}
                                    </tr>
                                </thead>
                                <tbody>
                                    {history.map((entry, i) => (
                                        <tr key={entry.id} style={{ borderBottom: '1px solid var(--border)', background: i % 2 === 0 ? 'transparent' : 'rgba(255,255,255,0.01)' }}>
                                            <td style={{ padding: '0.45rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{fmtDate(entry.timestamp)}</td>
                                            <td style={{ padding: '0.45rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: entry.amount > 0 ? 'var(--mint)' : 'var(--text-primary)' }}>
                                                {OP_LABEL[entry.type] || entry.type}
                                            </td>
                                            <td style={{ padding: '0.45rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: entry.amount > 0 ? 'var(--mint)' : 'var(--red)' }}>
                                                {entry.amount > 0 ? '+' : ''}{entry.amount.toLocaleString()}
                                            </td>
                                            <td style={{ padding: '0.45rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-primary)' }}>
                                                {entry.balance_after.toLocaleString()}
                                            </td>
                                            <td style={{ padding: '0.45rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                                {entry.endpoint || entry.package || '—'}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>

                            {/* Pagination */}
                            {historyTotal > 20 && (
                                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.6rem 0.75rem', borderTop: '1px solid var(--border)' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                                        ПОКАЗАНО {historyPage * 20 + 1}–{Math.min((historyPage + 1) * 20, historyTotal)} З {historyTotal}
                                    </span>
                                    <div style={{ display: 'flex', gap: '0.4rem' }}>
                                        <button onClick={() => setHistoryPage(p => Math.max(0, p - 1))} disabled={historyPage === 0} style={{ padding: '0.3rem 0.6rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', cursor: 'pointer', opacity: historyPage === 0 ? 0.4 : 1 }}>НАЗАД</button>
                                        <button onClick={() => setHistoryPage(p => p + 1)} disabled={(historyPage + 1) * 20 >= historyTotal} style={{ padding: '0.3rem 0.6rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', cursor: 'pointer', opacity: (historyPage + 1) * 20 >= historyTotal ? 0.4 : 1 }}>ДАЛІ</button>
                                    </div>
                                </div>
                            )}
                        </>
                    )}
                </div>
            )}

            {/* Tab: Estimate */}
            {tab === 'estimate' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
                        <div className="section-label" style={{ marginBottom: '0.75rem' }}>КАЛЬКУЛЯТОР БЮДЖЕТУ</div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
                            {[
                                { label: 'ВИКЛИКІВ НА ДЕНЬ', value: callsPerDay, set: setCallsPerDay, min: 1, max: 10_000_000 },
                                { label: 'КІЛЬКІСТЬ ДНІВ', value: days, set: setDays, min: 1, max: 365 },
                            ].map(({ label, value, set, min, max }) => (
                                <div key={label}>
                                    <div className="section-label" style={{ marginBottom: '0.35rem' }}>{label}</div>
                                    <input
                                        type="number" value={value} min={min} max={max}
                                        onChange={e => set(Math.max(min, Math.min(max, Number(e.target.value))))}
                                        style={{ width: '100%', background: 'var(--bg-void)', border: '1px solid var(--border)', color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.75rem', padding: '0.4rem 0.6rem', outline: 'none', boxSizing: 'border-box' }}
                                    />
                                </div>
                            ))}
                        </div>
                        <button
                            onClick={handleEstimate} disabled={estimating}
                            style={{ padding: '0.55rem 1.25rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, letterSpacing: '0.06em', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.4rem', opacity: estimating ? 0.5 : 1 }}
                        >
                            {estimating ? <Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} /> : <TrendingUp size={11} />}
                            РОЗРАХУВАТИ
                        </button>
                    </div>

                    {estimate && (
                        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem', marginBottom: '0.875rem' }}>
                                {[
                                    { label: 'ВСЬОГО ВИКЛИКІВ', value: fmtNum(estimate.estimated_calls) },
                                    { label: 'РЕКОМЕНДОВАНО', value: estimate.recommended_package.toUpperCase() },
                                    { label: 'ОРІЄНТОВНА ВАРТІСТЬ', value: estimate.estimated_cost_usd != null ? `$${estimate.estimated_cost_usd.toLocaleString()}` : 'Зв\'яжіться з відділом продажів' },
                                ].map(({ label, value }) => (
                                    <div key={label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
                                        <div className="section-label" style={{ marginBottom: '0.3rem' }}>{label}</div>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--cyan)' }}>{value}</div>
                                    </div>
                                ))}
                            </div>

                            <div className="section-label" style={{ marginBottom: '0.5rem' }}>РОЗБИВКА ПО ПАКЕТАХ</div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                                {estimate.alternatives.map(alt => (
                                    <div key={alt.package} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.45rem 0.6rem', background: alt.package === estimate.recommended_package ? 'rgba(0,230,255,0.05)' : 'transparent', border: `1px solid ${alt.package === estimate.recommended_package ? 'var(--cyan)' : 'var(--border)'}` }}>
                                        {alt.package === estimate.recommended_package && <CheckCircle size={11} style={{ color: 'var(--mint)', flexShrink: 0 }} />}
                                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', fontWeight: 700, minWidth: '60px' }}>{alt.package.toUpperCase()}</span>
                                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                            {alt.surplus_calls != null
                                                ? `+${fmtNum(alt.surplus_calls)} надлишок — дійсний ${alt.valid_months}міс`
                                                : alt.suggestion
                                            }
                                        </span>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* Tab: Promo */}
            {tab === 'promo' && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.875rem' }}>
                        <Gift size={12} style={{ color: 'var(--amber)' }} />
                        <span className="section-label">АКТИВУВАТИ ПРОМОКОД</span>
                    </div>

                    <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.75rem' }}>
                        <input
                            type="text" value={promoCode}
                            onChange={e => setPromoCode(e.target.value.toUpperCase())}
                            placeholder="ВВЕДІТЬ КОД…"
                            onKeyDown={e => e.key === 'Enter' && handlePromo()}
                            style={{ flex: 1, background: 'var(--bg-void)', border: '1px solid var(--border)', color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.75rem', padding: '0.5rem 0.75rem', outline: 'none', letterSpacing: '0.06em' }}
                        />
                        <button
                            onClick={handlePromo} disabled={redeemingPromo || !promoCode.trim()}
                            style={{ padding: '0.5rem 1rem', background: 'transparent', border: '1px solid var(--amber)', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, letterSpacing: '0.06em', cursor: 'pointer', opacity: redeemingPromo || !promoCode.trim() ? 0.5 : 1, whiteSpace: 'nowrap' }}
                        >
                            {redeemingPromo ? <Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} /> : 'АКТИВУВАТИ'}
                        </button>
                    </div>

                    {promoResult && (
                        <div style={{ background: 'rgba(16,185,129,0.08)', border: '1px solid var(--mint)', padding: '0.6rem 0.875rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--mint)', letterSpacing: '0.04em' }}>
                            {promoResult}
                        </div>
                    )}
                    {promoError && (
                        <div style={{ background: 'rgba(239,68,68,0.07)', border: '1px solid var(--red)', padding: '0.6rem 0.875rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--red)', letterSpacing: '0.04em' }}>
                            {promoError}
                        </div>
                    )}

                    <div style={{ marginTop: '1rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.04em', lineHeight: '1.6' }}>
                        Промокоди не чутливі до регістру й одноразові, якщо не вказано інше.
                        Зверніться в підтримку, щоб отримати промокод для вашого випадку.
                    </div>
                </div>
            )}
        </div>
    );
}
