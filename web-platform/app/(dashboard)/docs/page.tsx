'use client';

import apiClient from '@/lib/api-client';
import type { LucideIcon } from 'lucide-react';
import {
    Activity,
    AlertCircle,
    ArrowRight,
    Book,
    Brain,
    Calculator,
    CheckCircle,
    ChevronRight,
    Clock,
    Cpu,
    Database,
    Globe,
    RefreshCw,
    Search,
    Settings,
    Shield,
    Zap,
} from 'lucide-react';
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';

interface DocCategory {
    id: string;
    title: string;
    icon: LucideIcon;
    description: string;
    guides: DocGuide[];
}

interface DocGuide {
    title: string;
    description: string;
    url: string;
    difficulty: 'beginner' | 'intermediate' | 'advanced';
    readTime: string;
}

interface HealthData {
    status: string;
    timestamp: string;
    version?: string;
    engines?: {
        rust_native?: string;
        wasm_simd128?: string;
        wasm_unlimited?: string;
    };
    services?: Record<string, string>;
}

interface BenchmarkSpecs {
    rust_native?: { avg_ops_sec?: number; peak_ops_sec?: number; max_qubits?: number };
    wasm_simd128?: { avg_ops_sec?: number; peak_ops_sec?: number; max_qubits?: number };
    measured_at?: string;
    speedup_avg?: number;
}

const categories: DocCategory[] = [
    {
        id: 'getting-started',
        title: 'Getting Started',
        icon: Globe,
        description: 'Platform basics and onboarding',
        guides: [
            { title: 'Quick Start Guide', description: 'Set up your account and run your first quantum computation in 5 minutes', url: '/docs/getting-started/quick-start', difficulty: 'beginner', readTime: '5 min' },
            { title: 'Account Setup', description: 'Configure your profile, license key, and preferences', url: '/docs/getting-started/account-setup', difficulty: 'beginner', readTime: '3 min' },
            { title: 'Understanding the Dashboard', description: 'Navigate the interface and find key features', url: '/docs/getting-started/dashboard', difficulty: 'beginner', readTime: '4 min' },
        ],
    },
    {
        id: 'quantum-computing',
        title: 'Quantum Computing',
        icon: Cpu,
        description: 'Quantum algorithms and computations',
        guides: [
            { title: 'Amplitude Computation', description: 'How O(1) Quantum Amplitude Amplification works — P = cos²(2εθ)', url: '/docs/quantum/amplitude', difficulty: 'intermediate', readTime: '8 min' },
            { title: 'Engine Selection Guide', description: 'Choosing the right compute engine (Rust Native, WASM SIMD128, WASM Unlimited)', url: '/docs/quantum/engines', difficulty: 'intermediate', readTime: '6 min' },
            { title: 'Qubit Limits & Performance', description: 'Understanding computational boundaries and IEEE 754 constraints', url: '/docs/quantum/limits', difficulty: 'advanced', readTime: '10 min' },
        ],
    },
    {
        id: 'mathematical-tools',
        title: 'Mathematical Tools',
        icon: Calculator,
        description: 'Poincaré disk, Ricci flow, Riemann sphere',
        guides: [
            { title: 'Poincaré Disk Engine Selection', description: 'Geometric engine selection via hyperbolic radius R(N) = tanh(N/1023)', url: '/docs/math/poincare', difficulty: 'advanced', readTime: '12 min' },
            { title: 'Ricci Flow Smoothing', description: 'Energy landscape optimization for protein folding: ∂g/∂t = -2·Ric(g)', url: '/docs/math/ricci', difficulty: 'advanced', readTime: '15 min' },
            { title: 'Riemann Sphere VQE Gradients', description: 'Stable gradient computation near ε = 0 using two-chart atlas', url: '/docs/math/riemann', difficulty: 'advanced', readTime: '14 min' },
        ],
    },
    {
        id: 'api-reference',
        title: 'API Reference',
        icon: Database,
        description: 'REST API endpoints and authentication',
        guides: [
            { title: 'Authentication & Authorization', description: 'Bearer tokens, license keys, and role-based access', url: '/docs/api/auth', difficulty: 'intermediate', readTime: '6 min' },
            { title: 'Compute Jobs API', description: 'Submit, monitor, and retrieve quantum computation results', url: '/docs/api/compute', difficulty: 'intermediate', readTime: '8 min' },
            { title: 'Mathematical Tools API', description: 'Access Poincaré/Ricci/Riemann tools programmatically', url: '/docs/api/math', difficulty: 'advanced', readTime: '10 min' },
        ],
    },
    {
        id: 'industry-modules',
        title: 'Industry Modules',
        icon: Brain,
        description: 'Specialized vertical solutions',
        guides: [
            { title: 'Pharma Engine (VITA)', description: 'Drug discovery, protein folding, VQE, and ADMET screening', url: '/docs/industry/pharma', difficulty: 'advanced', readTime: '15 min' },
            { title: 'Logistics Optimizer', description: 'Vehicle routing (VRP), TSP, and fleet management', url: '/docs/industry/logistics', difficulty: 'intermediate', readTime: '10 min' },
            { title: 'Finance Engine', description: 'Fraud detection, portfolio optimization, risk analysis', url: '/docs/industry/finance', difficulty: 'intermediate', readTime: '12 min' },
            { title: 'Military & Defense', description: 'IFF frequency hopping, swarm coordination, battle damage assessment', url: '/docs/industry/military', difficulty: 'advanced', readTime: '18 min' },
        ],
    },
    {
        id: 'security',
        title: 'Security & Compliance',
        icon: Shield,
        description: 'Platform security and best practices',
        guides: [
            { title: 'License Key Management', description: 'How to obtain, store, and rotate license keys', url: '/docs/security/licenses', difficulty: 'beginner', readTime: '4 min' },
            { title: 'Two-Factor Authentication', description: 'Enable and configure 2FA for enhanced security', url: '/docs/security/2fa', difficulty: 'beginner', readTime: '3 min' },
            { title: 'EU AI Act Compliance', description: 'Article 9 certification — how to obtain and verify certificates', url: '/docs/security/eu-ai-act', difficulty: 'intermediate', readTime: '8 min' },
        ],
    },
    {
        id: 'ai-training',
        title: 'AI Training',
        icon: Brain,
        description: 'Neural architecture search and optimization',
        guides: [
            { title: 'AI Training Overview', description: 'How A.B.S.O.L.U.T.E. trains and optimizes AI models', url: '/docs/ai/overview', difficulty: 'intermediate', readTime: '8 min' },
            { title: 'Hyperparameter Optimization', description: 'Using Bayesian optimization for model tuning', url: '/docs/ai/hyperopt', difficulty: 'advanced', readTime: '12 min' },
            { title: 'Energy-Efficient Training', description: 'Minimizing computational cost during training', url: '/docs/ai/energy', difficulty: 'advanced', readTime: '10 min' },
        ],
    },
];

