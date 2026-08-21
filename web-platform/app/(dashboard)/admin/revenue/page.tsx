'use client';

import apiClient from '@/lib/api-client';
import {
    CreditCard,
    DollarSign,
    Download,
    TrendingDown,
    TrendingUp,
} from 'lucide-react';
import { useEffect, useState } from 'react';

interface Subscription {
    subscription_id: string;
    user_id: string;
    plan: string;
    status: string;
    billing_cycle: string;
    amount_cents: number;
    created_at: string;
    current_period_end: string;
}

interface RevenueStats {
    total_invoices: number;
    paid_invoices: number;
    total_revenue_cents: number | null;
    avg_invoice_cents: number | null;
}

const PLAN_COLOR: Record<string, string> = {
    starter: 'var(--text-dim)',
    professional: 'var(--cyan)',
    enterprise: 'var(--mint)',
    unlimited: 'var(--amber)',
};

const STATUS_COLOR: Record<string, string> = {
    active: 'var(--mint)',
    cancelled: 'var(--red)',
    past_due: 'var(--amber)',
    trialing: 'var(--cyan)',
};

const S = {
    panel: {
        background: 'var(--bg-panel)',
        border: '1px solid var(--border)',
        fontFamily: 'var(--font-mono)',
    } as React.CSSProperties,
    select: {
        background: 'var(--bg-void)',
        border: '1px solid var(--border)',
        color: 'var(--text-primary)',
        fontFamily: 'var(--font-mono)',
        padding: '7px 12px',
        fontSize: '12px',
        outline: 'none',
    } as React.CSSProperties,
    th: {
        color: 'var(--text-dim)',
        fontSize: '10px',
        textTransform: 'uppercase' as const,
        letterSpacing: '0.1em',
        fontFamily: 'var(--font-mono)',
        padding: '8px 12px',
        textAlign: 'left' as const,
        borderBottom: '1px solid var(--border)',
        background: 'var(--bg-void)',
    } as React.CSSProperties,
    td: {
        color: 'var(--text-primary)',
        fontSize: '12px',
        fontFamily: 'var(--font-mono)',
        padding: '8px 12px',
        borderBottom: '1px solid var(--border)',
    } as React.CSSProperties,
};

