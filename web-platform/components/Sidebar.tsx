'use client';

import apiClient from '@/lib/api-client';
import { useAuth } from '@/lib/context/auth-context';
import {
    Award,
    Bot,
    Brain,
    CreditCard,
    Key,
    LayoutDashboard,
    LogOut,
    Settings,
    Settings2,
    Shield,
    ShieldAlert,
    Store,
    X,
    Zap,
    Code2,
} from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';

const navItems = [
    { href: '/dashboard',        label: 'DASHBOARD',    icon: LayoutDashboard, tag: 'HOME'   },
    { href: '/license',          label: 'LICENSE',       icon: Key,             tag: 'KEY'    },
    { href: '/billing',          label: 'BILLING',       icon: CreditCard,      tag: 'STRIPE' },
    { href: '/billing/credits',  label: 'QC CREDITS',   icon: Zap,             tag: 'PAY/GO' },
    { href: '/developer',        label: 'API KEYS',      icon: Code2,           tag: 'DEV'    },
    { href: '/marketplace',      label: 'MARKETPLACE',   icon: Store,           tag: 'MKPL'   },
    { href: '/certified',        label: 'CERTIFIED',     icon: Award,           tag: 'CERT'   },
    { href: '/holomisha',        label: 'ISTINI',        icon: Shield,          tag: 'ISTINI' },
    { href: '/settings',         label: 'SETTINGS',      icon: Settings,        tag: 'CFG'    },
];