function formatOps(n: number): string {
    if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(1)}B`;
    if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
    if (n >= 1_000) return `${(n / 1_000).toFixed(0)}K`;
    return String(n);
}

function statusColor(s: string): string {
    if (s === 'healthy' || s === 'ok' || s === 'active') return 'var(--mint)';
    if (s === 'degraded' || s === 'warning') return 'var(--amber)';
    return 'var(--red)';
}

const difficultyColor: Record<string, string> = {
    beginner: 'var(--mint)',
    intermediate: 'var(--cyan)',
    advanced: 'var(--amber)',
};

export default function DocumentationCenter() {
    const [searchQuery, setSearchQuery] = useState('');
    const [health, setHealth] = useState<HealthData | null>(null);
    const [specs, setSpecs] = useState<BenchmarkSpecs | null>(null);
    const [statusLoading, setStatusLoading] = useState(true);
    const [lastRefresh, setLastRefresh] = useState<Date | null>(null);

    const fetchLiveStatus = useCallback(async () => {
        setStatusLoading(true);
        const [healthRes, specsRes] = await Promise.allSettled([
            apiClient.get('/health'),
            apiClient.get('/benchmark/specs'),
        ]);
        if (healthRes.status === 'fulfilled') setHealth(healthRes.value.data);
        if (specsRes.status === 'fulfilled') setSpecs(specsRes.value.data);
        setLastRefresh(new Date());
        setStatusLoading(false);
    }, []);

    useEffect(() => { fetchLiveStatus(); }, [fetchLiveStatus]);

    const filteredCategories = categories.map(cat => ({
        ...cat,
        guides: cat.guides.filter(g =>
            g.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
            g.description.toLowerCase().includes(searchQuery.toLowerCase())
        ),
    })).filter(cat => cat.guides.length > 0 || cat.title.toLowerCase().includes(searchQuery.toLowerCase()));

    const sysOk = health?.status === 'healthy';
    const sysDeg = health?.status === 'degraded';
    const sysAccent = sysOk ? 'var(--mint)' : sysDeg ? 'var(--amber)' : 'var(--text-dim)';

    const panel: React.CSSProperties = { background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem 1.125rem' };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            {/* Header */}
            <div style={{ ...panel, borderLeft: '3px solid var(--cyan)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Book size={14} style={{ color: 'var(--cyan)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>
                        DOCUMENTATION CENTER
                    </span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                    GUIDES · REFERENCES · API DOCS · MATHEMATICAL TOOLS
                </div>
            </div>

            {/* Live API Status */}
            <div style={{ ...panel, borderLeft: `3px solid ${sysAccent}` }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.875rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        {statusLoading ? (
                            <RefreshCw size={13} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--text-dim)' }} />
                        ) : sysOk ? (
                            <CheckCircle size={13} style={{ color: 'var(--mint)' }} />
                        ) : sysDeg ? (
                            <AlertCircle size={13} style={{ color: 'var(--amber)' }} />
                        ) : (
                            <Activity size={13} style={{ color: 'var(--text-dim)' }} />
                        )}
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em' }}>
                            {statusLoading ? 'CHECKING STATUS…' : health ? `SYSTEM ${health.status.toUpperCase()}` : 'SYSTEM STATUS'}
                        </span>
                        {lastRefresh && !statusLoading && (
                            <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                                <Clock size={10} />
                                {lastRefresh.toLocaleTimeString()}
                            </span>
                        )}
                    </div>
                    <button
                        onClick={fetchLiveStatus}
                        disabled={statusLoading}
                        style={{
                            display: 'flex', alignItems: 'center', gap: '0.3rem',
                            padding: '0.3rem 0.6rem',
                            background: 'transparent', border: '1px solid var(--border)',
                            color: 'var(--text-dim)', fontFamily: 'var(--font-mono)',
                            fontSize: '0.58rem', letterSpacing: '0.06em', cursor: 'pointer',
                            opacity: statusLoading ? 0.5 : 1,
                        }}
                    >
                        <RefreshCw size={10} style={{ animation: statusLoading ? 'spin 0.8s linear infinite' : 'none' }} />
                        REFRESH
                    </button>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.5rem' }}>
                    {/* Rust Native */}
                    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.75rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', marginBottom: '0.3rem' }}>
                            <Zap size={11} style={{ color: 'var(--amber)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>RUST NATIVE</span>
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                            {formatOps(specs?.rust_native?.peak_ops_sec ?? 363_600_000)} ops/s
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>
                            PEAK · ≤{specs?.rust_native?.max_qubits ?? 1023} QUBITS
                        </div>
                    </div>

                    {/* WASM SIMD128 */}
                    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.75rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', marginBottom: '0.3rem' }}>
                            <Cpu size={11} style={{ color: 'var(--cyan)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>WASM SIMD128</span>
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                            {formatOps(specs?.wasm_simd128?.peak_ops_sec ?? 14_600_000)} ops/s
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>PEAK · ≤5B QUBITS</div>
                    </div>

                    {/* Speedup */}
                    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.75rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', marginBottom: '0.3rem' }}>
                            <Activity size={11} style={{ color: 'var(--mint)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>SPEEDUP</span>
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--mint)' }}>
                            {specs?.speedup_avg ? `${specs.speedup_avg}×` : '25.3×'}
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>
                            {specs?.measured_at ? `AS OF ${specs.measured_at}` : 'AVG · 2-CORE LAPTOP'}
                        </div>
                    </div>

                    {/* Services */}
                    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.75rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', marginBottom: '0.3rem' }}>
                            <Database size={11} style={{ color: 'var(--mint)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>SERVICES</span>
                        </div>
                        {health?.services ? (
                            Object.entries(health.services).slice(0, 4).map(([svc, st]) => (
                                <div key={svc} style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.15rem' }}>
                                    <div style={{ width: '5px', height: '5px', background: statusColor(st), flexShrink: 0 }} />
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-primary)', textTransform: 'uppercase' }}>{svc}</span>
                                </div>
                            ))
                        ) : health ? (
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                                <div style={{ width: '5px', height: '5px', background: statusColor(health.status) }} />
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-primary)' }}>API</span>
                            </div>
                        ) : (
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>LOADING…</span>
                        )}
                    </div>
                </div>
            </div>

            {/* Search */}
            <div style={{ position: 'relative' }}>
                <Search size={13} style={{ position: 'absolute', left: '0.75rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
                <input
                    type="text"
                    placeholder="SEARCH DOCUMENTATION…"
                    value={searchQuery}
                    onChange={e => setSearchQuery(e.target.value)}
                    style={{
                        width: '100%',
                        padding: '0.7rem 0.75rem 0.7rem 2.2rem',
                        background: 'var(--bg-panel)',
                        border: '1px solid var(--border)',
                        color: 'var(--text-primary)',
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.72rem',
                        letterSpacing: '0.06em',
                        outline: 'none',
                        boxSizing: 'border-box',
                    }}
                    onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--cyan)'}
                    onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                />
            </div>

            {/* Quick Links */}
            {!searchQuery && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.75rem' }}>
                    {[
                        { href: '/tools', label: 'INTERACTIVE TOOLS', sub: 'POINCARÉ · RICCI · RIEMANN', Icon: Calculator, accent: 'var(--cyan)' },
                        { href: '/settings', label: 'ACCOUNT SETTINGS', sub: 'PROFILE · PREFERENCES', Icon: Settings, accent: 'var(--mint)' },
                        { href: '/ai-studio', label: 'AI STUDIO', sub: 'NAS · HYPEROPT · ENERGY', Icon: Brain, accent: 'var(--amber)' },
                    ].map(({ href, label, sub, Icon, accent }) => (
                        <Link key={href} href={href} style={{ textDecoration: 'none', display: 'block' }}>
                            <div style={{ ...panel, borderLeft: `3px solid ${accent}`, cursor: 'pointer', transition: 'border-color 0.12s' }}
                                onMouseEnter={e => (e.currentTarget as HTMLElement).style.borderColor = accent}
                                onMouseLeave={e => (e.currentTarget as HTMLElement).style.borderColor = accent}
                            >
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.4rem' }}>
                                    <Icon size={13} style={{ color: accent }} />
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>{label}</span>
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em', marginBottom: '0.5rem' }}>{sub}</div>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.2rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: accent }}>
                                    OPEN <ArrowRight size={10} />
                                </div>
                            </div>
                        </Link>
                    ))}
                </div>
            )}

            {/* Categories */}
            {filteredCategories.map(category => {
                const CatIcon = category.icon;
                return (
                    <div key={category.id}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                            <CatIcon size={14} style={{ color: 'var(--cyan)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
                                {category.title.toUpperCase()}
                            </span>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>
                                — {category.description.toUpperCase()}
                            </span>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: '0.5rem' }}>
                            {category.guides.map(guide => (
                                <Link
                                    key={guide.url}
                                    href={guide.url}
                                    style={{ textDecoration: 'none', display: 'block' }}
                                >
                                    <div style={{
                                        ...panel,
                                        cursor: 'pointer',
                                        transition: 'border-color 0.12s',
                                        height: '100%',
                                    }}
                                        onMouseEnter={e => (e.currentTarget as HTMLElement).style.borderColor = 'rgba(0,240,255,0.4)'}
                                        onMouseLeave={e => (e.currentTarget as HTMLElement).style.borderColor = 'var(--border)'}
                                    >
                                        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em', flex: 1 }}>
                                                {guide.title.toUpperCase()}
                                            </div>
                                            <ChevronRight size={11} style={{ color: 'var(--text-dim)', flexShrink: 0, marginLeft: '0.3rem' }} />
                                        </div>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.4, marginBottom: '0.5rem' }}>
                                            {guide.description}
                                        </div>
                                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                            <span style={{
                                                fontFamily: 'var(--font-mono)', fontSize: '0.52rem', fontWeight: 700,
                                                letterSpacing: '0.1em', color: difficultyColor[guide.difficulty],
                                                border: `1px solid ${difficultyColor[guide.difficulty]}`,
                                                padding: '0.1rem 0.3rem',
                                            }}>
                                                {guide.difficulty.toUpperCase()}
                                            </span>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{guide.readTime}</span>
                                        </div>
                                    </div>
                                </Link>
                            ))}
                        </div>
                    </div>
                );
            })}

            {/* No Results */}
            {filteredCategories.length === 0 && searchQuery && (
                <div style={{ textAlign: 'center', padding: '3rem 0' }}>
                    <Search size={40} style={{ color: 'var(--border)', margin: '0 auto 1rem' }} />
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.4rem', letterSpacing: '0.06em' }}>
                        NO RESULTS FOUND
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
                        TRY DIFFERENT KEYWORDS OR BROWSE CATEGORIES ABOVE
                    </div>
                </div>
            )}
        </div>
    );
}
