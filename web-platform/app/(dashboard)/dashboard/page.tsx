'use client';

import apiClient from '@/lib/api-client';
import { LicenseInfo, LicenseService } from '@/lib/services/license-service';
import {
    Activity,
    BarChart3,
    Brain,
    Building2,
    CheckCircle,
    Clock,
    Cloud,
    DollarSign,
    ExternalLink,
    FlaskConical,
    Gauge,
    Key,
    Loader2,
    Lock,
    Pill,
    Shield,
    ShieldAlert,
    Star,
    TrendingUp,
    Truck,
    Zap,
    Network,
    Layers,
    Bot,
    Crosshair,
    Heart,
} from 'lucide-react';
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';

interface ModuleStat {
    module: string;
    total: number;
    verified: number;
    starred: number;
    last_computed_at: string | null;
    avg_compute_ms: number;
}

interface DashboardStats {
    status: string;
    elapsed_ms: number;
    per_module: ModuleStat[];
    totals: {
        total_computations: number;
        total_verified: number;
        total_starred: number;
        total_certificates: number;
        active_modules: number;
    };
    latest_benchmark: {
        run_type: string;
        rust_avg_ops: number | null;
        rust_peak_ops: number | null;
        wasm_avg_ops: number | null;
        wasm_peak_ops: number | null;
        speedup_avg: number | null;
        unitarity_rust_pass: boolean | null;
        unitarity_wasm_pass: boolean | null;
        created_at: string | null;
    } | null;
    platform: {
        name: string;
        mission: string;
        engines: number;
        formula: string;
        complexity: string;
    };
}

interface ActivityItem {
    id: string;
    module: string;
    operation: string;
    label: string | null;
    engine: string | null;
    qubits: number | null;
    amplitude: number | null;
    certainty: number | null;
    verified: boolean;
    cert_id: string | null;
    compute_ms: number | null;
    starred: boolean;
    created_at: string | null;
}

const MODULE_META: Record<string, { label: string; icon: React.ComponentType<{ size?: number }>; href: string; tag: string }> = {
    pharma:     { label: 'PHARMA',      icon: Pill,          href: '/pharma',     tag: 'VQE'    },
    finance:    { label: 'FINANCE',     icon: DollarSign,    href: '/finance',    tag: 'RISK'   },
    logistics:  { label: 'LOGISTICS',   icon: Truck,         href: '/logistics',  tag: 'VRP'    },
    government: { label: 'GOVERNMENT',  icon: Building2,     href: '/government', tag: 'AUDIT'  },
    defense:    { label: 'DEFENSE',     icon: ShieldAlert,   href: '/defense',    tag: 'THREAT' },
    climate:    { label: 'CLIMATE',     icon: Cloud,         href: '/climate',    tag: 'PRED'   },
    chemistry:  { label: 'CHEMISTRY',   icon: FlaskConical,  href: '/chemistry',  tag: 'BOND'   },
    energy:     { label: 'ENERGY',      icon: Zap,           href: '/energy',     tag: 'GRID'   },
    military:   { label: 'MILITARY',    icon: Crosshair,     href: '/military',   tag: 'IFF'    },
    sovereign:  { label: 'SOVEREIGN',   icon: Lock,          href: '/sovereign',  tag: 'PUF'    },
    coalition:  { label: 'COALITION',   icon: Network,       href: '/coalition',  tag: '15-AGT' },
    uit:        { label: 'UIT SYNTH',   icon: Layers,        href: '/uit',        tag: 'INV-D'  },
    optimize:   { label: 'COMPUTE',     icon: Gauge,         href: '/compute',    tag: 'O(1)'   },
    synergy:    { label: 'AI STUDIO',   icon: TrendingUp,    href: '/ai-studio',  tag: 'NAS'    },
};

const TIER_QUBITS: Record<string, string> = {
    free: '100',
    starter: '1,023',
    professional: '5B',
    enterprise: '5B',
    unlimited: '∞',
};