function UsageBar() {
    const { isAuthenticated } = useAuth();
    const [jobCount, setJobCount] = useState<number | null>(null);

    useEffect(() => {
        if (!isAuthenticated) { setJobCount(null); return; }
        apiClient.get('/compute/jobs', { params: { limit: 1000 } })
            .then(res => {
                const jobs = Array.isArray(res.data) ? res.data : [];
                setJobCount(jobs.length);
            })
            .catch(() => setJobCount(null));
    }, [isAuthenticated]);

    if (jobCount === null) return null;

    return (
        <div style={{ borderTop: '1px solid var(--border)', padding: '0.75rem 1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                <span className="section-label">COMPUTE JOBS</span>
                <span style={{
                    fontFamily: 'var(--font-mono)',
                    fontSize: '1rem',
                    fontWeight: 700,
                    color: 'var(--cyan)',
                    textShadow: 'var(--cyan-text-glow)',
                }}>
                    {jobCount.toLocaleString()}
                </span>
            </div>
            <div style={{ marginTop: '0.4rem', fontSize: '0.6rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
                TOTAL SUBMITTED
            </div>
        </div>
    );
}

export default function Sidebar({ onClose }: { onClose?: () => void }) {
    const pathname = usePathname();
    const { user, logout: authLogout } = useAuth();
    const isAdmin = user?.role === 'admin';

    const handleLogout = async () => {
        await authLogout();
        window.location.href = '/login';
    };

    const userName = user?.user_id || user?.email || 'USER';
    const userInitial = userName.charAt(0).toUpperCase();

    return (
        <aside style={{
            width: '220px',
            background: 'var(--bg-panel)',
            borderRight: '1px solid var(--border)',
            display: 'flex',
            flexDirection: 'column',
            height: '100vh',
            flexShrink: 0,
        }}>
            {/* ── Logo / System Header ── */}
            <div style={{
                padding: '1rem',
                borderBottom: '1px solid var(--border)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '0.5rem',
            }}>
                <div>
                    <div style={{
                        fontFamily: 'var(--font-mono)',
                        fontWeight: 700,
                        fontSize: '0.8rem',
                        letterSpacing: '0.08em',
                        color: 'var(--cyan)',
                        textShadow: 'var(--cyan-text-glow)',
                    }}>
                        A.B.S.O.L.U.T.E.
                    </div>
                    <div style={{
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.58rem',
                        color: 'var(--text-dim)',
                        letterSpacing: '0.06em',
                        marginTop: '0.1rem',
                    }}>
                        RealityForge Ω-7 MAXIMA
                    </div>
                </div>
                {/* Node status */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', flexShrink: 0 }}>
                    <span className="dot-online" />
                    {onClose && (
                        <button
                            onClick={onClose}
                            className="lg:hidden"
                            style={{
                                background: 'none',
                                border: 'none',
                                color: 'var(--text-dim)',
                                cursor: 'pointer',
                                padding: '0.2rem',
                                marginLeft: '0.25rem',
                            }}
                            aria-label="Close menu"
                        >
                            <X size={14} />
                        </button>
                    )}
                </div>
            </div>

            {/* ── Navigation ── */}
            <nav style={{ flex: 1, overflowY: 'auto', padding: '0.5rem 0' }}>

                {navItems.map((item) => {
                    const Icon = item.icon;
                    const isActive = pathname === item.href || pathname.startsWith(item.href + '/');
                    return (
                        <Link
                            key={item.href}
                            href={item.href}
                            className={`nav-item${isActive ? ' active' : ''}`}
                            title={item.label}
                        >
                            <Icon size={13} style={{ flexShrink: 0 }} />
                            <span style={{ flex: 1, fontSize: '0.72rem', fontFamily: 'var(--font-mono)', letterSpacing: '0.05em' }}>
                                {item.label}
                            </span>
                            <span style={{
                                fontSize: '0.55rem',
                                fontFamily: 'var(--font-mono)',
                                color: isActive ? 'var(--cyan)' : 'var(--border)',
                                letterSpacing: '0.06em',
                            }}>
                                {item.tag}
                            </span>
                        </Link>
                    );
                })}

                {/* ── Admin ── */}
                {isAdmin && (
                    <>
                        <div style={{ padding: '0.75rem 1rem 0.3rem' }}>
                            <span style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.58rem',
                                fontWeight: 700,
                                letterSpacing: '0.18em',
                                textTransform: 'uppercase',
                                color: 'var(--red)',
                            }}>
                                ▲ ADMIN ACCESS
                            </span>
                        </div>
                        {[
                            { href: '/admin', label: 'ADMIN PANEL', icon: ShieldAlert, tag: 'SYS' },
                            { href: '/admin/ai-training', label: 'AI TRAINING', icon: Brain, tag: 'ML' },
                            { href: '/admin/ecosystem', label: 'ECOSYSTEM', icon: Settings2, tag: 'CTRL' },
                            { href: '/admin/assistant', label: 'AI ASSISTANT', icon: Bot, tag: 'GPT' },
                        ].map(item => {
                            const Icon = item.icon;
                            const isActive = pathname.startsWith(item.href);
                            return (
                                <Link
                                    key={item.href}
                                    href={item.href}
                                    className="nav-item"
                                    style={{
                                        borderLeftColor: isActive ? 'var(--red)' : 'transparent',
                                        color: isActive ? 'var(--red)' : 'var(--text-dim)',
                                        background: isActive ? 'rgba(239,68,68,0.06)' : undefined,
                                    }}
                                    title={item.label}
                                >
                                    <Icon size={13} style={{ flexShrink: 0 }} />
                                    <span style={{ flex: 1, fontSize: '0.72rem', fontFamily: 'var(--font-mono)', letterSpacing: '0.05em' }}>
                                        {item.label}
                                    </span>
                                    <span style={{ fontSize: '0.55rem', fontFamily: 'var(--font-mono)', color: 'var(--border)', letterSpacing: '0.06em' }}>
                                        {item.tag}
                                    </span>
                                </Link>
                            );
                        })}
                    </>
                )}
            </nav>

            {/* ── Usage ── */}
            <UsageBar />

            {/* ── User / Logout ── */}
            <div style={{ borderTop: '1px solid var(--border)' }}>
                {user && (
                    <Link
                        href="/settings"
                        style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '0.65rem',
                            padding: '0.65rem 1rem',
                            textDecoration: 'none',
                            transition: 'background 0.12s',
                        }}
                        onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-elevated)')}
                        onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                    >
                        {/* Avatar */}
                        <div style={{
                            width: '1.75rem',
                            height: '1.75rem',
                            border: '1px solid var(--cyan)',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            fontFamily: 'var(--font-mono)',
                            fontSize: '0.7rem',
                            fontWeight: 700,
                            color: 'var(--cyan)',
                            flexShrink: 0,
                        }}>
                            {userInitial}
                        </div>
                        <div style={{ flex: 1, minWidth: 0 }}>
                            <div style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.68rem',
                                fontWeight: 600,
                                color: 'var(--text-primary)',
                                letterSpacing: '0.04em',
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                                whiteSpace: 'nowrap',
                            }}>
                                {userName.toUpperCase()}
                            </div>
                            <div style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.55rem',
                                color: isAdmin ? 'var(--amber)' : 'var(--text-dim)',
                                letterSpacing: '0.06em',
                                marginTop: '0.1rem',
                            }}>
                                {isAdmin ? '▲ ADMIN' : 'MEMBER'}
                            </div>
                        </div>
                        <Settings size={11} style={{ color: 'var(--text-dim)', flexShrink: 0 }} />
                    </Link>
                )}
                <button
                    onClick={handleLogout}
                    style={{
                        width: '100%',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.65rem',
                        padding: '0.55rem 1rem',
                        background: 'none',
                        border: 'none',
                        borderTop: '1px solid var(--border-dim)',
                        cursor: 'pointer',
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.65rem',
                        fontWeight: 600,
                        letterSpacing: '0.1em',
                        color: 'var(--text-dim)',
                        transition: 'color 0.12s, background 0.12s',
                        textAlign: 'left',
                    }}
                    onMouseEnter={e => {
                        (e.currentTarget as HTMLButtonElement).style.color = 'var(--red)';
                        (e.currentTarget as HTMLButtonElement).style.background = 'rgba(239,68,68,0.06)';
                    }}
                    onMouseLeave={e => {
                        (e.currentTarget as HTMLButtonElement).style.color = 'var(--text-dim)';
                        (e.currentTarget as HTMLButtonElement).style.background = 'transparent';
                    }}
                >
                    <LogOut size={13} />
                    SIGN OUT
                </button>
            </div>
        </aside>
    );
}
