'use client';

import { useEffect, useState } from 'react';
import { CreditCard, Download, Loader2, TrendingUp } from 'lucide-react';
import { BillingService, InvoiceItem, SubscriptionStatus } from '@/lib/services/billing-service';
import { HelpLink } from '@/components/HelpLink';

const PLAN_LABELS: Record<string, string> = {
    starter: 'STARTER', professional: 'PROFESSIONAL', enterprise: 'ENTERPRISE', unlimited: 'UNLIMITED',
};

function formatCents(cents: number, currency = 'usd') {
    return new Intl.NumberFormat('en-US', { style: 'currency', currency: currency.toUpperCase() }).format(cents / 100);
}
function formatDate(iso: string) {
    if (!iso) return '—';
    return new Date(iso).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
}

const PLAN_ACCENT: Record<string, string> = {
    starter: 'var(--cyan)', professional: 'var(--mint)', enterprise: 'var(--amber)', unlimited: 'var(--red)',
};

export default function BillingPage() {
    const [subscription, setSubscription] = useState<SubscriptionStatus | null>(null);
    const [invoices, setInvoices]   = useState<InvoiceItem[]>([]);
    const [plans, setPlans]         = useState<any[]>([]);
    const [trialDays, setTrialDays] = useState(14);
    const [loading, setLoading]     = useState(true);
    const [error, setError]         = useState('');
    const [upgrading, setUpgrading] = useState(false);
    const [cancelling, setCancelling] = useState(false);

    useEffect(() => {
        async function load() {
            try {
                const [sub, inv, plansRes] = await Promise.all([
                    BillingService.getSubscription().catch(() => null),
                    BillingService.getInvoices().catch(() => []),
                    BillingService.getPlans().catch(() => ({ plans: [], trial_days: 14 })),
                ]);
                setSubscription(sub);
                setInvoices(inv);
                setPlans(plansRes.plans || []);
                setTrialDays(plansRes.trial_days ?? 14);
            } catch (e: any) {
                setError(e?.response?.data?.detail || 'FAILED TO LOAD BILLING DATA');
            } finally { setLoading(false); }
        }
        load();
    }, []);

    async function handleUpgrade(plan: string) {
        setUpgrading(true);
        try {
            const session = await BillingService.upgradeSubscription({ new_plan: plan as any, billing_cycle: subscription?.billing_cycle || 'monthly' });
            // K-327 (19.09.2026, audit/findings/K.md K-323): an upgrade's
            // checkout_url is deliberately "" -- no Stripe redirect page
            // needed, the change is already applied server-side (real
            // Stripe path: proration + webhook; dev mode: applied
            // directly). `window.location.href = ""` gave the scientist
            // zero feedback that anything happened -- looked exactly like
            // the "план не змінюється" symptom that was reported.
            if (session.checkout_url) {
                window.location.href = session.checkout_url;
                return;
            }
            const sub = await BillingService.getSubscription().catch(() => null);
            setSubscription(sub);
            alert(`Plan switched to ${PLAN_LABELS[plan] || plan.toUpperCase()}.`);
        } catch (e: any) { alert(e?.response?.data?.detail || 'Upgrade failed'); }
        finally { setUpgrading(false); }
    }

    async function handleSubscribe(plan: string) {
        setUpgrading(true);
        try {
            const session = await BillingService.subscribe({ plan: plan as any, billing_cycle: 'monthly', success_url: `${window.location.origin}/onboarding?plan=${plan}`, cancel_url: `${window.location.origin}/billing?cancelled=1` });
            window.location.href = session.checkout_url;
        } catch (e: any) { alert(e?.response?.data?.detail || 'Subscribe failed'); }
        finally { setUpgrading(false); }
    }

    async function handleCancel() {
        if (!confirm('Cancel subscription at end of billing period?')) return;
        setCancelling(true);
        try {
            const res = await BillingService.cancelSubscription();
            alert(`Subscription will end on ${formatDate(res.access_until)}`);
            const sub = await BillingService.getSubscription().catch(() => null);
            setSubscription(sub);
        } catch (e: any) { alert(e?.response?.data?.detail || 'Cancel failed'); }
        finally { setCancelling(false); }
    }

    if (loading) {
        return (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '4rem', gap: '0.5rem' }}>
                <Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.15em' }}>LOADING BILLING DATA…</span>
            </div>
        );
    }

    const formatQubits = (n: number) => {
        if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(0)}B`;
        if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(0)}M`;
        if (n >= 1_000) return `${(n / 1_000).toFixed(0)}K`;
        return n.toLocaleString();
    };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>

            {/* Header */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <CreditCard size={14} style={{ color: 'var(--cyan)' }} />
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0 }}>BILLING & SUBSCRIPTION</h1>
                    <span style={{ marginLeft: 'auto' }}>
                        <HelpLink anchor="billing" />
                    </span>
                </div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                    MANAGE SUBSCRIPTION — INVOICES — PLAN UPGRADE
                </p>
            </div>

            {error && (
                <div style={{ background: 'rgba(239,68,68,0.06)', border: '1px solid var(--red)', padding: '0.6rem 0.875rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--red)', letterSpacing: '0.06em' }}>
                    {error}
                </div>
            )}

            {/* Current Plan */}
            {subscription ? (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: `3px solid ${PLAN_ACCENT[subscription.plan] || 'var(--cyan)'}`, padding: '1rem 1.125rem' }}>
                    <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
                        <div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                                <span style={{
                                    fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700,
                                    color: PLAN_ACCENT[subscription.plan] || 'var(--cyan)',
                                    letterSpacing: '0.06em',
                                }}>
                                    {PLAN_LABELS[subscription.plan] || subscription.plan.toUpperCase()}
                                </span>
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', border: '1px solid var(--mint)', color: 'var(--mint)', padding: '0.1rem 0.35rem', letterSpacing: '0.06em' }}>
                                    {subscription.status.toUpperCase()}
                                </span>
                            </div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>
                                {formatCents(subscription.amount, subscription.currency)}/{subscription.billing_cycle}
                            </div>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                                {[
                                    { label: 'NEXT BILLING', value: formatDate(subscription.current_period_end) },
                                    { label: 'QUBIT LIMIT', value: subscription.qubit_limit >= 5_000_000_000 ? '5 BILLION' : subscription.qubit_limit.toLocaleString() },
                                    { label: 'SESSIONS', value: String(subscription.session_limit) },
                                    { label: 'AUTO-RENEW', value: subscription.cancel_at_period_end ? 'CANCELS SOON' : 'ENABLED' },
                                ].map(({ label, value }) => (
                                    <div key={label}>
                                        <div className="section-label" style={{ marginBottom: '0.2rem' }}>{label}</div>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>{value}</div>
                                    </div>
                                ))}
                            </div>
                        </div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                            <button
                                onClick={() => handleUpgrade('enterprise')} disabled={upgrading}
                                style={{ padding: '0.5rem 1rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, letterSpacing: '0.06em', cursor: 'pointer', opacity: upgrading ? 0.5 : 1 }}
                            >
                                {upgrading ? <Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} /> : 'SWITCH PLAN'}
                            </button>
                            {!subscription.cancel_at_period_end && (
                                <button
                                    onClick={handleCancel} disabled={cancelling}
                                    style={{ padding: '0.5rem 1rem', background: 'transparent', border: '1px solid var(--red)', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, letterSpacing: '0.06em', cursor: 'pointer', opacity: cancelling ? 0.5 : 1 }}
                                >
                                    {cancelling ? 'CANCELLING…' : 'CANCEL SUBSCRIPTION'}
                                </button>
                            )}
                        </div>
                    </div>
                </div>
            ) : (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.5rem', textAlign: 'center' }}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>NO ACTIVE SUBSCRIPTION — CHOOSE A PLAN TO GET STARTED</div>
                </div>
            )}

            {/* Plan Comparison */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.875rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <TrendingUp size={11} style={{ color: 'var(--cyan)' }} />
                        <span className="section-label">AVAILABLE PLANS</span>
                    </div>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--mint)', border: '1px solid var(--mint)', padding: '0.1rem 0.4rem', letterSpacing: '0.06em' }}>
                        {trialDays} DAYS FREE TRIAL — NO CARD REQUIRED
                    </span>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
                    {plans.map((plan: any) => {
                        const isCurrent = subscription?.plan === plan.plan;
                        const wasmLimit: number = plan.wasm_limit ?? plan.qubit_limit;
                        const rustLimit: number = plan.rust_native_limit ?? 1023;
                        const accent = PLAN_ACCENT[plan.plan] || 'var(--text-dim)';
                        return (
                            <div
                                key={plan.plan}
                                style={{ background: 'var(--bg-void)', border: `1px solid ${isCurrent ? accent : 'var(--border)'}`, borderTop: `3px solid ${accent}`, padding: '0.75rem' }}
                            >
                                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: accent, letterSpacing: '0.06em' }}>
                                        {plan.plan.toUpperCase()}
                                    </span>
                                    {isCurrent && (
                                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: accent, border: `1px solid ${accent}`, padding: '0.1rem 0.3rem', letterSpacing: '0.06em' }}>CURRENT</span>
                                    )}
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.3rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.02em', marginBottom: '0.2rem' }}>
                                    {formatCents(plan.price_monthly * 100)}<span style={{ fontSize: '0.55rem', color: 'var(--text-dim)' }}>/mo</span>
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>
                                    {formatCents(plan.price_annual * 100)}/yr (SAVE 17%)
                                </div>

                                <div style={{ background: 'rgba(0,240,255,0.04)', border: '1px solid var(--border)', padding: '0.4rem 0.5rem', marginBottom: '0.4rem' }}>
                                    <div className="section-label" style={{ marginBottom: '0.15rem' }}>RUST NATIVE</div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--cyan)' }}>≤ {formatQubits(rustLimit)} QUBITS</div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)' }}>91-160М ОП/СЕК (1-53 куб.) · 1.35МЛРД (fill, 54+) · O(1)</div>
                                </div>
                                <div style={{ background: 'rgba(0,255,133,0.04)', border: '1px solid var(--border)', padding: '0.4rem 0.5rem', marginBottom: '0.6rem' }}>
                                    <div className="section-label" style={{ marginBottom: '0.15rem' }}>WASM LOG-SCALAR</div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--mint)' }}>≤ {formatQubits(wasmLimit)} QUBITS</div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)' }}>150M OPS/SEC · LARGE-SCALE</div>
                                </div>

                                {isCurrent ? (
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: accent, textAlign: 'center', padding: '0.35rem 0', letterSpacing: '0.06em' }}>✓ ACTIVE PLAN</div>
                                ) : (
                                    <button
                                        onClick={() => subscription ? handleUpgrade(plan.plan) : handleSubscribe(plan.plan)}
                                        disabled={upgrading}
                                        style={{ width: '100%', padding: '0.45rem', background: 'transparent', border: `1px solid ${accent}`, color: accent, fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, letterSpacing: '0.06em', cursor: 'pointer', opacity: upgrading ? 0.5 : 1 }}
                                    >
                                        {upgrading ? <Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} /> : (subscription ? 'SWITCH PLAN' : `START ${trialDays}-DAY TRIAL`)}
                                    </button>
                                )}
                            </div>
                        );
                    })}
                </div>

                {/* Unlimited / Custom */}
                <div style={{ marginTop: '0.75rem', border: '1px dashed var(--border)', padding: '0.875rem 1rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
                    <div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--amber)', letterSpacing: '0.06em', marginBottom: '0.3rem' }}>UNLIMITED / CUSTOM CONTRACT</div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', lineHeight: 1.6, maxWidth: '480px' }}>
                            FULL RUST NATIVE + WASM UNLIMITED (≤5B QUBITS) · SOVEREIGN MODE · AQPU RING · COALITION 15 AGENTS · AIR-GAP DEPLOYMENT · SLA GUARANTEE
                        </div>
                    </div>
                    <a
                        href="mailto:contracts@realityforge.ai"
                        style={{ padding: '0.5rem 1rem', border: '1px solid var(--amber)', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, letterSpacing: '0.06em', textDecoration: 'none', whiteSpace: 'nowrap' }}
                    >
                        CONTACT US →
                    </a>
                </div>
            </div>

            {/* Invoice History -- 2026-09-19 (партнер): а client with no
                subscription and no invoices has nothing to show here yet;
                an empty "NO INVOICES YET" panel before a first purchase
                is noise, not information. Real content (subscription OR
                actual invoices) is required for this block to render. */}
            {(subscription || invoices.length > 0) && (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                    <Download size={11} style={{ color: 'var(--cyan)' }} />
                    <span className="section-label">INVOICE HISTORY</span>
                </div>

                {invoices.length === 0 ? (
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em', padding: '0.5rem 0' }}>NO INVOICES YET</div>
                ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
                        {invoices.map((inv, idx) => {
                            const statusColor = inv.status === 'paid' ? 'var(--mint)' : inv.status === 'failed' ? 'var(--red)' : 'var(--amber)';
                            return (
                                <div key={inv.invoice_id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.6rem 0.5rem', borderBottom: idx < invoices.length - 1 ? '1px solid var(--border)' : 'none', flexWrap: 'wrap', gap: '0.5rem' }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                                        <div>
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                                                {PLAN_LABELS[subscription?.plan || ''] || 'PLAN'} — SUBSCRIPTION
                                            </div>
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>
                                                {inv.invoice_id} · {formatDate(inv.created_at)}
                                            </div>
                                        </div>
                                    </div>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                                        <div style={{ textAlign: 'right' }}>
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                                                {formatCents(inv.amount, inv.currency)}
                                            </div>
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: statusColor, letterSpacing: '0.06em' }}>
                                                {inv.status.toUpperCase()}
                                            </div>
                                        </div>
                                        {inv.pdf_url ? (
                                            <a
                                                href={inv.pdf_url} target="_blank" rel="noopener noreferrer"
                                                style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.35rem 0.6rem', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.04em', textDecoration: 'none' }}
                                            >
                                                <Download size={10} /> PDF
                                            </a>
                                        ) : (
                                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.35rem 0.6rem', border: '1px solid var(--border)', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', opacity: 0.4 }}>
                                                <Download size={10} /> PDF
                                            </div>
                                        )}
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                )}
            </div>
            )}
        </div>
    );
}