const QUICK_ACCESS = [
    { href: '/pharma',     label: 'PHARMA',    sub: 'DRUG DISCOVERY · VQE',   Icon: Pill,        tag: 'VQE'   },
    { href: '/finance',    label: 'FINANCE',   sub: 'FRAUD · PORTFOLIO',       Icon: DollarSign,  tag: 'RISK'  },
    { href: '/logistics',  label: 'LOGISTICS', sub: 'VRP / TSP · FLEET',       Icon: Truck,       tag: 'VRP'   },
    { href: '/defense',    label: 'DEFENSE',   sub: 'THREAT · INTEL',          Icon: ShieldAlert, tag: 'TACT'  },
    { href: '/government', label: 'GOV',       sub: 'BUDGET · AUDIT',          Icon: Building2,   tag: 'AUDIT' },
    { href: '/energy',     label: 'ENERGY',    sub: 'GRID · RENEWABLE',        Icon: Zap,         tag: 'GRID'  },
    { href: '/chemistry',  label: 'CHEM',      sub: 'VQE · BONDS',             Icon: FlaskConical,tag: 'BOND'  },
    { href: '/lab',        label: 'LAB',       sub: 'AI AGENT · PUBCHEM',      Icon: Bot,         tag: 'AUTO'  },
    { href: '/benchmark',  label: 'BENCH',     sub: '363.6M OPS/SEC',          Icon: Gauge,       tag: 'PERF'  },
    { href: '/ai-studio',  label: 'AI STUDIO', sub: 'NAS · HYPEROPT',          Icon: Brain,       tag: 'NAS'   },
];

function timeAgo(iso?: string | null): string {
    if (!iso) return '—';
    const diff = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
    if (diff < 60)    return `${diff}s ago`;
    if (diff < 3600)  return `${Math.round(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.round(diff / 3600)}h ago`;
    return new Date(iso).toLocaleDateString();
}

function fmtOps(n: number | null | undefined): string {
    if (!n) return '—';
    if (n >= 1e9) return `${(n / 1e9).toFixed(1)}B`;
    if (n >= 1e6) return `${(n / 1e6).toFixed(1)}M`;
    if (n >= 1e3) return `${(n / 1e3).toFixed(0)}K`;
    return n.toFixed(0);
}

function KpiCard({ label, value, sub, icon: Icon }: {
    label: string; value: string | number; sub?: string; icon: React.ComponentType<{ size?: number }>;
}) {
    return (
        <div style={{
            flex: '1 1 130px',
            background: 'var(--bg-void)',
            border: '1px solid var(--border)',
            padding: '0.65rem 0.875rem',
        }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.4rem' }}>
                <span style={{ color: 'var(--cyan)', flexShrink: 0, display: 'flex' }}><Icon size={11} /></span>
                <span className="section-label">{label}</span>
            </div>
            <div style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '1.25rem',
                fontWeight: 700,
                color: 'var(--cyan)',
                textShadow: 'var(--cyan-text-glow)',
                lineHeight: 1.1,
                letterSpacing: '0.04em',
            }}>
                {value}
            </div>
            {sub && (
                <div style={{
                    fontFamily: 'var(--font-mono)', fontSize: '0.55rem',
                    color: 'var(--text-dim)', letterSpacing: '0.06em', marginTop: '0.25rem',
                }}>
                    {sub}
                </div>
            )}
        </div>
    );
}

function ModuleCard({ stat }: { stat: ModuleStat }) {
    const meta = MODULE_META[stat.module];
    if (!meta) return null;
    const Icon = meta.icon;
    const verifiedPct = stat.total > 0 ? Math.round((stat.verified / stat.total) * 100) : 0;

    return (
        <Link href={meta.href} style={{ textDecoration: 'none', display: 'block' }}>
            <div style={{
                background: 'var(--bg-void)',
                border: '1px solid var(--border)',
                padding: '0.65rem 0.75rem',
                cursor: 'pointer',
                transition: 'border-color 0.12s',
            }}
                onMouseEnter={e => (e.currentTarget as HTMLElement).style.borderColor = 'rgba(0,240,255,0.4)'}
                onMouseLeave={e => (e.currentTarget as HTMLElement).style.borderColor = 'var(--border)'}
            >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                        <span style={{ color: 'var(--cyan)', flexShrink: 0, display: 'flex' }}><Icon size={12} /></span>
                        <span style={{
                            fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                            letterSpacing: '0.08em', color: 'var(--text-primary)',
                        }}>
                            {meta.label}
                        </span>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--border)' }}>
                            {meta.tag}
                        </span>
                        <ExternalLink size={9} style={{ color: 'var(--text-dim)' }} />
                    </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.3rem', marginBottom: '0.5rem' }}>
                    {[
                        { l: 'TOTAL',  v: stat.total.toLocaleString(),    c: 'var(--text-primary)' },
                        { l: 'VRFD',   v: stat.verified.toLocaleString(), c: 'var(--mint)'         },
                        { l: 'STARS',  v: stat.starred.toLocaleString(),  c: 'var(--amber)'        },
                    ].map(({ l, v, c }) => (
                        <div key={l}>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.48rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>{l}</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: c, lineHeight: 1.2 }}>{v}</div>
                        </div>
                    ))}
                </div>

                <div style={{ height: '2px', background: 'var(--border)', width: '100%' }}
                    role="progressbar" aria-valuenow={verifiedPct} aria-valuemin={0} aria-valuemax={100}>
                    <div style={{
                        height: '100%', width: `${verifiedPct}%`,
                        background: 'var(--mint)',
                        transition: 'width 0.5s',
                        boxShadow: verifiedPct > 0 ? '0 0 4px rgba(0,255,133,0.5)' : 'none',
                    }} />
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '0.25rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)' }}>
                        {verifiedPct}% VERIFIED
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)' }}>
                        {timeAgo(stat.last_computed_at)}
                    </span>
                </div>
            </div>
        </Link>
    );
}