export default function AdminRevenue() {
    const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
    const [stats, setStats] = useState<RevenueStats | null>(null);
    const [loading, setLoading] = useState(true);
    const [statusFilter, setStatusFilter] = useState('');
    const [selectedPlan, setSelectedPlan] = useState<string | null>(null);

    const fetchData = async () => {
        try {
            setLoading(true);
            const [statsRes, subsRes] = await Promise.allSettled([
                apiClient.get('/admin/billing/revenue'),
                apiClient.get(`/admin/subscriptions${statusFilter ? `?status_filter=${statusFilter}` : ''}`),
            ]);
            if (statsRes.status === 'fulfilled') setStats(statsRes.value.data);
            if (subsRes.status === 'fulfilled') setSubscriptions(subsRes.value.data);
        } catch (error) {
            console.error('Failed to fetch revenue data:', error);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchData();
    }, [statusFilter]);

    const formatCurrency = (cents: number) =>
        new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);

    const planDistribution = subscriptions.reduce((acc, sub) => {
        acc[sub.plan] = (acc[sub.plan] || 0) + 1;
        return acc;
    }, {} as Record<string, number>);

    const revenueByPlan = subscriptions
        .filter(sub => sub.status === 'active')
        .reduce((acc, sub) => {
            acc[sub.plan] = (acc[sub.plan] || 0) + sub.amount_cents;
            return acc;
        }, {} as Record<string, number>);

    const totalMonthlyRevenue = subscriptions
        .filter(sub => sub.status === 'active' && sub.billing_cycle === 'monthly')
        .reduce((sum, sub) => sum + sub.amount_cents, 0);

    const filteredSubscriptions = selectedPlan
        ? subscriptions.filter(sub => sub.plan === selectedPlan)
        : subscriptions;

    const handleExportCSV = () => {
        const headers = ['subscription_id', 'user_id', 'plan', 'status', 'billing_cycle', 'amount_usd', 'created_at', 'current_period_end'];
        const rows = subscriptions.map(s => [
            s.subscription_id, s.user_id, s.plan, s.status, s.billing_cycle,
            (s.amount_cents / 100).toFixed(2), s.created_at, s.current_period_end,
        ]);
        const csv = [headers, ...rows].map(r => r.join(',')).join('\n');
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `subscriptions_${new Date().toISOString().slice(0, 10)}.csv`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
    };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20, fontFamily: 'var(--font-mono)' }}>
            {/* Header */}
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div>
                    <h1 style={{ color: 'var(--cyan)', fontSize: 20, textTransform: 'uppercase', letterSpacing: '0.15em', margin: 0 }}>REVENUE ANALYTICS</h1>
                    <p style={{ color: 'var(--text-dim)', fontSize: 12, marginTop: 4 }}>View detailed revenue and billing data</p>
                </div>
                <button
                    onClick={handleExportCSV}
                    style={{ display: 'flex', alignItems: 'center', gap: 8, background: 'var(--bg-void)', border: '1px solid var(--cyan)', color: 'var(--cyan)', padding: '8px 16px', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase', letterSpacing: '0.08em' }}
                >
                    <Download size={14} /> EXPORT CSV
                </button>
            </div>

            {/* Stats Grid */}
            {stats && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
                    {[
                        { icon: <DollarSign size={18} style={{ color: 'var(--mint)' }} />, val: stats.total_revenue_cents ? formatCurrency(stats.total_revenue_cents) : '$0.00', label: 'TOTAL REVENUE' },
                        { icon: <CreditCard size={18} style={{ color: 'var(--cyan)' }} />, val: stats.paid_invoices, label: 'PAID INVOICES' },
                        { icon: <TrendingUp size={18} style={{ color: 'var(--mint)' }} />, val: formatCurrency(totalMonthlyRevenue), label: 'MONTHLY RECURRING' },
                        { icon: <TrendingDown size={18} style={{ color: 'var(--amber)' }} />, val: stats.avg_invoice_cents ? formatCurrency(stats.avg_invoice_cents) : '$0.00', label: 'AVG INVOICE' },
                    ].map(({ icon, val, label }) => (
                        <div key={label} style={{ ...S.panel, padding: 16 }}>
                            <div style={{ marginBottom: 10 }}>{icon}</div>
                            <div style={{ color: 'var(--text-primary)', fontSize: 20, marginBottom: 4 }}>{val}</div>
                            <div style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.08em' }}>{label}</div>
                        </div>
                    ))}
                </div>
            )}

            {/* Plan Distribution */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                {/* Subscribers by Plan */}
                <div style={{ ...S.panel, padding: 16 }}>
                    <h3 style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', margin: '0 0 14px' }}>SUBSCRIBERS BY PLAN</h3>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                        {Object.entries(planDistribution).map(([plan, count]) => (
                            <button
                                key={plan}
                                onClick={() => setSelectedPlan(selectedPlan === plan ? null : plan)}
                                style={{
                                    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                                    padding: '10px 12px',
                                    background: selectedPlan === plan ? 'rgba(0,240,255,0.08)' : 'var(--bg-void)',
                                    border: selectedPlan === plan ? '1px solid var(--cyan)' : '1px solid var(--border)',
                                    cursor: 'pointer', width: '100%',
                                    fontFamily: 'var(--font-mono)',
                                }}
                            >
                                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                                    <span style={{
                                        padding: '2px 8px', fontSize: 10,
                                        border: `1px solid ${PLAN_COLOR[plan] ?? 'var(--border)'}`,
                                        color: PLAN_COLOR[plan] ?? 'var(--text-dim)',
                                        textTransform: 'uppercase',
                                    }}>{plan}</span>
                                </div>
                                <span style={{ color: 'var(--text-primary)', fontSize: 16 }}>{count}</span>
                            </button>
                        ))}
                    </div>
                    {selectedPlan && (
                        <button onClick={() => setSelectedPlan(null)}
                            style={{ marginTop: 10, background: 'none', border: 'none', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase' }}>
                            SHOW ALL PLANS
                        </button>
                    )}
                </div>

                {/* Revenue by Plan */}
                <div style={{ ...S.panel, padding: 16 }}>
                    <h3 style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', margin: '0 0 14px' }}>MONTHLY REVENUE BY PLAN</h3>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                        {Object.entries(revenueByPlan).map(([plan, revenue]) => (
                            <div key={plan} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 12px', background: 'var(--bg-void)', border: '1px solid var(--border)' }}>
                                <span style={{
                                    padding: '2px 8px', fontSize: 10,
                                    border: `1px solid ${PLAN_COLOR[plan] ?? 'var(--border)'}`,
                                    color: PLAN_COLOR[plan] ?? 'var(--text-dim)',
                                    textTransform: 'uppercase',
                                }}>{plan}</span>
                                <span style={{ color: 'var(--mint)', fontSize: 14 }}>{formatCurrency(revenue)}</span>
                            </div>
                        ))}
                        {Object.keys(revenueByPlan).length === 0 && (
                            <p style={{ color: 'var(--text-dim)', fontSize: 12, textAlign: 'center', padding: 16 }}>NO ACTIVE SUBSCRIPTIONS</p>
                        )}
                    </div>
                </div>
            </div>

            {/* Subscriptions Table */}
            <div style={{ ...S.panel, overflow: 'hidden' }}>
                <div style={{ padding: '12px 16px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <h3 style={{ color: 'var(--text-primary)', fontSize: 13, textTransform: 'uppercase', letterSpacing: '0.08em', margin: 0 }}>ALL SUBSCRIPTIONS</h3>
                    <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} style={S.select}>
                        <option value="">ALL STATUSES</option>
                        <option value="active">ACTIVE</option>
                        <option value="cancelled">CANCELLED</option>
                        <option value="past_due">PAST DUE</option>
                        <option value="trialing">TRIALING</option>
                    </select>
                </div>

                {loading ? (
                    <div style={{ padding: 32, textAlign: 'center', color: 'var(--cyan)', fontSize: 12 }}>LOADING...</div>
                ) : (
                    <div style={{ overflowX: 'auto' }}>
                        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                            <thead>
                                <tr>
                                    {['SUBSCRIPTION ID', 'USER', 'PLAN', 'STATUS', 'BILLING', 'AMOUNT', 'RENEWAL'].map(h => (
                                        <th key={h} style={S.th}>{h}</th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {filteredSubscriptions.map((sub) => (
                                    <tr key={sub.subscription_id}
                                        onMouseEnter={e => (e.currentTarget.style.background = 'rgba(0,240,255,0.03)')}
                                        onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                                    >
                                        <td style={{ ...S.td, color: 'var(--cyan)', fontSize: 11 }}>...{sub.subscription_id.slice(-8).toUpperCase()}</td>
                                        <td style={{ ...S.td, color: 'var(--text-dim)', fontSize: 11 }}>{sub.user_id}</td>
                                        <td style={S.td}>
                                            <span style={{
                                                padding: '2px 8px', fontSize: 10,
                                                border: `1px solid ${PLAN_COLOR[sub.plan] ?? 'var(--border)'}`,
                                                color: PLAN_COLOR[sub.plan] ?? 'var(--text-dim)',
                                                textTransform: 'uppercase',
                                            }}>{sub.plan}</span>
                                        </td>
                                        <td style={S.td}>
                                            <span style={{
                                                padding: '2px 8px', fontSize: 10,
                                                border: `1px solid ${STATUS_COLOR[sub.status] ?? 'var(--border)'}`,
                                                color: STATUS_COLOR[sub.status] ?? 'var(--text-dim)',
                                                textTransform: 'uppercase',
                                            }}>{sub.status}</span>
                                        </td>
                                        <td style={{ ...S.td, color: 'var(--text-dim)', fontSize: 11, textTransform: 'uppercase' }}>{sub.billing_cycle}</td>
                                        <td style={{ ...S.td, color: 'var(--mint)' }}>{formatCurrency(sub.amount_cents)}</td>
                                        <td style={{ ...S.td, color: 'var(--text-dim)', fontSize: 11 }}>{new Date(sub.current_period_end).toLocaleDateString()}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}

                {!loading && filteredSubscriptions.length === 0 && (
                    <div style={{ padding: 32, textAlign: 'center', color: 'var(--text-dim)', fontSize: 12 }}>NO SUBSCRIPTIONS FOUND</div>
                )}
            </div>
        </div>
    );
}