function ActivityRow({ item }: { item: ActivityItem }) {
    const meta = MODULE_META[item.module];
    const Icon = meta?.icon ?? Activity;
    return (
        <div style={{
            display: 'flex', alignItems: 'flex-start', gap: '0.65rem',
            padding: '0.45rem 0',
            borderBottom: '1px solid var(--border-dim)',
        }}>
            <div style={{
                width: '1.6rem', height: '1.6rem',
                border: '1px solid var(--border)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                flexShrink: 0, marginTop: '0.1rem',
            }}>
                <span style={{ color: 'var(--cyan)', display: 'flex' }}><Icon size={10} /></span>
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <span style={{
                        fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                        color: 'var(--text-primary)', letterSpacing: '0.06em',
                    }}>
                        {item.module.toUpperCase()}
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>
                        {item.operation.toUpperCase()}
                    </span>
                    {item.verified && (
                        <span style={{
                            fontFamily: 'var(--font-mono)', fontSize: '0.48rem', fontWeight: 700,
                            letterSpacing: '0.1em', padding: '0.1rem 0.35rem',
                            border: '1px solid var(--mint)', color: 'var(--mint)',
                            display: 'inline-flex', alignItems: 'center', gap: '0.2rem',
                        }}>
                            <CheckCircle size={7} /> VERIFIED
                        </span>
                    )}
                    {item.starred && <Star size={9} style={{ color: 'var(--amber)' }} />}
                </div>
                <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.15rem', flexWrap: 'wrap' }}>
                    {item.engine && (
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>
                            {item.engine.split(' (')[0].toUpperCase()}
                        </span>
                    )}
                    {item.compute_ms != null && (
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>
                            {item.compute_ms < 1000 ? `${item.compute_ms.toFixed(0)}ms` : `${(item.compute_ms / 1000).toFixed(1)}s`}
                        </span>
                    )}
                    {item.certainty != null && (
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--mint)' }}>
                            {(item.certainty * 100).toFixed(1)}% CERT
                        </span>
                    )}
                </div>
            </div>
            <span style={{
                fontFamily: 'var(--font-mono)', fontSize: '0.52rem',
                color: 'var(--text-dim)', flexShrink: 0, marginTop: '0.15rem',
            }}>
                {timeAgo(item.created_at)}
            </span>
        </div>
    );
}

export default function DashboardPage() {
    const [stats, setStats]       = useState<DashboardStats | null>(null);
    const [activity, setActivity] = useState<ActivityItem[]>([]);
    const [license, setLicense]   = useState<LicenseInfo | null>(null);
    const [loading, setLoading]   = useState(true);
    const [lastRefresh, setLastRefresh] = useState<Date | null>(null);

    const load = useCallback(async () => {
        const [statsRes, actRes, licRes] = await Promise.allSettled([
            apiClient.get<DashboardStats>('/dashboard/stats'),
            apiClient.get<{ activity: ActivityItem[] }>('/dashboard/activity?limit=12'),
            LicenseService.getLicenseInfo(),
        ]);
        if (statsRes.status === 'fulfilled') setStats(statsRes.value.data);
        if (actRes.status === 'fulfilled') setActivity(actRes.value.data.activity ?? []);
        if (licRes.status === 'fulfilled') setLicense(licRes.value);
        setLoading(false);
        setLastRefresh(new Date());
    }, []);

    useEffect(() => {
        load();
        const interval = setInterval(load, 60_000);
        return () => clearInterval(interval);
    }, [load]);

    const totals = stats?.totals;
    const bench  = stats?.latest_benchmark;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minHeight: 0 }} role="main">

            {/* ── System Banner ── */}
            <div style={{
                background: 'var(--bg-panel)',
                border: '1px solid var(--border)',
                borderLeft: '3px solid var(--cyan)',
                padding: '0.875rem 1.125rem',
            }}>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '1rem', flexWrap: 'wrap' }}>
                        <div>
                            <div style={{
                                fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700,
                                letterSpacing: '0.1em', color: 'var(--cyan)',
                                textShadow: 'var(--cyan-text-glow)',
                            }}>
                                A.B.S.O.L.U.T.E.
                            </div>
                            <div style={{
                                fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)',
                                letterSpacing: '0.07em', marginTop: '0.2rem',
                            }}>
                                RealityForge Ω-7 MAXIMA · Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution
                            </div>
                            <div style={{
                                fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                                color: 'var(--mint)', letterSpacing: '0.06em', marginTop: '0.15rem',
                            }}>
                                P = cos²(2εθ) · O(1) · THREE-ENGINE ARCHITECTURE
                            </div>
                        </div>
                        <div style={{
                            display: 'flex', alignItems: 'center', gap: '0.45rem',
                            fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                            letterSpacing: '0.08em', flexShrink: 0,
                        }}>
                            <Heart size={11} style={{ color: 'var(--red)', flexShrink: 0 }} />
                            <span style={{ color: 'var(--text-dim)' }}>60% →</span>
                            <span style={{ color: 'var(--amber)', fontWeight: 700 }}>COME BACK ALIVE FOUNDATION</span>
                        </div>
                    </div>
                    <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                        <Link href="/compute" style={{ textDecoration: 'none' }}>
                            <button className="btn-execute" style={{ padding: '0.4rem 0.875rem', fontSize: '0.65rem' }}>
                                <Zap size={11} /> RUN COMPUTATION
                            </button>
                        </Link>
                        <Link href="/benchmark" style={{ textDecoration: 'none' }}>
                            <button style={{
                                fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                                letterSpacing: '0.1em', padding: '0.4rem 0.875rem',
                                background: 'transparent', border: '1px solid var(--border)',
                                color: 'var(--text-dim)', cursor: 'pointer',
                                display: 'inline-flex', alignItems: 'center', gap: '0.35rem',
                                transition: 'all 0.12s',
                            }}
                                onMouseEnter={e => { (e.currentTarget as HTMLElement).style.borderColor = 'var(--cyan)'; (e.currentTarget as HTMLElement).style.color = 'var(--cyan)'; }}
                                onMouseLeave={e => { (e.currentTarget as HTMLElement).style.borderColor = 'var(--border)'; (e.currentTarget as HTMLElement).style.color = 'var(--text-dim)'; }}
                            >
                                <Gauge size={11} /> BENCHMARK
                            </button>
                        </Link>
                        <Link href="/ai-studio" style={{ textDecoration: 'none' }}>
                            <button style={{
                                fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                                letterSpacing: '0.1em', padding: '0.4rem 0.875rem',
                                background: 'transparent', border: '1px solid var(--border)',
                                color: 'var(--text-dim)', cursor: 'pointer',
                                display: 'inline-flex', alignItems: 'center', gap: '0.35rem',
                                transition: 'all 0.12s',
                            }}
                                onMouseEnter={e => { (e.currentTarget as HTMLElement).style.borderColor = 'var(--cyan)'; (e.currentTarget as HTMLElement).style.color = 'var(--cyan)'; }}
                                onMouseLeave={e => { (e.currentTarget as HTMLElement).style.borderColor = 'var(--border)'; (e.currentTarget as HTMLElement).style.color = 'var(--text-dim)'; }}
                            >
                                <Brain size={11} /> AI STUDIO
                            </button>
                        </Link>
                    </div>
                </div>
            </div>

            {loading ? (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '3rem', gap: '0.5rem' }}>
                    <Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.15em' }}>
                        LOADING PLATFORM DATA…
                    </span>
                </div>
            ) : (
                <>
                    {/* ── KPI Strip ── */}
                    <div>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                            <span className="section-label">PLATFORM OVERVIEW</span>
                            {lastRefresh && (
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', letterSpacing: '0.06em', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                                    <Clock size={9} /> {timeAgo(lastRefresh.toISOString())}
                                </span>
                            )}
                        </div>
                        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                            <KpiCard icon={TrendingUp} label="COMPUTATIONS" value={(totals?.total_computations ?? 0).toLocaleString()} sub="ALL MODULES" />
                            <KpiCard icon={CheckCircle} label="VERIFIED" value={(totals?.total_verified ?? 0).toLocaleString()}
                                sub={totals && totals.total_computations > 0
                                    ? `${Math.round((totals.total_verified / totals.total_computations) * 100)}% RATE`
                                    : '—'} />
                            <KpiCard icon={Shield} label="EU AI ACT CERTS" value={(totals?.total_certificates ?? 0).toLocaleString()} sub="SHA-256 SEALED" />
                            <KpiCard icon={BarChart3} label="ACTIVE MODULES" value={totals?.active_modules ?? 0} sub="WITH DATA" />
                            <KpiCard icon={Star} label="STARRED" value={(totals?.total_starred ?? 0).toLocaleString()} sub="SAVED RESULTS" />
                            <KpiCard icon={Key} label="LICENSE TIER"
                                value={license?.tier ? license.tier.toUpperCase() : '—'}
                                sub={license ? `≤ ${TIER_QUBITS[license.tier] ?? '?'} QUBITS` : 'NO LICENSE'} />
                        </div>
                    </div>

                    {/* ── Engine Benchmark Strip ── */}
                    {bench && (
                        <div style={{
                            background: 'var(--bg-panel)',
                            border: '1px solid var(--border)',
                            borderLeft: '2px solid var(--mint)',
                            padding: '0.75rem 1rem',
                        }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.6rem' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                    <span className="section-label">ENGINE PERFORMANCE</span>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                                        · {timeAgo(bench.created_at)}
                                    </span>
                                </div>
                                <Link href="/benchmark" style={{ textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--cyan)', letterSpacing: '0.06em' }}>
                                        FULL HISTORY
                                    </span>
                                    <ExternalLink size={9} style={{ color: 'var(--cyan)' }} />
                                </Link>
                            </div>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                                {[
                                    { label: 'RUST NATIVE AVG',  value: fmtOps(bench.rust_avg_ops),  unit: 'ops/sec', color: 'var(--cyan)' },
                                    { label: 'RUST NATIVE PEAK', value: fmtOps(bench.rust_peak_ops), unit: 'ops/sec', color: 'var(--cyan)' },
                                    { label: 'WASM AVG',         value: fmtOps(bench.wasm_avg_ops),  unit: 'ops/sec', color: 'var(--text-secondary)' },
                                    { label: 'SPEEDUP Rust÷WASM',value: bench.speedup_avg != null ? `${bench.speedup_avg.toFixed(1)}×` : '—', unit: bench.unitarity_rust_pass ? 'x²+y²=1 ✓' : '', color: 'var(--mint)' },
                                ].map(({ label, value, unit, color }) => (
                                    <div key={label}>
                                        <div className="section-label" style={{ marginBottom: '0.25rem' }}>{label}</div>
                                        <div style={{
                                            fontFamily: 'var(--font-mono)', fontSize: '1.25rem', fontWeight: 700,
                                            color, lineHeight: 1.1,
                                        }}>
                                            {value}
                                        </div>
                                        {unit && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>{unit}</div>}
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* ── Module Stats Grid ── */}
                    <div>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                            <span className="section-label">INDUSTRY MODULES</span>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                                CLICK TO OPEN
                            </span>
                        </div>
                        {stats && stats.per_module.length > 0 ? (
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: '0.5rem' }}>
                                {stats.per_module.map(stat => (
                                    <ModuleCard key={stat.module} stat={stat} />
                                ))}
                            </div>
                        ) : (
                            <div style={{
                                background: 'var(--bg-void)',
                                border: '1px solid var(--border)',
                                padding: '2rem',
                                textAlign: 'center',
                            }}>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', marginBottom: '0.75rem', letterSpacing: '0.1em' }}>
                                    NO COMPUTATION DATA YET
                                </div>
                                <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'center', flexWrap: 'wrap' }}>
                                    {['/pharma', '/finance', '/logistics'].map(href => (
                                        <Link key={href} href={href} style={{ textDecoration: 'none' }}>
                                            <span style={{
                                                fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700,
                                                letterSpacing: '0.1em', padding: '0.3rem 0.6rem',
                                                border: '1px solid var(--border)', color: 'var(--text-secondary)',
                                            }}>
                                                {href.slice(1).toUpperCase()}
                                            </span>
                                        </Link>
                                    ))}
                                </div>
                            </div>
                        )}
                    </div>

                    {/* ── Activity + Quick Access ── */}
                    <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '1rem' }} className="activity-grid">

                        {/* Activity Feed */}
                        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                                <span className="section-label">RECENT ACTIVITY</span>
                                <span style={{
                                    fontFamily: 'var(--font-mono)', fontSize: '0.5rem',
                                    color: 'var(--text-dim)', letterSpacing: '0.06em',
                                }}>
                                    PostgreSQL · refresh 60s
                                </span>
                            </div>
                            {activity.length === 0 ? (
                                <div style={{ padding: '2rem 0', textAlign: 'center' }}>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>
                                        NO ACTIVITY YET — RUN A COMPUTATION
                                    </div>
                                </div>
                            ) : (
                                <div aria-label="Recent computations">
                                    {activity.map(item => <ActivityRow key={item.id} item={item} />)}
                                </div>
                            )}
                        </div>

                        {/* Quick Access */}
                        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                            <span className="section-label" style={{ display: 'block', marginBottom: '0.6rem' }}>QUICK ACCESS</span>
                            <nav aria-label="Quick module navigation">
                                {QUICK_ACCESS.map(({ href, label, sub, Icon, tag }) => (
                                    <Link key={href} href={href} style={{ textDecoration: 'none', display: 'block' }}>
                                        <div style={{
                                            display: 'flex', alignItems: 'center', gap: '0.5rem',
                                            padding: '0.4rem 0.3rem',
                                            borderBottom: '1px solid var(--border-dim)',
                                            transition: 'background 0.1s',
                                            cursor: 'pointer',
                                        }}
                                            onMouseEnter={e => (e.currentTarget as HTMLElement).style.background = 'var(--bg-elevated)'}
                                            onMouseLeave={e => (e.currentTarget as HTMLElement).style.background = 'transparent'}
                                        >
                                            <span style={{ color: 'var(--cyan)', flexShrink: 0, display: 'flex' }}><Icon size={11} /></span>
                                            <div style={{ flex: 1, minWidth: 0 }}>
                                                <div style={{
                                                    fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700,
                                                    color: 'var(--text-primary)', letterSpacing: '0.06em',
                                                }}>
                                                    {label}
                                                </div>
                                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>
                                                    {sub}
                                                </div>
                                            </div>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.48rem', color: 'var(--border)', letterSpacing: '0.06em', flexShrink: 0 }}>
                                                {tag}
                                            </span>
                                        </div>
                                    </Link>
                                ))}
                            </nav>
                        </div>
                    </div>

                    {/* ── Platform Constants Strip ── */}
                    <div style={{
                        background: 'var(--bg-panel)',
                        border: '1px solid var(--border)',
                        padding: '0.65rem 1rem',
                        display: 'flex',
                        gap: '0',
                    }}>
                        {[
                            { label: 'CORE FORMULA',      value: 'cos²(2εθ)',   note: 'GROVER AMPLITUDE IDENTITY' },
                            { label: 'COMPLEXITY',        value: 'O(1)',         note: 'NO ITERATION OVER N'       },
                            { label: 'PEAK THROUGHPUT',   value: '363.6M',       note: 'OPS/SEC · RUST NATIVE'     },
                            { label: 'CHARITY MISSION',   value: '60%',          note: 'REVENUE → COME BACK ALIVE' },
                        ].map((item, i, arr) => (
                            <div key={item.label} style={{
                                flex: 1,
                                padding: '0.4rem 0.75rem',
                                borderRight: i < arr.length - 1 ? '1px solid var(--border)' : 'none',
                                textAlign: 'center',
                            }}>
                                <div className="section-label" style={{ marginBottom: '0.25rem' }}>{item.label}</div>
                                <div style={{
                                    fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700,
                                    color: 'var(--cyan)', textShadow: 'var(--cyan-text-glow)', letterSpacing: '0.06em',
                                }}>
                                    {item.value}
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.15rem', letterSpacing: '0.06em' }}>
                                    {item.note}
                                </div>
                            </div>
                        ))}
                    </div>
                </>
            )}
        </div>
    );
}
